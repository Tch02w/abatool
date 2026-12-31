"""Assemble verified original fields and one partial CAE run for the current model."""

from __future__ import annotations

import csv
import json
import shutil
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from .cache import stable_config_hash
from .config import save_json, write_worker_request
from .file_attributes import hide_internal_result_json_files
from .gif_playback import Playback, retime_copy, timing
from .image_tasks import image_worker_limit, map_images
from .numeric_integrity import file_digest
from .render_integrity import (
    FIELD_SETS,
    MANIFEST,
    MANUAL_VIEW_BASIS,
    UNCUT_PILE_FIELDS,
    image_plan,
    pile_comparison,
    verify_render_manifest,
)
from .render_reuse import _INVALID, _check_fixed_limits, _input_hash, _with_group_name
from .render_subset import view_prefixes
from .white_background import convert_background, finish_white_pngs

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
    job = _restrict(config, [slot])
    # These switches only affect PNG delivery after CAE and GIF encoding.
    # Keep them in the original cache key. Only the per-field path can
    # reconcile differing inventories and verify a missing variant.
    job["settings"] = {
        k: v for k, v in job["settings"].items()
        if k not in ("export_white_background_png", "export_transparent_background_png")
    }
    return _input_hash(job, visual_only=bool(config.get("output_selection")))


def _still_signature(config, slot):
    """Compare a verified timeline_v1 still after the selected rows changed."""
    field = slot[1]
    last = config["selected_sequence_indices"][-1]
    rule = config["legend_ranges"][field]
    if rule.get("source") == "comparison_group_manual_override":
        # Raw observations are reported for the new batch by _combine.
        # They do not change the explicit limits sent to CAE.
        rule = {k: v for k, v in rule.items() if k not in ("observed_min", "observed_max")}
    elif (config.get("require_fixed_legends")
          and last not in config.get("legend_scan_sequences", {}).get(field, ())):
        # Mirror CAE check_member_scan for the one frame actually printed.
        return None
    job = dict(config, legend_ranges={field: rule})
    if "legend_scan_sequences" in job:
        job["legend_scan_sequences"] = {field: [last]}
    return _signature(job, slot)


def _alternate(name, manifest):
    folder, _, leaf = name.partition("/")
    base = folder.removesuffix("_transparent")
    if base not in ("contours", "frames"):
        return None
    other = (base if folder != base else base + "_transparent") + "/" + leaf
    if other in manifest["files"] and (
        other in manifest.get("png_rgb_sources", {}) or other in manifest.get("png_palette_sources", {})
    ):
        return other
    return None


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
            # view. Retain old for the per-field endpoint check below.
            projected["selected_sequence_indices"] = config["selected_sequence_indices"]
            projected["manual_sequence_expression"] = config["manual_sequence_expression"]
        prior = view_prefixes({
            (kind, name)
            for kind, values in meta["applied_legend_ranges"].items()
            for name in values
        }, old["unavailable_fields"])
        pile = projected
        if not old.get("viewport_anchors") and not config.get("viewport_anchors"):
            pile = pile_comparison(projected, config)
        fields = set()
        conversions = 0
        for slot, signature in current.items():
            role, field = slot
            key, ranges, _ = _ROLES[role]
            if drawn is not None and field not in drawn[key]:
                continue
            if prior.get(field) != views[field]:
                continue
            if changed_selection:
                if role == "static" and (
                    config.get("manual_view_basis") != MANUAL_VIEW_BASIS
                    or old["selected_sequence_indices"][-1] != config["selected_sequence_indices"][-1]
                ):
                    continue
                if (config.get("manual_view_basis") != MANUAL_VIEW_BASIS
                        and old["selected_sequence_indices"][-1] != config["selected_sequence_indices"][-1]
                        and any(still for _, still, _ in views[field])):
                    # Legacy views remained on the previous still's end frame.
                    continue
            # A prior soil view can change the camera even on a later uncut field.
            uncut = field in UNCUT_PILE_FIELDS and all(
                name in UNCUT_PILE_FIELDS for name, _, _ in views[field]
            )
            candidate = pile if uncut else projected
            if field not in candidate[ranges]:
                continue
            if changed_selection and role == "static":
                expected = _still_signature(config, slot)
                if expected is None or _still_signature(candidate, slot) != expected:
                    continue
            elif _signature(candidate, slot) != signature:
                continue
            missing = [name for name in _files(config, slot, plan[slot])
                       if name not in manifest["files"]]
            if all(_alternate(name, manifest) for name in missing):
                fields.add(slot)
                conversions += len(missing)
        if fields:
            candidates.append((fields, src, manifest, meta, conversions))
    # Prefer the largest overlap. Every selected field must be freshly drawn
    # in its own source. A copied field can never become an indirect source.
    remaining = set(plan)
    chosen = []
    for fields, src, manifest, meta, _ in sorted(candidates, key=lambda c: (-len(c[0]), c[4])):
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


def _copy_verified(source, target, record):
    if source.resolve(strict=True) != source or target.resolve() != target or target.exists():
        raise ValueError("图像复制路径不合法")
    shutil.copyfile(source, target)
    if record != {"bytes": target.stat().st_size, "sha256": file_digest(target)}:
        raise ValueError("复制期间原图已更改")


def _conversion_snapshot(cache, manifest, origin, conversions):
    # The target background alone can never identify a reusable image.
    # Bind the exact mapping, original receipt and all original file digests.
    return {
        "version": 1,
        "destinationGroup": cache.config["comparison_group"],
        "originalGroup": origin["group"],
        "originalBatch": origin["batch"],
        "originalRequest": origin["request_id"],
        "originalManifest": stable_config_hash(manifest),
        "mapping": stable_config_hash(conversions),
        "count": len(conversions),
    }


def _stage_images(stage, cache, plan, sources, check, pending):
    config = cache.config
    settings = config["settings"]
    fps = int(settings.get("animation_fps", 5))
    duration = settings.get("animation_duration_seconds")
    files, animations, layouts, origins = {}, {}, {}, []
    converted_white = {}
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
        conversions = {}
        for slot in sorted(slots):
            role, field = slot
            applied[role][field] = meta["applied_legend_ranges"][role][field]
            for name in _files(config, slot, plan[slot]):
                check()
                # Generated from the timeline, never interpret a stored path.
                path = Path(name)
                if path.anchor or ".." in path.parts or path.as_posix() != name:
                    raise ValueError("原图路径不合法")
                original = name if name in manifest["files"] else _alternate(name, manifest)
                source, target = src / original, stage / path
                record = manifest["files"][original]
                if target.parent not in prepared:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    prepared.add(target.parent)
                if original != name:
                    if source.resolve(strict=True) != source:
                        raise ValueError("原图路径不合法")
                    conversions[original] = name
                    continue
                _copy_verified(source, target, record)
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
        if conversions:
            snapshot = _conversion_snapshot(cache, manifest, origin, conversions)
            previous = cache.converted_source(snapshot, check)
            if previous is None:
                pending.append((src, manifest, origin, conversions, snapshot))
                continue
            # This receipt is only a shortcut for the exact missing PNG set.
            # GIFs, view, limits and membership all come from the original.
            folder, saved = previous
            for name in conversions.values():
                check()
                record = saved["files"][name]
                _copy_verified(folder / name, stage / name, record)
                files[name] = record
                if name.startswith(("contours/", "frames/")):
                    converted_white[name] = saved["white_png_sources"][name]
            origin.update(reusedConvertedPngs=len(conversions), conversionBatch=folder.parent.name)
    return files, animations, layouts, applied, converted_white, origins


def _stage_conversions(stage, source, staged, check, log, cap):
    """Only the caller updates receipts. All threads exit before staging is removed."""
    files, _, _, _, converted_white, _ = staged
    src, manifest, origin, conversions, snapshot = source
    check()
    total = len(conversions)
    workers = min(cap, image_worker_limit(src, set(conversions), check))
    start = perf_counter()
    if total > 1:
        log(f"正在转换 PNG 底色 · 共 {total} 张 · 图像处理线程上限 {workers}")

    def convert(original):
        check()
        name = conversions[original]
        source, target = src / original, stage / name
        if source.resolve(strict=True) != source or target.resolve() != target or target.exists():
            raise ValueError("底色转换路径已更改")
        region = manifest.get("png_palette_sources", {}).get(original)
        white = name.startswith(("contours/", "frames/"))
        record = convert_background(
            source, manifest["files"][original], target, white=white, check=check, region=region
        )
        raw_digest = region["sha256"] if region is not None else manifest["png_rgb_sources"][original]
        return name, record, raw_digest if white else None

    last = start
    for index, (name, record, digest) in enumerate(map_images(workers, convert, conversions), 1):
        check()
        files[name] = record
        if digest:
            converted_white[name] = digest
        if index < total and perf_counter() - last >= 2:
            log(f"正在转换 PNG 底色 · 已校验 {index} / {total} 张")
            last = perf_counter()
    origin.update(convertedPngs=total, conversionWorkers=workers, conversionKey=stable_config_hash(snapshot),
                  conversionMs=round(1000 * (perf_counter() - start)))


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
    files, animations, layouts, applied, converted_white, origins = staged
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
    if converted_white:
        manifest["white_png_sources"] = converted_white
    # Only genuinely fresh fields of a partial render may seed future conversions.
    for key in ("png_rgb_sources", "png_palette_sources"):
        if fresh and fresh.get(key):
            manifest[key] = fresh[key]
    for previous in [fresh, *(item[2] for item in sources)]:
        if previous:
            for name, digest in previous.get("white_png_sources", {}).items():
                if name in files and files[name] == previous["files"][name]:
                    manifest.setdefault("white_png_sources", {})[name] = digest
    finish_white_pngs(out, manifest, check)
    save_json(out / "metadata.json", meta)
    save_json(out / MANIFEST, manifest)
    verify_render_manifest(
        out, selection=config.get("output_selection"), check_cancelled=check
    )
    hide_internal_result_json_files(out)
    return manifest


def render_by_field(cache, draw, check, timed, *, include_peers, conversion_slot=None):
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
                if (not config["settings"].get("export_white_background_png", True)
                        and not config["settings"].get("export_transparent_background_png", True)
                        and (not config.get("output_selection") or any(kind == "static" for kind, _ in plan))):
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
                pending = []
                staged = _stage_images(stage, cache, plan, sources, check, pending)
                if drawn:
                    job = _worker_config(config, drawn, check, plan=plan)
                    write_worker_request(stage / "job_config.json", job)
            except _INVALID as exc:
                cache.log(f"分变量复用条件未通过，重新绘图：{exc}")
                return None
            elapsed = round((perf_counter() - start) * 1000)
        if pending:
            slot = conversion_slot() if conversion_slot is not None else nullcontext(1)
            with slot as cap, timed("renderFinalize"):
                start = perf_counter()
                try:
                    for source in pending:
                        _stage_conversions(stage, source, staged, check, cache.log, cap)
                except _INVALID as exc:
                    cache.log(f"底色转换未通过校验，重新绘图：{exc}")
                    return None
                elapsed += round((perf_counter() - start) * 1000)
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
                + (f"，已转换并校验 {origin['convertedPngs']} 张 PNG 底色" if origin.get("convertedPngs") else "")
                + (f"，复用已转换底色 {origin['reusedConvertedPngs']} 张" if origin.get("reusedConvertedPngs") else "")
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
        cache.converted = [source[-1] for source in pending]
        return manifest, _selection(drawn) if drawn else None
