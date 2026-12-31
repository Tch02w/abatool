from __future__ import annotations

import hashlib
import json
import tempfile
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Iterable, Mapping, NamedTuple

from modules.common.json_io import json_file_lock
from modules.submitter.cpu_policy import logical_cpu_count

from .cache import (
    CACHE_SCHEMA_VERSION,
    invalidate_content_fingerprint,
    load_json_cache,
    odb_file_metadata,
    quick_odb_fingerprint,
    save_json_cache,
    stable_config_hash,
)
from .compatibility_results import ordered_compatibility_rows
from .config import abaqus_script, save_json, write_worker_request
from .parallel_activity import dispatch
from .process_runner import (
    LogCallback,
    ProcessCancelled,
    ProcessController,
    run_process,
)
from .process_runner import (
    is_process_startup_noise as is_process_startup_noise,
)
from .process_runner import (
    render_group_contours as render_group_contours,
)
from .process_runner import (
    run_job as run_job,
)
from .process_runner import (
    scan_field_ranges as scan_field_ranges,
)
from .runner_parallel import MultiProcessController
from .scan_sessions import ScanSessions
from .scan_timing import scan_io_summary, scan_summary, scan_timer
from .source_identity import (
    OdbSourceChangedError,
    OdbSourceIdentity,
    capture_odb_identity,
    discovery_stamp,
    require_odb_identity,
)

ScanEvent = Callable[[Path, str, str, dict | None], None]


def analysis_warning(catalog: Mapping[str, Any]) -> str:
    """Only explicit Abaqus termination codes warrant a partial-analysis warning."""
    return {
        "JOB_STATUS_TERMINATED_BY_EXTERNAL_REQUEST": "原求解未完成（外部终止），仅提取已有帧",
        "JOB_STATUS_EXITED_WITH_ERROR": "原求解未完成（出错退出），仅提取已有帧",
    }.get(catalog.get("jobStatus"), "")


def _load_json_report(path: Path) -> dict:
    """Read reports produced by Abaqus across Chinese Windows encodings."""

    payload = path.read_bytes()
    decode_errors: list[UnicodeDecodeError] = []
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            return json.loads(payload.decode(encoding))
        except UnicodeDecodeError as error:
            decode_errors.append(error)
    if decode_errors:
        raise decode_errors[0]
    raise ValueError(f"无法读取 Abaqus JSON 报告：{path}")


class UpgradeBatchController:
    """Stop scheduling upgrades without terminating an active ODB upgrade."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._processes: set[Any] = set()
        self._stop_requested = False

    @property
    def stop_requested(self) -> bool:
        with self._lock:
            return self._stop_requested

    @property
    def cancel_requested(self) -> bool:
        # ``run_process`` must never treat a safely finishing upgrade as killed.
        return False

    @property
    def active_count(self) -> int:
        with self._lock:
            return sum(process.poll() is None for process in self._processes)

    def attach(self, process) -> None:
        with self._lock:
            self._processes.add(process)

    def detach(self, process) -> None:
        with self._lock:
            self._processes.discard(process)

    def cancel(self) -> None:
        with self._lock:
            self._stop_requested = True


def _scan_source_errors(
    paths: Iterable[Path],
    identities: Mapping[Path, OdbSourceIdentity],
    scan_event: ScanEvent | None,
) -> list[str]:
    """Invalidate every changed row, even when a different worker stopped the batch."""
    errors = []
    for path in paths:
        try:
            require_odb_identity(path, identities[path])
        except OdbSourceChangedError as error:
            if scan_event:
                scan_event(path, "failed", str(error), None)
            errors.append(str(error))
    return errors


def _same_scan_report(output: Path, payload: dict, check) -> bool:
    """Compare exact save_json_mapping bytes without allocating a second catalog."""
    if not output.is_file() or output.is_symlink():
        return False
    with output.open("rb") as existing:
        block = bytearray()
        for part in json.JSONEncoder(ensure_ascii=False, indent=2).iterencode(payload):
            block.extend(part.encode("utf-8"))
            if len(block) >= 65536:
                check()
                if existing.read(len(block)) != block:
                    return False
                block.clear()
        block.extend(b"\n")
        return existing.read(len(block) + 1) == block


def _publish_scan_report(output, report, payload, returned, identities, scan_event, controller, *, explicit):
    """Publish only after the final source check, even on a byte-for-byte match."""
    def check():
        if controller is not None and controller.cancel_requested:
            raise ProcessCancelled("ODB structure scan cancelled")

    def verify():
        errors = _scan_source_errors(returned, identities, scan_event)
        if errors:
            raise OdbSourceChangedError("\n".join(errors))
        check()

    wait = check if controller is not None else None
    try:
        if explicit and not payload.get("cancelled"):
            check()
            if output.is_file():
                with json_file_lock(output, check_wait=wait):
                    if _same_scan_report(output, payload, check):
                        verify()
                        return True
            # Never hold the shared report lock while syncing a new private file.
            save_json(report, payload)
        with json_file_lock(output, check_wait=wait):
            verify()
            if not payload.get("cancelled"):
                report.replace(output)
        return False
    except ProcessCancelled:
        payload["cancelled"] = True
        return False


def scan_folder(
    abaqus_command: str,
    odb_folder: Path,
    cache_dir: Path,
    log: LogCallback | None = None,
    controller: ProcessController | MultiProcessController | None = None,
    selected_paths: Iterable[Path | str] | None = None,
    parallel_workers: int = 1,
    force_rescan: bool = False,
    abaqus_version: str = "",
    *,
    source_identities: Mapping[Path, OdbSourceIdentity] | None = None,
    scan_event: ScanEvent | None = None,
    parameters_only: bool = False,
    counts_only: bool = False,
    assembly_only: bool = False,
) -> dict:
    """Publish a structure report only after checking every source against its original identity."""
    if assembly_only and not counts_only:
        raise ValueError("装配级预检查需要读取分析步帧数")
    if counts_only and not parameters_only:
        raise ValueError("仅快速读取支持延后读取帧时间")
    if parameters_only and selected_paths is None:
        raise ValueError("快速读取需要明确指定 ODB")
    cache_dir.mkdir(parents=True, exist_ok=True)
    folder = odb_folder.resolve()
    selected = (
        [path.resolve() for path in sorted(folder.iterdir()) if path.suffix.lower() == ".odb" and path.is_file()]
        if selected_paths is None
        else [Path(value).resolve() for value in selected_paths]
    )
    activity = getattr(controller, "activity", None)
    if activity and selected_paths is not None:
        activity.begin("结构读取", len(selected))
        original_event = scan_event

        def record(path, status, message, item):
            if status != "running":
                activity.report(path, status)
            if original_event:
                original_event(path, status, message, item)

        scan_event = record
    timed = scan_timer(controller if selected_paths is not None else None)
    with timed("scanIdentity"):
        identities = {}
        unavailable = []
        for path in selected:
            if scan_event and controller is not None and controller.cancel_requested:
                raise ProcessCancelled("ODB structure scan cancelled")
            if source_identities is None:
                try:
                    identities[path] = capture_odb_identity(path)
                except (OSError, OdbSourceChangedError) as error:
                    if not scan_event:
                        raise
                    message = f"无法确认 ODB 来源：{path}，{error}"
                    scan_event(path, "failed", message, None)
                    unavailable.append(message)
            else:
                expected = source_identities.get(path)
                if expected is None or expected.path != path:
                    raise OdbSourceChangedError(f"ODB 路径与预检查时不一致：{path}")
                identities[path] = expected

    # Even two simultaneous scans of the same paths must have separate worker files.
    with tempfile.TemporaryDirectory(dir=cache_dir, prefix=".odb-scan-") as directory:
        scratch = Path(directory).resolve()
        report = scratch / "scan_report.json"
        if selected_paths is None:
            # Keep the legacy whole-folder single-process scan and partial cancellation report.
            try:
                run_process(
                    [abaqus_command, "python", str(abaqus_script("scan_odb.py")),
                     "--folder", str(folder), "--output", str(report)],
                    scratch, log, controller,
                )
            except ProcessCancelled:
                if not report.is_file():
                    raise
                payload = _load_json_report(report)
                payload["cancelled"] = True
            else:
                payload = _load_json_report(report)
        else:
            workers = max(1, min(int(parallel_workers), logical_cpu_count()))
            payload = _scan_selected_paths_parallel(
                abaqus_command, folder, cache_dir, scratch, list(identities), workers, log, controller,
                identities=identities, force_rescan=force_rescan, version=str(abaqus_version or abaqus_command),
                scan_event=scan_event, parameters_only=parameters_only, counts_only=counts_only,
                assembly_only=assembly_only,
            )
            if unavailable:
                unavailable.extend(_scan_source_errors(identities, identities, scan_event))
                raise OdbSourceChangedError("\n".join(unavailable))

        rows = payload.get("odbs") if isinstance(payload, dict) else None
        if not isinstance(rows, list) or not all(
            isinstance(row, dict) and isinstance(row.get("path"), str) for row in rows
        ):
            raise RuntimeError(f"ODB 结构扫描报告格式错误：{folder}")
        # Explicit rows already use the original absolute path. Re-resolving a
        # replaced link here would bypass the per-row source checks below.
        returned = [Path(row["path"]) for row in rows]
        if selected_paths is None:
            returned = [path.resolve() for path in returned]
        if (not set(returned).issubset(selected)
                or (not payload.get("cancelled") and sorted(returned) != sorted(selected))):
            raise RuntimeError(f"扫描结果与请求的 ODB 列表不一致：{folder}")
        output = cache_dir / ("parameters_report.json" if parameters_only else "scan_report.json")
        if counts_only:
            output = cache_dir / ("assembly_counts_report.json" if assembly_only else "parameter_counts_report.json")
        with timed("scanPublish"):
            unchanged = _publish_scan_report(
                output, report, payload, returned, identities, scan_event, controller,
                explicit=selected_paths is not None,
            )
    if selected_paths is not None and log:
        if activity and not payload.get("cancelled"):
            stage = activity.snapshot()["stages"][-1]
            log(scan_summary(stage, unchanged))
            if detail := scan_io_summary(stage):
                log(detail)
        for row in rows:
            warning = analysis_warning(row.get("structure_catalog") or {})
            if warning:
                log(f"[{Path(row['path']).name}] {warning}")
        log(f"SCAN_FINISHED|{len(rows)}|{len(selected)}")
    return payload


def _has_assembly_counts(row: dict) -> bool:
    """Cross-check the exact assembly names, kinds and counts consumed by job_scan_issues."""
    catalog = row.get("structure_catalog")
    if not isinstance(catalog, dict) or catalog.get("schemaVersion") != 1:
        return False
    # A richer cached report may predate the assembly scope. Only trust it
    # when the step summary agrees with its own frame list or frame counts.
    steps, labels, summary = catalog.get("steps"), row.get("steps"), row.get("step_details")
    if (not all(isinstance(value, list) for value in (steps, labels, summary))
            or not len(steps) == len(labels) == len(summary)):
        return False
    for step, name, item in zip(steps, labels, summary, strict=True):
        if (not isinstance(step, dict) or not isinstance(item, dict) or not isinstance(name, str)
                or name != step.get("name") or name != item.get("name")):
            return False
        frames = step.get("frames")
        count = step.get("frameCount") if catalog.get("frameAvailability") else (
            len(frames) if isinstance(frames, list) else None
        )
        if type(count) is not int or type(item.get("frame_count")) is not int or count != item["frame_count"]:
            return False
    if len(set(labels)) != len(labels):
        return False
    regions, details = catalog.get("regions"), row.get("set_details")
    if not isinstance(regions, list) or not isinstance(details, dict):
        return False
    names = {"node_set": [], "element_set": []}
    for region in regions:
        if not isinstance(region, dict):
            return False
        if region.get("scope") != "assembly":
            if catalog.get("scope") == "assembly" or region.get("scope") != "instance":
                return False
            continue
        name, kind = region.get("name"), region.get("kind")
        if not isinstance(name, str) or kind not in ("node_set", "element_set"):
            return False
        names[kind].append(name)
        count = region.get("nodeCount" if kind == "node_set" else "elementCount")
        detail = details.get(name)
        if type(count) is not int or count < 0 or not isinstance(detail, dict):
            return False
        size = detail.get("node_count" if kind == "node_set" else "element_count")
        if type(size) is not int or size != count:
            return False
    return all(
        len(values) == len(set(values)) and sorted(values) == row.get("assembly_" + kind + "s")
        for kind, values in names.items()
    )


def _matches_structure_report(row: dict, scope: str) -> bool:
    """Do not treat a missing frame count or an unread timeline as zero frames."""
    catalog = row.get("structure_catalog", {})
    if not isinstance(catalog, dict):
        return False
    if scope not in ("counts", "assembly"):
        return catalog.get("scope", "full") == scope and "frameAvailability" not in catalog
    expected = "assembly" if scope == "assembly" else "parameters"
    if (catalog.get("schemaVersion") != 1 or catalog.get("scope") != expected
            or catalog.get("frameAvailability") != "counts_only"):
        return False
    names, steps = row.get("steps"), catalog.get("steps")
    if not isinstance(names, list) or not isinstance(steps, list) or len(names) != len(steps):
        return False
    details = []
    for name, step in zip(names, steps, strict=True):
        if (not isinstance(step, dict) or not isinstance(name, str) or step.get("name") != name
                or "frames" in step or type(step.get("frameCount")) is not int
                or not 0 <= step["frameCount"] <= 2_147_483_647):
            return False
        details.append({"name": name, "frame_count": step["frameCount"]})
    if row.get("step_details") != details:
        return False
    return scope != "assembly" or _has_assembly_counts(row)


def _scan_selected_paths_parallel(
    abaqus_command: str,
    odb_folder: Path,
    cache_dir: Path,
    scratch: Path,
    selected_paths: list[Path],
    workers: int,
    log: LogCallback | None,
    controller: ProcessController | MultiProcessController | None,
    *,
    identities: Mapping[Path, OdbSourceIdentity],
    force_rescan: bool,
    version: str,
    scan_event: ScanEvent | None = None,
    parameters_only: bool = False,
    counts_only: bool = False,
    assembly_only: bool = False,
) -> dict:
    """Cache each verified result independently, without exposing a partial batch report."""
    total = len(selected_paths)
    scan_snapshot = {
        "scanner": "scan_odb",
        "structure_catalog_version": 2,  # Includes the source solver status.
        "schema_version": CACHE_SCHEMA_VERSION,
    }
    scopes = [(stable_config_hash(scan_snapshot), "full")]
    if parameters_only:
        scan_snapshot["scope"] = "parameters"
        scopes.append((stable_config_hash(scan_snapshot), "parameters"))
        if counts_only:
            scan_snapshot["frame_availability"] = "counts_only"
            scopes.append((stable_config_hash(scan_snapshot), "counts"))
        if assembly_only:
            scan_snapshot["scope"] = "assembly"
            scopes.append((stable_config_hash(scan_snapshot), "assembly"))
        if log:
            prefix = "本次强制重扫" if force_rescan else "优先使用已有结构，缺少缓存时快速读取"
            detail = "分析步、帧数和集合，提取时读取实际时间" if counts_only else "分析步、帧时间和集合"
            if assembly_only:
                detail = "分析步、帧数和装配级集合，提取时读取实际时间"
            log(f"{prefix} · {detail}。运行时核对所选变量，浏览时补全场输出目录。")
    config_hash, requested_scope = scopes[-1]
    results: dict[Path, dict] = {}
    misses: list[Path] = []
    failures: list[str] = []

    def enrich(path: Path, item: dict) -> dict:
        identity = identities[path]
        return dict(
            item, path=str(path), odb_path=str(path), content_fingerprint=identity.fingerprint,
            file_size=identity.size, mtime_ns=identity.mtime_ns,
            source_stamp=discovery_stamp(identity.device, identity.file_id, identity.size, identity.mtime_ns),
        )

    def check_wait():
        if controller is not None and controller.cancel_requested:
            raise ProcessCancelled("ODB structure scan cancelled")

    timed = scan_timer(controller)
    with timed("scanLookup"):
        for path in selected_paths:
            if controller is not None and controller.cancel_requested:
                break
            identity = identities[path]
            cached = None
            if not force_rescan:
                # A full catalog also satisfies a parameter request, never the reverse.
                for key, scope in scopes:
                    candidate = load_json_cache(
                        cache_dir, "initial", identity.fingerprint, version, key,
                        source_identity=identity, verify_snapshot=scope != "full",
                        check_wait=check_wait if controller is not None else None,
                    )
                    if not candidate or candidate.get("error"):
                        continue
                    if not _matches_structure_report(candidate, scope):
                        continue
                    if assembly_only and scope != "assembly" and not _has_assembly_counts(candidate):
                        continue
                    cached = candidate
                    break
            if cached is None:
                misses.append(path)
                if log:
                    log(f"CACHE_MISS|initial|{path.name}")
                continue
            try:
                require_odb_identity(path, identity)
            except OdbSourceChangedError as error:
                if scan_event:
                    scan_event(path, "failed", str(error), None)
                failures.append(str(error))
                continue
            results[path] = enrich(path, cached)
            if scan_event:
                scan_event(path, "cached", "已复用结构缓存", results[path])
            if log:
                log(f"CACHE_HIT|initial|{path.name}|{identity.fingerprint[:12]}")

    cached_count = len(results)
    if log:
        log(f"SCAN_DISCOVERED|{total}")
        for done, path in enumerate((path for path in selected_paths if path in results), 1):
            log(f"SCAN_DONE|{done}|{total}|{path.name}")

    def scan_one(index: int, path: Path) -> dict:
        if controller is not None and controller.cancel_requested:
            raise ProcessCancelled("Process cancelled by user")
        job_dir = scratch / f"{index:04d}"
        job_dir.mkdir()
        selection_path = job_dir / "scan_selection.json"
        result_path = job_dir / "scan_report.json"
        write_worker_request(selection_path, {"folder": str(odb_folder), "paths": [str(path)]})
        if log:
            log(f"SCAN_START|{cached_count + index}|{total}|{path.name}")

        def child_log(message: str) -> None:
            if log and not message.startswith("SCAN_") and not message.startswith('{"output"'):
                log(f"[{path.name}] {message}")

        identity = identities[path]
        timed = scan_timer(controller, member=path)
        with timed("scanBeforeRead"):
            require_odb_identity(path, identity)
        with timed("scanWorker"):
            if sessions is not None:
                sessions.run(job_dir, child_log)
            else:
                run_process(
                    [
                        abaqus_command, "python", str(abaqus_script("scan_odb.py")),
                        "--folder", str(odb_folder), "--output", str(result_path),
                        "--selection", str(selection_path),
                        *(["--parameters-only"] if parameters_only else []),
                        *(["--frame-counts"] if counts_only else []),
                        *(["--assembly-only"] if assembly_only else []),
                    ],
                    job_dir, child_log, controller,
                )
        with timed("scanValidate"):
            require_odb_identity(path, identity)
            odbs = _load_json_report(result_path).get("odbs", [])
            if (not isinstance(odbs, list) or len(odbs) != 1 or not isinstance(odbs[0], dict)
                    or not isinstance(odbs[0].get("path"), str) or Path(odbs[0]["path"]).resolve() != path):
                raise RuntimeError(f"ODB 扫描未返回匹配的唯一结果：{path}")
            item = enrich(path, odbs[0])
            if not item.get("error") and not _matches_structure_report(item, requested_scope):
                raise RuntimeError(f"ODB 结构报告的读取范围与请求不一致：{path}")
        if not item.get("error"):
            with timed("scanCacheWrite"):
                save_json_cache(
                    cache_dir, "initial", path, identity.fingerprint, version, item,
                    config_hash=config_hash, config_snapshot=scan_snapshot, source_identity=identity,
                    check_wait=check_wait if controller is not None else None,
                )
        return item

    workers = min(workers, max(len(misses), 1))
    cancelled = False
    hard_error = None
    def started(path):
        if scan_event:
            scan_event(path, "running", "正在读取 ODB 结构", None)

    def received(path, future):
        nonlocal cancelled, hard_error
        try:
            item = future.result()
        except ProcessCancelled:
            cancelled = True
            return False
        except OdbSourceChangedError as error:
            if scan_event:
                scan_event(path, "failed", str(error), None)
            failures.append(str(error))
            return
        except Exception as error:
            if scan_event:
                scan_event(path, "failed", str(error), None)
            if hard_error is None:
                hard_error = error
                if controller is not None:
                    controller.cancel()
            return False
        results[path] = item
        if scan_event:
            error_text = item.get("error")
            scan_event(path, "failed" if error_text else "succeeded", error_text or "已读取结构", item)
        if log:
            log(f"SCAN_DONE|{len(results)}|{total}|{path.name}")
        if sessions is not None:
            sessions.retire_excess()

    sessions = None
    if counts_only and len(misses) > workers and isinstance(controller, MultiProcessController):
        sessions = ScanSessions(abaqus_command, odb_folder, scratch, controller, assembly_only=assembly_only)
    try:
        dispatch(misses, workers, controller, "odb-initial-scan", scan_one, received, on_start=started)
    finally:
        if sessions is not None:
            sessions.close()
    if failures or hard_error is not None:
        if scan_event:
            failures.extend(_scan_source_errors(results, identities, scan_event))
        if hard_error is not None:
            raise hard_error
        raise OdbSourceChangedError("\n".join(failures))

    ordered = [results[path] for path in selected_paths if path in results]
    return {
        "folder": str(odb_folder),
        "discovered_count": total,
        "odb_count": total,
        "completed_count": len(ordered),
        "cancelled": cancelled or bool(controller is not None and controller.cancel_requested),
        "selected_paths": [str(path) for path in selected_paths],
        "odbs": ordered,
        "parallel_workers": workers,
        "cache_root": str(cache_dir),
        "cache_hits": cached_count,
    }


def _unique_sibling_path(source_path: Path, suffix: str) -> Path:
    source = source_path.resolve()
    base = source.with_name(f"{source.stem}{suffix}.odb")
    if not base.exists():
        return base
    for index in range(2, 10000):
        candidate = source.with_name(f"{source.stem}{suffix}-{index}.odb")
        if not candidate.exists():
            return candidate
    raise RuntimeError(f"无法生成唯一 ODB 文件名：{source}")


def upgrade_backup_path(source_path: Path) -> Path:
    """Return a non-existing ``-old`` backup path next to the source ODB."""

    return _unique_sibling_path(source_path, "-old")


def upgrade_temporary_path(source_path: Path, release: str = "2025") -> Path:
    """Return a temporary ODB path used before the validated file swap."""

    return _unique_sibling_path(source_path, f"-upgrading-{release}")


def upgrade_target_path(source_path: Path, release: str = "2025") -> Path:
    """Backward-compatible name for the old-ODB backup destination."""

    del release
    return upgrade_backup_path(source_path)


class _CompatibilityFileStamp(NamedTuple):
    device: int
    inode: int
    size: int
    mtime_ns: int


def _compatibility_file_stamp(path: Path) -> _CompatibilityFileStamp | None:
    try:
        state = path.stat()
    except FileNotFoundError:
        return None
    return _CompatibilityFileStamp(state.st_dev, state.st_ino, state.st_size, state.st_mtime_ns)


def _check_uncached_odbs(
    command: str,
    paths: list[Path],
    cache_dir: Path,
    log: LogCallback | None,
    controller: ProcessController | None,
    cache_hits: int,
) -> list[dict[str, Any]]:
    # Only the host publishes the combined report. A killed worker can leave
    # bytes in its own directory but cannot remove or truncate the previous result.
    with tempfile.TemporaryDirectory(dir=cache_dir, prefix=".odb-check-") as directory:
        work = Path(directory).resolve()
        request_path = work / "request.json"
        report_path = work / "report.json"
        request = {
            "paths": [str(path) for path in paths],
            "progress_start": cache_hits,
            "progress_total": cache_hits + len(paths),
        }
        request_path.write_text(json.dumps(request, ensure_ascii=True), encoding="ascii")
        arguments = [
            command, "python", str(abaqus_script("odb_compatibility.py")), "--mode", "check",
            "--request", str(request_path), "--output", str(report_path),
        ]
        run_process(arguments, cache_dir, log, controller)
        return ordered_compatibility_rows(paths, _load_json_report(report_path))


def check_odb_compatibility(
    abaqus_command: str,
    paths: Iterable[Path | str],
    cache_dir: Path,
    log: LogCallback | None = None,
    controller: ProcessController | None = None,
    *,
    force_rescan: bool = False,
    abaqus_version: str = "",
) -> dict:
    """Check whether ODB files are readable by the configured Abaqus release."""

    cache_dir.mkdir(parents=True, exist_ok=True)
    selected = [Path(value).resolve() for value in paths]
    unique_paths = list(dict.fromkeys(selected))
    stamps = {path: _compatibility_file_stamp(path) for path in unique_paths}
    version = str(abaqus_version or abaqus_command)
    snapshot = {
        "checker": "odb_compatibility",
        "schema_version": CACHE_SCHEMA_VERSION,
    }
    config_hash = stable_config_hash(snapshot)
    fingerprints: dict[Path, str] = {}
    results: dict[Path, dict] = {}
    misses: list[Path] = []

    def check_cancelled() -> None:
        if controller is not None and controller.cancel_requested:
            raise ProcessCancelled("兼容性检查已取消")

    for path in unique_paths:
        check_cancelled()
        stamp = stamps[path]
        if stamp is None or stamp.size <= 0:
            misses.append(path)
            if log:
                log(f"COMPAT_CACHE_MISS|{path.name}")
            continue
        fingerprint = quick_odb_fingerprint(path)
        fingerprints[path] = fingerprint
        cached = None if force_rescan else load_json_cache(
            cache_dir,
            "compatibility",
            fingerprint,
            version,
            config_hash,
        )
        if cached is None:
            misses.append(path)
            if log:
                log(f"COMPAT_CACHE_MISS|{path.name}|{fingerprint[:12]}")
            continue
        results[path] = dict(
            cached, path=str(path), size_bytes=stamp.size, content_fingerprint=fingerprint,
            odb_path=str(path), file_size=stamp.size, mtime_ns=stamp.mtime_ns,
        )
        if log:
            log(f"COMPAT_CACHE_HIT|{path.name}|{fingerprint[:12]}")

    cache_hits = len(results)
    if misses:
        check_cancelled()
        checked = _check_uncached_odbs(abaqus_command, misses, cache_dir, log, controller, cache_hits)
        results.update(zip(misses, checked, strict=True))
    missing_cache_entries = set(misses)
    for path in unique_paths:
        check_cancelled()
        item = results[path]
        stamp = _compatibility_file_stamp(path)
        fingerprint = fingerprints.get(path)
        cache_result = path in missing_cache_entries and fingerprint is not None
        if stamp != stamps[path] or (cache_result and quick_odb_fingerprint(path) != fingerprint):
            results[path] = {
                "path": str(path),
                "status": "invalid",
                "message": "ODB 文件在兼容性检测期间发生变化，请重新检测",
                "size_bytes": stamp.size if stamp else 0,
            }
        elif cache_result:
            item.update(content_fingerprint=fingerprint, **odb_file_metadata(path))
            if item["status"] in {"valid", "upgrade_required", "newer_release"}:
                save_json_cache(
                    cache_dir, "compatibility", path, fingerprint, version, item,
                    config_hash=config_hash, config_snapshot=snapshot,
                )

        # A cache entry can come from another path. Only the file checked
        # above may supply the identity sent to the current client.
        if stamp is not None and results[path] is item:
            item["source_stamp"] = discovery_stamp(*stamp)

    payload = {
        "mode": "check",
        "results": ordered_compatibility_rows(selected, {"results": list(results.values())}),
        "cache_hits": cache_hits,
        "cache_misses": len(misses),
    }
    output_path = cache_dir / "odb_compatibility_check_report.json"
    with json_file_lock(output_path):
        check_cancelled()
        save_json(output_path, payload)
    return payload


def upgrade_odb_files(
    abaqus_command: str,
    tasks: Iterable[tuple[Path | str, Path | str]],
    cache_dir: Path,
    log: LogCallback | None = None,
    controller: UpgradeBatchController | None = None,
    release: str = "2025",
    abaqus_version: str = "",
    parallel_workers: int = 1,
    on_result=None,
) -> dict:
    """Upgrade independent ODBs concurrently while retaining ``name-old.odb``."""

    cache_dir.mkdir(parents=True, exist_ok=True)
    serialized_tasks = [
        {
            "source_path": str(Path(source).resolve()),
            "upgraded_path": str(Path(source).resolve()),
            "backup_path": str(Path(backup).resolve()),
            "temporary_path": str(
                upgrade_temporary_path(Path(source), release).resolve()
            ),
        }
        for source, backup in tasks
    ]
    if not serialized_tasks:
        return {
            "mode": "upgrade",
            "results": [],
            "completed_count": 0,
            "cancelled_count": 0,
        }

    workers = max(1, min(int(parallel_workers), logical_cpu_count(), len(serialized_tasks)))
    work_root = cache_dir / "upgrade_work"
    work_root.mkdir(parents=True, exist_ok=True)
    output_path = cache_dir / "odb_compatibility_upgrade_report.json"
    output_path.unlink(missing_ok=True)
    version = str(abaqus_version or f"{release}|{abaqus_command}")
    snapshot = {
        "checker": "odb_compatibility",
        "schema_version": CACHE_SCHEMA_VERSION,
    }
    config_hash = stable_config_hash(snapshot)
    cache_lock = threading.Lock()
    start_lock = threading.Lock()
    started_count = 0

    def cancelled_result(task: dict[str, str]) -> dict[str, Any]:
        return {
            "source_path": task["source_path"],
            "upgraded_path": task["upgraded_path"],
            "backup_path": task["backup_path"],
            "status": "cancelled",
            "message": "本批升级已取消，尚未处理",
        }

    def process_one(
        task_index: int, task: dict[str, str]
    ) -> tuple[int, dict[str, Any]]:
        nonlocal started_count
        if controller is not None and controller.stop_requested:
            return task_index, cancelled_result(task)

        with start_lock:
            started_count += 1
            start_number = started_count
        source = Path(task["source_path"])
        if log:
            log(
                f"ODB_UPGRADE_START|{start_number}|{len(serialized_tasks)}|"
                f"{source.name}"
            )
        if controller is not None and controller.stop_requested:
            return task_index, cancelled_result(task)
        base_result: dict[str, Any] = {
            "source_path": task["source_path"],
            "upgraded_path": task["upgraded_path"],
            "backup_path": task["backup_path"],
        }
        if not source.is_file():
            return task_index, {
                **base_result,
                "status": "missing",
                "message": "源文件不存在",
            }
        if Path(task["backup_path"]).exists():
            return task_index, {
                **base_result,
                "status": "target_exists",
                "message": "旧版 ODB 备份已存在，拒绝覆盖",
            }
        if Path(task["temporary_path"]).exists():
            return task_index, {
                **base_result,
                "status": "target_exists",
                "message": "升级临时文件已存在，拒绝覆盖",
            }

        try:
            old_fingerprint = quick_odb_fingerprint(source)
            task_key = hashlib.sha256(
                task["source_path"].encode("utf-8")
            ).hexdigest()[:12]
            task_dir = work_root / f"{task_index + 1:04d}_{task_key}"
            task_dir.mkdir(parents=True, exist_ok=True)
            request_path = task_dir / "request.json"
            task_output_path = task_dir / "report.json"
            request_path.write_text(
                json.dumps({"tasks": [task]}, ensure_ascii=True, indent=2),
                encoding="utf-8",
            )
            task_output_path.unlink(missing_ok=True)

            def child_log(message: str) -> None:
                if log and not message.startswith("ODB_UPGRADE_"):
                    log(f"[{source.name}] {message}")

            run_process(
                [
                    abaqus_command,
                    "python",
                    str(abaqus_script("odb_compatibility.py")),
                    "--mode",
                    "upgrade",
                    "--request",
                    str(request_path),
                    "--output",
                    str(task_output_path),
                ],
                task_dir,
                child_log,
                controller,
            )
            task_payload = _load_json_report(task_output_path)
            raw_results = task_payload.get("results", [])
            if len(raw_results) != 1:
                raise RuntimeError(f"ODB 升级未返回唯一结果：{source}")
            result = dict(raw_results[0])
        except Exception as error:
            return task_index, {
                **base_result,
                "status": "upgrade_failed",
                "message": str(error),
            }

        if result.get("status") != "upgraded":
            return task_index, result
        try:
            upgraded_path = Path(result["upgraded_path"]).resolve()
            new_fingerprint = quick_odb_fingerprint(upgraded_path)
            with cache_lock:
                removed = invalidate_content_fingerprint(
                    cache_dir, old_fingerprint
                )
                compatibility_result = {
                    "path": str(upgraded_path),
                    "status": "valid",
                    "message": f"已升级到 Abaqus {release}，并通过读取验证",
                    "size_bytes": upgraded_path.stat().st_size,
                    "content_fingerprint": new_fingerprint,
                    **odb_file_metadata(upgraded_path),
                }
                save_json_cache(
                    cache_dir,
                    "compatibility",
                    upgraded_path,
                    new_fingerprint,
                    version,
                    compatibility_result,
                    config_hash=config_hash,
                    config_snapshot=snapshot,
                )
            if log:
                log(
                    f"CACHE_INVALIDATED|upgrade|{source.name}|"
                    f"{old_fingerprint[:12]}|{len(removed)}"
                )
            result["old_content_fingerprint"] = old_fingerprint
            result["content_fingerprint"] = new_fingerprint
        except Exception as error:
            result["cache_warning"] = str(error)
            result["message"] = (
                f"{result.get('message', '升级完成')}；"
                "缓存失效失败，请对该 ODB 执行一次强制重新扫描"
            )
            if log:
                log(f"CACHE_INVALIDATE_FAILED|{source.name}|{error}")
        return task_index, result

    def process_and_record(index, task):
        result_index, result = process_one(index, task)
        # Save each completed receipt before this worker can take its next file.
        if on_result is not None:
            on_result(dict(result))
        return result_index, result

    results_by_index: dict[int, dict[str, Any]] = {}
    with ThreadPoolExecutor(
        max_workers=workers, thread_name_prefix="odb-upgrade"
    ) as pool:
        futures = {
            pool.submit(process_and_record, index, task): (index, task)
            for index, task in enumerate(serialized_tasks)
        }
        for completed, future in enumerate(as_completed(futures), 1):
            index, task = futures[future]
            try:
                result_index, result = future.result()
            except Exception as error:
                result_index = index
                result = {
                    "source_path": task["source_path"],
                    "upgraded_path": task["upgraded_path"],
                    "backup_path": task["backup_path"],
                    "status": "upgrade_failed",
                    "message": str(error),
                }
            results_by_index[result_index] = result
            if log:
                log(
                    f"ODB_UPGRADE_DONE|{completed}|{len(serialized_tasks)}|"
                    f"{result.get('status', 'upgrade_failed')}|"
                    f"{Path(task['source_path']).name}"
                )

    ordered = [
        results_by_index.get(index, cancelled_result(task))
        for index, task in enumerate(serialized_tasks)
    ]
    payload = {
        "mode": "upgrade",
        "results": ordered,
        "parallel_workers": workers,
        "completed_count": sum(
            result.get("status") != "cancelled" for result in ordered
        ),
        "cancelled_count": sum(
            result.get("status") == "cancelled" for result in ordered
        ),
    }
    save_json(output_path, payload)
    return payload
