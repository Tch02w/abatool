"""Validate Windows worker and transfer receipts before mutating a remote job."""
from __future__ import annotations

import ntpath
import re
from pathlib import Path

from modules.submitter.remote_connection import RemoteConnectionError


class InvalidRemoteReceipt(RemoteConnectionError):
    """A reply from the remote side cannot confirm the requested operation."""


def work_directory(receipt: dict) -> str:
    path = receipt.get("work_directory")
    if not isinstance(path, str) or not path.strip() or "\0" in path:
        raise InvalidRemoteReceipt("服务器工作目录回执缺少有效的 work_directory。")
    return path


def _same_path(value: object, expected: str) -> bool:
    # Compare strings only. A response must not cause local access to a server path.
    return (isinstance(value, str) and bool(value)
            and ntpath.normcase(ntpath.normpath(value)) == ntpath.normcase(ntpath.normpath(expected)))


def check_upload(receipt: object, source: Path, destination: str, size: int, profile_name: str) -> None:
    if (not isinstance(receipt, dict) or receipt.get("direction") != "upload"
            or not profile_name.strip() or receipt.get("profileName") != profile_name
            or not _same_path(receipt.get("source"), str(source))
            or not _same_path(receipt.get("destination"), destination)
            or type(receipt.get("sizeBytes")) is not int or receipt["sizeBytes"] != size):
        raise InvalidRemoteReceipt(f"上传回执缺失或与服务器配置、文件路径、大小不符：{source.name}")


def start_identity(receipt: dict, operation_id: str) -> tuple[int, str]:
    pid = receipt.get("process_id")
    ticks = receipt.get("process_start_ticks")
    # PowerShell returns .NET DateTime ticks as text to avoid JSON precision loss.
    if (receipt.get("state") != "started" or receipt.get("operation_id") != operation_id
            or type(pid) is not int or not 0 < pid <= 2_147_483_647
            or not isinstance(ticks, str) or (ticks != "exited" and (
                not re.fullmatch("[1-9][0-9]{0,18}", ticks) or int(ticks) > 3_155_378_975_999_999_999
            ))):
        raise InvalidRemoteReceipt("远端启动回执缺少有效的原任务或进程身份，未重复提交。")
    return pid, ticks


def valid_history(receipt: dict, signature: str) -> bool:
    history = receipt.get("history")
    return (receipt.get("history_signature") == signature and isinstance(history, dict)
            and all(key in ("error", "terminated", "completed") and source in ("sta", "log", "dat", "msg")
                    for key, source in history.items()))


def valid_status(receipt: dict) -> bool:
    return (all(type(receipt.get(key)) is bool for key in ("probe_complete", "process_active", "lock_exists"))
            and isinstance(receipt.get("output_signature"), str) and bool(receipt["output_signature"].strip())
            and all(isinstance(receipt.get(key + "_tail"), str) for key in ("sta", "log", "dat", "msg")))
