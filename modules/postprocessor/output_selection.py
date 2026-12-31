"""Variable-level output plans. A missing plan preserves the original full workflow."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import shutil
from contextlib import closing
from pathlib import Path

from .abaqus_scripts.selected_values import TIME
from .load_sharing import load_components, sharing_warning
from .render_integrity import FIELD_SETS

UNITS = {"U": "mm", "UR": "rad", "RF": "N", "RM": "Nmm"}
COMPONENTS = {
    f"{v}{i}": f"{v}{i}_{unit}" for v, unit in UNITS.items() for i in (1, 2, 3)
}
HISTORIES = {f"H_{v}{i}" for v in ("CFN", "CFS", "CFT") for i in ("1", "2", "3", "M")} | {"H_CAREA"}
ENGINEERING = {
    "AXIAL": ("Pile_Axial", "freebody/pile_total_axial_force_time_aligned.csv"),
    "MOMENT": ("Pile_Moment", "freebody/pile_total_force_moment_time_aligned.csv"),
    "REBAR": ("Rebar_Depth", "rebar/rebar_force_by_element_level_timehistory.csv"),
    "LOAD_SHARING": ("Load_Sharing", "History_Output/load_resistance_processed.csv"),
}
DATA = set(COMPONENTS) | HISTORIES | set(ENGINEERING) | set(FIELD_SETS) | {"FULL"}
SHARING_COMPONENTS = tuple(f"{prefix}{i}" for prefix in ("U", "RF") for i in (1, 2, 3))


_HISTORY_PREFIX = "所选分析步缺少 "


def _history_advice(channels):
    # Keep both new and previously persisted single-channel diagnostics bounded.
    if not 0 < len(channels) <= len(HISTORIES) or any("H_" + v not in HISTORIES for v in channels):
        return None
    if channels != sorted(set(channels)):
        return None
    target = "该项" if len(channels) == 1 else "缺失项"
    return f"{_HISTORY_PREFIX}{'、'.join(channels)} 接触历程。请核对分析步，或在「选择输出变量」中取消{target}。"


def is_history_advice(message):
    if not isinstance(message, str) or not message.startswith(_HISTORY_PREFIX):
        return False
    names = message[len(_HISTORY_PREFIX):].partition(" ")[0].split("、")
    return message == _history_advice(names)


def missing_history_advice(detail, selected):
    """Only translate a canonical worker error for the channels of this request."""
    prefix = "No history output for "
    if not detail.startswith(prefix):
        return None
    channels = detail[len(prefix):].split(", ")
    if any("H_" + channel not in selected for channel in channels):
        return None
    return _history_advice(channels)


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


def channels_only(selection):
    """The loading-point and history readers check the requested channels themselves."""
    return bool(
        selection
        and selection["data"]
        and not selection["staticFields"]
        and not selection["animationFields"]
        and all(key in COMPONENTS or key in HISTORIES for key in selection["data"])
    )


def needs_rebar_inputs(selection):
    """Full/section workers consume reinforcement even without a separate bar table."""
    return (
        selection is None
        or bool({"FULL", "AXIAL", "MOMENT", "REBAR"}.intersection(selection["data"]))
        or any(k.startswith("REBAR_") for keys in selection.values() for k in keys)
    )


def can_use_assembly_counts(selection):
    """Only use assembly roles for outputs that do not require instance types."""
    if not selection or needs_rebar_inputs(selection):
        return False
    # Keep new engineering quantities and fields without an assembly role
    # on the typed path until their dependencies are known.
    return all(
        key in COMPONENTS or key in HISTORIES or key == "LOAD_SHARING" or FIELD_SETS.get(key)
        for column in selection.values()
        for key in column
    )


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


def _same_time(value, expected):
    # Abaqus CAE writes CSV floats with fewer significant digits than JSON.
    return math.isfinite(float(value)) and math.isclose(
        float(value), float(expected), rel_tol=1e-13
    )


def _check_history_input(path, frames, required, contact, direction="3"):
    with closing(_table(path)) as rows:
        columns = next(rows)
        indices = [columns.index(k) for k in required]
        if contact:
            # Passthrough channels such as CAREA cannot supply a resistance.
            axes = "".join(map(str, load_components(direction)))
            force = re.compile(rf"(?:KEY(?:_\d+)+_CFN|PILE_CFS)[{axes}M]_N")
            forces = [i for i in indices if force.fullmatch(columns[i])]
        if columns[: len(TIME)] != list(TIME):
            raise ValueError(f"{path.name} 缺少时间轴")
        for frame, row in zip(frames, rows, strict=True):
            if any(
                _cell(k, row[i]) != frame[k] for i, k in enumerate(TIME[:5])
            ) or not (
                _same_time(row[5], frame["StepTime"])
                and _same_time(row[6], frame["TotalTime"])
            ):
                raise ValueError(f"{path.name} 与预扫描时间轴不符，帧序号 {row[0]}")
            values = [row[i] for i in indices if not contact or row[i]]
            if not values or not all(math.isfinite(float(v)) for v in values):
                raise ValueError(f"{path.name} 缺失有效数据，帧序号 {row[0]}")
            if contact and not any(row[i] for i in forces):
                raise ValueError(
                    f"缺少加载方向 {direction} 的根键法向力或桩侧摩擦力历程，帧序号 {row[0]}"
                )


def _build_sharing(work, frames, columns, direction, *, prescan_metadata=None):
    from .postprocess_core import build_load_resistance_table

    if not columns:
        raise ValueError("荷载分担需要接触历程输出")
    _check_history_input(
        work / "data/load_point_raw.csv",
        frames,
        [COMPONENTS[k] for k in SHARING_COMPONENTS],
        False,
    )
    _check_history_input(
        work / "History_Output/contact_history_raw.csv",
        frames,
        columns,
        True,
        direction,
    )
    if build_load_resistance_table(work, prescan_metadata=prescan_metadata) is None:
        raise ValueError("荷载分担缺少加载点或接触历程")


def derive_sharing(work: Path, job, scan, *, engineering_receipt=None):
    """Stage the verified input columns privately, without reopening the ODB."""
    frames = scan["frame_catalog"]
    contact = scan["contact_history_v1"]
    columns = contact["columns"]

    # The original CAE worker writes 15 significant digits before the
    # engineering calculation. Keep full precision in the public raw tables.
    def cae_values(values):
        return tuple(
            float(format(v, ".15g")) if isinstance(v, float) else v for v in values
        )

    times = [cae_values(row[k] for k in TIME) for row in frames]
    _write(
        work,
        "data/load_point_raw.csv",
        [*TIME, *(COMPONENTS[k] for k in SHARING_COMPONENTS)],
        (
            time + cae_values(row["load"][k] for k in SHARING_COMPONENTS)
            for time, row in zip(times, frames, strict=True)
        ),
    )
    _write(
        work,
        "History_Output/contact_history_raw.csv",
        [*TIME, *columns],
        (
            time + cae_values(row)
            for time, row in zip(times, contact["rows"], strict=True)
        ),
    )
    _build_sharing(
        work, frames, columns, job["load_direction"],
        prescan_metadata={
            # Preserve verified bar counts, section diagnostics and worker timings
            # when the same private directory holds several engineering tables.
            **(engineering_receipt or {}),
            "load_direction": job["load_direction"],
            "contact_history_columns": columns,
            "load_sharing_source": "prescan",
        },
    )


def prepare_section_request(job, scan):
    """Pass timestamps only to the temporary CAE job, never to published settings."""
    selection = job["output_selection"]
    data = selection["data"]
    tables = (ENGINEERING.keys() & set(data)) - {"LOAD_SHARING"}
    if not tables or job.get("render_outputs", True):
        raise ValueError("自选截面计算请求不适用")
    if "LOAD_SHARING" in data:
        if not scan.get("contact_history_v1"):
            raise ValueError("预扫描缺少荷载分担所需的接触历程")
        # The worker validates an exact match between enabled tables and data.
        # Only its private copy omits the table derived by the control plane.
        job["output_selection"] = dict(selection, data=[k for k in data if k != "LOAD_SHARING"])
    job["engineering_tables_only"] = sorted(tables)
    job["verified_timeline"] = [[row[key] for key in TIME] for row in scan["frame_catalog"]]


def _section_targets(job, frames):
    from .abaqus_scripts.extract_job_worker_base import (
        processing_frames,
        section_targets,
    )

    selected = processing_frames(frames, job["selected_sequence_indices"])
    return section_targets(
        selected, job["frame_mode"], job["full_timehistory_freebody"], job["prefracture_sequence_index"]
    )


def finalize_engineering_tables(work: Path, job, scan):
    """Check the reduced worker receipt before deriving any temporary table."""
    receipt = json.loads((work / "metadata.json").read_bytes())
    tables = job["engineering_tables_only"]
    frames = scan["frame_catalog"]
    targets = _section_targets(job, frames) if {"AXIAL", "MOMENT"}.intersection(tables) else []
    if (
        receipt.get("engineering_tables_only") != tables
        or receipt.get("freebody_targets") != [name for name, _ in targets]
        or receipt.get("render_outputs") is not False
        or Path(receipt.get("odb_path", "")) != Path(job["odb_path"])
        or receipt.get("selected_sequence_indices") != job["selected_sequence_indices"]
        or receipt.get("canonical_timeline_points") != len(frames)
    ):
        raise ValueError("工程表提取记录与模型、选帧或请求不符")
    if "REBAR" in tables and receipt.get("rebar_element_count", 0) <= 0:
        raise ValueError("没有有效的纵筋单元")
    if targets:
        from .cache import section_payload_errors
        from .numeric_integrity import check_section_tables
        from .postprocess import build_pile_force_moment

        moment, _ = build_pile_force_moment(work)
        if moment is None:
            raise ValueError("缺少截面力或纵筋结果，无法合成轴力和弯矩")
        if problems := section_payload_errors(work):
            raise ValueError("工程数据依赖不完整：" + "；".join(problems))
        check_section_tables(
            work, receipt, {row["SequenceIndex"] for _, row in targets},
            int(job["settings"]["axial_cut_count"]),
        )
    if "LOAD_SHARING" in tables:
        _build_sharing(
            work,
            frames,
            receipt.get("contact_history_columns"),
            job.get("load_direction", "3"),
        )
    return receipt


def write_selected(
    root: Path, payload, scan, raw: Path | None = None, *, manifest=None,
    sharing_dir: Path | None = None, defer_metadata=False
) -> dict:
    """Only the chosen columns and tables enter the durable asset."""
    from .config import save_json
    from .numeric_integrity import file_digest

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
            derived = name == "LOAD_SHARING" and sharing_dir is not None
            folder = sharing_dir if derived else raw
            if folder is None or not (folder / relative).is_file():
                raise ValueError(f"当前模型未产生所选工程数据 {name}")
            (root / relative).parent.mkdir(exist_ok=True)
            shutil.copyfile(folder / relative, root / relative)
            if (
                manifest and not derived
                and file_digest(root / relative)
                != manifest["files"][relative]["sha256"]
            ):
                raise ValueError(f"复制期间工程数据发生变化 {name}")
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
    details = {}
    if raw is not None:
        record = (raw / "metadata.json").read_bytes()
        if manifest and hashlib.sha256(record).hexdigest() != manifest["files"]["metadata.json"]["sha256"]:
            raise ValueError("复制期间数值记录发生变化")
        receipt = json.loads(record)
        if "LOAD_SHARING" in keys:
            sharing = receipt if sharing_dir is None else json.loads((sharing_dir / "metadata.json").read_bytes())
            if sharing.get("load_sharing_source") == "prescan":
                details["load_sharing_source"] = "prescan"
            details["load_sharing_coverage"] = sharing["load_sharing_coverage"]
        if "REBAR" in keys:
            details["rebar_element_count"] = receipt["rebar_element_count"]
        if manifest:
            key = "derived_from_selected" if "selected_data" in manifest else "derived_from_full"
            details[key] = manifest["asset_id"]
        elif "numeric_worker_ms" in receipt:
            details["numeric_worker_ms"] = receipt["numeric_worker_ms"]
            if receipt.get("freebody_report_stats"):
                details["freebody_report_stats"] = receipt["freebody_report_stats"]
    metadata = dict(
        odb_path=payload["odb_path"],
        selected_data=keys,
        selected_sequence_indices=sorted(indices),
        canonical_timeline_points=len(frames),
        history_sample_counts=counts,
        **details,
    )
    if not defer_metadata:
        save_json(root / "metadata.json", metadata)
    return metadata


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
        if warning := sharing_warning(metadata.get("load_sharing_coverage")):
            note = book.add_format({"text_wrap": True, "valign": "vcenter", "bg_color": "#FFF2CC"})
            summary.write_row(3, 0, ["荷载分担提示", warning], note)
            summary.set_row(3, 64)
        for title, relative in selected_tables(keys).items():
            sheet = book.add_worksheet(title)
            sheet.freeze_panes(1, 1)
            sheet.set_column(0, 64, 19)
            rows = _table(root / relative)
            columns = next(rows)
            if title == "Load_Sharing" and "ContactHistoryDetail" in columns:
                detail = columns.index("ContactHistoryDetail")
                sheet.set_column(detail, detail, 65)
            sheet.write_row(0, 0, columns, header)
            for index, row in enumerate(rows, 1):
                if index >= 1048576:
                    raise ValueError(f"{title} 超出 Excel 单表行数限制")
                for column, value in enumerate(row):
                    sheet.write(index, column, _cell(columns[column], value))


def _engineering_rows(title, columns, rows, timeline, metadata):
    """Check coverage while streaming the same rows used to verify the workbook."""
    if columns[: len(TIME)] != list(TIME):
        raise ValueError(f"{title} 缺少时间轴")
    sharing = title == "Load_Sharing"
    if sharing:
        required = ["PileTopDisplacement_mm", "PileTopReaction_kN"]
    else:
        required = [
            "CentroidZ_mm",
            "ElementCount",
            "S11_Mean_MPa",
            "SteelForce_TensionPositive_N",
        ]
    indices = [columns.index(k) for k in required]
    steel_counts = {}
    previous = None
    count = 0
    for count, row in enumerate(rows, 1):
        index = int(row[0])
        frame = timeline.get(index)
        if (
            not frame
            or frame[:3] != (int(row[1]), row[2], int(row[3]))
            or not _same_time(row[6], frame[3])
        ):
            raise ValueError(f"{title} 时间轴不一致")
        if not all(math.isfinite(float(row[i])) for i in indices):
            raise ValueError(f"{title} 数值无效")
        if sharing:
            if index != count - 1:
                raise ValueError("荷载分担帧缺失或重复")
        else:
            depth = float(row[indices[0]])
            elements = int(row[indices[1]])
            if elements <= 0 or (previous is not None and (index, depth) <= previous):
                raise ValueError("纵筋高程重复、顺序错误或单元数无效")
            previous = index, depth
            steel_counts[index] = steel_counts.get(index, 0) + elements
        yield row
    if sharing:
        if count != len(timeline):
            raise ValueError("荷载分担未覆盖完整时间轴")
    else:
        # Earlier selected workbooks did not record the ODB element total.
        expected = metadata.get(
            "rebar_element_count", next(iter(steel_counts.values()), 0)
        )
        if list(steel_counts) != metadata["selected_sequence_indices"] or any(
            total != expected for total in steel_counts.values()
        ):
            raise ValueError("纵筋数据未覆盖所选帧或全部单元")


def validate_selected(root, metadata, timeline):
    from openpyxl import load_workbook

    keys = metadata["selected_data"]
    if not isinstance(keys, list) or any(
        not isinstance(k, str) or k not in DATA or k == "FULL" for k in keys
    ):
        raise ValueError("无效的自选数据清单")
    if len(set(keys)) != len(keys):
        raise ValueError("自选数据清单包含重复变量")
    if keys != sorted(keys):
        raise ValueError("自选数据清单顺序与保存格式不符")
    if not timeline:
        raise ValueError("自选数据缺少时间轴")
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
    source = None
    book = load_workbook(root / "summary.xlsx", read_only=True, data_only=True)
    try:
        if book.sheetnames != ["Summary", *tables]:
            raise ValueError("工作簿与选择的变量不一致")
        for title, relative in tables.items():
            source = rows = _table(root / relative)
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
            if title in {"Rebar_Depth", "Load_Sharing"}:
                rows = _engineering_rows(title, columns, source, timeline, metadata)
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
        if source is not None:
            source.close()
        book.close()
