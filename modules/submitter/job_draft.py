"""UI-independent local job draft collected by the primary workbench."""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

from .command import (
    SubmitOptions,
    build_local_launch_command,
    derive_job_name,
    derive_oldjob_name,
    validate_options,
)
from .local_workspace import prepared_input_path, restart_reference
from .models import QueueItem


def _queued_path(value: str) -> str:
    path = value.strip()
    return str(Path(path).absolute()) if path else ""


@dataclass(frozen=True)
class LocalJobDraft:
    """One source of truth for local submission fields."""

    inp_file: str = ""
    job_name: str = ""
    cpus: int = 0
    memory_value: str = ""
    memory_unit: str = "%"
    gpu_count: int | None = None
    explicit_precision: str = "default"
    output_precision: str = "default"
    oldjob_path: str = ""
    fortran_path: str = ""
    interactive: bool = False
    datacheck: bool = False
    notify: bool = True
    abaqus_command: str = "abaqus"
    priority: int = 0
    max_parallel: int = 1
    use_ssd_calculation: bool = False
    calculation_root_dir: str = ""
    archive_dir: str = ""

    def effective_job_name(self) -> str:
        return self.job_name.strip() or derive_job_name(self.inp_file)

    @property
    def active_calculation_root(self) -> str:
        return self.calculation_root_dir.strip() if self.use_ssd_calculation else ""

    def to_submit_options(self) -> SubmitOptions:
        return SubmitOptions(
            inp_file=self.inp_file.strip(),
            job_name=self.effective_job_name(),
            cpus=int(self.cpus),
            gpu_count=self.gpu_count,
            explicit_precision=self.explicit_precision,
            output_precision=self.output_precision,
            oldjob_path=self.oldjob_path.strip(),
            for_file=self.fortran_path.strip(),
            interactive=bool(self.interactive),
            datacheck=bool(self.datacheck),
            memory_value=self.memory_value.strip(),
            memory_unit=self.memory_unit.strip() or "%",
            abaqus_command=self.abaqus_command.strip() or "abaqus",
        )

    def validate_local_paths(self) -> tuple[bool, str]:
        if self.use_ssd_calculation and not self.calculation_root_dir.strip():
            return False, "已启用 SSD 目录计算，请选择 SSD 工作目录。"
        for label, value in (
            ("SSD 工作目录", self.active_calculation_root),
            ("结果归档目录", self.archive_dir),
        ):
            if value.strip() and not Path(value.strip()).is_dir():
                return False, f"{label}不存在或不是文件夹：{value.strip()}"
        if self.fortran_path.strip() and not Path(self.fortran_path.strip()).is_file():
            return False, "Fortran 用户子程序不存在。"
        return True, ""

    def validate(self) -> tuple[bool, str]:
        ok, message = validate_options(self.to_submit_options())
        return self.validate_local_paths() if ok else (False, message)

    def preview(self) -> dict:
        """Describe a local run without preparing files or requiring a queued predecessor."""
        options = self.to_submit_options()
        valid, message = self.validate()
        work_directory = ""
        archive_path = ""
        command = ""
        if valid:
            source = Path(options.inp_file).resolve()
            root = self.active_calculation_root
            prepared = prepared_input_path(source, source, options.job_name, root)
            oldjob_arg = (
                restart_reference(Path(options.oldjob_path).resolve(), prepared.parent, bool(root))
                if options.oldjob_path else ""
            )
            command = build_local_launch_command(replace(options, inp_file=str(prepared), oldjob_arg=oldjob_arg))
            work_directory = str(prepared.parent)
            archive = self.archive_dir.strip()
            archive_path = str(Path(archive).resolve() / options.job_name) if archive else work_directory
        return {
            "valid": valid,
            "validationMessage": message,
            "effectiveJobName": options.job_name,
            "oldjobName": derive_oldjob_name(options.oldjob_path),
            "hasRestartInput": bool(options.oldjob_path),
            "command": command,
            "workDirectory": work_directory,
            "archivePath": archive_path,
        }

    def apply_to_queue_item(self, item: QueueItem) -> None:
        """Apply scheduling and workspace choices not carried by SubmitOptions."""

        memory = ""
        if self.memory_value.strip():
            memory = (
                f"{self.memory_value.strip()}"
                f"{'%' if self.memory_unit == '%' else self.memory_unit.lower()}"
            )
        item.inp_path = _queued_path(item.inp_path)
        item.source_inp_path = _queued_path(item.source_inp_path or item.inp_path)
        item.job_name = self.effective_job_name()
        item.run_mode = "restart" if self.oldjob_path.strip() else "normal"
        item.oldjob_path = _queued_path(self.oldjob_path)
        item.oldjob_name = derive_oldjob_name(item.oldjob_path)
        item.fortran_path = _queued_path(self.fortran_path)
        item.cores = int(self.cpus)
        item.gpu_count = self.gpu_count
        item.explicit_precision = self.explicit_precision
        item.output_precision = self.output_precision
        item.memory = memory
        item.interactive = bool(self.interactive)
        item.datacheck_only = bool(self.datacheck)
        item.complete_notify = bool(self.notify)
        item.priority = int(self.priority)
        item.calculation_root_dir = _queued_path(self.active_calculation_root)
        item.archive_dir = _queued_path(self.archive_dir)
        item.archive_after_complete = bool(item.archive_dir)
        item.cleanup_after_archive = bool(
            item.calculation_root_dir and item.archive_after_complete
        )
        item.abaqus_command = self.abaqus_command.strip() or "abaqus"


__all__ = ["LocalJobDraft"]
