"""Partial CAE renders with actual PNG/GIF publication and cache entries."""

import json
from contextlib import nullcontext
from pathlib import Path

import pytest
from PIL import Image

from modules.postprocessor.config import save_json
from modules.postprocessor.postprocess_core import finalize_render_output
from modules.postprocessor.process_runner import ProcessCancelled
from modules.postprocessor.render_fields import _worker_config, render_by_field
from modules.postprocessor.render_integrity import image_plan, verify_render_manifest
from modules.postprocessor.render_reuse import RenderCache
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


def draw_fields(config, request, job):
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
            Image.new("RGB", (8, 8), "blue").save(root / name)
    save_json(
        root / "metadata.json",
        {
            "comparison_group": job["comparison_group"],
            "unavailable_fields": job["unavailable_fields"],
            "applied_legend_ranges": applied,
            "group_render_receipt": {
                "request_id": job["render_request_id"],
                "status": "succeeded",
            },
        },
    )
    return finalize_render_output(
        root,
        job["settings"]["animation_fps"],
        render_config=job,
        keep_animation_frames=not config.get("output_selection"),
    )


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
