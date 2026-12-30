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

    def run(use_batch=True):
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
            config,
            lambda row, f, out: state.observed.append(row["SequenceIndex"]),
            siblings=siblings,
            batch=batch if use_batch else None,
        )
        assert session.currentViewportName == "Original"
        assert data.activeFrames == ("initial",)
        assert "temporary" not in session.xyDataObjects
        return rows, siblings

    state.run = run
    return state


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
