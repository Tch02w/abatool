"""Short-lived Abaqus Python sessions for one frame-count scan dispatch."""

from __future__ import annotations

import subprocess
from contextlib import ExitStack
from pathlib import Path
from queue import Empty, LifoQueue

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


class _Session:
    def __init__(self, command, cwd, controller):
        self.controller = controller
        self.count = 0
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
                line = _decode_process_line(raw, self.encodings).rstrip()
                if line == "SCAN_RESULT|" + ticket:
                    self.count += 1
                    return
                if line.startswith("SCAN_RESULT|"):
                    raise RuntimeError("结构读取进程返回了其他任务的编号")
                if line and not is_process_startup_noise(line):
                    log(line)
        except OSError as error:
            if self.controller.cancel_requested:
                raise ProcessCancelled("ODB structure scan cancelled") from error
            raise RuntimeError("结构读取进程通信失败") from error
        if self.controller.cancel_requested:
            raise ProcessCancelled("ODB structure scan cancelled")
        raise RuntimeError(f"结构读取进程未返回任务 {ticket} 的结果")

    def close(self):
        # Drain any final launcher output. EOF tells the worker to leave its input loop.
        try:
            self.process.communicate()
        finally:
            self.controller.detach(self.process)
        if self.process.returncode and not self.controller.cancel_requested:
            raise RuntimeError(f"结构读取进程异常退出，退出码 {self.process.returncode}")


class ScanSessions:
    """Dispatch still owns admission, cancellation, progress and per-file callbacks."""

    def __init__(self, abaqus_command: str, folder: Path, scratch: Path, controller):
        self.command = _bat_command([
            abaqus_command, "python", str(abaqus_script("scan_odb.py")),
            "--folder", str(folder), "--session", str(scratch), "--parameters-only", "--frame-counts",
        ])
        self.controller = controller
        self.idle = LifoQueue()

    def run(self, job_dir: Path, log):
        try:
            session = self.idle.get_nowait()
        except Empty:
            session = _Session(self.command, job_dir, self.controller)
        try:
            if self.controller.cancel_requested:
                raise ProcessCancelled("ODB structure scan cancelled")
            session.read(job_dir.name, log)
        except BaseException:
            session.close()
            raise
        if session.count >= MAX_FILES:
            session.close()
        else:
            self.idle.put(session)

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
