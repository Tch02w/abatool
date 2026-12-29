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
    monkeypatch.setattr(gif_stream, "_slots", threading.BoundedSemaphore(2))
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
