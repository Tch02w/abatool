import json

import pytest

from modules.control_plane.legacy_postprocess import read_legacy_workspace


def test_old_groups_settings_and_effective_member_order(tmp_path, monkeypatch):
    root = tmp_path / "工程"
    profile = tmp_path / "配置"
    monkeypatch.setenv("ABAQUS_POSTPROCESSOR_DATA_DIR", str(profile))
    assert read_legacy_workspace(root) == (None, None)
    assert not profile.exists()
    profile.mkdir()
    a, b, c = (str(root / sub / name) for sub, name in (("a", "m10.odb"), ("x", "m2.odb"), ("c", "m02.odb")))
    rule = {"mode": "manual", "min": -12.5, "max": 110}
    groups = {"x": {"name": "后建甲", "members": [a, c, b], "legend_overrides": {"U": rule}},
              "y": {"name": "先建乙", "members": [a]}, "z": {"name": "空组"}}
    project = {"group_order": ["deleted", "y", "y"], "groups": groups, "odb_configs": {
        a: {"enabled": False, "frame_mode": "手动选择", "manual_frames": "0,2-5", "direction_manual": True,
            "direction": "XZ方向", "diameter_manual": True, "diameter": 22.5, "prefracture": 0, "rebar": " ALL ELEMENTS"},
        b: {"direction": "自动（X方向）", "diameter": 32, "material": "HRB400"},
    }}
    source = profile / "project_state.json"
    state = {"version": 1, "folders": {str(root): project, str(tmp_path / "其他"): "无效"},
             "image_width_px": 1000, "image_width": 1500, "image_height_px": 980,
             "export_transparent_background_png": False, "export_white_background_png": False,
             "expected_longitudinal_rebar_count": 13}
    source.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8-sig")
    original = source.read_bytes()
    legacy, warning = read_legacy_workspace(root)
    assert warning is None
    assert [g["name"] for g in legacy["groups"]] == ["先建乙", "后建甲", "空组"]
    assert legacy["groups"][1] == {"name": "后建甲", "members": [c, b, a], "legendOverrides": {"U": rule}}
    assert legacy["groups"][2]["members"] == []
    first, second = legacy["rows"]
    assert first == {"path": a, "selected": False, "parameters": {"frameMode": "manual", "manualSequenceExpression": "0,2-5",
        "loadDirection": "1+3", "rebarDiameterMm": "22.5", "prefractureSequenceIndex": "0", "rebarSet": None}}
    assert second == {"path": b, "selected": True, "parameters": {"loadDirection": None, "rebarDiameterMm": None, "longitudinalMaterial": "HRB400"}}
    assert legacy["output"] == {"imageWidth": 1500, "imageHeight": 980, "imageUnit": "px",
                                "transparentBackground": False, "whiteBackground": True, "expectedRebarCount": 13}
    assert source.read_bytes() == original
    assert read_legacy_workspace(tmp_path / "未保存") == (None, None)
    assert not root.exists()


@pytest.mark.parametrize("group", [
    {"name": "  "}, {"name": 17}, {"name": "合法"}, {"name": "甲", "members": ["relative.odb"]}, {"members": "not a list"},
    {"legend_overrides": {"U": {"mode": "manual", "min": 1, "max": 0}}},
    {"legend_overrides": {"U": {"mode": "manual", "min": 0, "max": 1e35}}},
])
def test_unrepresentable_group_is_reported_without_partial_import(tmp_path, monkeypatch, group):
    monkeypatch.setenv("ABAQUS_POSTPROCESSOR_DATA_DIR", str(tmp_path))
    source = tmp_path / "project_state.json"
    root = tmp_path / "工程"
    source.write_text(json.dumps({"folders": {str(root): {"groups": {"first": {"name": "合法"}, "invalid": group}}}}), encoding="utf8")
    original = source.read_bytes()
    result, warning = read_legacy_workspace(root)
    assert result is None and "project_state.json" in warning and source.read_bytes() == original


def test_group_names_with_punctuation_keep_their_own_members_and_ranges(tmp_path, monkeypatch):
    monkeypatch.setenv("ABAQUS_POSTPROCESSOR_DATA_DIR", str(tmp_path))
    root = tmp_path / "工程"
    names = ["甲;乙", "甲；乙", "甲", "乙", '带"引号";空组']
    paths = [str(root / "a.odb"), str(root / "b.odb")]
    members = [paths, paths[:1], [], paths[1:], []]
    groups = {str(i): {"name": name, "members": members[i],
                       "legend_overrides": {"U": {"mode": "manual", "min": 0, "max": i + 1}}}
              for i, name in enumerate(names)}
    source = tmp_path / "project_state.json"
    source.write_text(json.dumps({"folders": {str(root): {"groups": groups}}}), encoding="utf8")
    before = source.read_bytes()
    result, warning = read_legacy_workspace(root)
    assert warning is None
    assert [(g["name"], g["members"], g["legendOverrides"]["U"]["max"]) for g in result["groups"]] == [
        (name, members[i], i + 1) for i, name in enumerate(names)]
    assert source.read_bytes() == before
