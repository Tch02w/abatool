"""Own only the launcher and descendants of one cancellable ODB worker."""

from __future__ import annotations

import logging
import os
from subprocess import Popen
from threading import Lock

import psutil

_log = logging.getLogger(__name__)

if os.name == "nt":
    import ctypes
    from ctypes.wintypes import BOOL, HANDLE, LPCWSTR, UINT

    _kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    _kernel.CreateJobObjectW.argtypes = (ctypes.c_void_p, LPCWSTR)
    _kernel.CreateJobObjectW.restype = HANDLE
    _kernel.AssignProcessToJobObject.argtypes = (HANDLE, HANDLE)
    _kernel.AssignProcessToJobObject.restype = BOOL
    _kernel.TerminateJobObject.argtypes = (HANDLE, UINT)
    _kernel.TerminateJobObject.restype = BOOL
    _kernel.CloseHandle.argtypes = (HANDLE,)
    _kernel.CloseHandle.restype = BOOL


def _attach_job(process: Popen):
    # Use the original Windows process handle. Never open a guessed PID by name.
    handle = getattr(process, "_handle", None)
    if os.name != "nt" or not handle:
        return None
    job = _kernel.CreateJobObjectW(None, None)
    if job:
        if _kernel.AssignProcessToJobObject(job, handle):
            return job
        _kernel.CloseHandle(job)
    # Some hosts disallow nested jobs. Capture descendants on cancellation only.
    return None


def _descendants(process: Popen) -> list[psutil.Process] | None:
    if process.poll() is not None:
        return []
    try:
        children = psutil.Process(process.pid).children(recursive=True)
    except psutil.NoSuchProcess:
        return []
    except (psutil.Error, OSError):
        _log.warning("无法核对后处理进程树 PID=%d", process.pid, exc_info=True)
        return None
    return children if process.poll() is None else []


def _stop_children(children: list[psutil.Process]) -> None:
    for child in reversed(children):
        try:
            # psutil checks identity again before signalling a captured process.
            child.kill()
        except psutil.NoSuchProcess:
            pass
        except (psutil.Error, OSError):
            _log.warning("后处理子进程未停止 PID=%d", child.pid, exc_info=True)


def _remaining(children: list[psutil.Process], timeout: float) -> list[psutil.Process]:
    try:
        return psutil.wait_procs(children, timeout=timeout)[1]
    except (psutil.Error, OSError):
        _log.warning("无法核对后处理子进程退出状态", exc_info=True)
        return children


class WorkerTree:
    """One private, unnamed job. Normal detach never terminates a child."""

    def __init__(self, process: Popen):
        self._process = process if isinstance(process, Popen) else None
        self._lock = Lock()
        self._job = _attach_job(process) if self._process else None
        self._pending: list[psutil.Process] = []

    def terminate(self) -> None:
        with self._lock:
            process = self._process
            if process is None:
                return
            # Capture before stopping the launcher. A fast child can predate job
            # assignment, and EOF may precede the release of its open CSV files.
            children = _descendants(process)
            stopped = self._job and _kernel.TerminateJobObject(self._job, 1)
            if children is None:
                # Without either form of ownership, killing the launcher alone
                # could orphan a worker that is still writing.
                return
            if stopped and children:
                children = _remaining(children, 0.02)
            if children:
                _stop_children(children)
                self._pending = children
            if not stopped and process.poll() is None:
                try:
                    process.kill()
                except OSError:
                    _log.warning("后处理启动进程未停止 PID=%d", process.pid, exc_info=True)

    def close(self) -> None:
        with self._lock:
            # Each runner waits on its own writers. Never serialize these waits
            # on the HTTP cancellation thread across all parallel models.
            if self._pending:
                alive = _remaining(self._pending, 2)
                if alive:
                    _log.warning("未能确认后处理子进程退出 %s", [p.pid for p in alive])
                self._pending = []
            if self._job:
                _kernel.CloseHandle(self._job)
                self._job = None
            self._process = None
