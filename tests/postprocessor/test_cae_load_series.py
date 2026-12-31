"""Compare a CAE-like restart with the normal raw reader, including rejected XY batches."""

from types import SimpleNamespace as NS

import pytest

from modules.postprocessor.abaqus_scripts import cae_load_series, selected_values


@pytest.fixture
def model():
    state = NS(calls=[], log=[], observed=[], reads=[], curves={}, raw={}, frames={})
    region = NS(instanceNames=("ASSEMBLY",), nodes=[[NS(label=7)]])
    steps, info = {}, {}
    for name, offset, times in [
        ("Lift", 6.0, (0.0, 0.25, 1.0)),
        ("More", 7.0, (0.0, 0.5, 0.75, 1.0)),
    ]:
        frames = []
        steps[name] = NS(
            domain="TIME",
            procedure="*STATIC",
            loadCases={},
            frames=frames,
            totalTime=offset,
        )
        fields = {}
        info[name] = NS(frames=fields)
        for i, time in enumerate(times):
            frame = NS(frameValue=time, incrementNumber=i * 17, fieldOutputs={})
            frames.append(frame)
            raw = {}
            fields[f"Frame: {i}"] = NS(rawFieldVariables=raw)
            state.frames[name, i] = frame
            for field, sign in (("U", 1), ("RF", -1)):
                values = [sign * (offset + time + j) for j in range(3)]
                value = NS(
                    data=values,
                    precision="SINGLE_PRECISION",
                    position="NODAL",
                    nodeLabel=7,
                    localCoordSystem=None,
                )
                state.raw[name, i, field] = value

                def subset(region, v=value, token=(name, i, field)):
                    state.reads.append(token)
                    return NS(values=[v])

                frame.fieldOutputs[field] = NS(getSubset=subset)
                components = tuple(field + str(j) for j in range(1, 4))
                raw[field] = NS(components=components)
                if name == "More" and not i:
                    continue
                for component, number in zip(components, values, strict=True):
                    key = f"{field}:{component} PI: ASSEMBLY N: 7"
                    state.curves.setdefault(key, []).append((offset + time, number))

    def query(**kwargs):
        state.calls.append((kwargs, data.activeFrames))
        session.xyDataObjects["temporary"] = True
        if getattr(state, "failure", False):
            raise RuntimeError("No xy data")
        return [NS(name=k, data=v) for k, v in reversed(state.curves.items())]

    def set_view(name):
        return NS(makeCurrent=lambda: setattr(session, "currentViewportName", name))

    data = NS(steps=info, activeFrames=("initial",))
    data.setValues = lambda **kw: vars(data).update(kw)
    session = NS(
        xyDataObjects={},
        xyDataListFromField=query,
        currentViewportName="Original",
        viewports={"Original": set_view("Original")},
        odbData={"a": data},
    )
    job = NS(
        precision="SINGLE_PRECISION",
        analysisCode="ABAQUS_STANDARD",
        version="Abaqus/Standard 2025",
    )
    odb = NS(
        steps=steps, jobData=job, name="a", rootAssembly=NS(nodeSets={"P": region})
    )
    config = {
        "start_step": "Lift",
        "end_step": "More",
        "load_set": "P",
        "output_selection": {"data": ["U3", "RF1"]},
    }
    state.session, state.region, state.odb, state.data = session, region, odb, data

    def run(use_batch=True, *, index_step=None, plots_only=False):
        siblings = {}

        def batch(*args):
            return cae_load_series.try_read(
                session,
                set_view("Scan"),
                odb,
                *args,
                "NODAL",
                "COMPONENT",
                state.log.append,
            )

        rows = selected_values.timeline(
            odb,
            dict(config, output_selection={"data": []}) if plots_only else config,
            lambda row, f, out: state.observed.append(row["SequenceIndex"]),
            siblings=siblings,
            batch=batch if use_batch else None,
            index_step=index_step,
        )
        assert session.currentViewportName == "Original"
        assert data.activeFrames == ("initial",)
        assert "temporary" not in session.xyDataObjects
        return rows, siblings

    state.run = run
    return state


@pytest.fixture
def indexed(model):
    model.opened = []
    records, entries = [], []
    model.odb.diagnosticData = NS(steps=records)
    model.display = NS(name=model.odb.name, fieldSteps=entries)

    class Frames(list):
        def __getitem__(self, i):
            model.opened.append((self.name, i))
            return super().__getitem__(i)

    for n, (name, step) in enumerate(model.odb.steps.items(), 1):
        step.number = n
        step.frames = Frames(step.frames)
        step.frames.name = name
        stamps = tuple(f.frameValue for f in step.frames)
        labels = [
            f"Increment    {f.incrementNumber}: Step Time = {f.frameValue:.1f}"
            for f in step.frames
        ]
        entries.append([name, "", step.totalTime, 1, 1, 0, "", labels, stamps, 0, ()])
        increments = [
            NS(
                number=f.incrementNumber,
                isConverged=True,
                stepTimeCompleted=f.frameValue,
            )
            for f in step.frames
            if f.incrementNumber
        ]
        records.append(
            NS(number=n, isRiks=False, isPerturbation=False, increments=increments)
        )

    def lookup(i, name, first):
        return cae_load_series.indexed_step(
            model.odb, model.display, i, name, first, model.log.append
        )

    model.lookup = lookup
    return model


@pytest.mark.parametrize("plots_only", [True, False])
def test_index_skips_only_interiors_and_keeps_real_stop_time(indexed, plots_only):
    expected = indexed.run(False, plots_only=plots_only)
    indexed.opened.clear()
    indexed.observed.clear()
    assert indexed.run(index_step=indexed.lookup, plots_only=plots_only) == expected
    assert indexed.opened == [("Lift", 0), ("Lift", 2), ("More", 1), ("More", 3)]
    assert indexed.observed == list(range(6))
    assert sum("时间轴批读" in line for line in indexed.log) == 2


@pytest.mark.parametrize(
    "problem",
    [
        "path",
        "name",
        "count",
        "period",
        "step",
        "unsupported",
        "sparse",
        "riks",
        "label",
        "number",
        "nonfinite",
        "unsaved",
        "collision",
        "skipped",
        "anchor_time",
        "anchor_increment",
        "duplicate",
        "layout",
        "domain",
    ],
)
def test_index_rejects_ambiguous_step_without_losing_rows(indexed, problem):
    entry = indexed.display.fieldSteps[0]
    record = indexed.odb.diagnosticData.steps[0]
    increments = record.increments
    if problem == "path":
        indexed.display.name = "other"
    elif problem == "name":
        entry[0] = "other"
    elif problem == "count":
        entry[7].pop()
    elif problem == "period":
        entry[2] = 0
    elif problem == "step":
        record.number = 9
    elif problem == "unsupported":
        indexed.odb.jobData.version = "Abaqus/Standard 2024"
    elif problem == "sparse":
        record.increments = [None] * 1025
    elif problem == "riks":
        record.isRiks = True
    elif problem == "label":
        entry[7][1] = "Increment    18: Step Time = 0.2500"
    elif problem == "number":
        increments[0].number = 18
    elif problem == "nonfinite":
        entry[8] = (0.0, float("nan"), 1.0)
    elif problem == "unsaved":
        increments[0].stepTimeCompleted = 0.3
    elif problem == "collision":
        increments.insert(
            1, NS(number=18, isConverged=True, stepTimeCompleted=0.25 + 1e-10)
        )
    elif problem == "skipped":
        increments[0].isConverged = False
    elif problem == "anchor_time":
        indexed.frames["Lift", 2].frameValue = 1.01
    elif problem == "anchor_increment":
        indexed.frames["Lift", 0].incrementNumber = 81
    elif problem == "duplicate":
        entry[8] = (0.0, 0.25, 0.25)
    elif problem == "layout":
        del indexed.odb.diagnosticData
    elif problem == "domain":
        indexed.odb.steps["Lift"].domain = "FREQUENCY"
    assert indexed.lookup(0, "Lift", 0) is None
    assert indexed.run(index_step=indexed.lookup) == indexed.run(False)
    assert ("Lift", 1) in indexed.opened
    assert not any("时间轴批读 · Lift" in line for line in indexed.log)


def test_index_never_substitutes_missing_fields_on_xy_retry(indexed):
    del indexed.data.steps["More"].frames["Frame: 2"].rawFieldVariables["RF"]
    assert indexed.run(index_step=indexed.lookup) == indexed.run(False)
    assert any("加载点批读未通过" in line for line in indexed.log)
    assert indexed.observed == list(range(6)) * 2
    del indexed.frames["More", 2].fieldOutputs["RF"]
    with pytest.raises(ValueError, match="Missing RF at sequence 4"):
        indexed.run(index_step=indexed.lookup)


def test_index_does_not_hide_io_failures(indexed):
    class Unreadable:
        @property
        def steps(self):
            raise OSError("read error")

    indexed.odb.diagnosticData = Unreadable()
    with pytest.raises(OSError, match="read error"):
        indexed.lookup(0, "Lift", 0)


def test_batch_uses_raw_increment_and_restart_offset_without_publishing_siblings(model):
    rows, siblings = model.run()
    assert len(model.reads) == 8
    assert not any(i == 1 and name == "Lift" for name, i, _ in model.reads)
    assert model.observed == list(range(6))
    assert [row["TotalTime"] for row in rows] == [0, 0.25, 1, 1.5, 1.75, 2]
    assert [row["IncrementNumber"] for row in rows] == [0, 17, 34, 17, 34, 51]
    assert all(set(row["load"]) == {"U3", "RF1"} for row in rows)
    assert set(siblings) == {"U1", "U2", "RF2", "RF3"}
    assert (rows, siblings) == model.run(False)
    args, active = model.calls[0]
    assert active == (("Lift", ("0:-1",)), ("More", ("1:-1",)))
    assert args["nodeLabels"] == (("ASSEMBLY", ("7",)),)
    assert "各步首尾已核对" in model.log[0]


@pytest.mark.parametrize(
    "problem",
    [
        "node",
        "precision",
        "version",
        "prior",
        "filter",
        "length",
        "time",
        "nan",
        "raw",
        "rotation",
        "changed",
        "wrong_end",
        "wrong_start",
        "missing",
        "collision",
    ],
)
def test_untrusted_batch_restarts_cleanly(model, problem):
    name = "U:U3 PI: ASSEMBLY N: 7"
    data = model.curves[name]
    if problem == "node":
        model.region.nodes[0].append(NS(label=9))
    elif problem == "precision":
        model.odb.jobData.precision = "DOUBLE_PRECISION"
    elif problem == "version":
        model.odb.jobData.version = "Abaqus/Standard 2024"
    elif problem == "prior":
        model.session.xyDataObjects["original"] = True
    elif problem == "filter":
        model.failure = True
    elif problem == "length":
        data.pop()
    elif problem == "time":
        data[1] = 9.0, 1.0
    elif problem == "nan":
        data[1] = 6.25, float("nan")
    elif problem == "raw":
        del model.data.steps["Lift"].frames["Frame: 1"].rawFieldVariables["RF"]
    elif problem == "rotation":
        model.raw["More", 3, "U"].localCoordSystem = (1, 2, 3)
    elif problem == "changed":
        v = model.raw["More", 1, "RF"]
        v.precision = "DOUBLE_PRECISION"
        v.dataDouble = [0.01234567890123, 0.0, 0.0]
    elif problem == "wrong_end":
        data[-1] = 8.0, -23
    elif problem == "wrong_start":
        data[3] = 7.5, -71
    elif problem == "missing":
        model.curves.pop(name)
    elif problem == "collision":
        model.frames["Lift", 1].frameValue = 1e-12
    assert model.run() == model.run(False)
    assert model.observed == list(range(6)) * 2
    assert all("各步首尾已核对" not in line for line in model.log)
    if problem in ("node", "precision", "version", "prior"):
        assert not model.calls
    if problem == "prior":
        assert model.session.xyDataObjects == {"original": True}


def test_missing_raw_component_is_still_an_error(model):
    model.failure = True
    del model.frames["Lift", 1].fieldOutputs["RF"]
    with pytest.raises(ValueError, match="Missing RF at sequence 1"):
        model.run()


def test_native_viserror_is_recoverable_but_unexpected_io_errors_propagate(model):
    class VisError(Exception):
        pass

    def broken(**kwargs):
        raise reason

    model.session.xyDataListFromField = broken
    reason = VisError("empty")
    assert model.run() == model.run(False)
    assert "VisError" in model.log[0]
    reason = OSError("read failed")
    with pytest.raises(OSError, match="read failed"):
        model.run()
    assert model.data.activeFrames == ("initial",)


def test_cannot_return_results_from_a_contaminated_cae_session(model):
    def broken(**kw):
        if kw["activeFrames"] == ("initial",):
            raise RuntimeError("Could not restore")

    model.data.setValues = broken
    with pytest.raises(RuntimeError, match="无法恢复"):
        model.run()


@pytest.fixture
def damage(indexed):
    model = indexed
    session = model.session
    member = NS(label=21, type="C3D8R")
    region = NS(elements=[[member]], instanceNames=("Concrete-1",))
    indexed_rows = model.lookup(1, "More", 1)
    model.curves.clear()
    for field in ("DAMAGET", "DAMAGEC"):
        model.curves[f"{field} PI: Concrete-1 E: 21 IP: 1"] = []
        for i, (t, _, frame) in indexed_rows.items():
            model.curves[f"{field} PI: Concrete-1 E: 21 IP: 1"].append((7 + t, i / 8))
            model.data.steps["More"].frames[f"Frame: {i}"].rawFieldVariables[field] = (
                NS(components=())
            )
            if frame is None:
                continue
            v = NS(
                instance=NS(name="Concrete-1"),
                elementLabel=21,
                integrationPoint=1,
                position="IP",
                data=i / 8,
                sectionPoint=None,
                precision="SINGLE_PRECISION",
            )
            model.raw[i, field] = v

            def subset(v=v, **kw):
                assert kw == {"region": member, "position": "IP", "readOnly": True}
                return NS(values=[v])

            frame.fieldOutputs[field] = NS(getSubset=subset)

    view = NS(makeCurrent=lambda: setattr(session, "currentViewportName", "Scanner"))
    model.member = member

    def check():
        try:
            return cae_load_series.damage_step(
                session,
                view,
                model.odb,
                region,
                "More",
                indexed_rows,
                {"DAMAGET", "DAMAGEC"},
                "IP",
                model.log.append,
            )
        finally:
            assert session.currentViewportName == "Original"
            assert model.data.activeFrames == ("initial",)
            assert "temporary" not in session.xyDataObjects

    model.damage = check
    return model


def test_damage_presence_uses_concrete_element_and_absolute_retained_times(damage):
    assert damage.damage()
    assert len(damage.calls) == 1
    kw, active = damage.calls[0]
    assert active == (("More", ("1:-1",)),)
    assert kw["elementLabels"] == (("Concrete-1", ("21",)),)
    assert kw["outputPosition"] == "IP"
    assert kw["variable"] == (("DAMAGEC", "IP"), ("DAMAGET", "IP"))


@pytest.mark.parametrize(
    "issue",
    [
        "element_type",
        "existing_xy",
        "absent_frame",
        "missing_curve",
        "wrong_owner",
        "wrong_time",
        "nan",
        "location",
        "label",
        "section_point",
        "anchor",
        "precision",
        "failed_xy",
        "scalar",
        "missing_sample",
        "extra_point",
    ],
)
def test_damage_presence_does_not_approximate_unverified_frames(damage, issue):
    points = damage.curves["DAMAGET PI: Concrete-1 E: 21 IP: 1"]
    endpoint = damage.raw[3, "DAMAGEC"]
    raw = damage.data.steps["More"].frames["Frame: 2"].rawFieldVariables
    if issue == "element_type":
        damage.member.type = "C3D8"
    elif issue == "existing_xy":
        damage.session.xyDataObjects["kept"] = True
    elif issue == "absent_frame":
        del raw["DAMAGET"]
    elif issue == "missing_curve":
        del damage.curves["DAMAGEC PI: Concrete-1 E: 21 IP: 1"]
    elif issue == "wrong_owner":
        damage.curves["DAMAGET PI: Pile-1 E: 21 IP: 1"] = damage.curves.pop(
            "DAMAGET PI: Concrete-1 E: 21 IP: 1"
        )
    elif issue == "wrong_time":
        points[1] = (0.75, 0.25)
    elif issue == "nan":
        points[1] = (7.75, float("nan"))
    elif issue == "location":
        endpoint.position = "NODAL"
    elif issue == "label":
        endpoint.elementLabel = 12
    elif issue == "section_point":
        endpoint.sectionPoint = 1
    elif issue == "anchor":
        damage.raw[1, "DAMAGET"].data = 0.75
    elif issue == "precision":
        endpoint.precision = "DOUBLE_PRECISION"
    elif issue == "failed_xy":
        damage.failure = True
    elif issue == "scalar":
        raw["DAMAGET"].components = ("X",)
    elif issue == "missing_sample":
        points.pop(1)
    elif issue == "extra_point":
        damage.curves["DAMAGET PI: Concrete-1 E: 21 IP: 2"] = points
    assert not damage.damage()
    if issue == "existing_xy":
        assert damage.session.xyDataObjects == {"kept": True}
        assert not damage.calls


def test_damage_presence_does_not_swallow_errors(damage):
    def fail(**kwargs):
        raise OSError("read failed")

    damage.session.xyDataListFromField = fail
    with pytest.raises(OSError, match="read failed"):
        damage.damage()
    damage.data.setValues = fail
    with pytest.raises(RuntimeError, match="无法恢复"):
        damage.damage()
