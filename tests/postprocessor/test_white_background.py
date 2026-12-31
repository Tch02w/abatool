"""Abaqus RGB colour keys, real alpha and previously published group renders."""

import hashlib
import json
from contextlib import nullcontext

import pytest
from PIL import Image

from modules.postprocessor import postprocess_core as core
from modules.postprocessor import render_fields
from modules.postprocessor.process_runner import ProcessCancelled
from modules.postprocessor.render_fields import render_by_field
from modules.postprocessor.render_integrity import MANIFEST, verify_render_manifest
from modules.postprocessor.white_background import finish_white_pngs
from tests.postprocessor import test_render_reuse
from tests.postprocessor.test_render_fields import cache_for, draw_fields
from tests.postprocessor.test_render_integrity import render_case
from tests.postprocessor.test_render_reuse import FIELD, GIF, noop, setup

STILL = f"contours/{FIELD}_LAST.png"
FRAME = f"frames/{FIELD}/0000_Load_F0000.png"
KEY = (254, 254, 254)


def keyed_png(path):
    with Image.new("RGB", (8, 8), "red") as image:
        image.putpixel((0, 0), KEY)
        image.save(path, transparency=KEY)
    return path.read_bytes()


def backgrounds(white, transparent):
    return {"export_white_background_png": white, "export_transparent_background_png": transparent}


def single_background(tmp_path, monkeypatch, *, white, full=False, alpha=False):
    def inputs(folder):
        config = render_case(folder)
        for path in folder.rglob("*.png"):
            if alpha and path.name.endswith("_LAST.png"):
                Image.new("RGBA", (8, 8), (128, 0, 10, 122)).save(path)
            else:
                keyed_png(path)
        return config

    monkeypatch.setattr(test_render_reuse, "render_case", inputs)
    return setup(tmp_path, full=full, peer=True, backgrounds=backgrounds(white, not white))


@pytest.mark.parametrize("full", [False, True])
@pytest.mark.parametrize("white", [True, False])
def test_drop_background_copies_only_requested_files(tmp_path, full, white):
    _, old, out, config, prior, _ = setup(tmp_path, full=full, peer=True)
    config["settings"].update(backgrounds(white, not white))
    manifest, drawn = render_by_field(
        cache_for(tmp_path, config), pytest.fail, noop, nullcontext, include_peers=True,
    )
    assert drawn is None
    assert manifest["files"] == {
        k: v for k, v in prior["files"].items() if k == GIF or ("_transparent/" in k) != white
    }
    assert all(not (old / name).samefile(out / name) for name in manifest["files"])
    verify_render_manifest(out, selection=config.get("output_selection"))


def test_still_cannot_be_silently_lost_when_both_backgrounds_are_off(tmp_path):
    _, _, out, config, _, _ = setup(tmp_path, peer=True)
    config["settings"].update(backgrounds(False, False))
    assert render_by_field(
        cache_for(tmp_path, config), pytest.fail, noop, nullcontext, include_peers=True,
    ) is None
    assert not list(out.iterdir())


def test_switching_background_then_retiming_reuses_only_the_original_gif(tmp_path, monkeypatch):
    _, old, out, config, _, _ = single_background(tmp_path, monkeypatch, white=False)
    config["settings"].update(backgrounds(True, False), animation_fps=10)
    _, drawn = render_by_field(
        cache_for(tmp_path, config), pytest.fail, noop, nullcontext, include_peers=True,
    )
    assert drawn is None
    assert_opaque(out / STILL)
    with Image.open(old / GIF) as before, Image.open(out / GIF) as after:
        assert before.info["duration"] == 80 and after.info["duration"] == 200
        assert before.convert("RGBA").tobytes() == after.convert("RGBA").tobytes()


@pytest.mark.parametrize("full", [False, True])
@pytest.mark.parametrize("white", [False, True])
@pytest.mark.parametrize("keep", [False, True])
def test_lossless_background_switch_without_cae(tmp_path, monkeypatch, full, white, keep):
    _, old, out, config, prior, _ = single_background(tmp_path, monkeypatch, white=white, full=full)
    original = {n: (old / n).read_bytes() for n in prior["files"]}
    config["settings"].update(backgrounds(keep or not white, keep or white))
    cache = cache_for(tmp_path, config)
    assert cache.restore(noop, reuse_matching_groups=True) is None
    assert render_by_field(cache, pytest.fail, noop, nullcontext, include_peers=False) is None
    manifest, drawn = render_by_field(cache, pytest.fail, noop, nullcontext, include_peers=True)
    assert drawn is None and (out / GIF).read_bytes() == original[GIF]
    assert all((old / n).read_bytes() == raw for n, raw in original.items())
    count = 3 if full else 1
    assert manifest["white_png_count"] == (count if keep or not white else 0)
    assert manifest["transparent_png_count"] == (count if keep or white else 0)
    receipt = json.loads((out / "metadata.json").read_bytes())["group_render_receipt"]
    assert receipt["sources"][0]["convertedPngs"] == count and receipt["method"] == "assembled"
    assert not manifest["original_pngs_preserved"]
    for name in manifest["files"]:
        if name.endswith(".gif"):
            continue
        if "_transparent/" in name:
            with Image.open(out / name) as im:
                assert im.getpixel((0, 0)) == (*KEY, 0)
                assert im.getpixel((0, 1)) == (255, 0, 0, 255)
        else:
            assert_opaque(out / name)
            assert name in manifest["white_png_sources"]
    verify_render_manifest(out, selection=config.get("output_selection"))


@pytest.mark.parametrize("white", [True, False])
def test_alpha_source_redraws_only_still_keeps_gif(tmp_path, monkeypatch, white):
    _, old, out, config, prior, _ = single_background(tmp_path, monkeypatch, white=white, alpha=True)
    assert "png_rgb_sources" not in prior
    config["settings"].update(backgrounds(True, True))
    manifest, drawn = render_by_field(
        cache_for(tmp_path, config), lambda p, j: draw_fields(config, p, j), noop,
        nullcontext, include_peers=True,
    )
    assert drawn == {"staticFields": [FIELD], "animationFields": []}
    assert manifest["files"][GIF] == prior["files"][GIF]
    assert not (out / GIF).samefile(old / GIF)


@pytest.mark.parametrize("defect", ["cancel", "source", "pixels", "camera", "resolution"])
def test_background_conversion_never_publishes_invalid_artifacts(tmp_path, monkeypatch, defect):
    _, _, out, config, _, _ = single_background(tmp_path, monkeypatch, white=True)
    config["settings"].update(backgrounds(False, True))
    if defect == "camera":
        config["settings"]["camera_view_vector"] = [0, 1, 0]
    if defect == "resolution":
        config["settings"]["image_width"] += 1
    convert = render_fields.convert_background
    called = []

    def interrupt(source, record, target, **kwargs):
        called.append(True)
        if defect == "source":
            source.write_bytes(b"changed")
        if defect == "pixels":
            save = Image.Image.save

            def changed(image, *args, **kw):
                copy = image.copy()
                # Alter RGB under a completely transparent pixel.
                copy.putpixel((0, 0), (0, 0, 0, 0))
                save(copy, *args, **kw)

            monkeypatch.setattr(Image.Image, "save", changed)
        return convert(source, record, target, **kwargs)

    def check():
        if defect == "cancel" and list(out.glob(".reuse-*/contours_transparent/*.png")):
            raise ProcessCancelled("cancelled")

    monkeypatch.setattr(render_fields, "convert_background", interrupt)
    args = cache_for(tmp_path, config), pytest.fail, check, nullcontext
    if defect == "cancel":
        with pytest.raises(ProcessCancelled):
            render_by_field(*args, include_peers=True)
    else:
        assert render_by_field(*args, include_peers=True) is None
    assert bool(called) == (defect not in ("camera", "resolution"))
    assert not list(out.iterdir())


def assert_opaque(path):
    with Image.open(path) as image:
        assert "transparency" not in image.info
        assert image.convert("RGBA").getchannel("A").getextrema() == (255, 255)
        assert image.getpixel((0, 0)) == KEY
        assert image.getpixel((0, 1)) == (255, 0, 0)


def test_white_export_keeps_compressed_rgb_and_separate_transparent_copy(tmp_path):
    config = render_case(tmp_path)
    originals = {name: keyed_png(tmp_path / name) for name in (STILL, FRAME)}
    untouched = tmp_path / FRAME.replace("0000", "0002")
    original = untouched.read_bytes()
    manifest = core.finalize_render_output(tmp_path, render_config=config)
    verify_render_manifest(tmp_path)
    assert not manifest["original_pngs_preserved"]
    assert untouched.read_bytes() == original
    for name, raw in originals.items():
        assert manifest["white_png_sources"][name] == hashlib.sha256(raw).hexdigest()
        fixed = (tmp_path / name).read_bytes()
        assert raw[raw.index(b"IDAT") :] == fixed[fixed.index(b"IDAT") :]
        assert_opaque(tmp_path / name)
        with Image.open(tmp_path / name.replace("/", "_transparent/", 1)) as copy:
            assert copy.getpixel((0, 0))[3] == 0
            assert copy.getpixel((0, 1))[3] == 255


def test_alpha_blends_on_white_without_altering_opaque_colours(tmp_path):
    path = tmp_path / STILL
    path.parent.mkdir()
    with Image.new("RGBA", (3, 1), (0, 0, 0, 0)) as image:
        image.putpixel((1, 0), (255, 0, 0, 128))
        image.putpixel((2, 0), (242, 242, 242, 255))
        image.save(path)
    core.finalize_render_output(tmp_path, export_transparent_background_png=False)
    verify_render_manifest(tmp_path)
    with Image.open(path) as image:
        assert image.mode == "RGB"
        assert [image.getpixel((x, 0)) for x in range(3)] == [
            (255, 255, 255),
            (255, 127, 127),
            (242, 242, 242),
        ]


@pytest.mark.parametrize("partial", [False, True])
def test_old_keyed_originals_remain_unchanged_on_reuse(tmp_path, monkeypatch, partial):
    # Reproduce the old writer, including the old checksums and member receipt.
    def legacy(folder, manifest, check, **_kwargs):
        pass

    original = core.finalize_render_output

    def produce(out, *args, **kwargs):
        for name in (STILL, FRAME):
            keyed_png(out / name)
        return original(out, *args, **kwargs)

    with monkeypatch.context() as old:
        old.setattr(core, "finish_white_pngs", legacy)
        old.setattr(
            "tests.postprocessor.test_render_reuse.finalize_render_output", produce
        )
        consume, src, out, config, _, _ = setup(tmp_path, full=True, peer=True)
    before = {p: p.read_bytes() for p in src.rglob("*") if p.is_file()}
    if partial:
        config["legend_ranges"][FIELD]["max"] += 1
        manifest, _ = render_by_field(
            cache_for(tmp_path, config),
            lambda path, job: draw_fields(config, path, job),
            noop,
            nullcontext,
            include_peers=True,
        )
    else:
        manifest = consume(cross=True)
        assert_opaque(out / STILL)
    assert_opaque(out / FRAME)
    assert FRAME in manifest["white_png_sources"]
    assert (out / GIF).read_bytes() == before[src / GIF]
    assert all(p.read_bytes() == data for p, data in before.items())
    verify_render_manifest(out)
    verify_render_manifest(src)


@pytest.mark.parametrize("only_gif", [False, True])
def test_reduced_selection_keeps_only_applicable_source_digests(
    tmp_path, monkeypatch, only_gif
):
    original = core.finalize_render_output

    def produce(out, *args, **kwargs):
        keyed_png(out / STILL)
        return original(out, *args, **kwargs)

    monkeypatch.setattr(
        "tests.postprocessor.test_render_reuse.finalize_render_output", produce
    )
    consume, src, out, cfg, prior, _ = setup(tmp_path, scan=True, published_config=True)
    selection = cfg["output_selection"]
    if only_gif:
        selection["staticFields"] = []
        cfg["legend_ranges"] = {}
    else:
        selection["animationFields"] = []
        cfg["animation_legend_ranges"] = {}
        cfg["legend_scan_sequences"][FIELD] = [2]
    result = consume()
    assert result is not None
    assert not result["original_pngs_preserved"]
    if only_gif:
        assert "white_png_sources" not in result
        assert set(result["files"]) == {GIF}
    else:
        assert result["white_png_sources"] == prior["white_png_sources"]
        assert (out / STILL).read_bytes() == (src / STILL).read_bytes()
        assert_opaque(out / STILL)
    verify_render_manifest(out, selection=selection)


def test_changed_source_and_cancel_do_not_publish_or_leave_temporary_png(tmp_path):
    path = tmp_path / STILL
    path.parent.mkdir()
    data = keyed_png(path)
    record = {"bytes": len(data), "sha256": "0" * 64}
    manifest = {"export_white_background_png": True, "files": {STILL: record}}
    with pytest.raises(ValueError, match="已更改"):
        finish_white_pngs(tmp_path, manifest, noop)
    record["sha256"] = hashlib.sha256(data).hexdigest()

    def cancel():
        if any(p != path for p in path.parent.iterdir()):
            raise ProcessCancelled("cancel")

    with pytest.raises(ProcessCancelled):
        finish_white_pngs(tmp_path, manifest, cancel)
    assert list(path.parent.iterdir()) == [path]
    assert path.read_bytes() == data
    assert not (tmp_path / MANIFEST).exists()
