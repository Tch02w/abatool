"""Validate the numeric worker's timeline, section tables and exported workbook."""
from __future__ import annotations

import csv
import hashlib
import math
from pathlib import Path
from typing import Any
from zipfile import ZipFile

NUMERIC_DIRECTORIES = ("data", "History_Output", "rebar", "freebody", "plots")
NUMERIC_FILES = ("metadata.json", "summary.xlsx")
TIMELINE = "data/timeline_alignment.csv"
SELECTED = "data/selected_timeline_alignment.csv"
AXIAL = "freebody/pile_total_axial_force_time_aligned.csv"
DIAGNOSTICS = "freebody/rebar_section_diagnostics.csv"
REBAR = "rebar/rebar_element_stress_force_timehistory.csv"


def file_digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def numeric_inventory(root: Path) -> dict[str, dict[str, Any]]:
    """Cover all payload files copied between the persistent cache and an asset."""
    inventory = {}
    paths = [root / name for name in NUMERIC_FILES]
    for name in NUMERIC_DIRECTORIES:
        directory = root / name
        if directory.is_symlink() or directory.is_junction():
            raise ValueError(f"公共数值目录不能重定向：{directory}")
        if directory.is_dir():
            paths.extend(directory.rglob("*"))
    for path in paths:
        if path.is_symlink() or path.is_junction():
            raise ValueError(f"公共数值文件不能重定向：{path}")
        if path.is_file() and not path.name.startswith("~$"):
            inventory[path.relative_to(root).as_posix()] = {
                "size": path.stat().st_size, "sha256": file_digest(path),
            }
    return inventory


def inventory_matches(root: Path, expected: Any) -> bool:
    try:
        return bool(expected) and expected == numeric_inventory(root)
    except (OSError, ValueError):
        return False


def _rows(path: Path):
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        headers = reader.fieldnames or []
        if len(headers) != len(set(headers)):
            raise ValueError(f"{path.name} 列名重复")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"{path.name} 第 {reader.line_num} 行列数不符")
            yield row


def _frame(row):
    step, frame, time = int(row["StepIndex"]), int(row["FrameIndex"]), float(row["TotalTime"])
    if min(step, frame) < 0 or not row["StepName"].strip() or not math.isfinite(time):
        raise ValueError("无效的分析步、帧或时间")
    return step, row["StepName"], frame, time


def _check_tables(root: Path, metadata: dict[str, Any], *, expected_cuts=None) -> dict[str, int]:
    frames = {}
    seen = set()
    for row in _rows(root / TIMELINE):
        index, frame = int(row["SequenceIndex"]), _frame(row)
        if index != len(frames) or (frame[0], frame[2]) in seen:
            raise ValueError(f"时间轴缺帧或重复，序号 {index}")
        frames[index] = frame
        seen.add((frame[0], frame[2]))
    for field in ("canonical_timeline_points", "load_timehistory_points"):
        if field in metadata and int(metadata[field]) != len(frames):
            raise ValueError(f"时间轴与 {field} 记录数不符")
    load_file = root / "data/load_point_raw.csv"
    if "load_timehistory_points" in metadata or load_file.is_file():
        count = 0
        for row in _rows(load_file):
            if int(row["SequenceIndex"]) != count or frames.get(count) != _frame(row):
                raise ValueError("加载点的步帧与完整时间轴不符")
            count += 1
        if count != len(frames):
            raise ValueError("加载点行数与完整时间轴不符")
    selected = list(frames)
    if (root / SELECTED).is_file():
        selected = []
        for row in _rows(root / SELECTED):
            index = int(row["SequenceIndex"])
            if frames.get(index) != _frame(row) or (selected and selected[-1] >= index):
                raise ValueError(f"所选帧与完整时间轴不符，序号 {index}")
            selected.append(index)
    if not selected or metadata.get("selected_sequence_indices", selected) != selected:
        raise ValueError("选择的帧序号与提取记录不符")
    for field in ("timeline_points", "selected_processing_points"):
        if field in metadata and int(metadata[field]) != len(selected):
            raise ValueError(f"已选时间轴与 {field} 记录数不符")
    allowed = set(selected)
    counts = {TIMELINE: len(frames)}
    sharing = root / "History_Output/load_resistance_processed.csv"
    if "load_sharing_coverage" in metadata or sharing.is_file():
        from contextlib import closing

        from .load_sharing import validate_sharing

        with closing(_rows(sharing)) as rows:
            validate_sharing(rows, metadata.get("load_sharing_coverage"), frames)
    if "selected_data" in metadata:
        from .output_selection import validate_selected

        validate_selected(root, metadata, frames)
        return counts
    sections = {}
    for name in (AXIAL, DIAGNOSTICS, REBAR):
        keys = {}
        previous = -1
        elements = set()
        count = 0
        for row in _rows(root / name):
            index = int(row["SequenceIndex"])
            if index not in allowed or ("FrameIndex" in row and _frame(row) != frames[index]):
                raise ValueError(f"{name} 帧 {index} 与时间轴不符")
            if name == REBAR:
                if index < previous:
                    raise ValueError(f"{name} 钢筋帧顺序错误")
                if previous != index:
                    elements.clear()
                    previous = index
                element = row["InstanceName"], int(row["ElementLabel"])
                if not element[0] or element in elements:
                    raise ValueError(f"{name} 帧 {index} 的钢筋单元重复或缺失")
                elements.add(element)
                for field in ("ElementAxialForce_TensionPositive_N", "ElementAxialForce_CompressionPositive_N"):
                    if not math.isfinite(float(row[field])):
                        raise ValueError(f"{name} 钢筋力无效")
            else:
                elevation = float(row["Elevation_mm"])
                key = index, row.get("CutIndex", elevation)
                if key in keys or not math.isfinite(elevation):
                    raise ValueError(f"{name} 帧 {index} 的截面重复或高程无效")
                keys[key] = elevation
            count += 1
        counts[name] = count
        if name == AXIAL:
            sections = keys
        elif name == DIAGNOSTICS and keys != sections:
            raise ValueError("截面诊断与桩身轴力的分析帧或截面不匹配")
    if expected_cuts is not None:
        sequences, count = expected_cuts
        if count <= 0 or len(sections) != count * len(sequences) or any(
            (index, str(cut)) not in sections
            for index in sequences for cut in range(1, count + 1)
        ):
            raise ValueError("截面结果未覆盖全部目标帧和切面")
    targets = metadata.get("freebody_targets")
    if targets:
        if all(str(label).startswith("SEQ") for label in targets):
            if {int(label[3:]) for label in targets} != {key[0] for key in sections}:
                raise ValueError("截面结果与提取的目标帧不符")
        elif "LAST" in targets and selected[-1] not in {key[0] for key in sections}:
            raise ValueError("截面结果缺少选定的末帧")
    return counts


def check_section_tables(root: Path, metadata: dict[str, Any], sequences, cut_count: int) -> None:
    """Verify temporary dependencies before the selected workbook is built."""
    if "selected_data" in metadata or not sequences:
        raise ValueError("缺少工程表截面计算记录")
    _check_tables(root, metadata, expected_cuts=(sequences, cut_count))


def validate_numeric_tables(root: Path, metadata: dict[str, Any]) -> str | None:
    """Read every required row before a publication is allowed to acquire a digest."""
    try:
        counts = _check_tables(root, metadata)
        if "selected_data" in metadata:
            return None
        workbook = root / "summary.xlsx"
        with ZipFile(workbook) as archive:
            if archive.testzip() is not None:
                raise ValueError("工作簿压缩数据损坏")
        # Keep the control-plane startup independent of spreadsheet imports.
        from openpyxl import load_workbook

        book = load_workbook(workbook, read_only=True, data_only=True)
        try:
            if "Summary" not in book.sheetnames:
                raise ValueError("工作簿缺少 Summary")
            for title, name in (("Timeline", TIMELINE), ("Pile_Axial", AXIAL),
                                ("Rebar_Cut_Diagnostics", DIAGNOSTICS)):
                sheet = book[title]
                rows = sheet.iter_rows(values_only=True)
                header = next(rows, ())
                if "SequenceIndex" not in header:
                    raise ValueError(f"工作表 {title} 缺少帧序号")
                sequence = header.index("SequenceIndex")
                count = 0
                for values, record in zip(rows, _rows(root / name), strict=True):
                    if values[sequence] != int(record["SequenceIndex"]):
                        raise ValueError(f"工作表 {title} 帧序号与 CSV 不符")
                    count += 1
                if count != counts[name]:
                    raise ValueError(f"工作表 {title} 的表头或行数与 CSV 不符")
        finally:
            book.close()
    except Exception as exc:
        # Malformed ZIP members and OOXML can raise several parser-specific errors.
        return f"公共数值表或工作簿无效：{exc}"
    return None
