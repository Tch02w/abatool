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
