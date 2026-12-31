"""Exercise the production CAE scanner, numeric policy and frame renderer without a license."""

import ast
import builtins
import csv
import io
import math
import os
import time
import traceback
from itertools import count
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from modules.postprocessor.abaqus_scripts import damage_blocks, selected_values
from modules.postprocessor.cache import (
    numeric_config_snapshot,
    prescan_config_snapshot,
    stable_config_hash,
)
from modules.postprocessor.legends import choose_sequences

SCRIPTS = Path(__file__).resolve().parents[2] / "modules/postprocessor/abaqus_scripts"


def functions(file, names, **scope):
    path = SCRIPTS / file
    tree = ast.parse(path.read_text(encoding="utf-8"))
    tree.body = [
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name in names
    ]
    exec(compile(tree, str(path), "exec"), scope)  # noqa: S102 - local, named worker functions
    return scope


def test_missing_histories_skip_viewport_and_release_odb():
    closed = []
    odb = SimpleNamespace(steps={"A": SimpleNamespace(historyRegions={})}, close=lambda: closed.append(True))
    run = functions(
        "scan_legend_limits.py", {"scan", "scan_open_odb"},
        report=lambda *_: None, time=SimpleNamespace(perf_counter=lambda: 0), os=os,
        session=SimpleNamespace(
            openOdb=lambda **_: odb,
            Viewport=lambda **_: pytest.fail("unexpected viewport before validating channels"),
        ),
    )["scan"]
    cfg = {
        "odb_path": "x", "start_step": "A", "end_step": "A",
        "output_selection": {"data": ["H_CFT2", "H_CFT1"], "staticFields": ["PILE_U_MAG"]},
    }
    with pytest.raises(ValueError, match="^No history output for CFT1, CFT2$"):
        run(cfg, selected_values)
    assert closed == [True]


def _damage_reader():
    return functions(
        "scan_legend_limits.py", {"damaged_elements"}, damage_blocks=damage_blocks,
        math=math, INTEGRATION_POINT="IP",
    )["damaged_elements"]


def _block(owner, labels, values, position="IP"):
    return SimpleNamespace(
        instance=SimpleNamespace(name=owner), elementLabels=labels, position=position,
        data=np.array(values, dtype=np.float32).reshape(-1, 1),
    )


def test_matching_source_skips_subset_bulk_including_when_no_points_qualify():
    class Subset:
        values = [None] * 4

        @property
        def bulkDataBlocks(self):
            pytest.fail("matching source should avoid materializing subset blocks")

    source = SimpleNamespace(values=[None] * 4, bulkDataBlocks=[
        _block("A", [1, 1, 2], [0, 0.91, 0.9]), _block("B", [1], [0.93])
    ])
    region = {"A": [1, 2], "B": [1]}
    read = _damage_reader()
    assert read(Subset(), 0.9, source, region) == {("A", 1), ("B", 1)}
    assert read(Subset(), 0.95, source, region) == set()
    assert damage_blocks.damage_peak(Subset(), source, region, "IP") == float(np.float32(0.93))


@pytest.mark.parametrize("fault", [
    "subset_only", "short", "wrong_owner", "wrong_label", "wrong_position",
    "nonfinite", "unsupported", "misaligned",
])
def test_unverified_source_discards_every_block_and_uses_only_subset(fault):
    region = {"A": [1, 2], "B": [3]}
    first = _block("A", [1], [0.99])
    second = _block("B", [3], [0.0])
    source = SimpleNamespace(values=[None, None], bulkDataBlocks=[first, second])
    if fault == "subset_only":
        source.values.append(None)
    elif fault == "short":
        source.bulkDataBlocks.pop()
    elif fault == "wrong_owner":
        second.instance.name = "other"
    elif fault == "wrong_label":
        second.elementLabels = [1]  # exists in A, not B
    elif fault == "wrong_position":
        second.position = "NODAL"
    elif fault == "nonfinite":
        second.data = [math.inf]
    elif fault == "unsupported":
        source.bulkDataBlocks[-1] = object()
    elif fault == "misaligned":
        second.elementLabels = [3, 3]
    subset = SimpleNamespace(values=[None, None], bulkDataBlocks=[_block("A", [1, 2], [0, 1])])
    assert _damage_reader()(subset, 0.9, source, region) == {("A", 2)}


def test_damage_peak_does_not_publish_a_partial_or_foreign_maximum():
    bad = _block("B", [8], [1])
    good = _block("A", [8], [0.25])
    source = SimpleNamespace(values=[None, None], bulkDataBlocks=[bad, good])
    fallback = SimpleNamespace(values=[None, None], bulkDataBlocks=[good, good])
    assert damage_blocks.damage_peak(fallback, source, {"A": [8]}, "IP") == 0.25
    # A late count mismatch discards a high peak even when its labels matched.
    source.bulkDataBlocks = [bad]
    assert damage_blocks.damage_peak(fallback, source, {"B": [8]}, "IP") == 0.25
    bad_values = SimpleNamespace(values=[SimpleNamespace(data=math.inf)])
    with pytest.raises(ValueError, match="Non-finite"):
        damage_blocks.damage_peak(bad_values, None, None, "IP")


def test_empty_or_invalid_subset_cannot_be_hidden_by_a_source_block():
    read = _damage_reader()
    region = {"pile": [2]}
    source = SimpleNamespace(values=[None], bulkDataBlocks=[_block("pile", [2], [math.nan])])
    with pytest.raises(ValueError, match="No concrete"):
        read(SimpleNamespace(values=[]), 0.9, source, region)
    with pytest.raises(ValueError, match="Non-finite"):
        read(SimpleNamespace(values=[SimpleNamespace(data=math.nan)]), 0.9, source, region)


def test_bulk_damage_preserves_precision_multiple_points_and_instance_identity():
    def block(name, labels, data):
        return SimpleNamespace(
            instance=SimpleNamespace(name=name), elementLabels=labels,
            data=np.array(data, dtype=np.float32).reshape(-1, 1),
        )

    a = block("A", [1, 1, 2, 2, 3], [0.2, 0.95, 0.9, 0, 0.94])
    b = block("B", [1, 1, 3], [0.92, 0.94, 0])
    # The placeholder values deliberately cannot supply a FieldValue fallback.
    field = SimpleNamespace(values=[None] * 8, bulkDataBlocks=[a, b])
    assert _damage_reader()(field, 0.9) == {("A", 1), ("A", 3), ("B", 1)}
    assert ("A", 2) in _damage_reader()(field, float(np.float32(0.9)))


@pytest.mark.parametrize("fault", ["short", "label_count", "unsupported", "nonfinite"])
def test_damage_fallback_restarts_from_all_field_values(fault):
    owner = SimpleNamespace(name="pile")
    bad = SimpleNamespace(instance=owner, elementLabels=[99], data=[[1.0]])
    blocks = [bad]
    if fault == "label_count":
        bad.data = [[1.0], [0.8]]
    elif fault == "unsupported":
        blocks.append(object())
    elif fault == "nonfinite":
        blocks.append(SimpleNamespace(instance=owner, elementLabels=[2], data=[math.nan]))
    field = SimpleNamespace(bulkDataBlocks=blocks, values=[
        SimpleNamespace(instance=owner, elementLabel=1, data=(0.8,)),
        SimpleNamespace(instance=owner, elementLabel=2, precision="DOUBLE_PRECISION", dataDouble=0.9),
    ])
    assert _damage_reader()(field, 0.9) == {("pile", 2)}
    assert damage_blocks.damage_peak(field, None, None, "IP") == 0.9


def test_missing_or_nonfinite_damage_cannot_fill_a_sector():
    with pytest.raises(ValueError, match="No concrete"):
        _damage_reader()(SimpleNamespace(values=[]), 0.9)
    with pytest.raises(ValueError, match="Non-finite"):
        _damage_reader()(SimpleNamespace(values=[SimpleNamespace(data=math.nan)]), 0.9)


class Field:
    def __init__(self, *values):
        self.values = [SimpleNamespace(data=v) for v in values]
        self.subsets = 0

    def getSubset(self, *, region, position, readOnly):
        assert (region, position, readOnly) == ("concrete", "IP", True)
        self.subsets += 1
        return self


def frame(index, fields):
    return SimpleNamespace(
        incrementNumber=index, frameValue=float(index), fieldOutputs=fields
    )


@pytest.mark.parametrize(
    "current, names, confirmed",
    [
        ((1, 7), [("U",), ("S",), ("PEEQ",)], True),
        ((0, 7), [("S",), ("U",)], False),
        ((1, 8), [("S",), ("U",)], False),
        ((True, 7), [("S",), ("U",)], False),
        (("Load", "Frame 7"), [("S",), ("U",)], False),
        (None, [("U",), ("S",)], False),
        ((1, 7), [("S11",), ("U",)], False),
        ((1, 7), ["S11", "U3"], False),
        ((1, 7), [(), ("U",)], False),
        ((1, 7), None, False),
    ],
)
def test_prescan_needs_every_exact_variable_in_the_requested_frame(current, names, confirmed):
    calls = []
    display = SimpleNamespace(
        setFrame=lambda **kw: calls.append(kw),
        fieldFrame=current,
        fieldVariables=SimpleNamespace(variableList=names),
    )
    confirm = functions("scan_legend_limits.py", {"view_confirms_fields"})["view_confirms_fields"]
    assert confirm(display, {"StepIndex": 1, "FrameIndex": 7}, {"S", "U"}) is confirmed
    assert calls == [{"step": 1, "frame": 7}]


def test_numeric_csv_separates_absence_empty_region_and_measured_zero():
    scope = functions(
        "extract_job.py",
        {"damage_metrics", "concrete_damage_field"}, damage_peak=damage_blocks.damage_peak,
        builtins=builtins,
        INTEGRATION_POINT="IP",
    )
    rows = [
        scope["damage_metrics"](frame(i, fields), "concrete", 0.8)
        for i, fields in enumerate(
            [
                {},
                {"DAMAGET": Field(), "DAMAGEC": Field(0)},
                {"DAMAGET": Field(0), "DAMAGEC": Field()},
                {"DAMAGET": Field(0.1, 0.9), "DAMAGEC": Field(0.4)},
            ]
        )
    ]
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
    stream.seek(0)
    data = list(csv.DictReader(stream))
    assert [r["MaxDAMAGET"] for r in data] == ["", "", "0.0", "0.9"]
    assert [r["MaxDAMAGEC"] for r in data] == ["", "0.0", "", "0.4"]
    assert [r["ThresholdCandidate"] for r in data] == ["", "", "False", "True"]
    assert [r["DAMAGETStatus"] for r in data] == [
        "field_absent",
        "no_concrete_integration_points",
        "available",
        "available",
    ]


@pytest.mark.parametrize(
    "mode", ["late", "earlier", "absent", "unconfirmed", "conflict", "small"]
)
def test_damage_xy_never_supplies_the_contour_or_the_coverage(mode):
    peaks = [0.0, 0.4, 0.9 if mode == "earlier" else 0.7, 0.8, 0.95]
    frames = [frame(i, {"DAMAGET": Field(v)}) for i, v in enumerate(peaks)]
    if mode == "absent":
        frames[1].fieldOutputs.clear()
    if mode == "conflict":
        frames[3].fieldOutputs.clear()
    odb = SimpleNamespace(
        rootAssembly=SimpleNamespace(elementSets={"concrete": "concrete"}),
        steps={"Load": SimpleNamespace(frames=frames)},
    )
    options = SimpleNamespace(setValues=lambda **kw: None)
    display = SimpleNamespace(
        setFrame=lambda step, frame: setattr(options, "index", frame),
        contourOptions=options,
        display=SimpleNamespace(setValues=lambda **kw: None),
    )

    def refresh():
        options.autoMaxValue = peaks[options.index]
        options.autoMinValue = 0.0

    view = SimpleNamespace(
        setValues=lambda **kw: None, forceRefresh=refresh, odbDisplay=display
    )
    checked, covered, log = [], [], []

    def confirm(*args):
        checked.append(True)
        return mode != "absent"

    helpers = SimpleNamespace(
        indexed_step=lambda *a: {
            i: (f.frameValue, f.incrementNumber, f if i in (0, 4) else None)
            for i, f in enumerate(frames)
        },
        damage_step=confirm,
    )
    scanner = functions(
        "scan_legend_limits.py",
        {"scan_open_odb", "available_field"},
        session=SimpleNamespace(Viewport=lambda **kw: view),
        VIEWPORT="Test",
        cae_load_series=helpers,
        time=time,
        os=SimpleNamespace(
            path=SimpleNamespace(
                abspath=os.path.abspath,
                getsize=lambda _: 1024**3 - int(mode == "small"),
            )
        ),
        builtins=builtins,
        active_specs=lambda config: [
            ("PILE_CON_DAMAGET", "DAMAGET", "concrete", None, "IP", False)
        ],
        region_elements=lambda *args: [("pile", 1)],
        element_data=lambda *args: ({}, {1: (0, 0, 0)}),
        longitudinal_data=lambda *args: ({}, {}),
        primary=lambda *args: None,
        set_group=lambda *args: None,
        view_confirms_fields=lambda *args: mode != "unconfirmed",
        INTEGRATION_POINT="IP",
        CONTOURS_ON_DEF="contours",
        ON=True,
        damaged_elements=lambda field, *a: covered.append(field) or {1},
        ring_coverage=lambda *args: 1.0,
    )["scan_open_odb"]
    cfg = {
        "odb_path": "test",
        "start_step": "Load",
        "end_step": "Load",
        "pile_concrete_set": "concrete",
        "pile_display_set": "pile",
        "soil_set": "soil",
        "settings": {"damage_threshold": 0.8, "local_abaqus_release": "2025"},
    }
    if mode == "conflict":
        with pytest.raises(ValueError, match="原始积分点不一致"):
            scanner(odb, cfg, selected_values, log.append)
        return
    result = scanner(odb, cfg, selected_values, log.append)
    assert checked == ([] if mode in ("earlier", "small") else [True])
    assert covered == [
        f.fieldOutputs["DAMAGET"]
        for f, v in zip(frames, peaks, strict=True)
        if v >= 0.8
    ]
    if mode == "absent":
        peaks[1] = None
        assert result["unavailable_fields"] == {
            "PILE_CON_DAMAGET": {"field_absent": [1]}
        }
        assert result["auto_detection"]["first_fracture_sequence_index"] is None
    else:
        assert result["auto_detection"]["prefracture_sequence_index"] == (
            1 if mode == "earlier" else 2
        )
    assert [item["MaxDAMAGET"] for item in result["frame_catalog"]] == peaks
    if mode == "late":
        assert frames[1].fieldOutputs["DAMAGET"].subsets == 0
        assert any("回读全区积分点 2 帧" in line for line in log)


@pytest.mark.parametrize("partial", [True, False])
def test_scanner_selects_fields_on_a_supported_frame_and_reports_coverage(partial):
    frames = [
        frame(i, fields)
        for i, fields in enumerate(
            [
                ({} if partial else {"DAMAGET": Field(0)}),
                {"DAMAGET": Field() if partial else Field(0)},
                {"DAMAGET": Field(0)},
                {"DAMAGET": Field(0.95)},
            ]
        )
    ]
    for f in frames:
        f.fieldOutputs["S"] = Field(15)
    position = {}
    refreshed = []
    options = SimpleNamespace(setValues=lambda **kw: None)

    def set_frame(step, frame):
        position["frame"] = frame

    def set_primary(view, variable, refinement, location):
        # The original implementation called this before selecting a frame.
        assert frames[position["frame"]].fieldOutputs[variable].values
        position["variable"] = variable

    def refresh():
        refreshed.append((position["variable"], position["frame"]))
        values = frames[position["frame"]].fieldOutputs[position["variable"]].values
        options.autoMinValue = options.autoMaxValue = values[0].data

    view = SimpleNamespace(
        setValues=lambda **kw: None,
        forceRefresh=refresh,
        odbDisplay=SimpleNamespace(
            setFrame=set_frame,
            contourOptions=options,
            display=SimpleNamespace(setValues=lambda **kw: None),
        ),
    )
    odb = SimpleNamespace(
        rootAssembly=SimpleNamespace(elementSets={"concrete": "concrete"}),
        steps={"step": SimpleNamespace(frames=frames)},
        close=lambda: None,
    )
    specs = [
        (name, var, "concrete", None, "IP", False)
        for name, var in (
            ("PILE_CON_DAMAGET", "DAMAGET"),
            ("PILE_CON_DAMAGEC", "DAMAGEC"),
            ("PILE_CON_S_MISES", "S"),
        )
    ]
    messages = []
    inspected = []
    scope = functions(
        "scan_legend_limits.py",
        {"scan", "scan_open_odb", "available_field"},
        VIEWPORT="Legend Limit Scanner",
        report=messages.append,
        time=SimpleNamespace(perf_counter=count(1, 1.5).__next__),
        os=os,
        INTEGRATION_POINT="IP",
        CONTOURS_ON_DEF="contours",
        ON=True,
        session=SimpleNamespace(openOdb=lambda **kw: odb, Viewport=lambda **kw: view),
        active_specs=lambda cfg: specs,
        region_elements=lambda *args: [("pile", 1)],
        element_data=lambda *args: ({}, {1: (0, 0, 0)}),
        longitudinal_data=lambda *args: ({}, {}),
        set_group=lambda *args: None,
        primary=set_primary,
        damaged_elements=lambda field, threshold, source, labels: inspected.append((field, source)) or {1},
        ring_coverage=lambda *args: 1.0,
    )
    config = {
        "odb_path": "x",
        "pile_concrete_set": "concrete",
        "pile_display_set": "pile",
        "soil_set": "soil",
        "start_step": "step",
        "end_step": "step",
        "settings": {"damage_threshold": 0.8},
    }
    scan = scope["scan"](config, selected_values)
    damage = frames[3].fieldOutputs["DAMAGET"]
    assert inspected == [(damage, damage)]
    assert all(f.fieldOutputs["DAMAGET"].subsets == 1 for f in frames if "DAMAGET" in f.fieldOutputs)
    assert any("变量 2/3 · PILE_CON_DAMAGEC · 已检查 4/4 帧 · 缺场 4 帧" in line for line in messages)
    assert any("损伤环向覆盖率 · 核对 1 帧" in line for line in messages)
    missing = scan["unavailable_fields"]
    assert missing["PILE_CON_DAMAGEC"] == {"field_absent": [0, 1, 2, 3]}
    catalog = scan["frame_catalog"]
    assert all(
        f["ranges"]["PILE_CON_S_MISES"] == {"min": 15, "max": 15} for f in catalog
    )
    assert (
        catalog[2]["FractureCandidate"] is False
        and catalog[2]["DamageAngularCoverage"] == 0
    )
    detect = scan["auto_detection"]
    assert detect["first_observed_candidate_sequence_index"] == 3
    assert detect["evaluated_frames"] == (2 if partial else 4)
    if partial:
        assert missing["PILE_CON_DAMAGET"] == {
            "field_absent": [0],
            "no_concrete_integration_points": [1],
        }
        assert all(
            catalog[i][key] is None
            for i in (0, 1)
            for key in ("MaxDAMAGET", "DamageAngularCoverage", "FractureCandidate")
        )
        assert detect["first_fracture_sequence_index"] is None and choose_sequences(
            scan, "auto"
        ) == [3]
    else:
        assert "PILE_CON_DAMAGET" not in missing
        assert detect["first_fracture_sequence_index"] == 3 and choose_sequences(
            scan, "auto"
        ) == [2, 3]

    for mode, expression, override, expected in [
        ("manual", "3-2，0", -1, [0, 2, 3]),
        ("auto", "", 1, [1, 3]),
        ("auto", "", -1, [3] if partial else [2, 3]),
    ]:
        refreshed.clear()
        name = "PILE_CON_S_MISES"
        plan = {"fields": [name], "mode": mode, "expression": expression, "override": override}
        limited = scope["scan"](dict(config, static_ranges_v1=plan), selected_values)
        assert [i for k, i in refreshed if k == "S"] == expected
        assert [i for k, i in refreshed if k == "DAMAGET"] == (
            [2, 3] if partial else [0, 1, 2, 3]
        )
        assert limited["auto_detection"] == detect
        assert limited["unavailable_fields"] == missing
        for i, row in enumerate(limited["frame_catalog"]):
            original = catalog[i]
            if i not in expected:
                original = dict(original, ranges={
                    k: v for k, v in original["ranges"].items() if k != name
                })
            assert row == original

    # Keep the original selection and absence audit, even when a previous
    # observation means only one of the requested limits is still needed.
    refreshed.clear()
    plan = {"fields": [name], "mode": "manual", "expression": "2,3", "override": -1,
            "remaining": {name: [0, 2]}}
    supplement = scope["scan"](dict(config, static_ranges_v1=plan), selected_values)
    assert [i for k, i in refreshed if k == "S"] == [2]
    assert supplement["unavailable_fields"] == missing
    assert name not in supplement["frame_catalog"][3]["ranges"]


def test_new_snapshots_cannot_reuse_old_zero_filled_assets_or_unqualified_prescans():
    for build, key in (
        (prescan_config_snapshot, "prescan_pipeline_version"),
        (numeric_config_snapshot, "numeric_pipeline_version"),
    ):
        now = build({})
        old = dict(now)
        if key == "prescan_pipeline_version":
            old.pop(key)
        else:
            old[key] = 2
        assert stable_config_hash(old) != stable_config_hash(now)


@pytest.mark.parametrize("group_renderer", [False, True])
@pytest.mark.parametrize("use_prescan", [False, True])
def test_optional_damage_frames_and_last_static_follow_real_frame_availability(
    tmp_path, group_renderer, use_prescan
):
    # The first frame is present in another region, the second is a real zero,
    # and the selected last frame omits the field entirely.
    frames = [
        frame(0, {"DAMAGET": Field()}),
        frame(1, {"DAMAGET": Field(0)}),
        frame(2, {}),
    ]
    timeline = [
        {
            "SequenceIndex": i,
            "StepIndex": 0,
            "FrameIndex": i,
            "StepName": "step",
            "frame": f,
        }
        for i, f in enumerate(frames)
    ]
    spec = {"name": "PILE_CON_DAMAGET", "variable": "DAMAGET", "set": "concrete"}
    reasons = {
        "PILE_CON_DAMAGET": {"no_concrete_integration_points": [0], "field_absent": [2]}
    }
    config = {"unavailable_fields": reasons} if use_prescan else {}
    owner = SimpleNamespace(elementSets={"concrete": "concrete"})
    no_op = lambda *a, **k: None
    projections = []
    prints = []
    view = SimpleNamespace(
        odbDisplay=SimpleNamespace(
            setValues=no_op,
            setFrame=no_op,
            displayGroup=SimpleNamespace(replace=no_op),
            display=SimpleNamespace(setValues=no_op),
            commonOptions=SimpleNamespace(setValues=no_op),
        ),
        view=SimpleNamespace(
            setViewpoint=no_op, fitView=no_op, setProjection=lambda **kw: projections.append(kw)
        ),
    )
    common = {
        "os": os,
        "builtins": builtins,
        "traceback": traceback,
        "INTEGRATION_POINT": "IP",
        "PNG": "png",
        "CONTOURS_ON_UNDEF": "UNDEF",
        "CONTOURS_ON_DEF": "DEF",
        "OFF": False,
        "ON": True,
        "odb": SimpleNamespace(
            rootAssembly=owner, steps={"step": SimpleNamespace(frames=frames)}
        ),
        "viewport": view,
        "dgo": SimpleNamespace(LeafFromElementSets=no_op),
        "concrete_region": "concrete",
        "session": SimpleNamespace(
            printToFile=lambda *, fileName, **kw: prints.append(Path(fileName).name)
        ),
        "primary_variable": no_op,
        "log": no_op,
        "set_animation_limits": no_op,
        "set_static_limits": no_op,
        "timeline": timeline,
        "full_timeline": timeline,
        "selected_timeline": timeline,
        "frame_root": str(tmp_path),
        "contour_dir": str(tmp_path),
        "config": config,
        "unavailable_fields": reasons if use_prescan else {},
        "settings": {"camera_view_vector": (0, 1, 0), "camera_up_vector": (0, 0, 1)},
    }
    if group_renderer:
        scope = functions(
            "render_group_contours_core.py",
            {"field_available", "display_frame", "render", "print_png", "notify_frame"},
            **common,
            selection=None,
            steps=common["odb"].steps,
            step_names=("step",),
            frames_by_step={},
            field_names_by_frame={},
            time=SimpleNamespace(perf_counter=count(0.0, 0.25).__next__),
            render_seconds=dict.fromkeys(("fieldLookup", "frameSwitch", "limits", "frames", "still"), 0.0),
            check_member_scan=no_op,
            unavailable_sequences={"PILE_CON_DAMAGET": {0, 2}} if use_prescan else {},
            animation_legend_ranges={},
            legend_ranges={},
        )
    else:
        scope = functions(
            "extract_job.py",
            {"render", "concrete_damage_field"},
            SHADED="shaded", FREE="free", PARALLEL="parallel",
            **common,
            safe_name=str,
        )
    scope["render"](spec)
    assert prints == ["0001_step_F0001"]
    if not group_renderer:
        # Only a soil XZ cut should override the original pile projection.
        assert not projections
    if group_renderer:
        assert scope["render_seconds"] == {
            "fieldLookup": 1.0, "frameSwitch": 0.25, "limits": 0.25, "frames": 0.25, "still": 0.0,
        }
    assert scope["unavailable_fields"] == reasons

    def printer_failure(**kwargs):
        raise OSError("CAE image write failed")

    scope["session"].printToFile = printer_failure
    with pytest.raises(IOError, match="image write failed"):
        scope["render"](spec)


@pytest.mark.parametrize("skip", [False, True])
@pytest.mark.parametrize("mode", ["still", "paired", "animation_with_cached_still", "last"])
def test_manual_view_handoff_uses_first_available_frame(tmp_path, skip, mode):
    field = "PILE_U_MAG"
    frames = [{"StepName": "Load", "FrameIndex": n, "SequenceIndex": n} for n in range(4)]
    anchor = {"field": field, "static": True}
    cached = mode == "animation_with_cached_still"
    animate = mode in ("paired", "animation_with_cached_still")
    events = []

    def display(spec, row):
        n = row["FrameIndex"]
        events.append(n)
        return n != 0 or not skip

    def ignore(*args, **kwargs):
        pass

    scope = functions(
        "render_group_contours_core.py", {"render"},
        config={
            "manual_view_basis": "timeline_v1",
            "viewport_anchors": [anchor] if cached else [],
            "output_selection": {
                "staticFields": [] if cached else [field],
                "animationFields": [field] if animate else [],
            },
        },
        viewport=SimpleNamespace(
            view=SimpleNamespace(setViewpoint=ignore, fitView=lambda: events.append("fit")),
            odbDisplay=SimpleNamespace(
                setValues=ignore, display=SimpleNamespace(setValues=ignore),
                displayGroup=SimpleNamespace(replace=ignore),
            ),
        ),
        dgo=SimpleNamespace(LeafFromElementSets=ignore), os=os,
        OFF=False, CONTOURS_ON_DEF="DEF", frame_root=str(tmp_path), contour_dir=str(tmp_path),
        full_timeline=frames, selected_timeline=[frames[2]], unavailable_sequences={},
        last_view=field if mode == "last" else "PILE_CON_S_MISES",
        settings={"camera_view_vector": (0, 1, 0), "camera_up_vector": (0, 0, 1)},
        display_frame=display, primary_variable=ignore, time=SimpleNamespace(perf_counter=lambda: 0.0),
        render_seconds={"limits": 0.0}, log=ignore, notify_frame=ignore,
        print_png=lambda base, kind: events.append(kind),
        check_member_scan=ignore, set_animation_limits=ignore, set_static_limits=ignore,
        legend_ranges={}, animation_legend_ranges={},
    )
    result = scope["render"]({"name": field, "variable": "U", "set": "pile"})
    assert result == (anchor if cached else None)
    assert events.count("fit") == 1
    assert events.count("still") == int(not cached)
    assert events.count("frames") == (4 - int(skip) if animate else 0)
    if not cached:
        assert events[events.index("still") - 1] == 2
    assert events[-1] == ("still" if mode == "last" else int(skip))


@pytest.mark.parametrize("still", [True, False])
@pytest.mark.parametrize("stable", [True, False])
def test_parallel_viewport_fits_first_valid_frame_without_publishing(tmp_path, still, stable):
    events = []
    anchor = {"field": "PILE_U_MAG", "static": still}
    timeline = list(range(5))

    def display(spec, row):
        events.append(row)
        return row not in (0, 4)

    def ignored(**kwargs):
        pass

    scope = functions(
        "render_group_contours_core.py", {"render"},
        config={"viewport_anchors": [anchor], "output_selection": {
            "staticFields": [], "animationFields": ["PILE_CON_S_MISES"],
        }},
        viewport=SimpleNamespace(
            view=SimpleNamespace(setViewpoint=ignored, fitView=lambda: events.append("fit")),
            odbDisplay=SimpleNamespace(
                setValues=ignored, display=SimpleNamespace(setValues=ignored),
                displayGroup=SimpleNamespace(replace=ignored),
            ),
        ),
        dgo=SimpleNamespace(LeafFromElementSets=ignored),
        os=os, OFF=False, CONTOURS_ON_DEF="DEF", frame_root=str(tmp_path),
        full_timeline=timeline, selected_timeline=[1, 2], unavailable_sequences={},
        settings={"camera_view_vector": (0, 1, 0), "camera_up_vector": (0, 0, 1)},
        display_frame=display, primary_variable=lambda *args: None,
    )
    if stable:
        scope["config"]["manual_view_basis"] = "timeline_v1"
    spec = {"name": "PILE_U_MAG", "variable": "U", "set": "pile"}
    assert scope["render"](spec) == anchor
    transition = ([] if stable else [2]) if still else [4, 3]
    assert events == [0, 1, "fit", *transition]
    assert not list(tmp_path.iterdir())


def test_new_group_request_cannot_skip_unexpected_field_loss_even_with_manual_limit():
    scope = functions(
        "render_group_contours_core.py",
        {"field_available"},
        steps={"s": SimpleNamespace(frames=[frame(0, {})])},
        step_names=("s",),
        frames_by_step={},
        field_names_by_frame={},
        unavailable_sequences={},
        unavailable_fields={},
        config={
            "unavailable_fields": {},
            "legend_ranges": {"PILE_CON_DAMAGET": {"min": 0, "max": 1}},
        },
    )
    with pytest.raises(RuntimeError, match="availability changed"):
        scope["field_available"](
            {"name": "PILE_CON_DAMAGET", "variable": "DAMAGET"},
            {"SequenceIndex": 0, "StepIndex": 0, "FrameIndex": 0},
        )


def test_group_fields_shared_by_step_and_frame_without_skipping_region_checks():
    reads = []
    switches = []

    class Sequence:
        def __init__(self, label):
            self.label = label

        def __getitem__(self, index):
            reads.append((self.label, index))
            fields = {"U": Field(0)}
            if self.label == "load" and index == 0:
                fields["S"] = Field(1)
            return frame(index, fields)

    class Step:
        def __init__(self, label):
            self.label = label
            self.accesses = 0

        @property
        def frames(self):
            self.accesses += 1
            return Sequence(self.label)

    steps = {name: Step(name) for name in ("load", "restart", "unused")}
    scope = functions(
        "render_group_contours_core.py",
        {"field_available", "display_frame"},
        steps=steps,
        step_names=tuple(steps),
        frames_by_step={},
        field_names_by_frame={},
        unavailable_sequences={"soil": {0}},
        config={"unavailable_fields": {}},
        time=SimpleNamespace(perf_counter=lambda: 0.0),
        render_seconds={"fieldLookup": 0.0, "frameSwitch": 0.0},
        viewport=SimpleNamespace(odbDisplay=SimpleNamespace(setFrame=lambda **kw: switches.append(kw))),
    )
    show = scope["display_frame"]
    pile = {"name": "pile", "variable": "S"}
    displacement = {"name": "disp", "variable": "U"}
    first = {"SequenceIndex": "0", "StepIndex": "0", "FrameIndex": "0"}
    assert show(pile, first)
    assert show(displacement, first)
    assert not show({"name": "soil", "variable": "S"}, first)
    for step, index in ((0, 1), (1, 0)):
        row = {"SequenceIndex": 1 + step, "StepIndex": step, "FrameIndex": index}
        assert show(displacement, row)
        with pytest.raises(RuntimeError, match="availability changed"):
            show(pile, row)
    for invalid in ("StepIndex", "FrameIndex"):
        with pytest.raises(ValueError, match="step/frame"):
            show(displacement, {**first, invalid: -1})
    assert reads == [("load", 0), ("load", 1), ("restart", 0)]
    assert [step.accesses for step in steps.values()] == [1, 1, 0]
    assert scope["field_names_by_frame"] == {(0, 0): {"S", "U"}, (0, 1): {"U"}, (1, 0): {"U"}}
    assert switches == [
        {"step": 0, "frame": 0}, {"step": 0, "frame": 0},
        {"step": 0, "frame": 1}, {"step": 1, "frame": 0},
    ]


def test_old_damage_request_still_queries_each_concrete_region_in_same_frame():
    regions = []

    class Damage:
        def getSubset(self, *, region, position, readOnly):
            assert position == "IP" and readOnly
            regions.append(region)
            return Field(0) if region == "solid" else Field()

    scope = functions(
        "render_group_contours_core.py",
        {"field_available"},
        steps={"s": SimpleNamespace(frames=[frame(0, {"DAMAGET": Damage()})])},
        step_names=("s",),
        frames_by_step={},
        field_names_by_frame={},
        unavailable_sequences={},
        unavailable_fields={},
        config={},
        odb=SimpleNamespace(rootAssembly=SimpleNamespace(elementSets={"a": "solid", "b": "empty"})),
        INTEGRATION_POINT="IP",
    )
    item = {"SequenceIndex": 0, "StepIndex": 0, "FrameIndex": 0}
    assert scope["field_available"]({"name": "first", "variable": "DAMAGET", "set": "a"}, item)
    assert not scope["field_available"]({"name": "second", "variable": "DAMAGET", "set": "b"}, item)
    assert regions == ["solid", "empty"]
    assert scope["unavailable_fields"] == {"second": {"no_concrete_integration_points": [0]}}


@pytest.fixture
def view_scan():
    raw_reads, switches = [], []

    class Frames:
        def __len__(self):
            return 2

        def __getitem__(self, i):
            raw_reads.append(i)
            return frame(i, {"U": Field(0)})

    def switch(*, step, frame):
        switches.append((step, frame))
        display.fieldFrame = (step, frame)
        display.fieldVariables = SimpleNamespace(variableList=[("S", "Stress"), ("U",)])

    display = SimpleNamespace(setFrame=switch)
    scope = functions(
        "render_group_contours_core.py",
        {"current_frame_has_variable", "field_available", "display_frame"},
        steps={key: SimpleNamespace(frames=Frames()) for key in ("a", "b")},
        step_names=("a", "b"),
        frames_by_step={},
        field_names_by_frame={},
        unavailable_sequences={"concrete": {0}},
        config={"unavailable_fields": {}, "render_request_id": "group"},
        time=SimpleNamespace(perf_counter=lambda: 0.0),
        render_seconds={"fieldLookup": 0.0, "frameSwitch": 0.0},
        viewport=SimpleNamespace(odbDisplay=display),
    )
    row = {"StepName": "a", "StepIndex": "0", "FrameIndex": "1", "SequenceIndex": "1"}
    return scope["display_frame"], display, row, switches, raw_reads


def test_group_checks_current_view_after_switch_and_skips_known_gaps(view_scan):
    show, _, row, switches, reads = view_scan
    spec = {"name": "concrete", "variable": "S"}
    assert not show(spec, dict(row, SequenceIndex=0, FrameIndex=0))
    assert show(spec, row)
    assert show({"name": "pile", "variable": "U"}, row)
    assert show(spec, dict(row, StepIndex=1, StepName="b", SequenceIndex=2))
    assert switches == [(0, 1), (0, 1), (1, 1)]
    assert reads == []


@pytest.mark.parametrize("state", ["missing", "unsupported", "user_step", "malformed", "partial"])
def test_group_rechecks_inconclusive_view_and_fails_on_true_field_loss(view_scan, state):
    show, display, row, switches, reads = view_scan
    switch = display.setFrame

    def changed_view(**kwargs):
        switch(**kwargs)
        if state == "unsupported":
            del display.fieldVariables
        elif state == "user_step":
            display.fieldFrame = ("a", "frame 1")
        elif state == "malformed":
            display.fieldVariables.variableList = [()]
        elif state == "partial":
            display.fieldVariables.variableList = [("S33",), ("UR",)]
        else:
            display.fieldVariables.variableList = []

    display.setFrame = changed_view
    assert show({"name": "pile", "variable": "U"}, row)
    with pytest.raises(RuntimeError, match="availability changed"):
        show({"name": "concrete", "variable": "S"}, row)
    assert reads == [1]
    assert switches == [(0, 1), (0, 1)]


@pytest.mark.parametrize(
    "bad",
    [{"StepName": "b"}, {"StepIndex": -1}, {"StepIndex": 2}, {"FrameIndex": 2}, {"FrameIndex": -1}],
)
def test_group_rejects_invalid_frame_before_cae_can_clamp(view_scan, bad):
    show, _, row, switches, reads = view_scan
    with pytest.raises(ValueError, match="index at sequence 1"):
        show({"name": "pile", "variable": "U"}, dict(row, **bad))
    assert not reads and not switches


def test_group_rejects_wrong_display_frame_even_when_variable_matches(view_scan):
    show, display, row, _, reads = view_scan
    display.setFrame = lambda **kw: None
    display.fieldFrame = (0, 0)
    display.fieldVariables = SimpleNamespace(variableList=[("U",)])
    with pytest.raises(RuntimeError, match="Unexpected display frame"):
        show({"name": "pile", "variable": "U"}, row)
    assert not reads
