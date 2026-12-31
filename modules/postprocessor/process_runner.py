from __future__ import annotations

import json
import locale
import os
import subprocess
import threading
from collections.abc import Callable, Iterable
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING, Protocol

from .config import abaqus_script
from .worker_tree import WorkerTree

if TYPE_CHECKING:
    from .member_cae import MemberCae
    from .parallel_activity import ParallelActivity
    from .scan_sessions import PrescanSessions

LogCallback = Callable[[str], None]


def is_process_startup_noise(line: str) -> bool:
    """Return True for compiler-environment banners unrelated to ODB work."""

    text = line.strip()
    lowered = text.casefold()
    if len(text) >= 20 and set(text) == {"*"}:
        return True
    if lowered.startswith("** visual studio") and "developer command prompt" in lowered:
        return True
    if (
        lowered.startswith("** copyright (c)")
        and "microsoft corporation" in lowered
    ):
        return True
    if lowered.startswith("[debug:ext\\vcvars.bat]"):
        return True
    if lowered.startswith("[vcvarsall.bat] environment initialized for:"):
        return True
    return (
        "warning: vars.bat does not set up dependencies when invoked directly"
        in lowered
        and "dpc++" in lowered
    )


class ProcessCancelled(RuntimeError):
    pass


class ProcessTracker(Protocol):
    """Shared cancellation interface for the single and parallel runners."""

    cancel_requested: bool

    def attach(self, process: subprocess.Popen[bytes]) -> None: ...

    def detach(self, process: subprocess.Popen[bytes]) -> None: ...


class ProcessController:
    """Track a request's workers from launch until their pipes have drained."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._processes: dict[subprocess.Popen[bytes], WorkerTree] = {}
        self.activity: ParallelActivity | None = None
        self.cancel_requested = False

    def attach(self, process: subprocess.Popen[bytes]) -> None:
        with self._lock:
            if process in self._processes:
                return
            tree = self._processes[process] = WorkerTree(process)
            if self.activity:
                self.activity.track(process)
            cancel_now = self.cancel_requested
        if cancel_now:
            tree.terminate()

    def detach(self, process: subprocess.Popen[bytes]) -> None:
        with self._lock:
            tree = self._processes.pop(process, None)
            if tree and self.activity:
                self.activity.untrack(process)
        if tree:
            tree.close()

    @property
    def active_count(self) -> int:
        with self._lock:
            return sum(process.poll() is None for process in self._processes)

    def cancel(self) -> None:
        with self._lock:
            if self.cancel_requested:
                return
            self.cancel_requested = True
            trees = tuple(self._processes.values())
        for tree in trees:
            tree.terminate()


def _bat_command(arguments: Iterable[str]) -> str:
    return subprocess.list2cmdline([str(item) for item in arguments])


def _native_output_encodings() -> tuple[str, ...]:
    if os.name != "nt":
        return (locale.getencoding(),)
    import ctypes

    console_page = ctypes.windll.kernel32.GetConsoleOutputCP()
    fallback = ("oem", locale.getencoding())
    return (f"cp{console_page}", *fallback) if console_page else fallback


def _decode_process_line(raw: bytes, native_encodings: tuple[str, ...]) -> str:
    # Python workers and cmd.exe can write different encodings to the same pipe.
    for encoding in ("utf-8-sig", *native_encodings):
        try:
            return raw.decode(encoding)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("utf-8", errors="backslashreplace")


def run_process(
    arguments: list[str],
    cwd: Path,
    log: LogCallback | None = None,
    controller: ProcessTracker | None = None,
) -> None:
    if controller is not None and controller.cancel_requested:
        raise ProcessCancelled("Process cancelled by user")
    command = _bat_command(arguments)
    native_encodings = _native_output_encodings()
    process = subprocess.Popen(
        command,
        cwd=str(cwd),
        shell=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    if controller is not None:
        controller.attach(process)
    try:
        assert process.stdout is not None
        with process.stdout:
            for raw in process.stdout:
                if controller is not None and controller.cancel_requested:
                    continue  # Drain pending output without publishing stale progress.
                for line in raw.splitlines():
                    message = _decode_process_line(line, native_encodings).rstrip()
                    if log and not is_process_startup_noise(message):
                        log(message)
        code = process.wait()
    finally:
        if controller is not None:
            controller.detach(process)
    if controller is not None and controller.cancel_requested:
        raise ProcessCancelled("Process cancelled by user")
    if code:
        raise RuntimeError(f"Command failed with exit code {code}: {command}")


def scan_folder(
    abaqus_command: str,
    odb_folder: Path,
    cache_dir: Path,
    log: LogCallback | None = None,
    controller: ProcessController | None = None,
) -> dict:
    cache_dir.mkdir(parents=True, exist_ok=True)
    output = cache_dir / "scan_report.json"
    try:
        run_process(
            [
                abaqus_command,
                "python",
                str(abaqus_script("scan_odb.py")),
                "--folder",
                str(odb_folder),
                "--output",
                str(output),
            ],
            cache_dir,
            log,
            controller,
        )
    except ProcessCancelled:
        if not output.exists():
            raise
        with output.open("r", encoding="utf-8") as stream:
            payload = json.load(stream)
        payload["cancelled"] = True
        return payload
    with output.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def scan_field_ranges(
    abaqus_command: str,
    job_config_path: Path,
    output_path: Path,
    log: LogCallback | None = None,
    controller: ProcessTracker | None = None,
    sessions: PrescanSessions | MemberCae | None = None,
) -> dict:
    """Publish only a new, complete response from this invocation of CAE or Python."""
    job = job_config_path.resolve(strict=True)
    config = json.loads(job.read_bytes())
    source = Path(config["odb_path"])
    output_path.parent.mkdir(parents=True, exist_ok=True)
    # CAE can return exit code zero on a script error. Never read a previous
    # run's file, including when retrying in an existing group scratch folder.
    with TemporaryDirectory(dir=output_path.parent.resolve(), prefix=".scan-") as work:
        reply = Path(work) / "result.json"
        diagnostic = ""

        def on_log(line):
            nonlocal diagnostic
            prefix = "预扫描失败 · "
            if line.startswith(prefix):
                from .output_selection import missing_history_advice

                diagnostic = line
                selected = (config.get("output_selection") or {}).get("data", [])
                advice = missing_history_advice(line[len(prefix):], selected)
                if advice:
                    line = prefix + advice
            if log:
                if line.startswith("预扫描 · 变量 "):
                    from .result_catalog import VARIABLE_LABELS

                    parts = line.split(" · ", 3)
                    if len(parts) == 4 and parts[2] in VARIABLE_LABELS:
                        parts[2] = f"{VARIABLE_LABELS[parts[2]]}（{parts[2]}）"
                        line = " · ".join(parts)
                log(line)

        try:
            channels = config.get("scan_fields") == []
            if sessions is not None:
                sessions.run(job, reply, on_log, channels=channels)
            elif channels:
                run_process(
                    [abaqus_command, "python", str(abaqus_script("selected_values.py")), str(job), str(reply)],
                    job.parent, on_log, controller,
                )
            else:
                run_process(
                    [abaqus_command, "cae", f"noGUI={abaqus_script('scan_legend_worker.py')}",
                     "--", "--config", str(job), "--output", str(reply)],
                    job.parent, on_log, controller,
                )
        except ProcessCancelled:
            raise
        except RuntimeError as exc:
            if diagnostic:
                raise RuntimeError(f"{source.name} · {diagnostic}") from exc
            raise
        if diagnostic:
            raise RuntimeError(f"{source.name} · {diagnostic}")
        if controller and controller.cancel_requested:
            raise ProcessCancelled("Process cancelled by user")
        try:
            result = json.loads(reply.read_bytes())
            if not isinstance(result, dict) or Path(result["odb_path"]).resolve() != source.resolve():
                raise ValueError("预扫描源文件不匹配")
            rows = result["frame_catalog"]
            if not isinstance(rows, list) or not rows or any(
                not isinstance(row, dict) or row.get("SequenceIndex") != index
                or not isinstance(row.get("ranges"), dict)
                for index, row in enumerate(rows)
            ):
                raise ValueError("预扫描帧目录为空或顺序错误")
        except (OSError, ValueError, TypeError, KeyError) as exc:
            raise RuntimeError(f"{source.name} 未返回本次有效的预扫描结果，详情见运行日志。{exc}") from exc
        reply.replace(output_path)
        return result


def run_job(abaqus_command: str, job_config_path: Path, log: LogCallback | None = None) -> None:
    run_process(
        [
            abaqus_command,
            "cae",
            f"noGUI={abaqus_script('extract_job_worker.py')}",
            "--",
            str(job_config_path),
        ],
        job_config_path.parent,
        log,
    )


def render_group_contours(
    abaqus_command: str,
    job_config_path: Path,
    log: LogCallback | None = None,
) -> None:
    run_process(
        [
            abaqus_command,
            "cae",
            f"noGUI={abaqus_script('render_group_contours.py')}",
            "--",
            str(job_config_path),
        ],
        job_config_path.parent,
        log,
    )
