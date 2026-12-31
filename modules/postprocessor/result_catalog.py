"""Qt-free result classification, catalog, and lightweight preview helpers."""

from __future__ import annotations

import codecs
import csv
import os
import posixpath
import zipfile
import zlib
from bisect import bisect_right
from collections import deque
from collections.abc import Generator, Iterable, Iterator, Mapping
from contextlib import closing
from dataclasses import dataclass, field
from io import TextIOWrapper
from itertools import chain, islice
from operator import itemgetter
from pathlib import Path
from typing import BinaryIO
from xml.etree import ElementTree

from .result_assets import (
    ASSET_MANIFEST_NAME,
    INCOMPLETE_OUTPUT_MARKER,
    is_incomplete_output,
    resolve_group_member_asset,
)

REPORT_DESCRIPTIONS = {
    ".rpt": ("Abaqus 报告", "按原始列距查看导出的数据报告"),
    ".sta": ("求解状态", "分析步、增量与求解状态"),
    ".msg": ("求解消息", "迭代过程、警告和诊断消息"),
    ".dat": ("求解数据", "模型检查、求解信息和打印输出"),
}
TABLE_SUFFIXES = frozenset({".csv", ".tsv", ".xlsx"})
TEXT_SUFFIXES = frozenset({".json", ".ndjson", ".log", ".rpy", ".txt", *REPORT_DESCRIPTIONS})

VARIABLE_LABELS = {
    "PILE_U_MAG": "桩身位移大小",
    "PILE_CON_S_MISES": "桩身混凝土 Mises 应力",
    "PILE_STEEL_S_MISES": "钢管/型钢 Mises 应力",
    "PILE_CON_DAMAGET": "桩身混凝土拉伸损伤",
    "PILE_CON_DAMAGEC": "桩身混凝土压缩损伤",
    "SOIL_PEEQ_XZ": "土体等效塑性应变切片",
    "SOIL_PEMAG_XZ": "土体塑性应变大小切片",
    "SOIL_S33_XZ": "土体竖向应力切片",
    "SOIL_S_MISES_XZ": "土体 Mises 应力切片",
    "REBAR_LONG_S_MISES_UNDEFORMED": "纵筋 Mises 应力",
    "REBAR_LONG_S11_UNDEFORMED": "纵筋轴向应力 S11",
}

FILE_DESCRIPTIONS = {
    "region_values.csv": ("所选对象内力", "按实例、单元、积分点和帧保存；单位沿用模型，方法和面积约定见 convention 列与 manifest.json"),
    "summary.xlsx": ("综合汇总", "推荐入口：可直接在 Excel 中查看主要数据表"),
    "timeline_alignment.csv": ("荷载与位移", "Step、帧号、增量与总时间的对照表"),
    "load_point_raw.csv": ("荷载与位移", "加载点的原始荷载和位移全过程"),
    "load_resistance_processed.csv": (
        "荷载分担",
        "桩顶反力、根键承载力、桩侧摩阻与平衡余量（kN）。缺项原因见新版表的 ContactHistoryDetail 列",
    ),
    "contact_history_raw.csv": (
        "根键历程输出",
        "从 ODB History Output 对齐到加载帧的根键和桩—土接触原始有符号力，单位 N",
    ),
    "contact_history_sources.json": (
        "配置和说明",
        "根键与桩—土接触历程列对应的 Abaqus History Output 来源",
    ),
    "load_resistance_notes.json": (
        "荷载分担",
        "处理后荷载分担表的单位、符号约定、计算公式和使用注意事项",
    ),
    "load_resistance_sharing.png": (
        "荷载分担",
        "桩顶、各层根键合力、桩侧摩阻及其余承载分量曲线",
    ),
    "damage_scan.csv": ("模型状态与损伤", "损伤变量随正式加载过程的扫描结果"),
    "pile_total_axial_force_time_aligned.csv": (
        "桩轴力",
        "桩身总轴力：混凝土/钢管自由体力与纵筋轴力之和",
    ),
    "pile_total_force_moment_time_aligned.csv": (
        "桩弯矩",
        "桩身总弯矩沿深度分布，包含混凝土/钢管、纵筋及合计值",
    ),
    "pile_bending_moment_maxima.csv": (
        "桩弯矩",
        "各加载帧的最大弯矩及其所在深度",
    ),
    "concrete_axial_force_time_aligned.csv": (
        "桩轴力",
        "混凝土/钢管自由体轴力沿深度分布",
    ),
    "rebar_section_diagnostics.csv": (
        "桩轴力",
        "每个 Free Body Cut 的纵筋截面力、交叉单元数量及轴力平衡诊断",
    ),
    "freebody_last_raw.csv": ("桩轴力", "自由体切片原始结果"),
    "rebar_element_stress_force_timehistory.csv": (
        "钢筋结果",
        "逐钢筋单元的应力、轴力及时间历程，文件通常较大",
    ),
    "rebar_force_by_element_level_timehistory.csv": (
        "钢筋结果",
        "按钢筋单元高度汇总的轴力时间历程",
    ),
    "rebar_metadata.json": ("钢筋结果", "钢筋材料、截面及空间范围说明"),
    "metadata.json": ("配置和说明", "本次 ODB、Step、帧和集合等提取说明"),
    "job_config.json": ("配置和说明", "本次提取使用的完整任务配置"),
    "host_postprocess_manifest.json": ("配置和说明", "宿主机后处理生成文件清单"),
    "abaqus_worker.log": ("运行日志", "该 ODB 的 Abaqus 提取日志"),
}

RECOMMENDED_NAMES = {
    "summary.xlsx",
    "region_values.csv",
    "load_point_raw.csv",
    "load_resistance_processed.csv",
    "load_resistance_sharing.png",
    "pile_total_axial_force_time_aligned.csv",
    "pile_total_force_moment_time_aligned.csv",
    "pile_bending_moment_maxima.csv",
}

SECTION_TABS = (
    ("common", "常用"),
    ("data", "数据"),
    ("plots", "曲线图"),
    ("contours", "云图"),
    ("animations", "动画"),
    ("info", "说明与日志"),
    ("all", "全部"),
)


@dataclass(frozen=True)
class ResultRecord:
    path: Path
    use_case: str
    description: str
    recommended: bool = False
    section: str = ""
    size: int = -1
    mtime_ns: int = 0
    error: str = ""
    internal: bool = False
    is_directory: bool = False


def index_diagnostic_record(database: Path, metadata: Mapping[str, str]) -> ResultRecord:
    """Describe an already validated batch index without opening it again."""
    try:
        info = database.stat()
        size, modified = info.st_size, info.st_mtime_ns
    except OSError:
        size, modified = -1, 0
    return ResultRecord(
        database, "内部索引",
        f"时间目录结果索引；schema={metadata.get('schema_version', '未知')}，"
        f"记录={metadata.get('record_count', '未知')}，刷新={metadata.get('updated_at', '未知')}",
        section="info", size=size, mtime_ns=modified, internal=True,
    )


def _variable_from_path(path: Path) -> str:
    upper_parts = [part.upper() for part in path.parts]
    upper_stem = path.stem.upper()
    for variable in VARIABLE_LABELS:
        if variable in upper_parts or upper_stem.startswith(variable):
            return variable
    return ""


def classify_result(path: Path) -> ResultRecord:
    """Translate an internal result filename into a user-facing purpose."""

    name = path.name.casefold()
    if name in FILE_DESCRIPTIONS:
        use_case, description = FILE_DESCRIPTIONS[name]
        return ResultRecord(path, use_case, description, name in RECOMMENDED_NAMES)

    suffix = path.suffix.casefold()
    parents = {part.casefold() for part in path.parts}
    if suffix == ".gif" or "animations" in parents:
        variable_label = VARIABLE_LABELS.get(_variable_from_path(path), "场变量")
        return ResultRecord(
            path,
            "动画",
            f"{variable_label}的完整正式加载过程动画",
            True,
        )
    if suffix == ".png" and "plots" in parents:
        if "load_resistance" in name:
            return ResultRecord(path, "荷载分担", "桩顶、根键、桩侧摩阻及其余承载分量曲线", True)
        if "axial_force" in name:
            return ResultRecord(path, "桩轴力", "桩身轴力沿深度分布曲线", True)
        if "bending_moment" in name:
            return ResultRecord(path, "桩弯矩", "桩身弯矩沿深度分布曲线", True)
        return ResultRecord(path, "曲线图", "后处理生成的结果曲线", True)
    if suffix == ".png" and (
        "frames" in parents
        or "contours" in parents
        or "frames_transparent" in parents
        or "contours_transparent" in parents
    ):
        variable_label = VARIABLE_LABELS.get(_variable_from_path(path), "场变量")
        transparent = any(part.endswith("_transparent") for part in parents)
        kind = "透明背景云图" if transparent else "Abaqus 原始云图"
        return ResultRecord(path, "云图", f"{variable_label}；{kind}")
    if suffix in REPORT_DESCRIPTIONS:
        return ResultRecord(path, *REPORT_DESCRIPTIONS[suffix])
    if suffix == ".tsv":
        return ResultRecord(path, "其他表格数据", "制表符分隔的 TSV 数据")
    if suffix == ".csv":
        key = path.stem.upper()
        if key in VARIABLE_LABELS:
            return ResultRecord(path, "逐帧极值", VARIABLE_LABELS[key] + "的原始视口最小值和最大值", True)
        if key == "H_CAREA" and "history_output" in parents:
            return ResultRecord(path, "接触历程", "CAREA 各接触区域的原始采样时间与接触面积", True)
        if key.startswith("H_CF") and "history_output" in parents:
            return ResultRecord(path, "接触历程", key[2:] + " 各接触区域的原始时间与数值", True)
        if "rebar" in parents:
            return ResultRecord(path, "钢筋结果", "钢筋应力、内力或高度汇总数据")
        if "freebody" in parents:
            return ResultRecord(path, "桩轴力与弯矩", "自由体切片及桩身内力数据")
        if "data" in parents:
            return ResultRecord(path, "荷载与位移", "加载历程或帧对照数据")
        return ResultRecord(path, "其他表格数据", "可用 Excel 打开的 CSV 数据")
    if suffix == ".xlsx":
        return ResultRecord(path, "综合汇总", "可直接使用的 Excel 工作簿", True)
    if suffix in {".json", ".ndjson"}:
        return ResultRecord(path, "配置和说明", "配置、元数据或处理清单")
    if suffix in {".log", ".rpy", ".txt"}:
        return ResultRecord(path, "运行日志", "运行记录或诊断信息")
    if suffix in {".png", ".jpg", ".jpeg"}:
        return ResultRecord(path, "其他图片", "结果图片")
    return ResultRecord(path, "其他文件", "未分类的辅助文件")


def collect_result_records(scope: Path) -> list[ResultRecord]:
    if not scope.is_dir() or is_incomplete_output(scope):
        return []
    records = []
    for directory, children, files in os.walk(scope):
        if INCOMPLETE_OUTPUT_MARKER in files:
            children.clear()
            continue
        records.extend(
            classify_result(Path(directory) / name)
            for name in files
            if not (name.casefold().startswith(".abatool-export-") and name.casefold().endswith(".part"))
        )
    return sorted(
        records,
        key=lambda record: (
            not record.recommended,
            record.use_case.casefold(),
            record.path.name.casefold(),
            str(record.path).casefold(),
        ),
    )


def shared_assets_for_scope(scope: Path) -> list[Path]:
    """Resolve shared ODB data referenced by one group member or batch."""

    candidates: list[Path] = []
    direct = resolve_group_member_asset(scope)
    if direct is not None:
        candidates.append(direct)
    elif scope.is_dir():
        try:
            children = [path for path in scope.iterdir() if path.is_dir()]
        except OSError:
            children = []
        for child in children:
            resolved = resolve_group_member_asset(child)
            if resolved is not None:
                candidates.append(resolved)
    unique: dict[str, Path] = {}
    for candidate in candidates:
        unique[os.path.normcase(str(candidate.resolve()))] = candidate.resolve()
    return list(unique.values())


def collect_shared_asset_records(scope: Path) -> list[ResultRecord]:
    records: list[ResultRecord] = []
    seen: set[str] = set()
    for asset in shared_assets_for_scope(scope):
        for record in collect_result_records(asset):
            if record.path.name == ASSET_MANIFEST_NAME:
                continue
            key = os.path.normcase(str(record.path.resolve()))
            if key in seen:
                continue
            seen.add(key)
            try:
                stat = record.path.stat()
                size = stat.st_size
                mtime_ns = stat.st_mtime_ns
            except OSError:
                size = -1
                mtime_ns = 0
            records.append(
                ResultRecord(
                    record.path,
                    record.use_case,
                    record.description + "（ODB 公共数据）",
                    record.recommended,
                    result_section(record),
                    size,
                    mtime_ns,
                )
            )
    return records


def result_section(record: ResultRecord) -> str:
    """Return the primary horizontal-tab section for one result."""

    if record.section:
        return record.section
    suffix = record.path.suffix.casefold()
    parents = {part.casefold() for part in record.path.parts}
    if suffix == ".gif" or "animations" in parents:
        return "animations"
    if suffix in {".png", ".jpg", ".jpeg"} and "plots" in parents:
        return "plots"
    if suffix == ".png" and any(
        folder in parents
        for folder in (
            "frames",
            "contours",
            "frames_transparent",
            "contours_transparent",
        )
    ):
        return "contours"
    if suffix in TABLE_SUFFIXES:
        return "data"
    if suffix in TEXT_SUFFIXES:
        return "info"
    if suffix in {".png", ".jpg", ".jpeg"}:
        return "plots"
    return "other"


def record_matches_section(record: ResultRecord, section: str) -> bool:
    if section == "common":
        return record.recommended
    if section == "all":
        return True
    return result_section(record) == section


def format_file_size(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024.0 or unit == "TB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024.0
    return f"{size} B"


def preview_row_limit(path: Path) -> int:
    try:
        size = path.stat().st_size
    except OSError:
        return 12
    if size <= 1024 * 1024:
        return 50
    if size <= 20 * 1024 * 1024:
        return 25
    return 12


def _bom_encoding(prefix: bytes) -> str | None:
    # UTF-32 LE starts with the same two bytes as UTF-16 LE.
    if prefix.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
        return "utf-32"
    if prefix.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return "utf-16"
    if prefix.startswith(codecs.BOM_UTF8):
        return "utf-8-sig"
    return None


@dataclass
class CsvRowIndex:
    """Sparse data-record boundaries for one file revision and decoder."""

    marks: list[tuple[int, int]] = field(default_factory=list)
    interval: int = 512

    def resume(self, stream: TextIOWrapper, offset: int) -> int:
        end = bisect_right(self.marks, offset, key=itemgetter(0))
        if not end:
            return 0
        row, cookie = self.marks[end - 1]
        stream.seek(cookie)
        return row

    def sample(self, stream: TextIOWrapper, row: int) -> None:
        if row - (self.marks[-1][0] if self.marks else 0) < self.interval:
            return
        # Use opaque text cookies, never offsets computed from physical line lengths.
        if len(self.marks) >= 1024:
            self.marks = self.marks[1::2]
            self.interval *= 2
            return
        self.marks.append((row, stream.tell()))


def _csv_numeric_tail(
    lines: Iterator[str], size: int, stream: TextIOWrapper, index: CsvRowIndex, delimiter: str,
    preceding: deque[tuple[int, list[list[str]]]] | None,
) -> tuple[list[list[str]], int]:
    """Delay splitting plain records until we know which pages are needed."""
    keep = (preceding.maxlen or 0) if preceding is not None else 0
    recent: deque[str | list[str]] = deque(maxlen=size * (keep + 1))
    field_limit = csv.field_size_limit()
    count = 0
    next_mark = (index.marks[-1][0] if index.marks else 0) + index.interval
    for line in lines:
        # A short unquoted physical line is one complete record. For anything
        # else let csv.reader consume continuations and enforce field limits,
        # including in the discarded prefix.
        if '"' in line or len(line) > field_limit:
            recent.append(next(csv.reader(chain((line,), lines), delimiter=delimiter)))
        else:
            recent.append(line)
        count += 1
        if count >= next_mark:
            index.sample(stream, count)
            next_mark = count + index.interval

    last = max(0, (count - 1) // size * size)
    start = max(0, last - keep * size)
    # The ring can start partway through a page when the last page is short.
    records = islice(recent, start - (count - len(recent)), None)
    rows = [next(csv.reader((row,), delimiter=delimiter)) if isinstance(row, str) else row for row in records]
    if preceding is not None:
        for number in range(max(size, start), last, size):
            preceding.append((number, rows[number - start:number - start + size]))
    return rows[last - start:], last


def _csv_rows(
    lines: Iterator[str], max_rows: int, offset: int | None,
    preceding: deque[tuple[int, list[list[str]]]] | None = None,
    *, stream: TextIOWrapper, delimiter: str, index: CsvRowIndex | None = None, mostly_plain: bool = False,
) -> tuple[list[str], list[list[str]], int]:
    reader = csv.reader(lines, delimiter=delimiter)
    headers = next(reader, [])
    if offset is not None:
        start = index.resume(stream, offset) if index and offset else 0
        while index and offset - start >= index.interval:
            if next(islice(reader, index.interval - 1, index.interval), None) is None:
                return headers, [], offset
            start += index.interval
            index.sample(stream, start)
        skip = offset - start
        return headers, list(islice(reader, skip, skip + max_rows)), offset
    if index and mostly_plain and max_rows:
        rows, start = _csv_numeric_tail(lines, max_rows, stream, index, delimiter, preceding)
        return headers, rows, start
    # Advance in logical records, including quoted line breaks.
    rows = list(islice(reader, max_rows))
    start = 0
    while rows and len(rows) == max_rows:
        if index:
            index.sample(stream, start + max_rows)
        following = list(islice(reader, max_rows))
        if not following:
            break
        if preceding is not None and start:
            preceding.append((start, rows))
        rows = following
        start += max_rows
    return headers, rows, start


def read_csv_preview(path: Path, max_rows: int = 50) -> tuple[list[str], list[list[str]]]:
    headers, rows, _ = read_csv_page(path, max_rows, 0)
    return headers, rows


def read_csv_page(
    path: Path, max_rows: int, offset: int | None,
    preceding: deque[tuple[int, list[list[str]]]] | None = None,
    indexes: dict[str, CsvRowIndex] | None = None,
) -> tuple[list[str], list[list[str]], int]:
    """Read CSV or TSV data records excluding the header. None seeks the last page."""
    delimiter = "\t" if path.suffix.casefold() == ".tsv" else ","

    def read(stream: TextIOWrapper, codec: str, *, transcode: bool = False):
        index = indexes.setdefault(codec, CsvRowIndex()) if indexes is not None else None
        # TextIOWrapper.__next__ disables tell(). readline keeps the decoder
        # state available at each complete csv.reader record, even across CR/LF.
        lines = iter(stream.readline, "") if index else stream
        decoded = (line.encode("latin-1").decode(codec) for line in lines) if transcode else lines
        return _csv_rows(decoded, max_rows, offset, preceding if codec != "gb18030" else None,
                         stream=stream, delimiter=delimiter, index=index, mostly_plain=mostly_plain)

    with path.open("rb") as raw:
        sample = raw.peek(4)
        encoding = _bom_encoding(sample[:4])
        # This hint only picks a parser. Dense quoting is faster with one
        # persistent reader. Every quoted line is parsed in either branch.
        mostly_plain = offset is None and sample.count(b'"') < max(sample.count(b'\n'), sample.count(b'\r'))
        if encoding:
            with TextIOWrapper(raw, encoding=encoding, newline="") as stream:
                return read(stream, encoding)

        # Latin-1 maps bytes one-to-one. Split only at CR/LF and decode the
        # physical lines that csv.reader actually requests, including quoted
        # multiline fields. Bytes beyond the preview cannot change its encoding.
        with TextIOWrapper(raw, encoding="latin-1", newline="") as lines:
            try:
                return read(lines, "utf-8", transcode=True)
            except UnicodeDecodeError:
                # An earlier page without a BOM can be valid UTF-8 even if a
                # later record forces GB18030. Never reuse a speculative decode.
                if preceding is not None:
                    preceding.clear()
                lines.seek(0)
                return read(lines, "gb18030", transcode=True)


def _decode_excerpt(prefix: bytes, truncated: bool, tail: bytes = b"") -> tuple[str, str]:
    """Decode both windows with the same encoding, without joining partial rows."""
    encoding = _bom_encoding(prefix)

    def decode(codec: str, unit: int = 1) -> tuple[str, str]:
        # A bounded preview may end partway through the final character.
        head = codecs.getincrementaldecoder(codec)().decode(prefix, final=not truncated)
        if not tail:
            return head, ""
        # Skip the first (possibly partial) line. A CR or LF is never inside
        # a multibyte UTF-8 or GB18030 character. Wide input must stay aligned.
        bom = prefix[:unit] if unit > 1 else b""
        byteorder = "little" if bom in (codecs.BOM_UTF16_LE, codecs.BOM_UTF32_LE) else "big"
        cr = (13).to_bytes(unit, byteorder)
        lf = (10).to_bytes(unit, byteorder)
        for offset in range(0, len(tail), unit):
            marker = tail[offset:offset + unit]
            if marker in (cr, lf):
                start = offset + unit
                if marker == cr and tail.startswith(lf, start):
                    start += unit
                return head, (bom + tail[start:]).decode(codec)
        return head, ""

    if encoding:
        return decode(encoding, {"utf-16": 2, "utf-32": 4}.get(encoding, 1))
    try:
        return decode("utf-8")
    except UnicodeDecodeError:
        return decode("gb18030")


def read_text_preview(path: Path, max_bytes: int) -> tuple[str, bool]:
    with path.open("rb") as stream:
        content = stream.read(max_bytes + 1)
    truncated = len(content) > max_bytes
    return _decode_excerpt(content[:max_bytes], truncated)[0], truncated


def read_report_preview(path: Path, max_bytes: int) -> tuple[str, bool, str]:
    """Bound reads even for multi-GB reports. Retain complete lines at the end."""
    with path.open("rb") as stream:
        prefix = stream.read(max_bytes + 1)
        truncated = len(prefix) > max_bytes
        tail = b""
        if truncated:
            limit = min(max_bytes, 64 * 1024)
            size = stream.seek(0, os.SEEK_END)
            # Align the beginning for UTF-16 and UTF-32 in either byte order.
            stream.seek((max(0, size - limit) + 3) // 4 * 4)
            tail = stream.read(limit)
    head, ending = _decode_excerpt(prefix[:max_bytes], truncated, tail)
    if "\x00" in head or "\x00" in ending:
        raise ValueError("文件含有二进制数据")
    return head, truncated, ending


def _excel_column_index(reference: str) -> int:
    # The last cell of every skipped row contributes to the preview width.
    if len(reference) > 1 and "A" <= reference[0] <= "Z" and reference[1].isdigit():
        return ord(reference[0]) - ord("A")
    letters = ""
    for character in reference:
        if not character.isalpha():
            break
        letters += character.upper()
    index = 0
    for character in letters:
        index = index * 26 + ord(character) - ord("A") + 1
    return max(index - 1, 0)


def _excel_column_name(index: int) -> str:
    name = ""
    value = index + 1
    while value:
        value, remainder = divmod(value - 1, 26)
        name = chr(ord("A") + remainder) + name
    return name


def _read_preview_shared_strings(
    archive: zipfile.ZipFile, required: set[int], main_ns: str
) -> dict[int, str]:
    """Retain only strings used by the preview, releasing each parsed XML item."""
    if not required:
        return {}
    found: dict[int, str] = {}
    with archive.open("xl/sharedStrings.xml") as stream, closing(_xml_items(stream, main_ns, "sst")) as items:
        index = 0
        string_tag = f"{{{main_ns}}}si"
        for item in items:
            if item.tag != string_tag:
                continue
            if index in required:
                found[index] = "".join(node.text or "" for node in item.iter(f"{{{main_ns}}}t"))
            index += 1
            if len(found) == len(required):
                return found
    missing = min(required.difference(found))
    raise ValueError(f"预览单元格引用的共享文本不存在：{missing}")


class WorksheetUnavailable(ValueError):
    """A requested worksheet is no longer a visible data sheet."""


class NoVisibleWorksheet(ValueError):
    """A workbook catalog contains no visible data worksheets."""


@dataclass
class WorkbookPreview:
    worksheets: list[str]
    selected: str | None
    headers: list[str]
    rows: list[list[str]]
    row_offset: int = 0


def _visible_worksheets(archive: zipfile.ZipFile, main_ns: str) -> dict[str, str]:
    rel_ns = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    package_rel_ns = "http://schemas.openxmlformats.org/package/2006/relationships"
    catalog = "xl/workbook.xml"
    links = "xl/_rels/workbook.xml.rels"
    if catalog not in archive.namelist() and links not in archive.namelist():
        # Older single-part exports have sheet1.xml without a named sheet catalog.
        archive.getinfo("xl/worksheets/sheet1.xml")
        return {}
    workbook = ElementTree.fromstring(archive.read(catalog))
    relationships = ElementTree.fromstring(archive.read(links))
    by_id = {r.get("Id"): r for r in relationships.findall(f"{{{package_rel_ns}}}Relationship")}
    visible = {}
    for sheet in workbook.findall(f"{{{main_ns}}}sheets/{{{main_ns}}}sheet"):
        if sheet.get("state", "visible") != "visible":
            continue
        link = by_id.get(sheet.get(f"{{{rel_ns}}}id"))
        if link is None:
            raise ValueError("工作表缺少对应的工作簿关系。")
        if link.get("Type", f"{rel_ns}/worksheet") != f"{rel_ns}/worksheet":
            continue
        target = link.get("Target", "")
        if not target or link.get("TargetMode", "Internal") != "Internal" or "\\" in target:
            raise ValueError("工作表关系未指向工作簿内的有效部件。")
        part = posixpath.normpath(target[1:] if target.startswith("/") else posixpath.join("xl", target))
        if part.startswith(("../", "/")) or part in (".", ".."):
            raise ValueError("工作表关系超出工作簿范围。")
        name = sheet.get("name")
        if not name or name in visible:
            raise ValueError("工作表名称缺失或重复。")
        visible[name] = part
    if not visible:
        raise NoVisibleWorksheet("该工作簿没有可预览的可见数据工作表。")
    return visible


_XML_BLOCK = 16 * 1024
_PREVIOUS_PAGES = 12
_WorksheetWindow = tuple[int, int, list[ElementTree.Element | None]]


@dataclass
class _WorksheetReadAhead:
    """Per-request XML work budget. Only decoded pages survive the request."""

    blocks: int = 0
    stop_at: int | None = None
    previous: deque[tuple[int, _WorksheetWindow]] = field(default_factory=lambda: deque(maxlen=_PREVIOUS_PAGES))

    def remember(self, window: _WorksheetWindow) -> None:
        _, width, rows = window
        self.previous.append((self.blocks, window))
        # Only extend the original three-page history for compact tables.
        # The block count also bounds the extra retention for large inline strings.
        while len(self.previous) > 3 and (
            self.blocks - self.previous[0][0] >= 16 or (width + 1) * (len(rows) - 1) * len(self.previous) > 16_384
        ):
            self.previous.popleft()

    def limit_forward_reads(self) -> None:
        # Spend at most one more block per MiB already parsed, capped at 64 KiB.
        # For short reads only drain complete rows in the current block.
        self.stop_at = self.blocks + min(4, self.blocks // 64)


def _xml_items(
    stream: BinaryIO, main_ns: str, part: str, budget: _WorksheetReadAhead | None = None,
) -> Generator[ElementTree.Element]:
    """Yield complete worksheet rows or shared strings without per-cell Python events."""
    # Keep a reference to the document element while the native TreeBuilder
    # is still parsing. The wrapper is never fed to the XML parser, so the
    # declaration, namespaces and single-root checks apply to the original XML.
    tree = ElementTree.TreeBuilder()
    document = tree.start("preview", {})
    parser = ElementTree.XMLParser(target=tree)
    root_tag = f"{{{main_ns}}}{part}"
    data_tag = f"{{{main_ns}}}sheetData"
    parent = None
    while True:
        if budget is not None and budget.stop_at is not None and budget.blocks >= budget.stop_at:
            return
        block = stream.read(_XML_BLOCK)
        if block:
            if budget is not None:
                budget.blocks += 1
            parser.feed(block)
        else:
            tree.end("preview")
            parser.close()
        if len(document) == 0:
            continue
        root = document[0]
        if parent is None:
            if root.tag != root_tag:
                if part == "worksheet":
                    raise ValueError("所选工作表的内容不是数据工作表。")
                raise ValueError("工作簿共享文本表无效。")
            if part == "worksheet":
                parent = root.find(data_tag)
                if parent is None:
                    if not block:
                        return
                    continue
                dimension = root.find(f"{{{main_ns}}}dimension")
                if dimension is not None:
                    yield dimension
            else:
                parent = root
        # A sibling proves that the preceding element is closed. A block
        # boundary alone proves nothing, even in the middle of rich text.
        done = not block or (parent is not root and root[-1] is not parent)
        count = len(parent) if done else len(parent) - 1
        if count > 0:
            complete = parent[:count]
            del parent[:count]
            yield from complete
            del complete
        if done:
            return


def _worksheet_window(
    items: Iterable[ElementTree.Element], main_ns: str, max_rows: int, offset: int | None,
    preceding: _WorksheetReadAhead | None = None, *, last: int = 0, maximum_column: int = 0,
) -> tuple[list[ElementTree.Element | None], int, int]:
    """Keep the requested window and optionally a bounded tail for back navigation."""
    start = offset or 0
    # Explicit API pages include one lookahead row. Only retain the prefix
    # close to the target. A last-page request does not know the target yet.
    page_size = max_rows if offset is None else max_rows - 1
    if offset and preceding is not None:
        start = max(0, offset - _PREVIOUS_PAGES * page_size)
    rows: list[ElementTree.Element | None] = []
    cell_tag = f"{{{main_ns}}}c"
    dimension_tag = f"{{{main_ns}}}dimension"
    row_tag = f"{{{main_ns}}}row"
    for node in items:
        if node.tag == dimension_tag:
            maximum_column = _excel_column_index(node.get("ref", "A1").split(":")[-1])
        if node.tag != row_tag:
            continue
        number = int(node.get("r", last + 1))
        if not last < number <= 1_048_576:
            raise ValueError("工作表行号无效或顺序错误。")
        last = number
        # Some exporters omit dimension. Remember column positions even when
        # discarding earlier rows, without resolving their shared strings.
        if len(node) and node[-1].tag == cell_tag and (ref := node[-1].get("r")):
            maximum_column = max(maximum_column, _excel_column_index(ref))
        else:
            col = -1
            for cell in node.findall(cell_tag):
                ref = cell.get("r")
                col = _excel_column_index(ref) if ref else col + 1
                maximum_column = max(maximum_column, col)
        if number <= start:
            continue
        if (offset is None or start < offset) and number > start + page_size:
            # Match the normal offset reader's one-row lookahead, including
            # columns first encountered at the start of the next page.
            if (preceding is not None and start and number == start + page_size + 1
                    and len(rows) == page_size and (maximum_column + 1) * page_size <= 16_384):
                preceding.remember((start, maximum_column, rows + [node]))
            start = ((number - 1) // page_size) * page_size
            if offset is not None:
                start = min(start, offset)
            rows.clear()
        # Jump gaps arithmetically, even if the last cell is on row 1048576.
        if number > start + len(rows) + 1:
            rows.extend([None] * (min(number - 1 - start, max_rows) - len(rows)))
        if len(rows) < max_rows:
            rows.append(node)
        if offset is not None and len(rows) == max_rows:
            break
    if offset is not None and start < offset:
        return [], maximum_column, offset
    return rows, maximum_column, start


def _following_windows(
    items: Iterator[ElementTree.Element], main_ns: str, limit: int, window: _WorksheetWindow,
) -> Iterator[_WorksheetWindow]:
    """Reuse the same XML cursor, with a separate limit on optional reads."""
    start, width, rows = window
    for page in range(1, 9):
        if len(rows) != limit or rows[-1] is None or (width + 1) * (limit - 1) * page > 16_384:
            return
        start += limit - 1
        try:
            # The first row of this page was the previous page's lookahead.
            rows, width, _ = _worksheet_window(
                chain((rows[-1],), items), main_ns, limit, start,
                last=start, maximum_column=width,
            )
        except (ValueError, OSError, ElementTree.ParseError, zipfile.BadZipFile, EOFError, zlib.error):
            # The requested page was complete before these optional reads.
            # A damaged later block must still fail on a direct visit.
            return
        if len(rows) != limit or (width + 1) * (limit - 1) * page > 16_384:
            return
        yield start, width, rows


def _worksheet_values(
    nodes: list[ElementTree.Element | None], maximum_column: int, main_ns: str,
    archive: zipfile.ZipFile | None, shared_strings: dict[int, str],
) -> tuple[list[str], list[list[str]]]:
    preview_cells: list[dict[int, str | int]] = []
    required_strings: set[int] = set()
    for node in nodes:
        values: dict[int, str | int] = {}
        if node is not None:
            column = -1
            for cell in node.findall(f"{{{main_ns}}}c"):
                reference = cell.get("r")
                column = _excel_column_index(reference) if reference else column + 1
                maximum_column = max(maximum_column, column)
                value: str | int = cell.findtext(f"{{{main_ns}}}v") or ""
                if cell.get("t") == "inlineStr":
                    value = "".join(t.text or "" for t in cell.iter(f"{{{main_ns}}}t"))
                elif cell.get("t") == "s" and value:
                    value = int(value)
                    if value < 0:
                        raise ValueError("预览单元格的共享文本编号不能为负数。")
                    required_strings.add(value)
                values[column] = value
        preview_cells.append(values)
    if archive is not None:
        shared_strings.update(_read_preview_shared_strings(archive, required_strings, main_ns))
    for values in preview_cells:
        for column, value in values.items():
            if isinstance(value, int):
                values[column] = shared_strings[value]
    if maximum_column >= 16_384:
        raise ValueError("工作表列号超出 XLSX 范围。")
    column_count = maximum_column + 1 if preview_cells else 0
    headers = [_excel_column_name(index) for index in range(column_count)]
    preview_rows = [
        [values.get(index, "") for index in range(column_count)]
        for values in preview_cells
    ]
    return headers, preview_rows


def read_workbook_preview(
    path: Path, max_rows: int = 50, worksheet: str | None = None, *, row_offset: int | None = 0,
    preceding: list[WorkbookPreview] | None = None, neighbors: list[WorkbookPreview] | None = None,
) -> WorkbookPreview:
    """Read one sheet. Explicit offsets with neighbors include one lookahead in max_rows."""
    main_ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    with zipfile.ZipFile(path) as archive:
        visible = _visible_worksheets(archive, main_ns)
        if worksheet is not None and worksheet not in visible:
            raise WorksheetUnavailable("所选工作表不存在或已隐藏，请重新选择此文件以刷新工作表列表。")
        selected = worksheet if worksheet is not None else next(iter(visible), None)
        sheet_path = visible[selected] if selected is not None else "xl/worksheets/sheet1.xml"
        extra = neighbors if neighbors is not None else preceding if row_offset is None else None
        budget = _WorksheetReadAhead() if extra is not None and row_offset != 0 else None
        with archive.open(sheet_path) as stream, closing(_xml_items(stream, main_ns, "worksheet", budget)) as items:
            nodes, maximum_column, start = _worksheet_window(items, main_ns, max_rows, row_offset, budget)
            shared: dict[int, str] = {}
            headers, rows = _worksheet_values(nodes, maximum_column, main_ns, archive, shared)
            if budget is not None and extra is not None and rows:
                budget.limit_forward_reads()
                previous = (window for _, window in budget.previous)
                following = _following_windows(items, main_ns, max_rows, (start, maximum_column, nodes)) if (
                    row_offset and max_rows > 1
                ) else ()
                for number, width, page_nodes in chain(previous, following):
                    try:
                        # Unavailable shared strings and invalid cells are checked on demand.
                        names, data = _worksheet_values(page_nodes, width, main_ns, None, shared)
                    except (ValueError, KeyError):
                        continue
                    extra.append(WorkbookPreview(list(visible), selected, names, data[:-1], number))
    return WorkbookPreview(list(visible), selected, headers, rows, start)


def read_xlsx_preview(path: Path, max_rows: int = 50) -> tuple[list[str], list[list[str]]]:
    """Return the first worksheet table to the legacy PySide result browser."""
    preview = read_workbook_preview(path, max_rows)
    return preview.headers, preview.rows


__all__ = [
    "FILE_DESCRIPTIONS",
    "RECOMMENDED_NAMES",
    "REPORT_DESCRIPTIONS",
    "SECTION_TABS",
    "TABLE_SUFFIXES",
    "TEXT_SUFFIXES",
    "VARIABLE_LABELS",
    "NoVisibleWorksheet",
    "ResultRecord",
    "WorksheetUnavailable",
    "classify_result",
    "collect_result_records",
    "collect_shared_asset_records",
    "format_file_size",
    "index_diagnostic_record",
    "preview_row_limit",
    "read_csv_page",
    "read_csv_preview",
    "read_report_preview",
    "read_text_preview",
    "read_workbook_preview",
    "read_xlsx_preview",
    "record_matches_section",
    "result_section",
    "shared_assets_for_scope",
]
