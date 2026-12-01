"""Read-only local preparation planning and protected per-file publication."""
from __future__ import annotations

import logging
import os
import shutil
from dataclasses import dataclass, replace
from pathlib import Path
from uuid import uuid4

from .command import queue_item_to_options, validate_options
from .constants import MAX_CPUS

RESTART_EXTENSIONS = (".odb", ".res", ".stt", ".sim", ".mdl", ".prt", ".sta", ".msg", ".dat", ".log", ".com")
RESULT_EXTENSIONS = (".odb", ".sta")
LOGGER = logging.getLogger(__name__)


class WorkspacePreparationCancelled(InterruptedError):
    pass


class LocalJobLocked(RuntimeError):
    pass


@dataclass(frozen=True)
class LocalWorkspacePlan:
    job_name: str
    source_inp: Path
    prepared_inp: Path
    work_dir: Path
    oldjob: Path | None
    oldjob_arg: str
    copies: tuple[tuple[Path, Path], ...]


def _linked(path):
    return path.is_symlink() or path.is_junction()


def prepared_input_path(source_inp: Path, active_inp: Path, job_name: str, calculation_root: str) -> Path:
    if calculation_root:
        return Path(calculation_root).resolve() / job_name / source_inp.name
    return active_inp.resolve()


def restart_reference(oldjob: Path, work_dir: Path, stage_files: bool) -> str:
    if stage_files or (work_dir / oldjob.name).resolve() == oldjob:
        return oldjob.stem
    return str(oldjob.with_suffix(""))


def restart_inputs(oldjob, work_dir):
    """Match the complete oldjob stem and suffix without relying on filesystem case rules."""
    if not oldjob.parent.is_dir():
        return []
    family = {}
    for path in oldjob.parent.iterdir():
        extension = path.suffix.casefold()
        if path.stem.casefold() != oldjob.stem.casefold() or extension not in RESTART_EXTENSIONS:
            continue
        if _linked(path):
            raise ValueError(f"Restart 前置文件是链接，无法安全暂存：{path}")
        if path.is_file():
            if extension in family:
                raise ValueError(f"源目录中存在大小写冲突的 Restart 文件：{family[extension]}、{path}")
            family[extension] = path
    return [(family[ext], work_dir / family[ext].name) for ext in RESTART_EXTENSIONS if ext in family]


def _check_restart_members(plan):
    if plan.oldjob is None or not plan.copies or not plan.work_dir.is_dir():
        return
    members = {target.name.casefold(): target for _, target in plan.copies[1:]}
    for path in plan.work_dir.iterdir():
        if path.stem.casefold() != plan.oldjob.stem.casefold() or path.suffix.casefold() not in RESTART_EXTENSIONS:
            continue
        target = members.get(path.name.casefold())
        if target is None:
            raise FileExistsError(f"工作目录中已有源目录未提供的同名前置文件：{path}。请另选计算根目录或核对前置文件。")
        if not target.exists() or not path.samefile(target):
            raise FileExistsError(f"工作目录中存在大小写冲突的前置文件：{path}、{target}")


def check_existing_results(work_dir, job_name, policy):
    if policy not in {"backup", "overwrite", "cancel"}:
        raise ValueError("existing result policy must be backup, overwrite, or cancel")
    lock = work_dir / f"{job_name}.lck"
    if lock.exists() or _linked(lock):
        raise LocalJobLocked(f"检测到同名 LCK 文件，拒绝重复提交：{lock}")
    results = [work_dir / f"{job_name}{extension}" for extension in RESULT_EXTENSIONS]
    if any(_linked(path) or (path.exists() and not path.is_file()) for path in results):
        raise ValueError("同名结果不是普通文件，拒绝覆盖或移动；请先核对目标目录")
    if policy == "cancel" and any(path.exists() or _linked(path) for path in results):
        raise RuntimeError("检测到同名结果文件，当前策略为取消提交")


def check_plan_available(plan, policy):
    check_existing_results(plan.work_dir, plan.job_name, policy)
    if plan.oldjob is not None:
        for lock in (plan.oldjob.with_suffix(".lck"), plan.work_dir / (plan.oldjob.stem + ".lck")):
            if lock.exists() or _linked(lock):
                raise RuntimeError(f"Restart 前置文件仍有 LCK，拒绝准备：{lock}")
    if _linked(plan.work_dir):
        raise ValueError(f"计算工作目录不能是目录链接：{plan.work_dir}")
    if plan.work_dir.exists() and not plan.work_dir.is_dir():
        raise NotADirectoryError(f"计算工作目录不是目录：{plan.work_dir}")
    for source, target in plan.copies:
        if not source.is_file():
            raise FileNotFoundError(f"准备源文件不存在：{source}")
        if _linked(target) or (target.exists() and not target.is_file()):
            raise ValueError(f"准备目标不是普通文件，拒绝覆盖：{target}")


def plan_workspace(item, policy="backup"):
    source_inp = Path(item.source_inp_path or item.inp_path).resolve()
    if not source_inp.is_file():
        raise FileNotFoundError(f"INP 文件不存在：{source_inp}")
    options = replace(queue_item_to_options(item, default_cpus=MAX_CPUS), inp_file=str(source_inp))
    valid, message = validate_options(options)
    if not valid:
        raise ValueError(message)
    if not item.job_name or (os.name == "nt" and os.path.isreserved(item.job_name)):
        raise ValueError("作业名称不能为空或使用系统保留名称")
    if item.fortran_path and not Path(item.fortran_path).is_file():
        raise FileNotFoundError(f"用户子程序不存在：{item.fortran_path}")
    copies = []
    prepared = prepared_input_path(source_inp, Path(item.inp_path), item.job_name, item.calculation_root_dir)
    work_dir = prepared.parent
    if item.calculation_root_dir:
        root = Path(item.calculation_root_dir).resolve()
        if root.exists() and not root.is_dir():
            raise NotADirectoryError(f"计算根路径不是目录：{root}")
        if _linked(work_dir) or work_dir.resolve().parent != root:
            raise ValueError("计算工作目录必须是指定根目录下的作业目录")
        copies.append((source_inp, prepared))
    else:
        if not prepared.is_file():
            raise FileNotFoundError(f"计算 INP 文件不存在：{prepared}")
    oldjob, oldjob_arg = None, ""
    if item.oldjob_path:
        oldjob = Path(item.oldjob_path).resolve()
        if not oldjob.is_file():
            raise FileNotFoundError(f"Restart 前置 ODB 不存在：{oldjob}")
        if os.path.normcase(oldjob.stem) == os.path.normcase(item.job_name):
            raise ValueError("当前作业名称不能与 oldjob 名称相同。")
        if item.calculation_root_dir:
            copies.extend(restart_inputs(oldjob, work_dir))
        oldjob_arg = restart_reference(oldjob, work_dir, bool(item.calculation_root_dir))
    plan = LocalWorkspacePlan(item.job_name, source_inp, prepared, work_dir, oldjob, oldjob_arg, tuple(copies))
    check_plan_available(plan, policy)
    return plan


def _identity(path):
    value = path.stat()
    return value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns


def _same_contents(source, target, source_id, target_id, check_cancelled):
    if source_id[1] and source_id[:2] == target_id[:2]:
        return True
    if source_id[2] != target_id[2]:
        return False
    with source.open("rb") as left, target.open("rb") as right:
        while True:
            check_cancelled()
            block = left.read(1024 * 1024)
            if block != right.read(1024 * 1024):
                return False
            if not block:
                return True


def _verified_target(source, target, source_id, check_cancelled):
    if _linked(target) or (target.exists() and not target.is_file()):
        raise ValueError(f"准备目标不是普通文件，拒绝使用：{target}")
    try:
        target_id = _identity(target)
    except FileNotFoundError:
        return None
    matches = _same_contents(source, target, source_id, target_id, check_cancelled)
    if _identity(source) != source_id or _identity(target) != target_id or _linked(target):
        raise RuntimeError(f"核对期间源文件或准备目标发生变化，请重试：{source} → {target}")
    if not matches:
        raise FileExistsError(f"工作目录中的同名输入与源文件内容不同：{target}。请另选计算根目录或核对该文件后重试。")
    return target_id


def _publish_new(temporary, target):
    # Windows rename fails on an existing name. POSIX rename can overwrite it.
    if os.name == "nt":
        os.rename(temporary, target)
    else:
        os.link(temporary, target)


def _copy_file(source, target, *, link, check, source_id, check_cancelled):
    temporary = target.with_name(f".{target.name}.prepare-{uuid4().hex}.tmp")
    owned = False
    try:
        if link:
            try:
                os.link(source, temporary)
                owned = True
            except FileExistsError:
                raise
            except OSError:
                temporary.open("xb").close()
                owned = True
                shutil.copy2(source, temporary)
        else:
            temporary.open("xb").close()
            owned = True
            shutil.copy2(source, temporary)
        check()
        published_id = _identity(temporary)
        try:
            _publish_new(temporary, target)
        except FileExistsError:
            identical_id = _verified_target(source, target, source_id, check_cancelled)
            if identical_id is None:
                raise RuntimeError(f"准备期间目标文件出现后又消失，请重试：{target}") from None
            return identical_id, False
        # After a Windows rename, the temporary name no longer belongs to us.
        if os.name == "nt":
            owned = False
        return published_id, True
    finally:
        # Only this call's unique temporary file is removed; no recursive cleanup.
        if owned:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                LOGGER.warning("准备临时文件清理失败，已保留：%s", temporary, exc_info=True)


def prepare_workspace(item, *, policy="backup", plan=None, cancelled=lambda: False):
    plan = plan or plan_workspace(item, policy)
    return prepare_workspace_plan(plan, policy=policy, cancelled=cancelled)


def prepare_workspace_plan(plan, *, policy="backup", cancelled=lambda: False):
    stage_workspace_inputs(plan, policy=policy, cancelled=cancelled)
    return plan.prepared_inp, plan.work_dir, plan.oldjob_arg


def stage_workspace_inputs(plan, *, policy="backup", cancelled=lambda: False):
    """Check every existing destination before publishing anything. Return only newly created paths."""
    def check_cancelled():
        if cancelled():
            raise WorkspacePreparationCancelled("已取消准备，未启动 Abaqus")

    sources = {}
    targets = {}

    def check():
        check_cancelled()
        check_plan_available(plan, policy)
        for path, identity in sources.items():
            if _identity(path) != identity:
                raise RuntimeError(f"准备期间源文件发生变化：{path}")
        for path, identity in targets.items():
            if identity is not None and _identity(path) != identity:
                raise RuntimeError(f"准备期间同名输入发生变化：{path}")

    check()
    _check_restart_members(plan)
    for source, target in plan.copies:
        if target in targets:
            raise ValueError(f"准备计划中有多个输入指向同一目标：{target}")
        sources[source] = _identity(source)
        targets[target] = _verified_target(source, target, sources[source], check_cancelled)
    check()
    plan.work_dir.mkdir(parents=True, exist_ok=True)
    created = []
    try:
        for index, (source, target) in enumerate(plan.copies):
            check()
            if targets[target] is None:
                identity, published = _copy_file(
                    source, target, link=index > 0, check=check,
                    source_id=sources[source], check_cancelled=check_cancelled,
                )
                targets[target] = identity
                if published:
                    created.append(target)
        check()
        _check_restart_members(plan)
    except OSError as exc:
        if plan.prepared_inp in created:
            # Legacy queue workers report the already-staged input on a later I/O error.
            exc.copied_inp_path = str(plan.prepared_inp)
        raise
    return created
