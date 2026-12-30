"""Read-only local resource snapshot for native clients."""

from __future__ import annotations

import shutil
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import psutil

from modules.postprocessor.config import load_defaults
from modules.submitter.app_paths import JOBLIST_PATH
from modules.submitter.app_settings import load_app_settings
from modules.submitter.cpu_policy import local_cpu_policy
from modules.submitter.queue_store import load_joblist_snapshot

from .contracts import SCHEMA_VERSION
from .job_queues import project_queue_counts


class LocalHardwareSampler:
    """Keep psutil's per-thread CPU baseline across unrelated HTTP connections."""

    def __init__(self) -> None:
        self._worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="local-resources")
        self._last_at = 0.0
        self._last = None

    def read(self):
        return self._worker.submit(self._read).result()

    def _read(self):
        age = time.monotonic() - self._last_at
        if self._last is None or age >= 0.25:
            # Re-prime after a long idle interval instead of averaging across it.
            self._last = _hardware_sample(prime=self._last is None or age > 10)
            self._last_at = time.monotonic()
        return self._last

    def close(self) -> None:
        self._worker.shutdown(wait=True)


def _hardware_sample(*, prime: bool):
    cpu = psutil.cpu_percent(interval=0.1 if prime else None)
    memory = psutil.virtual_memory()
    return cpu, memory, datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _abaqus_snapshot() -> tuple[str, str, bool]:
    """Read the configured local Abaqus identity without launching it."""

    defaults = load_defaults()
    settings = load_app_settings()
    command = str(
        settings.get("abaqus_command")
        or defaults.get("abaqus_command")
        or "abaqus"
    ).strip()
    release = str(
        settings.get("local_abaqus_release")
        or defaults.get("local_abaqus_release")
        or ""
    ).strip()
    executable = command.strip('"')
    try:
        available = Path(executable).is_file() or shutil.which(executable) is not None
    except (OSError, ValueError):
        available = False
    return command, release, available


def capture_local_resource(
    command: str = "", *, joblist_path: str | Path | None = None, queue: dict[str, Any] | None = None,
    sampler: LocalHardwareSampler | None = None,
) -> dict[str, Any]:
    cpu_percent, memory, captured_at = sampler.read() if sampler is not None else _hardware_sample(prime=True)
    logical_cpus = psutil.cpu_count(logical=True) or 1
    cpu_percent = max(0.0, min(100.0, float(cpu_percent)))
    if queue is None:
        saved = load_joblist_snapshot(joblist_path or JOBLIST_PATH, restore_active_state=False)
        queue = project_queue_counts(saved.queue_items)
    abaqus_command, abaqus_release, abaqus_available = _abaqus_snapshot()
    return {
        **local_cpu_policy(command),
        "schemaVersion": SCHEMA_VERSION,
        "capturedAt": captured_at,
        "resourceId": "local",
        "name": "本机",
        "status": "online",
        "logicalCpus": logical_cpus,
        "busyCpus": min(logical_cpus, round(logical_cpus * cpu_percent / 100)),
        "cpuPercent": round(cpu_percent, 1),
        "memoryUsedBytes": int(memory.used),
        "memoryTotalBytes": int(memory.total),
        "memoryPercent": round(float(memory.percent), 1),
        **queue,
        "abaqusCommand": abaqus_command,
        "abaqusRelease": abaqus_release,
        "abaqusAvailable": abaqus_available,
    }


__all__ = ["LocalHardwareSampler", "capture_local_resource"]
