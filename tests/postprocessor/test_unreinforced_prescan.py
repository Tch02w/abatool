"""Execute the production scanner policy without importing an Abaqus runtime."""
import ast
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def policy():
    path = Path(__file__).resolve().parents[2] / "modules/postprocessor/abaqus_scripts/scan_legend_limits.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef)
             and node.name in {"longitudinal_data", "active_specs"}]
    namespace = {"SPECS": [("concrete", "S", "concrete"), ("soil", "S", "soil"),
                           ("pile", "U", "pile"), ("bars", "S", "rebar")]}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec"), namespace)
    return namespace


def test_explicit_unreinforced_never_reads_a_rebar_region(policy):
    assert policy["longitudinal_data"]({"reinforcement_mode": "none"}, object()) == ({}, {})
    assert [s[2] for s in policy["active_specs"]({"reinforcement_mode": "none"})] == ["concrete", "soil", "pile"]


def test_legacy_default_still_requires_reinforcement(policy):
    calls = []
    policy["element_data"] = lambda *args: calls.append(args) or ({"BAR": [1]}, {("BAR", 1): (0, 0, 1)})
    assembly = SimpleNamespace(elementSets={"REBAR": "region"})
    config = {"rebar_set": "REBAR", "settings": {"longitudinal_orientation_threshold": 0.9}}
    assert policy["longitudinal_data"](config, assembly)[0] == {"BAR": [1]}
    assert calls[0] == (assembly, "region", "HRB400", 0.9)
    assert len(policy["active_specs"](config)) == 4
    policy["element_data"] = lambda *args: ({}, {})
    with pytest.raises(RuntimeError, match="No filtered"):
        policy["longitudinal_data"](config, assembly)


def test_invalid_mode_does_not_silently_drop_bars(policy):
    with pytest.raises(RuntimeError, match="Unsupported"):
        policy["longitudinal_data"]({"reinforcement_mode": "absent?"}, object())


def test_worker_loads_scanner_and_reader_from_its_own_directory(monkeypatch, tmp_path):
    import json
    import runpy
    import sys
    from types import ModuleType

    path = Path(__file__).resolve().parents[2] / "modules/postprocessor/abaqus_scripts/scan_legend_worker.py"
    constants = ModuleType("abaqusConstants")
    for name in ("INVARIANT", "COMPONENT", "NODAL", "INTEGRATION_POINT", "ON", "OFF", "CONTOURS_ON_DEF", "PLANE"):
        setattr(constants, name, name)
    monkeypatch.setitem(sys.modules, "abaqusConstants", constants)
    monkeypatch.setitem(sys.modules, "visualization", ModuleType("visualization"))
    monkeypatch.setitem(sys.modules, "displayGroupOdbToolset", SimpleNamespace(
        LeafFromElementSets=lambda elementSets: elementSets[0],
    ))
    reads, closed, selected = [], [], []

    class Frame:
        incrementNumber = frameValue = 0

        @property
        def fieldOutputs(self):
            reads.append(1)
            return {"S": object()}

    def open_odb(name, readOnly):
        assert readOnly is True
        # No mesh coordinates required for stress, no access to an empty steel set.
        return SimpleNamespace(
            rootAssembly=SimpleNamespace(elementSets={"C": object()}),
            steps={"Load": SimpleNamespace(frames=[Frame()])},
            close=lambda: closed.append(1),
        )

    def ignore(**kw):
        pass

    display = SimpleNamespace(
        displayGroup=SimpleNamespace(replace=lambda leaf: selected.append(leaf)),
        setPrimaryVariable=ignore, setValues=ignore, setFrame=ignore,
        display=SimpleNamespace(setValues=ignore),
        contourOptions=SimpleNamespace(setValues=ignore, autoMinValue=0, autoMaxValue=14),
    )
    view = SimpleNamespace(odbDisplay=display, forceRefresh=ignore, setValues=ignore)
    session = SimpleNamespace(openOdb=open_odb, Viewport=lambda **kw: view)
    monkeypatch.setitem(sys.modules, "abaqus", SimpleNamespace(session=session))
    config, output = tmp_path / "config.json", tmp_path / "output.json"
    cfg = dict(
        start_step="Load", end_step="Load", pile_display_set="P", pile_concrete_set="C",
        soil_set="", pile_steel_set="Steel", odb_path="unused", reinforcement_mode="none",
        scan_fields=["PILE_CON_S_MISES", "PILE_STEEL_S_MISES"],
        output_selection={"data": []}, settings={"damage_threshold": 0.8},
    )
    monkeypatch.setattr(sys, "argv", [str(path), "--", "--config", str(config), "--output", str(output)])
    for steel in ("Steel", ""):
        cfg["pile_steel_set"] = steel
        config.write_text(json.dumps(cfg), encoding="utf-8")
        runpy.run_path(str(path))
        result = json.loads(output.read_bytes())
        expected = cfg["scan_fields"] if steel else cfg["scan_fields"][:1]
        assert list(result["frame_catalog"][0]["ranges"]) == expected
        assert result["longitudinal_labels"] == {}
    assert selected == ["C", "Steel", "C"]
    assert reads == [1, 1] and closed == [1, 1]
    # Both stress fields share one exact name. Avoid the raw repository only
    # for the actual frame, then recover via the raw field on a stale view.
    display.fieldVariables = SimpleNamespace(variableList=[("S",)])
    for i, expected_reads in [(0, 2), (1, 3)]:
        display.fieldFrame = (0, i)
        runpy.run_path(str(path))
        assert len(reads) == expected_reads
        assert json.loads(output.read_bytes()) == result
    cfg["start_step"] = "missing"
    config.write_text(json.dumps(cfg), encoding="utf-8")
    with pytest.raises(ValueError, match="missing"):
        runpy.run_path(str(path))
    assert closed == [1] * 5

    cfg.update(start_step="Load", verified_timeline=[[0, 0, "Load", 0, 0, 0, 0]])
    config.write_text(json.dumps(cfg), encoding="utf-8")
    display.fieldFrame = (0, 0)
    runpy.run_path(str(path))
    assert json.loads(output.read_bytes()) == result and len(reads) == 3
    # Inconclusive viewport: verify raw time, then inspect the actual field.
    display.fieldFrame = (0, 1)
    runpy.run_path(str(path))
    assert json.loads(output.read_bytes()) == result and len(reads) == 4
    cfg["verified_timeline"][0][4] = 10
    config.write_text(json.dumps(cfg), encoding="utf-8")
    with pytest.raises(ValueError, match="原始帧与缓存时间轴不一致"):
        runpy.run_path(str(path))
    assert closed == [1] * 8


def test_reinforcement_mode_changes_both_cache_identities():
    from modules.postprocessor.cache import (
        numeric_config_snapshot,
        prescan_config_snapshot,
    )
    for snapshot in (numeric_config_snapshot, prescan_config_snapshot):
        assert snapshot({"reinforcement_mode": "none"}) != snapshot({"reinforcement_mode": "required"})
