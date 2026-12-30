"""Qt-free read model for the persisted submitter candidate and job queues."""

from __future__ import annotations

import hashlib
import json
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from modules.submitter.app_paths import JOBLIST_PATH
from modules.submitter.constants import ACTIVE_STATUSES
from modules.submitter.models import QueueItem
from modules.submitter.queue_store import load_joblist_state

from .contracts import SCHEMA_VERSION, ApiProblem, utc_now_text

FormalQueueReader = Callable[[], list[QueueItem]]

_EDIT_FIELDS = (
    "item_id", "job_id", "inp_path", "source_inp_path", "job_name", "cores", "memory",
    "priority", "gpu_count", "explicit_precision", "output_precision", "oldjob_path",
    "oldjob_name", "dependency_job_ids", "fortran_path", "calculation_root_dir", "archive_dir",
    "archive_after_complete", "cleanup_after_archive",
)


def edit_revision(raw: dict[str, Any]) -> str:
    """Scope conflicts to the dialog's inputs, excluding selection and telemetry."""
    data = json.dumps([raw.get(name) for name in _EDIT_FIELDS], ensure_ascii=False)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def _integer(value: object, default: int = 0) -> int:
    if isinstance(value, bool):
        return default
    try:
        return int(value or default)
    except TypeError, ValueError:
        return default


def _string(value: object) -> str:
    return str(value or "").strip()


def _sample_status(observed_at: object, now: float) -> str:
    try:
        age = now - float(observed_at or 0)
    except (ValueError, TypeError, OverflowError):
        return "stale"
    return "observed" if 0 <= age <= 10 else "stale"


def _memory_status(raw):
    status = _string(raw.get("memory_observation_status"))
    return _sample_status(raw.get("memory_observed_at"), time.time()) if status == "observed" else status


def refresh_memory_samples(
    projection: dict[str, Any], samples: dict[str, list[tuple[int, float]]],
) -> dict[str, Any]:
    """Copy only rows crossing a time boundary. Prior delta and overview baselines remain immutable."""
    now = time.time()
    changed = {}
    for key, observations in samples.items():
        rows = projection[key]
        for index, observed_at in observations:
            status = _sample_status(observed_at, now)
            if rows[index]["memoryObservationStatus"] == status:
                continue
            if key not in changed:
                changed[key] = rows.copy()
            changed[key][index] = dict(rows[index], memoryObservationStatus=status)
    return dict(projection, **changed, capturedAt=utc_now_text()) if changed else projection


def _project_item(raw: object, index: int) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    inp_path = _string(raw.get("source_inp_path") or raw.get("inp_path"))
    oldjob_path = _string(raw.get("oldjob_path"))
    oldjob_name = _string(raw.get("oldjob_name"))
    if not oldjob_name and oldjob_path:
        oldjob_name = Path(oldjob_path).stem
    run_mode = _string(raw.get("run_mode")) or "normal"
    return {
        "index": index,
        "editRevision": edit_revision(raw),
        "itemId": _string(raw.get("item_id")),
        "attemptId": _string(raw.get("attempt_id")),
        "jobId": _string(raw.get("job_id") or raw.get("item_id")),
        "jobName": _string(raw.get("job_name")) or Path(inp_path).stem,
        "inpPath": inp_path,
        "source": "外部接管"
        if bool(raw.get("is_external", False))
        else (_string(raw.get("source")) or "文件"),
        "selected": bool(raw.get("selected", True)),
        "valid": bool(raw.get("valid", True)),
        "message": _string(raw.get("message")),
        "runMode": run_mode,
        "jobType": _string(raw.get("job_type"))
        or ("重启动" if run_mode == "restart" else "普通"),
        "oldjobName": oldjob_name,
        "oldjobPath": oldjob_path,
        "fortranPath": _string(raw.get("fortran_path")),
        "cores": max(0, _integer(raw.get("cores"))),
        "gpuCount": raw.get("gpu_count"),
        "explicitPrecision": raw.get("explicit_precision", "default"),
        "outputPrecision": raw.get("output_precision", "default"),
        "memory": _string(raw.get("memory")),
        "runtimeMemoryBytes": max(0, _integer(raw.get("rss_bytes"))),
        "memoryObservationStatus": _memory_status(raw),
        "memoryPeakBytes": max(0, _integer(raw.get("memory_peak_bytes"))),
        "memoryEstimatedBytes": max(0, _integer(raw.get("memory_estimated_bytes"))),
        "memorySampleCount": max(0, _integer(raw.get("memory_sample_count"))),
        "memoryEstimateSource": _string(raw.get("memory_estimate_source")),
        "priority": _integer(raw.get("priority")),
        "held": bool(raw.get("held", False)),
        "schedulerState": _string(raw.get("scheduler_state")),
        "pendingReason": _string(raw.get("pending_reason")),
        "status": _string(raw.get("status")),
        "effectiveWorkDir": _string(raw.get("effective_work_dir")),
        "calculationRootDir": _string(raw.get("calculation_root_dir")),
        "archiveDir": _string(raw.get("archive_dir")),
        "archiveAfterComplete": bool(raw.get("archive_after_complete", False)),
        "cleanupAfterArchive": bool(raw.get("cleanup_after_archive", False)),
        "archiveDestination": _string(raw.get("archive_destination")),
        "archiveStatus": _string(raw.get("archive_status")),
        "archiveError": _string(raw.get("archive_error")),
        "archiveRecoveryAvailable": bool(raw.get("archive_recovery_available", False)),
        "elapsed": _string(raw.get("elapsed")),
        "isExternal": bool(raw.get("is_external", False)),
        "dependencyJobIds": [
            _string(value)
            for value in raw.get("dependency_job_ids", [])
            if _string(value)
        ]
        if isinstance(raw.get("dependency_job_ids", []), list)
        else [],
    }


def _project_list(raw_items: object) -> list[dict[str, Any]]:
    if not isinstance(raw_items, list):
        return []
    projected: list[dict[str, Any]] = []
    for index, raw in enumerate(raw_items, start=1):
        item = _project_item(raw, index)
        if item is not None:
            projected.append(item)
    return projected


def project_formal_items(items: list[QueueItem]) -> list[dict[str, Any]]:
    """Project detached restart inputs without copying PID tables or counting candidates."""
    return _project_list([vars(item) for item in items])


def project_job_queues(
    candidate_items: list[QueueItem],
    formal_items: list[QueueItem],
) -> dict[str, Any]:
    candidates = _project_list([asdict(item) for item in candidate_items])
    queue_items = _project_list([asdict(item) for item in formal_items])
    status_counts = Counter(item["status"] or "未知" for item in queue_items)
    return {
        "schemaVersion": SCHEMA_VERSION,
        "capturedAt": datetime.now(UTC)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z"),
        "candidates": candidates,
        "queueItems": queue_items,
        "candidateCount": len(candidates),
        "selectedCandidateCount": sum(item["selected"] for item in candidates),
        "invalidCandidateCount": sum(not item["valid"] for item in candidates),
        "queueCount": len(queue_items),
        "statusCounts": dict(sorted(status_counts.items())),
    }


def project_queue_counts(items: list[QueueItem]) -> dict[str, Any]:
    """Keep the resource view independent of UI fields, candidates and job logs."""
    active = []
    waiting = 0
    for item in items:
        status = item.status.strip()
        if status in ACTIVE_STATUSES:
            active.append(item.job_name.strip() or Path(item.inp_path).stem or "未命名作业")
        elif "等待" in status or status in {"待运行", "待确认"}:
            waiting += 1
    return {
        "totalJobs": len(items), "runningJobs": len(active), "waitingJobs": waiting, "activeJobs": active,
    }


def read_job_queues(path: str | Path | None = None) -> dict[str, Any]:
    candidates, queue_items, error = load_joblist_state(
        path or JOBLIST_PATH,
        restore_active_state=False,
    )
    if error:
        raise ApiProblem(500, "JOB_QUEUE_STATE_UNREADABLE", "无法读取本地作业队列", details={"reason": error})
    return project_job_queues(candidates, queue_items)


__all__ = [
    "FormalQueueReader", "edit_revision", "project_formal_items", "project_job_queues",
    "project_queue_counts", "read_job_queues",
]
