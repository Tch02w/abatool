"""Qt-free ODB post-processing planning and execution.

The legacy PySide6 window grew a capable processing pipeline, but the useful
parts were embedded in widget methods.  This module preserves that pipeline as
an application service so WinUI and tests can use it without importing Qt.
"""

from __future__ import annotations

import copy
import json
import re
import tempfile
import threading
from collections.abc import Callable, Mapping, Sequence
from contextlib import ExitStack, contextmanager, nullcontext
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Any
from uuid import uuid4

from modules.common.io_timing import io_span, measure_io

from .cache import (
    abaqus_cache_version,
    numeric_config_snapshot,
    stable_config_hash,
)
from .config import save_json, write_worker_request
from .file_attributes import ensure_windows_hidden
from .frame_selection import canonical_manual_expression, describe_selection
from .gif_playback import validate_duration
from .image_tasks import can_overlap_image_checks
from .legends import (
    aggregate_group_animation_ranges,
    aggregate_group_ranges,
    choose_sequences,
    member_legend_coverage,
)
from .load_sharing import sharing_warning
from .member_cae import IdleMemberCae, MemberCae
from .models import OdbScan, normalized_name
from .naming import natural_sort_key, parse_odb_name
from .numeric_publication import (
    full_numeric_source,
    prepare_numeric_asset,
    selected_numeric_source,
)
from .output_selection import (
    ENGINEERING,
    can_use_assembly_counts,
    channels_only,
    check_selection,
    configure_scan,
    derive_sharing,
    finalize_engineering_tables,
    finalize_selected,
    normalize_selection,
    prepare_section_request,
    write_selected,
)
from .parallel_activity import dispatch, run_timing_lines
from .paths import batch_temp_dir, result_root_for_odb, scan_cache_dir
from .postprocess import finalize_numeric_output, finalize_render_output
from .preflight import job_scan_issues
from .prescan_reuse import prepare_prescan
from .process_runner import ProcessCancelled
from .render_fields import render_by_field
from .render_integrity import MANUAL_VIEW_BASIS, animation_frame_totals
from .render_parallel_fields import can_share_model, render_frames
from .render_reuse import RenderCache
from .result_assets import INCOMPLETE_OUTPUT_MARKER, write_group_member_manifest
from .runner import ScanEvent, analysis_warning, scan_folder
from .runner_parallel import (
    MultiProcessController,
    render_group_contours,
    run_job,
    scan_field_ranges,
)
from .scan_sessions import PrescanSessions
from .source_identity import (
    OdbSourceIdentity,
    capture_odb_identity,
    require_odb_identity,
)

LogCallback = Callable[[str], None]
ProgressCallback = Callable[[int, str], None]


def safe_folder_name(value: str) -> str:
    """Return a Windows-safe result-directory segment."""

    cleaned = re.sub(r'[<>:"/\\|?*]+', "_", str(value)).strip(" .")
    return cleaned or "未命名组"


@dataclass(frozen=True)
class PostprocessJob:
    path: Path
    start_step: str
    end_step: str
    frame_mode: str = "auto"
    manual_sequence_expression: str = ""
    load_direction: str = ""
    load_set: str = ""
    pile_type: str = "RC"
    pile_display_set: str = ""
    pile_concrete_set: str = ""
    pile_steel_set: str = ""
    soil_set: str = ""
    rebar_set: str = ""
    longitudinal_material: str = "HRB400"
    rebar_diameter_mm: float = 32.0
    prefracture_sequence_index: int = -1
    reinforcement_mode: str = "required"


@dataclass(frozen=True)
class PostprocessGroup:
    group_id: str
    name: str
    members: tuple[Path, ...]
    standalone: bool = False
    legend_overrides: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)


@dataclass(frozen=True)
class PostprocessOptions:
    abaqus_command: str
    root: Path
    parallel_workers: int
    force_rescan: bool
    full_timehistory_freebody: bool
    rebar_method: str
    expected_longitudinal_rebar_count: int
    settings: Mapping[str, Any]
    selection: dict[str, list[str]] | None = None
    reuse_matching_group_images: bool = False
    parallel_field_rendering: bool = False

    def __post_init__(self):
        # Direct plan callers must produce the same cache identity and sheet
        # order as HTTP and queue requests before opening any ODB.
        if self.selection is not None:
            object.__setattr__(self, "selection", normalize_selection(self.selection))


@dataclass(frozen=True)
class PostprocessPlan:
    jobs: Mapping[Path, PostprocessJob]
    groups: tuple[PostprocessGroup, ...]
    options: PostprocessOptions
    batch_id: str = field(
        default_factory=lambda: datetime.now(UTC).strftime("%Y%m%d_%H%M%S_%f")
    )
    source_identities: Mapping[Path, OdbSourceIdentity] | None = None


def choose_role_set(candidates: list[str], preferred: str, fallback: str = "") -> str:
    """Suggest only an unambiguous configured role; never guess by set order."""
    for requested in (preferred, fallback):
        if not requested:
            continue
        matches = [name for name in candidates if normalized_name(name) == normalized_name(requested)]
        if len(matches) == 1:
            return matches[0]
        if matches:
            return ""
    return ""


def suggested_job_from_scan(scan_payload: Mapping[str, Any], defaults: Mapping[str, Any]) -> dict[str, Any]:
    """Build safe, editable defaults from one Abaqus structure scan."""

    scan = OdbScan.from_dict(dict(scan_payload))
    useful_steps = [
        step
        for step in scan.steps
        if not any(token in step.upper() for token in ("GEO", "GRA"))
    ]
    name_info = parse_odb_name(scan.path.name)
    direction = str(name_info.load_direction or "")
    diameter = name_info.rebar_diameter_mm
    return {
        "path": str(scan.path.resolve()),
        "name": scan.path.name,
        "error": scan.error,
        "steps": list(scan.steps),
        "assemblyNodeSets": list(scan.assembly_node_sets),
        "assemblyElementSets": list(scan.assembly_element_sets),
        "fieldOutputs": list(scan.field_outputs),
        "historyOutputDetails": list(scan.history_output_details),
        "setDetails": dict(scan.set_details),
        "structureCatalog": dict(scan.structure_catalog),
        "analysisWarning": analysis_warning(scan.structure_catalog),
        "contentFingerprint": scan.content_fingerprint,
        "sourceStamp": scan_payload.get("source_stamp", ""),
        "suggested": {
            "startStep": useful_steps[0] if useful_steps else (scan.steps[0] if scan.steps else ""),
            "endStep": scan.steps[-1] if scan.steps else "",
            "frameMode": "auto",
            "manualSequenceExpression": "",
            "loadDirection": direction,
            "loadDirectionSource": "filename" if direction else "manual_required",
            "loadSet": choose_role_set(
                scan.assembly_node_sets,
                str(defaults.get("default_load_set", "SET-LOAD")),
            ),
            "pileType": "RC",
            "pileDisplaySet": choose_role_set(
                scan.assembly_element_sets,
                str(defaults.get("default_pile_set", "SET-PILE")),
            ),
            "pileConcreteSet": choose_role_set(
                scan.assembly_element_sets,
                str(defaults.get("default_concrete_set", "SET-PILE_CON")),
            ),
            "pileSteelSet": choose_role_set(
                scan.assembly_element_sets,
                str(defaults.get("default_cf_steel_set", "SETPILESTEEL")),
                str(defaults.get("default_steel_component_set", "SET-KEY")),
            ),
            "soilSet": choose_role_set(
                scan.assembly_element_sets,
                str(defaults.get("default_soil_set", "SET-SOIL_CUT")),
                str(defaults.get("default_soil_fallback_set", "SET-SOIL-FULL")),
            ),
            "rebarSet": choose_role_set(
                scan.assembly_element_sets,
                str(defaults.get("default_rebar_set", "SET-REBAR")),
            ),
            "longitudinalMaterial": str(
                defaults.get("default_longitudinal_material", "HRB400")
            ),
            "rebarDiameterMm": float(diameter if diameter is not None else 32.0),
            "prefractureSequenceIndex": -1,
        },
        "nameMetadata": {
            "sampleId": name_info.sample_id,
            "family": name_info.family,
            "scheme": name_info.scheme,
            "reinforced": name_info.reinforced,
            "condition": name_info.condition,
            "parameterTags": list(name_info.parameter_tags),
            "isOld": name_info.is_old,
            "upDisplacementMm": name_info.up_displacement_mm,
            "lateralDisplacementMm": name_info.lateral_displacement_mm,
            "rebarDiameterMm": name_info.rebar_diameter_mm,
        },
    }


def analyze_postprocess_inputs(
    *,
    abaqus_command: str,
    abaqus_version: str,
    root: Path,
    paths: Sequence[Path],
    defaults: Mapping[str, Any],
    parallel_workers: int,
    force_rescan: bool,
    progress: ProgressCallback | None = None,
    log: LogCallback | None = None,
    controller: MultiProcessController | None = None,
    scan_event: ScanEvent | None = None,
    selection: dict[str, list[str]] | None = None,
    accept_frame_counts: bool = False,
    parameters_only: bool = False,
    accept_assembly_counts: bool = False,
) -> dict[str, Any]:
    """Read steps, sets, outputs and filename-derived defaults for selected ODBs."""

    if progress:
        progress(0, "正在核对 ODB 来源和结构缓存")
    selected = tuple(Path(path).resolve() for path in paths)
    total = len(selected)

    items = {}

    def report(path: Path, status: str, message: str, raw: dict | None) -> None:
        if raw is None:
            items.pop(path, None)
            item = None
        else:
            item = suggested_job_from_scan(raw, defaults)
            items[path] = item
        if scan_event:
            scan_event(path, status, message, item)
        if progress and status == "running" and not items:
            progress(0, "正在读取 ODB 结构")
        if progress and item is not None:
            # Only the final verified batch report can reach 100%.
            progress(
                min(99, round(100 * len(items) / max(total, 1))),
                f"已返回 {len(items)}/{total} 项 · 最近返回 {path.name}",
            )

    # Existing clients expect a full catalog for plots even if they can
    # consume frame counts. Only opt in when editing parameters.
    quick = parameters_only or channels_only(selection)
    payload = scan_folder(
        abaqus_command,
        root,
        scan_cache_dir(root),
        log,
        controller,
        selected_paths=selected,
        parallel_workers=parallel_workers,
        force_rescan=force_rescan,
        abaqus_version=abaqus_version,
        scan_event=report,
        parameters_only=quick,
        counts_only=accept_frame_counts and quick,
        assembly_only=(
            parameters_only and accept_frame_counts and accept_assembly_counts
            and can_use_assembly_counts(selection)
        ),
    )
    if payload.get("cancelled"):
        raise ProcessCancelled("ODB structure scan cancelled")
    results = [items[path] for path in selected]
    if progress:
        progress(100, f"ODB 结构读取完成 · {len(results)} 个")
    return {
        "root": str(root.resolve()),
        "count": len(results),
        "cacheHits": int(payload.get("cache_hits", 0)),
        "parallelWorkers": int(payload.get("parallel_workers", parallel_workers)),
        "items": results,
    }


def _job_payload(
    job: PostprocessJob,
    output_dir: Path,
    options: PostprocessOptions,
    group_name: str,
) -> dict[str, Any]:
    info = parse_odb_name(job.path.name)
    return {
        "odb_path": str(job.path),
        "output_dir": str(output_dir),
        "comparison_group": group_name,
        "start_step": job.start_step,
        "end_step": job.end_step,
        "frame_mode": job.frame_mode,
        "manual_sequence_expression": job.manual_sequence_expression if job.frame_mode == "manual" else "",
        "load_direction": job.load_direction,
        "load_set": job.load_set,
        "pile_type": job.pile_type,
        "pile_display_set": job.pile_display_set,
        "pile_concrete_set": job.pile_concrete_set,
        "pile_steel_set": job.pile_steel_set,
        "soil_set": job.soil_set,
        "rebar_set": job.rebar_set,
        **({"reinforcement_mode": job.reinforcement_mode} if job.reinforcement_mode != "required" else {}),
        "longitudinal_material": job.longitudinal_material,
        "rebar_diameter_mm": job.rebar_diameter_mm,
        "prefracture_sequence_index": -1 if job.frame_mode == "last" else job.prefracture_sequence_index,
        "full_timehistory_freebody": options.full_timehistory_freebody,
        "rebar_method": options.rebar_method,
        "expected_longitudinal_rebar_count": options.expected_longitudinal_rebar_count,
        "settings": dict(options.settings),
        "load_direction_source": "filename" if info.load_direction == job.load_direction else "manual",
        "name_metadata": {
            "sample_id": info.sample_id,
            "family": info.family,
            "scheme": info.scheme,
            "reinforced": info.reinforced,
            "condition": info.condition,
            "parameter_tags": list(info.parameter_tags),
            "is_old": info.is_old,
            "up_displacement_mm": info.up_displacement_mm,
            "lateral_displacement_mm": info.lateral_displacement_mm,
        },
    }


def _apply_legend_overrides(
    plan: dict[str, dict[str, Any]],
    overrides: Mapping[str, Mapping[str, Any]],
    group_name: str,
) -> None:
    for field_name, rule in overrides.items():
        if str(rule.get("mode", "")) != "manual":
            continue
        current = plan.setdefault(str(field_name), {})
        current.update(
            {
                "min": float(rule["min"]),
                "max": float(rule["max"]),
                "source": "comparison_group_manual_override",
                "comparison_group": group_name,
            }
        )


def _cae_for_member(options, controller, *, single):
    """A dedicated slot can span scanning or just extraction and rendering."""
    if str(options.settings.get("local_abaqus_release")) != "2025":
        return nullcontext()
    selection = options.selection
    if selection is not None:
        drawing = selection["staticFields"] or selection["animationFields"]
        numeric = "FULL" in selection["data"] or not ENGINEERING.keys().isdisjoint(selection["data"])
        if not drawing and not (single and numeric):
            return nullcontext()
    return MemberCae(options.abaqus_command, controller)


def execute_postprocess_plan(
    plan: PostprocessPlan,
    progress: ProgressCallback | None = None,
    log: LogCallback | None = None,
    controller: MultiProcessController | None = None,
) -> dict[str, Any]:
    """Execute every comparison group with cache-safe extraction and rendering."""

    controller = controller or MultiProcessController()
    groups = tuple(group for group in plan.groups if group.members)
    if not groups:
        raise ValueError("后处理计划中没有包含 ODB 的对比组")
    if controller.cancel_requested:
        raise ProcessCancelled("Process cancelled by user")
    if progress:
        progress(0, "正在校验所有 ODB 的分析步与提取集合")
    identities = plan.source_identities or {path.resolve(): capture_odb_identity(path) for path in plan.jobs}
    # Decide from the current output plan, even when it changed since the
    # editor scan. All groups must still pass preflight before extraction.
    scans = scan_folder(
        plan.options.abaqus_command, plan.options.root, scan_cache_dir(plan.options.root),
        log, controller, selected_paths=tuple(plan.jobs), source_identities=identities,
        parallel_workers=plan.options.parallel_workers,
        force_rescan=plan.options.force_rescan,
        parameters_only=True,
        counts_only=True,
        assembly_only=can_use_assembly_counts(plan.options.selection),
        abaqus_version=abaqus_cache_version(dict(plan.options.settings, abaqus_command=plan.options.abaqus_command)),
    )
    if scans.get("cancelled") or controller.cancel_requested:
        raise ProcessCancelled("ODB preflight cancelled")
    by_path = {Path(item["path"]).resolve(): item for item in scans.get("odbs", [])}
    issues = []
    for path, job in plan.jobs.items():
        scan = by_path.get(path.resolve())
        errors = ["未返回 ODB 结构，请重新读取"] if scan is None else job_scan_issues(job, scan, plan.options.selection)
        issues.extend(f"{path.name}：{error}" for error in errors)
    if issues:
        raise ValueError("后处理预检查未通过：\n" + "\n".join(issues))
    finalizer_lock = threading.Lock()
    outputs: list[str] = []
    group_results: list[dict[str, Any]] = []
    total_groups = len(groups)

    def emit(percent: int, phase: str) -> None:
        if progress:
            progress(max(0, min(100, int(percent))), phase)

    def group_progress(group_index: int, local_percent: int, phase: str) -> None:
        overall = round(100 * (group_index + local_percent / 100.0) / total_groups)
        emit(overall, phase)

    for group_index, group in enumerate(groups):
        if controller.cancel_requested:
            raise ProcessCancelled("Process cancelled by user")
        # Only groups that fit can dedicate one lazy session to each ODB.
        # Larger groups still share the bounded scan pool, released as a unit.
        with ExitStack() as scope:
            member_sessions = {}
            if len(group.members) <= plan.options.parallel_workers:
                for member in group.members:
                    cae = scope.enter_context(_cae_for_member(plan.options, controller, single=True))
                    if cae is not None:
                        member_sessions[Path(member).resolve()] = cae
            group_outputs = _execute_group(
                plan,
                group,
                group_index,
                lambda percent, phase, index=group_index: group_progress(index, percent, phase),
                log,
                controller,
                finalizer_lock,
                identities,
                member_sessions,
            )
        outputs.extend(group_outputs)
        group_results.append(
            {
                "groupId": group.group_id,
                "name": group.name,
                "outputCount": len(group_outputs),
                "outputs": list(group_outputs),
            }
        )
    result_roots = sorted(
        {str(result_root_for_odb(Path(path))) for group in groups for path in group.members},
        key=natural_sort_key,
    )
    activity = getattr(controller, "activity", None)
    if log and activity:
        for line in run_timing_lines(activity.snapshot()):
            log(line)
    emit(100, f"ODB 后处理完成 · {len(outputs)} 个结果")
    return {
        "batchId": plan.batch_id,
        "resultRoots": result_roots,
        "outputCount": len(outputs),
        "outputs": outputs,
        "groups": group_results,
    }


@contextmanager
def _finalize_slot(lock, check_cancelled, timed):
    """Only measure contention, and let a stopped batch leave the queue."""
    if not lock.acquire(blocking=False):
        with timed("finalizeWait"):
            while not lock.acquire(timeout=0.1):
                check_cancelled()
    try:
        check_cancelled()
        yield
    finally:
        lock.release()


@contextmanager
def _render_slot(lock, extra, prepared, check_cancelled, timed):
    # render_frames still owns the memory and thread reservation for an
    # already encoded GIF. The encoder and its assistant have both stopped.
    # Use at most one such reservation, leaving three image workers for the
    # ordinary finalizer. Numeric processing always keeps its exclusive lock.
    if extra is not None and prepared and prepared.fields:
        size = max((field.size for field in prepared.fields.values()), key=lambda s: s[0] * s[1])
        if can_overlap_image_checks(size) and extra.acquire(blocking=False):
            try:
                check_cancelled()
                yield 1
            finally:
                extra.release()
            return
    with _finalize_slot(lock, check_cancelled, timed):
        yield 3 if extra is not None else 4


def _execute_group(
    plan: PostprocessPlan,
    group: PostprocessGroup,
    group_index: int,
    progress: ProgressCallback,
    log: LogCallback | None,
    controller: MultiProcessController,
    finalizer_lock: threading.Lock,
    identities: Mapping[Path, OdbSourceIdentity] | None = None,
    member_sessions: Mapping[Path, MemberCae] | None = None,
) -> list[str]:
    members = tuple(Path(path).resolve() for path in group.members)
    # Each member needs an independent destination, including after Windows
    # filename cleanup. Refuse collisions before writing any request or marker.
    destinations = {(path.parent, safe_folder_name(path.stem).casefold()) for path in members}
    if len(destinations) != len(members):
        raise ValueError("同组内有模型的输出目录重名，请检查 ODB 文件名或移除重复项")
    # Same-named ODBs in different source directories share this scratch root.
    # A batch-local ordinal isolates both config and report writes per input.
    prescan_names = {path: f"{index:04d}" for index, path in enumerate(members)}
    workers = min(plan.options.parallel_workers, max(1, len(members)))
    activity = getattr(controller, "activity", None)
    member_sessions = member_sessions or {}
    cache_root = scan_cache_dir(plan.options.root)
    group_batch_id = f"{plan.batch_id}_{group_index + 1:02d}"
    scratch_root = batch_temp_dir(group_batch_id)
    abaqus_version = abaqus_cache_version(dict(plan.options.settings, abaqus_command=plan.options.abaqus_command))

    def check_cancelled() -> None:
        if controller.cancel_requested:
            raise ProcessCancelled("Process cancelled by user")

    def tagged(path: Path, message: str) -> None:
        if log:
            log(f"[{path.name}] {message}")

    def run_io(member=None):
        # Install the observer on the thread that actually reads or publishes.
        # A source check is nested, brief, and should not replace the current row status.
        if not activity:
            return nullcontext()
        return measure_io(lambda name: activity.timed(name, member=None if name == "sourceRecheck" else member))

    def prepare_one(path: Path) -> tuple[Path, dict[str, Any]]:
        check_cancelled()
        job = plan.jobs[path]
        payload = _job_payload(job, Path("."), plan.options, group.name)
        if plan.options.selection is not None:
            configure_scan(payload, plan.options.selection)
        source = identities[path] if identities is not None else capture_odb_identity(path)
        require_odb_identity(path, source)

        def worker(request):
            scan_dir = scratch_root / "prescan" / prescan_names[path]
            config_path = scan_dir / "job_config.json"
            write_worker_request(config_path, dict(request, output_dir=str(scan_dir), comparison_group="范围预扫描"))
            tagged(path, "读取所选数据与时间轴" if request.get("scan_fields") == [] else "预扫描所需场值、帧目录与损伤")
            with io_span("prescanData" if request.get("scan_fields") == [] else "prescanFields"):
                return scan_field_ranges(
                    plan.options.abaqus_command,
                    config_path,
                    scan_dir / "frame_catalog_and_ranges.json",
                    (lambda line: log(f"[{path.name}] {line}")) if log else None,
                    controller,
                    member_sessions.get(path, sessions) if request.get("scan_fields") != [] else sessions,
                )

        with run_io(path):
            range_scan, cached = prepare_prescan(
                cache_root, source, abaqus_version, payload, force=plan.options.force_rescan,
                worker=worker, log=lambda text: tagged(path, text), check_cancelled=check_cancelled,
            )
        if cached and activity:
            activity.hit(path)
        check_cancelled()
        require_odb_identity(Path(path), source)
        override = int(payload["prefracture_sequence_index"])
        indices = choose_sequences(
            range_scan,
            payload["frame_mode"],
            payload["manual_sequence_expression"],
            prefracture_override=override,
        )
        if payload["frame_mode"] != "last" and override < 0:
            detected = range_scan.get("auto_detection", {}).get("prefracture_sequence_index")
            payload["prefracture_sequence_index"] = -1 if detected is None else int(detected)
        payload["selected_sequence_indices"] = indices
        check_selection(payload, range_scan)
        validate_duration(payload, range_scan)
        if "unavailable_fields" in range_scan:
            payload["unavailable_fields"] = range_scan["unavailable_fields"]
            for field, reasons in range_scan["unavailable_fields"].items():
                missing = sum(len(sequences) for sequences in reasons.values())
                tagged(path, f"{field} 在 {missing}/{len(range_scan['frame_catalog'])} 帧缺少可用场输出，这些帧跳过该云图。")
        decision, message = describe_selection(payload, range_scan, indices, override)
        tagged(path, message)
        return path, {
            "frame_selection": decision,
            "payload": payload,
            "range_scan": range_scan,
            "selected_sequence_indices": indices,
            "source": source,
        }

    progress(2, f"对比组 {group.name} · 正在准备预扫描")
    prepared: dict[Path, dict[str, Any]] = {}
    if activity:
        activity.begin("预扫描", len(members))

    def receive_prescan(path, future):
        _, prepared[path] = future.result()
        idle.park(path)
        if sessions is not None:
            sessions.retire_excess()
        progress(
            round(45 * len(prepared) / len(members)),
            f"对比组 {group.name} · 预扫描 {len(prepared)}/{len(members)} · {path.name}",
        )

    sessions = None
    idle = IdleMemberCae(member_sessions, activity, tagged)
    if len(members) > workers and isinstance(controller, MultiProcessController):
        sessions = PrescanSessions(plan.options.abaqus_command, scratch_root / "prescan", controller)
    try:
        dispatch(members, workers, controller, "odb-prescan", lambda _, path: prepare_one(path),
                 receive_prescan, on_poll=idle.poll)
    finally:
        if sessions is not None:
            sessions.close()
    check_cancelled()
    if sessions is not None and sessions.files and log:
        log(f"范围预扫描 · CAE 实际读取 {sessions.files} 份 ODB · 启动 {sessions.launches} 次")
    if sessions is not None and sessions.channel_files and log:
        log(f"数据预扫描 · Abaqus Python 实际读取 {sessions.channel_files} 份 ODB · 启动 {sessions.channel_launches} 次")

    jobs = [
        {
            "comparison_group": group.name,
            "selected_sequence_indices": prepared[path]["selected_sequence_indices"],
            "range_scan": prepared[path]["range_scan"],
        }
        for path in members
    ]
    group_ranges = aggregate_group_ranges(jobs).get(group.name, {})
    animation_ranges = aggregate_group_animation_ranges(jobs).get(group.name, {})
    _apply_legend_overrides(group_ranges, group.legend_overrides, group.name)
    _apply_legend_overrides(animation_ranges, group.legend_overrides, group.name)
    selection = plan.options.selection
    if selection is not None:
        group_ranges = {k: v for k, v in group_ranges.items() if k in selection["staticFields"]}
        animation_ranges = {k: v for k, v in animation_ranges.items() if k in selection["animationFields"]}
    # A live limit may rise during this group. Leave the normal four-worker
    # path intact for single members, stills, mm sizes and serial dispatchers.
    may_overlap = (
        len(members) > 1 and (activity.maximum if activity else workers) > 1
        and (selection is None or selection["animationFields"])
        and plan.options.settings.get("image_size_unit", "px") == "px"
    )
    extra_finalizer = threading.Lock() if may_overlap else None
    result_roots = {result_root_for_odb(path) for path in members}
    with run_io(), io_span("legendPublish"):
        for result_root in result_roots:
            legends_path = (
                result_root
                / "_批次记录"
                / group_batch_id
                / "comparison_group_legends.json"
            )
            save_json(
                legends_path,
                {
                    group.group_id: {
                        "name": group.name,
                        "members": [str(path) for path in members],
                        "frame_selection": {str(path): prepared[path]["frame_selection"] for path in members},
                        "ranges": group_ranges,
                        "animation_ranges": animation_ranges,
                    }
                },
            )
            ensure_windows_hidden(legends_path)

    def extract_one(path: Path) -> str:
        with run_io(path):
            retained = member_sessions.get(path)
            if len(members) == 1 or (retained is not None and retained.active):
                return extract_member(path, retained)
            with _cae_for_member(plan.options, controller, single=False) as cae:
                return extract_member(path, cae)

    def extract_member(path: Path, cae: MemberCae | None) -> str:
        def timed(name):
            return activity.timed(name, member=path) if activity else nullcontext()

        check_cancelled()
        result_root = result_root_for_odb(path)
        output_dir = (
            result_root / "未分组" / group_batch_id / safe_folder_name(path.stem)
            if group.standalone
            else result_root
            / safe_folder_name(group.name)
            / group_batch_id
            / safe_folder_name(path.stem)
        )
        payload = copy.deepcopy(prepared[path]["payload"])
        if payload["frame_mode"] == "last":
            # Keep the requested mode in the queue and group receipt. Use
            # the exact resolved single-frame request for the existing CAE
            # camera, section targets and numeric/render cache identities.
            (last_index,) = payload["selected_sequence_indices"]
            payload.update(frame_mode="manual", manual_sequence_expression=str(last_index))
        elif payload["frame_mode"] == "manual":
            # Keep the original expression for validation and queue editing.
            # Numeric and image keys should depend on the resolved selection.
            payload["manual_sequence_expression"] = canonical_manual_expression(payload["selected_sequence_indices"])
        payload["output_dir"] = str(output_dir)
        payload["comparison_group"] = group.name
        payload["legend_ranges"] = group_ranges
        payload["animation_legend_ranges"] = animation_ranges
        numeric_snapshot = numeric_config_snapshot(payload)
        numeric_hash = stable_config_hash(numeric_snapshot)
        source = prepared[path]["source"]
        fingerprint = source.fingerprint
        config_path = output_dir / "job_config.json"

        extracted = False
        selective_data = selection is not None and selection["data"] != ["FULL"]

        def run_numeric(config):
            with timed("numericWorker"):
                run_job(
                    plan.options.abaqus_command, config,
                    (lambda line: tagged(path, line)) if log else None, controller, cae,
                )

        def extract(config):
            nonlocal extracted
            extracted = True
            if not selective_data:
                run_numeric(config)
                return
            scan = prepared[path]["range_scan"]
            tables = ENGINEERING.keys() & set(selection["data"])
            if not tables:
                return write_selected(config.parent, payload, scan, defer_metadata=True)
            skip_sections = tables <= {"REBAR", "LOAD_SHARING"}
            if not skip_sections:
                full = full_numeric_source(
                    source, result_root, abaqus_version, numeric_snapshot,
                    {ENGINEERING[key][1] for key in tables}, check_cancelled,
                )
                if full:
                    raw, manifest = full
                    metadata = write_selected(config.parent, payload, scan, raw, manifest=manifest, defer_metadata=True)
                    check_cancelled()
                    require_odb_identity(path, source)
                    extracted = False
                    tagged(path, "从已校验的完整数值结果提取所选工程表，跳过截面力重算")
                    return metadata
            # All requested tables share the same verified pre-scan clock.
            # Private load channels stay out of the published data selection.
            with tempfile.TemporaryDirectory(dir=config.parent, prefix=".derived-") as raw:
                work = Path(raw)
                if tables == {"LOAD_SHARING"}:
                    tagged(path, "用预扫描的加载点和接触历程计算荷载分担，无需再次打开 ODB")
                    with timed("derive"):
                        derive_sharing(work, payload, scan)
                    check_cancelled()
                    return write_selected(config.parent, payload, scan, work, defer_metadata=True)
                with timed("numericLookup"):
                    previous = selected_numeric_source(
                        source, result_root, abaqus_version, payload, scan, check_cancelled,
                    )
                if previous:
                    folder, manifest = previous
                    sharing_dir = None
                    if "LOAD_SHARING" in tables:
                        # The previous edition need not contain the private
                        # reaction/contact channels required for this report.
                        with timed("derive"):
                            derive_sharing(work, payload, scan)
                        sharing_dir = work
                        check_cancelled()
                        tagged(path, "按本次预扫描的加载点和接触历程计算荷载分担")
                    metadata = write_selected(
                        config.parent, payload, scan, folder, manifest=manifest,
                        sharing_dir=sharing_dir, defer_metadata=True,
                    )
                    check_cancelled()
                    require_odb_identity(path, source)
                    extracted = False
                    names = "、".join(sorted(tables - {"LOAD_SHARING"}))
                    tagged(path, f"复用已校验的自选工程表 {names}，跳过工程表原始场重读")
                    return metadata
                job = json.loads(config.read_bytes())
                job["output_dir"] = str(work)
                prepare_section_request(job, scan)
                tagged(path, "复用预扫描时间轴，按工程表所需帧读取原始场")
                if skip_sections:
                    tagged(path, "所选工程表无需轴力或弯矩，跳过截面力计算")
                write_worker_request(work / "job_config.json", job)
                run_numeric(work / "job_config.json")
                check_cancelled()
                with _finalize_slot(finalizer_lock, check_cancelled, timed), timed("derive"):
                    receipt = finalize_engineering_tables(work, job, scan)
                    if "LOAD_SHARING" in tables:
                        check_cancelled()
                        tagged(path, "荷载分担复用预扫描的全程加载点和接触历程")
                        derive_sharing(work, payload, scan, engineering_receipt=receipt)
                check_cancelled()
                return write_selected(config.parent, payload, scan, work, defer_metadata=True)

        def finalize(folder):
            with _finalize_slot(finalizer_lock, check_cancelled, timed), timed("numericFinalize"):
                if selective_data:
                    finalize_selected(folder)
                else:
                    finalize_numeric_output(folder)

        shared_data_dir = prepare_numeric_asset(
            source, payload=payload, result_root=result_root, cache_root=cache_root,
            abaqus_version=abaqus_version, numeric_hash=numeric_hash, numeric_snapshot=numeric_snapshot,
            extract=extract, finalize=finalize, check_cancelled=check_cancelled, log=lambda text: tagged(path, text),
            timed=timed,
        )
        if activity and not extracted:
            activity.hit(path)
        if log:
            log(f"INDEX_SHARED_DATA|{shared_data_dir}")
            if not selective_data or "LOAD_SHARING" in selection["data"]:
                metadata = json.loads((shared_data_dir / "metadata.json").read_bytes())
                if warning := sharing_warning(metadata.get("load_sharing_coverage")):
                    tagged(path, warning)
        check_cancelled()
        require_odb_identity(Path(path), source)
        payload["source_output_dir"] = str(shared_data_dir)
        payload["render_outputs"] = render_requested = bool(
            selection is None or selection["staticFields"] or selection["animationFields"]
        )
        payload["require_fixed_legends"] = not group.standalone
        if render_requested and selection and payload["frame_mode"] == "manual":
            # Only genuine custom renders opt in. Subsets of a full export
            # also receive output_selection, but keep the full export camera.
            payload["manual_view_basis"] = MANUAL_VIEW_BASIS
        if not group.standalone:
            payload["legend_scan_sequences"] = member_legend_coverage(prepared[path]["range_scan"])
        payload["render_request_id"] = uuid4().hex
        check_cancelled()
        pending_marker = output_dir / INCOMPLETE_OUTPUT_MARKER
        with timed("groupPublish"):
            save_json(pending_marker, {"status": "incomplete", "odb_path": str(path), "batch_id": group_batch_id})
            save_json(config_path, payload)
        settings = payload["settings"]
        manifest = None
        renderer = None
        if render_requested:
            renderer = RenderCache(cache_root, source, abaqus_version, payload, lambda text: tagged(path, text))
            if not plan.options.force_rescan:
                with timed("renderLookup"):
                    manifest = renderer.restore(
                        check_cancelled, reuse_matching_groups=plan.options.reuse_matching_group_images,
                    )
        def draw(request_path, request):
            chosen = request.get("output_selection")
            if request_path != config_path:
                tagged(path, "本次重绘 · 静图 " + ("、".join(chosen["staticFields"]) or "无")
                       + " · 动画 " + ("、".join(chosen["animationFields"]) or "无"))
            else:
                tagged(path, f"按对比组渲染所选图像，组={group.name}")

            report_frame = None
            if activity and "unavailable_fields" in request and (not chosen or chosen["animationFields"]):
                # Use the same timeline and exclusions as the final receipt.
                # A partial redraw counts only fields still requiring CAE.
                count = len(prepared[path]["range_scan"]["frame_catalog"])
                report_frame = activity.frame_reporter(path, animation_frame_totals(request, count))

            def run_render(config_file, stream, *, session=None):
                stream.on_frame = report_frame
                render_group_contours(
                    plan.options.abaqus_command, config_file, stream.receive, controller, session,
                    notify_frames=stream.future is not None or report_frame is not None,
                )

            # An existing CAE owns one slot. Give its pipe to exactly one
            # renderer, even when two workers are admitted for this model.
            reuse = partial(run_render, session=cae) if cae is not None and cae.active else None
            with render_frames(
                request_path, request, run_render, check_cancelled, lambda text: tagged(path, text),
                timed, parallelism=workers, can_split=lambda: can_share_model(plan.options, members, activity),
                reuse_render=reuse, keep_animation_frames=selection is None,
            ) as prepared_gifs:
                check_cancelled()
                require_odb_identity(Path(path), source)
                with _render_slot(
                    finalizer_lock, extra_finalizer, prepared_gifs, check_cancelled, timed
                ) as worker_cap, timed("renderFinalize"):
                    return finalize_render_output(
                        output_dir, int(settings.get("animation_fps", 5)), render_config=request,
                        check_cancelled=check_cancelled, log=lambda text: tagged(path, text),
                        duration_seconds=settings.get("animation_duration_seconds"),
                        export_white_background_png=bool(settings.get("export_white_background_png", True)),
                        export_transparent_background_png=bool(settings.get("export_transparent_background_png", True)),
                        prepared=prepared_gifs,
                        worker_cap=worker_cap,
                        **({"publish_manifest": False} if request_path != config_path else {}),
                        **({"keep_animation_frames": True} if selection is None and chosen else {}),
                    )

        fresh_render = render_requested and manifest is None
        drawn = None
        if fresh_render:
            mixed = None
            if not plan.options.force_rescan:
                mixed = render_by_field(
                    renderer, draw, check_cancelled, timed, include_peers=plan.options.reuse_matching_group_images,
                    conversion_slot=partial(_render_slot, finalizer_lock, extra_finalizer, None, check_cancelled, timed),
                )
            if mixed is None:
                manifest = draw(config_path, payload)
            else:
                manifest, drawn = mixed
                fresh_render = drawn is not None
        elif not render_requested:
            tagged(path, "只输出数据，跳过图像渲染和 GIF 编码")
            with timed("groupPublish"):
                save_json(output_dir / "render_postprocess_manifest.json",
                          {"files": {}, "dataOnly": True, "outputSelection": selection})
        if cae is not None:
            # A cache hit can skip the drawing command altogether.
            cae.close()
        if manifest:
            costs = manifest.get("processing_ms", {})
            if "gifEncode" in costs:
                wall = f"GIF 实际用时 {costs['gifWall']} ms · " if "gifWall" in costs else ""
                if "gifStreamFrames" in costs:
                    wall = (f"同步编码 {costs['gifStreamFrames']} 帧 · 渲染后等候 {costs['gifDrain']} ms · "
                            f"GIF 收尾 {costs['gifWall']} ms · ")
                if costs.get("gifCheckedAhead") or costs.get("transparentAhead"):
                    wall += f"提前校验 {costs['gifCheckedAhead']} 个 GIF"
                    if costs.get("gifCheckedLive"):
                        wall += f"（其中 {costs['gifCheckedLive']} 个边写边校验）"
                    wall += f" · 提前制作 {costs['transparentAhead']} 张透明图 · "
                if costs.get("whiteAhead"):
                    wall += f"提前制作 {costs['whiteAhead']} 张白底图 · "
                tagged(path, f"图像整理 · PNG 准备 {costs['pngPrepare']} ms · {wall}"
                             f"GIF 编码累计 {costs['gifEncode']} ms · 动画校验累计 {costs['gifVerify']} ms · "
                             f"清单与清理 {costs['cleanupAndInventory']} ms")
            elif "copyAndVerify" in costs:
                tagged(path, f"图像整理 · 复制与校验 {costs['copyAndVerify']} ms · GIF 改速与校验 {costs['gifRetimeAndVerify']} ms")
            timings = manifest["animation_timing"]["fields"].values()
            for frames, seconds in sorted({(item["source_frames"], item["seconds"]) for item in timings}):
                tagged(path, f"GIF · {frames} 个源帧 · {seconds:g} 秒/轮 · 平均 {frames / seconds:.2f} 帧/秒")
        check_cancelled()
        require_odb_identity(path, source)
        with timed("groupPublish"):
            write_group_member_manifest(
                output_dir,
                asset_dir=shared_data_dir,
                comparison_group=group.name,
                odb_path=path,
                content_fingerprint=fingerprint,
                numeric_config_hash=numeric_hash,
            )
        check_cancelled()
        require_odb_identity(path, source)
        if fresh_render and manifest:
            renderer.remember(drawn)
            check_cancelled()
            require_odb_identity(path, source)
        if renderer is not None and renderer.converted:
            renderer.remember_conversions(check_cancelled)
            check_cancelled()
            require_odb_identity(path, source)
        pending_marker.unlink()
        if log:
            log(f"INDEX_INCREMENTAL|{output_dir}")
        tagged(path, f"完成组输出：{output_dir}")
        return str(output_dir)

    outputs_by_path: dict[Path, str] = {}
    progress(48, f"对比组 {group.name} · 开始提取与渲染")
    if activity:
        activity.begin("提取与渲染", len(members))

    def receive_output(path, future):
        outputs_by_path[path] = future.result()
        progress(
            48 + round(52 * len(outputs_by_path) / len(members)),
            f"对比组 {group.name} · 提取 {len(outputs_by_path)}/{len(members)} · {path.name}",
        )

    dispatch(members, workers, controller, "odb-extract", lambda _, path: extract_one(path),
             receive_output, on_start=idle.resume, on_poll=idle.poll)
    check_cancelled()
    # Worker completion order and filename sorting must not replace the user's order.
    return [outputs_by_path[path] for path in members]


__all__ = [
    "PostprocessGroup",
    "PostprocessJob",
    "PostprocessOptions",
    "PostprocessPlan",
    "analyze_postprocess_inputs",
    "execute_postprocess_plan",
    "safe_folder_name",
    "suggested_job_from_scan",
]
