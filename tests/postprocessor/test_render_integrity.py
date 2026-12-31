"""A successful subprocess and a matching image count alone cannot certify a render."""

import ast
import hashlib
import json
from pathlib import Path

import pytest
from PIL import Image

from modules.postprocessor import postprocess_core as core
from modules.postprocessor import render_integrity
from modules.postprocessor.render_integrity import FIELD_SETS, verify_render_manifest


@pytest.mark.parametrize("size", [(4, 5), (128, 513), (1500, 91), (3840, 35), (65537, 3)])
@pytest.mark.parametrize("mode", ["RGBA", "RGB", "P"])
def test_gif_digest_matches_full_rgba_in_bounded_bands(size, mode, monkeypatch):
    width, height = size
    pixels = bytes(range(256)) * ((width * height + 255) // 256)
    with Image.frombytes("P", size, pixels[: width * height]) as palette:
        palette.putpalette(bytes(range(256)) * 3)
        palette.info["transparency"] = 17
        image = palette.copy() if mode == "P" else palette.convert(mode)
    with image, image.convert("RGBA") as reference:
        expected = hashlib.sha256(reference.tobytes()).digest()
        original = Image.Image.tobytes
        lengths = []

        def observe(band):
            assert band.mode == "RGBA"
            data = original(band)
            lengths.append(len(data))
            return data

        monkeypatch.setattr(Image.Image, "tobytes", observe)
        assert render_integrity.frame_digest(image) == expected
        assert sum(lengths) == width * height * 4
        assert max(lengths) <= max(256 << 10, width * 4)


@pytest.mark.parametrize("issue", ["order", "time", "missing", "extra"])
def test_gif_rejects_first_invalid_run_before_publication(tmp_path, monkeypatch, issue):
    path = tmp_path / "ordered.gif"
    frames = [Image.new("RGB", (8, 4), color) for color in ("red", "blue", "green")]
    expected = [(40, render_integrity.frame_digest(frame)) for frame in frames]
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=40)
    render_integrity.check_gif(path, expected, (8, 4))
    if issue == "order":
        expected.reverse()
    elif issue == "time":
        expected[1] = (50, expected[1][1])
    elif issue == "missing":
        expected.append(expected[0])
    else:
        expected.pop()
    checked = []
    digest = render_integrity.frame_digest

    def count(frame):
        checked.append(frame.tell())
        return digest(frame)

    monkeypatch.setattr(render_integrity, "frame_digest", count)
    with pytest.raises(ValueError, match="GIF"):
        render_integrity.check_gif(path, expected, (8, 4))
    assert checked == {
        "order": [0],
        "time": [0],
        "missing": [0, 1, 2],
        "extra": [0, 1],
    }[issue]


def test_worker_field_roles_match_host_contract():
    worker = Path(core.__file__).parent / "abaqus_scripts/render_group_contours_core.py"
    tree = ast.parse(worker.read_text(encoding="utf-8"))
    specs = next(
        node.value for node in tree.body
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Tuple)
        and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "specs"
    )
    fields = {}
    for item in specs.elts:
        spec = {key.value: val for key, val in zip(item.keys, item.values, strict=True)}
        role = spec.get("set")
        if role is None:
            assert spec["longitudinal"].value is True
        fields[spec["name"].value] = (
            None if role is None else role.slice.value if isinstance(role, ast.Subscript) else role.args[0].value
        )
        if spec["name"].value in render_integrity.UNCUT_PILE_FIELDS:
            assert "soil" not in spec and "longitudinal" not in spec
    assert list(fields.items()) == list(FIELD_SETS.items())
    pile = render_integrity.UNCUT_PILE_FIELDS
    assert set(list(fields)[: len(pile)]) == pile
    scan = worker.with_name("scan_legend_limits.py")
    definitions = next(
        node.value.elts for node in ast.parse(scan.read_text(encoding="utf-8")).body
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
        and node.targets[0].id == "SPECS"
    )
    assert {
        spec.elts[0].value for spec in definitions
        if spec.elts[2].value in {"pile", "concrete", "steel"} and spec.elts[-1].value is False
    } == pile


def render_case(root):
    data = root / "asset/data"
    data.mkdir(parents=True)
    (data / "timeline_alignment.csv").write_text(
        "SequenceIndex,StepIndex,StepName,FrameIndex\n0,0,Load,0\n1,0,Load,1\n2,0,Load,2\n"
    )
    missing = {"PILE_U_MAG": {"field_absent": [1]}}
    metadata = {
        "group_render_receipt": {"request_id": "current", "status": "succeeded"},
        "applied_legend_ranges": {"animation": {"PILE_U_MAG": {}}, "static": {"PILE_U_MAG": {}}},
        "unavailable_fields": missing,
    }
    (root / "metadata.json").write_text(json.dumps(metadata))
    (root / "frames/PILE_U_MAG").mkdir(parents=True)
    (root / "contours").mkdir()
    # Equal source images are valid. GIF encoding merges them and retains both delays.
    for i in (0, 2):
        Image.new("RGB", (8, 8), "red").save(root / f"frames/PILE_U_MAG/{i:04d}_Load_F{i:04d}.png")
    Image.new("RGB", (8, 8), "red").save(root / "contours/PILE_U_MAG_LAST.png")
    return {
        "render_request_id": "current", "source_output_dir": str(data.parent),
        "pile_display_set": "PILE", "reinforcement_mode": "none",
        "selected_sequence_indices": [2], "unavailable_fields": missing,
    }


def test_no_images_must_not_publish_success(tmp_path):
    with pytest.raises(ValueError, match="PNG"):
        core.finalize_render_output(tmp_path)
    assert not (tmp_path / "render_postprocess_manifest.json").exists()


@pytest.mark.parametrize("damage", [
    "missing-frame", "wrong-index", "missing-static", "missing-field",
    "damaged-static", "duplicate-index", "old-receipt", "altered-unavailable",
])
def test_reject_incomplete_render_before_publication(tmp_path, damage):
    config = render_case(tmp_path)
    frame = tmp_path / "frames/PILE_U_MAG/0002_Load_F0002.png"
    static = tmp_path / "contours/PILE_U_MAG_LAST.png"
    if damage == "missing-frame":
        frame.unlink()
    elif damage == "wrong-index":
        frame.rename(frame.with_name("0002_Load_F0001.png"))
    elif damage == "missing-static":
        static.unlink()
    elif damage == "missing-field":
        config["pile_steel_set"] = "STEEL"
    elif damage == "damaged-static":
        static.write_bytes(static.read_bytes()[:-2])
    elif damage == "duplicate-index":
        frame.with_name("0000_Load_F0002.png").write_bytes(frame.read_bytes())
    elif damage == "old-receipt":
        config["render_request_id"] = "new"
    elif damage == "altered-unavailable":
        config["unavailable_fields"] = {}
    with pytest.raises(ValueError):
        core.finalize_render_output(tmp_path, export_transparent_background_png=False, render_config=config)
    assert not (tmp_path / "render_postprocess_manifest.json").exists()


@pytest.mark.parametrize(("white", "transparent"), [(True, True), (True, False), (False, True)])
def test_legal_missing_sequences_and_identical_frames_are_recoverable(tmp_path, white, transparent):
    config = render_case(tmp_path)
    manifest = core.finalize_render_output(
        tmp_path, render_config=config,
        export_white_background_png=white, export_transparent_background_png=transparent,
    )
    assert manifest["animations"] == {"PILE_U_MAG": 2}
    assert manifest["white_png_count"] == 3 * white
    assert manifest["transparent_png_count"] == 3 * transparent
    verify_render_manifest(tmp_path)
    gif = tmp_path / "animations/PILE_U_MAG.gif"
    with Image.open(gif) as im:
        assert im.n_frames == 1 and im.info["duration"] == 400
    gif.write_bytes(gif.read_bytes()[:-1])
    with pytest.raises(ValueError, match="PILE_U_MAG"):
        verify_render_manifest(tmp_path)


def test_unavailable_last_field_does_not_require_static_or_fallback_to_another_step(tmp_path):
    config = render_case(tmp_path)
    config["selected_sequence_indices"] = [1]
    (tmp_path / "contours/PILE_U_MAG_LAST.png").unlink()
    metadata = json.loads((tmp_path / "metadata.json").read_text())
    metadata["applied_legend_ranges"]["static"] = {}
    (tmp_path / "metadata.json").write_text(json.dumps(metadata))
    manifest = core.finalize_render_output(tmp_path, render_config=config)
    assert manifest["white_png_count"] == 2
    verify_render_manifest(tmp_path)


def test_transparent_conversion_does_not_hide_a_truncated_worker_png(tmp_path):
    config = render_case(tmp_path)
    static = tmp_path / "contours/PILE_U_MAG_LAST.png"
    static.write_bytes(static.read_bytes()[:-2])
    with pytest.raises(ValueError, match="PNG"):
        core.finalize_render_output(tmp_path, render_config=config, export_white_background_png=False)
    assert static.exists()


@pytest.mark.parametrize(("color", "duration"), [("red", 10), ("blue", 400)])
def test_reject_incorrect_encoded_gif(tmp_path, monkeypatch, color, duration):
    config = render_case(tmp_path)

    def wrong_encoding(stream, *args, **kwargs):
        Image.new("RGB", (8, 8), color).save(stream, format="GIF", duration=duration)

    monkeypatch.setattr(core, "_write_gif_run", wrong_encoding)
    with pytest.raises(ValueError, match="GIF"):
        core.finalize_render_output(tmp_path, render_config=config)
    assert not (tmp_path / "render_postprocess_manifest.json").exists()
