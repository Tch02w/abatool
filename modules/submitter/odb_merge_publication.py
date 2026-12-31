"""Identify a locally published ODB after a control-plane process interruption."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from .odb_merge_core import (
    MergeConflictPolicy,
    OdbMergeError,
    OdbMergeRequest,
    _is_later_output,
    _source_stem,
    normalize_joined_output,
)

COPY_MARKER = "preparing-copies.txt"
PREPARED_RECEIPT = "publication-ready.json"
PREVIOUS_TARGET = "previous-target.odb"


def file_identity(path: Path) -> dict[str, str] | None:
    info = path.stat()
    if not info.st_dev or not info.st_ino:
        return None
    return {
        "volume": str(info.st_dev),
        "fileId": str(info.st_ino),
        "size": str(info.st_size),
        "mtimeNs": str(info.st_mtime_ns),
    }


def verified_report(data: object, include_history: bool) -> bool:
    """Apply the same minimal worker contract at validation and at recovery."""
    if (
        not isinstance(data, dict)
        or type(data.get("schemaVersion")) is not int
        or data["schemaVersion"] != 1
        or data.get("status") != "verified"
        or data.get("includeHistory") is not include_history
    ):
        return False
    steps = data.get("steps")
    if not isinstance(steps, list) or not steps:
        return False
    seen = set()
    for step in steps:
        if (
            not isinstance(step, dict)
            or not isinstance(step.get("name"), str)
            or not step["name"].strip()
            or step["name"] in seen
            or type(step.get("frames")) is not int
            or step["frames"] < 0
        ):
            return False
        seen.add(step["name"])
    return True


def check_receipt(path: Path, payload: bytes) -> None:
    if (
        path.is_symlink()
        or not path.is_file()
        or path.stat().st_size != len(payload)
        or path.read_bytes() != payload
    ):
        raise OdbMergeError("合并校验回执发生变化，无法确认发布。")


def publish_receipt(
    prepared: Path, receipt: Path, validation: dict, payload: bytes
) -> None:
    def check_files() -> None:
        for key, stamp in (
            ("joinedPath", "validatedFile"),
            ("originalBackup", "originalBackupFile"),
            ("restartBackup", "restartBackupFile"),
        ):
            path = Path(validation[key])
            if (
                path.is_symlink()
                or not path.is_file()
                or (validation[stamp] and file_identity(path) != validation[stamp])
            ):
                raise OdbMergeError(f"发布回执时文件已改变：{path}")

    check_receipt(prepared, payload)
    check_files()
    os.link(prepared, receipt)
    confirmed = False
    try:
        check_receipt(receipt, payload)
        check_files()
        confirmed = True
    finally:
        if not confirmed and not receipt.is_symlink() and receipt.samefile(prepared):
            receipt.unlink()


def recover_publication(request: OdbMergeRequest, attempt: str) -> str:
    """Return a conservative operator message. Never rerun or replace the ODB."""
    if not re.fullmatch("[0-9a-f]{32}", attempt):
        return ""
    target = normalize_joined_output(request.output_odb).absolute()
    stage = target.parent / (".abasub-odb-merge-" + attempt)
    prepared = stage / PREPARED_RECEIPT
    direct = target.with_suffix(f".{attempt}.merge-validation.json")
    try:
        if stage.is_symlink() or stage.is_junction():
            return ""
        # Only a private, attempt-specific marker written before the very first
        # copy and removed before restartjoin can identify this early exit.
        marker = stage / COPY_MARKER
        if (
            marker.is_file()
            and not marker.is_symlink()
            and not prepared.exists()
            and not direct.exists()
            and marker.stat().st_size == len(attempt)
            and marker.read_bytes() == attempt.encode("ascii")
        ):
            return (
                "准备隔离副本时中断，本次尚未调用 restartjoin，未发布新结果。"
                f"请保留未完成的副本供核对：{stage}"
            )
        if prepared.is_file():
            path = prepared
        elif direct.is_file():
            path = direct
        elif request.conflict_policy == MergeConflictPolicy.AUTO_NUMBER:
            # Execution may have numbered the output again after acceptance.
            files = list(target.parent.glob(f"*.{attempt}.merge-validation.json"))
            if len(files) != 1:
                return ""
            path = files[0]
        else:
            return ""
        if path.is_symlink():
            return ""
        payload = path.read_bytes()
        validation = json.loads(payload)
        if not verified_report(validation, request.include_history):
            return ""
        output = Path(validation["joinedPath"])
        if output != target and (
            request.conflict_policy != MergeConflictPolicy.AUTO_NUMBER
            or not _is_later_output(target, output)
        ):
            return ""
        receipt = output.with_suffix(f".{attempt}.merge-validation.json")
        if (
            validation.get("attemptId") != attempt
            or Path(validation["originalPath"]) != request.original_odb
            or Path(validation["restartPath"]) != request.restart_odb
            or path not in (prepared, receipt)
        ):
            return ""
        identity = validation.get("validatedFile")
        if not identity:
            return "无法取得可靠的本机文件身份，发布状态待核对。"
        # Older receipts predate the worker stamp. If present, the worker
        # and publisher must agree on the exact version of the joined ODB.
        if "checkedFile" in validation and validation["checkedFile"] != {
            key: identity[key] for key in ("fileId", "size", "mtimeNs")
        }:
            return "校验与发布记录的文件身份不一致，已保留现场。"
        if not output.exists():
            return "目标位置没有 ODB，无法确认本次输出。"
        if output.is_symlink() or not output.is_file():
            return "目标位置已变更，无法确认发布。"
        if file_identity(output) != identity:
            previous = stage / PREVIOUS_TARGET
            if (
                validation.get("previousFile")
                and previous.is_file()
                and not previous.is_symlink()
                and file_identity(output) == validation["previousFile"]
            ):
                return "当前目标仍是替换前的 ODB，未确认本次结果已发布。"
            return "当前目标与已验证候选的本机文件身份不符，无法确认已发布。请保留现有文件。"
        backups = []
        for prefix, source in (
            ("original", request.original_odb),
            ("restart", request.restart_odb),
        ):
            backup = Path(validation[prefix + "Backup"])
            stamp = validation.get(prefix + "BackupFile")
            name = re.escape(_source_stem(source)) + r"_original(?:_\d+)?\.odb"
            if (
                backup.parent != output.parent
                or not re.fullmatch(name, backup.name, re.IGNORECASE)
                or backup
                in (output, request.original_odb, request.restart_odb, *backups)
                or backup.is_symlink()
                or not stamp
                or file_identity(backup) != stamp
            ):
                return "目标身份一致，但无法确认本次源备份完整，已保留现场。"
            backups.append(backup)
        if path == prepared:
            if receipt.exists():
                if receipt.is_symlink() or receipt.read_bytes() != payload:
                    return (
                        "目标与已验证候选身份一致，但已有同名回执内容不符，已保留现场。"
                    )
            else:
                # Same-volume, exclusive creation. Never overwrite another receipt.
                publish_receipt(prepared, receipt, validation, payload)
        return f"已确认目标是本次验证过的本机 ODB，校验回执已保存：{receipt}。"
    except (
        OSError,
        UnicodeError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        OdbMergeError,
    ):
        return "无法核对本次发布文件和回执，请保留目标与工作目录。"
