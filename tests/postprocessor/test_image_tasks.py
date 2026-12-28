"""Real PNG/GIF fixtures for bounded, cancellable image export."""

import threading
from types import SimpleNamespace

import pytest
from PIL import Image

from modules.postprocessor import image_tasks as tasks
from modules.postprocessor import postprocess_core as core
from modules.postprocessor import render_integrity
from modules.postprocessor.process_runner import ProcessCancelled


def _source(root, fields=("A", "B")):
    for i, field in enumerate(fields):
        folder = root / "frames" / field
        folder.mkdir(parents=True)
        for index, value in enumerate([20, 20, 100, 210]):
            Image.new("RGB", (14, 9), (value, 70 * i, 30)).save(folder / f"{index}.png")


@pytest.mark.parametrize(("cpus", "mib", "side", "expected"), [
    (1, 8192, 500, 1), (2, 8192, 500, 2), (16, 8192, 500, 4),
    (16, 8192, 4096, 1), (16, 256, 500, 1),
])
def test_limit_uses_largest_png_cpu_and_memory(tmp_path, monkeypatch, cpus, mib, side, expected):
    monkeypatch.setattr(tasks.os, "process_cpu_count", lambda: cpus)
    monkeypatch.setattr(tasks.psutil, "virtual_memory", lambda: SimpleNamespace(available=mib << 20))
    _source(tmp_path)
    paths = {p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*.png")}
    # The scheduler only reads IHDR. Integrity checks always decode the full files separately.
    path = tmp_path / next(iter(paths))
    dim = side.to_bytes(4, "big")
    path.write_bytes(path.read_bytes()[:16] + dim + dim)
    assert tasks.image_worker_limit(tmp_path, paths, tasks.no_check) == expected


def test_missing_memory_reading_falls_back_to_serial(tmp_path, monkeypatch):
    def unavailable():
        raise OSError("unavailable")

    monkeypatch.setattr(tasks.psutil, "virtual_memory", unavailable)
    assert tasks.image_worker_limit(tmp_path, {"a", "b"}, tasks.no_check) == 1


def test_transparency_boundary_preserves_rgb_and_ignores_input_alpha(tmp_path):
    pixels = [(250, 250, 250, 251), (254, 255, 255, 255), (249, 255, 255, 0),
              (250, 249, 255, 1), (250, 255, 249, 0), (242, 242, 242, 128)]
    source, target = tmp_path / "original.png", tmp_path / "copy.png"
    image = Image.new("RGBA", (len(pixels), 1))
    image.putdata(pixels)
    image.save(source)
    tasks.transparent_png(source, target)
    with Image.open(target) as result:
        assert [result.getpixel((i, 0)) for i in range(len(pixels))] == [
            (r, g, b, 0 if min(r, g, b) >= 250 else 255) for r, g, b, _ in pixels
        ]


def test_ordered_parallel_export_matches_serial_including_delays(tmp_path, monkeypatch):
    baseline, parallel = tmp_path / "serial", tmp_path / "parallel"
    for root in baseline, parallel:
        _source(root)
    monkeypatch.setattr(core, "image_worker_limit", lambda *_: 1)
    ref = core.finalize_render_output(baseline, duration_seconds=1.23)
    monkeypatch.setattr(core, "image_worker_limit", lambda *_: 2)
    barrier = threading.Barrier(2, timeout=10)
    encode = core._write_gif
    entered = set()

    def together(*args, **kwargs):
        entered.add(threading.get_ident())
        barrier.wait()
        return encode(*args, **kwargs)

    monkeypatch.setattr(core, "_write_gif", together)
    messages = []
    actual = core.finalize_render_output(parallel, duration_seconds=1.23, log=messages.append)
    assert len(entered) == 2
    assert list(actual["animations"]) == ["A", "B"]
    assert [s.split(" · ")[1] for s in messages if s.startswith("GIF 校验通过")] == ["A", "B"]
    assert actual.pop("processing_ms")["gifWall"] >= 0
    ref.pop("processing_ms")
    assert ref == actual
    render_integrity.verify_render_manifest(parallel)


def test_log_shows_title_code_and_source_count(tmp_path):
    _source(tmp_path, ("PILE_U_MAG",))
    messages = []
    core.finalize_render_output(tmp_path, log=messages.append)
    assert "GIF 校验通过 · 桩身位移大小（PILE_U_MAG） · 4 个源帧" in messages


def test_other_gifs_stay_unchanged_when_one_field_fails(tmp_path):
    _source(tmp_path)
    core.build_gifs(tmp_path)
    dest = tmp_path / "animations"
    before = {p: p.read_bytes() for p in dest.iterdir()}
    Image.new("RGB", (14, 9), "green").save(tmp_path / "frames/A/0.png")
    Image.new("RGB", (5, 9), "blue").save(tmp_path / "frames/B/3.png")
    with pytest.raises(ValueError, match="尺寸不一致"):
        core.finalize_render_output(tmp_path)
    assert {p: p.read_bytes() for p in dest.iterdir()} == before
    assert not (tmp_path / render_integrity.MANIFEST).exists()


@pytest.mark.parametrize("phase", ["alpha", "encode", "verify", "inventory"])
def test_cancel_during_image_work_keeps_source_and_does_not_publish(tmp_path, monkeypatch, phase):
    _source(tmp_path)
    cancel = threading.Event()
    module, name = {
        "alpha": (core, "transparent_png"),
        "encode": (core, "_write_gif_run"),
        "verify": (render_integrity, "frame_digest"),
        "inventory": (render_integrity, "_file_record"),
    }[phase]
    action = getattr(module, name)

    def interrupt(*args, **kw):
        result = action(*args, **kw)
        cancel.set()
        return result

    def check():
        if cancel.is_set():
            raise ProcessCancelled("stopped")

    monkeypatch.setattr(module, name, interrupt)
    with pytest.raises(ProcessCancelled, match="stopped"):
        core.finalize_render_output(tmp_path, check_cancelled=check)
    assert len(list((tmp_path / "frames").rglob("*.png"))) == 8
    assert not (tmp_path / render_integrity.MANIFEST).exists()
    assert not list(tmp_path.rglob(".encoding-*"))
    if phase != "inventory":
        assert not list(tmp_path.rglob("*.gif"))
