"""One lazily started CAE process per admitted ODB, never shared between models."""

from __future__ import annotations

from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from uuid import uuid4

from .config import abaqus_script, write_worker_request
from .paths import temp_root
from .process_runner import ProcessCancelled, _bat_command
from .scan_sessions import _Session


class MemberCae:
    """Keep the launcher in private scratch so staging can be moved after extraction."""

    def __init__(self, command, controller):
        self.command = command
        self.controller = controller
        self._resources = ExitStack()
        self._pipe = None
        self._closed = False

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        try:
            self.close()
        except Exception as error:
            if exc is None:
                raise
            exc.add_note(f"关闭 CAE 进程时发生错误：{error}")

    @property
    def active(self):
        return self._pipe is not None and not self._closed

    def close(self):
        self._closed = True
        self._resources.close()

    def run(self, job, reply, log, *, channels=False):
        """Serve a single-member CAE prescan through the standard reply validator."""
        if channels:
            raise ValueError("纯数据预扫描需要 Abaqus Python")
        self.request("scan", job, log, reply=str(reply))

    def request(self, stage, job, log, **options):
        if self._closed:
            raise RuntimeError("当前模型的 CAE 进程已结束")
        if self.controller.cancel_requested:
            raise ProcessCancelled("已取消当前模型")
        started = perf_counter()
        if self._pipe is None:
            self._cwd = Path(
                self._resources.enter_context(
                    TemporaryDirectory(dir=temp_root(), prefix="member-")
                )
            )
            command = _bat_command(
                [self.command, "cae", f"noGUI={abaqus_script('cae_session_worker.py')}"]
            )
            self._pipe = _Session(
                command, self._cwd, self.controller, "模型处理", marker="CAE_RESULT|"
            )
            self._resources.callback(self._pipe.close)
        elif log:
            phases = {"scan": "预扫描", "numeric": "数值提取", "render": "云图渲染"}
            log(f"复用本模型的 CAE 进程 · {phases[stage]}")
        token = uuid4().hex
        write_worker_request(
            self._cwd / (token + ".json"),
            dict(stage=stage, job=str(job.resolve()), **options),
        )

        def receive(line):
            if line == "CAE_READY":
                if log:
                    log(f"CAE 启动就绪 · 用时 {perf_counter() - started:.2f} 秒")
                return
            if line.startswith("CAE_ERROR|"):
                raise RuntimeError(line.removeprefix("CAE_ERROR|") or "CAE 处理失败")
            if log:
                log(line)

        self._pipe.read(token, receive)
        if self.controller.cancel_requested:
            raise ProcessCancelled("已取消当前模型")
