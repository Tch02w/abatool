"""Calculation workspace preparation plans, file I/O, and Qt background service."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from pathlib import Path

from .local_workspace import (
    LocalWorkspacePlan,
    restart_inputs,
    stage_workspace_inputs,
)
from .qt_compat import QtCore, Signal, Slot


@dataclass(frozen=True)
class WorkspacePreparePlan:
    enabled: bool
    job_name: str
    source_inp_path: str
    target_work_dir: str = ""
    oldjob_name: str = ""
    oldjob_source_dir: str = ""
    copy_oldjob_dependencies: bool = True
    local_plan: LocalWorkspacePlan | None = None


@dataclass(frozen=True)
class WorkspacePrepareResult:
    prepared_inp_path: str
    prepared_work_dir: str = ""
    copied_inp_path: str = ""
    copied_oldjob_files: tuple[str, ...] = ()


def execute_workspace_prepare(plan: WorkspacePreparePlan) -> WorkspacePrepareResult:
    """Execute the file I/O part of preparing a calculation workspace."""
    if not plan.enabled:
        return WorkspacePrepareResult(prepared_inp_path=plan.source_inp_path)
    local_plan = plan.local_plan
    if local_plan is None:
        source_inp = Path(plan.source_inp_path)
        work_dir = Path(plan.target_work_dir)
        oldjob = None
        copies = [(source_inp, work_dir / source_inp.name)]
        if plan.copy_oldjob_dependencies and plan.oldjob_name and plan.oldjob_source_dir:
            source_dir = Path(plan.oldjob_source_dir)
            oldjob = source_dir / f"{plan.oldjob_name}.odb"
            copies.extend(restart_inputs(oldjob, work_dir))
        local_plan = LocalWorkspacePlan(plan.job_name, source_inp, copies[0][1], work_dir, oldjob, "", tuple(copies))
    created = stage_workspace_inputs(local_plan)
    return WorkspacePrepareResult(
        prepared_inp_path=str(local_plan.prepared_inp),
        prepared_work_dir=str(local_plan.work_dir),
        copied_inp_path=str(local_plan.prepared_inp) if local_plan.prepared_inp in created else "",
        copied_oldjob_files=tuple(str(target) for target in created if target != local_plan.prepared_inp),
    )


@dataclass(frozen=True)
class WorkspacePrepareTask:
    task_id: str
    item_id: str
    plan: WorkspacePreparePlan


class WorkspacePrepareWorker(QtCore.QObject):
    """Run one workspace preparation plan outside the UI thread."""

    succeeded = Signal(object, object)
    failed = Signal(object, str, str)
    done = Signal()

    def __init__(self, task: WorkspacePrepareTask):
        super().__init__()
        self.task = task

    @Slot()
    def run(self) -> None:
        try:
            result = execute_workspace_prepare(self.task.plan)
        except Exception as exc:  # noqa: BLE001 - deliver preparation failures to the Qt thread.
            self.failed.emit(self.task, str(exc), str(getattr(exc, "copied_inp_path", "")))
        else:
            self.succeeded.emit(self.task, result)
        finally:
            self.done.emit()


class SerialTaskService(QtCore.QObject):
    """Own one pending queue and run at most one worker thread at a time."""

    idle = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pending_tasks: deque[object] = deque()
        self._active_task = None
        self._active_thread: QtCore.QThread | None = None
        self._active_worker: QtCore.QObject | None = None
        self._closing = False

    def enqueue(self, task) -> bool:
        if self._closing:
            return False
        self._pending_tasks.append(task)
        self._start_next_if_idle()
        return True

    def is_busy(self) -> bool:
        return self._active_thread is not None or bool(self._pending_tasks)

    def cancel_pending(self, task_id: str) -> bool:
        for task in list(self._pending_tasks):
            if getattr(task, "task_id", "") != task_id:
                continue
            self._pending_tasks.remove(task)
            return True
        return False

    def shutdown(self) -> None:
        self._closing = True
        self._pending_tasks.clear()

    def _create_worker(self, task) -> QtCore.QObject:
        raise NotImplementedError

    def _connect_worker_signals(self, worker: QtCore.QObject) -> None:
        raise NotImplementedError

    def _start_next_if_idle(self) -> None:
        if self._closing or self._active_thread is not None or not self._pending_tasks:
            return

        task = self._pending_tasks.popleft()
        thread_parent = QtCore.QCoreApplication.instance()
        thread = QtCore.QThread(thread_parent)
        worker = self._create_worker(task)
        worker.moveToThread(thread)

        self._active_task = task
        self._active_thread = thread
        self._active_worker = worker

        thread.started.connect(worker.run)
        self._connect_worker_signals(worker)
        worker.done.connect(thread.quit)
        worker.done.connect(worker.deleteLater)
        thread.finished.connect(self._on_thread_finished)
        thread.finished.connect(thread.deleteLater)
        thread.start()

    @Slot()
    def _on_thread_finished(self) -> None:
        self._active_task = None
        self._active_thread = None
        self._active_worker = None
        if self._closing:
            self.idle.emit()
            return
        if self._pending_tasks:
            self._start_next_if_idle()
            return
        self.idle.emit()


class WorkspacePrepareService(SerialTaskService):
    """Serial QThread service for workspace preparation."""

    succeeded = Signal(object, object)
    failed = Signal(object, str, str)

    def _create_worker(self, task: WorkspacePrepareTask) -> WorkspacePrepareWorker:
        return WorkspacePrepareWorker(task)

    def _connect_worker_signals(self, worker: WorkspacePrepareWorker) -> None:
        worker.succeeded.connect(self._on_worker_succeeded)
        worker.failed.connect(self._on_worker_failed)

    @Slot(object, object)
    def _on_worker_succeeded(self, task: WorkspacePrepareTask, result) -> None:
        if not self._closing:
            self.succeeded.emit(task, result)

    @Slot(object, str, str)
    def _on_worker_failed(self, task: WorkspacePrepareTask, message: str, copied_inp_path: str) -> None:
        if not self._closing:
            self.failed.emit(task, message, copied_inp_path)
