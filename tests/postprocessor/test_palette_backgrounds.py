"""Verify full exports with both palette-key PNGs and ordinary RGB frames."""

import hashlib
import json
import threading
from contextlib import contextmanager, nullcontext
from pathlib import Path

import pytest
from PIL import Image

from modules.postprocessor import render_fields
from modules.postprocessor.cache import invalidate_content_fingerprint
from modules.postprocessor.process_runner import ProcessCancelled
from modules.postprocessor.render_integrity import verify_render_manifest
from modules.postprocessor.result_assets import (
    INCOMPLETE_OUTPUT_MARKER,
    write_group_member_manifest,
)
from modules.postprocessor.white_background import _palette_region, convert_background
from tests.postprocessor import test_render_reuse
from tests.postprocessor.test_render_fields import cache_for
from tests.postprocessor.test_render_integrity import render_case
from tests.postprocessor.test_render_reuse import GIF, noop, setup
from tests.postprocessor.test_white_background import STILL, backgrounds

KEY = (254, 253, 252)
BOX = (2, 1, 7, 4)


def palette_png():
    image = Image.new("P", (8, 8), 1)
    # Two visually identical near-white colours, only one index is transparent.
    image.putpalette([*KEY, 255, 255, 255, *KEY, 249, 255, 255])
    image.paste(0, BOX)
    image.putpixel((0, 1), 2)
    image.putpixel((0, 2), 3)
    return image


def original_batch(tmp_path, monkeypatch, white):
    def inputs(folder):
        config = render_case(folder)
        for path in folder.rglob("*.png"):
            with palette_png() as image:
                image.save(path, transparency=0)
        return config

    monkeypatch.setattr(test_render_reuse, "render_case", inputs)
    _, old, out, config, prior, _ = setup(
        tmp_path, full=True, peer=True, backgrounds=backgrounds(white, not white)
    )
    assert len(prior["png_palette_sources"]) == 3
    assert "png_rgb_sources" not in prior
    config["settings"].update(backgrounds(True, True))
    return old, out, cache_for(tmp_path, config)


@pytest.mark.parametrize("white", [True, False])
def test_full_batch_preserves_white_legend_and_rgb_under_mask(tmp_path, monkeypatch, white):
    old, out, cache = original_batch(tmp_path, monkeypatch, white)
    barrier = threading.Barrier(2, timeout=10)
    threads = set()
    calls = []
    convert = render_fields.convert_background

    @contextmanager
    def slot():
        calls.append("enter")
        try:
            yield 2
        finally:
            calls.append("leave")

    def overlap(source, record, target, **kwargs):
        assert calls == ["enter"]
        worker = threading.get_ident()
        if worker not in threads:
            threads.add(worker)
            barrier.wait()
        return convert(source, record, target, **kwargs)

    monkeypatch.setattr(render_fields, "convert_background", overlap)
    monkeypatch.setattr(render_fields, "image_worker_limit", lambda *_: 4)
    logs = []
    cache.log = logs.append
    manifest, drawn = render_fields.render_by_field(
        cache, pytest.fail, noop, nullcontext, include_peers=True, conversion_slot=slot
    )
    assert drawn is None and len(threads) == 2 and calls == ["enter", "leave"]
    assert any("共 3 张" in line and "上限 2" in line for line in logs)
    assert (old / GIF).read_bytes() == (out / GIF).read_bytes()
    assert manifest["white_png_count"] == manifest["transparent_png_count"] == 3
    assert len(manifest["white_png_sources"]) == 3
    assert "png_palette_sources" not in manifest
    origin = json.loads((out / "metadata.json").read_bytes())["group_render_receipt"]["sources"][0]
    assert origin["conversionWorkers"] == 2 and origin["convertedPngs"] == 3
    assert origin["conversionMs"] >= 0
    for name in manifest["files"]:
        if name.endswith(".gif"):
            continue
        with Image.open(out / name) as image:
            if "_transparent/" in name:
                assert image.getpixel((2, 1)) == image.getpixel((0, 1)) == (*KEY, 0)
                assert image.getpixel((0, 0)) == (255, 255, 255, 0)
                assert image.getpixel((0, 2)) == (249, 255, 255, 255)
            else:
                assert image.getpixel((2, 1)) == image.getpixel((0, 0)) == (255, 255, 255)
                assert image.getpixel((0, 1)) == KEY
    verify_render_manifest(old)
    verify_render_manifest(out)


@pytest.mark.parametrize("issue", ["hole", "empty", "dark", "partial", "multiple", "no_key"])
def test_unproven_palette_does_not_offer_conversion(issue):
    with palette_png() as image:
        key = 0
        if issue == "hole":
            image.putpixel((3, 2), 2)
        elif issue == "empty":
            image.paste(1, BOX)
        elif issue == "dark":
            key = 3
        elif issue == "partial":
            key = bytes([128, 255, 255, 255])
        elif issue == "multiple":
            key = bytes([0, 255, 0, 255])
        else:
            key = None
        assert _palette_region(image, key) is None


@pytest.mark.parametrize("issue", ["bounds", "colour", "digest", "unexpected_pixel"])
def test_invalid_palette_record_rejected_before_write(tmp_path, issue):
    src, dst = tmp_path / "white.png", tmp_path / "output.png"
    with Image.new("RGB", (8, 8), "white") as image:
        if issue == "unexpected_pixel":
            image.putpixel((3, 2), KEY)
        image.save(src)
    record = {"bytes": src.stat().st_size, "sha256": hashlib.sha256(src.read_bytes()).hexdigest()}
    region = {"box": list(BOX), "rgb": list(KEY), "sha256": "a" * 64}
    if issue == "bounds":
        region["box"][2] = 9
    elif issue == "colour":
        region["rgb"][0] = 249
    elif issue == "digest":
        region["sha256"] = "unknown"
    with pytest.raises(ValueError, match="调色板"):
        convert_background(src, record, dst, white=False, check=noop, region=region)
    assert not dst.exists()


def test_cancel_drains_conversion_workers_before_discarding_stage(tmp_path, monkeypatch):
    old, out, cache = original_batch(tmp_path, monkeypatch, True)
    original = (old / STILL).read_bytes()
    started = threading.Barrier(2, timeout=10)
    cancelled = threading.Event()
    finished = set()

    def cancel(source, record, target, **kwargs):
        if not cancelled.is_set():
            started.wait()
            cancelled.set()
        target.write_bytes(b"not a finished image")
        finished.add(threading.get_ident())
        raise ProcessCancelled("cancel")

    monkeypatch.setattr(render_fields, "image_worker_limit", lambda *_: 2)
    monkeypatch.setattr(render_fields, "convert_background", cancel)
    with pytest.raises(ProcessCancelled):
        render_fields.render_by_field(
            cache, pytest.fail, noop, nullcontext, include_peers=True,
            conversion_slot=lambda: nullcontext(3),
        )
    assert len(finished) == 2 and not list(out.iterdir())
    assert (old / STILL).read_bytes() == original
    verify_render_manifest(old)


def publish(cache):
    write_group_member_manifest(
        cache.out,
        asset_dir=Path(cache.config["source_output_dir"]),
        comparison_group=cache.config["comparison_group"],
        odb_path=cache.source.path,
        content_fingerprint=cache.source.fingerprint,
        numeric_config_hash="data",
    )
    cache.remember_conversions(noop)


def next_request(tmp_path, cache, batch):
    out = cache.out.parent.parent / batch / cache.out.name
    out.mkdir(parents=True)
    return cache_for(tmp_path, dict(cache.config, output_dir=str(out), render_request_id=batch))


@pytest.mark.parametrize("white", [False, True])
def test_repeat_verifies_original_and_direct_conversion_without_transitive_reuse(tmp_path, monkeypatch, white):
    src, first, cache = original_batch(tmp_path, monkeypatch, white)
    manifest, _ = render_fields.render_by_field(cache, pytest.fail, noop, nullcontext, include_peers=True)
    publish(cache)
    assert len(cache.converted) == 1
    repeat = next_request(tmp_path, cache, "third")
    calls = []
    convert = render_fields.convert_background

    def count(*args, **kwargs):
        calls.append(args[0])
        return convert(*args, **kwargs)

    monkeypatch.setattr(render_fields, "convert_background", count)
    result, _ = render_fields.render_by_field(repeat, pytest.fail, noop, nullcontext, include_peers=True)
    assert not calls and not repeat.converted
    assert result["files"] == manifest["files"]
    assert result["white_png_sources"] == manifest["white_png_sources"]
    assert all(not (first / n).samefile(repeat.out / n) for n in result["files"])
    origin = json.loads((repeat.out / "metadata.json").read_bytes())["group_render_receipt"]["sources"][0]
    assert origin["conversionBatch"] == first.parent.name and origin["reusedConvertedPngs"] == 3
    assert origin["batch"] == src.parent.name and "conversionKey" not in origin
    publish(repeat)
    first.rename(first.with_name("moved"))
    next_cache = next_request(tmp_path, repeat, "fourth")
    again, _ = render_fields.render_by_field(next_cache, pytest.fail, noop, nullcontext, include_peers=True)
    assert again["files"] == manifest["files"] and len(calls) == 3
    assert all(path.is_relative_to(src) for path in calls)
    removed = invalidate_content_fingerprint(cache.root, cache.source.fingerprint)
    assert {d.parent.name for d in removed} == {"render", "png_conversion"}


@pytest.mark.parametrize("fault", ["original", "converted", "receipt", "marker", "index", "disable", "view"])
def test_conversion_never_bypasses_original_approval_or_integrity(tmp_path, monkeypatch, fault):
    src, first, cache = original_batch(tmp_path, monkeypatch, True)
    render_fields.render_by_field(cache, pytest.fail, noop, nullcontext, include_peers=True)
    publish(cache)
    repeat = next_request(tmp_path, cache, "recheck")
    if fault == "original":
        (src / STILL).write_bytes(b"broken")
    elif fault == "converted":
        (first / STILL.replace("/", "_transparent/")).write_bytes(b"broken")
    elif fault == "receipt":
        with (first / "metadata.json").open("r+b") as stream:
            stream.write(b" ")
    elif fault == "marker":
        (first / INCOMPLETE_OUTPUT_MARKER).write_bytes(b"pending")
    elif fault == "index":
        next((cache.root / "png_conversion").rglob("payload.json")).write_bytes(b"{}")
    elif fault == "view":
        repeat.config["settings"]["image_width"] += 1
        repeat = cache_for(tmp_path, repeat.config)
    result = render_fields.render_by_field(
        repeat, pytest.fail, noop, nullcontext, include_peers=fault != "disable"
    )
    if fault in ("original", "disable", "view"):
        assert result is None and not list(repeat.out.iterdir())
    else:
        assert result is not None and len(repeat.converted) == 1
        verify_render_manifest(repeat.out)
