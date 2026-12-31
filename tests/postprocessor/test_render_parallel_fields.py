"""Exercise the real field dispatcher, streamed encoding and finalizer without CAE."""

import json
import threading
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

from modules.postprocessor import gif_stream
from modules.postprocessor.parallel_activity import ParallelActivity
from modules.postprocessor.postprocess_core import finalize_render_output
from modules.postprocessor.process_runner import ProcessCancelled
from modules.postprocessor.render_integrity import image_plan, verify_render_manifest
from modules.postprocessor.render_parallel_fields import (
    _worker_jobs,
    can_share_model,
    field_batches,
    render_frames,
)

U = "PILE_U_MAG"
S = "PILE_CON_S_MISES"
T = "PILE_CON_DAMAGET"
C = "PILE_CON_DAMAGEC"
SOIL = "SOIL_PEEQ_XZ"
SOIL_S = "SOIL_S33_XZ"


@pytest.fixture
def request_data(tmp_path):
    root = tmp_path / "out"
    root.mkdir()
    data = tmp_path / "data"
    data.mkdir()
    (data / "timeline_alignment.csv").write_text(
        "SequenceIndex,StepName,FrameIndex\n"
        + "".join(f"{i},Step,{i}\n" for i in range(13)),
        encoding="utf8",
    )
    fields = [U, S, SOIL, SOIL_S]
    ranges = {f: {"min": -1, "max": 2} for f in fields}
    return {
        "render_request_id": "parent",
        "source_output_dir": str(tmp_path),
        "output_dir": str(root),
        "comparison_group": "A",
        "require_fixed_legends": True,
        "reinforcement_mode": "none",
        "settings": {"image_width": 24, "image_height": 14, "animation_fps": 25},
        "pile_display_set": "PILE",
        "pile_concrete_set": "C",
        "soil_set": "SOIL",
        "unavailable_fields": {S: {"field_absent": [1]}},
        "animation_legend_ranges": ranges,
        "legend_ranges": {U: ranges[U]},
        "output_selection": {
            "data": [],
            "staticFields": [U],
            "animationFields": fields,
        },
    }


def test_live_gate_respects_sole_member_and_worker_budget():
    a = ParallelActivity(1, 4)
    a.begin("draw", 1)
    options = SimpleNamespace(parallel_workers=3, parallel_field_rendering=True)
    assert not can_share_model(options, ["A"], a)
    assert can_share_model(options, ["A"], None)
    assert a.resize(1, 2)
    assert can_share_model(options, ["A"], a)
    assert not can_share_model(options, ["A", "B"], a)
    options.parallel_field_rendering = False
    assert not can_share_model(options, ["A"], a)
    a.finish()


def test_parallel_patch_preserves_original_view_in_both_workers(request_data):
    anchor = {"field": U, "static": True}
    request_data["viewport_anchors"] = [anchor]
    # Original displacement is already available. The two new animations
    # would normally initialize on stress and damage respectively.
    damage = "PILE_CON_DAMAGET"
    request_data["output_selection"].update(staticFields=[], animationFields=[S, damage])
    request_data["animation_legend_ranges"][damage] = {"min": -1, "max": 2}
    with begin(request_data):
        folder = Path(request_data["output_dir"])
        receipt = json.loads((folder / "metadata.json").read_bytes())["group_render_receipt"]
        assert receipt["viewport_anchors"] == [anchor]
        assert [p["viewportAnchors"] for p in receipt["parts"]] == [
            [anchor], [anchor, {"field": S, "static": False}]
        ]


def test_plan_preserves_static_and_all_animation_frames_and_gaps(request_data):
    plan, [left, right] = field_batches(request_data)
    assert set(left) == {("animation", S), ("animation", SOIL)}
    assert set(right) == {("animation", U), ("static", U), ("animation", SOIL_S)}
    assert len(plan["animation", S]) == 12
    assert len(plan["animation", U]) == 13
    assert plan["animation", S][1].endswith("0002_Step_F0002.png")


@pytest.mark.parametrize("fields", [[U, T], [T, C], [U, S, T, C]])
def test_balance_previously_one_sided_fields_and_keep_stills(request_data, fields):
    job = request_data
    # Deliberately reverse the user selection. The renderer has its own order.
    job["output_selection"].update(staticFields=fields[::-1], animationFields=fields)
    job["legend_ranges"] = job["animation_legend_ranges"] = {
        field: {"min": -1, "max": 2} for field in fields
    }
    with begin(job):
        root = Path(job["output_dir"])
        meta = json.loads((root / "metadata.json").read_bytes())
        parts = meta["group_render_receipt"]["parts"]
        assert sorted(part["animationFrames"] for part in parts) == (
            [13, 13] if len(fields) == 2 else [25, 26]
        )
        assert sorted(f for p in parts for f in p["fields"]) == sorted(fields)
        assert meta["contour_sequences"] == fields
        assert set(meta["applied_legend_ranges"]["static"]) == set(fields)
        for part in parts:
            last = fields.index(part["fields"][-1])
            assert part["viewportAnchors"] == [
                {"field": f, "static": True}
                for f in fields[:last]
                if f not in part["fields"]
            ]


def test_gaps_balance_by_actual_frames_and_whole_fields(request_data):
    job = request_data
    job["output_selection"]["animationFields"] = [U, S, T, C]
    job["animation_legend_ranges"].update({f: {"min": 0, "max": 1} for f in (T, C)})
    job["unavailable_fields"].update(
        {
            T: {"field_absent": list(range(5))},
            C: {"field_absent": list(range(8))},
        }
    )
    plan, groups = field_batches(job)
    # 13+5 and 12+8 is closer than 13+8 and 12+5 or the old 26 and 12.
    assert sorted(
        sum(len(plan[k]) for k in g if k[0] == "animation") for g in groups
    ) == [18, 20]
    assert any(("static", U) in g and ("animation", U) in g for g in groups)
    assert {tuple(k for k in g if k[0] == "animation") for g in groups} == {
        (("animation", U), ("animation", C)),
        (("animation", S), ("animation", T)),
    }


def test_do_not_split_longitudinal_labels_between_workers(request_data):
    job = request_data
    bars = ["REBAR_LONG_S_MISES_UNDEFORMED", "REBAR_LONG_S11_UNDEFORMED"]
    job["reinforcement_mode"] = "required"
    job["output_selection"]["animationFields"] = [U, S, *bars]
    job["animation_legend_ranges"].update({f: {"min": 0, "max": 1} for f in bars})
    _, groups = field_batches(job)
    assert any(all(("animation", f) in g for f in bars) for g in groups)


def test_missing_second_pile_or_too_few_frames_never_starts_a_soil_view(request_data):
    job = request_data
    job["unavailable_fields"][S]["field_absent"] = list(range(13))
    assert field_batches(job) is None
    job["output_selection"]["animationFields"] = [U, S]
    job["unavailable_fields"][S]["field_absent"] = [0, 1]
    assert field_batches(job) is None


@pytest.mark.parametrize("fields", [[U, SOIL_S], [U, T, SOIL_S]])
@pytest.mark.parametrize("still", [True, False])
def test_manual_soil_lane_restores_pile_views_and_owns_the_live_session(
    request_data, fields, still
):
    job = request_data
    job.update(frame_mode="manual", manual_view_basis="timeline_v1")
    job["settings"]["local_abaqus_release"] = "2025"
    job["output_selection"].update(
        staticFields=fields if still else [], animationFields=fields[::-1]
    )
    job["legend_ranges"] = job["animation_legend_ranges"] = {
        field: {"min": -1, "max": 2} for field in fields
    }
    calls = {}
    barrier = threading.Barrier(2, timeout=10)

    def draw(path, stream, existing):
        config = json.loads(path.read_bytes())
        calls[config["render_request_id"]] = existing, config
        barrier.wait()
        worker(path, stream, None)

    logs = []
    out = Path(job["output_dir"])
    with render_frames(
        out / "job_config.json",
        job,
        lambda path, stream: draw(path, stream, False),
        lambda: None,
        logs.append,
        lambda _: nullcontext(),
        parallelism=2,
        can_split=lambda: True,
        reuse_render=lambda path, stream: draw(path, stream, True),
    ) as prepared:
        assert len(calls) == 2
        assert sorted(existing for existing, _ in calls.values()) == [False, True]
        for existing, config in calls.values():
            if existing:
                assert config["output_selection"]["animationFields"] == [SOIL_S]
                assert config["viewport_anchors"] == [
                    {"field": f, "static": still} for f in fields[:-1]
                ]
            else:
                assert set(config["output_selection"]["animationFields"]) == set(
                    fields[:-1]
                )
                assert not config.get("viewport_anchors")
        result = finalize_render_output(
            out,
            25,
            render_config=job,
            prepared=prepared,
            export_transparent_background_png=False,
        )
    assert result["animations"] == dict.fromkeys(fields, 13)
    assert len(result["files"]) == len(fields) * (1 + still)
    assert sum("沿用本模型" in line for line in logs) == 1
    verify_render_manifest(out, selection=job["output_selection"])


def test_shared_encoder_switches_before_slower_render_finishes(request_data, monkeypatch):
    # Exercise 4K scheduling with tiny images and the actual encoder.
    job = request_data
    job.update(frame_mode="manual", manual_view_basis="timeline_v1")
    job["settings"]["local_abaqus_release"] = "2025"
    job["output_selection"].update(staticFields=[], animationFields=[U, SOIL_S])
    monkeypatch.setattr(gif_stream, "_encoder_bytes", lambda size: gif_stream._MAX_BYTES)
    monkeypatch.setattr(
        gif_stream.psutil, "virtual_memory", lambda: SimpleNamespace(available=4 << 30)
    )
    started = threading.Event()
    order = []
    encode = gif_stream.FrameStream._encode_fields

    def observe(stream, *args):
        order.append(stream.fields)
        if SOIL_S in stream.fields:
            started.set()
        return encode(stream, *args)

    def draw(path, stream):
        if SOIL_S in stream.fields:
            assert started.wait(10), "encoder waited for both renderers"
        worker(path, stream, None)

    monkeypatch.setattr(gif_stream.FrameStream, "_encode_fields", observe)
    out = Path(job["output_dir"])
    with render_frames(
        out / "job_config.json",
        job,
        draw,
        lambda: None,
        lambda _: None,
        lambda _: nullcontext(),
        parallelism=2,
        can_split=lambda: True,
    ) as prepared:
        assert order == [{U}, {SOIL_S}]
        assert set(prepared.fields) == {U, SOIL_S}
        assert len(prepared.sources) == 26
        assert gif_stream._reserved == gif_stream._MAX_BYTES
    assert gif_stream._reserved == 0


@pytest.mark.parametrize("case", ["automatic", "previous", "short_cut", "no_pile"])
def test_soil_lane_requires_replayable_pile_and_enough_frames(request_data, case):
    job = request_data
    if case != "automatic":
        job.update(frame_mode="manual", manual_view_basis="timeline_v1")
    job["settings"]["local_abaqus_release"] = "2024" if case == "previous" else "2025"
    job["output_selection"].update(staticFields=[], animationFields=[U, SOIL_S])
    if case == "short_cut":
        job["unavailable_fields"][SOIL_S] = {"field_absent": [1, 2]}
    if case == "no_pile":
        job["output_selection"]["animationFields"] = [SOIL, SOIL_S]
    assert field_batches(job) is None


@pytest.mark.parametrize("still", [True, False])
def test_second_view_repeats_first_fit_without_requesting_extra_output(
    request_data, still
):
    if not still:
        request_data["output_selection"]["staticFields"] = []
    plan, groups = field_batches(request_data)
    stress, displacement = _worker_jobs(request_data, plan, groups, lambda: None)
    assert stress["viewport_anchors"] == [{"field": U, "static": still}]
    assert U not in stress["output_selection"]["animationFields"]
    assert U not in stress["output_selection"]["staticFields"]
    assert displacement["viewport_anchors"] == [
        {"field": S, "static": False}, {"field": SOIL, "static": False}
    ]
    assert "viewport_anchors" not in request_data


def test_no_displacement_starts_both_views_on_stress(request_data):
    field = "PILE_CON_DAMAGEC"
    request_data["animation_legend_ranges"][field] = {"min": 0, "max": 1}
    request_data["output_selection"].update(staticFields=[], animationFields=[field, S])
    plan, groups = field_batches(request_data)
    stress, damage = _worker_jobs(request_data, plan, groups, lambda: None)
    assert damage["viewport_anchors"] == [{"field": S, "static": False}]
    assert "viewport_anchors" not in stress


@pytest.mark.parametrize(
    "case", ["single", "soil", "short", "stills", "missing_limit", "limit_lowered"]
)
def test_serial_fallback(request_data, case):
    job = request_data
    sel = job["output_selection"]
    if case == "single":
        sel["animationFields"] = [U]
    elif case == "soil":
        sel.update(animationFields=[SOIL, SOIL_S], staticFields=[])
    elif case == "short":
        sel["animationFields"] = [U, S]
        job["unavailable_fields"][S]["field_absent"].append(3)
    elif case == "stills":
        sel["animationFields"] = []
    elif case == "missing_limit":
        job["animation_legend_ranges"].pop(S)
    limits = iter([True, False] if case == "limit_lowered" else [True, True])
    calls = []
    path = Path(job["output_dir"]) / "original.json"
    with render_frames(
        path,
        job,
        lambda p, _: pytest.fail("started an extra renderer on serial fallback"),
        lambda: None,
        lambda _: None,
        lambda _: nullcontext(),
        parallelism=1,
        can_split=lambda: next(limits),
        reuse_render=lambda p, _: calls.append(p),
    ):
        assert calls == [path]


def worker(path, stream, error):
    job = json.loads(path.read_bytes())
    root = Path(job["output_dir"])
    assert path.parent == root
    plan = image_plan(job, job["unavailable_fields"])
    actual = {"animation": {}, "static": {}}
    for (kind, field), names in plan.items():
        actual[kind][field] = {"mode": "fixed", "min": -1, "max": 2}
        for n, name in enumerate(names, 1):
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with Image.new("RGB", (24, 14), (n * 10, 0, 0)) as image:
                image.putpixel((0, 0), (254, 254, 254))
                image.save(target, transparency=(254, 254, 254))
            if kind == "animation":
                stream.receive(
                    f"GIF_READY|{job['render_request_id']}|{field}|{n}|{len(names)}"
                )
    meta = {
        "comparison_group": job["comparison_group"],
        "numeric_cache_source": job["source_output_dir"],
        "applied_legend_ranges": actual,
        "contour_sequences": list(actual["animation"]),
        "unavailable_fields": job["unavailable_fields"],
        "reinforcement_mode": "none",
        "requested_image_size": [24, 14],
        "image_size_unit": "px",
        "render_viewport_mm": [30, 40],
        "soil_view_vector": [0, 1, 0],
        "soil_camera_up_vector": [0, 0, 1],
        "cae_render_ms": {"fields": 10},
        "group_render_receipt": {
            "request_id": job["render_request_id"],
            "status": "succeeded",
        },
    }
    if "manual_view_basis" in job and not (S in actual["animation"] and error == "basis"):
        meta["manual_view_basis"] = job["manual_view_basis"]
    if "viewport_anchors" in job and error != "anchor":
        meta["group_render_receipt"]["viewport_anchors"] = job["viewport_anchors"]
    if S in actual["animation"]:
        if error == "missing":
            (root / plan["animation", S][0]).unlink()
        elif error == "receipt":
            meta["group_render_receipt"]["request_id"] = "other"
        elif error == "viewport":
            meta["render_viewport_mm"] = [42, 54]
        elif error == "legend":
            actual["animation"][S]["max"] = 99
        elif error == "duplicate":
            meta["contour_sequences"].append(S)
        elif error == "sequences":
            meta["contour_sequences"] = []
        elif error == "cancel":
            raise ProcessCancelled("cancel")
        elif error == "crash":
            raise RuntimeError("no CAE license")
    (root / "metadata.json").write_text(json.dumps(meta), encoding="utf8")


def begin(job, error=None, *, keep_animation_frames=False):
    barrier = threading.Barrier(2, timeout=10)

    def run(path, stream):
        barrier.wait()
        worker(path, stream, error)

    return render_frames(
        Path(job["output_dir"]) / "job_config.json",
        job,
        run,
        lambda: None,
        lambda _: None,
        lambda _: nullcontext(),
        parallelism=1,
        can_split=lambda: True,
        keep_animation_frames=keep_animation_frames,
    )


def use_full_output(job):
    job.pop("output_selection")
    job["legend_ranges"] = job["animation_legend_ranges"]
    # The full renderer normally also includes damage and other soil fields.
    job["unavailable_fields"].update(
        {
            k: {"field_absent": list(range(13))}
            for k in gif_stream.FIELD_SETS
            if k not in job["legend_ranges"]
        }
    )


@pytest.mark.parametrize(
    "mode, white, transparent",
    [("full", True, False), ("full", False, True), ("full", True, True),
     ("patch", True, True), ("selected", True, True)],
)
def test_two_workers_prepare_only_requested_frame_backgrounds(
    request_data, mode, white, transparent, monkeypatch
):
    job = request_data
    out = Path(job["output_dir"])
    if mode == "full":
        use_full_output(job)
    # A patch for a full export looks like a selection to the child renderers.
    patch = mode == "patch"
    keep = mode != "selected"
    args = {"export_white_background_png": white, "export_transparent_background_png": transparent}
    job["settings"].update(args)
    monkeypatch.setattr(gif_stream, "_slots", threading.BoundedSemaphore(2))
    monkeypatch.setattr(gif_stream, "_assist_slots", threading.BoundedSemaphore(2))
    monkeypatch.setattr(gif_stream.psutil, "virtual_memory", lambda: SimpleNamespace(available=4 << 30))
    monkeypatch.setattr(gif_stream.ImagePreparation, "_has_capacity", lambda self: True)
    submit = gif_stream.ImagePreparation.frame

    def wait_for_frame(self, name, raw):
        assert keep, "a GIF-only export must not schedule source PNG preparation"
        # Keep the simulated producer from outrunning the optional helpers.
        submit(self, name, raw)
        if self._jobs:
            self._jobs[-1][0].result(timeout=5)

    monkeypatch.setattr(gif_stream.ImagePreparation, "frame", wait_for_frame)
    with begin(job, keep_animation_frames=patch) as pending:
        prep = pending.preparation
        assert set(prep.white_frames) == (set(pending.sources) if white and keep else set())
        alpha = {key.replace("frames/", "frames_transparent/", 1) for key in pending.sources}
        assert {k for k in prep.hashes if k.startswith("frames_transparent/")} == (
            alpha if transparent and keep else set()
        )
        manifest = finalize_render_output(
            out, 25, render_config=job, prepared=pending, keep_animation_frames=patch, **args
        )
    count = (4 if mode == "full" else 1) + (51 if keep else 0)
    assert len(manifest["files"]) == (white + transparent) * count + 4
    assert manifest["processing_ms"].get("whiteAhead", 0) == (51 if white and keep else 0)
    assert manifest["processing_ms"]["transparentAhead"] == (51 if transparent and keep else 0)
    verify_render_manifest(out, selection=None if keep else job["output_selection"])
    assert not list(out.glob(".draw-*"))
    assert not list(out.rglob(".gif-work-*"))
    assert gif_stream._reserved == 0


@pytest.mark.parametrize("mode", ["selected", "full", "low_memory", "manual"])
def test_two_isolated_workers_and_one_publication(request_data, mode, monkeypatch):
    job = request_data
    out = Path(job["output_dir"])
    if mode == "manual":
        job.update(frame_mode="manual", manual_view_basis="timeline_v1")
    if mode == "full":
        use_full_output(job)
    monkeypatch.setattr(gif_stream, "_slots", threading.BoundedSemaphore(2))
    monkeypatch.setattr(
        gif_stream.psutil,
        "virtual_memory",
        lambda: SimpleNamespace(available=1 if mode == "low_memory" else 4 << 30),
    )
    with begin(job) as prepared:
        assert (prepared is None) == (mode == "low_memory")
        if prepared is not None:
            assert len(prepared.sources) == 51
        result = finalize_render_output(
            out,
            25,
            render_config=job,
            prepared=prepared,
            export_transparent_background_png=False,
        )
    assert result["animations"] == {S: 12, U: 13, SOIL: 13, SOIL_S: 13}
    assert len(result["files"]) == (59 if mode == "full" else 5)
    verify_render_manifest(out, selection=job.get("output_selection"))
    merged = json.loads((out / "metadata.json").read_bytes())
    assert merged.get("manual_view_basis") == job.get("manual_view_basis")
    assert merged["group_render_receipt"]["request_id"] == "parent"
    assert len({p["requestId"] for p in merged["group_render_receipt"]["parts"]}) == 2
    assert [p["viewportAnchors"] for p in merged["group_render_receipt"]["parts"]] == [
        [{"field": U, "static": True}],
        [{"field": S, "static": mode == "full"}, {"field": SOIL, "static": mode == "full"}],
    ]
    assert not list(out.glob(".draw-*"))


@pytest.mark.parametrize(
    "error",
    [
        "missing",
        "viewport",
        "anchor",
        "basis",
        "legend",
        "receipt",
        "sequences",
        "duplicate",
        "cancel",
        "crash",
    ],
)
def test_failed_half_never_publishes(request_data, error):
    if error in ("cancel", "crash"):
        use_full_output(request_data)
    if error == "basis":
        request_data.update(frame_mode="manual", manual_view_basis="timeline_v1")
    exc = {"cancel": ProcessCancelled, "crash": RuntimeError}.get(error, ValueError)
    with pytest.raises(exc), begin(request_data, error):
        pytest.fail("invalid render was exposed to the finalizer")
    assert not list(Path(request_data["output_dir"]).iterdir())
