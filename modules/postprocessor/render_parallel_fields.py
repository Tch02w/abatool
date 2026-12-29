"""Draw independent field sets for one ODB, retaining one validated publication."""

from __future__ import annotations

import json
import math
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from uuid import uuid4

from .config import save_json, write_worker_request
from .gif_stream import PendingAnimations, stream_animations
from .render_fields import _worker_config
from .render_integrity import image_plan, source_pngs


def can_share_model(options, members, activity):
    # Only one member can use a second CAE slot without competing with the
    # model dispatcher. Groups already run sequentially.
    if len(members) != 1 or not options.parallel_field_rendering:
        return False
    limit = activity.snapshot()["limit"] if activity else options.parallel_workers
    return limit >= 2


def field_batches(config):
    """Keep both views of one variable together and start both viewports on the pile."""
    plan = image_plan(config, config["unavailable_fields"])
    # A fresh viewport initialized directly on the soil cut can change the
    # first frame. Both streams must start with a pile field.
    first = {"PILE_CON_S_MISES", "PILE_STEEL_S_MISES", "SOIL_PEEQ_XZ", "SOIL_PEMAG_XZ"}
    groups = [
        [slot for slot in plan if (slot[1] in first) == side] for side in (True, False)
    ]
    for slots in groups:
        if not slots or not slots[0][1].startswith("PILE_"):
            return None
        # Short draws do not justify a second CAE startup. Count actual
        # animation frames after removing any unavailable observations.
        if sum(len(plan[slot]) for slot in slots if slot[0] == "animation") < 12:
            return None
        if any(
            field
            not in config[
                "animation_legend_ranges" if kind == "animation" else "legend_ranges"
            ]
            for kind, field in slots
        ):
            return None
    return plan, groups


def _worker_jobs(config, plan, groups, check):
    jobs = [_worker_config(config, slots, check) for slots in groups]
    # CAE's fitView depends on prior camera state. Reproduce the serial
    # first fit in the other viewport without exporting that field twice.
    _, field = next(iter(plan))
    for slots, job in zip(groups, jobs, strict=True):
        if slots[0][1] != field:
            job["viewport_anchor"] = {
                "field": field,
                "static": ("static", field) in plan,
            }
    return jobs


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
        anchor = meta["group_render_receipt"].get("viewport_anchor")
        if anchor != job.get("viewport_anchor"):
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
        if set(meta["contour_sequences"]) != set(
            job["output_selection"]["animationFields"]
        ):
            raise ValueError("并行绘图的动画变量不一致")
        parts.append(
            {
                "requestId": job["render_request_id"],
                "fields": meta["contour_sequences"],
                "caeMs": meta["cae_render_ms"],
                "viewportAnchor": anchor,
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
    batches = field_batches(config) if can_split() else None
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
            yield stream.finish()
        return

    with (
        TemporaryDirectory(dir=config["output_dir"], prefix=".draw-") as raw,
        ExitStack() as stack,
    ):
        streams = []
        for i, job in enumerate(jobs):
            check()
            folder = Path(raw) / str(i)
            job.update(output_dir=str(folder), render_request_id=uuid4().hex)
            write_worker_request(folder / "job_config.json", job)

            def part_log(line, number=i + 1):
                log(f"绘图 {number}/2 · {line}")

            streams.append(
                stack.enter_context(
                    stream_animations(job, check, part_log, parallelism=2)
                )
            )

        check()
        log(
            "单模型并行绘图 · 2 个 CAE 进程 · "
            + " / ".join(
                "、".join(job["output_selection"]["animationFields"]) for job in jobs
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
        prepared = _join_streams(streams)
        _collect(config, plan, jobs, check)
        yield prepared
