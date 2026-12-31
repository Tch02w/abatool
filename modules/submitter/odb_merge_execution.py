"""Qt-free protected ODB merge execution shared by native frontends."""

from __future__ import annotations

import errno
import json
import logging
import os
import shutil
import time
from collections.abc import Callable
from pathlib import Path

from modules.postprocessor.config import abaqus_script
from modules.postprocessor.process_runner import (
    ProcessCancelled,
    ProcessController,
    run_process,
)

from .odb_merge_core import (
    MergeConflictPolicy,
    OdbMergeError,
    OdbMergeRequest,
    OdbMergeResult,
    build_merge_plan,
)
from .odb_merge_publication import (
    COPY_MARKER,
    PREPARED_RECEIPT,
    PREVIOUS_TARGET,
    check_receipt,
    file_identity,
    publish_receipt,
    verified_report,
)

_COPY_CHUNK = 8 * 1024 * 1024
_COPY_INTERVAL_SECONDS = 0.5

ProgressCallback = Callable[[int, str], None]
LogCallback = Callable[[str], None]


class _ExtraInitialHistoryZero(OdbMergeError):
    """The native join added exactly one zero to a resumed real series."""


def _identity(path: Path) -> tuple[int, int, int, int, int]:
    state = path.stat()
    return (
        state.st_dev,
        state.st_ino,
        state.st_size,
        state.st_mtime_ns,
        state.st_ctime_ns,
    )


def execute_odb_merge(
    request: OdbMergeRequest,
    progress: ProgressCallback | None = None,
    log: LogCallback | None = None,
    controller: ProcessController | None = None,
) -> OdbMergeResult:
    """Execute one merge without modifying either source ODB."""

    effective_controller = controller or ProcessController()
    plan = build_merge_plan(request)
    keep_staging = False
    published: list[Path] = []
    source_identities = {
        path: _identity(path)
        for path in (plan.request.original_odb, plan.request.restart_odb)
    }
    target = plan.request.output_odb
    overwrite = plan.request.conflict_policy == MergeConflictPolicy.OVERWRITE
    initial_target = _identity(target) if overwrite and target.exists() else None
    validation_file = plan.staging_dir / "merge_validation.json"
    attempt = plan.staging_dir.name.rsplit("-", 1)[-1]
    published_validation = target.with_suffix(f".{attempt}.merge-validation.json")

    def report(percent: int, phase: str) -> None:
        if progress is not None:
            progress(max(0, min(100, int(percent))), phase)

    def check_cancelled() -> None:
        if effective_controller.cancel_requested:
            raise ProcessCancelled("ODB merge cancelled by user")

    def check_sources() -> None:
        for path, identity in source_identities.items():
            if _identity(path) != identity:
                raise OdbMergeError(f"合并期间源 ODB 发生变化，结果未发布：{path}")

    def copy_file(
        source: Path, destination: Path, start: int, end: int, label: str
    ) -> None:
        report(start, label + "…")
        check_cancelled()
        copied = 0
        with source.open("rb") as source_file, destination.open("xb") as target_file:
            total = os.fstat(source_file.fileno()).st_size
            next_update = time.monotonic() + _COPY_INTERVAL_SECONDS
            buffer = bytearray(min(total, _COPY_CHUNK))
            view = memoryview(buffer)
            while size := source_file.readinto(buffer):
                if target_file.write(view[:size]) != size:
                    raise OdbMergeError(f"合并副本写入不完整：{destination.name}")
                copied += size
                check_cancelled()
                if copied > total:
                    raise OdbMergeError(f"复制期间文件大小发生变化：{source}")
                if (
                    progress is not None
                    and copied < total
                    and time.monotonic() >= next_update
                ):
                    percent = start + (end - start) * copied // total
                    report(
                        percent,
                        f"{label} · {copied / 1048576:.1f} / {total / 1048576:.1f} MiB",
                    )
                    check_cancelled()
                    next_update = time.monotonic() + _COPY_INTERVAL_SECONDS
        if copied != total or total == 0:
            raise OdbMergeError(f"复制期间文件大小发生变化：{source}")
        shutil.copystat(source, destination)

    def run(arguments: tuple[str, ...]) -> str:
        captured: list[str] = []
        validation_marker: str | None = None
        disk_full = False

        validating = arguments[:2] == plan.validation_arguments[:2]
        last_frame = total_frames = 0

        def capture(message: str) -> None:
            nonlocal validation_marker, disk_full, last_frame, total_frames
            if validating and message.startswith("ABASUB_ODB_FRAMES|"):
                # Progress is advisory. Only the checked receipt authorizes publication.
                parts = message.split("|")
                if len(parts) == 3 and all(
                    v.isascii() and v.isdecimal() and len(v) <= 12 for v in parts[1:]
                ):
                    done, total = int(parts[1]), int(parts[2])
                    if last_frame < done <= total and total_frames in (0, total):
                        last_frame, total_frames = done, total
                        start = 88 if arguments[-1] == "--restored" else 82
                        report(
                            start + (89 - start) * done // total,
                            f"已核对场输出 {done} / {total} 帧",
                        )
                return
            captured.append(message)
            disk_full = disk_full or any(
                text in message.casefold()
                for text in (
                    "no space left on device",
                    "there is not enough space on the disk",
                    "磁盘空间不足",
                )
            )
            if arguments[0] == "python" and message.startswith(
                (
                    "ABASUB_ODB_VALIDATION_FAILED|",
                    "ABASUB_ODB_EXTRA_INITIAL_ZERO|",
                    "ABASUB_ODB_RESTORE_FAILED|",
                )
            ):
                validation_marker = message
            if log is not None:
                log(message)

        try:
            run_process(
                [plan.request.abaqus_command, *arguments],
                plan.staging_dir,
                capture,
                effective_controller,
            )
        except ProcessCancelled:
            raise
        except RuntimeError:
            if validation_marker is None and not disk_full:
                raise
        if disk_full:
            raise OdbMergeError("目标磁盘或 Abaqus 临时目录空间不足，合并未发布。")
        if validation_marker is not None:
            category, _, detail = validation_marker.partition("|")
            validation_reason = json.loads(detail)
            if not isinstance(validation_reason, str):
                raise OdbMergeError("ODB 合并内容校验返回了无效的错误说明。")
            if category == "ABASUB_ODB_EXTRA_INITIAL_ZERO":
                raise _ExtraInitialHistoryZero(validation_reason)
            if category == "ABASUB_ODB_RESTORE_FAILED":
                raise OdbMergeError(f"无法保留源历史，合并未发布：{validation_reason}")
            if validation_reason.startswith(
                "History contains samples not present in the source: "
            ):
                channel = validation_reason.partition(": ")[2]
                raise OdbMergeError(
                    f"合并后的历史含源文件未记录的样本：{channel}。请分段查看源历史；"
                    "只需场结果时，可取消勾选历史输出后重新执行。"
                )
            raise OdbMergeError(f"ODB 合并内容校验失败：{validation_reason}")
        return "\n".join(captured)

    def publish(source: Path, destination: Path, *, overwrite: bool = False) -> None:
        if overwrite:
            os.replace(source, destination)
            published.append(destination)
            return
        try:
            os.link(source, destination)
        except FileExistsError as exc:
            raise OdbMergeError(f"发布结果时目标文件已存在：{destination}") from exc
        except OSError as exc:
            raise OdbMergeError(f"无法发布文件到 {destination}：{exc}") from exc
        published.append(destination)
        source.unlink()

    # A pre-existing folder belongs to another attempt or its recovery evidence.
    plan.staging_dir.mkdir()
    try:
        marker = plan.staging_dir / COPY_MARKER
        marker.write_bytes(attempt.encode("ascii"))
        copy_file(
            plan.request.original_odb,
            plan.staged_original_backup,
            5,
            25,
            "正在复制原始 ODB 的安全副本",
        )
        original_copy = _identity(plan.staged_original_backup)
        copy_file(
            plan.request.restart_odb,
            plan.staged_restart_backup,
            25,
            45,
            "正在复制重启动 ODB 的安全副本",
        )
        restart_copy = _identity(plan.staged_restart_backup)

        def check_copies() -> None:
            for path, expected in (
                (plan.staged_original_backup, original_copy),
                (plan.staged_restart_backup, restart_copy),
            ):
                if path.is_symlink() or _identity(path) != expected:
                    raise OdbMergeError(f"合并期间隔离副本发生变化，结果未发布：{path}")

        copy_file(
            plan.staged_original_backup,
            plan.working_odb,
            45,
            60,
            "正在创建隔离合并工作副本",
        )

        check_cancelled()
        check_sources()
        shutil.copyfile(abaqus_script("validate_odb_merge.py"), plan.validation_script)
        marker.unlink()
        report(60, "正在执行 Abaqus restartjoin…")
        if log is not None:
            log(f"命令：{plan.command_preview()}")
        run(plan.restartjoin_arguments)
        if (
            not plan.restartjoin_output_odb.is_file()
            or plan.restartjoin_output_odb.stat().st_size <= 0
        ):
            raise OdbMergeError("restartjoin 未生成有效的非空 ODB。")

        check_copies()
        candidate_id = _identity(plan.restartjoin_output_odb)[:2]
        report(82, "正在核对分析步、帧数和历史输出…")
        restored_history = False
        try:
            validation_output = run(plan.validation_arguments)
        except _ExtraInitialHistoryZero as extra:
            if not request.include_history:
                raise
            check_cancelled()
            check_sources()
            check_copies()
            report(84, "检测到额外的起始零点，正在按源记录重建历史…")
            check_cancelled()
            if log:
                log(f"历史通道多出起始零点：{extra}")
            # Release the rejected utility output before copying another large ODB.
            # Both names were reserved in this invocation's private staging folder.
            for private_path in {plan.working_odb, plan.restartjoin_output_odb}:
                if private_path.resolve().parent != plan.staging_dir.resolve():
                    raise OdbMergeError("合并工作副本路径已改变。")
                private_path.unlink()
            if (
                shutil.disk_usage(plan.staging_dir).free
                < plan.staged_original_backup.stat().st_size
            ):
                raise OdbMergeError(
                    "目标磁盘空间不足，无法创建历史重建所需的工作副本。"
                )
            copy_file(
                plan.staged_original_backup,
                plan.working_odb,
                84,
                86,
                "正在复制历史重建所需的工作副本",
            )
            run(tuple(arg for arg in plan.restartjoin_arguments if arg != "history"))
            check_cancelled()
            worker = plan.staging_dir / "restore_odb_history.py"
            shutil.copyfile(abaqus_script(worker.name), worker)
            restore_output = run(
                (
                    "python",
                    worker.name,
                    plan.staged_original_backup.name,
                    plan.staged_restart_backup.name,
                    plan.restartjoin_output_odb.name,
                )
            )
            if "ABASUB_ODB_HISTORY_RESTORED" not in restore_output.splitlines():
                raise OdbMergeError("历史数据重建未完成，合并未发布。")
            check_cancelled()
            check_copies()
            candidate_id = _identity(plan.restartjoin_output_odb)[:2]
            report(88, "正在重新打开结果，逐项核对场帧、历史位置及数据…")
            check_cancelled()
            validation_output = run((*plan.validation_arguments, "--restored"))
            restored_history = True
        if "ABASUB_ODB_VALIDATION_OK" not in validation_output.splitlines():
            raise OdbMergeError("Abaqus 未返回 ODB 只读验证成功标记。")
        try:
            validation = json.loads(validation_file.read_text(encoding="utf-8"))
            expected_paths = {
                "originalPath": plan.staged_original_backup,
                "restartPath": plan.staged_restart_backup,
                "joinedPath": plan.restartjoin_output_odb,
            }
            if (
                not verified_report(validation, plan.request.include_history)
                or (
                    restored_history
                    and validation.get("historyMethod") != "source-samples"
                )
                or any(
                    Path(validation.get(key, "")).resolve() != value.resolve()
                    for key, value in expected_paths.items()
                )
            ):
                raise ValueError("验证回执与本次合并输入不符")
        except (OSError, ValueError, TypeError, AttributeError) as error:
            raise OdbMergeError(f"合并内容校验未生成有效回执：{error}") from error

        empty_frame_steps = tuple(
            step["name"] for step in validation["steps"] if step["frames"] == 0
        )
        if empty_frame_steps and log is not None:
            log(
                "以下分析步没有结果帧，已按源文件保留；合并成功不表示计算完成："
                + "、".join(empty_frame_steps)
            )
        check_cancelled()
        check_sources()
        check_copies()

        # Compare the pre-open file ID and the post-open validation stamp.
        candidate = _identity(plan.restartjoin_output_odb)
        if candidate[:2] != candidate_id or validation.get("checkedFile") != {
            "fileId": str(candidate[1]),
            "size": str(candidate[2]),
            "mtimeNs": str(candidate[3]),
        }:
            raise OdbMergeError("候选 ODB 与实际校验文件不一致，合并未发布。")

        def check_candidate() -> None:
            path = plan.restartjoin_output_odb
            if (
                path.is_symlink()
                or not path.is_file()
                or candidate[2] <= 0
                or _identity(path) != candidate
            ):
                raise OdbMergeError(
                    "只读验证期间或发布前候选 ODB 发生变化，结果未发布。"
                )

        check_candidate()
        validation.update(
            originalPath=str(plan.request.original_odb),
            restartPath=str(plan.request.restart_odb),
            joinedPath=str(plan.request.output_odb),
            originalBackup=str(plan.original_backup),
            restartBackup=str(plan.restart_backup),
            attemptId=attempt,
            validatedFile=file_identity(plan.restartjoin_output_odb),
            originalBackupFile=file_identity(plan.staged_original_backup),
            restartBackupFile=file_identity(plan.staged_restart_backup),
        )
        prepared = plan.staging_dir / PREPARED_RECEIPT
        previous = plan.staging_dir / PREVIOUS_TARGET
        if (
            overwrite
            and (_identity(target) if target.exists() else None) != initial_target
        ):
            raise OdbMergeError(
                "合并期间目标 ODB 发生变化，未覆盖。请重新检查合并计划。"
            )
        if initial_target is not None:
            validation["previousFile"] = file_identity(target)
            try:
                os.link(plan.request.output_odb, previous)
            except PermissionError, NotImplementedError:
                # File-specific ACLs may allow replacement but forbid linking the old target.
                copy_file(
                    plan.request.output_odb,
                    previous,
                    89,
                    92,
                    "正在保留替换前的目标 ODB",
                )
            validation["previousBackupFile"] = file_identity(previous)
            if file_identity(plan.request.output_odb) != validation["previousFile"]:
                raise OdbMergeError("发布准备期间已有目标 ODB 发生变化。")
        payload = json.dumps(validation, ensure_ascii=False, indent=2).encode("utf-8")
        with prepared.open("xb") as stream:
            stream.write(payload)
        if published_validation.exists():
            raise OdbMergeError(f"目标目录已有本次编号的回执：{published_validation}")
        check_cancelled()
        check_sources()
        report(92, "正在保存安全副本并发布合并结果…")
        publish(plan.staged_original_backup, plan.original_backup)
        publish(plan.staged_restart_backup, plan.restart_backup)
        for path, key in (
            (plan.original_backup, "originalBackupFile"),
            (plan.restart_backup, "restartBackupFile"),
        ):
            if path.is_symlink() or (
                validation[key] and file_identity(path) != validation[key]
            ):
                raise OdbMergeError(f"发布期间安全副本发生变化，合并未发布：{path}")
        # Only the original overwrite decision authorizes replacement.
        # Do not infer permission from files currently in the staging folder.
        check_sources()
        check_candidate()
        check_receipt(prepared, payload)
        if initial_target is not None and (
            previous.is_symlink()
            or not previous.is_file()
            or not validation["previousBackupFile"]
            or file_identity(previous) != validation["previousBackupFile"]
            or target.is_symlink()
            or not target.is_file()
            or not validation["previousFile"]
            or file_identity(target) != validation["previousFile"]
        ):
            raise OdbMergeError("已有目标或回滚副本在最终替换前发生变化，合并未发布。")
        publish(
            plan.restartjoin_output_odb, target, overwrite=initial_target is not None
        )
        # Readers must never see a public success receipt before its ODB is in place.
        publish_receipt(prepared, published_validation, validation, payload)
        published.append(published_validation)
        try:
            report(100, "ODB 合并与只读验证完成。")
        except Exception:  # Observers cannot undo a committed ODB and receipt.
            logging.getLogger(__name__).exception("ODB 已发布，但完成进度通知失败")
        return OdbMergeResult(
            output_odb=plan.request.output_odb,
            original_backup=plan.original_backup,
            restart_backup=plan.restart_backup,
            command=plan.command_preview(),
            validation_report=published_validation,
            empty_frame_steps=empty_frame_steps,
        )
    except BaseException as error:
        # If only the last small receipt failed, restore the old result by its
        # same-volume link. Do not overwrite a target changed by another writer.
        if (
            plan.request.output_odb in published
            and published_validation not in published
        ):
            keep_staging = True
            try:
                if (
                    plan.request.output_odb.is_symlink()
                    or not validation["validatedFile"]
                    or file_identity(plan.request.output_odb)
                    != validation["validatedFile"]
                ):
                    raise OdbMergeError("目标文件身份已改变")
                if "previousFile" in validation:
                    if (
                        previous.is_symlink()
                        or not validation["previousBackupFile"]
                        or file_identity(previous) != validation["previousBackupFile"]
                    ):
                        raise OdbMergeError("旧目标备份身份已改变")
                    os.replace(previous, plan.request.output_odb)
                else:
                    plan.request.output_odb.unlink()
            except (OSError, OdbMergeError) as rollback_error:
                raise OdbMergeError(
                    f"发布回执失败且暂时无法恢复目标。请保留 {plan.staging_dir} 并核对目标：{rollback_error}"
                ) from error
            published.remove(plan.request.output_odb)
            keep_staging = False
        if plan.request.output_odb not in published:
            # Never remove a different file that has taken a backup name.
            for path, key in (
                (plan.restart_backup, "restartBackupFile"),
                (plan.original_backup, "originalBackupFile"),
            ):
                if path not in published:
                    continue
                try:
                    if (
                        not path.is_symlink()
                        and validation[key]
                        and file_identity(path) == validation[key]
                    ):
                        path.unlink()
                except FileNotFoundError:
                    pass
                except OSError:
                    logging.getLogger(__name__).warning(
                        "无法撤回合并备份：%s", path, exc_info=True
                    )
        if (
            plan.request.output_odb not in published
            and isinstance(error, OSError)
            and (
                error.errno == errno.ENOSPC
                or getattr(error, "winerror", None) in (39, 112)
            )
        ):
            raise OdbMergeError("目标磁盘空间不足，ODB 合并未发布。") from error
        raise
    finally:
        if not keep_staging:
            shutil.rmtree(plan.staging_dir, ignore_errors=True)


__all__ = [
    "LogCallback",
    "ProgressCallback",
    "execute_odb_merge",
]
