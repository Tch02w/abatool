"""Bounded Abaqus Python and CAE processes owned by one scan dispatch."""

from __future__ import annotations

import subprocess
from contextlib import ExitStack
from pathlib import Path
from queue import Empty, LifoQueue
from threading import Lock

from .config import abaqus_script
from .process_runner import (
    ProcessCancelled,
    _bat_command,
    _decode_process_line,
    _native_output_encodings,
    is_process_startup_noise,
)

# Bound retained vendor allocations even during a scan of hundreds of files.
MAX_FILES = 8
MAX_PRESCAN_FILES = 4


class _Session:
    def __init__(self, command, cwd, controller, label, *, marker="SCAN_RESULT|"):
        self.marker = marker
        self.command = command
        self.controller = controller
        self.label = label
        self.count = 0
        self.closed = False
        self.encodings = _native_output_encodings()
        self.process = subprocess.Popen(
            command, cwd=str(cwd), shell=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        controller.attach(self.process)

    def read(self, ticket, log):
        proc = self.process
        try:
            proc.stdin.write((ticket + "\n").encode("ascii"))
            proc.stdin.flush()
            for raw in proc.stdout:
                if self.controller.cancel_requested:
                    raise ProcessCancelled(f"{self.label}已取消")
                line = _decode_process_line(raw, self.encodings).rstrip()
                if line == self.marker + ticket:
                    self.count += 1
                    return
                if line.startswith(self.marker):
                    raise RuntimeError(f"{self.label}进程返回了其他任务的编号")
                if line and not is_process_startup_noise(line):
                    log(line)
        except OSError as error:
            if self.controller.cancel_requested:
                raise ProcessCancelled(f"{self.label}已取消") from error
            raise RuntimeError(f"{self.label}进程通信失败") from error
        finally:
            # A member may otherwise outlive the temporary numeric directory.
            # Detaching joins any in-flight termination before cleanup begins.
            if self.controller.cancel_requested:
                self.close()
        if self.controller.cancel_requested:
            raise ProcessCancelled(f"{self.label}已取消")
        raise RuntimeError(f"{self.label}进程未返回本次任务的结果")

    def close(self):
        if self.closed:
            return
        self.closed = True
        # Drain any final launcher output. EOF tells the worker to leave its input loop.
        try:
            self.process.communicate()
        finally:
            self.controller.detach(self.process)
        if self.process.returncode and not self.controller.cancel_requested:
            raise RuntimeError(f"{self.label}进程异常退出，退出码 {self.process.returncode}")


class _ScanPool:
    """Dispatch still owns admission, cancellation, progress and per-file callbacks."""

    def __init__(self, command, controller, label, maximum):
        self.command = _bat_command(command)
        self.controller = controller
        self.label = label
        self.maximum = maximum
        self.idle = LifoQueue()

    def _run(self, job_dir: Path, ticket: str, log, *, command=None):
        command = command or self.command
        if self.controller.cancel_requested:
            raise ProcessCancelled(f"{self.label}已取消")
        try:
            session = self.idle.get_nowait()
        except Empty:
            session = None
        # CAE and Python share the same admitted slots. Retire the old reader
        # before a change of mode, never keep an extra pool outside the limit.
        if session is not None and session.command != command:
            session.close()
            session = None
        if session is None:
            if self.controller.cancel_requested:
                raise ProcessCancelled(f"{self.label}已取消")
            session = _Session(command, job_dir, self.controller, self.label)
        try:
            if self.controller.cancel_requested:
                raise ProcessCancelled(f"{self.label}已取消")
            session.read(ticket, log)
        except BaseException:
            session.close()
            raise
        first = session.count == 1
        if session.count >= self.maximum:
            session.close()
        else:
            self.idle.put(session)
        return first

    def retire_excess(self):
        """Called by the dispatcher between completions and new admissions."""
        activity = self.controller.activity
        if activity is None:
            return
        limit = activity.snapshot()["limit"]
        while self.controller.active_count > limit:
            try:
                session = self.idle.get_nowait()
            except Empty:
                break  # Never interrupt an in-flight read on a downward resize.
            session.close()

    def close(self):
        # Called only after the dispatch executor has joined all its threads.
        with ExitStack() as stack:
            while not self.idle.empty():
                stack.callback(self.idle.get_nowait().close)


class ScanSessions(_ScanPool):
    def __init__(self, abaqus_command: str, folder: Path, scratch: Path, controller, *, assembly_only=False):
        super().__init__([
            abaqus_command, "python", str(abaqus_script("scan_odb.py")),
            "--folder", str(folder), "--session", str(scratch), "--parameters-only", "--frame-counts",
            *(["--assembly-only"] if assembly_only else []),
        ], controller, "结构读取", MAX_FILES)

    def run(self, job_dir: Path, log):
        self._run(job_dir, job_dir.name, log)


class PrescanSessions(_ScanPool):
    """One group's CAE and channel readers. No prefetch, no cross-group state."""

    def __init__(self, abaqus_command: str, scratch: Path, controller):
        self.root = scratch.resolve()
        self._stats_lock = Lock()
        self.files = self.launches = 0
        self.channel_files = self.channel_launches = 0
        self.channel_command = _bat_command([
            abaqus_command, "python", str(abaqus_script("selected_values.py")),
            "--session", str(self.root),
        ])
        super().__init__([
            abaqus_command, "cae", f"noGUI={abaqus_script('scan_legend_worker.py')}",
            "--", "--session", str(self.root),
        ], controller, "范围预扫描", MAX_PRESCAN_FILES)

    def run(self, job: Path, reply: Path, log, *, channels=False):
        if (job.parent.parent != self.root or job.name != "job_config.json"
                or reply.parent.parent != job.parent or reply.name != "result.json"):
            raise ValueError("预扫描请求与本组工作目录不匹配")
        # The job ordinal and the invocation's new temporary directory identify
        # exactly one reply. No user path or ODB name goes through the pipe.
        first = self._run(
            job.parent, f"{job.parent.name}/{reply.parent.name}", log,
            command=self.channel_command if channels else self.command,
        )
        with self._stats_lock:
            if channels:
                self.channel_files += 1
                self.channel_launches += int(first)
            else:
                self.files += 1
                self.launches += int(first)
