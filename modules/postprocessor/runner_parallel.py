"""Cancellable orchestration of multiple independent Abaqus CAE processes."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from pathlib import Path

from .config import abaqus_script
from .member_cae import MemberCae
from .process_runner import (
    ProcessCancelled,
    ProcessController,
    run_process,
    scan_field_ranges,
)

LogCallback = Callable[[str], None]


class MultiProcessController(ProcessController):
    """Share one cancellation scope across all workers in a GUI batch."""


def _numeric_progress(line: str) -> str:
    report = re.fullmatch(r"FREEBODY_REPORT\|(\d+)\|(verified|native|fallback)\|(\d+)\|(\d+\.\d+)", line)
    if report:
        sequence, method, matches, seconds = report.groups()
        detail = {
            "verified": f"逐截面计算，已核对 {matches} 个位置",
            "native": "整帧计算",
            "fallback": "逐截面校验不符，已改用整帧计算",
        }[method]
        return f"帧序号 {sequence} · {detail} · 截面报告用时 {seconds} 秒"
    event = re.fullmatch(
        r"FREEBODY_(START|DONE)\|(\d+)\|(\d+)\|(\d+)\|(\d+)(?:\|(\d+\.\d+))?", line
    )
    if event is None:
        return line
    action, current, total, sequence, cuts, elapsed = event.groups()
    if (action == "DONE") != bool(elapsed):
        return line
    status = f"完成，用时 {elapsed} 秒" if elapsed else "开始计算"
    return f"截面力 {current}/{total} · 帧序号 {sequence} · {cuts} 个截面 · {status}"


def run_job(
    abaqus_command: str,
    job_config_path: Path,
    log: LogCallback | None = None,
    controller: MultiProcessController | None = None,
    session: MemberCae | None = None,
) -> None:
    def receive(line):
        if log:
            log(_numeric_progress(line))

    if session is not None:
        session.request("numeric", job_config_path, receive)
        return
    run_process(
        [
            abaqus_command,
            "cae",
            f"noGUI={abaqus_script('extract_job_worker.py')}",
            "--",
            str(job_config_path),
        ],
        job_config_path.parent,
        receive if log else None,
        controller,
    )


def render_group_contours(
    abaqus_command: str,
    job_config_path: Path,
    log: LogCallback | None = None,
    controller: MultiProcessController | None = None,
    session: MemberCae | None = None,
    *,
    notify_frames: bool = False,
) -> None:
    config = json.loads(job_config_path.read_text(encoding="utf-8"))
    request_id = config.get("render_request_id")
    command = [abaqus_command, "cae", f"noGUI={abaqus_script('render_group_contours.py')}",
               "--", str(job_config_path)]
    if notify_frames:
        command.append("--notify-frames")
    process_error = None
    try:
        if session is not None and session.active:
            session.request("render", job_config_path, log, notify=notify_frames)
            session.close()
        else:
            run_process(command, job_config_path.parent, log, controller)
    except ProcessCancelled:
        raise
    except RuntimeError as exc:
        if not request_id:
            raise
        process_error = exc
    if not request_id:
        return
    # Some CAE versions exit zero after a script error. Require this invocation's receipt.
    try:
        metadata = json.loads((Path(config["output_dir"]) / "metadata.json").read_text(encoding="utf-8"))
        receipt = metadata["group_render_receipt"]
        if receipt["request_id"] != request_id:
            raise ValueError("渲染回执不属于本次请求")
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise RuntimeError(f"{config['odb_path']} 未返回本次有效的出图回执：{process_error or exc}") from exc
    if receipt.get("status") != "succeeded":
        raise RuntimeError(receipt.get("error") or "云图渲染失败，请检查渲染日志")
    if process_error:
        raise process_error
    timing = metadata.get("cae_render_ms")
    if timing and log:
        details = ""
        if all(key in timing for key in ("fieldLookup", "frameSwitch", "limits")):
            details = (
                f" · 场检查 {timing['fieldLookup']} ms · 切帧 {timing['frameSwitch']} ms"
                f" · 色标 {timing['limits']} ms"
            )
        log(f"CAE 渲染 {timing['fields']} ms{details} · 动画帧写出 {timing['frames']} ms · 静图写出 {timing['still']} ms")


__all__ = [
    "MultiProcessController",
    "ProcessCancelled",
    "render_group_contours",
    "run_job",
    "scan_field_ranges",
]

