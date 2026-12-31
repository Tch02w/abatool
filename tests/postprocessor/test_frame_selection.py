import copy
import json

import pytest

from modules.postprocessor.frame_selection import canonical_manual_expression, describe_selection
from modules.postprocessor.legends import choose_sequences


@pytest.mark.parametrize("text,canonical", [
    ("7, 7, 7-7", "7"),
    ("5，3，4,0,7,9-8,1", "0-1,3-5,7-9"),
    ("9999-0,1-4", "0-9999"),
])
def test_worker_expression_preserves_resolved_manual_selection(text, canonical):
    scan = {"frame_catalog": [{"SequenceIndex": i} for i in range(10000)]}
    selected = choose_sequences(scan, "manual", text)
    assert canonical_manual_expression(selected) == canonical
    assert choose_sequences(scan, "manual", canonical) == selected


def explain(samples, *, first=None, before=None, mode="auto", override=-1, fields=None):
    field = "PILE_CON_DAMAGET"
    payload = {"frame_mode": mode}
    if fields is not None:
        payload.update(scan_fields=fields, output_selection={"staticFields": []})
    scan = {
        "auto_detection": {
            "first_observed_candidate_sequence_index": first,
            "prefracture_sequence_index": before,
            "evaluated_frames": sum(peak is not None for peak, _ in samples),
            "damage_threshold": 0.9,
            "coverage_threshold": 0.9,
        },
        "frame_catalog": [
            {
                "SequenceIndex": i,
                "StepName": "V40D",
                "FrameIndex": i + 3,
                "MaxDAMAGET": peak,
                "DamageAngularCoverage": coverage,
                "ranges": {field: {}},
            }
            for i, (peak, coverage) in enumerate(samples)
        ],
    }
    original = copy.deepcopy(scan)
    indices = choose_sequences(scan, mode, "0,2", prefracture_override=override)
    record, message = describe_selection(payload, scan, indices, override)
    assert (
        scan == original and json.loads(json.dumps(record, allow_nan=False)) == record
    )
    assert [row["SequenceIndex"] for row in record["selected"]] == indices
    assert "None" not in message
    return record, message


def test_last_receipt_ignores_supplementary_damage_detection():
    record, message = explain([(0, 0), (1, 1)], mode="last", first=1, before=0, override=0)
    assert record["mode"] == record["reason"] == "last"
    assert record["selected"] == [{"SequenceIndex": 1, "StepName": "V40D", "FrameIndex": 4}]
    assert "仅末帧" in message and "断裂" not in message and "auto_detection" not in record


def test_first_eligible_point_is_distinct_from_global_peak_and_last():
    record, message = explain(
        [(0.97, 32 / 36), (0.97, 33 / 36), (0.97, 34 / 36)], first=1, before=0
    )
    assert record["reason"] == "detected"
    assert record["candidate_coverage"] == 33 / 36
    assert "首次达标 1（V40D 第 4 帧），环向覆盖 91.7%" in message
    assert "自动断裂前帧 0（V40D 第 3 帧）" in message
    assert "静图取所选末帧 2（V40D 第 5 帧）" in message


@pytest.mark.parametrize(
    ("samples", "first", "reason", "part"),
    [
        ([(1, 1)], 0, "initial", "首帧已达标"),
        ([(None, None), (1, 1)], 1, "gap_before_candidate", "前序缺场"),
        ([(None, None)], None, "unavailable", "没有可用的 DAMAGET"),
        ([(0, 0)], None, "damage_below", "峰值 0 未达 0.9"),
        ([(0.899999976, 0)], None, "damage_below", "0.899999976 未达 0.9"),
        ([(None, None), (0.97, 26 / 36)], None, "coverage_below", "72.2% 未达 90.0%"),
    ],
)
def test_distinct_last_only_reasons(samples, first, reason, part):
    record, message = explain(samples, first=first)
    assert record["reason"] == reason and part in message
    assert len(record["selected"]) == 1
    if samples[0][0] is None:
        assert "DAMAGET 可判定" in message


@pytest.mark.parametrize(
    ("mode", "override", "reason"),
    [
        ("manual", 1, "manual"),
        ("all", 1, "all"),
        ("auto", 0, "override"),
    ],
)
def test_explicit_choice_is_not_reported_as_automatic(mode, override, reason):
    record, message = explain(
        [(0, 0)] * 20, first=2, before=1, mode=mode, override=override
    )
    assert record["reason"] == reason and "自动断裂前帧" not in message
    if mode == "all":
        assert "共 20 帧" in message and len(record["selected"]) == 20


def test_channels_only_skips_detection_without_claiming_missing_fields_or_png():
    record, message = explain([(None, None)], fields=[])
    assert record["reason"] == "not_requested"
    assert "静图" not in message and "DAMAGET" not in message
