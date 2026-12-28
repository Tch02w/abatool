from __future__ import annotations

from math import isfinite
from typing import Any

from .abaqus_scripts.selected_values import choose_sequences, parse_sequence_expression

__all__ = [
    "DAMAGE_DISPLAY_MIN",
    "DAMAGE_SPECS",
    "aggregate_animation_ranges",
    "aggregate_group_animation_ranges",
    "aggregate_group_ranges",
    "choose_sequences",
    "member_legend_coverage",
    "parse_sequence_expression",
]

DAMAGE_SPECS = {"PILE_CON_DAMAGET", "PILE_CON_DAMAGEC"}
DAMAGE_DISPLAY_MIN = 0.0


def _frame_ranges(frame: dict[str, Any]):
    for field, limits in frame.get("ranges", {}).items():
        try:
            low, high = float(limits["min"]), float(limits["max"])
        except (TypeError, ValueError, KeyError, OverflowError):
            continue
        if isfinite(low) and isfinite(high) and low <= high:
            yield field, low, high


def member_legend_coverage(scan: dict[str, Any]) -> dict[str, list[int]]:
    """Sequences that actually contributed usable bounds, for this ODB only."""
    sequences: dict[str, list[int]] = {}
    for frame in scan["frame_catalog"]:
        for field, _, _ in _frame_ranges(frame):
            sequences.setdefault(field, []).append(int(frame["SequenceIndex"]))
    return sequences


def aggregate_group_ranges(jobs: list[dict[str, Any]]) -> dict[str, dict[str, dict[str, Any]]]:
    """Build per-comparison-group limits from only the selected frames.

    DAMAGEC and DAMAGET retain the specified ten-color spectrum, while their
    numerical range is independently scaled from zero to the observed maximum
    of the active comparison group.  Different groups are never mixed.
    """
    observed: dict[str, dict[str, list[float]]] = {}
    for job in jobs:
        group = str(job["comparison_group"]).strip() or "默认组"
        selected = {int(value) for value in job["selected_sequence_indices"]}
        group_ranges = observed.setdefault(group, {})
        for frame in job["range_scan"]["frame_catalog"]:
            if int(frame["SequenceIndex"]) not in selected:
                continue
            for spec, low, high in _frame_ranges(frame):
                current = group_ranges.setdefault(spec, [float("inf"), float("-inf")])
                current[0] = min(current[0], low)
                current[1] = max(current[1], high)

    plans: dict[str, dict[str, dict[str, Any]]] = {}
    for group, fields in observed.items():
        plan: dict[str, dict[str, Any]] = {}
        for spec, (minimum, maximum) in fields.items():
            observed_min, observed_max = minimum, maximum
            if spec in DAMAGE_SPECS:
                minimum = DAMAGE_DISPLAY_MIN
                maximum = max(observed_max, 1.0e-12)
                source = "comparison_group_damage_max_selected_frames"
            else:
                source = "comparison_group_selected_frames"
                if minimum == maximum:
                    padding = max(abs(minimum), 1.0) * 1.0e-9
                    minimum -= padding
                    maximum += padding
            plan[spec] = {
                "min": minimum,
                "max": maximum,
                "observed_min": observed_min,
                "observed_max": observed_max,
                "source": source,
                "comparison_group": group,
            }
        plans[group] = plan
    return plans


def aggregate_animation_ranges(
    range_scan: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    """Fix one ODB animation to its observed range across every rendered frame."""

    observed: dict[str, list[float]] = {}
    for frame in range_scan.get("frame_catalog", []):
        for spec, limits in frame.get("ranges", {}).items():
            current = observed.setdefault(
                str(spec), [float("inf"), float("-inf")]
            )
            current[0] = min(current[0], float(limits["min"]))
            current[1] = max(current[1], float(limits["max"]))

    result: dict[str, dict[str, Any]] = {}
    for spec, (minimum, maximum) in observed.items():
        observed_min = minimum
        observed_max = maximum
        if minimum == maximum:
            padding = max(abs(minimum), 1.0) * 1.0e-9
            minimum -= padding
            maximum += padding
        result[spec] = {
            "min": minimum,
            "max": maximum,
            "observed_min": observed_min,
            "observed_max": observed_max,
            "source": "odb_full_animation_timeline",
        }
    return result


def aggregate_group_animation_ranges(
    jobs: list[dict[str, Any]],
) -> dict[str, dict[str, dict[str, Any]]]:
    """Build fixed GIF limits from every frame of every ODB in each group.

    Static contours intentionally use :func:`aggregate_group_ranges`, which
    only inspects the selected (usually last/pre-fracture) frames.  Animations
    represent the complete formal loading history, so their fixed legend must
    cover the complete frame catalog of all members in the comparison group.
    """

    observed: dict[str, dict[str, list[float]]] = {}
    for job in jobs:
        group = str(job["comparison_group"]).strip() or "默认组"
        group_ranges = observed.setdefault(group, {})
        for frame in job["range_scan"].get("frame_catalog", []):
            for spec, low, high in _frame_ranges(frame):
                current = group_ranges.setdefault(
                    str(spec), [float("inf"), float("-inf")]
                )
                current[0] = min(current[0], low)
                current[1] = max(current[1], high)

    plans: dict[str, dict[str, dict[str, Any]]] = {}
    for group, fields in observed.items():
        plan: dict[str, dict[str, Any]] = {}
        for spec, (minimum, maximum) in fields.items():
            observed_min = minimum
            observed_max = maximum
            if spec in DAMAGE_SPECS:
                minimum = DAMAGE_DISPLAY_MIN
                maximum = max(observed_max, 1.0e-12)
                source = "comparison_group_damage_max_full_animation_timeline"
            else:
                source = "comparison_group_full_animation_timeline"
                if minimum == maximum:
                    padding = max(abs(minimum), 1.0) * 1.0e-9
                    minimum -= padding
                    maximum += padding
            plan[spec] = {
                "min": minimum,
                "max": maximum,
                "observed_min": observed_min,
                "observed_max": observed_max,
                "source": source,
                "comparison_group": group,
            }
        plans[group] = plan
    return plans
