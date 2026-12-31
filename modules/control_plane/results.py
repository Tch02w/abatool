"""Qt-free result scope, catalog, and preview API services."""

from __future__ import annotations

import csv
import hashlib
import heapq
import json
import os
import sqlite3
import stat
import sys
import zlib
from collections import Counter, deque
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from operator import itemgetter
from pathlib import Path
from typing import Any
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from modules.postprocessor.file_attributes import windows_change_time
from modules.postprocessor.naming import natural_sort_key
from modules.postprocessor.result_assets import (
    ASSET_MANIFEST_NAME,
    INCOMPLETE_OUTPUT_MARKER,
    SHARED_DATA_ROOT_NAME,
    is_incomplete_output,
)
from modules.postprocessor.result_catalog import (
    SECTION_TABS,
    REPORT_DESCRIPTIONS,
    TABLE_SUFFIXES,
    TEXT_SUFFIXES,
    NoVisibleWorksheet,
    ResultRecord,
    WorksheetUnavailable,
    classify_result,
    collect_result_records,
    collect_shared_asset_records,
    index_diagnostic_record,
    preview_row_limit,
    read_csv_page,
    read_report_preview,
    read_text_preview,
    read_workbook_preview,
    result_section,
)
from modules.postprocessor.result_index import (
    ResultIndexInvalid,
    index_path,
    is_result_index_artifact,
    read_result_snapshot,
)

from .contracts import SCHEMA_VERSION, ApiProblem
from .result_pages import select_index_page
from .result_preview_cache import TablePreviewCache

MAX_RESULT_PAGE_SIZE = 500
MAX_TEXT_PREVIEW_BYTES = 256 * 1024
IMAGE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg", ".gif"})
RESULT_SECTIONS = frozenset(key for key, _label in SECTION_TABS) | {"other"}


def _reject_unknown_fields(payload: Mapping[str, Any], allowed: set[str]) -> None:
    unknown = sorted(set(payload) - allowed)
    if unknown:
        raise ApiProblem(
            400,
            "UNKNOWN_FIELDS",
            "请求包含 v1 协议不支持的字段",
            details={"fields": unknown},
        )
    if payload.get("schemaVersion") != SCHEMA_VERSION:
        raise ApiProblem(
            400,
            "UNSUPPORTED_SCHEMA_VERSION",
            "不支持该请求结构版本",
            details={
                "received": payload.get("schemaVersion"),
                "supported": [SCHEMA_VERSION],
            },
        )


def _required_path(payload: Mapping[str, Any], name: str) -> str:
    value = payload.get(name)
    if not isinstance(value, str) or not value.strip():
        raise ApiProblem(400, f"INVALID_{name.upper()}", f"{name} 必须是非空路径字符串")
    return value.strip()


def _resolve_directory(raw_path: str, *, code_prefix: str) -> Path:
    try:
        path = Path(raw_path).expanduser().resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise ApiProblem(
            400,
            f"{code_prefix}_NOT_FOUND",
            "结果目录不存在或无法解析",
            details={"path": raw_path, "reason": str(exc)},
        ) from exc
    if not path.is_dir():
        raise ApiProblem(
            400,
            f"{code_prefix}_NOT_DIRECTORY",
            "结果路径必须指向目录",
            details={"path": str(path)},
        )
    return path


def _require_below(path: Path, root: Path, *, field: str) -> None:
    try:
        path.relative_to(root)
    except ValueError as exc:
        raise ApiProblem(
            400,
            "PATH_OUTSIDE_RESULT_ROOT",
            f"{field} 必须位于结果根目录内",
            details={"field": field, "path": str(path), "root": str(root)},
        ) from exc


def _is_link_or_junction(path: Path) -> bool:
    if path.is_symlink():
        return True
    is_junction = getattr(path, "is_junction", None)
    return bool(is_junction and is_junction())


def _child_directories(path: Path, warnings: list[str]) -> list[Path]:
    try:
        children = [
            child
            for child in path.iterdir()
            if child.is_dir() and not _is_link_or_junction(child)
        ]
    except OSError as exc:
        warnings.append(f"无法读取目录 {path}：{exc}")
        return []
    return children


def is_indexable_group(path: Path) -> bool:
    return not path.name.startswith(("_", ".")) and path.name.casefold() != SHARED_DATA_ROOT_NAME.casefold()


def _published_members(batch: Path, warnings: list[str]) -> list[Path] | None:
    """Keep legacy flat batches, but omit batches containing only interrupted members."""
    if (batch / INCOMPLETE_OUTPUT_MARKER).is_file():
        return None
    members = _child_directories(batch, warnings)
    ready = [path for path in members if not (path / INCOMPLETE_OUTPUT_MARKER).is_file()]
    if members and not ready:
        try:
            if not any(
                path.is_file() and not _is_link_or_junction(path)
                and not path.name.startswith((".", "_", "~$")) and not is_result_index_artifact(path)
                for path in batch.iterdir()
            ):
                return None
        except OSError as exc:
            warnings.append(f"无法读取目录 {batch}：{exc}")
            return None
    return ready


def _require_published(directory: Path) -> None:
    if is_incomplete_output(directory):
        raise ApiProblem(409, "RESULT_OUTPUT_INCOMPLETE", "该结果尚未完成发布，请核对提取状态")


def require_indexable_time_directory(root: Path, batch: Path) -> None:
    """Check just the requested batch, without enumerating other groups or runs."""
    group = batch.parent
    if (
        group.parent != root
        or group == root
        or not is_indexable_group(group)
        or batch.name.startswith(("_", "."))
        or _is_link_or_junction(index_path(batch))
    ):
        raise ApiProblem(400, "INVALID_INDEX_SCOPE", "只能补建普通对比组下的时间目录索引")
    _require_published(batch)
    warnings: list[str] = []
    members = _published_members(batch, warnings)
    if warnings:
        raise ApiProblem(400, "RESULT_SCOPE_UNREADABLE", "无法完整读取索引范围", details={"warnings": warnings})
    if members is None:
        raise ApiProblem(409, "RESULT_OUTPUT_INCOMPLETE", "该时间目录尚无已发布成员")


def index_scope_directories(root: Path, scope: Path) -> list[Path]:
    """Enumerate only ordinary group/time directories, newest time name first."""
    warnings: list[str] = []
    groups = _child_directories(root, warnings) if scope == root else [scope]
    times = [
        directory
        for group in groups
        if is_indexable_group(group) and not is_incomplete_output(group)
        for directory in _child_directories(group, warnings)
        if not directory.name.startswith(("_", ".")) and _published_members(directory, warnings) is not None
    ]
    if warnings:
        raise ApiProblem(400, "RESULT_SCOPE_UNREADABLE", "无法完整读取索引范围", details={"warnings": warnings})
    return sorted(times, key=lambda path: (natural_sort_key(path.name), str(path)), reverse=True)


def discover_result_scopes(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Return the legacy result hierarchy as a flat, stable path tree."""

    _reject_unknown_fields(payload, {"schemaVersion", "root", "includeInternal"})
    root = _resolve_directory(_required_path(payload, "root"), code_prefix="RESULT_ROOT")
    _require_published(root)
    include_internal = payload.get("includeInternal", False)
    if not isinstance(include_internal, bool):
        raise ApiProblem(400, "INVALID_INCLUDE_INTERNAL", "includeInternal 必须是布尔值")

    warnings: list[str] = []
    nodes: list[dict[str, Any]] = []

    def add_node(
        path: Path,
        name: str,
        kind: str,
        parent: Path | None,
        time_directory: Path | None = None,
    ) -> None:
        nodes.append(
            {
                "path": str(path),
                "name": name,
                "kind": kind,
                "parentPath": "" if parent is None else str(parent),
                "timeDirectory": "" if time_directory is None else str(time_directory),
                "indexState": (
                    "available"
                    if time_directory is not None and index_path(time_directory).is_file()
                    else "missing"
                    if time_directory is not None
                    else "not_applicable"
                ),
            }
        )

    add_node(root, "全部结果", "root", None)
    for group in sorted(
        _child_directories(root, warnings),
        key=lambda path: natural_sort_key(path.name),
    ):
        if group.name in {"_numeric_staging", "_numeric_locks"} or (group / INCOMPLETE_OUTPUT_MARKER).is_file():
            continue
        if group.name.startswith("_") and not include_internal:
            continue
        if group.name == SHARED_DATA_ROOT_NAME:
            add_node(group, "ODB 公共数据", "shared_root", root)
            for odb_data in sorted(
                _child_directories(group, warnings),
                key=lambda path: natural_sort_key(path.name),
            ):
                add_node(odb_data, odb_data.name, "shared_odb", group)
                for asset in sorted(
                    _child_directories(odb_data, warnings),
                    key=lambda path: natural_sort_key(path.name),
                    reverse=True,
                ):
                    add_node(asset, asset.name, "shared_asset", odb_data)
            continue

        add_node(group, group.name, "group", root)
        batches = sorted(
            _child_directories(group, warnings),
            key=lambda path: natural_sort_key(path.name),
            reverse=True,
        )
        for batch in batches:
            members = _published_members(batch, warnings)
            if members is None:
                continue
            add_node(batch, batch.name, "batch", group, batch)
            for odb in sorted(members, key=lambda path: natural_sort_key(path.name)):
                add_node(odb, odb.name, "odb", batch, batch)

    return {
        "schemaVersion": SCHEMA_VERSION,
        "root": str(root),
        "nodes": nodes,
        "count": len(nodes),
        "warnings": warnings,
    }


def _page_record(row: sqlite3.Row, extra: list[ResultRecord]) -> ResultRecord:
    if row["live"]:
        return extra[row["ordinal"]]
    return ResultRecord(
        path=Path(row["full_path"]), use_case=row["use_case"], description=row["description"],
        recommended=bool(row["recommended"]), section=row["category"],
        size=int(row["size"]), mtime_ns=int(row["mtime_ns"]), error=row["error"],
    )


def _shared_record_metadata(record: ResultRecord) -> ResultRecord:
    try:
        info = record.path.lstat()
    except OSError:
        return record
    if not stat.S_ISREG(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        return record
    return replace(record, size=info.st_size, mtime_ns=info.st_mtime_ns)


def _relative_path(path: Path, scope: Path) -> str:
    try:
        return str(path.relative_to(scope))
    except ValueError:
        return str(path)


def _record_payload(record: ResultRecord, scope: Path) -> dict[str, Any]:
    modified_at = ""
    if record.mtime_ns > 0:
        modified_at = (
            datetime.fromtimestamp(record.mtime_ns / 1_000_000_000, UTC)
            .isoformat(timespec="milliseconds")
            .replace("+00:00", "Z")
        )
    return {
        "path": str(record.path),
        "relativePath": _relative_path(record.path, scope),
        "name": record.path.name,
        "suffix": record.path.suffix.casefold(),
        "useCase": record.use_case,
        "description": record.description,
        "recommended": record.recommended,
        "section": result_section(record),
        "sizeBytes": record.size,
        "modifiedAt": modified_at,
        "error": record.error,
        "internal": record.internal,
        "isDirectory": record.is_directory,
    }


def _direct_entry_visible(path: Path, info: os.stat_result) -> bool:
    attributes = getattr(info, "st_file_attributes", 0)
    return not (
        path.name.startswith((".", "_", "~$"))
        or is_result_index_artifact(path)
        or stat.S_ISLNK(info.st_mode)
        or attributes & (stat.FILE_ATTRIBUTE_HIDDEN | stat.FILE_ATTRIBUTE_REPARSE_POINT)
    )


def _direct_directory(payload: Mapping[str, Any], root: Path) -> Path:
    batch, scope, directory = (
        Path(_required_path(payload, key)) for key in ("timeDirectory", "scope", "directDirectory")
    )
    if not all(path.is_absolute() and ".." not in path.parts for path in (batch, scope, directory)):
        raise ApiProblem(400, "INVALID_DIRECT_DIRECTORY", "直接浏览需要无回退段的完整目录路径")
    if (
        not batch.is_relative_to(root)
        or len(batch.relative_to(root).parts) != 2
        or batch.parent.name.casefold() == SHARED_DATA_ROOT_NAME.casefold()
        or (scope != batch and scope.parent != batch)
    ):
        raise ApiProblem(400, "INVALID_DIRECT_SCOPE", "请选择当前结果根目录内的时间目录或模型结果目录")
    _require_below(directory, scope, field="directDirectory")
    current = root
    try:
        for part in directory.relative_to(root).parts:
            current /= part
            info = current.lstat()
            if not stat.S_ISDIR(info.st_mode) or not _direct_entry_visible(current, info):
                raise ApiProblem(400, "INVALID_DIRECT_DIRECTORY", "目录不可浏览或包含内部目录、链接")
        _require_published(directory)
    except OSError as exc:
        raise ApiProblem(400, "DIRECT_DIRECTORY_UNAVAILABLE", f"无法访问当前目录：{exc}") from exc
    return directory


def _direct_records(directory: Path) -> Iterator[ResultRecord]:
    try:
        with os.scandir(directory) as entries:
            for entry in entries:
                path = Path(entry.path)
                try:
                    info = entry.stat(follow_symlinks=False)
                except FileNotFoundError:
                    continue  # The writer removed the entry between enumeration and stat.
                if not _direct_entry_visible(path, info):
                    continue
                if stat.S_ISDIR(info.st_mode):
                    if not (path / INCOMPLETE_OUTPUT_MARKER).is_file():
                        yield ResultRecord(path, "文件夹", "进入此目录", section="other",
                                           mtime_ns=info.st_mtime_ns, is_directory=True)
                elif stat.S_ISREG(info.st_mode):
                    yield replace(classify_result(path), size=info.st_size, mtime_ns=info.st_mtime_ns)
    except OSError as exc:
        raise ApiProblem(400, "DIRECT_DIRECTORY_UNAVAILABLE", f"无法读取当前目录：{exc}") from exc


@dataclass(frozen=True)
class _DirectPageAnchor:
    name: str
    is_directory: bool
    before: bool
    token: str | None


@dataclass(frozen=True, slots=True)
class _Descending:
    value: Any

    def __lt__(self, other: _Descending) -> bool:
        return self.value > other.value


@dataclass(frozen=True, slots=True)
class _ResultSort:
    field: str
    descending: bool
    scope: Path

    def value(self, record: ResultRecord) -> str | int | bool | None:
        if self.field == "recommended":
            return record.recommended
        if self.field == "useCase":
            return record.use_case or None
        if self.field == "description":
            return record.description or None
        if self.field == "path":
            return _relative_path(record.path, self.scope)
        if self.field == "size":
            return record.size if record.size >= 0 else None
        if self.field == "modified":
            return record.mtime_ns if record.mtime_ns > 0 else None
        return record.path.name

    def order(self, value: Any, name: str, is_directory: bool) -> tuple:
        name_key = natural_sort_key(name)
        if self.field == "default":
            return not is_directory, name_key, name
        if self.field == "name":
            primary = name_key
        elif self.field == "path":
            primary = natural_sort_key(value)
        elif isinstance(value, str):
            primary = value.casefold()
        else:
            primary = value
        if self.descending and primary is not None:
            primary = _Descending(primary)
        return not is_directory, value is None, primary, name_key, name

    def direct_key(self, record: ResultRecord) -> tuple:
        return self.order(self.value(record), record.path.name, record.is_directory)

    def catalog_key(self, record: ResultRecord) -> tuple:
        path = str(record.path)
        if self.field == "default":
            return not record.recommended, record.use_case.casefold(), natural_sort_key(record.path.name), path.casefold()
        return *self.direct_key(record), path.casefold(), path

    def cursor(self, record: ResultRecord, directory: Path) -> str:
        data = json.dumps([1, self.field, self.descending, str(directory), record.path.name, record.is_directory,
                           self.value(record)], separators=(",", ":"))
        return f"{zlib.crc32(data.encode('ascii')):08x}.{data}"

    def boundary(self, anchor: _DirectPageAnchor, directory: Path) -> tuple:
        if anchor.token is None and self.field == "default":
            return self.order(anchor.name, anchor.name, anchor.is_directory)
        try:
            if anchor.token is None or len(anchor.token) > 512 * 1024:
                raise ValueError
            checksum, separator, encoded = anchor.token.partition(".")
            if not separator or checksum != f"{zlib.crc32(encoded.encode('ascii')):08x}":
                raise ValueError
            data = json.loads(encoded)
            if (not isinstance(data, list) or len(data) != 7 or type(data[0]) is not int or data[0] != 1
                or data[1] != self.field or data[2] is not self.descending or data[3] != str(directory)
                or data[4] != anchor.name or data[5] is not anchor.is_directory):
                raise ValueError
            value = data[6]
            if self.field in {"default", "name", "path"}:
                expected = _relative_path(directory / anchor.name, self.scope) if self.field == "path" else anchor.name
                valid = value == expected
            elif self.field == "recommended":
                valid = type(value) is bool
            elif self.field in {"size", "modified"}:
                valid = value is None or (type(value) is int and value >= (1 if self.field == "modified" else 0))
            else:
                valid = value is None or (isinstance(value, str) and bool(value))
            if not valid:
                raise ValueError
        except (ValueError, RecursionError) as exc:
            raise ApiProblem(400, "INVALID_DIRECT_ANCHOR", "翻页边界与当前目录或排序不一致，请重新读取当前页") from exc
        return self.order(value, anchor.name, anchor.is_directory)


def _direct_anchor(payload: Mapping[str, Any]) -> _DirectPageAnchor | None:
    if "directAnchor" not in payload:
        return None
    value = payload["directAnchor"]
    if (
        "directDirectory" not in payload
        or not isinstance(value, dict)
        or set(value) - {"name", "isDirectory", "direction", "sortAnchor"}
        or not isinstance(name := value.get("name"), str)
        or not 1 <= len(name) <= 255
        or name in {".", ".."}
        or Path(name).name != name
        or "\x00" in name
        or not isinstance(value.get("isDirectory"), bool)
        or value.get("direction") not in ("before", "after")
        or (value.get("sortAnchor") is not None and not isinstance(value["sortAnchor"], str))
    ):
        raise ApiProblem(400, "INVALID_DIRECT_ANCHOR", "直接浏览翻页需要当前页边界条目的名称、类型和翻页方向")
    return _DirectPageAnchor(name, value["isDirectory"], value["direction"] == "before", value.get("sortAnchor"))


def _direct_page(
    records: Callable[[], Iterator[ResultRecord]], offset: int, limit: int,
    anchor: _DirectPageAnchor | None, sort: _ResultSort, directory: Path,
) -> tuple[list[ResultRecord], int]:
    if anchor is None:
        # Legacy callers can jump by offset. Cap the heap even for a deep jump;
        # ordinary first/next/previous page requests each scan the directory once.
        remaining = offset
        boundary = None
        while True:
            keyed = ((sort.direct_key(row), row) for row in records())
            candidates = ((key, row) for key, row in keyed if boundary is None or key > boundary)
            count = min(remaining + limit, MAX_RESULT_PAGE_SIZE)
            ranked = heapq.nsmallest(count, candidates, key=itemgetter(0))
            if remaining < len(ranked) and remaining + limit <= count:
                return [row for _, row in ranked[remaining:]], offset
            if len(ranked) < count:
                return [row for _, row in ranked[remaining:]], offset
            # If the desired page straddles this chunk, use its last skipped
            # row as the boundary and collect the full requested page next.
            skipped = min(remaining, count)
            boundary = ranked[skipped - 1][0]
            remaining -= skipped

    boundary = sort.boundary(anchor, directory)
    preceding = 0

    def candidates():
        nonlocal preceding
        for record in records():
            key = sort.direct_key(record)
            if anchor.before:
                if key < boundary:
                    preceding += 1
                    yield key, record
            elif key > boundary:
                yield key, record
            else:
                preceding += 1

    # Backward paging keeps the nearest earlier rows, then restores display order.
    if anchor.before:
        ranked = heapq.nlargest(limit, candidates(), key=itemgetter(0))
        ranked.reverse()
        return [record for _, record in ranked], preceding - len(ranked)
    ranked = heapq.nsmallest(limit, candidates(), key=itemgetter(0))
    return [record for _, record in ranked], preceding


def list_result_records(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Load an indexed time scope or a shared asset, then filter and page it."""

    allowed = {
        "schemaVersion",
        "root",
        "scope",
        "timeDirectory",
        "directDirectory",
        "directAnchor",
        "section",
        "query",
        "useCase",
        "includeInternal",
        "sortBy",
        "sortDescending",
        "offset",
        "limit",
    }
    _reject_unknown_fields(payload, allowed)
    root = _resolve_directory(_required_path(payload, "root"), code_prefix="RESULT_ROOT")
    scope = _resolve_directory(_required_path(payload, "scope"), code_prefix="RESULT_SCOPE")
    _require_below(scope, root, field="scope")
    _require_published(scope)
    sort_by = payload.get("sortBy")
    sort_by = "default" if sort_by is None else sort_by
    descending = payload.get("sortDescending", False)
    if not isinstance(sort_by, str) or sort_by not in {"default", "recommended", "useCase", "description",
                                                         "name", "path", "size", "modified"}:
        raise ApiProblem(400, "INVALID_RESULT_SORT", "结果排序字段无效")
    if not isinstance(descending, bool):
        raise ApiProblem(400, "INVALID_RESULT_SORT", "sortDescending 必须是布尔值")
    sort = _ResultSort(sort_by, descending and sort_by != "default", scope)

    raw_time_directory = payload.get("timeDirectory", "")
    if not isinstance(raw_time_directory, str):
        raise ApiProblem(400, "INVALID_TIME_DIRECTORY", "timeDirectory 必须是路径字符串")

    anchor = _direct_anchor(payload)
    offset = payload.get("offset", 0)
    limit = payload.get("limit", 200)
    if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
        raise ApiProblem(400, "INVALID_OFFSET", "offset 必须是非负整数")
    if (
        not isinstance(limit, int)
        or isinstance(limit, bool)
        or not 1 <= limit <= MAX_RESULT_PAGE_SIZE
    ):
        raise ApiProblem(
            400,
            "INVALID_LIMIT",
            "limit 超出允许范围",
            details={"minimum": 1, "maximum": MAX_RESULT_PAGE_SIZE},
        )
    include_internal = payload.get("includeInternal", False)
    if not isinstance(include_internal, bool):
        raise ApiProblem(400, "INVALID_INCLUDE_INTERNAL", "includeInternal 必须是布尔值")
    section = payload.get("section", "all")
    if not isinstance(section, str) or section not in RESULT_SECTIONS:
        raise ApiProblem(
            400,
            "INVALID_RESULT_SECTION",
            "section 不是受支持的结果分类",
            details={"supported": sorted(RESULT_SECTIONS)},
        )
    query = payload.get("query", "")
    use_case = payload.get("useCase", "")
    if not isinstance(query, str) or not isinstance(use_case, str):
        raise ApiProblem(400, "INVALID_RESULT_FILTER", "query 和 useCase 必须是字符串")
    query_text = query.strip().casefold()
    use_case_text = use_case.strip().casefold()

    metadata: dict[str, str] = {}
    total_count = filtered_count = recommended_count = 0
    primary_counts: Counter[str] = Counter()
    use_cases: set[str] = set()

    def matching_records(rows: Iterable[ResultRecord], count: bool = True) -> Iterator[ResultRecord]:
        nonlocal total_count, filtered_count, recommended_count
        for record in rows:
            if record.internal and not include_internal:
                continue
            primary = result_section(record)
            if count:
                total_count += 1
                primary_counts[primary] += 1
                recommended_count += record.recommended
                use_cases.add(record.use_case)
            if section == "common" and not record.recommended:
                continue
            if section not in ("all", "common", primary):
                continue
            if use_case_text and record.use_case.casefold() != use_case_text:
                continue
            if query_text:
                haystack = "\n".join((record.path.name, str(record.path), record.use_case, record.description))
                if query_text not in haystack.casefold():
                    continue
            if count:
                filtered_count += 1
            yield record

    if "directDirectory" in payload:
        source = "direct"
        directory = _direct_directory(payload, root)
        def scan() -> Iterator[ResultRecord]:
            return matching_records(_direct_records(directory), count=total_count == 0)

        page, offset = _direct_page(scan, offset, limit, anchor, sort, directory)
    elif raw_time_directory.strip():
        source = "index"
        batch = _resolve_directory(raw_time_directory.strip(), code_prefix="TIME_DIRECTORY")
        _require_below(batch, root, field="timeDirectory")
        _require_below(scope, batch, field="scope")
        try:
            with read_result_snapshot(batch) as snapshot:
                metadata = snapshot.metadata
                extra = collect_shared_asset_records(scope)
                if include_internal and scope == batch:
                    extra.append(index_diagnostic_record(index_path(batch), metadata))
                extra = list(matching_records(extra))
                counts, rows = select_index_page(
                    snapshot, batch, scope, extra, section=section, use_case=use_case_text, query=query_text,
                    field=sort.field, descending=sort.descending, offset=offset, limit=limit,
                )
                total_count += sum(counts.sections.values())
                primary_counts.update(counts.sections)
                recommended_count += counts.recommended
                use_cases.update(counts.use_cases)
                filtered_count += counts.filtered
                page = [_page_record(row, extra) for row in rows]
        except ResultIndexInvalid as exc:
            code = "RESULT_INDEX_MISSING" if not index_path(batch).is_file() else "RESULT_INDEX_INVALID"
            raise ApiProblem(409, code, str(exc), retryable=True, details={"timeDirectory": str(batch)}) from exc
    else:
        source = "shared_asset"
        records = (_shared_record_metadata(record) for record in collect_result_records(scope)
                   if record.path.name != ASSET_MANIFEST_NAME)
        ordered = sorted(matching_records(records), key=sort.catalog_key)
        page = ordered[offset : offset + limit]
    page_payload = [_record_payload(record, scope) for record in page]
    if source == "direct" and page:
        page_payload[0]["sortAnchor"] = sort.cursor(page[0], directory)
        if len(page) > 1:
            page_payload[-1]["sortAnchor"] = sort.cursor(page[-1], directory)
    section_counts = {key: primary_counts[key] for key, _label in SECTION_TABS}
    section_counts["common"] = recommended_count
    section_counts["all"] = total_count
    return {
        "schemaVersion": SCHEMA_VERSION,
        "root": str(root),
        "scope": str(scope),
        "source": source,
        **({"directDirectory": str(directory)} if source == "direct" else {}),
        "sortBy": sort.field,
        "sortDescending": sort.descending,
        "records": page_payload,
        "totalCount": total_count,
        "filteredCount": filtered_count,
        "offset": offset,
        "limit": limit,
        "hasMore": offset + len(page) < filtered_count,
        "useCases": sorted(use_cases, key=str.casefold),
        "sectionCounts": section_counts,
        "indexMetadata": metadata,
    }


def _preview_revision(path: Path, info: os.stat_result) -> str:
    # Changes to ordinary result files must not silently mix two versions.
    # Reading the contents to compute a digest would defeat bounded first pages.
    # CPython on Windows still reports creation time in st_ctime_ns. A
    # same-size overwrite can restore mtime without restoring ChangeTime.
    identity = (os.path.normcase(str(path)), info.st_dev, info.st_ino, info.st_size,
                info.st_mtime_ns, info.st_ctime_ns, windows_change_time(path))
    return hashlib.sha256(repr(identity).encode("utf-8")).hexdigest()


def _preview_offset(payload: Mapping[str, Any], size: int, revision: str) -> int | None:
    start = payload.get("rowOffset", 0)
    tail = payload.get("lastPage", False)
    expected = payload.get("fileRevision")
    if (type(start) is not int or not 0 <= start <= sys.maxsize - size - 1 or start % size
            or type(tail) is not bool or (tail and "rowOffset" in payload)
            or (any(k in payload for k in ("rowOffset", "lastPage", "fileRevision"))
                and (not isinstance(expected, str) or not expected))):
        raise ApiProblem(400, "INVALID_PREVIEW_PAGE", "翻页需提供文件版本及有效起始行或末页选项。")
    if expected is not None and expected != revision:
        raise ApiProblem(409, "RESULT_PREVIEW_CHANGED", "预览文件已变化，请重新选择文件。")
    return None if tail else start


def preview_result(
    payload: Mapping[str, Any], *, cache: TablePreviewCache | None = None,
) -> dict[str, Any]:
    """Return a bounded preview descriptor without loading Qt or executing files."""

    navigation = {"rowOffset", "lastPage", "fileRevision"}
    _reject_unknown_fields(payload, {"schemaVersion", "root", "path", "maxRows", "worksheet"} | navigation)
    root = _resolve_directory(_required_path(payload, "root"), code_prefix="RESULT_ROOT")
    raw_path = _required_path(payload, "path")
    try:
        path = Path(raw_path).expanduser().resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise ApiProblem(
            404,
            "RESULT_FILE_NOT_FOUND",
            "结果文件不存在或无法解析",
            details={"path": raw_path, "reason": str(exc)},
        ) from exc
    _require_below(path, root, field="path")
    if not path.is_file():
        raise ApiProblem(400, "RESULT_PATH_NOT_FILE", "预览路径必须指向文件")
    _require_published(path.parent)

    max_rows = payload.get("maxRows", preview_row_limit(path))
    if (
        not isinstance(max_rows, int)
        or isinstance(max_rows, bool)
        or not 1 <= max_rows <= 100
    ):
        raise ApiProblem(400, "INVALID_MAX_ROWS", "maxRows 必须是 1–100 的整数")

    suffix = path.suffix.casefold()
    worksheet = payload.get("worksheet")
    if suffix not in TABLE_SUFFIXES and navigation.intersection(payload):
        raise ApiProblem(400, "INVALID_PREVIEW_PAGE", "只有 CSV、TSV 和 XLSX 表格支持按行翻页。")
    if "worksheet" in payload and (suffix != ".xlsx" or not isinstance(worksheet, str) or not worksheet):
        raise ApiProblem(400, "INVALID_RESULT_WORKSHEET", "worksheet 必须是 XLSX 工作簿内的非空工作表名称")
    info = path.stat()
    base = {
        "schemaVersion": SCHEMA_VERSION,
        "path": str(path),
        "name": path.name,
        "sizeBytes": info.st_size,
    }
    try:
        if suffix in TABLE_SUFFIXES:
            revision = _preview_revision(path, info)
            offset = _preview_offset(payload, max_rows, revision)
            if cache is not None and "fileRevision" not in payload:
                cache.forget(revision)
            if cache is not None and offset != 0:
                cached = cache.get(revision, worksheet, max_rows, offset)
                if cached is not None:
                    # Recheck access as well as identity. A cached page is not
                    # permission to display a deleted, replaced or locked file.
                    with path.open("rb"):
                        if _preview_revision(path, path.stat()) != revision:
                            raise ApiProblem(409, "RESULT_PREVIEW_CHANGED", "读取期间文件发生变化，请重新选择文件。")
                    return base | cached
            limit = max_rows if offset is None else max_rows + 1
            neighbors = []
            collect = cache is not None and offset is None
            selection = indexes = None
            if suffix == ".xlsx":
                books = None
                if cache is not None and offset != 0:
                    selection = cache.selection()
                    books = []
                book = read_workbook_preview(path, limit, worksheet, row_offset=offset, neighbors=books)
                headers, rows, start = book.headers, book.rows, book.row_offset
                if cache is not None and books:
                    keep = cache.workbook_neighbors(
                        revision, worksheet, max_rows, start, [item.row_offset for item in books],
                    )
                    neighbors = [(item.row_offset, item.headers, item.rows) for item in books if item.row_offset in keep]
            else:
                records = deque(maxlen=3) if collect else None
                if cache is not None and offset != 0:
                    selection, indexes = cache.csv_indexes(revision)
                headers, rows, start = read_csv_page(path, limit, offset, records, indexes)
                if records:
                    neighbors = [(number, headers, page) for number, page in records]
            if _preview_revision(path, path.stat()) != revision:
                raise ApiProblem(409, "RESULT_PREVIEW_CHANGED", "读取期间文件发生变化，请重新选择文件。")
            if start and not rows:
                raise ApiProblem(422, "RESULT_PAGE_UNAVAILABLE", "该页超出表格范围，请重新选择文件。")
            table = {
                "kind": "table", "headers": headers, "rows": rows[:max_rows],
                "rowOffset": start, "pageSize": max_rows, "fileRevision": revision,
                "truncated": len(rows) > max_rows,
            }
            if suffix == ".xlsx":
                table.update(worksheets=book.worksheets, selectedWorksheet=book.selected)
            if cache is not None:
                if indexes is not None:
                    cache.remember_csv(revision, selection, indexes)
                for number, names, data in neighbors:
                    page = table | {"headers": names, "rows": data, "rowOffset": number, "truncated": True}
                    cache.put(worksheet, page, selection=selection, neighbor=suffix == ".xlsx")
                cache.put(worksheet, table, selection=selection)
            return base | table
        if suffix in TEXT_SUFFIXES:
            revision = _preview_revision(path, info)
            if suffix in REPORT_DESCRIPTIONS or suffix == ".log":
                text, truncated, tail = read_report_preview(path, MAX_TEXT_PREVIEW_BYTES)
            else:
                text, truncated = read_text_preview(path, MAX_TEXT_PREVIEW_BYTES)
                tail = ""
            if _preview_revision(path, path.stat()) != revision:
                raise ApiProblem(409, "RESULT_PREVIEW_CHANGED", "读取期间文件发生变化，请重新选择文件。")
            result = base | {"kind": "text", "text": text, "truncated": truncated}
            if tail:
                result["textTail"] = tail
            return result
        if suffix in IMAGE_SUFFIXES:
            return base | {"kind": "image", "mediaPath": str(path)}
        return base | {
            "kind": "unsupported",
            "message": "该文件类型不支持内嵌预览，可使用打开或定位操作。",
        }
    except WorksheetUnavailable as exc:
        raise ApiProblem(422, "RESULT_WORKSHEET_UNAVAILABLE", str(exc)) from exc
    except NoVisibleWorksheet as exc:
        raise ApiProblem(422, "RESULT_PREVIEW_FAILED", str(exc), details={"path": str(path)}) from exc
    except UnicodeDecodeError as exc:
        raise ApiProblem(
            422, "RESULT_PREVIEW_FAILED",
            "文件含有无法解码的文字。请检查源文件的编码，或另存为 UTF-8 后重试。",
            details={"path": str(path), "reason": str(exc)},
        ) from exc
    except (OSError, ValueError, LookupError, BadZipFile, ParseError, EOFError, zlib.error, csv.Error) as exc:
        message = "无法读取结果预览"
        if suffix in REPORT_DESCRIPTIONS and isinstance(exc, ValueError):
            message = "只能预览文本格式的 Abaqus 报告。请检查文件内容和编码。"
        if suffix == ".xlsx" and not isinstance(exc, OSError):
            message = "无法解析 Excel 工作簿。请确认文件已写完且能正常打开，再重新选择文件。"
        raise ApiProblem(
            422,
            "RESULT_PREVIEW_FAILED",
            message,
            retryable=True,
            details={"path": str(path), "reason": str(exc)},
        ) from exc


__all__ = [
    "IMAGE_SUFFIXES",
    "MAX_RESULT_PAGE_SIZE",
    "MAX_TEXT_PREVIEW_BYTES",
    "RESULT_SECTIONS",
    "TEXT_SUFFIXES",
    "discover_result_scopes",
    "list_result_records",
    "preview_result",
]
