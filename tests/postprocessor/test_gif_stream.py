"""Check concurrent encoding against real PNGs and the normal publication checks."""

import json
import threading
from types import SimpleNamespace

import pytest
from PIL import Image

from modules.postprocessor import gif_stream
from modules.postprocessor.postprocess_core import finalize_render_output
from modules.postprocessor.process_runner import ProcessCancelled
from modules.postprocessor.render_integrity import verify_render_manifest

FIELD = "PILE_U_MAG"
SECOND = "PILE_CON_S_MISES"


@pytest.fixture(autouse=True)
def allow_stream(monkeypatch):
    monkeypatch.setattr(gif_stream.psutil, "cpu_percent", lambda interval: 10)
    monkeypatch.setattr(gif_stream.os, "process_cpu_count", lambda: 8)
    monkeypatch.setattr(gif_stream, "_slots", threading.BoundedSemaphore(2))
    monkeypatch.setattr(gif_stream, "_assist_slots", threading.BoundedSemaphore(1))
    monkeypatch.setattr(
        gif_stream.psutil, "virtual_memory", lambda: SimpleNamespace(available=4 << 30)
    )


def inputs(root, fields=(FIELD,)):
    data = root / "data"
    data.mkdir(parents=True)
    (data / "timeline_alignment.csv").write_text(
        "SequenceIndex,StepName,FrameIndex\n0,A,0\n1,A,1\n2,B,1\n3,B,2\n"
    )
    for name in fields:
        folder = root / "frames" / name
        folder.mkdir(parents=True)
        for key, color in (("0000_A_F0000", "red"), ("0002_B_F0001", "red"), ("0003_B_F0002", "blue")):
            Image.new("RGB", (20, 10), color).save(folder / (key + ".png"))
    missing = {k: {"field_absent": [1]} for k in fields}
    body = {
        "group_render_receipt": {"request_id": "test", "status": "succeeded"},
        "applied_legend_ranges": {"animation": dict.fromkeys(fields), "static": {}},
        "unavailable_fields": missing,
    }
    (root / "metadata.json").write_text(json.dumps(body))
    return {
        "settings": {"image_width": 20, "image_height": 10, "animation_fps": 25},
        "source_output_dir": str(root),
        "output_dir": str(root),
        "output_selection": {"animationFields": list(fields), "data": [], "staticFields": []},
        "render_request_id": "test",
        "unavailable_fields": missing,
        "pile_display_set": "PILE",
        "pile_concrete_set": "CONCRETE",
        "reinforcement_mode": "none",
    }


def begin(config, check=lambda: None, log=lambda text: None):
    return gif_stream.stream_animations(config, check, log)


def send(stream, numbers=(1, 2, 3), field=FIELD):
    for i in numbers:
        stream.receive(f"GIF_READY|test|{field}|{i}|3")


def finalize(root, cfg, ready):
    return finalize_render_output(
        root, 25, render_config=cfg, prepared=ready,
        duration_seconds=cfg["settings"].get("animation_duration_seconds"),
    )


def full_inputs(root):
    cfg = inputs(root, (FIELD, SECOND))
    del cfg["output_selection"]
    # The concrete has stresses but no damage outputs anywhere on this timeline.
    meta = json.loads((root / "metadata.json").read_bytes())
    for field in ("PILE_CON_DAMAGET", "PILE_CON_DAMAGEC"):
        cfg["unavailable_fields"][field] = {"field_absent": [0, 1, 2, 3]}
    meta["unavailable_fields"] = cfg["unavailable_fields"]
    for field in (FIELD, SECOND):
        target = root / "contours" / (field + "_LAST.png")
        target.parent.mkdir(exist_ok=True)
        Image.new("RGB", (20, 10), "cyan").save(target)
        meta["applied_legend_ranges"]["static"][field] = {"mode": "auto"}
    (root / "metadata.json").write_text(json.dumps(meta))
    return cfg


@pytest.mark.parametrize("white,transparent", [(True, False), (True, True), (False, True)])
def test_full_export_streams_only_available_fields_and_keeps_pngs(tmp_path, white, transparent):
    actual, baseline = tmp_path / "actual", tmp_path / "baseline"
    cfg, ref = full_inputs(actual), full_inputs(baseline)
    options = {"export_white_background_png": white, "export_transparent_background_png": transparent}
    expected = finalize_render_output(baseline, 25, render_config=ref, **options)
    with begin(cfg) as stream:
        send(stream)
        send(stream, field=SECOND)
        ready = stream.finish()
        assert set(ready.fields) == {FIELD, SECOND}
        got = finalize_render_output(actual, 25, render_config=cfg, prepared=ready, **options)
    assert got.pop("processing_ms")["gifStreamFrames"] == 6
    expected.pop("processing_ms")
    assert got == expected
    assert "outputSelection" not in got and len(got["files"]) == 2 + 8 * (white + transparent)
    assert len(list((actual / "frames").rglob("*.png"))) == 6 * white
    assert len(list((actual / "frames_transparent").rglob("*.png"))) == 6 * transparent
    verify_render_manifest(actual)


@pytest.mark.parametrize("fault", ["incomplete", "wrong_total", "wrong_field"])
def test_full_export_uses_authoritative_files_when_notifications_are_wrong(tmp_path, fault):
    cfg = full_inputs(tmp_path)
    with begin(cfg) as stream:
        send(stream)
        if fault == "wrong_total":
            stream.receive(f"GIF_READY|test|{SECOND}|1|4")
            send(stream, (2, 3), SECOND)
        elif fault == "wrong_field":
            send(stream, field="PILE_CON_DAMAGET")
            send(stream, field=SECOND)
        assert stream.finish() is None
    got = finalize(tmp_path, cfg, None)
    assert got["animations"] == {FIELD: 3, SECOND: 3}
    verify_render_manifest(tmp_path)


def test_full_export_in_mm_uses_normal_encoder(tmp_path):
    cfg = full_inputs(tmp_path)
    cfg["settings"]["image_size_unit"] = "mm"
    with begin(cfg) as stream:
        assert stream.future is None and stream.finish() is None
    assert finalize(tmp_path, cfg, None)["animations"] == {FIELD: 3, SECOND: 3}
    verify_render_manifest(tmp_path)


def test_cancel_full_export_between_fields_does_not_publish_or_consume_slot(tmp_path):
    cfg = full_inputs(tmp_path)
    stopped = threading.Event()

    def check():
        if stopped.is_set():
            raise ProcessCancelled("stopped")

    with pytest.raises(ProcessCancelled), begin(cfg, check) as stream:
        send(stream)
        stopped.set()
        stream.finish()
    assert stream.future.done() and gif_stream._reserved == 0
    assert not list(tmp_path.rglob("*.gif"))
    assert not list(tmp_path.glob(".gif-work-*"))
    assert not (tmp_path / "render_postprocess_manifest.json").exists()


def test_full_export_rechecks_preserved_source_after_gif_verify(tmp_path, monkeypatch):
    from modules.postprocessor import postprocess_core

    cfg = full_inputs(tmp_path)
    original = postprocess_core.build_gifs

    def change_frame(*args, **kwargs):
        counts = original(*args, **kwargs)
        Image.new("RGB", (20, 10), "black").save(tmp_path / "frames" / FIELD / "0000_A_F0000.png")
        return counts

    monkeypatch.setattr(postprocess_core, "build_gifs", change_frame)
    with begin(cfg) as stream:
        send(stream)
        send(stream, field=SECOND)
        prepared = stream.finish()
        assert prepared is not None
        with pytest.raises(ValueError, match="GIF 编码后源帧已更改"):
            finalize(tmp_path, cfg, prepared)
    assert not (tmp_path / "render_postprocess_manifest.json").exists()


def test_truncated_frame_cannot_pass_early_or_final_verification(tmp_path):
    cfg = full_inputs(tmp_path)
    png = tmp_path / "frames" / FIELD / "0000_A_F0000.png"
    png.write_bytes(png.read_bytes()[:-2])
    with begin(cfg) as stream:
        send(stream)
        send(stream, field=SECOND)
        assert stream.finish() is None
    with pytest.raises(ValueError, match="被截断"):
        finalize_render_output(tmp_path, 25, render_config=cfg, export_white_background_png=False)
    assert not (tmp_path / "render_postprocess_manifest.json").exists()


@pytest.mark.parametrize("duration", [None, 1.25])
def test_real_overlap_and_byte_equivalence(tmp_path, monkeypatch, duration):
    baseline, actual = tmp_path / "baseline", tmp_path / "stream"
    cfg = inputs(actual, (FIELD, SECOND))
    ref = inputs(baseline, (FIELD, SECOND))
    for request in (cfg, ref):
        request["settings"]["animation_duration_seconds"] = duration
    expected = finalize(baseline, ref, None)
    read = threading.Event()
    original = gif_stream._write_gif

    def assert_early_read(*args, open_frame, **kwargs):
        def signal(path):
            image = open_frame(path)
            read.set()
            return image
        return original(*args, open_frame=signal, **kwargs)

    monkeypatch.setattr(gif_stream, "_write_gif", assert_early_read)
    messages = []
    with begin(cfg, log=messages.append) as stream:
        stream.receive("CAE 正常消息")
        stream.receive("GIF_READY|wrong|PILE_U_MAG|3|3")
        stream.receive("GIF_READY|test|../bad|2|3")
        stream.receive("GIF_READY|test|PILE_U_MAG|0|3")
        send(stream, (1,))
        assert read.wait(5), "first PNG was not read during rendering"
        send(stream, (2, 3))
        send(stream, field=SECOND)
        ready = stream.finish()
        assert len(ready.sources) == 6 and not (actual / "animations").exists()
        got = finalize(actual, cfg, ready)
    assert not list(actual.glob(".gif-work-*"))
    assert got.pop("processing_ms")["gifStreamFrames"] == 6
    expected.pop("processing_ms")
    assert got == expected
    assert messages[0] == "CAE 正常消息"
    assert sum("已写出 3/3 帧" in s for s in messages) == 2
    assert not any("GIF_READY" in s for s in messages)
    verify_render_manifest(actual, selection=cfg["output_selection"])


@pytest.mark.parametrize("events", [(), (1,), (2, 3), (1, 1), (1, 2, 3, 3)])
def test_incomplete_notifications_use_all_authoritative_pngs(tmp_path, events):
    cfg = inputs(tmp_path)
    with begin(cfg) as stream:
        send(stream, events)
        assert stream.finish() is None
        assert finalize(tmp_path, cfg, None)["animations"] == {FIELD: 3}
    assert not list(tmp_path.glob(".gif-work-*"))


@pytest.mark.parametrize("change", ["png", "gif", "receipt", "fps", "missing"])
def test_stale_or_damaged_files_cannot_be_published(tmp_path, change):
    cfg = inputs(tmp_path)
    with begin(cfg) as stream:
        send(stream)
        prepared = stream.finish()
        png = tmp_path / "frames" / FIELD / "0003_B_F0002.png"
        if change == "png":
            Image.new("RGB", (20, 10), "green").save(png)
        elif change == "gif":
            prepared.fields[FIELD].path.write_bytes(b"GIF89a")
        elif change == "receipt":
            cfg["render_request_id"] = "different"
        elif change == "fps":
            cfg["settings"]["animation_duration_seconds"] = 1.0
        else:
            png.unlink()
        with pytest.raises(ValueError):
            finalize(tmp_path, cfg, prepared)
    assert not list(tmp_path.rglob("*.gif"))
    assert not list(tmp_path.glob(".gif-work-*"))
    assert not (tmp_path / "render_postprocess_manifest.json").exists()


def test_cancel_an_incomplete_stream_and_reuse_its_slot(tmp_path):
    cfg = inputs(tmp_path)
    cancelled = threading.Event()

    def check():
        if cancelled.is_set():
            raise ProcessCancelled("stopped")

    with pytest.raises(ProcessCancelled), begin(cfg, check) as stream:
        send(stream, (1,))
        cancelled.set()
        stream.finish()
    assert stream.future.done() and gif_stream._reserved == 0
    assert not list(tmp_path.glob(".gif-work-*"))
    assert not list(tmp_path.rglob("*.gif"))
    with begin(cfg) as retry:
        send(retry)
        assert retry.finish().fields[FIELD].path.is_file()
    assert not list(tmp_path.rglob("*.gif"))


def test_memory_and_concurrency_limits_do_not_block_cae(tmp_path, monkeypatch):
    cfg = inputs(tmp_path)
    with begin(cfg), begin(cfg), begin(cfg) as third:
        assert third.future is None
    assert gif_stream._reserved == 0
    monkeypatch.setattr(gif_stream.psutil, "virtual_memory", lambda: SimpleNamespace(available=128 << 20))
    with begin(cfg) as low:
        send(low)
        assert low.future is None and low.finish() is None
    assert finalize(tmp_path, cfg, None)["animations"] == {FIELD: 3}


@pytest.fixture
def checked_field(monkeypatch):
    """Use the first GIF as a barrier. The final CAE notice has not arrived."""
    checked = threading.Event()
    original = gif_stream.ImagePreparation._verify

    def observe(self, name, ready):
        original(self, name, ready)
        if name == FIELD:
            checked.set()

    monkeypatch.setattr(gif_stream.ImagePreparation, "_verify", observe)
    return checked


@pytest.mark.parametrize("mode", ["both", "transparent", "white", "selected"])
def test_first_field_verified_while_waiting_for_next_field(tmp_path, checked_field, mode):
    selected = mode == "selected"
    cfg = inputs(tmp_path, (FIELD, SECOND)) if selected else full_inputs(tmp_path)
    options = {
        "export_white_background_png": mode != "transparent",
        "export_transparent_background_png": mode != "white",
    }
    cfg["settings"].update(options)
    with begin(cfg) as stream:
        send(stream)
        assert checked_field.wait(8) and not stream.future.done()
        assert not (tmp_path / "animations").exists()
        assert not (tmp_path / "frames_transparent").exists()
        send(stream, field=SECOND)
        pending = stream.finish()
        assert FIELD in pending.preparation.gif_ms
        got = finalize_render_output(tmp_path, 25, render_config=cfg, prepared=pending, **options)
        costs = got["processing_ms"]
        assert 1 <= costs["gifCheckedAhead"] <= 2
        if selected or mode == "white":
            assert costs["transparentAhead"] == 0
        else:
            assert 3 <= costs["transparentAhead"] <= 6
    verify_render_manifest(tmp_path, selection=cfg.get("output_selection"))
    assert not list(tmp_path.glob(".gif-work-*"))


@pytest.mark.parametrize("what", ["temporary_png", "temporary_gif", "final_gif"])
def test_tampering_after_early_verification_cannot_be_published(tmp_path, checked_field, monkeypatch, what):
    from modules.postprocessor import postprocess_core

    cfg = full_inputs(tmp_path)
    with begin(cfg) as stream:
        send(stream)
        assert checked_field.wait(8)
        send(stream, field=SECOND)
        pending = stream.finish()
        if what == "temporary_png":
            folder = pending.preparation.stage / "frames_transparent" / FIELD
            changed = next(folder.glob("*.png"))
            before = changed.read_bytes()
            Image.new("RGBA", (20, 10), "lime").save(changed)
            assert changed.read_bytes() != before
        elif what == "temporary_gif":
            pending.fields[FIELD].path.write_bytes(b"GIF89a")
        else:
            original = postprocess_core.build_gifs

            def corrupt(*args, **kwargs):
                result = original(*args, **kwargs)
                (tmp_path / "animations" / f"{FIELD}.gif").write_bytes(b"GIF89a")
                return result

            monkeypatch.setattr(postprocess_core, "build_gifs", corrupt)
        with pytest.raises(ValueError, match="提前校验后"):
            finalize(tmp_path, cfg, pending)
    assert not (tmp_path / "render_postprocess_manifest.json").exists()
    assert not list(tmp_path.glob(".gif-work-*"))


@pytest.mark.parametrize("limit", ["cpu", "memory"])
def test_encoder_can_proceed_without_extra_worker(tmp_path, monkeypatch, limit):
    cfg = full_inputs(tmp_path)
    if limit == "cpu":
        monkeypatch.setattr(gif_stream, "_assist_slots", threading.BoundedSemaphore(0))
    else:
        monkeypatch.setattr(gif_stream.psutil, "virtual_memory", lambda: SimpleNamespace(available=160 << 20))
    with begin(cfg) as stream:
        send(stream)
        send(stream, field=SECOND)
        ready = stream.finish()
        assert ready.preparation is None
        got = finalize(tmp_path, cfg, ready)
    assert got["processing_ms"]["gifStreamFrames"] == 6
    assert "gifCheckedAhead" not in got["processing_ms"]
    assert got["transparent_png_count"] == 8
    assert gif_stream._reserved == 0
    verify_render_manifest(tmp_path)


def test_cancel_during_preparation_releases_both_workers(tmp_path, monkeypatch):
    cfg = full_inputs(tmp_path)
    stopped = threading.Event()

    def check():
        if stopped.is_set():
            raise ProcessCancelled("cancelled during verification")

    def cancel(*_):
        stopped.set()
        check()

    monkeypatch.setattr(gif_stream.ImagePreparation, "_verify", cancel)
    with pytest.raises(ProcessCancelled), begin(cfg, check) as stream:
        send(stream)
        assert stopped.wait(8)
        stream.finish()
    assert stream.future.done() and gif_stream._reserved == 0
    assert not list(tmp_path.glob(".gif-work-*"))
    assert not (tmp_path / "animations").exists()
    assert not (tmp_path / "frames_transparent").exists()
    assert not (tmp_path / "render_postprocess_manifest.json").exists()


@pytest.mark.parametrize("usage", [90, 100, "unavailable"])
def test_busy_or_unknown_cpu_uses_only_original_encoder(tmp_path, monkeypatch, usage):
    def observe(interval):
        if usage == "unavailable":
            raise OSError("no CPU sample")
        return usage

    monkeypatch.setattr(gif_stream.psutil, "cpu_percent", observe)
    cfg = full_inputs(tmp_path)
    with begin(cfg) as stream:
        send(stream)
        send(stream, field=SECOND)
        ready = stream.finish()
        assert not ready.preparation.hashes
        got = finalize(tmp_path, cfg, ready)
    assert got["processing_ms"]["gifCheckedAhead"] == got["processing_ms"]["transparentAhead"] == 0
    assert got["transparent_png_count"] == 8
    verify_render_manifest(tmp_path)


def test_capacity_recovers_and_checks_spare_cores_without_sleeping(tmp_path, monkeypatch):
    from modules.postprocessor import image_preparation

    now, calls = [1.0], []
    samples = iter([100, 80, 65, 95])

    def observe(interval):
        calls.append(interval)
        return next(samples)

    monkeypatch.setattr(image_preparation, "perf_counter", lambda: now[0])
    monkeypatch.setattr(image_preparation.psutil, "cpu_percent", observe)
    prep = image_preparation.ImagePreparation(tmp_path, lambda: None, transparent=True)
    try:
        for when, expected in [(1, False), (1.5, False), (2, False), (3, True), (4, False)]:
            now[0] = when
            assert prep._has_capacity() is expected
        assert calls == [0.1, None, None, None]
    finally:
        prep.close()


def test_pending_png_work_is_bounded_and_does_not_hold_large_frames(tmp_path, monkeypatch):
    started = threading.Event()
    release = threading.Event()

    def hold(*args):
        started.set()
        assert release.wait(8)

    prep = gif_stream.ImagePreparation(tmp_path, lambda: None, transparent=True)
    monkeypatch.setattr(prep, "_convert", hold)
    try:
        prep.frame("frames/A/large.png", bytes(512 * 1024 + 1))
        assert not prep._jobs
        for index in range(30):
            prep.frame(f"frames/A/{index}.png", b"small")
        assert started.wait(8)
        assert len(prep._jobs) == 8
    finally:
        release.set()
        prep.close()


def test_extra_work_does_not_consume_memory_needed_by_other_encoders(monkeypatch):
    from contextlib import ExitStack

    monkeypatch.setattr(gif_stream, "_slots", threading.BoundedSemaphore(4))
    size = (1500, 1000)
    with ExitStack() as stack:
        assert stack.enter_context(gif_stream._reserve(size))
        assert not stack.enter_context(gif_stream._reserve(size, assist=True, parallelism=12))
        for _ in range(3):
            assert stack.enter_context(gif_stream._reserve(size))
    assert gif_stream._reserved == 0


@pytest.mark.parametrize(("limit", "helpers"), [(256, 2), (200, 1), (140, 0)])
def test_pair_accounts_for_reserved_encoders_once(
    tmp_path, monkeypatch, limit, helpers
):
    monkeypatch.setattr(gif_stream, "_assist_slots", threading.BoundedSemaphore(2))
    monkeypatch.setattr(
        gif_stream.psutil,
        "virtual_memory",
        lambda: SimpleNamespace(available=limit << 23),
    )
    started = threading.Barrier(3, timeout=5)
    release = threading.Event()

    def hold(self, stage, size, helper):
        started.wait()
        assert release.wait(5)
        return helper is not None

    monkeypatch.setattr(gif_stream.FrameStream, "_encode_fields", hold)
    configs = [inputs(tmp_path / str(n)) for n in range(2)]
    for cfg in configs:
        cfg["settings"].update(image_width=1500, image_height=1000)
    with gif_stream.stream_animation_batch(
        [(cfg, print) for cfg in configs], lambda: None, parallelism=2
    ) as pair:
        try:
            started.wait()
            assert gif_stream._reserved == (2 + helpers) * (
                (16 << 20) + 32 * 1500 * 1000
            )
            assert gif_stream._reserved <= limit << 20
        finally:
            release.set()
        assert sum(s.future.result() for s in pair) == helpers
    assert gif_stream._reserved == 0


def test_second_encoder_declined_frees_first_slot_before_render(tmp_path, monkeypatch):
    monkeypatch.setattr(gif_stream, "_slots", threading.BoundedSemaphore(1))
    configs = [inputs(tmp_path / str(n)) for n in range(2)]
    with gif_stream.stream_animation_batch(
        [(cfg, print) for cfg in configs], lambda: None, parallelism=2
    ) as pair:
        assert all(s.future is None for s in pair)
        assert gif_stream._reserved == 0
        with gif_stream._reserve((20, 10)) as granted:
            assert granted
    assert not list(tmp_path.rglob(".gif-work-*"))


@pytest.mark.parametrize(
    ("width", "height", "budget", "encoders"),
    [(3840, 2160, 256, 1), (2560, 1440, 256, 2), (3840, 2160, 192, 0), (4096, 4096, 256, 0)],
)
def test_large_pair_admission_and_finish(tmp_path, monkeypatch, width, height, budget, encoders):
    monkeypatch.setattr(
        gif_stream.psutil, "virtual_memory", lambda: SimpleNamespace(available=budget << 23)
    )
    configs = [inputs(tmp_path / str(n)) for n in range(2)]
    for cfg in configs:
        cfg["settings"].update(image_width=width, image_height=height)
    starts = [threading.Event(), threading.Event()]
    threads = set()

    def consume(self, stage, size, helper):
        assert not helper and stage.is_dir()
        threads.add(threading.current_thread())
        starts[configs.index(self.config)].set()
        assert self._next() == (FIELD, 1, 3)
        assert self._next() is None
        return gif_stream.PendingAnimations()

    monkeypatch.setattr(gif_stream.FrameStream, "_encode_fields", consume)
    with gif_stream.stream_animation_batch(
        [(cfg, print) for cfg in configs], lambda: None, parallelism=2
    ) as pair:
        assert gif_stream._reserved == encoders * gif_stream._encoder_bytes((width, height))
        assert gif_stream._reserved <= budget << 20
        if encoders:
            for event in starts[:encoders]:
                assert event.wait(5)
            assert starts[1].is_set() == (encoders == 2)
            for stream in reversed(pair):
                send(stream, numbers=(1,))
            assert all(stream.finish() for stream in pair)
            assert len(threads) == encoders
        else:
            assert all(stream.future is None for stream in pair)
    assert gif_stream._reserved == 0
    assert not list(tmp_path.rglob(".gif-work-*"))


def test_shared_encoder_exits_on_full_queue_and_cancel(tmp_path):
    configs = [inputs(tmp_path / str(n)) for n in range(2)]
    for cfg in configs:
        cfg["settings"].update(image_width=3840, image_height=2160)
    with pytest.raises(ProcessCancelled), gif_stream.stream_animation_batch(
        [(cfg, print) for cfg in configs], lambda: None, parallelism=2
    ) as pair:
        for _ in range(257):
            send(pair[1], numbers=(1,))
        assert pair[1].aborted.is_set()
        raise ProcessCancelled("cancel while second stream queued")
    assert all(s.future.done() for s in pair)
    assert gif_stream._reserved == 0
    assert not list(tmp_path.rglob(".gif-work-*"))
