"""Partial CAE renders with actual PNG/GIF publication and cache entries."""

import json
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path

import pytest
from PIL import Image

from modules.postprocessor.config import save_json
from modules.postprocessor.paths import result_root_for_odb
from modules.postprocessor.postprocess_core import finalize_render_output
from modules.postprocessor.process_runner import ProcessCancelled
from modules.postprocessor.render_fields import _worker_config, render_by_field
from modules.postprocessor.render_integrity import image_plan, verify_render_manifest
from modules.postprocessor.render_reuse import RenderCache
from modules.postprocessor.render_subset import projected_config, view_prefixes
from modules.postprocessor.result_assets import (
    INCOMPLETE_OUTPUT_MARKER,
    write_group_member_manifest,
)
from modules.postprocessor.source_identity import capture_odb_identity
from tests.postprocessor.test_render_reuse import FIELD, GIF, noop, setup


def cache_for(tmp_path, config):
    odb = Path(config["odb_path"])
    return RenderCache(
        tmp_path / "cache", capture_odb_identity(odb), "2025", config, lambda _: None
    )


def draw_fields(config, request, job, *, color="blue"):
    # Only materialize the exact slots passed to the worker. If the host
    # silently requested everything, both the call log and image hashes change.
    assert json.loads(request.read_bytes()) == job
    root = Path(job["output_dir"])
    plan = image_plan(job, job["unavailable_fields"])
    applied = {"static": {}, "animation": {}}
    for (kind, field), names in plan.items():
        key = "legend_ranges" if kind == "static" else "animation_legend_ranges"
        rule = job[key][field]
        applied[kind][field] = {"mode": "fixed", "min": rule["min"], "max": rule["max"]}
        for name in names:
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            Image.new("RGB", (8, 8), color).save(root / name)
    save_json(
        root / "metadata.json",
        {
            "comparison_group": job["comparison_group"],
            "manual_view_basis": job.get("manual_view_basis"),
            "unavailable_fields": job["unavailable_fields"],
            "applied_legend_ranges": applied,
            "group_render_receipt": {
                "request_id": job["render_request_id"],
                "status": "succeeded",
                "viewport_anchors": job.get("viewport_anchors"),
            },
        },
    )
    partial = request.parent != root
    result = finalize_render_output(
        root,
        job["settings"]["animation_fps"],
        render_config=job,
        keep_animation_frames=not config.get("output_selection"),
        publish_manifest=not partial,
    )
    if partial:
        assert not (root / "render_postprocess_manifest.json").exists()
    return result


def add_standalone_still(config):
    field = "PILE_CON_DAMAGET"
    config["output_selection"]["staticFields"].append(field)
    config["legend_ranges"][field] = {
        "min": 0,
        "max": 1,
        "comparison_group": config["comparison_group"],
    }
    return field


@pytest.mark.parametrize(
    "change", ["cut", "camera", "missing_cut", "limits", "pile_only", "rebar", "anchors"]
)
def test_cut_change_keeps_verified_pile_png_and_gif_only(tmp_path, change):
    _, _, old, config, _, _ = setup(tmp_path, standalone=change != "cut", peer=change == "cut")
    soil = "SOIL_S33_XZ"
    others = [soil] if change != "pile_only" else []
    if change == "rebar":
        config.update(reinforcement_mode="required", longitudinal_labels={"BAR-1": [5, 6]})
        others.append("REBAR_LONG_S11_UNDEFORMED")
    if change == "anchors":
        config["viewport_anchors"] = [{"field": FIELD, "static": True}]
    if change != "missing_cut":
        config["settings"]["soil_section_coordinate"] = 0.0
    config["soil_set"] = "SOIL"
    for field in others:
        for key, ranges in (
            ("staticFields", "legend_ranges"),
            ("animationFields", "animation_legend_ranges"),
        ):
            config["output_selection"][key].append(field)
            config[ranges][field] = dict(config[ranges][FIELD])
    request = old / "job_config.json"
    save_json(request, config)
    prior = draw_fields(config, request, config)
    meta = json.loads((old / "metadata.json").read_bytes())
    for key in ("legend_ranges", "animation_legend_ranges"):
        meta[key] = config[key]
    save_json(old / "metadata.json", meta)
    cache = cache_for(tmp_path, config)
    write_group_member_manifest(
        old, asset_dir=Path(config["source_output_dir"]),
        comparison_group=config["comparison_group"], odb_path=cache.source.path,
        content_fingerprint=cache.source.fingerprint, numeric_config_hash="data",
    )
    cache.remember()
    out = old.parent.parent / "batch_003" / old.name
    out.mkdir(parents=True)
    config.update(output_dir=str(out), render_request_id="new-cut")
    config["settings"]["soil_section_coordinate"] = 10
    if change == "camera":
        config["settings"]["camera_up_vector"] = [0, 1, 0]
    if change == "limits":
        config["legend_ranges"][FIELD]["max"] = 2
    current = cache_for(tmp_path, config)
    assert current.restore(noop) is None
    calls = []

    def draw(request, job):
        calls.append(job)
        return draw_fields(config, request, job, color="red")

    rendered = render_by_field(current, draw, noop, nullcontext, include_peers=False)
    if change in {"camera", "missing_cut", "anchors"}:
        assert rendered is None and not calls
        return
    manifest, drawn = rendered
    if change == "pile_only":
        assert not calls and drawn is None
    else:
        still = [FIELD, soil] if change == "limits" else sorted(others)
        assert drawn == {"staticFields": still, "animationFields": sorted(others)}
        assert len(calls) == 1 and calls[0]["settings"]["soil_section_coordinate"] == 10
        if change == "cut":
            assert calls[0]["viewport_anchors"] == [{"field": FIELD, "static": True}]
    assert manifest["files"].keys() == prior["files"].keys()
    for name, digest in manifest["files"].items():
        reused = FIELD in name and (change != "limits" or name.endswith(".gif"))
        assert (prior["files"][name] == digest) == reused
        assert not (old / name).samefile(out / name)
    receipt = json.loads((out / "metadata.json").read_bytes())["group_render_receipt"]
    assert {item["batch"] for item in receipt["sources"]} == {"batch_002"}
    assert json.loads(request.read_bytes())["settings"]["soil_section_coordinate"] == 0
    verify_render_manifest(out, selection=config["output_selection"])


def test_removed_middle_field_invalidates_only_later_camera_fits():
    stress, damage = "PILE_CON_S_MISES", "PILE_CON_DAMAGET"
    original = {"output_selection": {"staticFields": [FIELD], "animationFields": [stress, damage]}}
    new = {"staticFields": [FIELD], "animationFields": [damage]}
    assert projected_config(original, new) is None
    old_plan = {("static", FIELD), ("animation", stress), ("animation", damage)}
    before = view_prefixes(old_plan, {})
    missing = view_prefixes(old_plan, {stress: {"field_absent": [0]}})
    after = view_prefixes(old_plan - {("animation", stress)}, {})
    assert before[FIELD] == after[FIELD] == missing[FIELD]
    assert before[damage] != after[damage]
    assert before[damage] != missing[damage]


def test_replaying_selected_end_after_drawing_only_the_animation():
    stress = "PILE_CON_S_MISES"
    slots = {("animation", FIELD), ("animation", stress)}
    plan = slots | {("static", FIELD)}
    cfg = {
        "output_selection": {"data": [], "staticFields": [FIELD], "animationFields": [FIELD, stress]},
        "legend_ranges": {FIELD: {}},
        "animation_legend_ranges": {FIELD: {}, stress: {}},
    }
    job = _worker_config(cfg, slots, noop, plan=plan)
    assert job["viewport_anchors"] == [{"field": FIELD, "static": True}]
    assert job["output_selection"]["staticFields"] == []


@pytest.mark.parametrize("include_peers", [False, True])
def test_standalone_add_still_keeps_original_camera_and_animation(tmp_path, include_peers):
    _, old, out, config, prior, _ = setup(tmp_path, standalone=True)
    field = add_standalone_still(config)
    cache = cache_for(tmp_path, config)
    assert cache.restore(noop, reuse_matching_groups=include_peers) is None
    calls = []

    def draw(path, job):
        assert job["viewport_anchors"] == [{"field": FIELD, "static": True}]
        calls.append(job["output_selection"])
        return draw_fields(config, path, job)

    manifest, drawn = render_by_field(cache, draw, noop, nullcontext, include_peers=include_peers)
    assert drawn == {"staticFields": [field], "animationFields": []}
    assert calls == [dict(drawn, data=[])]
    for name, info in prior["files"].items():
        assert manifest["files"][name] == info and not (out / name).samefile(old / name)
    meta = json.loads((out / "metadata.json").read_bytes())
    assert meta["comparison_group"] == "model"
    assert meta["group_render_receipt"]["sources"][0]["group"] == "未分组"
    assert meta["group_render_receipt"]["viewport_anchors"] == [{"field": FIELD, "static": True}]
    assert "viewport_anchors" not in config
    verify_render_manifest(out, selection=config["output_selection"])


def test_partial_keeps_only_new_worker_parts(tmp_path):
    _, _, out, config, _, _ = setup(tmp_path, standalone=True)
    additions = ["PILE_CON_DAMAGET", "PILE_CON_DAMAGEC"]
    parts = [{"fields": [name], "animationFrames": 2} for name in additions]
    for field in additions:
        config["output_selection"]["animationFields"].append(field)
        config["animation_legend_ranges"][field] = {
            "min": 0,
            "max": 1,
            "comparison_group": config["comparison_group"],
        }

    def draw(request, job):
        manifest = draw_fields(config, request, job)
        path = out / "metadata.json"
        meta = json.loads(path.read_bytes())
        meta["group_render_receipt"]["parts"] = parts
        save_json(path, meta)
        return manifest

    _, drawn = render_by_field(
        cache_for(tmp_path, config), draw, noop, nullcontext, include_peers=False
    )
    assert drawn == {"staticFields": [], "animationFields": sorted(additions)}
    meta = json.loads((out / "metadata.json").read_bytes())
    assert meta["group_render_receipt"]["parts"] == parts


@pytest.mark.parametrize("defect", ["missing_range", "camera", "name", "corrupt", "mode", "folder"])
def test_standalone_incompatible_original_requires_redraw(tmp_path, defect):
    _, old, out, config, _, _ = setup(tmp_path, standalone=True)
    field = add_standalone_still(config)
    if defect == "missing_range":
        config["legend_ranges"].pop(field)
    elif defect == "camera":
        config["settings"]["camera_view_vector"] = [1, 1, 1]
    elif defect == "name":
        config["comparison_group"] = "other"
    elif defect == "corrupt":
        (old / GIF).write_bytes(b"bad image")
    elif defect == "mode":
        config["require_fixed_legends"] = True
    elif defect == "folder":
        out = out.parent.parent.parent / "Named" / "batch_003" / "model"
        out.mkdir(parents=True)
        config["output_dir"] = str(out)
    cache = cache_for(tmp_path, config)
    assert render_by_field(cache, pytest.fail, noop, nullcontext, include_peers=True) is None
    assert not list(out.iterdir())


@pytest.mark.parametrize("defect", ["anchor", "auto", "wrong_max"])
def test_standalone_rejects_inconsistent_worker_receipt(tmp_path, defect):
    _, _, out, config, _, _ = setup(tmp_path, standalone=True)
    field = add_standalone_still(config)

    def draw(path, job):
        fresh = draw_fields(config, path, job)
        meta = json.loads((out / "metadata.json").read_bytes())
        if defect == "anchor":
            del meta["group_render_receipt"]["viewport_anchors"]
        elif defect == "auto":
            meta["applied_legend_ranges"]["static"][field] = {"mode": "auto"}
        else:
            meta["applied_legend_ranges"]["static"][field]["max"] = 5
        save_json(out / "metadata.json", meta)
        return fresh

    with pytest.raises(ValueError, match="视口定位" if defect == "anchor" else "色标"):
        render_by_field(cache_for(tmp_path, config), draw, noop, nullcontext, include_peers=False)
    assert not (out / GIF).exists()


def test_standalone_changing_still_limits_does_not_repaint_animation(tmp_path):
    _, old, out, config, prior, _ = setup(tmp_path, standalone=True)
    config["legend_ranges"][FIELD]["max"] = 2
    manifest, drawn = render_by_field(
        cache_for(tmp_path, config), lambda path, job: draw_fields(config, path, job),
        noop, nullcontext, include_peers=False,
    )
    assert drawn == {"staticFields": [FIELD], "animationFields": []}
    assert manifest["files"][GIF] == prior["files"][GIF]
    assert (old / GIF).read_bytes() == (out / GIF).read_bytes()


def manual_selection_case(tmp_path, *, later=False, defect=None, stable=False, still_only=False, group_limits=None):
    odb = tmp_path / "model.odb"
    odb.write_bytes(b"model")
    group = result_root_for_odb(odb) / ("model" if group_limits else "未分组")
    old, out = (group / batch / "model" for batch in ("original", "current"))
    rule = {"min": 0, "max": 12, "comparison_group": "model"}
    animated = [FIELD, "PILE_CON_S_MISES"] if later else [FIELD]
    if still_only:
        animated = []
    previous = {
        "output_dir": str(old), "source_output_dir": str(old / "asset"), "odb_path": str(odb),
        "render_request_id": "original", "comparison_group": "model", "require_fixed_legends": False,
        "frame_mode": "manual", "manual_sequence_expression": "0,2", "selected_sequence_indices": [0, 2],
        "output_selection": {"data": [], "staticFields": [FIELD], "animationFields": animated},
        "settings": {"animation_fps": 25}, "pile_display_set": "PILE", "pile_concrete_set": "C",
        "unavailable_fields": {FIELD: {"field_absent": [1]}},
        "legend_ranges": {FIELD: dict(rule)}, "animation_legend_ranges": {k: dict(rule) for k in animated},
    }
    if stable:
        previous["manual_view_basis"] = "timeline_v1"
    if group_limits:
        previous["require_fixed_legends"] = True
        previous["legend_scan_sequences"] = {FIELD: [0, 2]}
        previous["legend_ranges"][FIELD].update(source=group_limits, observed_min=0, observed_max=12)
    config = deepcopy(previous)
    config.update(
        output_dir=str(out), source_output_dir=str(out / "asset"), render_request_id="current",
        manual_sequence_expression="0", selected_sequence_indices=[0],
    )
    if defect == "first":
        config.update(manual_sequence_expression="2", selected_sequence_indices=[2])
    elif defect == "mixed_basis":
        config.pop("manual_view_basis")
    elif defect == "range":
        config["animation_legend_ranges"][FIELD]["max"] += 1
    elif defect == "auto":
        config["frame_mode"] = "auto"
    elif defect == "missing":
        config["unavailable_fields"] = {}
    header = "SequenceIndex,StepIndex,StepName,FrameIndex\r\n"
    rows = [f'{i},0,"Load, A",{i}\r\n' for i in range(3)]
    for job in (previous, config):
        data = Path(job["source_output_dir"]) / "data"
        data.mkdir(parents=True)
        timeline = header + "".join(rows)
        if job is config and defect == "timeline":
            timeline = timeline.replace("1,0,", "1,1,")
        selected = header + "".join(rows[i] for i in job["selected_sequence_indices"])
        (data / "timeline_alignment.csv").write_bytes(timeline.encode("utf-8-sig"))
        (data / "selected_timeline_alignment.csv").write_bytes(selected.encode("utf-8-sig"))
    save_json(old / "job_config.json", previous)
    draw_fields(previous, old / "job_config.json", previous)
    meta = json.loads((old / "metadata.json").read_bytes())
    if defect == "missing_basis":
        meta.pop("manual_view_basis")
    for key in ("legend_ranges", "animation_legend_ranges"):
        meta[key] = previous[key]
    save_json(old / "metadata.json", meta)
    if defect == "old_table":
        (old / "asset/data/selected_timeline_alignment.csv").write_bytes(b"damaged")
    cache = cache_for(tmp_path, previous)
    write_group_member_manifest(
        old, asset_dir=old / "asset", comparison_group="model", odb_path=odb,
        content_fingerprint=cache.source.fingerprint, numeric_config_hash="data",
    )
    cache.remember()
    return old, out, config


@pytest.mark.parametrize("later", [False, True])
def test_new_still_selection_reuses_only_unaffected_animation(tmp_path, later):
    old, out, config = manual_selection_case(tmp_path, later=later)
    cache = cache_for(tmp_path, config)
    assert cache.restore(noop) is None
    manifest, drawn = render_by_field(
        cache, lambda path, job: draw_fields(config, path, job), noop, nullcontext, include_peers=False,
    )
    assert drawn == {"staticFields": [FIELD], "animationFields": ["PILE_CON_S_MISES"] if later else []}
    assert manifest["animations"][FIELD] == 2
    assert (old / GIF).read_bytes() == (out / GIF).read_bytes()
    assert not (old / GIF).samefile(out / GIF)
    verify_render_manifest(out, selection=config["output_selection"])


@pytest.mark.parametrize("defect", ["first", "range", "auto", "missing", "timeline", "old_table"])
def test_selection_change_rejects_incompatible_animation(tmp_path, defect):
    _, out, config = manual_selection_case(tmp_path, defect=defect)
    assert render_by_field(
        cache_for(tmp_path, config), pytest.fail, noop, nullcontext, include_peers=False,
    ) is None
    assert not (out / GIF).exists()


@pytest.mark.parametrize("change", [None, "first"])
def test_timeline_view_reuses_later_animation_across_manual_selections(tmp_path, change):
    old, out, config = manual_selection_case(tmp_path, later=True, stable=True, defect=change)
    manifest, drawn = render_by_field(
        cache_for(tmp_path, config), lambda path, job: draw_fields(config, path, job),
        noop, nullcontext, include_peers=False,
    )
    assert drawn == (None if change == "first" else {"staticFields": [FIELD], "animationFields": []})
    assert manifest["animations"] == {FIELD: 2, "PILE_CON_S_MISES": 3}
    for field in manifest["animations"]:
        path = f"animations/{field}.gif"
        assert (old / path).read_bytes() == (out / path).read_bytes()
    assert json.loads((out / "metadata.json").read_bytes())["manual_view_basis"] == "timeline_v1"
    verify_render_manifest(out, selection=config["output_selection"])


@pytest.mark.parametrize("source", [None, "comparison_group_selected_frames", "comparison_group_manual_override"])
def test_same_end_still_without_animation_uses_current_metadata(tmp_path, source):
    old, out, config = manual_selection_case(
        tmp_path, stable=True, defect="first", still_only=True, group_limits=source,
    )
    if source:
        config["legend_scan_sequences"][FIELD] = [2]
    if source == "comparison_group_manual_override":
        config["legend_ranges"][FIELD]["observed_min"] = 4
    original = deepcopy(config)
    cache = cache_for(tmp_path, config)
    assert cache.restore(noop) is None
    manifest, drawn = render_by_field(cache, pytest.fail, noop, nullcontext, include_peers=False)
    assert drawn is None and not manifest["animations"]
    assert len(manifest["files"]) == 2
    for filename in manifest["files"]:
        assert (out / filename).read_bytes() == (old / filename).read_bytes()
        assert not (out / filename).samefile(old / filename)
    assert config == original
    meta = json.loads((out / "metadata.json").read_bytes())
    assert meta["legend_ranges"] == original["legend_ranges"]
    assert meta["numeric_cache_source"] == original["source_output_dir"]
    assert meta["group_render_receipt"]["method"] == "assembled"
    verify_render_manifest(out, selection=config["output_selection"])


@pytest.mark.parametrize("change", ["coverage", "bounds", "camera", "basis", "gaps", "timeline", "png", "last"])
def test_same_end_still_rejects_unverified_inputs(tmp_path, change):
    old, out, config = manual_selection_case(
        tmp_path, stable=True, defect=None if change == "last" else "first",
        still_only=True, group_limits="comparison_group_selected_frames",
    )
    if change == "coverage":
        config["legend_scan_sequences"][FIELD] = [0]
    elif change == "bounds":
        config["legend_ranges"][FIELD]["min"] = 2
    elif change == "camera":
        config["settings"]["camera_view_vector"] = [1, 0, 1]
    elif change == "basis":
        config.pop("manual_view_basis")
    elif change == "gaps":
        config["unavailable_fields"] = {}
    elif change == "timeline":
        (out / "asset/data/selected_timeline_alignment.csv").write_bytes(b"wrong")
    elif change == "png":
        next((old / "contours").glob("*.png")).write_bytes(b"damaged")
    assert render_by_field(
        cache_for(tmp_path, config), pytest.fail, noop, nullcontext, include_peers=False,
    ) is None
    assert not (out / "contours").exists()


@pytest.mark.parametrize("defect", ["mixed_basis", "missing_basis", "timeline", "old_table", "auto", "missing"])
def test_timeline_view_requires_consistent_receipts(tmp_path, defect):
    _, out, config = manual_selection_case(tmp_path, later=True, stable=True, defect=defect)
    assert render_by_field(
        cache_for(tmp_path, config), pytest.fail, noop, nullcontext, include_peers=False,
    ) is None
    assert not (out / GIF).exists()


@pytest.mark.parametrize("full", [False, True])
@pytest.mark.parametrize("redraw", ["static", "animation"])
def test_merge_and_repeat_only_from_original_fields(tmp_path, full, redraw):
    _, old, out, config, prior, _ = setup(tmp_path, full=full, peer=True)
    key = "legend_ranges" if redraw == "static" else "animation_legend_ranges"
    config[key][FIELD]["max"] += 0.125
    cache = cache_for(tmp_path, config)
    assert cache.restore(noop, reuse_matching_groups=True) is None
    assert (
        render_by_field(cache, pytest.fail, noop, nullcontext, include_peers=False)
        is None
    )
    save_json(out / "job_config.json", config)
    jobs = []

    def draw(request, job):
        jobs.append(job["output_selection"])
        return draw_fields(config, request, job)

    manifest, drawn = render_by_field(
        cache, draw, noop, nullcontext, include_peers=True
    )
    expected = {
        "staticFields": [FIELD] if redraw == "static" else [],
        "animationFields": [FIELD] if redraw == "animation" else [],
    }
    assert drawn == expected and jobs == [dict(expected, data=[])]
    assert manifest["files"].keys() == prior["files"].keys()
    assert (
        manifest["white_png_count"]
        == manifest["transparent_png_count"]
        == (3 if full else 1)
    )
    assert manifest["animations"] == {FIELD: 2}
    for name in prior["files"]:
        changed = ("_LAST.png" in name) == (redraw == "static")
        assert ((old / name).read_bytes() != (out / name).read_bytes()) == changed
        assert not (out / name).samefile(old / name)
    verify_render_manifest(out, selection=config.get("output_selection"))
    meta = json.loads((out / "metadata.json").read_bytes())
    assert meta["group_render_receipt"]["method"] == "partial"
    assert meta["group_render_receipt"]["drawn"] == drawn
    assert (
        meta["applied_legend_ranges"][redraw][FIELD]["max"] == config[key][FIELD]["max"]
    )
    write_group_member_manifest(
        out,
        asset_dir=Path(config["source_output_dir"]),
        comparison_group=config["comparison_group"],
        odb_path=cache.source.path,
        content_fingerprint=cache.source.fingerprint,
        numeric_config_hash="data",
    )
    cache.remember(drawn)
    again = out.parent.parent / "batch_003" / out.name
    again.mkdir(parents=True)
    config.update(output_dir=str(again), render_request_id="third")
    repeat = cache_for(tmp_path, config)
    assert repeat.restore(noop, reuse_matching_groups=True) is None
    identical, drawn = render_by_field(
        repeat, pytest.fail, noop, nullcontext, include_peers=True
    )
    assert drawn is None and identical["files"] == manifest["files"]
    receipt = json.loads((again / "metadata.json").read_bytes())["group_render_receipt"]
    assert receipt["method"] == "assembled"
    assert "parts" not in receipt and "viewport_anchors" not in receipt
    assert {s["batch"] for s in receipt["sources"]} == {"batch_001", "batch_002"}
    # Disabling cross-group lookup must not allow the copied image in batch 2
    # to become an original. Only the other slot may be borrowed.
    last = out.parent.parent / "batch_004" / out.name
    last.mkdir(parents=True)
    config.update(output_dir=str(last), render_request_id="fourth")
    _, new = render_by_field(
        cache_for(tmp_path, config), draw, noop, nullcontext, include_peers=False
    )
    for key, fields in expected.items():
        assert bool(new[key]) != bool(fields)


def test_reused_frames_move_once_per_background(tmp_path, monkeypatch):
    _, _, out, config, _, _ = setup(tmp_path, full=True, peer=True)
    config["legend_ranges"][FIELD]["max"] += 1
    moves = []
    rename = Path.rename

    def track(path, target):
        if any(p.name.startswith(".reuse-") for p in path.parents):
            moves.append(Path(target).relative_to(out).as_posix())
        return rename(path, target)

    monkeypatch.setattr(Path, "rename", track)
    render_by_field(
        cache_for(tmp_path, config),
        lambda path, job: draw_fields(config, path, job),
        noop,
        nullcontext,
        include_peers=True,
    )
    assert sorted(moves) == [GIF, f"frames/{FIELD}", f"frames_transparent/{FIELD}"]
    verify_render_manifest(out)


@pytest.mark.parametrize("defect", ["extra", "collision", "cancel"])
def test_reused_frame_directories_fail_closed(tmp_path, defect):
    _, old, out, config, prior, _ = setup(tmp_path, full=True, peer=True)
    config["legend_ranges"][FIELD]["max"] += 1
    folder = out / "frames" / FIELD

    def draw(path, job):
        fresh = draw_fields(config, path, job)
        if defect == "extra":
            (path.parent / "frames" / FIELD / "surprise.txt").write_bytes(b"extra")
        elif defect == "collision":
            folder.mkdir(parents=True)
            (folder / "existing.txt").write_bytes(b"keep")
        return fresh

    def check():
        if defect == "cancel" and list(out.glob(".reuse-*/frames/*/*.png")):
            raise ProcessCancelled("cancelled")

    error = ProcessCancelled if defect == "cancel" else ValueError
    with pytest.raises(error, match="cancelled|已有同名|逐帧图目录"):
        render_by_field(
            cache_for(tmp_path, config), draw, check, nullcontext, include_peers=True
        )
    if defect == "collision":
        assert (folder / "existing.txt").read_bytes() == b"keep"
    assert not list(out.glob(".reuse-*"))
    assert not (out / GIF).exists()
    assert not list(out.glob("frames*/*/*.png"))
    assert all((old / name).is_file() for name in prior["files"])
    verify_render_manifest(old)


def test_static_only_redraw_can_retime_animation(tmp_path):
    _, old, out, config, _, _ = setup(tmp_path, peer=True)
    config["legend_ranges"][FIELD]["max"] = 23
    config["settings"]["animation_fps"] = 10
    manifest, _ = render_by_field(
        cache_for(tmp_path, config),
        lambda path, job: draw_fields(config, path, job),
        noop,
        nullcontext,
        include_peers=True,
    )
    assert manifest["animation_timing"]["fields"][FIELD]["seconds"] == 0.2
    assert (old / GIF).read_bytes() != (out / GIF).read_bytes()
    meta = json.loads((out / "metadata.json").read_bytes())
    assert meta["group_render_receipt"]["sources"][0]["retimed"] == [FIELD]


def test_full_export_restricts_rebar_without_changing_source_labels(tmp_path):
    _, _, _, config, _, _ = setup(tmp_path, full=True, peer=True)
    field = "REBAR_LONG_S11_UNDEFORMED"
    config["legend_ranges"][field] = dict(config["legend_ranges"][FIELD])
    config["longitudinal_labels"] = {"R-2": [30]}
    table = (
        Path(config["source_output_dir"])
        / "rebar/rebar_element_stress_force_timehistory.csv"
    )
    table.write_text(
        "InstanceName,ElementLabel\nR-1,15\nR-1,15\nR-2,14\nR-2,30\n",
        encoding="utf-8-sig",
    )
    job = _worker_config(config, {("static", field)}, noop)
    assert job["longitudinal_labels"] == {"R-1": [15], "R-2": [14, 30]}
    assert job["output_selection"]["staticFields"] == [field]
    assert config["longitudinal_labels"] == {"R-2": [30]}
    assert "output_selection" not in config


@pytest.mark.parametrize("keep", ["static", "animation"])
def test_cross_group_subset_only_publishes_requested_files(tmp_path, keep):
    _, old, out, config, _, _ = setup(tmp_path, peer=True)
    if keep == "static":
        config["output_selection"]["animationFields"] = []
        config["animation_legend_ranges"] = {}
        expected = {
            f"{prefix}/{FIELD}_LAST.png"
            for prefix in ("contours", "contours_transparent")
        }
    else:
        config["output_selection"]["staticFields"] = []
        config["legend_ranges"] = {}
        expected = {GIF}
    config["output_selection"]["data"] = ["RF3"]
    manifest, drawn = render_by_field(
        cache_for(tmp_path, config), pytest.fail, noop, nullcontext, include_peers=True
    )
    assert drawn is None
    assert manifest["outputSelection"] == config["output_selection"]
    assert set(manifest["files"]) == expected
    assert all(not (out / key).samefile(old / key) for key in expected)
    verify_render_manifest(out, selection=config["output_selection"])


@pytest.mark.parametrize(
    "defect",
    [
        "camera",
        "both",
        "group",
        "unpublished",
        "corrupt",
        "timeline",
        "link",
        "job",
        "cancel",
        "worker",
        "source",
        "version",
    ],
)
def test_invalid_source_or_cancel_never_publishes_partial_copy(tmp_path, defect):
    _, old, out, config, _, _ = setup(tmp_path, peer=True)
    config["legend_ranges"][FIELD]["min"] = -1
    if defect == "camera":
        config["settings"]["camera_up_vector"] = [1, 0, 1]
    elif defect == "both":
        config["animation_legend_ranges"][FIELD]["max"] += 1e-12
    elif defect == "group":
        config["require_fixed_legends"] = False
    elif defect == "unpublished":
        (old / INCOMPLETE_OUTPUT_MARKER).touch()
    elif defect == "corrupt":
        (old / GIF).write_bytes(b"broken")
    elif defect == "timeline":
        (old / "asset/data/timeline_alignment.csv").write_text("changed")
    elif defect == "job":
        save_json(old / "job_config.json", dict(config, output_dir=str(old)))
    elif defect == "link":
        # A cache reference may never point outside the authorized result tree.
        external = tmp_path / "external" / "group" / "batch_200" / out.name
        external.mkdir(parents=True)
        config.update(output_dir=str(external))
    elif defect == "source":
        Path(config["odb_path"]).write_bytes(b"replaced ODB")
    cache = cache_for(tmp_path, config)
    if defect == "version":
        cache.version = "2026"

    def stop():
        if list(out.glob(".reuse-*/animations/*.gif")):
            raise ProcessCancelled("cancelled")

    def broken_worker(*args):
        raise RuntimeError("worker stopped")

    if defect in ("cancel", "worker"):
        error = ProcessCancelled if defect == "cancel" else RuntimeError
        with pytest.raises(error, match="cancelled|worker stopped"):
            render_by_field(
                cache,
                broken_worker,
                stop if defect == "cancel" else noop,
                nullcontext,
                include_peers=True,
            )
    else:
        assert (
            render_by_field(cache, pytest.fail, noop, nullcontext, include_peers=True)
            is None
        )
    assert not list(out.iterdir())
