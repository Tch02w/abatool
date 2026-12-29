"""Resolve load sharing only in the requested subspace of a contact-force vector."""

from __future__ import annotations

import math
import re
from collections import Counter

# Version the derived table and its workbook, leaving raw and image-only caches alone.
SHARING_VERSION = 2


def load_components(direction):
    axes = list(dict.fromkeys(int(i) for i in re.findall(r"[123]", str(direction))))
    if not axes:
        raise ValueError(f"无法识别加载方向 {direction!r}")
    return axes


def _value(row, key):
    raw = row.get(key)
    if raw is None or not str(raw).strip():
        return None
    value = float(raw)
    if not math.isfinite(value):
        raise ValueError(f"帧序号 {row['SequenceIndex']} 的 {key} 数值无效")
    return value


def _load(row, axes, prefix, unit):
    components = []
    for axis in axes:
        key = f"{prefix}{axis}_{unit}"
        value = _value(row, key)
        if value is None:
            raise ValueError(f"帧序号 {row['SequenceIndex']} 缺少加载点分量 {key}")
        components.append(value)
    return components[0] if len(axes) == 1 else math.hypot(*components)


def _contact(row, prefix, axes):
    values = [_value(row, f"{prefix}{axis}_N") for axis in axes]
    missing = [
        str(axis) for axis, value in zip(axes, values, strict=True) if value is None
    ]
    if missing:
        return None, "+".join(missing)
    return (values[0] if len(axes) == 1 else math.hypot(*values)), ""


def _index(rows, label):
    indexed = {}
    for row in rows:
        seq = float(row["SequenceIndex"])
        if not seq.is_integer() or seq < 0 or seq in indexed:
            raise ValueError(f"{label}帧序号重复或无效 {seq}")
        indexed[int(seq)] = row
    return indexed


def _match_frame(load, contact):
    # Old exports may only have the sequence index. Check every shared identity.
    for column in (
        "StepName",
        "StepIndex",
        "FrameIndex",
        "IncrementNumber",
        "StepTime",
        "TotalTime",
    ):
        if column not in contact or column not in load:
            continue
        if column == "StepName":
            equal = load[column] == contact[column]
        else:
            a, b = _value(load, column), _value(contact, column)
            equal = (
                a is not None
                and b is not None
                and (
                    math.isclose(a, b, rel_tol=1e-13)
                    if column.endswith("Time")
                    else a == b
                )
            )
        if not equal:
            raise ValueError(
                f"接触历程与加载点的 {column} 不一致，帧序号 {load['SequenceIndex']}"
            )


def _share(value, reaction):
    return (
        100.0 * value / reaction if reaction > 1.0e-12 and value is not None else None
    )


def _complete_sum(values):
    return sum(values) if values and None not in values else None


def _per_frame(load, contact, direction, axes, key_ids, groups, magnitude_columns):
    displacement = _load(load, axes, "U", "mm")
    force = _load(load, axes, "RF", "N") / 1000.0
    reaction = abs(force)
    # Keep the status within the first eight columns of the result preview.
    row = {
        k: load[k]
        for k in (
            "SequenceIndex",
            "StepIndex",
            "StepName",
            "FrameIndex",
            "IncrementNumber",
            "StepTime",
            "TotalTime",
        )
        if k in load
    }
    row.update(
        {
            "ContactHistoryStatus": "",
            "ContactHistoryDetail": "",
            "LoadDirection": direction,
            "PileTopDisplacement_mm": displacement,
            "PileTopDisplacementAbs_mm": abs(displacement),
            "PileTopReactionSigned_kN": force if len(axes) == 1 else None,
            "PileTopReaction_kN": reaction,
        }
    )

    missing = []
    bearings = {}
    signed = []
    if not key_ids:
        missing.append("无根键法向力历程")
    for key in key_ids:
        value, absent = _contact(contact, f"{key}_CFN", axes)
        if absent:
            missing.append(f"{key} 缺 CFN 方向 {absent}")
        signed_value = value / 1000.0 if value is not None and len(axes) == 1 else None
        signed.append(signed_value)
        bearings[key] = abs(value) / 1000.0 if value is not None else None
        row[f"{key}_HistorySigned_kN"] = signed_value
        row[f"{key}_Bearing_kN"] = bearings[key]

    for group, members in groups.items():
        total = _complete_sum([bearings[key] for key in members])
        row[f"{group}_GroupCount"] = len(members)
        row[f"{group}_GroupTotalBearing_kN"] = total
        row[f"{group}_GroupAverageBearing_kN"] = (
            total / len(members) if total is not None else None
        )

    shaft, absent = _contact(contact, "PILE_CFS", axes)
    if absent:
        missing.append(f"桩侧缺 CFS 方向 {absent}")
    friction = abs(shaft) / 1000.0 if shaft is not None else None
    root_total = _complete_sum(list(bearings.values()))
    unresolved = reaction - root_total - friction if not missing else None
    row.update(
        {
            "RootKeyCount": len(key_ids),
            "RootKeyHistorySignedSum_kN": _complete_sum(signed),
            "RootKeyTotalBearing_kN": root_total,
            "RootKeyAverageBearing_kN": root_total / len(key_ids)
            if root_total is not None
            else None,
            "PileShaftFrictionSigned_kN": shaft / 1000.0
            if len(axes) == 1 and shaft is not None
            else None,
            "PileShaftFriction_kN": friction,
            "UnresolvedResistance_kN": unresolved,
            "RootKeyShare_percent": _share(root_total, reaction),
            "PileShaftShare_percent": _share(friction, reaction),
            "UnresolvedShare_percent": _share(unresolved, reaction),
        }
    )

    # An Abaqus magnitude does not encode the requested direction(s) or sign.
    has_magnitude = False
    for column in magnitude_columns:
        value = _value(contact, column)
        has_magnitude |= value is not None
        row[column.removesuffix("_N") + "_Reference_kN"] = (
            value / 1000.0 if value is not None else None
        )
    status = "aligned"
    if missing:
        if not contact:
            status = "missing_for_sequence"
        elif shaft is not None or any(b is not None for b in bearings.values()):
            status = "partial"
        else:
            status = "magnitude_only" if has_magnitude else "missing_components"
        message = "、".join(missing[:2])
        if len(missing) > 2:
            message += f"等 {len(missing)} 项"
        if has_magnitude:
            message += "。幅值仅供参考"
        row["ContactHistoryDetail"] = message
    row["ContactHistoryStatus"] = status
    return row


def directional_rows(
    load_rows, contact_rows, direction, key_ids, group_ids, passthrough
):
    """Keep individually verified values and propagate gaps through dependent totals."""
    loads = _index(load_rows, "加载点")
    contacts = _index(contact_rows, "接触历程")
    if list(loads) != list(range(len(loads))) or contacts.keys() - loads.keys():
        raise ValueError("加载点与接触历程帧序号不匹配")
    axes = load_components(direction)
    groups = {
        group: [key for key in key_ids if key.startswith(group + "_")]
        for group in group_ids
    }
    magnitudes = [
        col
        for col in [*(f"{key}_CFNM_N" for key in key_ids), "PILE_CFSM_N"]
        if contact_rows and col in contact_rows[0]
    ]
    rows = []
    counts = Counter()
    first_issue = ""
    for seq, load in loads.items():
        contact = contacts.get(seq, {})
        _match_frame(load, contact)
        row = _per_frame(load, contact, direction, axes, key_ids, groups, magnitudes)
        for column in passthrough:
            if column in row:
                raise ValueError(f"接触历程列名与工程表重名 {column}")
            row[column] = contact.get(column, "")
        counts[row["ContactHistoryStatus"]] += 1
        if row["ContactHistoryDetail"] and not first_issue:
            first_issue = f"{load.get('StepName', '')} 帧序号 {seq}，{row['ContactHistoryDetail']}"
        rows.append(row)
    return rows, {
        "version": SHARING_VERSION,
        "direction": direction,
        "frames": len(rows),
        "incomplete": len(rows) - counts["aligned"],
        "status_counts": dict(counts),
        "first_issue": first_issue,
    }


def sharing_warning(summary):
    if not summary or not summary.get("incomplete"):
        return ""
    return (
        f"荷载分担 · 方向 {summary['direction']} 有 {summary['incomplete']}/{summary['frames']} 帧接触力分量不全。"
        f"{summary['first_issue']}。相关计算留空，请检查 Load_Sharing。"
    )


def validate_sharing(rows, coverage, timeline):
    """Cross-check reported gaps and their dependent cells before publication."""
    if not coverage:
        # Old editions had a status but no detail column or coverage receipt.
        if "ContactHistoryDetail" in next(rows, {}):
            raise ValueError("荷载分担缺少分量核对记录")
        return
    if not isinstance(coverage, dict) or coverage.get("version") != SHARING_VERSION:
        raise ValueError("荷载分担核对版本无效")
    direction = coverage["direction"]
    single = len(load_components(direction)) == 1
    counts = Counter()
    first = ""
    for index, row in enumerate(rows):
        step, name, frame, time = timeline[index]
        _match_frame(
            {
                "StepIndex": step,
                "StepName": name,
                "FrameIndex": frame,
                "TotalTime": time,
                "SequenceIndex": index,
            },
            row,
        )
        if int(row["SequenceIndex"]) != index or row["LoadDirection"] != direction:
            raise ValueError(f"荷载分担方向或帧序号不符 {index}")
        status = row["ContactHistoryStatus"]
        detail = row["ContactHistoryDetail"]
        reaction = _value(row, "PileTopReaction_kN")
        if (
            reaction is None
            or reaction < 0
            or _value(row, "PileTopDisplacement_mm") is None
        ):
            raise ValueError(f"荷载分担缺少桩顶数据，帧序号 {index}")
        bearings = [_value(row, key) for key in row if key.endswith("_Bearing_kN")]
        total = _complete_sum(bearings)
        friction = _value(row, "PileShaftFriction_kN")
        complete = total is not None and friction is not None
        any_contact = friction is not None or any(v is not None for v in bearings)
        if (
            len(bearings) != int(row["RootKeyCount"])
            or status
            not in {
                "aligned",
                "partial",
                "magnitude_only",
                "missing_components",
                "missing_for_sequence",
            }
            or complete != (status == "aligned")
            or complete == bool(detail)
            or (not complete and (status == "partial") != any_contact)
        ):
            raise ValueError(f"荷载分担缺项与状态不符，帧序号 {index}")
        residual = reaction - total - friction if complete else None
        expected = {
            "RootKeyTotalBearing_kN": total,
            "RootKeyAverageBearing_kN": total / len(bearings)
            if total is not None
            else None,
            "UnresolvedResistance_kN": residual,
            "RootKeyShare_percent": _share(total, reaction),
            "PileShaftShare_percent": _share(friction, reaction),
            "UnresolvedShare_percent": _share(residual, reaction),
        }
        if not single:
            expected.update(
                {
                    key: None
                    for key in row
                    if key.endswith(("Signed_kN", "SignedSum_kN"))
                }
            )
        for key, value in expected.items():
            if key not in row or _value(row, key) != value:
                raise ValueError(f"荷载分担 {key} 与分量不符，帧序号 {index}")
        counts[status] += 1
        if detail and not first:
            first = f"{name} 帧序号 {index}，{detail}"
    if (
        sum(counts.values()) != len(timeline)
        or coverage["frames"] != len(timeline)
        or coverage["status_counts"] != dict(counts)
        or coverage["incomplete"] != len(timeline) - counts["aligned"]
        or coverage["first_issue"] != first
    ):
        raise ValueError("荷载分担缺项统计与工程表不符")
