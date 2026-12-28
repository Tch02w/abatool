"""Variable-level output plans. A missing plan preserves the original full workflow."""

from __future__ import annotations

import csv
import json
import math
import shutil
from pathlib import Path

from .render_integrity import FIELD_SETS

UNITS = {"U": "mm", "UR": "rad", "RF": "N", "RM": "Nmm"}
COMPONENTS = {
    f"{v}{i}": f"{v}{i}_{unit}" for v, unit in UNITS.items() for i in (1, 2, 3)
}
HISTORIES = {f"H_{v}{i}" for v in ("CFN", "CFS", "CFT") for i in ("1", "2", "3", "M")}
ENGINEERING = {
    "AXIAL": ("Pile_Axial", "freebody/pile_total_axial_force_time_aligned.csv"),
    "MOMENT": ("Pile_Moment", "freebody/pile_total_force_moment_time_aligned.csv"),
    "REBAR": ("Rebar_Depth", "rebar/rebar_force_by_element_level_timehistory.csv"),
    "LOAD_SHARING": ("Load_Sharing", "History_Output/load_resistance_processed.csv"),
}
DATA = set(COMPONENTS) | HISTORIES | set(ENGINEERING) | set(FIELD_SETS) | {"FULL"}
TIME = (
    "SequenceIndex",
    "StepIndex",
    "StepName",
    "FrameIndex",
    "IncrementNumber",
    "StepTime",
    "TotalTime",
)


def normalize_selection(value):
    valid = {"data": DATA, "staticFields": FIELD_SETS, "animationFields": FIELD_SETS}
    if not isinstance(value, dict) or set(value) != set(valid):
        raise ValueError("请同时指定数据、静图和动画的变量列表")
    result = {}
    for key, allowed in valid.items():
        names = value[key]
        if (
            not isinstance(names, list)
            or not all(isinstance(s, str) and s in allowed for s in names)
            or len(set(names)) != len(names)
        ):
            raise ValueError(f"输出选项 {key} 包含未知或重复的变量")
        result[key] = sorted(names)
    if not any(result.values()):
        raise ValueError("请至少选择一项数据、静图或动画")
    if "FULL" in result["data"] and len(result["data"]) > 1:
        raise ValueError("完整数据与自选数据不能同时启用")
    return result


def check_model_selection(selection, job):
    requested = set().union(*selection.values())
    if job.reinforcement_mode == "none" and any(
        k == "REBAR" or k.startswith("REBAR_") for k in requested
    ):
        raise ValueError(
            f"{job.path.name} 已设置为无纵筋，请取消纵筋变量或单独选择有纵筋的模型。"
        )
    if "PILE_STEEL_S_MISES" in requested and not job.pile_steel_set:
        raise ValueError(
            f"{job.path.name} 未指定钢管或型钢集合，请补全参数或取消对应变量。"
        )


def configure_scan(payload, selection):
    """Scan only the union needed by the requested tables, static images and animation."""
    payload["output_selection"] = selection
    data = set(selection["data"])
    fields = (
        set(selection["staticFields"])
        | set(selection["animationFields"])
        | (data & FIELD_SETS.keys())
    )
    for name in fields:
        role = FIELD_SETS[name]
        if not (
            payload.get(role) if role else payload.get("reinforcement_mode") != "none"
        ):
            raise ValueError(
                f"{payload['odb_path']} 没有 {name} 对应的集合，请检查变量或模型参数"
            )
    heavy = bool(data & (ENGINEERING.keys() | {"FULL"}))
    if (
        (heavy or selection["staticFields"])
        and payload["frame_mode"] == "auto"
        and payload["prefracture_sequence_index"] < 0
    ):
        fields.add("PILE_CON_DAMAGET")
    payload["scan_fields"] = sorted(fields)


def check_selection(payload, scan):
    selection = payload.get("output_selection")
    if selection is None:
        return
    frames = scan["frame_catalog"]
    frames_by_index = {int(row["SequenceIndex"]): row for row in frames}
    if len(frames_by_index) != len(frames):
        raise ValueError("预扫描时间轴包含重复帧")
    last = frames_by_index[payload["selected_sequence_indices"][-1]]
    for name in selection["staticFields"]:
        if name not in last["ranges"]:
            raise ValueError(f"{payload['odb_path']} 所选末帧缺少静图变量 {name}")
    for name in selection["animationFields"]:
        if not any(name in row["ranges"] for row in frames):
            raise ValueError(f"{payload['odb_path']} 全部帧缺少动画变量 {name}")
    if any(
        name.startswith("REBAR_")
        for name in selection["staticFields"] + selection["animationFields"]
    ):
        if not scan.get("longitudinal_labels"):
            raise ValueError("没有可绘制的纵筋单元")
        payload["longitudinal_labels"] = scan["longitudinal_labels"]


def _write(root, relative, headers, rows):
    path = root / relative
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(headers)
        writer.writerows(rows)


def selected_tables(keys):
    result = {"Timeline": "data/timeline_alignment.csv"}
    if any(k in COMPONENTS for k in keys):
        result["Load_Raw"] = "data/load_point_raw.csv"
    for name in keys:
        if name in ENGINEERING:
            sheet, relative = ENGINEERING[name]
            result[sheet] = relative
        elif name in FIELD_SETS:
            result[name] = f"data/{name}.csv"
        elif name in HISTORIES:
            result[name] = f"History_Output/{name}.csv"
    return result


def write_selected(root: Path, payload, scan, raw: Path | None = None):
    """Only the chosen columns and tables enter the durable asset."""
    from .config import save_json

    keys = payload["output_selection"]["data"]
    frames = scan["frame_catalog"]
    indices = set(payload["selected_sequence_indices"])
    timeline = [tuple(row[k] for k in TIME) for row in frames]
    _write(root, "data/timeline_alignment.csv", TIME, timeline)
    _write(
        root,
        "data/selected_timeline_alignment.csv",
        TIME,
        (t for t in timeline if t[0] in indices),
    )
    loads = [k for k in COMPONENTS if k in keys]
    if loads:
        _write(
            root,
            "data/load_point_raw.csv",
            [*TIME, *(COMPONENTS[k] for k in loads)],
            (
                t + tuple(frame["load"][k] for k in loads)
                for t, frame in zip(timeline, frames, strict=True)
            ),
        )
    counts = {}
    for name in keys:
        if name in ENGINEERING:
            relative = ENGINEERING[name][1]
            if raw is None or not (raw / relative).is_file():
                raise ValueError(f"当前模型未产生所选工程数据 {name}")
            (root / relative).parent.mkdir(exist_ok=True)
            shutil.copyfile(raw / relative, root / relative)
        elif name in FIELD_SETS:
            rows = []
            for t, frame in zip(timeline, frames, strict=True):
                limits = frame["ranges"].get(name)
                if limits is None:
                    raise ValueError(
                        f"{name} 在第 {t[0]} 帧没有有效场值，无法生成完整的极值表"
                    )
                rows.append(t + (limits["min"], limits["max"]))
            _write(root, f"data/{name}.csv", (*TIME, "Min", "Max"), rows)
        elif name in HISTORIES:
            samples = scan["history_samples"][name[2:]]
            counts[name] = len(samples)
            _write(
                root,
                f"History_Output/{name}.csv",
                ("StepName", "HistoryRegion", "OutputName", "StepTime", "Value"),
                samples,
            )
    save_json(
        root / "metadata.json",
        dict(
            odb_path=payload["odb_path"],
            selected_data=keys,
            selected_sequence_indices=sorted(indices),
            canonical_timeline_points=len(frames),
            history_sample_counts=counts,
        ),
    )


def _table(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream, strict=True)
        header = next(rows, [])
        if not header or len(set(header)) != len(header):
            raise ValueError(f"表头缺失或重复 {path.name}")
        yield header
        for row in rows:
            if len(row) != len(header):
                raise ValueError(f"列数不符 {path.name}")
            yield row


def _cell(column, value):
    if column in ("StepName", "HistoryRegion", "OutputName"):
        return value
    try:
        return float(value)
    except ValueError:
        return value


def finalize_selected(root):
    """Use constant memory. Keep region names literal even if they resemble Excel formulas."""
    import xlsxwriter

    metadata = json.loads((root / "metadata.json").read_bytes())
    keys = metadata["selected_data"]
    if not keys:
        return
    with xlsxwriter.Workbook(
        root / "summary.xlsx",
        {
            "constant_memory": True,
            "strings_to_urls": False,
            "strings_to_formulas": False,
        },
    ) as book:
        header = book.add_format(
            {"bold": True, "bg_color": "#126563", "font_color": "white"}
        )
        summary = book.add_worksheet("Summary")
        summary.set_column(0, 0, 26)
        summary.set_column(1, 1, 78)
        summary.write_row(0, 0, ["ODB", metadata["odb_path"]], header)
        summary.write_row(1, 0, ["Selected data", ", ".join(keys)])
        summary.write_row(
            2,
            0,
            ["Min / Max", "Abaqus viewport limits per frame, before group overrides"],
        )
        for title, relative in selected_tables(keys).items():
            sheet = book.add_worksheet(title)
            sheet.freeze_panes(1, 1)
            sheet.set_column(0, 64, 19)
            rows = _table(root / relative)
            columns = next(rows)
            sheet.write_row(0, 0, columns, header)
            for index, row in enumerate(rows, 1):
                if index >= 1048576:
                    raise ValueError(f"{title} 超出 Excel 单表行数限制")
                for column, value in enumerate(row):
                    sheet.write(index, column, _cell(columns[column], value))


def validate_selected(root, metadata, timeline):
    from openpyxl import load_workbook

    keys = metadata["selected_data"]
    if not isinstance(keys, list) or any(
        not isinstance(k, str) or k not in DATA or k == "FULL" for k in keys
    ):
        raise ValueError("无效的自选数据清单")
    if sorted(set(keys)) != keys or not timeline:
        raise ValueError("自选数据重复或缺少时间轴")
    if not (root / "data/selected_timeline_alignment.csv").is_file():
        raise ValueError("缺少选帧记录")
    if not isinstance(metadata.get("history_sample_counts"), dict) or set(
        metadata["history_sample_counts"]
    ) != HISTORIES.intersection(keys):
        raise ValueError("历程采样清单与选择不一致")
    if not keys:
        if (root / "summary.xlsx").exists():
            raise ValueError("未请求数据时出现意外的工作簿")
        return
    tables = selected_tables(keys)
    book = load_workbook(root / "summary.xlsx", read_only=True, data_only=True)
    try:
        if book.sheetnames != ["Summary", *tables]:
            raise ValueError("工作簿与选择的变量不一致")
        for title, relative in tables.items():
            rows = _table(root / relative)
            columns = next(rows)
            if title == "Load_Raw" and columns != [
                *TIME,
                *(v for k, v in COMPONENTS.items() if k in keys),
            ]:
                raise ValueError("加载点分量与选择不一致")
            if title in FIELD_SETS and columns != [*TIME, "Min", "Max"]:
                raise ValueError(f"{title} 极值表头不匹配")
            if title in HISTORIES and columns != [
                "StepName",
                "HistoryRegion",
                "OutputName",
                "StepTime",
                "Value",
            ]:
                raise ValueError(f"{title} 历程表头不匹配")
            sheet = book[title].iter_rows(values_only=True)
            if tuple(columns) != next(sheet, ()):
                raise ValueError(f"{title} 工作表列名不符")
            count = 0
            for count, row in enumerate(rows, 1):
                if title == "Load_Raw" or title in FIELD_SETS:
                    if int(row[0]) != count - 1 or timeline.get(count - 1) != (
                        int(row[1]),
                        row[2],
                        int(row[3]),
                        float(row[6]),
                    ):
                        raise ValueError(f"{title} 时间轴不一致")
                    numbers = [float(x) for x in row[len(TIME) :]]
                    if not all(math.isfinite(n) for n in numbers) or (
                        title in FIELD_SETS and numbers[0] > numbers[1]
                    ):
                        raise ValueError(f"{title} 数值无效")
                elif title in HISTORIES:
                    if (
                        not all(math.isfinite(float(x)) for x in row[-2:])
                        or row[2].split()[0].upper() != title[2:]
                    ):
                        raise ValueError(f"{title} 历程输出不符")
                actual = next(sheet, None)
                if actual is None:
                    raise ValueError(f"{title} 工作表不完整")
                for field, text, stored in zip(columns, row, actual, strict=True):
                    expected_value = _cell(field, text)
                    if isinstance(expected_value, float):
                        matches = isinstance(stored, (int, float)) and math.isclose(
                            expected_value, stored, rel_tol=1e-13
                        )
                    else:
                        matches = (
                            stored if stored is not None else ""
                        ) == expected_value
                    if not matches:
                        raise ValueError(f"{title} 第 {count} 行 {field} 与工作簿不符")
            expected = metadata["history_sample_counts"].get(title, len(timeline))
            if (
                not count
                or next(sheet, None) is not None
                or (
                    relative not in {v[1] for v in ENGINEERING.values()}
                    and count != expected
                )
            ):
                raise ValueError(f"{title} 数据行数不符")
    finally:
        book.close()
