"""Qt-free, atomic persistence for the legacy-compatible job queue file."""

from __future__ import annotations

import hashlib
import json
import math
import os
import time
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, get_type_hints
from uuid import uuid4

from modules.common.json_io import json_file_lock

from .app_paths import JOBLIST_PATH
from .constants import ACTIVE_STATUSES, STATUS_UNKNOWN
from .models import QueueItem

_ITEM_TYPES = get_type_hints(QueueItem)
QUEUE_ITEM_FIELD_NAMES = set(_ITEM_TYPES)


class InvalidJoblist(OSError):
    """The saved queue cannot safely participate in a write."""


class JoblistConflict(OSError):
    """An independent writer changed the version on which the edit was based."""


def _read_bytes(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def _revision(raw: bytes | None) -> str:
    return "missing" if raw is None else hashlib.sha256(raw).hexdigest()


def _require_revision(actual: str, expected: str) -> None:
    if actual != expected:
        raise JoblistConflict("作业队列已在其他窗口更改，请重新读取后再保存")


def atomic_write_json(
    path: str | Path, payload: object, *, retry_busy: bool = False, expected_revision: str | None = None,
) -> str:
    """Atomically replace one JSON file without sharing a fixed temp name."""

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f".{target.name}.{uuid4().hex}.tmp")
    try:
        raw = json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")
        with temporary.open("wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        # Windows may report ACCESS_DENIED when a reader has not shared delete
        # access. Retry only the atomic publication of the already-flushed file.
        for delay in (0.025, 0.05, 0.1, 0.2, 0):
            try:
                if expected_revision is not None:
                    _require_revision(_revision(_read_bytes(target)), expected_revision)
                os.replace(temporary, target)
                break
            except OSError as exc:
                if not retry_busy or not delay or getattr(exc, "winerror", None) not in {5, 32, 33}:
                    raise
                time.sleep(delay)
        return _revision(raw)
    finally:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass


def queue_item_to_json(item: QueueItem) -> dict[str, Any]:
    return asdict(item)


def queue_item_from_json(
    payload: object,
    *,
    restore_active_state: bool = True,
) -> QueueItem | None:
    if not isinstance(payload, dict):
        return None
    # Runtime code appends dependencies and updates PID maps in place. Keep
    # those containers separate from the original JSON used for no-op checks.
    values = {
        key: value.copy() if isinstance(value, (list, dict)) else value
        for key, value in payload.items()
        if key in QUEUE_ITEM_FIELD_NAMES
    }
    try:
        item = QueueItem(**values)
    except TypeError:
        return None
    if restore_active_state and item.status in ACTIVE_STATUSES:
        item.status = STATUS_UNKNOWN
        item.message = "程序重启后状态待确认"
        item.active_job_key = ""
        item.pids = []
        item.pid_create_times = {}
        item.rss_bytes = 0
    return item


def _valid_field(key: str, value: Any) -> bool:
    if key == "dependency_job_ids":
        return isinstance(value, list) and all(isinstance(v, str) for v in value)
    if key == "pids":
        return isinstance(value, list) and all(type(v) is int for v in value)
    if key == "pid_create_times":
        return isinstance(value, dict) and all(
            type(v) is int or (type(v) is float and math.isfinite(v)) for v in value.values()
        )
    if key == "gpu_count":
        return value is None or type(value) is int
    if _ITEM_TYPES[key] is float:
        return type(value) is int or (type(value) is float and math.isfinite(value))
    return type(value) is _ITEM_TYPES[key]


def _validate_row(row: object, location: str, seen: set[str]) -> None:
    if not isinstance(row, dict):
        raise InvalidJoblist(f"{location} 必须是作业对象")
    for name in row.keys() & QUEUE_ITEM_FIELD_NAMES:
        if not _valid_field(name, row[name]):
            raise InvalidJoblist(f"{location}.{name} 的字段类型无效")
    if not any(row.get(key, "").strip() for key in ("job_name", "inp_path", "source_inp_path", "item_id", "job_id")):
        raise InvalidJoblist(f"{location} 缺少可识别的作业信息")
    if "item_id" in row:
        item_id = row["item_id"]
        if not item_id.strip() or item_id in seen:
            raise InvalidJoblist(f"{location}.item_id 为空或重复")
        seen.add(item_id)


@dataclass
class JoblistSnapshot:
    candidates: list[QueueItem]
    queue_items: list[QueueItem]
    revision: str
    payload: dict[str, Any]
    extra_fields: dict[str, dict[str, Any]]


def _unique_keys(pairs):
    keys = dict(pairs)
    if len(keys) != len(pairs):
        raise InvalidJoblist("joblist.json 存在重复字段")
    return keys


def load_joblist_snapshot(
    path: str | Path = JOBLIST_PATH, *, restore_active_state: bool = True,
) -> JoblistSnapshot:
    raw = _read_bytes(Path(path))
    return _decode_snapshot(raw, _revision(raw), restore_active_state)


def load_joblist_if_changed(path: Path, previous_revision: str | None) -> JoblistSnapshot | None:
    """Read the same bytes for revision and validation. A polling reader never restores active jobs."""
    raw = _read_bytes(Path(path))
    revision = _revision(raw)
    return None if revision == previous_revision else _decode_snapshot(raw, revision, False)


def _decode_snapshot(raw: bytes | None, revision: str, restore_active_state: bool) -> JoblistSnapshot:
    if raw is None:
        return JoblistSnapshot([], [], revision, {}, {})
    try:
        payload = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique_keys)
    except (ValueError, RecursionError) as exc:
        raise InvalidJoblist(f"joblist.json 无法解析：{exc}") from exc
    if not isinstance(payload, dict) or not {"candidates", "queue_items"}.intersection(payload):
        raise InvalidJoblist("joblist.json 必须是包含 candidates 或 queue_items 的对象")

    seen: set[str] = set()
    extra_fields = {}

    def read_items(key: str) -> list[QueueItem]:
        rows = payload.get(key, [])
        if not isinstance(rows, list):
            raise InvalidJoblist(f"{key} 必须是数组")
        items = []
        for index, row in enumerate(rows):
            location = f"{key}[{index}]"
            if isinstance(row, dict) and "item_id" not in row:
                # Old files may omit IDs. Polling must not issue a different ID each time.
                _validate_row(row, location, seen)
                legacy_id = hashlib.sha256(f"{revision}:{location}".encode()).hexdigest()[:32]
                row = {**row, "item_id": legacy_id}
            _validate_row(row, location, seen)
            item = queue_item_from_json(row, restore_active_state=restore_active_state and key == "queue_items")
            if item is None:
                raise InvalidJoblist(f"{location} 无法还原为作业")
            extra = {name: row[name] for name in row.keys() - QUEUE_ITEM_FIELD_NAMES}
            if extra:
                extra_fields[item.item_id] = extra
            items.append(item)
        return items

    return JoblistSnapshot(read_items("candidates"), read_items("queue_items"), revision, payload, extra_fields)


def load_joblist_state(
    path: str | Path = JOBLIST_PATH, *, restore_active_state: bool = True,
) -> tuple[list[QueueItem], list[QueueItem], str]:
    try:
        snapshot = load_joblist_snapshot(path, restore_active_state=restore_active_state)
    except OSError as exc:
        return [], [], str(exc)
    return snapshot.candidates, snapshot.queue_items, ""


@contextmanager
def joblist_transaction(path: Path):
    """Hold the sidecar lock across a fresh read, mutation and atomic replace."""
    with json_file_lock(path):
        yield load_joblist_snapshot(path, restore_active_state=False)


def save_joblist_state(
    candidates: list[QueueItem],
    queue_items: list[QueueItem],
    path: str | Path = JOBLIST_PATH,
    *,
    expected_revision: str | None = None,
    transaction: JoblistSnapshot | None = None,
) -> str:
    """Save a complete queue. Detached editors must pass the revision they loaded."""
    target = Path(path)
    if transaction is None:
        with joblist_transaction(target) as locked:
            return save_joblist_state(
                candidates, queue_items, target, expected_revision=expected_revision, transaction=locked,
            )
    if expected_revision is not None:
        _require_revision(transaction.revision, expected_revision)
    seen: set[str] = set()

    def encode(key, items):
        rows = []
        for index, item in enumerate(items):
            row = {**transaction.extra_fields.get(item.item_id, {}), **queue_item_to_json(item)}
            _validate_row(row, f"{key}[{index}]", seen)
            rows.append(row)
        return rows

    payload = {
        **transaction.payload,
        "candidates": encode("candidates", candidates),
        "queue_items": encode("queue_items", queue_items),
    }
    if payload == transaction.payload:
        _require_revision(_revision(_read_bytes(target)), transaction.revision)
        return transaction.revision
    return atomic_write_json(target, payload, retry_busy=True, expected_revision=transaction.revision)


__all__ = [
    "QUEUE_ITEM_FIELD_NAMES",
    "InvalidJoblist",
    "JoblistConflict",
    "JoblistSnapshot",
    "atomic_write_json",
    "joblist_transaction",
    "load_joblist_snapshot",
    "load_joblist_state",
    "queue_item_from_json",
    "queue_item_to_json",
    "save_joblist_state",
]
