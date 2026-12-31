"""Describe validated frame selections and encode them for execution."""

from __future__ import annotations

from typing import Any


def canonical_manual_expression(indices: list[int]) -> str:
    """Compact a nonempty, sorted selection after validation against this ODB."""
    parts = []
    remaining = iter(indices)
    start = end = next(remaining)
    for index in remaining:
        if index != end + 1:
            parts.append(str(start) if start == end else f"{start}-{end}")
            start = index
        end = index
    parts.append(str(start) if start == end else f"{start}-{end}")
    return ",".join(parts)


def _location(row):
    return {k: row[k] for k in ("SequenceIndex", "StepName", "FrameIndex") if k in row}


def _label(location):
    index = location["SequenceIndex"]
    if "StepName" in location and "FrameIndex" in location:
        return f"{index}（{location['StepName']} 第 {location['FrameIndex']} 帧）"
    return str(index)


def _below(value, limit, spec):
    # A float32 just under 0.9 must not be reported as "0.9 未达 0.9".
    left, right = format(value, spec), format(limit, spec)
    if left == right:
        return f"{value} 未达 {limit}"
    return f"{left} 未达 {right}"


def _reason(payload, scan, override, record):
    mode = payload["frame_mode"]
    if mode == "last":
        return "last", "仅末帧"
    if mode == "all":
        return "all", "全部帧"
    if mode == "manual":
        return "manual", "手动选帧"
    if override >= 0:
        return "override", f"指定断裂前帧 {_label(record['selected'][0])}"
    if "scan_fields" in payload and "PILE_CON_DAMAGET" not in payload["scan_fields"]:
        return "not_requested", "本次输出无需自动判定断裂前帧"

    info = scan.get("auto_detection", {})
    before = info.get("prefracture_sequence_index")
    first = info.get("first_observed_candidate_sequence_index")
    checked = info.get("evaluated_frames")
    record["auto_detection"] = dict(info)
    rows = scan["frame_catalog"]
    candidate = next((r for r in rows if r["SequenceIndex"] == first), None)
    if candidate is not None:
        record["candidate"] = _location(candidate)
        coverage = candidate.get("DamageAngularCoverage")
        record["candidate_coverage"] = coverage
    if before is not None:
        prefix = ""
        if candidate is not None:
            prefix = f"首次达标 {_label(record['candidate'])}"
            if coverage is not None:
                prefix += f"，环向覆盖 {coverage:.1%}"
            prefix += " · "
        return "detected", prefix + f"自动断裂前帧 {_label(record['selected'][0])}"
    if first == 0:
        return "initial", "首帧已达标，没有更早帧"
    if first is not None:
        return (
            "gap_before_candidate",
            f"序号 {first} 首次观测到达标，前序缺场，无法确定断裂前帧",
        )
    if checked == 0:
        return "unavailable", "没有可用的 DAMAGET，请核对混凝土集合和积分点输出"
    if checked is None:
        return "unknown", "缺少自动判定记录"

    damage_limit = info.get("damage_threshold")
    coverage_limit = info.get("coverage_threshold")
    peak = max(
        (r["MaxDAMAGET"] for r in rows if r.get("MaxDAMAGET") is not None), default=None
    )
    record["max_damage"] = peak
    if peak is None or damage_limit is None:
        return "unknown", "缺少损伤峰值或判定阈值"
    if peak < damage_limit:
        return "damage_below", "已检查帧的 DAMAGET 峰值 " + _below(
            peak, damage_limit, ".6g"
        )
    # A zero stored for a below-threshold frame is not a measured coverage.
    best = max(
        (
            r["DamageAngularCoverage"]
            for r in rows
            if r.get("MaxDAMAGET") is not None
            and r["MaxDAMAGET"] >= damage_limit
            and r.get("DamageAngularCoverage") is not None
        ),
        default=None,
    )
    record["max_coverage"] = best
    if best is not None and coverage_limit is not None and best < coverage_limit:
        return "coverage_below", "已检查帧的最大环向覆盖 " + _below(
            best, coverage_limit, ".1%"
        )
    return "unknown", "缺少可确认的断裂前帧"


def describe_selection(
    payload: dict[str, Any], scan: dict[str, Any], indices: list[int], override: int
) -> tuple[dict[str, Any], str]:
    """Use the validated indices and the original override, including on a cache hit."""
    rows = scan["frame_catalog"]
    chosen = set(indices)
    selected = [_location(r) for r in rows if r["SequenceIndex"] in chosen]
    record = {
        "mode": payload["frame_mode"],
        "selected": selected,
        "total_frames": len(rows),
    }
    reason, message = _reason(payload, scan, override, record)
    record["reason"] = reason
    checked = record.get("auto_detection", {}).get("evaluated_frames")
    if checked is not None and checked < len(rows):
        message += f" · DAMAGET 可判定 {checked}/{len(rows)} 帧"
    summary = (
        "、".join(map(str, indices)) if len(indices) <= 6 else f"共 {len(indices)} 帧"
    )
    parts = [f"帧选择 {summary}", message]
    selection = payload.get("output_selection")
    if selection is None or selection["staticFields"]:
        parts.append(f"静图取所选末帧 {_label(selected[-1])}")
    return record, " · ".join(parts)
