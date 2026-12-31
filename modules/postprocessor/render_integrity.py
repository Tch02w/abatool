"""Match group renders to their requested fields and timeline before publication."""

from __future__ import annotations

import csv
import hashlib
import json
import math
from collections import Counter
from collections.abc import Callable, Iterable
from contextlib import ExitStack, contextmanager
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageSequence

from .image_tasks import no_check

MANIFEST = "render_postprocess_manifest.json"
MANUAL_VIEW_BASIS = "timeline_v1"
WHITE = ("frames", "contours")
TRANSPARENT = ("frames_transparent", "contours_transparent")

# Keep these roles aligned with render_group_contours_core.py. The worker runs
# inside CAE, so importing its module to get the list would also open an ODB.
FIELD_SETS = {
    "PILE_U_MAG": "pile_display_set",
    "PILE_CON_S_MISES": "pile_concrete_set",
    "PILE_STEEL_S_MISES": "pile_steel_set",
    "PILE_CON_DAMAGET": "pile_concrete_set",
    "PILE_CON_DAMAGEC": "pile_concrete_set",
    "SOIL_PEEQ_XZ": "soil_set",
    "SOIL_PEMAG_XZ": "soil_set",
    "SOIL_S33_XZ": "soil_set",
    "SOIL_S_MISES_XZ": "soil_set",
    "REBAR_LONG_S_MISES_UNDEFORMED": None,
    "REBAR_LONG_S11_UNDEFORMED": None,
}


# Only these five views precede every soil cut in the CAE worker. Do not
# infer eligibility for future fields from a name or the display set alone.
UNCUT_PILE_FIELDS = frozenset({
    "PILE_U_MAG", "PILE_CON_S_MISES", "PILE_STEEL_S_MISES",
    "PILE_CON_DAMAGET", "PILE_CON_DAMAGEC",
})


def pile_comparison(previous, current):
    """Project only the cut position, never mutate the worker request or cache key."""
    key = "soil_section_coordinate"
    for job in (previous, current):
        value = job["settings"].get(key)
        if type(value) not in (int, float) or not math.isfinite(value):
            return previous
    settings = {**previous["settings"], key: current["settings"][key]}
    return dict(previous, settings=settings)


def animation_paths(timeline, field, skipped):
    """Keep the CAE sequence number even when earlier frames lack this field."""
    for n, row in enumerate(timeline):
        if int(row["SequenceIndex"]) not in skipped:
            yield f"frames/{field}/{n:04d}_{row['StepName']}_F{int(row['FrameIndex']):04d}.png"


def _expected_pngs(root: Path, config: dict) -> set[str]:
    metadata = json.loads((root / "metadata.json").read_text(encoding="utf-8"))
    receipt = metadata["group_render_receipt"]
    if receipt["request_id"] != config["render_request_id"] or receipt["status"] != "succeeded":
        raise ValueError("云图渲染回执与本次请求不一致")
    if metadata.get("manual_view_basis") != config.get("manual_view_basis"):
        raise ValueError("手动选帧的取景方式与请求不一致")
    absent = metadata["unavailable_fields"]
    if "unavailable_fields" in config and config["unavailable_fields"] != absent:
        raise ValueError("云图缺失场记录与预扫描不一致")
    plan = image_plan(config, absent)
    applied = metadata["applied_legend_ranges"]
    for kind in ("animation", "static"):
        if {field for role, field in plan if role == kind} != set(applied[kind]):
            raise ValueError("云图实际渲染场量与请求不一致")
    return {name for files in plan.values() for name in files}


def _enabled_fields(config, absent):
    for field, role in FIELD_SETS.items():
        enabled = config.get(role) if role else config.get("reinforcement_mode", "required") != "none"
        if enabled:
            yield field, {int(i) for missing in absent.get(field, {}).values() for i in missing}


def animation_frame_totals(config, frame_count):
    """Mirror CAE's full timeline without reopening the ODB or allocating image paths."""
    selection = config.get("output_selection")
    return {
        field: frame_count - len(skipped)
        for field, skipped in _enabled_fields(config, config["unavailable_fields"])
        if (not selection or field in selection["animationFields"]) and len(skipped) < frame_count
    }


def image_plan(config, absent):
    """Map each still or animation to its actual CAE outputs, including gaps."""
    data = Path(config["source_output_dir"]) / "data"
    with (data / "timeline_alignment.csv").open(encoding="utf-8-sig", newline="") as stream:
        timeline = list(csv.DictReader(stream))
    indices = [int(row["SequenceIndex"]) for row in timeline]
    requested = set(map(int, config.get("selected_sequence_indices", indices)))
    if not requested or not requested.issubset(indices) or len(set(indices)) != len(indices):
        raise ValueError("渲染时间轴重复或缺少所选帧")
    # The static image uses the last *selected* frame, not the last available
    # frame for that field. Animations retain the complete canonical timeline.
    selected = [i for i in indices if i in requested]
    selected_file = data / "selected_timeline_alignment.csv"
    if selected_file.is_file():
        with selected_file.open(encoding="utf-8-sig", newline="") as stream:
            if list(csv.DictReader(stream)) != [row for row, i in zip(timeline, indices) if i in requested]:
                raise ValueError("静态云图选帧与请求不一致")
    result = {}
    selection = config.get("output_selection")
    for field, skipped in _enabled_fields(config, absent):
        if not selection or field in selection["animationFields"]:
            frames = list(animation_paths(timeline, field, skipped))
            if frames:
                result["animation", field] = frames
        if selected[-1] not in skipped and (not selection or field in selection["staticFields"]):
            result["static", field] = [f"contours/{field}_LAST.png"]
    return result


def _images(root: Path, folders: tuple[str, ...], check_cancelled=no_check) -> dict[str, Path]:
    files = {}
    for name in folders:
        folder = root / name
        if folder.is_symlink() or folder.is_junction():
            raise ValueError(f"图像目录不允许链接 {name}")
        if not folder.exists():
            continue
        if not folder.is_dir():
            raise ValueError(f"图像目录无效 {name}")
        suffix = ".gif" if name == "animations" else ".png"
        for path in folder.rglob("*"):
            check_cancelled()
            if path.is_symlink() or path.is_junction():
                raise ValueError(f"图像路径不允许链接 {path.name}")
            if path.suffix.lower() == suffix and path.is_file():
                files[path.relative_to(root).as_posix()] = path
    return files


def _check_paths(actual: set[str], expected: set[str]) -> None:
    if actual != expected:
        if missing := expected - actual:
            raise ValueError(f"缺少渲染输出 {min(missing)}")
        raise ValueError(f"多余或重复的渲染输出 {min(actual - expected)}")


def source_pngs(
    root: Path, config: dict | None, *, discard_white: bool,
    check_cancelled: Callable[[], None] = no_check,
    encoded_sources: dict[str, str] | None = None,
) -> set[str]:
    images = _images(root, (*WHITE, *TRANSPARENT, "animations"), check_cancelled)
    names = {name for name in images if name.partition("/")[0] in WHITE}
    if not names:
        raise ValueError("未生成任何云图或动画帧 PNG，无法确认渲染完成")
    if config is not None:
        try:
            _check_paths(names, _expected_pngs(root, config))
        except (KeyError, AttributeError, TypeError) as exc:
            raise ValueError("渲染回执或帧记录格式无效") from exc
    if encoded_sources:
        _check_paths({name for name in names if name.startswith("frames/")}, set(encoded_sources))
    if discard_white or encoded_sources:
        # Transparency conversion can silently repair a truncated PNG trailer.
        # Validate the worker files before conversion when we cannot do it later.
        for name in names:
            check_cancelled()
            _checked_original(name, images[name], encoded_sources)
    return names


_DIGEST_BAND_BYTES = 256 << 10


def _rgba_bytes(image: Image.Image) -> bytes:
    if image.mode == "RGBA":
        return image.tobytes()
    with image.convert("RGBA") as rgba:
        return rgba.tobytes()


def frame_digest(image: Image.Image) -> bytes:
    """Hash the complete row-major RGBA stream, including transparent pixels."""
    # Fixed-height crops copy several MiB per pass for 4K exports. Keep each
    # pass small while feeding the same byte sequence as older GIF receipts.
    rows = max(1, min(256, _DIGEST_BAND_BYTES // (4 * max(image.width, 1))))
    if image.height <= rows:
        return hashlib.sha256(_rgba_bytes(image)).digest()
    digest = hashlib.sha256()
    for y in range(0, image.height, rows):
        with image.crop((0, y, image.width, min(y + rows, image.height))) as band:
            digest.update(_rgba_bytes(band))
    return digest.digest()


def check_gif(
    path: Path, expected: Iterable[tuple[int, bytes]], size: tuple[int, int], *,
    check_cancelled: Callable[[], None] = no_check,
) -> None:
    """Wait for each complete run before advancing the same decoder, including disposal."""
    try:
        with path.open("rb") as stream, ExitStack() as stack:
            frames = None
            for count, (delay, digest) in enumerate(expected, 1):
                check_cancelled()
                if frames is None:
                    animation = stack.enter_context(Image.open(stream, formats=["GIF"]))
                    frames = iter(ImageSequence.Iterator(animation))
                frame = next(frames, None)
                if frame is None:
                    raise ValueError(f"GIF 帧数不足，缺少第 {count} 帧")
                frame.load()
                if frame.size != size:
                    raise ValueError("GIF 帧尺寸不一致")
                if frame.info.get("duration") != delay or frame_digest(frame) != digest:
                    raise ValueError(f"GIF 第 {count} 帧内容、顺序或时长与编码序列不一致")
            if frames is None or next(frames, None) is not None:
                raise ValueError("GIF 帧数多于编码序列")
            stream.seek(-1, 2)
            if stream.read(1) != b";":
                raise ValueError("GIF 文件未完整写入")
    except (OSError, EOFError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError(f"GIF 无法完整解码 {path.name}") from exc


@contextmanager
def verified_png(raw: bytes, name: str, *, expected_size=None):
    """Check CRCs, the terminal chunk and pixels on the exact bytes we hash."""
    if not raw.endswith(b"\x00\x00\x00\x00IEND\xaeB\x60\x82"):
        raise ValueError(f"PNG 空白或被截断 {name}")
    with ExitStack() as stack:
        try:
            with Image.open(BytesIO(raw), formats=["PNG"]) as probe:
                if expected_size is not None and probe.size != expected_size:
                    raise ValueError(f"PNG 尺寸与请求不符 {name}")
                probe.verify()
            image = stack.enter_context(Image.open(BytesIO(raw), formats=["PNG"]))
            image.load()
        except (OSError, SyntaxError, EOFError, Image.DecompressionBombError) as exc:
            raise ValueError(f"PNG 无法完整解码 {name}") from exc
        yield image


def _checked_original(name, path, encoded_sources):
    # Completed encoders already decoded their PNGs. Recheck the exact bytes,
    # including when a full export preserves the original frames.
    expected = encoded_sources.get(name) if encoded_sources else None
    record = _file_record(path, decode=expected is None)
    if expected is not None and record["sha256"] != expected:
        if not name.startswith("frames/"):
            raise ValueError(f"提前校验后图像已更改 {name}")
        raise ValueError(f"GIF 编码后源帧已更改 {name}")
    return record


def _file_record(path: Path, *, decode: bool) -> dict:
    if decode and path.suffix.lower() == ".png":
        raw = path.read_bytes()
        with verified_png(raw, path.name):
            return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    with path.open("rb") as stream:
        return {"bytes": path.stat().st_size, "sha256": hashlib.file_digest(stream, "sha256").hexdigest()}


def render_files(
    root: Path, originals: set[str], manifest: dict, *,
    check_cancelled: Callable[[], None] = no_check,
    encoded_sources: dict[str, str] | None = None,
) -> dict[str, dict]:
    frames = Counter(Path(name).parent.name for name in originals if name.startswith("frames/"))
    if frames != manifest["animations"]:
        raise ValueError("GIF 场量或源帧数与请求不一致")
    if manifest.get("outputSelection"):
        originals = {name for name in originals if name.startswith("contours/")}
    expected = set(originals) if manifest["export_white_background_png"] else set()
    if manifest["export_transparent_background_png"]:
        expected.update(name.replace("/", "_transparent/", 1) for name in originals)
    expected.update(f"animations/{field}.gif" for field in manifest["animations"])
    files = _images(root, (*WHITE, *TRANSPARENT, "animations"), check_cancelled)
    _check_paths(set(files), expected)
    records = {}
    for name, path in sorted(files.items()):
        check_cancelled()
        records[name] = _checked_original(name, path, encoded_sources)
    return records


def render_image_paths(root: Path, *, check_cancelled=no_check) -> dict[str, Path]:
    return _images(root, (*WHITE, *TRANSPARENT, "animations"), check_cancelled)


def verify_render_manifest(
    root: Path, *, expected_digest: str | None = None, selection=None, check_cancelled=no_check,
) -> None:
    """Revalidate exact contents, without following paths supplied by the receipt."""
    path = root / MANIFEST
    if path.is_symlink():
        raise ValueError("渲染清单不能是链接")
    payload = path.read_bytes()
    if expected_digest is not None and hashlib.sha256(payload).hexdigest() != expected_digest:
        raise ValueError("渲染清单与原组发布记录不一致")
    verify_render_files(root, json.loads(payload), selection=selection, check_cancelled=check_cancelled)


def verify_render_files(root: Path, manifest: dict, *, selection=None, check_cancelled=no_check) -> None:
    """Check the enumerated files against an already loaded or staged inventory."""
    records = manifest.get("files") if isinstance(manifest, dict) else None
    if selection and not selection["staticFields"] and not selection["animationFields"]:
        if (not selection["data"] or records != {} or manifest.get("dataOnly") is not True
                or manifest.get("outputSelection") != selection or _images(root, (*WHITE, *TRANSPARENT, "animations"))):
            raise ValueError("纯数据回执与原始请求不符")
        return
    if selection and manifest.get("outputSelection") != selection:
        raise ValueError("渲染清单与原始变量选择不符")
    if not isinstance(records, dict) or not records:
        raise ValueError("渲染清单缺少逐文件校验信息，请人工复核")
    files = render_image_paths(root, check_cancelled=check_cancelled)
    _check_paths(set(files), set(records))
    for name, image in files.items():
        check_cancelled()
        if records[name] != _file_record(image, decode=False):
            raise ValueError(f"云图或动画内容与发布时不一致 {name}")
