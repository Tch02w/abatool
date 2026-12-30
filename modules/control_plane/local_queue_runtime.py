"""Asynchronous local queue dispatcher for the WinUI control plane."""

from __future__ import annotations

import logging
import os
import subprocess
import threading
import time
from collections.abc import Callable, Mapping
from contextlib import nullcontext
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from uuid import uuid4

from modules.submitter.command import literal_windows_command, quote_job_argument
from modules.submitter.constants import (
    ACTIVE_STATUSES,
    STATUS_COMPLETED,
    STATUS_DATACHECK_COMPLETED,
    STATUS_FAILED,
    STATUS_PENDING_CONFIRM,
    STATUS_PENDING_RUN,
    STATUS_RUNNING,
    STATUS_STARTING,
    STATUS_TERMINATED,
    STATUS_TERMINATING,
    STATUS_UNKNOWN,
    STATUS_WAITING_DEPENDENCY,
    TERMINAL_STATUSES,
)
from modules.submitter.local_archive import archive_published
from modules.submitter.local_job_execution import (
    LocalJobExecutionResult,
    LocalJobProcessController,
    execute_local_job,
)
from modules.submitter.models import QueueItem
from modules.submitter.restart_topology import RestartTopology
from modules.submitter.runtime_observation import LocalJobObservation
from modules.submitter.scheduling import ExecutionEventKind

from .contracts import SCHEMA_VERSION, ApiProblem, utc_now_text
from .events import EventStore
from .job_queue_commands import JobQueueService
from .local_archiving import LocalArchiveRecoveryMixin
from .local_queue_changes import LocalQueueChanges
from .local_queue_termination import WholeQueueTerminationMixin
from .local_scheduling import LocalQueueScheduling, read_scheduling_resources

LOGGER = logging.getLogger(__name__)

LOCAL_CONTROL_REPLY_TIMEOUT = 10.0

LocalJobRunner = Callable[
    [
        QueueItem,
        str,
        LocalJobProcessController,
        Callable[[str, str, int, str], None] | None,
        Callable[[str], None] | None,
    ],
    LocalJobExecutionResult,
]


@dataclass
class _RuntimeRecord:
    item_id: str
    job_name: str
    controller: LocalJobProcessController
    attempt_id: str = ""
    status: str = STATUS_STARTING
    phase: str = "queued"
    message: str = "等待执行线程"
    detail: str = ""
    progress: int = 0
    started_at: str = field(default_factory=utc_now_text)
    finished_at: str = ""
    finishing: bool = False
    logs: list[str] = field(default_factory=list)
    paused: bool = False
    control_pending: bool = False
    archive_only: bool = False
    archive_operation_id: str = ""
    observation_started: bool = False
    thread: threading.Thread | None = field(default=None, repr=False)

    @property
    def active(self) -> bool:
        return not self.finished_at

    def as_payload(self, *, include_logs: bool = True) -> dict[str, Any]:
        return {
            "itemId": self.item_id,
            "attemptId": self.attempt_id,
            "jobName": self.job_name,
            "status": self.status,
            "phase": self.phase,
            "message": self.message,
            "detail": self.detail,
            "progress": self.progress,
            "startedAt": self.started_at,
            "finishedAt": self.finished_at or None,
            "active": self.active,
            "paused": self.paused,
            "archiveOnly": self.archive_only,
            "archiveOperationId": self.archive_operation_id,
            "logs": list(self.logs) if include_logs else [],
            **({"logsOmitted": True} if self.logs and not include_logs else {}),
        }


class LocalQueueRuntimeManager(LocalArchiveRecoveryMixin, WholeQueueTerminationMixin):
    """Dispatch persisted queue items while keeping execution outside the UI."""

    def __init__(
        self,
        queue_service: JobQueueService,
        event_store: EventStore,
        *,
        runner: LocalJobRunner = execute_local_job,
        resource_provider=read_scheduling_resources,
        completion_sink=None,
    ) -> None:
        self.queue_service = queue_service
        self.event_store = event_store
        self.runner = runner
        self._completion_sink = completion_sink
        self._lock = threading.RLock()
        self._wake = threading.Event()
        self._closing = False
        self._active = False
        self._scheduling_generation = 0
        self._termination_previews = {}
        self._dispatching = False
        self._stop_requested = False
        self._max_parallel = 1
        self._existing_result_policy = "backup"
        self._started_at = ""
        self._runs: dict[str, _RuntimeRecord] = {}
        self._poll_changes = LocalQueueChanges()
        self._scheduler_error = ""
        self._scheduling = LocalQueueScheduling(queue_service, resource_provider)
        self._scheduler_closed = False
        self._pending_results = {}
        self._retry_results_after = 0.0
        self._pending_observations = {}
        self._next_observation_flush = 0.0
        self._init_archive_recovery()
        self._dispatcher = threading.Thread(
            target=self._dispatch_loop,
            name="AbaqusLocalQueueDispatcher",
            daemon=True,
        )
        self._dispatcher.start()

    def _active_ids(self) -> list[str]:
        return [record.item_id for record in self._runs.values() if record.active]

    def command_state(self, *, wait: bool) -> dict[str, Any] | None:
        """Read the menu's guards without consuming either page's polling baseline."""
        if not self._lock.acquire(blocking=wait):
            return None
        try:
            queue = self.queue_service.poll_snapshot(wait=wait)
            if queue is None:
                return None
            return {
                "schemaVersion": SCHEMA_VERSION,
                "active": self._active,
                "activeItemIds": self._active_ids(),
                "hasPendingTerminationTargets": any(
                    not row["isExternal"] and row["status"] in {STATUS_PENDING_RUN, STATUS_WAITING_DEPENDENCY}
                    for row in queue["queueItems"]
                ),
            }
        finally:
            self._lock.release()

    def snapshot(
        self, *, wait: bool = True, after_revision: str | None = None, log_for: str | None = None,
    ) -> dict[str, Any] | None:
        if not self._lock.acquire(blocking=wait):
            return None
        try:
            queue = (self.queue_service.snapshot(wait=wait) if after_revision is None and log_for is None
                     else self.queue_service.poll_snapshot(wait=wait))
            if queue is None:
                return None
            runtime = {
                "schemaVersion": SCHEMA_VERSION,
                "active": self._active,
                "stopRequested": self._stop_requested,
                "maxParallel": self._max_parallel,
                "existingResultPolicy": self._existing_result_policy,
                "startedAt": self._started_at or None,
                "schedulerMessage": self._scheduler_error or "；".join(filter(None, [
                    self._scheduling.notice, self._scheduling.memory.notice])),
                "activeItemIds": self._active_ids(),
                "queue": queue,
            }
            if after_revision is not None:
                return self._poll_changes.observe(runtime, after_revision)
            if log_for is None:
                # A long-running job must stay controllable after many shorter jobs end.
                recent = sorted(self._runs.values(), key=lambda entry: entry.started_at, reverse=True)
                runtime["operations"] = [
                    record.as_payload() for index, record in enumerate(recent) if index < 100 or record.active
                ]
            else:
                # The overview needs no prior attempts or removed jobs. Join by ID
                # before copying log lines, including older completed selections.
                runtime["operations"] = [
                    record.as_payload(include_logs=bool(log_for) and record.item_id == log_for)
                    for row in queue["queueItems"]
                    if (record := self._runs.get(row["itemId"])) is not None
                    and record.attempt_id == row["attemptId"]
                ]
            return runtime
        finally:
            self._lock.release()

    def control(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        with self._lock:
            if self._closing:
                raise ApiProblem(503, "CONTROL_PLANE_SHUTTING_DOWN", "控制面正在关闭，无法控制队列")
        if payload.get("schemaVersion") != SCHEMA_VERSION:
            raise ApiProblem(
                400,
                "UNSUPPORTED_SCHEMA_VERSION",
                "不支持该本机队列控制结构版本",
            )
        action = payload.get("action")
        if not isinstance(action, str):
            raise ApiProblem(400, "INVALID_LOCAL_QUEUE_ACTION", "action 必须是字符串")
        if action == "start":
            with self._lock:
                self._start(payload)
        elif action == "stop":
            self._stop(payload)
        elif action in ("terminate", "cancelArchive"):
            self._terminate(payload)
        elif action == "previewTerminateAll":
            return self._preview_termination(payload)
        elif action == "terminateAll":
            return self._confirm_termination(payload)
        elif action == "suspend":
            self._pause_resume(payload, paused=True)
        elif action == "resume":
            self._pause_resume(payload, paused=False)
        elif action == "retryArchive":
            self._retry_archive(payload)
        else:
            raise ApiProblem(400, "INVALID_LOCAL_QUEUE_ACTION", "不支持该本机队列控制操作")
        return self.snapshot()

    def edit_queue_item(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        # Use the same lock order as dispatch: runtime first, queue transaction second.
        with self._lock:
            return self.queue_service.execute(payload, scheduling=self._active or self._dispatching)

    def _start(self, payload: Mapping[str, Any]) -> None:
        unknown = sorted(
            set(payload)
            - {
                "schemaVersion",
                "action",
                "maxParallel",
                "existingResultPolicy",
            }
        )
        if unknown:
            raise ApiProblem(400, "UNKNOWN_FIELDS", "本机队列启动请求包含未知字段")
        max_parallel = payload.get("maxParallel", 1)
        if isinstance(max_parallel, bool) or not isinstance(max_parallel, int):
            raise ApiProblem(400, "INVALID_MAX_PARALLEL", "maxParallel 必须是整数")
        if not 1 <= max_parallel <= 999:
            raise ApiProblem(400, "INVALID_MAX_PARALLEL", "maxParallel 必须在 1 到 999 之间")
        policy = payload.get("existingResultPolicy", "backup")
        if policy not in {"backup", "overwrite", "cancel"}:
            raise ApiProblem(
                400,
                "INVALID_EXISTING_RESULT_POLICY",
                "同名结果策略必须是 backup、overwrite 或 cancel",
            )
        _candidates, queue_items = self.queue_service.runtime_items()
        missing_cores = [item.job_name for item in queue_items
                         if item.status in {STATUS_PENDING_RUN, STATUS_WAITING_DEPENDENCY}
                         and not item.held and not item.is_external and item.cores <= 0]
        if missing_cores:
            raise ApiProblem(409, "LOCAL_QUEUE_CORE_REQUIRED", "请先为待运行作业设置 Core",
                             details={"jobNames": missing_cores})
        if not any(
            item.status in {STATUS_PENDING_RUN, STATUS_WAITING_DEPENDENCY}
            and not item.held
            for item in queue_items
        ) and not any(record.active for record in self._runs.values()):
            raise ApiProblem(409, "NO_PENDING_LOCAL_JOBS", "正式队列中没有可调度作业")
        with self._lock:
            if self._closing:
                raise ApiProblem(503, "CONTROL_PLANE_SHUTTING_DOWN", "控制面正在关闭，无法启动队列")
            self._max_parallel = max_parallel
            self._existing_result_policy = str(policy)
            self._active = True
            self._scheduling_generation += 1
            self._stop_requested = False
            self._started_at = self._started_at or utc_now_text()
            self._scheduler_error = ""
        self.event_store.append(
            aggregate_type="localQueue",
            aggregate_id="local",
            kind="local.queue.started",
            version=1,
            payload={"maxParallel": max_parallel, "existingResultPolicy": policy},
        )
        self._wake.set()

    def _stop(self, payload: Mapping[str, Any]) -> None:
        unknown = sorted(set(payload) - {"schemaVersion", "action"})
        if unknown:
            raise ApiProblem(400, "UNKNOWN_FIELDS", "本机队列停止请求包含未知字段")
        with self._lock:
            self._active = False
            self._scheduling_generation += 1
            self._stop_requested = True
        self.event_store.append(
            aggregate_type="localQueue",
            aggregate_id="local",
            kind="local.queue.stopped",
            version=1,
            payload={},
        )
        self._wake.set()

    def _terminate(self, payload: Mapping[str, Any]) -> None:
        archive = payload["action"] == "cancelArchive"
        allowed = {"schemaVersion", "action", "itemIds"}
        if archive:
            allowed.update(("attemptId", "archiveOperationId"))
        unknown = sorted(set(payload) - allowed)
        if unknown:
            raise ApiProblem(400, "UNKNOWN_FIELDS", "本机作业终止请求包含未知字段")
        item_ids = payload.get("itemIds")
        if not isinstance(item_ids, list) or any(
            not isinstance(item_id, str) for item_id in item_ids
        ):
            raise ApiProblem(400, "INVALID_ITEM_IDS", "itemIds 必须是字符串数组")
        requested = {item_id.strip() for item_id in item_ids if item_id.strip()}
        if not requested:
            raise ApiProblem(400, "EMPTY_ITEM_IDS", "请选择要终止的运行中作业")
        if archive and (len(item_ids) != 1 or any(
            not isinstance(payload.get(key), str) or not payload[key].strip()
            for key in ("attemptId", "archiveOperationId")
        )):
            raise ApiProblem(400, "INVALID_ARCHIVE_TARGET", "取消归档需要一个作业、执行编号和归档编号")
        with self._lock:
            with self._scheduling.core.transaction():
                def mark(_candidates, items):
                    records = []
                    for item in items:
                        if item.item_id in requested and (record := self._owned_cancellable(item)):
                            if archive and (record.phase != "archiving"
                                            or record.attempt_id != payload["attemptId"]
                                            or record.archive_operation_id != payload["archiveOperationId"]):
                                continue
                            self._mark_running_termination(item, record)
                            records.append(record)
                    return records
                records = self.queue_service.runtime_transaction(mark)
            if not records:
                if archive:
                    raise ApiProblem(409, "ARCHIVE_TARGET_CHANGED", "原归档已结束或已变化，请核对当前状态后重新选择。")
                raise ApiProblem(409, "NO_ACTIVE_LOCAL_JOBS", "所选作业当前没有可终止的本机执行")
            self._signal_terminations(records)
        self._wake.set()

    def _pause_resume(self, payload: Mapping[str, Any], *, paused: bool) -> None:
        unknown = sorted(set(payload) - {"schemaVersion", "action", "itemIds"})
        if unknown:
            raise ApiProblem(400, "UNKNOWN_FIELDS", "本机作业暂停请求包含未知字段")
        raw_ids = payload.get("itemIds")
        if not isinstance(raw_ids, list) or any(
            not isinstance(item_id, str) for item_id in raw_ids
        ):
            raise ApiProblem(400, "INVALID_ITEM_IDS", "itemIds 必须是字符串数组")
        item_ids = {item_id.strip() for item_id in raw_ids if item_id.strip()}
        with self._lock:
            _, queue_items = self.queue_service.runtime_items()
            targets = [(item, self._owned_cancellable(item)) for item in queue_items if item.item_id in item_ids]
        if not targets or any(record is None for _, record in targets) or len(targets) != len(item_ids):
            raise ApiProblem(409, "NO_ACTIVE_LOCAL_JOBS", "所选作业当前未在本机运行")
        if any(record.archive_only or record.phase in {"archiving", "archive_cancelling"} for _, record in targets):
            raise ApiProblem(409, "ARCHIVE_PAUSE_UNSUPPORTED", "归档可取消并恢复，不能向已结束的求解器发送暂停或恢复命令")
        deadline = time.monotonic() + LOCAL_CONTROL_REPLY_TIMEOUT
        for item, record in targets:
            self._apply_pause_control(item, record, paused, deadline)

    def _apply_pause_control(self, item: QueueItem, record: _RuntimeRecord, paused: bool, deadline: float) -> None:
        verb, label = ("suspend", "暂停") if paused else ("resume", "恢复")
        if item.calculation_root_dir:
            work_dir = Path(item.calculation_root_dir) / item.job_name
        else:
            work_dir = Path(item.effective_work_dir) if item.effective_work_dir else Path(item.inp_path).parent
        launcher = (item.abaqus_command or "abaqus").strip()
        if not launcher.startswith('"'):
            launcher = quote_job_argument(launcher)
        command, env = literal_windows_command(f"{launcher} {verb} job={quote_job_argument(item.job_name)}")
        with self._lock:
            self._check_pause_target(item, record)
            if record.control_pending:
                raise ApiProblem(409, "LOCAL_CONTROL_BUSY", f"{item.job_name} 的上一条控制命令尚未返回")
            if record.paused == paused:
                return
            try:
                process = subprocess.Popen(
                    command, cwd=work_dir, env=env, shell=True,
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                )
            except OSError as exc:
                raise ApiProblem(409, "LOCAL_CONTROL_FAILED", f"{item.job_name} 的{label}命令无法启动：{exc}") from exc
            record.control_pending = True
        try:
            exit_code = process.wait(timeout=max(0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            def observe_reply():
                try:
                    self._finish_pause_control(item, record, paused, process.wait())
                except ApiProblem as error:
                    if error.code != "LOCAL_CONTROL_STALE":
                        with self._lock:
                            record.logs.append(error.message)
                except Exception:
                    LOGGER.exception("Unable to observe delayed local job control reply")

            threading.Thread(target=observe_reply, name="LocalJobControlReply", daemon=True).start()
            raise ApiProblem(409, "LOCAL_CONTROL_PENDING",
                             f"{item.job_name} 的{label}命令仍在执行，请稍后从作业概览核对结果") from None
        self._finish_pause_control(item, record, paused, exit_code)

    def _check_pause_target(self, item, record):
        if (self._closing or self._owned_cancellable(item) is not record
                or record.phase in {"archiving", "archive_cancelling"}):
            raise ApiProblem(409, "LOCAL_CONTROL_STALE", f"{item.job_name} 本次执行已结束或正在停止，请刷新作业状态")
        if record.phase in {"queued", "preparing", "starting"}:
            raise ApiProblem(409, "LOCAL_CONTROL_NOT_READY", f"{item.job_name} 正在启动，请等待作业进入运行阶段")

    def _finish_pause_control(self, item, record, paused, exit_code):
        with self._lock:
            try:
                self._check_pause_target(item, record)
                if exit_code:
                    label = "暂停" if paused else "恢复"
                    raise ApiProblem(409, "LOCAL_CONTROL_FAILED", f"{item.job_name} 的{label}命令返回 {exit_code}")
                record.paused = paused
                record.phase = "suspended" if paused else "solving"
                record.message = "作业已暂停" if paused else "作业已恢复"
                self._update_queue_item(record.item_id, status=STATUS_RUNNING, message=record.message,
                                        attempt_id=record.attempt_id)
            finally:
                record.control_pending = False

    def _dispatch_loop(self) -> None:
        while True:
            self._wake.wait(timeout=0.5)
            self._wake.clear()
            try:
                self._flush_observations()
            except Exception as exc:
                LOGGER.exception("Unable to persist local observations")
                with self._lock:
                    self._active = False
                    self._scheduler_error = f"运行采样保存失败：{exc}。仍在监控原作业，已暂停新派发。"
            with self._lock:
                retry_results = []
                if not self._closing and self._pending_results and time.monotonic() >= self._retry_results_after:
                    self._retry_results_after = time.monotonic() + 5
                    retry_results = list(self._pending_results.values())
            for item, record, result in retry_results:
                self._store_result(item, record, result)
            with self._lock:
                if self._closing:
                    return
                active = self._active
                available = self._max_parallel - sum(
                    record.active for record in self._runs.values()
                )
                self._dispatching = active and available > 0
            if not active or available <= 0:
                continue

            try:
                ready_ids = self._refresh_dependencies()
                with self._lock:
                    if self._closing or not self._active:
                        continue
                    finishing = {record.item_id for record in self._runs.values()
                                 if record.active or (record.thread is not None and record.thread.is_alive())}
                    allocations = self._scheduling.reserve(ready_ids, self._max_parallel, finishing)
                    unlaunched = list(allocations)
                    try:
                        for item_id, attempt_id in allocations:
                            if self._launch(item_id, attempt_id):
                                unlaunched.remove((item_id, attempt_id))
                    finally:
                        if unlaunched:
                            self._scheduling.release_unlaunched(unlaunched)

                with self._lock:
                    has_active = any(record.active for record in self._runs.values())
                _candidates, queue_items = self.queue_service.runtime_items()
                has_pending = any(
                    item.status in {STATUS_PENDING_RUN, STATUS_WAITING_DEPENDENCY}
                    and not item.held
                    for item in queue_items
                )
                if not has_active and not has_pending:
                    with self._lock:
                        self._active = False
            except Exception as exc:
                LOGGER.exception("Local scheduling paused after an error")
                with self._lock:
                    self._active = False
                    self._scheduler_error = f"调度已暂停：{exc}。请处理后重新开始队列。"
            finally:
                with self._lock:
                    self._dispatching = False

    def _refresh_dependencies(self) -> list[str]:
        def mutation(_candidates: list[QueueItem], queue_items: list[QueueItem]) -> list[str]:
            pending = {
                item.job_id: item for item in queue_items
                if item.status in {STATUS_PENDING_RUN, STATUS_WAITING_DEPENDENCY} and not item.held
            }
            topology = None
            check_order = pending.values()
            if any(item.run_mode == "restart" for item in pending.values()):
                topology = RestartTopology(queue_items)
                check_order = topology.parent_first(pending)
            ready_ids = set()
            for item in check_order:
                if item.run_mode != "restart":
                    item.status = STATUS_PENDING_RUN
                    if not item.pending_reason:
                        item.message = "等待本机调度"
                    ready_ids.add(item.item_id)
                    continue
                issue = topology.edit_issue(item)
                if issue:
                    item.status = STATUS_WAITING_DEPENDENCY
                    item.message = issue
                    continue
                dependency = topology.by_id.get(topology.parents.get(item.job_id, ""))
                if dependency is None and item.oldjob_path and Path(item.oldjob_path).is_file():
                    if Path(item.oldjob_path).with_suffix(".lck").exists():
                        item.status = STATUS_WAITING_DEPENDENCY
                        item.message = "前置 ODB 仍有锁文件，请等待原作业完成"
                        continue
                    item.status = STATUS_PENDING_RUN
                    item.message = "Restart 依赖已就绪"
                    ready_ids.add(item.item_id)
                    continue
                if dependency is None:
                    item.status = STATUS_WAITING_DEPENDENCY
                    item.message = "未找到 Restart 前置作业或 ODB"
                    continue
                if dependency.job_id not in item.dependency_job_ids:
                    item.dependency_job_ids.append(dependency.job_id)
                # For legacy unnamed rows the topology contains a normalized copy.
                # Read mutable state from the queue row updated in this transaction.
                dependency_status = pending.get(dependency.job_id, dependency).status
                if dependency_status in {STATUS_COMPLETED, STATUS_DATACHECK_COMPLETED}:
                    odb_path = self._dependency_odb_path(dependency)
                    if odb_path:
                        item.oldjob_path = odb_path
                        item.oldjob_dir = str(Path(odb_path).parent)
                        item.status = STATUS_PENDING_RUN
                        item.message = "Restart 依赖已就绪"
                        ready_ids.add(item.item_id)
                    else:
                        item.status = STATUS_WAITING_DEPENDENCY
                        item.message = (f"前置归档需核对完整性：{dependency.job_name}" if dependency.archive_status
                                        else f"前置作业已完成，但未找到 ODB：{dependency.job_name}")
                    continue
                if dependency_status in ACTIVE_STATUSES or dependency_status in {
                    STATUS_PENDING_RUN,
                    STATUS_WAITING_DEPENDENCY,
                    STATUS_UNKNOWN,
                    STATUS_PENDING_CONFIRM,
                }:
                    item.status = STATUS_WAITING_DEPENDENCY
                    item.message = f"等待前置作业完成：{dependency.job_name}"
                    continue
                if dependency_status in TERMINAL_STATUSES:
                    item.status = STATUS_FAILED
                    item.pending_reason = ""
                    item.message = f"前置作业未成功完成：{dependency.job_name}"

            # Evaluation order must not change admission order or the visible queue.
            return [item.item_id for item in pending.values() if item.item_id in ready_ids]

        return self.queue_service.runtime_transaction(mutation)

    @staticmethod
    def _dependency_odb_path(item: QueueItem) -> str:
        candidates = []
        if item.archive_status in {"归档中", "归档待恢复", "归档记录异常"}:
            return ""
        if archive_published(item.archive_status, item.archive_destination):
            candidates.append(Path(item.archive_destination) / f"{item.job_name}.odb")
        elif item.archive_destination:
            # Legacy partial moves can split ODB and restart files across roots.
            return ""
        elif item.effective_work_dir:
            candidates.append(Path(item.effective_work_dir) / f"{item.job_name}.odb")
        if not item.archive_destination and item.inp_path:
            candidates.append(Path(item.inp_path).parent / f"{item.job_name}.odb")
        for path in candidates:
            if path.is_file() and not path.with_suffix(".lck").exists():
                return str(path)
        return ""

    def _launch(self, item_id: str, attempt_id: str) -> bool:
        # Keep admission, persisted STARTING and worker registration in one fence.
        with self._lock:
            if self._closing or not self._active:
                return False
            return self._launch_locked(item_id, attempt_id)

    def _launch_locked(self, item_id: str, attempt_id: str) -> bool:
        with self._lock:
            existing = self._runs.get(item_id)
            if existing is not None and existing.active:
                return False

        selected: QueueItem | None = None

        def mutation(_candidates: list[QueueItem], queue_items: list[QueueItem]) -> None:
            nonlocal selected
            for item in queue_items:
                if item.item_id != item_id or item.status != STATUS_STARTING or item.held or item.attempt_id != attempt_id:
                    continue
                item.status = STATUS_STARTING
                item.message = "正在准备本机执行环境"
                item.active_job_key = item.item_id
                item.archive_destination = ""
                item.archive_status = ""
                item.archive_error = ""
                item.archive_recovery_available = False
                item.rss_bytes = 0
                item.memory_peak_bytes = 0
                item.memory_sample_count = 0
                item.memory_observed_at = 0
                item.memory_observation_status = "waiting"
                item.pids = []
                item.pid_create_times = {}
                self._scheduling.event(item, ExecutionEventKind.STARTING, item.message)
                selected = deepcopy(item)
                return

        with self._scheduling.core.transaction():
            self.queue_service.runtime_transaction(mutation)
        if selected is None:
            return False
        controller = LocalJobProcessController(archive_store=self._archive_store, observer=lambda observation:
            self._receive_observation(item_id, attempt_id, observation))
        self._scheduling.memory.begin(selected)
        record = _RuntimeRecord(
            item_id=selected.item_id,
            job_name=selected.job_name,
            controller=controller,
            attempt_id=attempt_id,
        )
        thread = threading.Thread(
            target=self._run_item,
            args=(selected, record),
            name=f"AbaqusLocalJob-{selected.job_name}",
            daemon=True,
        )
        record.thread = thread
        with self._lock:
            self._runs[item_id] = record
        try:
            self.event_store.append(
                aggregate_type="localJob",
                aggregate_id=item_id,
                kind="local.job.starting",
                version=1,
                payload={"jobName": selected.job_name, "attemptId": attempt_id},
            )
            thread.start()
        except Exception:
            self._runs.pop(item_id, None)
            self._scheduling.memory.finish(attempt_id)
            raise
        return True

    def _new_archive_record(self, item, controller):
        return _RuntimeRecord(item_id=item.item_id, job_name=item.job_name, attempt_id=item.attempt_id,
                              controller=controller, archive_only=True, archive_operation_id=uuid4().hex,
                              status=STATUS_RUNNING, phase="archiving", message="计算已完成，正在恢复归档")

    def _run_item(self, item: QueueItem, record: _RuntimeRecord) -> None:
        def progress(phase: str, message: str, value: int, detail: str) -> None:
            with self._lock:
                if self._runs.get(item.item_id) is not record or not record.active:
                    return
                if record.phase == "archive_cancelling":
                    return
                if phase == "archiving" and not record.archive_operation_id:
                    record.archive_operation_id = uuid4().hex
                if record.paused:
                    if record.controller.cancel_requested or phase in {"archiving", "archive_cancelling"}:
                        record.paused = False
                    else:
                        phase, message = "suspended", "作业已暂停"
                record.phase = phase
                record.message = message
                record.progress = value
                record.detail = detail
                if phase not in {"queued", "preparing", "starting"}:
                    record.status = STATUS_TERMINATING if record.controller.cancel_requested else STATUS_RUNNING
                    try:
                        self._update_queue_item(
                            item.item_id, status=record.status, message=detail or message, attempt_id=record.attempt_id)
                    except Exception as exc:
                        # A monitoring callback must not abandon the owned process.
                        LOGGER.exception("Unable to persist local execution progress")
                        self._active = False
                        self._scheduler_error = f"运行状态保存失败：{exc}。仍在监控原作业，已暂停新作业调度。"

        def log(message: str) -> None:
            with self._lock:
                if self._runs.get(item.item_id) is not record or not record.active:
                    return
                record.logs.append(message)
                if len(record.logs) > 300:
                    del record.logs[:50]

        try:
            result = self.runner(
                item,
                self._existing_result_policy,
                record.controller,
                progress,
                log,
            )
        except Exception as exc:  # noqa: BLE001 - isolate one worker from the dispatcher
            status = STATUS_UNKNOWN if record.controller.cancel_requested else STATUS_FAILED
            result = LocalJobExecutionResult(
                status=status,
                message=str(exc) or "本机作业执行失败",
                work_dir=item.effective_work_dir or str(Path(item.inp_path).parent),
                command="",
            )
        self._store_result(item, record, result)

    def _store_result(self, item, record, result):
        with self._lock:
            # The worker has returned. A slow or retried disk write cannot make it cancellable again.
            record.finishing = True
        try:
            self._update_queue_item(
                item.item_id,
                status=result.status,
                message=result.message,
                effective_work_dir=result.work_dir,
                archive_destination=result.archive_destination,
                archive_status=result.archive_status,
                archive_error=result.archive_error,
                archive_recovery_available=result.archive_recovery_available,
                skip_solve_event=record.archive_only,
                clear_active=True,
                attempt_id=record.attempt_id,
            )
        except Exception as exc:
            LOGGER.exception("Unable to persist local execution result")
            with self._lock:
                record.phase = "persistence_failed"
                record.message = f"执行已返回，但状态保存失败：{exc}"
                if record.archive_only or result.archive_status:
                    record.detail = "归档状态保存失败"
                self._scheduler_error = record.message
                self._active = False
                self._pending_results[item.item_id] = (item, record, result)
                self._retry_results_after = time.monotonic() + 5
            return
        with self._lock:
            self._pending_results.pop(item.item_id, None)
            if not self._pending_results and self._scheduler_error.startswith("执行已返回，但状态保存失败"):
                self._scheduler_error = "执行结果已重新保存；请重新开始队列以继续调度。"
            record.status = result.status
            record.paused = False
            record.phase = "completed" if result.status in {STATUS_COMPLETED, STATUS_DATACHECK_COMPLETED} else "failed"
            if result.status == STATUS_UNKNOWN:
                record.phase = "unknown"
                self.queue_service.observe_recovered_directories([result.work_dir])
            record.message = result.message
            if record.archive_only or result.archive_status:
                # Do not keep showing an in-flight file percentage after a
                # terminal archive result. Empty detail uses the overall 100%.
                record.detail = "" if result.archive_status == "已归档" else result.archive_status
            record.progress = 100
            record.finished_at = utc_now_text()
            if not record.archive_only:
                self._scheduling.memory.finish(record.attempt_id)
            self._close_scheduler_if_idle(excluding=record)
        if self._completion_sink is not None:
            self._completion_sink(item, record, result)
        self.event_store.append(
            aggregate_type="localJob",
            aggregate_id=item.item_id,
            kind="local.archive.finished" if record.archive_only else "local.job.finished",
            version=2,
            payload={"status": result.status, "message": result.message, "attemptId": record.attempt_id},
        )
        self._wake.set()

    def _receive_observation(self, item_id, attempt_id, observation):
        # Called on the executor thread: no disk access and no process scan here.
        with self._lock:
            record = self._runs.get(item_id)
            if record is None or not record.active or record.attempt_id != attempt_id:
                return
            if not record.observation_started:
                record.observation_started = True
                self._next_observation_flush = 0
            previous = self._pending_observations.get(item_id)
            peak = max(previous[2] if previous else 0, observation.rss_bytes or 0)
            self._pending_observations[item_id] = (record, observation, peak)
        self._wake.set()

    def _flush_observations(self, *, force=False, final_update=None):
        """Commit pending samples and, for a returned worker, its final queue state together."""
        with self._lock:
            if self._scheduler_closed and final_update is None:
                return
            if not force and time.monotonic() < self._next_observation_flush:
                return
            self._next_observation_flush = time.monotonic() + 5
            pending = dict(self._pending_observations)

            def mutation(_candidates, items):
                for item in items:
                    entry = pending.get(item.item_id)
                    if entry is None:
                        owned = self._runs.get(item.item_id)
                        if item.attempt_id and item.status in ACTIVE_STATUSES and not (owned and owned.active) and (
                            item.memory_observation_status == "observed" and 0 <= time.time() - item.memory_observed_at <= 10
                        ):
                            observation = LocalJobObservation(item.memory_observed_at, item.effective_work_dir,
                                rss_bytes=item.rss_bytes, pids=tuple(item.pids), status="observed",
                                pid_create_times=tuple((int(pid), float(stamp)) for pid, stamp in item.pid_create_times.items()))
                            self._scheduling.memory.apply(item, observation, item.rss_bytes)
                        continue
                    record, observation, peak = entry
                    if item.attempt_id == record.attempt_id and record.active:
                        self._scheduling.memory.apply(item, observation, peak)
                active_attempts = {item.attempt_id for item in items if item.status in ACTIVE_STATUSES}
                if final_update is not None:
                    final_update(_candidates, items)
                return self._scheduling.memory.live_estimates.keys() - active_attempts

            # Keep the sample available for retry until both the queue and scheduler commit.
            scheduler_transaction = self._scheduling.core.transaction() if final_update is not None else nullcontext()
            with scheduler_transaction:
                ended_attempts = self.queue_service.runtime_transaction(mutation)
            for item_id in pending:
                self._pending_observations.pop(item_id, None)
            for attempt_id in ended_attempts:
                self._scheduling.memory.finish(attempt_id)
            self._scheduling.memory.flush()

    def _update_queue_item(
        self,
        item_id: str,
        *,
        status: str,
        message: str,
        effective_work_dir: str = "",
        archive_destination: str = "",
        archive_status: str = "",
        archive_error: str = "",
        archive_recovery_available: bool | None = None,
        skip_solve_event: bool = False,
        clear_active: bool = False,
        attempt_id: str = "",
    ) -> None:
        def mutation(_candidates: list[QueueItem], queue_items: list[QueueItem]) -> None:
            for item in queue_items:
                if item.item_id != item_id:
                    continue
                expected = attempt_id or (self._runs[item_id].attempt_id if item_id in self._runs else "")
                if expected and item.attempt_id != expected:
                    return
                kind = {STATUS_RUNNING: ExecutionEventKind.STARTED, STATUS_TERMINATING: ExecutionEventKind.COMPLETING,
                        STATUS_COMPLETED: ExecutionEventKind.SUCCEEDED, STATUS_DATACHECK_COMPLETED: ExecutionEventKind.SUCCEEDED,
                        STATUS_TERMINATED: ExecutionEventKind.CANCELED, STATUS_UNKNOWN: ExecutionEventKind.LOST}.get(status, ExecutionEventKind.FAILED)
                if not skip_solve_event:
                    self._scheduling.event(item, kind, message)
                item.status = status
                item.message = message
                if effective_work_dir:
                    item.effective_work_dir = effective_work_dir
                if clear_active or archive_destination:
                    item.archive_destination = archive_destination
                if clear_active or archive_status:
                    item.archive_status = archive_status
                item.archive_error = archive_error
                if archive_recovery_available is not None or clear_active:
                    item.archive_recovery_available = bool(archive_recovery_available)
                if clear_active:
                    item.active_job_key = ""
                    item.pids = []
                    item.pid_create_times = {}
                    item.rss_bytes = 0
                    item.memory_observation_status = "ended"
                return

        if clear_active:
            self._flush_observations(force=True, final_update=mutation)
        else:
            with self._lock, self._scheduling.core.transaction():
                self.queue_service.runtime_transaction(mutation)

    def prepare_shutdown(self, *, reserve: bool = True) -> dict[str, Any]:
        with self._lock:
            active = [dict(record.as_payload(), kind="local.job", operationId=record.item_id)
                      for record in self._runs.values()
                      if record.active or (record.thread is not None and record.thread.is_alive())]
            _candidates, items = self.queue_service.runtime_items()
            owned = {operation["operationId"] for operation in active}
            active.extend({"kind": "local.job", "operationId": item.item_id, "jobName": item.job_name,
                           "status": item.status} for item in items
                          if item.item_id not in owned and item.status in ACTIVE_STATUSES | {STATUS_UNKNOWN})
            if self._active or self._dispatching:
                active.append({"kind": "local.queue", "operationId": "local",
                               "status": "dispatching"})
            safe = not active
            if safe and reserve:
                self._closing = True
                self._wake.set()
            return {"schemaVersion": 1, "safeToStop": safe, "operations": active}

    def close(self) -> None:
        with self._lock:
            self._closing = True
            self._active = False
        self._wake.set()
        self._dispatcher.join(timeout=2)
        with self._lock:
            self._close_scheduler_if_idle()

    def _close_scheduler_if_idle(self, excluding=None):
        if self._closing and not self._scheduler_closed and not any(
            record is not excluding and record.thread is not None and record.thread.is_alive()
            for record in self._runs.values()
        ):
            self._scheduling.close()
            self._scheduler_closed = True


__all__ = ["LocalJobRunner", "LocalQueueRuntimeManager"]
