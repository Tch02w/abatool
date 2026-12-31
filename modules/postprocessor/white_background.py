"""Finish only verified white PNGs in the new batch, after GIF encoding."""

from __future__ import annotations

import hashlib
import re
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile

from PIL import Image, ImageChops

from .image_tasks import background_alpha
from .render_integrity import WHITE, _file_record, _images, verified_png


def _palette_region(image, key):
    """Describe a single, fully transparent near-white rectangle, if proven."""
    if type(key) is not int or not 0 <= key < 256:
        return None
    palette = image.getpalette()
    if not palette or len(palette) < 3 * (key + 1):
        return None
    color = palette[3 * key:3 * (key + 1)]
    if min(color) < 250:
        return None
    # The same white RGB can also occur in the plot or legend. Use the actual
    # transparent palette index and prove the bounds have no opaque holes.
    mask = [0] * 256
    mask[key] = 255
    with image.point(mask, mode="L") as region:
        box = region.getbbox()
        if not box or region.histogram()[255] != (box[2] - box[0]) * (box[3] - box[1]):
            return None
    return {"box": list(box), "rgb": color}


def record_rgb_sources(root, originals, *, keep_frames, white, encoded, check):
    """Identify reversible single-background files and their original digests.

    CAE's near-white tRNS key can be removed without changing any samples.
    A composited palette region needs a separate record so older hosts
    cannot treat it as a simple RGB copy.
    """
    sources, regions = {}, {}
    for name in sorted(originals):
        if not keep_frames and name.startswith("frames/"):
            continue
        check()
        with (root / name).open("rb") as stream, Image.open(stream, formats=["PNG"]) as image:
            key = image.info.get("transparency")
            region = None
            if image.mode == "P":
                region = _palette_region(image, key)
                if region is None:
                    continue
            elif image.mode == "RGB":
                stream.seek(24)
                if stream.read(2) != b"\x08\x02":
                    continue
                if key is not None and (not isinstance(key, tuple) or min(key) < 250):
                    continue
            else:
                continue
            digest = encoded.get(name) if encoded else None
            if digest is None:
                stream.seek(0)
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
        retained = name if white else name.replace("/", "_transparent/", 1)
        if region:
            regions[retained] = {**region, "sha256": digest}
        else:
            sources[retained] = digest
    return sources, regions


def _restore_region(rgb, region, white):
    box, color = region["box"], region["rgb"]
    if (len(box) != 4 or len(color) != 3 or any(type(v) is not int for v in (*box, *color))
            or not (0 <= box[0] < box[2] <= rgb.width and 0 <= box[1] < box[3] <= rgb.height)
            or min(color) < 250 or max(color) > 255 or not re.fullmatch("[0-9a-f]{64}", region["sha256"])):
        raise ValueError("调色板底色记录无效")
    pure_white = (255, 255, 255)
    expected, replacement = (color, pure_white) if white else (pure_white, color)
    with rgb.crop(box) as area:
        if area.getextrema() != tuple((v, v) for v in expected):
            raise ValueError("调色板区域的颜色与原始记录不符")
    rgb.paste(tuple(replacement), tuple(box))


def convert_background(source: Path, record: dict, target: Path, *, white: bool, check, region=None):
    """Rebuild the missing variant in private staging, checking all channels."""
    raw = source.read_bytes()
    if record != {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}:
        raise ValueError("转换底色前原图已更改")
    with verified_png(raw, source.name) as original, original.convert("RGB") as rgb:
        check()
        if region is not None:
            # Both colours are >= 250 on every channel. Substituting the
            # recorded rectangle preserves the transparent mask in either direction.
            _restore_region(rgb, region, white)
        with background_alpha(rgb) as alpha:
            if white:
                # The transparent version still stores RGB under the mask.
                if original.mode != "RGBA" or ImageChops.difference(
                    original.getchannel("A"), alpha
                ).getbbox():
                    raise ValueError("透明图与原始底色规则不符")
            else:
                if original.mode != "RGB" or "transparency" in original.info:
                    raise ValueError("白底图仍含透明信息")
                rgb.putalpha(alpha)
        rgb.info.clear()
        rgb.save(target, "PNG")
        check()
        result = target.read_bytes()
        with verified_png(result, target.name, expected_size=rgb.size) as actual:
            if actual.mode != rgb.mode or ImageChops.difference(actual, rgb).getbbox(alpha_only=False):
                raise ValueError("底色转换像素校验失败")
    return {"bytes": len(result), "sha256": hashlib.sha256(result).hexdigest()}


def _opaque_bytes(raw: bytes, name: str) -> bytes | None:
    with Image.open(BytesIO(raw), formats=["PNG"]) as image:
        key = image.info.get("transparency")
        # CAE exports RGB with a near-white tRNS key. Drop just that chunk,
        # preserving every RGB sample, the compressed pixels and the legend.
        if (
            image.mode == "RGB"
            and raw[24] == 8
            and isinstance(key, tuple)
            and min(key) >= 250
        ):
            image.verify()
            pos = 8
            while pos + 12 <= len(raw):
                end = pos + 12 + int.from_bytes(raw[pos : pos + 4], "big")
                kind = raw[pos + 4 : pos + 8]
                if kind == b"IDAT":
                    break
                if kind == b"tRNS" and end == pos + 18:
                    return raw[:pos] + raw[end:]
                pos = end

    # Other renderers can supply a real alpha channel or palette.
    with (
        verified_png(raw, name) as image,
        image.convert("RGBA") as rgba,
        rgba.getchannel("A") as alpha,
    ):
        if alpha.getextrema() == (255, 255):
            return None
        with Image.new("RGB", image.size, "white") as white, BytesIO() as stream:
            white.paste(rgba, mask=alpha)
            white.save(stream, "PNG", compress_level=1)
            return stream.getvalue()


def white_bytes(raw: bytes, name: str) -> bytes | None:
    """Prepare the same white copy from verified GIF input or from disk."""
    fixed = _opaque_bytes(raw, name)
    if fixed is not None:
        with Image.open(BytesIO(fixed), formats=["PNG"]) as result:
            if result.mode != "RGB" or "transparency" in result.info:
                raise ValueError(f"白底图仍带有透明信息 {name}")
            result.verify()
    return fixed


def _finish(path: Path, record: dict, check) -> dict | None:
    with path.open("rb") as stream, Image.open(stream, formats=["PNG"]) as header:
        if "transparency" not in header.info and "A" not in header.getbands():
            return None
        stream.seek(0)
        raw = stream.read()
    if (
        len(raw) != record["bytes"]
        or hashlib.sha256(raw).hexdigest() != record["sha256"]
    ):
        raise ValueError(f"白底处理前图像已更改 {path.name}")
    fixed = white_bytes(raw, path.name)
    if fixed is None:
        return None
    check()
    with NamedTemporaryFile(dir=path.parent, delete_on_close=False) as stream:
        stream.write(fixed)
        stream.close()
        temp = Path(stream.name)
        updated = _file_record(temp, decode=False)
        if updated["sha256"] != hashlib.sha256(fixed).hexdigest():
            raise ValueError(f"白底图写入校验失败 {path.name}")
        check()
        temp.replace(path)
        return updated


def _use_prepared(path, name, record, preparation, check):
    source, expected = preparation.white_frames[name]
    staged = preparation.stage / name
    if staged.resolve(strict=True) != staged:
        raise ValueError(f"白底图暂存路径不允许链接 {name}")
    if record["sha256"] != source or _file_record(path, decode=False) != record:
        raise ValueError(f"白底处理前图像已更改 {name}")
    fixed = _file_record(staged, decode=False)
    if fixed["sha256"] != expected:
        raise ValueError(f"提前处理后白底图已更改 {name}")
    check()
    staged.replace(path)
    return fixed


def finish_white_pngs(root: Path, manifest: dict, check, *, preparation=None) -> None:
    """Use only actual new output paths. Never follow a cached manifest path."""
    if not manifest["export_white_background_png"]:
        return
    records = manifest["files"]
    originals = manifest.get("white_png_sources", {})
    for name, path in _images(root, WHITE, check).items():
        check()
        record = records[name]
        if preparation and name in preparation.white_frames:
            fixed = _use_prepared(path, name, record, preparation, check)
        else:
            fixed = _finish(path, record, check)
        if fixed:
            originals[name] = record["sha256"]
            records[name] = fixed
    if originals:
        manifest["white_png_sources"] = originals
        manifest["original_pngs_preserved"] = False
