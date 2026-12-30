"""Draw independent field sets for one ODB, retaining one validated publication."""

from __future__ import annotations

import json
import math
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, nullcontext
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from uuid import uuid4

from .config import save_json, write_worker_request
from .gif_stream import PendingAnimations, stream_animation_batch, stream_animations
from .render_fields import _worker_config
from .render_integrity import image_plan, source_pngs


def can_share_model(options, members, activity):
    # Only one member can use a second CAE slot without competing with the
    # model dispatcher. Groups already run sequentially.
    if len(members) != 1 or not options.parallel_field_rendering:
        return False
    limit = activity.snapshot()["limit"] if activity else options.parallel_workers
    return limit >= 2


_MIN_FRAMES = 12
_PREVIOUS_LEFT = {"PILE_CON_S_MISES", "PILE_STEEL_S_MISES", "SOIL_PEEQ_XZ", "SOIL_PEMAG_XZ"}


def _partition(plan):
    """Balance the selected animations without splitting any field across workers."""
    frames = {field: len(plan.get(("animation", field), ())) for _, field in plan}
    total = sum(frames.values())
    pile = {field for field in frames if field.startswith("PILE_")}
    if total < 2 * _MIN_FRAMES or len(pile) < 2:
        return None

    # Only eleven fields. Keep both rebar quantities together so only one
    # worker needs the longitudinal labels. A soil cut cannot start a viewport.
    units = {}
    for field in frames:
        key = "rebar" if field.startswith("REBAR_") else field
        units.setdefault(key, []).append(field)
    soil = {f for f in frames if f.startswith("SOIL_")}
    soil_total = sum(frames[f] for f in soil)
    preferred = _PREVIOUS_LEFT.intersection(frames)
    best = None
    for choices in product((False, True), repeat=len(units)):
        left = {f for group, take in zip(units.values(), choices, strict=True) if take for f in group}
        if not pile.intersection(left) or pile.issubset(left):
            continue
        count = sum(frames[f] for f in left)
        if min(count, total - count) < _MIN_FRAMES:
            continue
        # With the same frame balance, distribute the expensive soil cuts,
        # then minimize changes to the previously validated field assignment.
        score = (
            abs(total - 2 * count),
            abs(soil_total - 2 * sum(frames[f] for f in left & soil)),
            len(preferred ^ left),
        )
        if best is None or score < best[0]:
            best = score, left
    if best is None:
        return None
    return [[slot for slot in plan if (slot[1] in best[1]) == side] for side in (True, False)]


def field_batches(config):
    """Use the real output inventory, excluding restored images and missing frames."""
    plan = image_plan(config, config["unavailable_fields"])
    if any(
        field not in config["animation_legend_ranges" if kind == "animation" else "legend_ranges"]
        for kind, field in plan
    ):
        return None
    groups = _partition(plan)
    return (plan, groups) if groups else None


def _worker_jobs(config, plan, groups, check):
    return [_worker_config(config, slots, check, plan=plan) for slots in groups]


def _frame_count(plan, fields):
    return sum(len(plan["animation", field]) for field in fields)


def _collect(config, plan, jobs, check):
    """Validate both workers before moving a single image into the pending member."""
    out = Path(config["output_dir"])
    applied = {"animation": {}, "static": {}}
    files = {}
    parts = []
    shared = None
    for job in jobs:
        folder = Path(job["output_dir"])
        # This checks the unique receipt, prescanned absences, applied fields,
        # timeline, selection and exact PNG inventory, including linked paths.
        names = source_pngs(folder, job, discard_white=False, check_cancelled=check)
        meta = json.loads((folder / "metadata.json").read_bytes())
        anchors = meta["group_render_receipt"].get("viewport_anchors")
        if anchors != job.get("viewport_anchors"):
            raise ValueError("并行绘图的视口定位与任务不一致")
        if files.keys() & names:
            raise ValueError("并行绘图返回了重复图像")
        files.update({name: folder / name for name in names})
        for kind, values in applied.items():
            ranges = job[
                "animation_legend_ranges" if kind == "animation" else "legend_ranges"
            ]
            for field, actual in meta["applied_legend_ranges"][kind].items():
                if (
                    field in values
                    or actual.get("mode") != "fixed"
                    or any(
                        not math.isclose(
                            float(actual[key]), float(ranges[field][key]), rel_tol=1e-6
                        )
                        for key in ("min", "max")
                    )
                ):
                    raise ValueError(f"并行绘图色标不一致 · {field}")
                values[field] = actual
        common = {
            key: meta[key]
            for key in (
                "comparison_group",
                "numeric_cache_source",
                "reinforcement_mode",
                "unavailable_fields",
                "requested_image_size",
                "image_size_unit",
                "render_viewport_mm",
                "soil_view_vector",
                "soil_camera_up_vector",
            )
        }
        if (shared is not None and common != shared) or (
            common["comparison_group"] != config["comparison_group"]
            or common["numeric_cache_source"] != config["source_output_dir"]
        ):
            raise ValueError("并行绘图的模型、组或视口信息不一致")
        shared = common
        fields = job["output_selection"]["animationFields"]
        if sorted(meta["contour_sequences"]) != sorted(fields):
            raise ValueError("并行绘图的动画变量不一致")
        parts.append(
            {
                "requestId": job["render_request_id"],
                "fields": meta["contour_sequences"],
                "animationFrames": _frame_count(plan, fields),
                "caeMs": meta["cae_render_ms"],
                "viewportAnchor": anchors[0] if anchors else None,
                "viewportAnchors": anchors or [],
            }
        )
    if files.keys() != {name for paths in plan.values() for name in paths}:
        raise ValueError("并行绘图与本次输出计划不一致")
    for name, path in files.items():
        check()
        dest = out / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists() or dest.resolve() != dest:
            raise ValueError(f"并行绘图目标重复或路径无效 · {name}")
        path.rename(dest)
    meta = dict(
        shared,
        applied_legend_ranges=applied,
        legend_ranges=config["legend_ranges"],
        animation_legend_ranges=config["animation_legend_ranges"],
        contour_sequences=[f for kind, f in plan if kind == "animation"],
        animation_legend_mode="comparison_group_full_timeline_fixed",
        static_contour_legend_mode=(
            "comparison_group_fixed_selected_frames"
            if applied["static"]
            else "not_rendered"
        ),
        group_render_receipt={
            "request_id": config["render_request_id"],
            "status": "succeeded",
            "parts": parts,
        },
    )
    if "viewport_anchors" in config:
        meta["group_render_receipt"]["viewport_anchors"] = config["viewport_anchors"]
    if "manual_view_basis" in config:
        # Each individual receipt was checked by source_pngs above.
        meta["manual_view_basis"] = config["manual_view_basis"]
    check()
    save_json(out / "metadata.json", meta)


def _join_streams(streams):
    # Each encoder consumes only one ordered stream. If either ran out of
    # capacity, use the normal PNG finalizer for the entire member.
    results = [stream.finish() for stream in streams]
    if any(result is None for result in results):
        return None
    joined = PendingAnimations()
    for result in results:
        if (
            joined.fields.keys() & result.fields.keys()
            or joined.sources.keys() & result.sources.keys()
        ):
            raise ValueError("并行绘图返回了重复动画")
        joined.fields.update(result.fields)
        joined.sources.update(result.sources)
        joined.drain_ms += result.drain_ms
        # Restricted jobs never precompute transparent frames. The finalizer
        # can still verify the prepared GIFs against the individual hashes.
        if result.preparation:
            if joined.preparation is None:
                joined.preparation = result.preparation
            else:
                joined.preparation.gif_ms.update(result.preparation.gif_ms)
                joined.preparation.hashes.update(result.preparation.hashes)
    return joined


@contextmanager
def render_frames(path, config, render, check, log, timed, *, parallelism, can_split):
    """Keep encoder stages alive until the caller finishes the original member."""
    check()
    eligible = can_split()
    batches = field_batches(config) if eligible else None
    if eligible and not batches:
        log("本次待绘变量、有效帧数或色标不满足双进程条件，使用一个 CAE 进程绘图")
    if batches:
        plan, groups = batches
        # Resolving rebar labels can take time. Re-read the live limit before
        # admitting the pair, after all potentially large table reads.
        jobs = _worker_jobs(config, plan, groups, check)
        check()
    if not batches or not can_split():
        if batches:
            log("并行上限已调低，本模型使用一个 CAE 进程绘图")
        with stream_animations(config, check, log, parallelism=parallelism) as stream:
            with timed("renderWorker"):
                render(path, stream)
            check()
            with timed("gifDrain") if stream.future is not None else nullcontext():
                prepared = stream.finish()
            yield prepared
        return

    with TemporaryDirectory(dir=config["output_dir"], prefix=".draw-") as raw:
        requests = []
        for i, job in enumerate(jobs):
            check()
            folder = Path(raw) / str(i)
            job.update(output_dir=str(folder), render_request_id=uuid4().hex)
            write_worker_request(folder / "job_config.json", job)

            def part_log(line, number=i + 1):
                log(f"绘图 {number}/2 · {line}")

            requests.append((job, part_log))

        with stream_animation_batch(requests, check, parallelism=2) as streams:
            check()
            log(
                "单模型并行绘图 · 2 个 CAE 进程 · "
                + " / ".join(
                    f"{_frame_count(plan, fields)} 帧（{'、'.join(fields)}）"
                    for fields in (job["output_selection"]["animationFields"] for job in jobs)
                )
            )
            start = perf_counter()
            with (
                timed("renderWorker"),
                ThreadPoolExecutor(2, thread_name_prefix="draw-fields") as pool,
            ):
                futures = [
                    pool.submit(render, Path(job["output_dir"]) / "job_config.json", stream)
                    for job, stream in zip(jobs, streams, strict=True)
                ]
                for future in futures:
                    future.result()
            check()
            log(f"单模型并行绘图 · 两路绘图实际用时 {perf_counter() - start:.2f} 秒")
            with timed("gifDrain") if streams[0].future is not None else nullcontext():
                prepared = _join_streams(streams)
            _collect(config, plan, jobs, check)
            yield prepared
