import json
from types import SimpleNamespace as Obj

import pytest
from openpyxl import load_workbook

from modules.postprocessor.abaqus_scripts.selected_values import (
    TIME,
    add_history,
    collect_history,
    prepare_history,
    timeline,
)
from modules.postprocessor.cache import (
    numeric_config_snapshot,
    numeric_payload_validation_errors,
    prescan_config_snapshot,
)
from modules.postprocessor.output_selection import (
    COMPONENTS,
    HISTORIES,
    SHARING_COMPONENTS,
    check_selection,
    configure_scan,
    derive_sharing,
    finalize_selected,
    normalize_selection,
    validate_selected,
    write_selected,
)
from modules.postprocessor.postprocess_core import finalize_render_output
from modules.postprocessor.postprocess_execution import PostprocessOptions
from modules.postprocessor.render_integrity import MANIFEST, verify_render_manifest
from modules.postprocessor.result_catalog import classify_result
from tests.postprocessor.test_render_integrity import render_case


def plan(data=(), still=(), gif=()):
    return dict(data=list(data), staticFields=list(still), animationFields=list(gif))


@pytest.mark.parametrize(
    "bad",
    [
        None,
        {},
        plan(),
        dict(plan(["RF3"]), extra=[]),
        plan(["FULL", "U3"]),
        plan(["U3", "U3"]),
        plan(["unknown"]),
        plan(still=["RF3"]),
        plan(gif=["FULL"]),
        dict(plan(), data="U3"),
        plan([{}]),
    ],
)
def test_strict_selection(bad):
    with pytest.raises(ValueError):
        normalize_selection(bad)


def test_direct_plan_orders_mixed_choices_and_owns_a_copy(tmp_path):
    def options(selection):
        return PostprocessOptions("abaqus", tmp_path, 1, False, False, "element_cut", 0, {}, selection)

    data = ["REBAR", "U3", "RF3", "H_CFN3"]
    raw = plan(data, ["REBAR_LONG_S11_UNDEFORMED", "PILE_U_MAG"], ["PILE_U_MAG"])
    chosen = options(raw)
    assert chosen.selection == normalize_selection(raw)
    assert chosen == options(plan(reversed(data), reversed(raw["staticFields"]), ["PILE_U_MAG"]))
    assert raw["data"] == data
    raw["data"].clear()
    assert chosen.selection["data"] == sorted(data)
    assert options(None).selection is None
    for invalid in (plan(["U3", "U3"]), plan(["invalid"]), plan(), plan(["FULL", "REBAR"])):
        with pytest.raises(ValueError):
            options(invalid)


@pytest.mark.parametrize(("keys", "reason"), [
    (["U3", "U3"], "重复变量"),
    (["U3", "RF3"], "顺序"),
    (["RF3", "U3"], "缺少时间轴"),
])
def test_saved_assets_reject_inconsistent_selections_before_reading_tables(tmp_path, keys, reason):
    with pytest.raises(ValueError, match=reason):
        validate_selected(tmp_path, {"selected_data": keys}, {})


def test_dependency_union_and_cache_identity():
    def config(data, still=(), gif=(), mode="manual"):
        payload = dict(
            odb_path="test",
            pile_display_set="pile",
            pile_concrete_set="concrete",
            frame_mode=mode,
            prefracture_sequence_index=-1,
            load_set="n",
        )
        configure_scan(payload, normalize_selection(plan(data, still, gif)))
        return payload

    load = config(["U3", "RF3"])
    assert load["scan_fields"] == []
    curve = ["LOAD_SHARING", "H_CFN3", "U3", "RF3"]
    automatic = config(curve, mode="auto")
    all_frames = config(curve, mode="all")
    assert automatic["scan_fields"] == ["PILE_CON_DAMAGET"]
    assert all_frames["scan_fields"] == []
    assert numeric_config_snapshot(automatic) != numeric_config_snapshot(all_frames)
    assert prescan_config_snapshot(automatic) != prescan_config_snapshot(all_frames)
    still = config(["RF3", "U3"], ["PILE_U_MAG"])
    assert still["scan_fields"] == ["PILE_U_MAG"]
    assert numeric_config_snapshot(load) == numeric_config_snapshot(still)
    assert prescan_config_snapshot(load) != prescan_config_snapshot(still)
    assert numeric_config_snapshot(load) != numeric_config_snapshot(config(["U3"]))
    mixed = config(["PILE_U_MAG"], ["PILE_U_MAG"], ["PILE_CON_S_MISES"], "auto")
    assert mixed["scan_fields"] == [
        "PILE_CON_DAMAGET",
        "PILE_CON_S_MISES",
        "PILE_U_MAG",
    ]
    with pytest.raises(ValueError, match="集合"):
        config([], ["PILE_STEEL_S_MISES"])
    mixed["selected_sequence_indices"] = [0]
    with pytest.raises(ValueError, match="末帧"):
        check_selection(mixed, {"frame_catalog": [{"SequenceIndex": 0, "ranges": {}}]})


def test_reader_never_invents_missing_values():
    subset = Obj(
        values=[
            Obj(data=(1, 2, 3)),
            Obj(precision="DOUBLE_PRECISION", dataDouble=(4, 5, 6)),
        ]
    )
    fields = {
        name: Obj(getSubset=lambda region: subset) for name in ("RF", "U", "UR", "RM")
    }
    outputs = {
        name[2:] + " ASSEMBLY": Obj(data=[(0, -1.5), (0.03, 0)]) for name in HISTORIES
    }
    steps = {
        name: Obj(
            frames=[
                Obj(frameValue=t, incrementNumber=i, fieldOutputs=fields)
                for i, t in enumerate([0, 0.1])
            ],
            historyRegions={"contact": Obj(historyOutputs=outputs)},
        )
        for name in ("First", "Next")
    }
    odb = Obj(steps=steps, rootAssembly=Obj(nodeSets={"N": "n"}))
    cfg = dict(
        load_set="N",
        start_step="First",
        end_step="Next",
        output_selection=plan([*COMPONENTS, *HISTORIES]),
    )
    scan = {"frame_catalog": timeline(odb, cfg)}
    add_history(scan, prepare_history(odb, cfg))
    assert [r["TotalTime"] for r in scan["frame_catalog"]] == [0, 0.1, 0.2]
    assert scan["frame_catalog"][2]["load"] == {
        key: [5, 7, 9][int(key[-1]) - 1] for key in COMPONENTS
    }
    assert len(scan["history_samples"]["CFN3"]) == 4
    assert scan["history_samples"]["CFN3"][1] == [
        "First",
        "contact",
        "CFN3 ASSEMBLY",
        0.03,
        0,
    ]
    outputs.pop("CFN3 ASSEMBLY")
    with pytest.raises(ValueError, match="CFN3"):
        add_history(scan, prepare_history(odb, cfg))
    del fields["UR"]
    with pytest.raises(ValueError, match="Missing UR"):
        timeline(odb, cfg)


def test_missing_histories_checked_together_before_field_reads(tmp_path, monkeypatch):
    import sys

    from modules.postprocessor.abaqus_scripts import selected_values as reader

    def step(**values):
        outputs = {k + " PILE": Obj(data=v) for k, v in values.items()}
        return Obj(historyRegions={"R": Obj(historyOutputs=outputs)})

    steps = {
        "A": step(CFT1=[(1, 1)]),
        "B": step(CFN3=[], CFT2=None),
        "C": step(CFN3=[(0, 0)], CFT2=[]),
    }
    closed = []
    odb = Obj(steps=steps, close=lambda: closed.append(True))

    def opened(**kwargs):
        assert kwargs["readOnly"]
        return odb

    monkeypatch.setitem(sys.modules, "odbAccess", Obj(openOdb=opened))
    monkeypatch.setattr(reader, "timeline", lambda *_a, **_k: pytest.fail("read fields before checking history"))
    cfg = {
        "odb_path": "x", "start_step": "B", "end_step": "C",
        "output_selection": plan(["U3", "H_CFT2", "H_CFN3", "H_CFT1", "H_CFSM"]),
    }
    job, reply = tmp_path / "job.json", tmp_path / "result.json"
    job.write_text(json.dumps(cfg), encoding="utf-8")
    with pytest.raises(ValueError, match="^No history output for CFSM, CFT1, CFT2$"):
        reader.write_channels(job, reply)
    assert closed == [True] and not reply.exists()
    with pytest.raises(ValueError, match="早于"):
        prepare_history(odb, dict(cfg, start_step="C", end_step="A"))
    with pytest.raises(ValueError, match="找不到分析步"):
        prepare_history(odb, dict(cfg, end_step="Missing"))
    steps["C"] = step(CFN3=[(0, float("nan"))])
    with pytest.raises(ValueError, match="Invalid history sample"):
        prepare_history(odb, cfg)


def test_prepared_history_uses_one_read_for_both_raw_and_aligned_channels():
    class Once:
        reads = 0

        @property
        def data(self):
            self.reads += 1
            assert self.reads == 1
            return [(0, 0), (1, -4)]

    source = Once()
    region = Obj(historyOutputs={"CFN3 PILE": source})
    odb = Obj(steps={"A": Obj(historyRegions={"R": region})})
    cfg = {
        "start_step": "A", "end_step": "A", "collect_contact_v1": True,
        "output_selection": plan(["H_CFN3"]),
    }
    prepared = prepare_history(odb, cfg)
    assert source.reads == 1
    scan = {"frame_catalog": [{"StepName": "A", "StepTime": 0.25}]}
    add_history(scan, prepared)
    assert scan["history_samples"]["CFN3"] == [
        ["A", "R", "CFN3 PILE", 0, 0], ["A", "R", "CFN3 PILE", 1, -4],
    ]
    assert scan["contact_history_v1"] == {"columns": ["PILE_CFN3_N"], "rows": [[-1]]}
    assert prepare_history(None, {"output_selection": plan(["U3"])}) is None


@pytest.mark.parametrize("omitted", ["CFN3 KEY-1-2", "CAREA KEY-1-1", "CFS1 PILE"])
def test_raw_contact_inventory_discarded_on_any_unrequested_contact(omitted):
    class Hidden:
        @property
        def data(self):
            pytest.fail("Unselected history must never be read")

    outputs = {
        "CFN1 KEY-1-1": Obj(data=[(0, 1)]),
        omitted: Hidden(),
        "CFN1 KEY-1-2": Obj(data=[(0, 2)]),
    }
    odb = Obj(steps={"A": Obj(historyRegions={"R": Obj(historyOutputs=outputs)})})
    cfg = {"start_step": "A", "end_step": "A", "output_selection": plan(["H_CFN1"])}
    scan = {}
    add_history(scan, prepare_history(odb, cfg))
    assert list(scan) == ["history_samples"]
    assert len(scan["history_samples"]["CFN1"]) == 2


def test_raw_contact_inventory_is_bounded_to_chosen_steps_and_replays_original_order():
    from modules.postprocessor.abaqus_scripts.selected_values import contact_from_raw

    regions = {
        "R1": Obj(historyOutputs={
            "CFN3 KEY-1-2": Obj(data=[(0, 0), (1, 8)]),
            "ALLIE": Obj(data=[(0, 123)]),
            "CFS1 PILE": Obj(data=[(0, 0), (0.5, 5)]),
        }),
        "R2": Obj(historyOutputs={"CFN3 KEY_1_2": Obj(data=[(0, -1), (0.5, 1)])}),
    }
    odb = Obj(steps={
        "Before": Obj(historyRegions={"R": Obj(historyOutputs={"CFN1 PILE": None})}),
        "A": Obj(historyRegions=regions),
        "B": Obj(historyRegions={"R": Obj(historyOutputs={"CFN3 KEY-1-2": Obj(data=[(0, 0)])})}),
    })
    cfg = {"start_step": "A", "end_step": "B", "output_selection": plan(["H_CFN3", "H_CFS1"])}
    frames = [{"StepName": name, "StepTime": t} for name, t in (("A", 0.25), ("A", 1), ("B", 1))]
    raw = {"frame_catalog": frames}
    add_history(raw, prepare_history(odb, cfg))
    assert "contact_history_v1" not in raw
    aligned = contact_from_raw(raw, {"CFN3", "CFS1"}, lambda: None)
    assert aligned == {"columns": ["KEY_1_2_CFN3_N", "PILE_CFS1_N"], "rows": [[2, 2.5], [9, 5], [0, ""]]}
    direct = {"frame_catalog": frames}
    add_history(direct, prepare_history(odb, dict(cfg, collect_contact_v1=True)))
    assert direct["contact_history_v1"] == aligned
    assert "raw_contact_sources_v1" not in direct


def test_time_offsets_read_only_required_frames_and_never_repeat_a_tail():
    class Frames:
        def __init__(self, *times):
            self.times = times
            self.reads = []

        def __len__(self):
            return len(self.times)

        def __getitem__(self, i):
            assert i not in self.reads
            self.reads.append(i)
            return Obj(frameValue=self.times[i], incrementNumber=i)

    steps = {
        "Gravity": Obj(frames=Frames(0, 2.5)),
        "First": Obj(frames=Frames(0, 1, 2)),
        "Empty": Obj(frames=Frames()),
        "Single": Obj(frames=Frames(0.25)),
        "Last": Obj(frames=Frames(0, 0.25, 1.25)),
        "Ignored": Obj(frames=Frames(0, 2.0)),
    }
    config = {"start_step": "First", "end_step": "Last"}
    rows = timeline(Obj(steps=steps), config)
    assert [s.frames.reads for s in steps.values()] == [[1], [0, 1, 2], [], [0], [1, 2], []]
    assert [row["TotalTime"] for row in rows] == [2.5, 3.5, 4.5, 5.0, 6.0]
    assert [row["FrameIndex"] for row in rows] == [0, 1, 2, 1, 2]


def test_read_all_load_components_with_one_frame_repository_access():
    reads = []

    class Frame:
        incrementNumber = 0
        frameValue = 0.0

        @property
        def fieldOutputs(self):
            reads.append(1)
            field = Obj(getSubset=lambda region: Obj(values=[Obj(data=(1, 2, 3))]))
            return dict.fromkeys(("U", "UR", "RF", "RM"), field)

    odb = Obj(
        steps={"Step": Obj(frames=[Frame()])}, rootAssembly=Obj(nodeSets={"N": "n"})
    )
    config = dict(
        load_set="N",
        output_selection=plan(COMPONENTS),
        start_step="Step",
        end_step="Step",
    )
    observed = []
    (row,) = timeline(
        odb,
        config,
        lambda row, frame, outputs: observed.append(set(outputs)),
        verified=[],
    )
    assert observed == [{"U", "UR", "RF", "RM"}]
    assert reads == [1] and set(row["load"]) == set(COMPONENTS)


@pytest.mark.parametrize("field,mate", [("U", "RF"), ("RF", "U")])
@pytest.mark.parametrize("product", ["AXIAL", "MOMENT", "REBAR"])
@pytest.mark.parametrize("case", ["complete", "multiple", "field", "plain", "missing", "bad", "invalid"])
def test_optional_load_pair_only_for_single_node_data_scans(field, mate, product, case):
    calls = []
    nodes = [[object(), object()]] if case == "multiple" else [[object()]]
    region = Obj(nodes=nodes)

    def frame(index):
        def subset(vector, region):
            calls.append((index, vector))
            if vector == mate and index == 1 and case == "invalid":
                raise RuntimeError("unsupported output")
            last = float("nan") if index == 1 and vector == mate and case == "bad" else 7.5
            return Obj(values=[Obj(precision="DOUBLE_PRECISION", dataDouble=(index, -2, last))])

        outputs = {field: Obj(getSubset=lambda region: subset(field, region))}
        if index != 1 or case != "missing":
            outputs[mate] = Obj(getSubset=lambda region: subset(mate, region))
        return Obj(frameValue=index, incrementNumber=index, fieldOutputs=outputs)

    odb = Obj(
        steps={"A": Obj(frames=[frame(i) for i in range(3)])},
        rootAssembly=Obj(nodeSets={"LOAD": region}),
    )
    pair = {}
    cfg = {
        "start_step": "A", "end_step": "A", "load_set": "LOAD",
        "scan_fields": ["PILE_U_MAG"] if case == "field" else [],
        "output_selection": {"data": [field + "2"] + ([] if case == "plain" else [product])},
    }
    result = timeline(odb, cfg, siblings={}, pair=pair)
    assert [r["load"] for r in result] == [{field + "2": -2}] * 3
    assert [i for i, k in calls if k == field] == [0, 1, 2]
    if case == "complete":
        assert pair == {mate + "1": [0, 1, 2], mate + "2": [-2] * 3, mate + "3": [7.5] * 3}
        assert [i for i, k in calls if k == mate] == [0, 1, 2]
    else:
        assert not pair
        expected = {"bad": [0, 1], "missing": [0], "invalid": [0, 1]}
        assert [i for i, k in calls if k == mate] == expected.get(case, [])
    del odb.steps["A"].frames[1].fieldOutputs[field]
    with pytest.raises(ValueError, match="Missing"):
        timeline(odb, cfg, siblings={}, pair={})


@pytest.mark.parametrize("field", ["U", "UR", "RF", "RM"])
def test_other_directions_share_one_subset_and_preserve_only_complete_sums(field):
    calls = []

    def frame(t, last):
        def subset(region):
            calls.append((region, t))
            return Obj(
                values=[
                    Obj(data=(1, 2, 3)),
                    Obj(precision="DOUBLE_PRECISION", dataDouble=last),
                ]
            )

        return Obj(
            frameValue=t,
            incrementNumber=t * 2,
            fieldOutputs={field: Obj(getSubset=subset)},
        )

    odb = Obj(
        steps={
            "A": Obj(frames=[frame(0, (4, 5, 6)), frame(1, (-4, -5, -6))]),
            "B": Obj(frames=[frame(0, ()), frame(2, (0.25, 0.5, 1.5))]),
        },
        rootAssembly=Obj(nodeSets={"N": "loading"}),
    )
    cfg = {
        "load_set": "N",
        "start_step": "A",
        "end_step": "B",
        "output_selection": plan([field + "1"]),
    }
    siblings = {}
    rows = timeline(odb, cfg, siblings=siblings)
    assert calls == [("loading", i) for i in (0, 1, 2)]
    assert [r["load"] for r in rows] == [{field + "1": v} for v in (5, -3, 1.25)]
    assert siblings == {field + "2": [7, -3, 2.5], field + "3": [9, -3, 4.5]}


@pytest.mark.parametrize(
    "missing", [(), (float("nan"),), (float("inf"),), (None,), (True,)]
)
def test_bad_optional_component_disables_the_whole_column_only(missing):
    def frame(t, data):
        return Obj(
            frameValue=t,
            incrementNumber=t,
            fieldOutputs={
                "U": Obj(
                    getSubset=lambda region: Obj(
                        values=[Obj(data=data), Obj(data=(1, 2, 3))]
                    )
                )
            },
        )

    odb = Obj(
        steps={
            "A": Obj(
                frames=[
                    frame(0, (0, 0, 0)),
                    frame(1, (1, 2, *missing)),
                    frame(2, (2, 4, 6)),
                ]
            )
        },
        rootAssembly=Obj(nodeSets={"N": "loading"}),
    )
    cfg = {
        "load_set": "N",
        "start_step": "A",
        "end_step": "A",
        "output_selection": plan(["U1"]),
    }
    siblings = {}
    rows = timeline(odb, cfg, siblings=siblings)
    assert siblings == {"U2": [2, 4, 6]}
    assert [r["load"] for r in rows] == [{"U1": i} for i in (1, 2, 3)]
    cfg["output_selection"] = plan(["U3"])
    with pytest.raises(ValueError, match="Invalid U3 at sequence 1"):
        timeline(odb, cfg, siblings={})


def test_verified_timeline_observes_every_kept_frame_without_opening_raw_frames():
    class Frames:
        def __init__(self, count):
            self.count = count

        def __len__(self):
            return self.count

        def __getitem__(self, i):
            raise AssertionError("unexpected ODB frame lookup")

    steps = {
        k: Obj(frames=Frames(n))
        for k, n in [
            ("Gravity", 4),
            ("First", 2),
            ("Empty", 0),
            ("Single", 1),
            ("Last", 3),
        ]
    }
    axis = [
        [0, 1, "First", 0, 0, 0.0, 2.0],
        [1, 1, "First", 1, 5, 1.0, 3.0],
        [2, 4, "Last", 1, 1, 0.25, 3.5],
        [3, 4, "Last", 2, 9, 1.25, 4.5],
    ]
    cfg = {"start_step": "First", "end_step": "Last"}
    seen = []

    def observe(row, frame, outputs):
        assert frame is outputs is None
        seen.append(row["SequenceIndex"])

    rows = timeline(Obj(steps=steps), cfg, observe, verified=axis)
    assert [[row[k] for k in TIME] for row in rows] == axis
    assert seen == [0, 1, 2, 3]
    assert all(row["ranges"] == {} for row in rows)
    steps["Last"].frames.count = 4
    with pytest.raises(ValueError, match="缓存时间轴"):
        timeline(Obj(steps=steps), cfg, observe, verified=axis)


@pytest.mark.parametrize(
    "invalid",
    [
        [],
        [[0, 0, "Other", 0, 0, 0, 0]],
        [[0, 0, "Step", 1, 0, 0, 0]],
        [[0, 1, "Step", 0, 0, 0, 0]],
        [[0, 0, "Step", 0, 0, float("nan"), 0]],
        [[0, 0, "Step", 0, 0, 0, 0]] * 2,
        [[False, 0, "Step", 0, 0, 0, 0]],
    ],
)
def test_verified_timeline_rejects_incompatible_or_invalid_axes(invalid):
    odb = Obj(steps={"Step": Obj(frames=[None])})
    config = {"start_step": "Step", "end_step": "Step"}
    with pytest.raises(ValueError, match="缓存时间轴"):
        timeline(odb, config, lambda *_: None, verified=invalid)


def test_contacts_use_one_read_and_keep_raw_time_axes_separate():
    class Once:
        def __init__(self, series):
            self.series = series

        @property
        def data(self):
            assert self.series is not None
            samples, self.series = self.series, None
            return samples

    name = "CFN3 KEY_1-2"
    steps = {
        "U": Obj(
            historyRegions={
                "A": Obj(
                    historyOutputs={name: Once([(0, 1), (1, 5)]), "ALLIE": Once(None)}
                ),
                "B": Obj(historyOutputs={name: Once([(0.1, -1)])}),
            }
        ),
        "V": Obj(
            historyRegions={"C": Obj(historyOutputs={"CFS3 PILE": Once([(0, 10)])})}
        ),
    }
    frames = [{"StepName": "U", "StepTime": t} for t in (-1, 0.5, 1.5)]
    frames.append({"StepName": "V", "StepTime": 0})
    raw = {"CFN3": []}
    columns, rows, metadata = collect_history(steps, steps, frames, raw, align=True)
    assert columns == ["KEY_1_2_CFN3_N", "PILE_CFS3_N"]
    assert rows == [[0, ""], [2, ""], [4, ""], ["", 10]]
    assert [s["point_count"] for s in metadata] == [2, 1, 1]
    assert raw["CFN3"] == [
        ["U", "A", name, 0, 1],
        ["U", "A", name, 1, 5],
        ["U", "B", name, 0.1, -1],
    ]


def test_history_supplement_checks_step_layout_without_reading_frame_objects():
    class CountOnly:
        def __len__(self):
            return 2

    odb = Obj(steps={"S": Obj(frames=CountOnly())})
    config = {"start_step": "S", "end_step": "S", "output_selection": plan(["H_CFS3"])}
    axis = [(i, 0, "S", i, i, float(i), float(i)) for i in range(2)]
    assert [row["StepTime"] for row in timeline(odb, config, verified=axis)] == [0, 1]
    with pytest.raises(ValueError, match="时间轴"):
        timeline(odb, config, verified=axis[:1])


@pytest.mark.parametrize("key", ["KEY_1_CFN3_N", "CAREA KEY_1", "KEY_1_CFN1_N"])
def test_sharing_table_preserves_worker_precision_and_never_exposes_hidden_columns(
    tmp_path, key
):
    work = tmp_path / "private"
    public = tmp_path / "published"
    job = {
        "odb_path": "job.odb",
        "load_direction": "3",
        "selected_sequence_indices": [0],
        "output_selection": plan(["LOAD_SHARING"]),
    }
    value = 350.4136657714844
    row = dict(zip(TIME, (0, 0, "S", 0, 0, 0.0, 0.0), strict=True))
    row["load"] = dict.fromkeys(SHARING_COMPONENTS, 1000.0)
    scan = {
        "frame_catalog": [row],
        "contact_history_v1": {"columns": [key], "rows": [[value]]},
    }
    if key != "KEY_1_CFN3_N":
        with pytest.raises(ValueError, match="加载方向"):
            derive_sharing(work, job, scan)
        assert not (work / "History_Output/load_resistance_processed.csv").exists()
        return
    derive_sharing(work, job, scan)
    deferred = tmp_path / "deferred"
    receipt = write_selected(deferred, job, scan, work, defer_metadata=True)
    assert not (deferred / "metadata.json").exists()
    write_selected(public, job, scan, work)
    assert json.loads((public / "metadata.json").read_bytes()) == receipt
    assert (deferred / "History_Output/load_resistance_processed.csv").read_bytes() == (
        public / "History_Output/load_resistance_processed.csv"
    ).read_bytes()
    finalize_selected(public)
    assert not numeric_payload_validation_errors(public)
    assert (
        json.loads((public / "metadata.json").read_bytes())["load_sharing_source"]
        == "prescan"
    )
    assert not (public / "data/load_point_raw.csv").exists()
    assert not (public / "History_Output/contact_history_raw.csv").exists()
    assert (
        (work / "History_Output/contact_history_raw.csv")
        .read_text()
        .rstrip()
        .endswith(",350.413665771484")
    )
    assert scan["contact_history_v1"]["rows"] == [[value]]
    book = load_workbook(public / "summary.xlsx", read_only=True)
    try:
        assert "Load_Sharing" in book.sheetnames and "Load_Raw" not in book.sheetnames
    finally:
        book.close()


def test_area_only_keeps_raw_samples_and_excludes_force_tables(tmp_path):
    config = {
        "start_step": "A", "end_step": "A", "odb_path": "test.odb",
        "output_selection": normalize_selection(plan(["H_CAREA"])),
        "selected_sequence_indices": [0],
    }
    regions = {
        "Key": Obj(historyOutputs={"CAREA KEY-1": Obj(data=[(0, 0), (0.125, 3.25)])}),
        "Other": Obj(historyOutputs={"CAREA SURFACE": Obj(data=[(0.5, 110)])}),
    }
    odb = Obj(steps={"A": Obj(historyRegions=regions)})
    scan = {"frame_catalog": [dict(zip(TIME, (0, 0, "A", 0, 0, 0, 0), strict=True))]}
    add_history(scan, prepare_history(odb, config))
    assert "contact_history_v1" not in scan
    write_selected(tmp_path, config, scan)
    finalize_selected(tmp_path)
    assert numeric_payload_validation_errors(tmp_path) == []
    book = load_workbook(tmp_path / "summary.xlsx", read_only=True, data_only=True)
    try:
        assert book.sheetnames == ["Summary", "Timeline", "H_CAREA"]
        assert list(book["H_CAREA"].values)[1:] == [
            ("A", "Key", "CAREA KEY-1", 0, 0),
            ("A", "Key", "CAREA KEY-1", 0.125, 3.25),
            ("A", "Other", "CAREA SURFACE", 0.5, 110),
        ]
    finally:
        book.close()
    record = classify_result(tmp_path / "History_Output/H_CAREA.csv")
    assert record.recommended and record.use_case == "接触历程" and "接触面积" in record.description
    regions.clear()
    with pytest.raises(ValueError, match="No history output for CAREA"):
        prepare_history(odb, config)


def test_selected_asset_contains_only_requested_values(tmp_path):
    choice = normalize_selection(plan(["U3", "PILE_U_MAG", "H_CFN3"]))
    payload = dict(
        odb_path="demo", output_selection=choice, selected_sequence_indices=[0]
    )
    row = dict(
        SequenceIndex=0,
        StepIndex=0,
        StepName="=Load",
        FrameIndex=0,
        IncrementNumber=0,
        StepTime=0,
        TotalTime=0,
        load={"U3": 1.25, "RF3": 0},
        ranges={"PILE_U_MAG": {"min": 1, "max": 3}},
    )
    scan = dict(
        frame_catalog=[row],
        history_samples={"CFN3": [["=Load", "contact", "CFN3", 0.01, -2]]},
    )
    write_selected(tmp_path, payload, scan)
    finalize_selected(tmp_path)
    assert numeric_payload_validation_errors(tmp_path) == []
    book = load_workbook(tmp_path / "summary.xlsx")
    assert book.sheetnames == [
        "Summary",
        "Timeline",
        "Load_Raw",
        "H_CFN3",
        "PILE_U_MAG",
    ]
    assert book["Timeline"]["C2"].data_type == "s"
    assert book["Load_Raw"].max_column == 8
    assert book["H_CFN3"]["D2"].value == 0.01
    assert book["PILE_U_MAG"]["I2"].value == 3
    book.close()
    assert classify_result(tmp_path / "data/PILE_U_MAG.csv").recommended
    assert classify_result(tmp_path / "History_Output/H_CFN3.csv").recommended
    csv = tmp_path / "data/load_point_raw.csv"
    csv.write_bytes(csv.read_bytes().replace(b"1.25", b"0.75"))
    assert numeric_payload_validation_errors(tmp_path)
    row["ranges"].clear()
    with pytest.raises(ValueError, match="极值"):
        write_selected(tmp_path, payload, scan)


@pytest.mark.parametrize("static,gif", [(True, False), (False, True), (True, True)])
def test_only_requested_files_survive_encoding(tmp_path, static, gif):
    config = render_case(tmp_path)
    field = ["PILE_U_MAG"]
    choice = plan(still=field if static else [], gif=field if gif else [])
    config["output_selection"] = choice
    meta = tmp_path / "metadata.json"
    state = json.loads(meta.read_bytes())
    if not static:
        (tmp_path / "contours/PILE_U_MAG_LAST.png").unlink()
        state["applied_legend_ranges"]["static"] = {}
    if not gif:
        for image in (tmp_path / "frames/PILE_U_MAG").glob("*.png"):
            image.unlink()
        state["applied_legend_ranges"]["animation"] = {}
    meta.write_text(json.dumps(state))
    receipt = finalize_render_output(
        tmp_path,
        render_config=config,
        export_white_background_png=static,
        export_transparent_background_png=static,
    )
    assert set(receipt["files"]) == (
        (
            {"contours/PILE_U_MAG_LAST.png", "contours_transparent/PILE_U_MAG_LAST.png"}
            if static
            else set()
        )
        | ({"animations/PILE_U_MAG.gif"} if gif else set())
    )
    verify_render_manifest(tmp_path, selection=choice)
    with pytest.raises(ValueError):
        verify_render_manifest(tmp_path, selection=plan(["U3"]))


def test_empty_render_only_accepted_for_matching_data_only_plan(tmp_path):
    choice = plan(["RF3"])
    (tmp_path / MANIFEST).write_text(
        json.dumps(dict(outputSelection=choice, dataOnly=True, files={}))
    )
    verify_render_manifest(tmp_path, selection=choice)
    for wrong in (None, plan(["U3"]), plan(gif=["PILE_U_MAG"])):
        with pytest.raises(ValueError):
            verify_render_manifest(tmp_path, selection=wrong)
