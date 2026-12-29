from __future__ import annotations

import csv
import json
import math
import re
import shutil
from collections import defaultdict
from collections.abc import Callable, Iterable
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import BinaryIO

from PIL import GifImagePlugin, Image, ImageChops

from .config import save_json
from .file_attributes import hide_internal_result_json_files
from .gif_playback import Playback, timing
from .image_tasks import image_worker_limit, map_images, no_check, transparent_png
from .render_integrity import (
    MANIFEST,
    _file_record,
    check_gif,
    frame_digest,
    render_files,
    source_pngs,
)


def _file_plot(figsize):
    """Export without GUI managers or changing the caller's Matplotlib backend."""
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    figure = Figure(figsize=figsize, constrained_layout=True)
    FigureCanvasAgg(figure)
    return figure, figure.subplots()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream: return list(csv.DictReader(stream))


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows: return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)


def normalize_white_backgrounds(output_dir: Path) -> int:
    """Make Abaqus near-white (254) pixels strict RGB white without touching #F2F2F2."""
    import numpy as np

    paths = []
    for folder_name in ("frames", "contours"):
        root = output_dir / folder_name
        if root.exists(): paths.extend(root.rglob("*.png"))
    for path in paths:
        with Image.open(path) as source: array = np.asarray(source.convert("RGB")).copy()
        array[np.all(array >= 250, axis=2)] = 255
        Image.fromarray(array, "RGB").save(path)
    return len(paths)


def build_transparent_backgrounds(
    output_dir: Path, *, include_frames: bool = True, workers: int = 1,
    check_cancelled: Callable[[], None] = no_check,
    preparation=None,
) -> int:
    """Create transparent PNG copies while preserving every Abaqus source PNG."""
    def convert(pair):
        check_cancelled()
        source, target = pair
        key = target.relative_to(output_dir).as_posix()
        if preparation and key in preparation.hashes:
            staged = preparation.stage / key
            if staged.resolve(strict=True) != staged:
                raise ValueError(f"透明图暂存路径不允许链接 {key}")
            target.parent.mkdir(parents=True, exist_ok=True)
            staged.replace(target)
        else:
            transparent_png(source, target)
        return 1

    count = 0
    for name in (("frames", "contours") if include_frames else ("contours",)):
        source = output_dir / name
        target = output_dir / f"{name}_transparent"
        pairs = ((path, target / path.relative_to(source)) for path in source.rglob("*.png"))
        count += sum(map_images(workers, convert, pairs))
    return count


def remove_render_png_directories(
    output_dir: Path, folder_names: tuple[str, ...]
) -> int:
    """Remove selected generated PNG trees after dependent assets are built."""

    removed = 0
    for folder_name in folder_names:
        target = output_dir / folder_name
        if not target.is_dir():
            continue
        removed += sum(1 for path in target.rglob("*.png") if path.is_file())
        shutil.rmtree(target)
    return removed


def count_render_pngs(output_dir: Path, folder_names: tuple[str, ...]) -> int:
    return sum(
        1
        for folder_name in folder_names
        for path in (output_dir / folder_name).rglob("*.png")
        if path.is_file()
    )


def _elapsed_ms(start):
    return round((perf_counter() - start) * 1000)


def _same_gif_frame(previous: Image.Image, current: Image.Image) -> bool:
    if (
        previous.getpalette() == current.getpalette()
        and previous.info.get("transparency") == current.info.get("transparency")
    ):
        return ImageChops.difference(previous, current).getbbox() is None
    with previous.convert("RGBA") as left, current.convert("RGBA") as right:
        return ImageChops.difference(left, right).getbbox(alpha_only=False) is None


def _write_gif_run(stream: BinaryIO, frame: Image.Image, delay_ms: int) -> int:
    first = stream.tell() == 0
    transparency = frame.info.get("transparency")
    if first:
        # PNG transparency can give the in-memory palette four channels. The
        # GIF colour table stores RGB triples and its transparency index separately.
        frame.info.pop("transparency", None)
        frame.putpalette(frame.getpalette("RGB"))
        header, _ = GifImagePlugin.getheader(frame, info={"loop": 0, "optimize": False})
        stream.writelines(header)
    offset = stream.tell()
    stream.writelines(GifImagePlugin.getdata(
        frame, duration=delay_ms, disposal=2, include_color_table=not first,
        transparency=transparency,
    ))
    return offset


def _write_gif(
    stream: BinaryIO, paths: Iterable[Path], delays: Iterable[int],
    check_cancelled: Callable[[], None] = no_check,
    *, open_frame=Image.open,
) -> tuple[list[tuple[int, bytes]], tuple[int, int], list]:
    pending = None
    pending_ms = 0
    count = 0
    runs = []
    layout = []

    def flush():
        digest = frame_digest(pending)
        runs.append((pending_ms, digest))
        offset = _write_gif_run(stream, pending, pending_ms)
        layout.append([offset, count, digest.hex()])

    try:
        for path, delay in zip(paths, delays, strict=True):
            check_cancelled()
            with open_frame(path) as source, source.convert("P", palette=Image.Palette.ADAPTIVE) as frame:
                if pending is not None:
                    if pending.size != frame.size:
                        raise ValueError(f"GIF 源帧尺寸不一致：{path.name} 为 {frame.size}，预期 {pending.size}")
                    # A GIF delay fits in 16 bits, even for an uninterrupted still image.
                    if pending_ms + delay <= 655350 and _same_gif_frame(pending, frame):
                        pending_ms += delay
                        count += 1
                        continue
                    flush()
                    pending.close()
                pending = frame.copy()
                pending_ms = delay
                count = 1
        if pending is None:
            raise ValueError("GIF 缺少源帧")
        flush()
        stream.write(b";")
        return runs, pending.size, layout
    finally:
        if pending is not None:
            pending.close()


def _animation_frame_order(path: Path) -> tuple[int, int, str]:
    # Abaqus uses a minimum of four digits for its sequence index.
    sequence = path.stem.partition("_")[0]
    if sequence.isascii() and sequence.isdigit():
        return 0, int(sequence), path.name
    return 1, 0, path.name


def build_gifs(
    output_dir: Path, fps: int = 5, *, duration_seconds: float | None = None,
    layouts: dict | None = None, costs: dict | None = None, workers: int = 1,
    check_cancelled: Callable[[], None] = no_check,
    log: Callable[[str], None] | None = None,
    prepared=None,
) -> dict[str, int]:
    frame_root = output_dir / "frames"
    animation_dir = output_dir / "animations"
    animation_dir.mkdir(parents=True, exist_ok=True)
    if not frame_root.exists():
        return {}

    def encode(folder: Path):
        check_cancelled()
        paths = sorted(folder.glob("*.png"), key=_animation_frame_order)
        count = len(paths)
        if not count:
            return None
        sequences = [index for kind, index, _ in map(_animation_frame_order, paths) if kind == 0]
        if len(set(sequences)) != len(sequences):
            raise ValueError(f"{folder.name} 动画存在重复帧序号")
        try:
            delays = Playback(count, fps, duration_seconds).delays()
        except ValueError as error:
            raise ValueError(f"{folder.name}：{error}") from error
        path = stage / f"{folder.name}.gif"
        start = perf_counter()
        if prepared is not None:
            ready = prepared.fields[folder.name]
            if ready.playback != Playback(count, fps, duration_seconds):
                raise ValueError(f"{folder.name} 动画帧数或播放参数已更改")
            ready.path.replace(path)
            runs, size, layout = ready.runs, ready.size, ready.layout
            encoded = ready.encode_ms
        else:
            with path.open("xb") as stream:
                runs, size, layout = _write_gif(stream, paths, delays, check_cancelled)
            encoded = _elapsed_ms(start)
        check_cancelled()
        start = perf_counter()
        preparation = prepared.preparation if prepared else None
        if preparation and folder.name in preparation.gif_ms:
            if _file_record(path, decode=False)["sha256"] != preparation.hashes[f"animations/{path.name}"]:
                raise ValueError(f"提前校验后 GIF 已更改 {folder.name}")
            verified = preparation.gif_ms[folder.name] + _elapsed_ms(start)
        else:
            check_gif(path, runs, size, check_cancelled=check_cancelled)
            verified = _elapsed_ms(start)
        return folder.name, count, {"size": list(size), "runs": layout}, encoded, verified

    folders = sorted(path for path in frame_root.iterdir() if path.is_dir())
    counts = {}
    # Each field streams in timeline order. Only the coordinator updates the
    # receipt and publishes files after every encoder has passed verification.
    with TemporaryDirectory(dir=animation_dir, prefix=".encoding-") as tmp:
        stage = Path(tmp)
        for result in map_images(min(workers, len(folders)), encode, folders):
            if result is None:
                continue
            field, count, layout, encoded, verified = result
            counts[field] = count
            if layouts is not None:
                layouts[field] = layout
            if costs is not None:
                costs["gifEncode"] += encoded
                costs["gifVerify"] += verified
            if log:
                from .result_catalog import VARIABLE_LABELS

                label = f"{VARIABLE_LABELS[field]}（{field}）" if field in VARIABLE_LABELS else field
                log(f"GIF 校验通过 · {label} · {count} 个源帧")
        check_cancelled()
        for field in counts:
            path = stage / f"{field}.gif"
            path.replace(animation_dir / path.name)
    return counts


def interpolate_components(points: list[tuple[float, float, float, float]], elevation: float,
                           z_min: float, z_max: float) -> tuple[float, float, float, str]:
    if elevation < z_min or elevation > z_max: return 0.0, 0.0, 0.0, "outside_rebar_extent_zero"
    if elevation <= points[0][0]: return points[0][1], points[0][2], points[0][3], "end_element_constant"
    if elevation >= points[-1][0]: return points[-1][1], points[-1][2], points[-1][3], "end_element_constant"
    for left, right in zip(points, points[1:]):
        if left[0] <= elevation <= right[0]:
            ratio = (elevation-left[0])/(right[0]-left[0])
            values = tuple(left[i] + ratio*(right[i]-left[i]) for i in range(1, 4))
            return values[0], values[1], values[2], "linear_between_element_centroids"
    raise RuntimeError("Interpolation interval not found")


def build_pile_force_moment(output_dir: Path) -> tuple[Path | None, Path | None]:
    axial_path = output_dir / "freebody" / "pile_total_axial_force_time_aligned.csv"
    rebar_path = output_dir / "rebar" / "rebar_element_stress_force_timehistory.csv"
    metadata_path = output_dir / "rebar" / "rebar_metadata.json"
    if not axial_path.exists() or not rebar_path.exists() or not metadata_path.exists(): return None, None
    axial_rows = read_csv(axial_path)
    if not axial_rows: return None, None
    target_sequences = {int(float(row["SequenceIndex"])) for row in axial_rows}
    by_level: dict[int, dict[float, list[float]]] = defaultdict(dict)
    with rebar_path.open("r", encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            sequence = int(float(row["SequenceIndex"]))
            if sequence not in target_sequences: continue
            z = round(float(row["CentroidZ_mm"]), 8); x = float(row["CentroidX_mm"]); y = float(row["CentroidY_mm"])
            force = float(row["ElementAxialForce_CompressionPositive_N"])
            current = by_level[sequence].setdefault(z, [0.0, 0.0, 0.0])
            current[0] += force; current[1] += y*force; current[2] += -x*force
    metadata = json.loads(metadata_path.read_text(encoding="utf-8")); z_min, z_max = map(float, metadata["rebar_z_extent_mm"])
    points_by_sequence = {sequence: [(z, values[0], values[1], values[2]) for z, values in sorted(levels.items())]
                          for sequence, levels in by_level.items()}
    combined = []
    for source in axial_rows:
        row = dict(source); sequence = int(float(row["SequenceIndex"])); elevation = float(row["Elevation_mm"])
        force, rebar_mx, rebar_my, rule = interpolate_components(points_by_sequence[sequence], elevation, z_min, z_max)
        concrete_mx = float(row["Mx_Nmm"]); concrete_my = float(row["My_Nmm"])
        total_mx, total_my = concrete_mx+rebar_mx, concrete_my+rebar_my
        row.update({"RebarAxial_Check_CompressionPositive_N": force,
            "ConcreteBendingMoment_Mx_Nmm": concrete_mx, "ConcreteBendingMoment_My_Nmm": concrete_my,
            "RebarBendingMoment_Interpolated_Mx_Nmm": rebar_mx,
            "RebarBendingMoment_Interpolated_My_Nmm": rebar_my,
            "PileTotalBendingMoment_Mx_Nmm": total_mx, "PileTotalBendingMoment_My_Nmm": total_my,
            "PileTotalBendingMoment_Resultant_Nmm": math.hypot(total_mx, total_my),
            "BendingMomentInterpolationRule": rule})
        combined.append(row)
    target = output_dir / "freebody" / "pile_total_force_moment_time_aligned.csv"; write_csv(target, combined)

    maxima = []
    groups: dict[int, list[dict]] = defaultdict(list)
    for row in combined: groups[int(float(row["SequenceIndex"]))].append(row)
    for sequence, rows in sorted(groups.items()):
        my_row = max(rows, key=lambda item: abs(float(item["PileTotalBendingMoment_My_Nmm"])))
        resultant_row = max(rows, key=lambda item: float(item["PileTotalBendingMoment_Resultant_Nmm"]))
        base_keys = ("SequenceIndex", "StepIndex", "StepName", "FrameIndex", "IncrementNumber", "StepTime", "TotalTime", "Status")
        summary = {key: my_row[key] for key in base_keys if key in my_row}
        summary.update({"MaxAbsPileTotalMy_Nmm": abs(float(my_row["PileTotalBendingMoment_My_Nmm"])),
            "SignedPileTotalMyAtMaximum_Nmm": float(my_row["PileTotalBendingMoment_My_Nmm"]),
            "DepthAtMaxAbsMy_mm": float(my_row["DepthFromGround_mm"]),
            "MaxPileBendingResultant_Nmm": float(resultant_row["PileTotalBendingMoment_Resultant_Nmm"]),
            "DepthAtMaxResultant_mm": float(resultant_row["DepthFromGround_mm"])})
        maxima.append(summary)
    maxima_path = output_dir / "freebody" / "pile_bending_moment_maxima.csv"; write_csv(maxima_path, maxima)
    return target, maxima_path


def _axial_group_key(row: dict[str, str]) -> tuple[str, int]:
    status = str(row.get("Status", "")).strip().upper() or "UNSPECIFIED"
    sequence_value = row.get("SequenceIndex", "")
    sequence = int(float(sequence_value)) if str(sequence_value).strip() else 0
    return status, sequence


def _group_axial_profiles(
    rows: list[dict[str, str]],
) -> dict[tuple[str, int], list[dict[str, str]]]:
    groups: dict[tuple[str, int], list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        groups[_axial_group_key(row)].append(row)
    return groups


def _preferred_axial_group(
    groups: dict[tuple[str, int], list[dict[str, str]]],
) -> tuple[str, int]:
    """Prefer the latest LAST frame, then the latest available sequence."""

    return max(
        groups,
        key=lambda key: (key[0] == "LAST", key[1], key[0]),
    )


def _axial_rebar_method(rows: list[dict[str, str]]) -> str:
    for row in rows:
        method = str(row.get("RebarMethod", "")).strip().casefold()
        if method in ("element_cut", "legacy_interpolation", "not_applicable_unreinforced"):
            return method
    return ""


def _optional_axial_series(
    rows: list[dict[str, str]], column: str
) -> list[float] | None:
    values = []
    for row in rows:
        raw_value = row.get(column, "")
        if str(raw_value).strip() == "":
            return None
        values.append(float(raw_value) / 1000.0)
    return values


def _plot_pile_axial_profile(
    rows: list[dict[str, str]],
    target: Path,
    *,
    status: str,
    sequence: int,
) -> None:
    profile = sorted(rows, key=lambda row: float(row["DepthFromGround_mm"]))
    depth = [float(row["DepthFromGround_mm"]) / 1000.0 for row in profile]
    concrete = [
        float(row["ConcreteAxial_CompressionPositive_N"]) / 1000.0
        for row in profile
    ]
    section = _optional_axial_series(
        profile, "RebarAxial_Section_CompressionPositive_N"
    )
    legacy = _optional_axial_series(
        profile, "RebarAxial_Interpolated_CompressionPositive_N"
    )
    total = [
        float(row["PileTotalAxial_CompressionPositive_N"]) / 1000.0
        for row in profile
    ]
    method = _axial_rebar_method(profile)
    active_method = {
        "element_cut": "element-cut",
        "legacy_interpolation": "legacy interpolation",
    }.get(method, "unspecified")

    fig, ax = _file_plot((7.6, 8.0))
    ax.plot(concrete, depth, label="Concrete/pipe FreeBody")
    if section is not None:
        section_role = "active" if method == "element_cut" else "comparison"
        ax.plot(section, depth, label=f"Rebar element-cut ({section_role})")
    if legacy is not None:
        legacy_role = "active" if method == "legacy_interpolation" else "comparison"
        ax.plot(legacy, depth, label=f"Rebar legacy interpolation ({legacy_role})")
    ax.plot(
        total,
        depth,
        label=f"Pile total (active: {active_method})",
        linewidth=2.4,
    )
    ax.axhline(0, color="black", linewidth=0.8)
    ax.invert_yaxis()
    ax.grid(True, alpha=0.25)
    ax.set_xlabel("Axial force, compression positive (kN)")
    ax.set_ylabel("Depth from ground (m)")
    ax.set_title(
        f"Status {status} · Sequence {sequence} · active rebar: {active_method}"
    )
    ax.legend()
    fig.savefig(target, dpi=180)
    fig.clear()


def _axial_group_plot_path(
    plot_dir: Path, status: str, sequence: int
) -> Path:
    status_token = re.sub(r"[^A-Z0-9]+", "_", status).strip("_") or "UNSPECIFIED"
    return plot_dir / (
        f"pile_total_axial_force_depth_{status_token}_SEQ{sequence:04d}.png"
    )


def plot_pile_axial(output_dir: Path) -> Path | None:
    source = output_dir / "freebody" / "pile_total_axial_force_time_aligned.csv"
    if not source.exists():
        return None
    rows = read_csv(source)
    if not rows:
        return None

    groups = _group_axial_profiles(rows)
    preferred_key = _preferred_axial_group(groups)
    plot_dir = output_dir / "plots"
    plot_dir.mkdir(parents=True, exist_ok=True)
    canonical_target = plot_dir / "pile_total_axial_force_depth.png"
    _plot_pile_axial_profile(
        groups[preferred_key],
        canonical_target,
        status=preferred_key[0],
        sequence=preferred_key[1],
    )
    for key in sorted(groups, key=lambda item: (item[1], item[0])):
        if key == preferred_key:
            continue
        _plot_pile_axial_profile(
            groups[key],
            _axial_group_plot_path(plot_dir, *key),
            status=key[0],
            sequence=key[1],
        )
    return canonical_target


def plot_pile_bending(output_dir: Path) -> list[Path]:
    source = output_dir/"freebody"/"pile_total_force_moment_time_aligned.csv"
    if not source.exists(): return []
    groups = defaultdict(list)
    for row in read_csv(source): groups[int(float(row["SequenceIndex"]))].append(row)
    plot_dir = output_dir/"plots"; plot_dir.mkdir(parents=True, exist_ok=True); targets = []
    for sequence, rows in sorted(groups.items()):
        depth = [float(row["DepthFromGround_mm"])/1000 for row in rows]
        concrete = [float(row["ConcreteBendingMoment_My_Nmm"])/1.0e6 for row in rows]
        rebar = [float(row["RebarBendingMoment_Interpolated_My_Nmm"])/1.0e6 for row in rows]
        total = [float(row["PileTotalBendingMoment_My_Nmm"])/1.0e6 for row in rows]
        target = plot_dir/f"pile_bending_moment_My_depth_SEQ{sequence:04d}.png"
        fig, ax = _file_plot((7.6, 8.0))
        ax.plot(concrete, depth, label="Concrete/pipe My"); ax.plot(rebar, depth, label="Rebar My")
        ax.plot(total, depth, label="Pile total My", linewidth=2.4); ax.axvline(0, color="black", linewidth=0.8)
        ax.axhline(0, color="black", linewidth=0.8); ax.invert_yaxis(); ax.grid(True, alpha=0.25)
        ax.set_xlabel("Bending moment My about global 2-axis (kN·m)"); ax.set_ylabel("Depth from ground (m)")
        ax.set_title(f"Sequence {sequence}: lateral load in global 1 uses My"); ax.legend()
        fig.savefig(target, dpi=180); fig.clear(); targets.append(target)
    return targets


def _load_components(load_direction: str) -> list[int]:
    components = []
    for value in re.findall(r"[123]", str(load_direction)):
        component = int(value)
        if component not in components:
            components.append(component)
    return components or [3]


def _float_or_none(value) -> float | None:
    if value is None or str(value).strip() == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _component_history_value(
    row: dict[str, str],
    prefix: str,
    components: list[int],
    magnitude_column: str = "",
) -> float | None:
    values = [
        value
        for component in components
        if (
            value := _float_or_none(row.get(f"{prefix}{component}_N"))
        ) is not None
    ]
    if len(components) == 1 and values:
        return values[0]
    if values:
        return math.sqrt(sum(value * value for value in values))
    return _float_or_none(row.get(magnitude_column)) if magnitude_column else None


def build_load_resistance_table(output_dir: Path) -> Path | None:
    """Build an engineering-ready pile/root-key load-sharing history."""

    load_path = output_dir / "data" / "load_point_raw.csv"
    history_output_dir = output_dir / "History_Output"
    contact_path = history_output_dir / "contact_history_raw.csv"
    if not load_path.exists() or not contact_path.exists():
        return None
    load_rows = read_csv(load_path)
    contact_rows = read_csv(contact_path)
    if not load_rows or not contact_rows:
        return None

    metadata_path = output_dir / "metadata.json"
    metadata = (
        json.loads(metadata_path.read_text(encoding="utf-8"))
        if metadata_path.exists()
        else {}
    )
    config_path = output_dir / "job_config.json"
    config = (
        json.loads(config_path.read_text(encoding="utf-8"))
        if config_path.exists()
        else {}
    )
    load_direction = str(
        metadata.get("load_direction")
        or config.get("load_direction")
        or "3"
    )
    components = _load_components(load_direction)
    contact_by_sequence = {
        int(float(row["SequenceIndex"])): row
        for row in contact_rows
    }
    key_ids = sorted(
        {
            match.group(1)
            for column in contact_rows[0]
            if (
                match := re.match(
                    r"(KEY(?:_\d+)+)_CFN(?:[123]|M)_N$",
                    column,
                )
            )
        },
        key=lambda value: tuple(
            int(part) for part in value.split("_")[1:]
        ),
    )
    key_groups = sorted(
        {
            "_".join(key_id.split("_")[:-1])
            for key_id in key_ids
            if len(key_id.split("_")) > 2
        },
        key=lambda value: tuple(
            int(part) for part in value.split("_")[1:]
        ),
    )
    timeline_columns = {
        "SequenceIndex",
        "StepIndex",
        "StepName",
        "FrameIndex",
        "IncrementNumber",
        "StepTime",
        "TotalTime",
    }
    recognized_history_pattern = re.compile(
        r"(?:KEY(?:_\d+)+_CFN(?:[123]|M)_N|"
        r"PILE_(?:CFN[123M]|CFS[123M])_N)$"
    )
    passthrough_history_columns = [
        column
        for column in contact_rows[0]
        if column not in timeline_columns
        and not recognized_history_pattern.fullmatch(column)
    ]
    processed_rows = []
    for load_row in load_rows:
        sequence = int(float(load_row["SequenceIndex"]))
        contact_row = contact_by_sequence.get(sequence, {})
        displacement_components = [
            _float_or_none(load_row.get(f"U{component}_mm")) or 0.0
            for component in components
        ]
        reaction_components = [
            _float_or_none(load_row.get(f"RF{component}_N")) or 0.0
            for component in components
        ]
        if len(components) == 1:
            displacement = displacement_components[0]
            reaction_signed_kn = reaction_components[0] / 1000.0
        else:
            displacement = math.sqrt(
                sum(value * value for value in displacement_components)
            )
            reaction_signed_kn = None
        reaction_kn = math.sqrt(
            sum(value * value for value in reaction_components)
        ) / 1000.0
        row = {
            key: load_row[key]
            for key in (
                "SequenceIndex",
                "StepIndex",
                "StepName",
                "FrameIndex",
                "IncrementNumber",
                "StepTime",
                "TotalTime",
            )
            if key in load_row
        }
        row.update(
            {
                "LoadDirection": load_direction,
                "PileTopDisplacement_mm": displacement,
                "PileTopDisplacementAbs_mm": abs(displacement),
                "PileTopReactionSigned_kN": (
                    reaction_signed_kn
                    if reaction_signed_kn is not None
                    else ""
                ),
                "PileTopReaction_kN": reaction_kn,
            }
        )
        key_resistances = []
        key_signed_forces = []
        key_bearing_by_id = {}
        for key_id in key_ids:
            signed_force = _component_history_value(
                contact_row,
                f"{key_id}_CFN",
                components,
                f"{key_id}_CFNM_N",
            )
            bearing_kn = (
                abs(signed_force) / 1000.0
                if signed_force is not None
                else 0.0
            )
            signed_kn = (
                signed_force / 1000.0
                if signed_force is not None and len(components) == 1
                else ""
            )
            row[f"{key_id}_HistorySigned_kN"] = signed_kn
            row[f"{key_id}_Bearing_kN"] = bearing_kn
            key_resistances.append(bearing_kn)
            key_bearing_by_id[key_id] = bearing_kn
            if signed_force is not None:
                key_signed_forces.append(signed_force / 1000.0)

        root_key_total = sum(key_resistances)
        for key_group in key_groups:
            group_values = [
                bearing
                for key_id, bearing in key_bearing_by_id.items()
                if key_id.startswith(key_group + "_")
            ]
            row[f"{key_group}_GroupCount"] = len(group_values)
            row[f"{key_group}_GroupTotalBearing_kN"] = sum(group_values)
            row[f"{key_group}_GroupAverageBearing_kN"] = (
                sum(group_values) / len(group_values)
                if group_values
                else 0.0
            )
        shaft_signed = _component_history_value(
            contact_row,
            "PILE_CFS",
            components,
            "PILE_CFSM_N",
        )
        shaft_friction = (
            abs(shaft_signed) / 1000.0
            if shaft_signed is not None
            else 0.0
        )
        unresolved = reaction_kn - root_key_total - shaft_friction
        denominator = reaction_kn if reaction_kn > 1.0e-12 else None
        row.update(
            {
                "RootKeyCount": len(key_ids),
                "RootKeyHistorySignedSum_kN": (
                    sum(key_signed_forces)
                    if len(components) == 1
                    else ""
                ),
                "RootKeyTotalBearing_kN": root_key_total,
                "RootKeyAverageBearing_kN": (
                    root_key_total / len(key_ids)
                    if key_ids
                    else 0.0
                ),
                "PileShaftFrictionSigned_kN": (
                    shaft_signed / 1000.0
                    if shaft_signed is not None and len(components) == 1
                    else ""
                ),
                "PileShaftFriction_kN": shaft_friction,
                "UnresolvedResistance_kN": unresolved,
                "RootKeyShare_percent": (
                    100.0 * root_key_total / denominator
                    if denominator
                    else 0.0
                ),
                "PileShaftShare_percent": (
                    100.0 * shaft_friction / denominator
                    if denominator
                    else 0.0
                ),
                "UnresolvedShare_percent": (
                    100.0 * unresolved / denominator
                    if denominator
                    else 0.0
                ),
                "ContactHistoryStatus": (
                    "aligned"
                    if contact_row
                    else "missing_for_sequence"
                ),
            }
        )
        for column in passthrough_history_columns:
            row[column] = contact_row.get(column, "")
        processed_rows.append(row)

    target = history_output_dir / "load_resistance_processed.csv"
    write_csv(target, processed_rows)
    notes = {
        "result_file": target.name,
        "purpose": "桩顶荷载在根键、桩侧摩阻及尚未单独解析部分之间的初步分担结果",
        "units": {
            "displacement": "mm",
            "force": "kN",
            "share": "%",
        },
        "sign_convention": {
            "HistorySigned": "保留 Abaqus History Output 原始方向；当前竖向根键与桩侧接触通常为负值",
            "Bearing_or_Friction": "用于承载分担的正值大小，取相应历史力的绝对值或多方向合力",
            "PileTopReaction": "桩顶反力大小；PileTopReactionSigned_kN 保留单方向符号",
        },
        "formulas": {
            "RootKeyTotalBearing_kN": "各 Key*Bearing_kN 之和",
            "RootKeyAverageBearing_kN": "RootKeyTotalBearing_kN / RootKeyCount",
            "UnresolvedResistance_kN": "PileTopReaction_kN - RootKeyTotalBearing_kN - PileShaftFriction_kN",
        },
        "warning": "UnresolvedResistance_kN 是力平衡余量，可能包含桩端阻力、未提取接触分量及数值误差，不能未经核查直接等同为桩端阻力。",
        "load_direction": load_direction,
        "root_key_count": len(key_ids),
        "root_key_ids": key_ids,
        "root_key_groups": key_groups,
        "unprocessed_history_columns": passthrough_history_columns,
        "unprocessed_history_rule": "保留 Abaqus 原始 History Output 名称和值；不换算单位，不参加根键合力或分担比例计算。",
    }
    (history_output_dir / "load_resistance_notes.json").write_text(
        json.dumps(notes, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return target


def plot_load_resistance(output_dir: Path) -> Path | None:
    history_output_dir = output_dir / "History_Output"
    source = history_output_dir / "load_resistance_processed.csv"
    if not source.exists():
        return None
    rows = read_csv(source)
    if not rows:
        return None
    displacement = [
        float(row["PileTopDisplacementAbs_mm"])
        for row in rows
    ]
    history_output_dir.mkdir(parents=True, exist_ok=True)
    target = history_output_dir / "load_resistance_sharing.png"
    fig, ax = _file_plot((8.6, 6.2))
    for column, label in (
        ("PileTopReaction_kN", "Pile-top reaction"),
        ("RootKeyTotalBearing_kN", "Root-key total"),
        ("PileShaftFriction_kN", "Pile-shaft friction"),
        ("UnresolvedResistance_kN", "Unresolved / other"),
    ):
        ax.plot(
            displacement,
            [float(row[column]) for row in rows],
            label=label,
            linewidth=2.2 if column == "PileTopReaction_kN" else 1.7,
        )
    ax.axhline(0.0, color="black", linewidth=0.8)
    ax.grid(True, alpha=0.25)
    ax.set_xlabel("Pile-top displacement magnitude (mm)")
    ax.set_ylabel("Resistance (kN)")
    ax.legend()
    fig.savefig(target, dpi=180)
    fig.clear()
    return target


def _read_result_metadata(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def _selected_axial_rebar_method(output_dir: Path, rebar_metadata: dict | None = None) -> str:
    if rebar_metadata is None:
        rebar_metadata = _read_result_metadata(output_dir / "rebar/rebar_metadata.json")
    if rebar_metadata.get("reinforcement_mode") == "none":
        return "not_applicable_unreinforced"
    axial_path = output_dir / "freebody" / "pile_total_axial_force_time_aligned.csv"
    if axial_path.exists():
        rows = read_csv(axial_path)
        if rows:
            groups = _group_axial_profiles(rows)
            method = _axial_rebar_method(groups[_preferred_axial_group(groups)])
            if method:
                return method

    method = str(rebar_metadata.get("method", "")).strip().casefold()
    if method in ("element_cut", "legacy_interpolation", "not_applicable_unreinforced"):
        return method
    return ""


def _pile_axial_method_summary(method: str) -> str:
    if method == "not_applicable_unreinforced":
        return (
            "Unreinforced model: configured concrete/pipe FreeBody resultant; "
            "no T3D2 reinforcement contribution is added; compression positive"
        )
    if method == "element_cut":
        return (
            "RebarMethod=element_cut: concrete/pipe FreeBody + element-cut T3D2 "
            "section force (active); centroid interpolation retained as the legacy "
            "comparison; compression positive"
        )
    if method == "legacy_interpolation":
        return (
            "RebarMethod=legacy_interpolation: concrete/pipe FreeBody + centroid-"
            "interpolated T3D2 force (active legacy comparison mode); element-cut "
            "section force retained for comparison; compression positive"
        )
    return "RebarMethod unavailable; see recorded axial-force columns for this result"


def build_xlsx(output_dir: Path) -> Path:
    import xlsxwriter

    target = output_dir/"summary.xlsx"; workbook = xlsxwriter.Workbook(target)
    title = workbook.add_format({"bold": True, "font_color": "white", "bg_color": "#134E4A", "font_size": 16})
    header = workbook.add_format({"bold": True, "font_color": "white", "bg_color": "#0F766E", "border": 1})
    cell = workbook.add_format({"border": 1}); number = workbook.add_format({"border": 1, "num_format": "0.000000"})
    summary = workbook.add_worksheet("Summary"); summary.hide_gridlines(2); summary.merge_range("A1:F1", "Abaqus ODB postprocessing summary", title)
    summary.write_row("A3", ["Item", "Value"], header)
    metadata = _read_result_metadata(output_dir / "metadata.json")
    rebar_metadata = _read_result_metadata(output_dir / "rebar/rebar_metadata.json")
    rebar_method = _selected_axial_rebar_method(output_dir, rebar_metadata)
    mode = rebar_metadata.get("reinforcement_mode") or metadata.get("reinforcement_mode")
    if mode == "none" or rebar_method == "not_applicable_unreinforced":
        rebar_method = "not_applicable_unreinforced"
        rebar_description = "Unreinforced model; longitudinal reinforcement is not included"
        bending_description = "FreeBody Mx and My from the configured section; no longitudinal rebar moment is added"
    elif mode == "required" or rebar_method:
        material = rebar_metadata.get("longitudinal_material") or metadata.get("longitudinal_material")
        material_label = f"material filter: {material}" if material else "material filter not recorded"
        rebar_description = f"Longitudinal T3D2 ({material_label}); per-element S11 × reference area"
        bending_description = "Section Mx and My include interpolated rebar moments: Σ(yN) and Σ(−xN)"
    else:
        rebar_description = "Longitudinal reinforcement configuration not recorded"
        bending_description = "See the available Mx and My columns in the section results"
    entries = [("ODB", metadata.get("odb_path", "")), ("Timeline", "Selected SequenceIndex + StepName + FrameIndex + TotalTime"),
        ("Load sharing", "Pile-top reaction, individual root keys, root-key total/average, shaft friction, and unresolved balance; kN"),
        ("Rebar", rebar_description),
        ("Pile axial", _pile_axial_method_summary(rebar_method)),
        ("Pile bending", bending_description),
        ("Rendering", "This workbook is group-independent; contour and GIF legends are stored with each comparison-group render")]
    for index, values in enumerate(entries, 3): summary.write_row(index, 0, values, cell)
    summary.set_column("A:A", 24); summary.set_column("B:B", 90)
    sheets = [("Timeline", output_dir/"data"/"timeline_alignment.csv"),
        ("Load_Sharing", output_dir/"History_Output"/"load_resistance_processed.csv"),
        ("Contact_Raw", output_dir/"History_Output"/"contact_history_raw.csv"),
        ("Load_Raw", output_dir/"data"/"load_point_raw.csv"),
        ("Pile_Axial", output_dir/"freebody"/"pile_total_axial_force_time_aligned.csv"),
        ("Pile_Moment", output_dir/"freebody"/"pile_total_force_moment_time_aligned.csv"),
        ("Moment_Max", output_dir/"freebody"/"pile_bending_moment_maxima.csv"),
        ("Rebar_Depth", output_dir/"rebar"/"rebar_force_by_element_level_timehistory.csv"),
        ("Rebar_Cut_Diagnostics", output_dir/"freebody"/"rebar_section_diagnostics.csv")]
    for name, path in sheets:
        if not path.exists(): continue
        rows = read_csv(path)
        if not rows: continue
        sheet = workbook.add_worksheet(name[:31]); sheet.hide_gridlines(2); sheet.freeze_panes(1, 0)
        columns = list(rows[0]); sheet.write_row(0, 0, columns, header)
        for row_index, row in enumerate(rows, 1):
            for column_index, column in enumerate(columns):
                value = row[column]
                try: sheet.write_number(row_index, column_index, float(value), number)
                except ValueError: sheet.write(row_index, column_index, value, cell)
        for index, column in enumerate(columns): sheet.set_column(index, index, min(max(len(column)+2, 12), 34))
    workbook.close(); return target


def finalize_numeric_output(output_dir: Path) -> dict:
    load_resistance_csv = build_load_resistance_table(output_dir)
    moment_csv, maxima_csv = build_pile_force_moment(output_dir)
    manifest = {"pile_axial_plot": str(plot_pile_axial(output_dir) or ""),
        "load_resistance_csv": str(load_resistance_csv or ""),
        "load_resistance_plot": str(plot_load_resistance(output_dir) or ""),
        "pile_bending_plots": [str(path) for path in plot_pile_bending(output_dir)],
        "pile_force_moment_csv": str(moment_csv or ""), "pile_bending_maxima_csv": str(maxima_csv or ""),
        "xlsx": str(build_xlsx(output_dir))}
    (output_dir/"numeric_postprocess_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    hide_internal_result_json_files(output_dir)
    return manifest


def finalize_render_output(
    output_dir: Path,
    fps: int = 5,
    *,
    duration_seconds: float | None = None,
    export_white_background_png: bool = True,
    export_transparent_background_png: bool = True,
    render_config: dict | None = None,
    check_cancelled: Callable[[], None] = no_check,
    log: Callable[[str], None] | None = None,
    prepared=None,
    keep_animation_frames: bool = False,
) -> dict:
    selection = (render_config or {}).get("output_selection")
    # A partial draw for a full export uses a reduced CAE request, but still
    # owes the caller every frame PNG in the selected background formats.
    keep_frames = selection is None or keep_animation_frames
    if not keep_frames and not selection["staticFields"]:
        export_white_background_png = export_transparent_background_png = False
    elif not export_white_background_png and not export_transparent_background_png:
        raise ValueError("At least one PNG background output must be enabled")
    start = perf_counter()
    check_cancelled()
    encoded_sources = prepared.sources if prepared is not None else None
    preparation = prepared.preparation if prepared else None
    originals = source_pngs(
        output_dir, render_config, discard_white=not keep_frames or not export_white_background_png,
        check_cancelled=check_cancelled,
        encoded_sources=encoded_sources,
    )
    workers = image_worker_limit(output_dir, originals, check_cancelled)
    if log:
        log(f"正在整理 {len(originals)} 张原图 · 图像处理线程上限 {workers}")
    white_png_count = sum(keep_frames or name.startswith("contours/") for name in originals)
    transparent_png_count = (
        build_transparent_backgrounds(
            output_dir, include_frames=keep_frames, workers=workers, check_cancelled=check_cancelled,
            preparation=preparation,
        )
        if export_transparent_background_png
        else 0
    )
    if not export_transparent_background_png:
        remove_render_png_directories(
            output_dir, ("frames_transparent", "contours_transparent")
        )
    costs = {"pngPrepare": _elapsed_ms(start), "gifEncode": 0, "gifVerify": 0}
    layouts = {}
    start = perf_counter()
    animations = build_gifs(
        output_dir, fps, duration_seconds=duration_seconds, layouts=layouts, costs=costs,
        workers=workers, check_cancelled=check_cancelled, log=log,
        prepared=prepared,
    )
    costs["gifWall"] = _elapsed_ms(start)
    if prepared is not None:
        costs["gifStreamFrames"] = len(prepared.sources)
        costs["gifDrain"] = prepared.drain_ms
    if preparation:
        costs["gifCheckedAhead"] = len(preparation.gif_ms)
        costs["transparentAhead"] = (
            len(preparation.hashes) - len(preparation.gif_ms)
            if export_transparent_background_png and keep_frames else 0
        )
    check_cancelled()
    start = perf_counter()
    if not keep_frames:
        # build_gifs has decoded and verified the animation. Only discard the
        # exact worker PNGs validated against this batch's timeline.
        for name in originals:
            check_cancelled()
            if name.startswith("frames/"):
                (output_dir / name).unlink()
        for key in animations:
            folder = output_dir / "frames" / key
            if not any(folder.iterdir()):
                folder.rmdir()
        frames = output_dir / "frames"
        if frames.is_dir() and not any(frames.iterdir()):
            frames.rmdir()
    playback = timing(animations, fps, duration_seconds)
    if not export_white_background_png:
        remove_render_png_directories(output_dir, ("frames", "contours") if keep_frames else ("contours",))
    manifest = {"white_png_count": white_png_count if export_white_background_png else 0,
        "transparent_png_count": transparent_png_count,
        "original_pngs_preserved": bool(export_white_background_png),
        "export_white_background_png": bool(export_white_background_png),
        "export_transparent_background_png": bool(export_transparent_background_png),
        "animations": animations,
        "animation_timing": playback, "gif_layouts": layouts, "processing_ms": costs}
    if not keep_frames:
        manifest["outputSelection"] = selection
    manifest["files"] = render_files(
        output_dir, originals, manifest, check_cancelled=check_cancelled,
        encoded_sources=(encoded_sources | preparation.hashes) if preparation else encoded_sources,
    )
    check_cancelled()
    costs["cleanupAndInventory"] = _elapsed_ms(start)
    save_json(output_dir / MANIFEST, manifest)
    hide_internal_result_json_files(output_dir)
    return manifest


def finalize_output(
    output_dir: Path,
    fps: int = 5,
    *,
    duration_seconds: float | None = None,
    export_white_background_png: bool = True,
    export_transparent_background_png: bool = True,
) -> dict:
    manifest = {**finalize_numeric_output(output_dir), **finalize_render_output(
        output_dir,
        fps,
        duration_seconds=duration_seconds,
        export_white_background_png=export_white_background_png,
        export_transparent_background_png=export_transparent_background_png,
    )}
    (output_dir/"host_postprocess_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    hide_internal_result_json_files(output_dir)
    return manifest
