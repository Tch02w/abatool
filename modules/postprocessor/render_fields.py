"""Assemble verified original fields and one partial CAE run for the current model."""

from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from .config import save_json, write_worker_request
from .file_attributes import hide_internal_result_json_files
from .gif_playback import Playback, retime_copy, timing
from .numeric_integrity import file_digest
from .render_integrity import (
    FIELD_SETS,
    MANIFEST,
    MANUAL_VIEW_BASIS,
    image_plan,
    verify_render_manifest,
)
from .render_reuse import _INVALID, _check_fixed_limits, _input_hash, _with_group_name
from .render_subset import view_prefixes

_ROLES = {
    "static": ("staticFields", "legend_ranges", "static_contour_legend_mode"),
    "animation": (
        "animationFields",
        "animation_legend_ranges",
        "animation_legend_mode",
    ),
}


def _selection(slots):
    return {
        key: sorted(f for kind, f in slots if kind == role)
        for role, (key, _, _) in _ROLES.items()
    }


def _restrict(config, slots):
    selection = _selection(slots)
    result = dict(config)
    if config.get("output_selection"):
        result["output_selection"] = dict(config["output_selection"], **selection)
        if not any(field.startswith("REBAR_") for _, field in slots):
            result.pop("longitudinal_labels", None)
    for key, ranges, _ in _ROLES.values():
        result[ranges] = {f: config[ranges][f] for f in selection[key]}
    return result


def _worker_config(config, slots, check, *, plan=None):
    job = _restrict(config, slots)
    if plan:
        # fitView depends on all preceding fits, including views skipped by
        # an outer partial render before dividing the remaining work in two.
        prior = {v["field"]: v["static"] for v in config.get("viewport_anchors", ())}
        for _, field in plan:
            prior.setdefault(field, ("static", field) in plan)
        active = {field for _, field in slots}
        anchors = []
        for field in FIELD_SETS:
            if not active:
                break
            if field in prior and (field not in active or (
                prior[field] and ("static", field) not in slots and len(active) > 1
            )):
                anchors.append({"field": field, "static": prior[field]})
            active.discard(field)
        job.pop("viewport_anchors", None)
        if anchors:
            job["viewport_anchors"] = anchors
    if not config.get("output_selection"):
        # The CAE script reads the rebar table only for an unrestricted job.
        # Supply the exact same labels when requesting fewer full-export fields.
        job["output_selection"] = dict(data=[], **_selection(slots))
        if any(field.startswith("REBAR_") for _, field in slots):
            labels = {k: set(v) for k, v in job.get("longitudinal_labels", {}).items()}
            path = (
                Path(config["source_output_dir"])
                / "rebar/rebar_element_stress_force_timehistory.csv"
            )
            with path.open(encoding="utf-8-sig", newline="") as stream:
                for row in csv.DictReader(stream):
                    check()
                    labels.setdefault(row["InstanceName"], set()).add(
                        int(row["ElementLabel"])
                    )
            job["longitudinal_labels"] = {k: sorted(v) for k, v in labels.items()}
    return job


def _signature(config, slot):
    return _input_hash(
        _restrict(config, [slot]), visual_only=bool(config.get("output_selection"))
    )


def _matching(cache, plan, check, include_peers):
    config = cache.config
    views = view_prefixes(plan, config["unavailable_fields"])
    current = {slot: _signature(config, slot) for slot in plan}
    candidates = []
    for src, manifest, meta, old in cache.field_sources(
        check, include_peers=include_peers
    ):
        drawn = meta["group_render_receipt"].get("drawn")
        projected = _with_group_name(old, config["comparison_group"])
        changed_selection = old.get("selected_sequence_indices") != config.get("selected_sequence_indices")
        if changed_selection:
            # field_sources verified both selection tables and the initial
            # view. The animation itself reads only the full timeline.
            projected["selected_sequence_indices"] = config["selected_sequence_indices"]
            projected["manual_sequence_expression"] = config["manual_sequence_expression"]
        prior = view_prefixes({
            (kind, name)
            for kind, values in meta["applied_legend_ranges"].items()
            for name in values
        }, old["unavailable_fields"])
        fields = set()
        for slot, signature in current.items():
            role, field = slot
            key, ranges, _ = _ROLES[role]
            if drawn is not None and field not in drawn[key]:
                continue
            if prior.get(field) != views[field]:
                continue
            if changed_selection:
                if role != "animation":
                    continue
                if (config.get("manual_view_basis") != MANUAL_VIEW_BASIS
                        and old["selected_sequence_indices"][-1] != config["selected_sequence_indices"][-1]
                        and any(still for _, still, _ in views[field])):
                    # Legacy views remained on the previous still's end frame.
                    continue
            if field in projected[ranges] and _signature(projected, slot) == signature:
                fields.add(slot)
        if fields:
            candidates.append((fields, src, manifest, meta))
    # Prefer the largest overlap. Every selected field must be freshly drawn
    # in its own source. A copied field can never become an indirect source.
    remaining = set(plan)
    chosen = []
    for fields, src, manifest, meta in sorted(candidates, key=lambda c: -len(c[0])):
        matches = fields & remaining
        if not matches:
            continue
        verify_render_manifest(
            src, selection=manifest.get("outputSelection"), check_cancelled=check
        )
        chosen.append((matches, src, manifest, meta))
        remaining -= matches
        if not remaining:
            break
    return chosen, remaining


def _files(config, slot, originals):
    role, field = slot
    if role == "animation":
        yield "animations/" + field + ".gif"
        if config.get("output_selection"):
            return
    settings = config["settings"]
    for name in originals:
        if settings.get("export_white_background_png", True):
            yield name
        if settings.get("export_transparent_background_png", True):
            yield name.replace("/", "_transparent/", 1)


def _stage_images(stage, config, plan, sources, check):
    settings = config["settings"]
    fps = int(settings.get("animation_fps", 5))
    duration = settings.get("animation_duration_seconds")
    files, animations, layouts, origins = {}, {}, {}, []
    prepared = set()
    applied = {kind: {} for kind in _ROLES}
    for slots, src, manifest, meta in sources:
        check()
        origin = dict(
            group=src.parent.parent.name,
            batch=src.parent.name,
            request_id=meta["group_render_receipt"]["request_id"],
            **_selection(slots),
        )
        origins.append(origin)
        for slot in sorted(slots):
            role, field = slot
            applied[role][field] = meta["applied_legend_ranges"][role][field]
            for name in _files(config, slot, plan[slot]):
                check()
                # Generated from the timeline, never interpret a stored path.
                path = Path(name)
                if path.anchor or ".." in path.parts or path.as_posix() != name:
                    raise ValueError("原图路径不合法")
                source, target = src / path, stage / path
                record = manifest["files"][name]
                if source.resolve(strict=True) != source:
                    raise ValueError("原图路径不合法")
                if target.parent not in prepared:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    prepared.add(target.parent)
                shutil.copyfile(source, target)
                if record != {
                    "bytes": target.stat().st_size,
                    "sha256": file_digest(target),
                }:
                    raise ValueError("复制期间原图已更改")
                files[name] = record
            if role != "animation":
                continue
            count = animations[field] = manifest["animations"][field]
            if count != len(plan[slot]):
                raise ValueError("动画帧数与当前时间轴不符")
            layouts[field] = manifest["gif_layouts"][field]
            playback = Playback(count, fps, duration)
            previous = manifest["animation_timing"]
            requested = timing({field: count}, fps, duration)
            if previous["fields"][field] != playback.summary() or any(
                previous[k] != requested[k]
                for k in ("mode", "target_fps", "target_seconds")
            ):
                name = f"animations/{field}.gif"
                target = stage / name
                retime_copy(target, layouts[field], playback, check)
                files[name] = {
                    "bytes": target.stat().st_size,
                    "sha256": file_digest(target),
                }
                origin.setdefault("retimed", []).append(field)
    return files, animations, layouts, applied, origins


def _publish_images(out, stage, files, check):
    # Each frame directory belongs to one animation, so a fresh render and
    # a reused animation can never share it. Still images and GIFs do share
    # their parent directories with other variables.
    moves = {}
    for name in files:
        path = Path(name)
        if path.parts[0] in ("frames", "frames_transparent"):
            moves.setdefault(path.parent, set()).add(path.name)
        else:
            moves[path] = None
    for relative, expected in moves.items():
        check()
        target = out / relative
        source = stage / relative
        if target.exists() or target.resolve() != target:
            raise ValueError("已有同名图像或重定向路径")
        if source.resolve(strict=True) != source:
            raise ValueError("暂存图像路径已重定向")
        if expected is not None and {p.name for p in source.iterdir()} != expected:
            raise ValueError("逐帧图目录与复用清单不一致")
    for relative in moves:
        check()
        target = out / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        (stage / relative).rename(target)


def _combine(out, stage, plan, config, fresh, drawn, sources, staged, elapsed, check, anchors=None):
    files, animations, layouts, applied, origins = staged
    details = {}
    if fresh is not None:
        meta = json.loads((out / "metadata.json").read_bytes())
        receipt = meta["group_render_receipt"]
        if receipt.get("viewport_anchors") != anchors:
            raise ValueError("补画视口定位与原始绘图计划不一致")
        # Preserve only this invocation's validated worker records. An
        # assembled result should never claim that a previous worker ran again.
        details = {k: receipt[k] for k in ("viewport_anchors", "parts") if receipt.get(k)}
        for kind in _ROLES:
            applied[kind].update(meta["applied_legend_ranges"][kind])
        animations.update(fresh["animations"])
        layouts.update(fresh["gif_layouts"])
        costs = fresh["processing_ms"]
    else:
        meta = dict(sources[0][3])
        meta.pop("cae_render_ms", None)
        costs = {}
    for _, _, _, old in sources:
        if old.get("render_viewport_mm") != meta.get("render_viewport_mm"):
            raise ValueError("原图与本次绘图区尺寸不一致")
    for kind, (_, ranges, mode) in _ROLES.items():
        if set(applied[kind]) != {field for role, field in plan if role == kind}:
            raise ValueError("实际绘制的变量不完整")
        if config.get("require_fixed_legends") is False:
            for field, actual in applied[kind].items():
                _check_fixed_limits(actual, config[ranges][field])
        meta[ranges] = config[ranges]
        if not applied[kind]:
            meta[mode] = "not_rendered"
        elif kind == "static":
            meta[mode] = "comparison_group_fixed_selected_frames"
        else:
            meta[mode] = "comparison_group_full_timeline_fixed"
    meta.update(
        comparison_group=config["comparison_group"],
        numeric_cache_source=config["source_output_dir"],
        applied_legend_ranges=applied,
        unavailable_fields=config["unavailable_fields"],
        contour_sequences=[field for kind, field in plan if kind == "animation"],
        group_render_receipt={
            **details,
            "request_id": config["render_request_id"],
            "status": "succeeded",
            "method": "partial" if drawn else "assembled",
            "drawn": _selection(drawn),
            "sources": origins,
        },
    )
    _publish_images(out, stage, files, check)
    if fresh:
        files.update(fresh["files"])
    settings = config["settings"]
    if set(files) != {
        name for slot, seq in plan.items() for name in _files(config, slot, seq)
    }:
        raise ValueError("合并后的图像与预期清单不一致")
    costs["fieldReuse"] = elapsed
    manifest = {
        "files": files,
        "animations": animations,
        "gif_layouts": layouts,
        "processing_ms": costs,
        "animation_timing": timing(
            animations,
            int(settings.get("animation_fps", 5)),
            settings.get("animation_duration_seconds"),
        ),
    }
    if config.get("output_selection"):
        manifest["outputSelection"] = config["output_selection"]
    for label, roots in (
        ("white", ("contours/", "frames/")),
        ("transparent", ("contours_transparent/", "frames_transparent/")),
    ):
        count = sum(path.startswith(roots) for path in files)
        manifest[label + "_png_count"] = count
        manifest["export_" + label + "_background_png"] = bool(count)
    manifest["original_pngs_preserved"] = manifest["export_white_background_png"]
    save_json(out / "metadata.json", meta)
    save_json(out / MANIFEST, manifest)
    verify_render_manifest(
        out, selection=config.get("output_selection"), check_cancelled=check
    )
    hide_internal_result_json_files(out)
    return manifest


def render_by_field(cache, draw, check, timed, *, include_peers):
    """Return None only before starting CAE or publishing files to the member."""
    config = cache.config
    standalone = config.get("require_fixed_legends") is False
    if not cache.key or (not standalone and config.get("require_fixed_legends") is not True):
        return None
    if standalone and cache.out.parent.parent.name != "未分组":
        return None
    with TemporaryDirectory(dir=cache.out, prefix=".reuse-") as raw:
        stage = Path(raw)
        with timed("renderLookup"):
            start = perf_counter()
            try:
                plan = image_plan(config, config["unavailable_fields"])
                if not plan:
                    return None
                # Independent jobs can fall back to automatic CAE limits.
                # Never describe those as a merged, fixed-legend output.
                if standalone and any(
                    not config[_ROLES[kind][1]].get(field) for kind, field in plan
                ):
                    return None
                sources, drawn = _matching(cache, plan, check, include_peers and not standalone)
                if not sources:
                    return None
                staged = _stage_images(stage, config, plan, sources, check)
                if drawn:
                    job = _worker_config(config, drawn, check, plan=plan)
                    write_worker_request(stage / "job_config.json", job)
            except _INVALID as exc:
                cache.log(f"分变量复用条件未通过，重新绘图：{exc}")
                return None
            elapsed = round((perf_counter() - start) * 1000)
        check()
        for origin in staged[-1]:
            source_label = "本模型" if standalone else "对比组 " + origin["group"]
            cache.log(
                "分变量复用 · 静图 "
                + ("、".join(origin["staticFields"]) or "无")
                + " · 动画 "
                + ("、".join(origin["animationFields"]) or "无")
                + "，"
                f"来源{source_label}，来源批次 {origin['batch']}"
            )
        fresh = None
        if drawn:
            fresh = draw(stage / "job_config.json", job)
        check()
        with timed("renderFinalize" if fresh else "renderLookup"):
            manifest = _combine(
                cache.out,
                stage,
                plan,
                config,
                fresh,
                drawn,
                sources,
                staged,
                elapsed,
                check,
                anchors=job.get("viewport_anchors") if drawn else None,
            )
        return manifest, _selection(drawn) if drawn else None
