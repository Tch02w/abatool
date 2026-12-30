"""Only finite, self-spawned children. No installed Abaqus or ODB required."""

import subprocess
import sys
from contextlib import ExitStack
from threading import Event, Thread

import psutil
import pytest

from modules.postprocessor import process_runner, worker_tree
from modules.postprocessor.runner import UpgradeBatchController
from modules.postprocessor.runner_parallel import MultiProcessController


def _sleeper(stack, tmp_path):
    proc = stack.enter_context(subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(10)"], cwd=tmp_path,
    ))
    stack.callback(proc.kill)
    return proc


@pytest.mark.parametrize("mode", ["normal", "fallback", "late"])
def test_cancel_stops_only_attached_trees_and_releases_files(tmp_path, monkeypatch, mode):
    if mode == "fallback":
        monkeypatch.setattr(worker_tree, "_attach_job", lambda _p: None)
    launcher = tmp_path / "parent.py"
    launcher.write_text(
        "import subprocess, sys\n"
        "sys.stdin.readline()\n"
        "subprocess.run([sys.executable, '-c', \"import time,os; "
        "f=open('writing.csv','ab'); print(os.getpid(),flush=True); time.sleep(10)\"])\n",
        encoding="utf-8",
    )
    controller = MultiProcessController()
    with ExitStack() as stack:
        sibling = _sleeper(stack, tmp_path)
        trees = []
        for _ in range(2):
            parent = stack.enter_context(subprocess.Popen(
                [sys.executable, str(launcher)], cwd=tmp_path,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            ))
            stack.callback(parent.kill)
            if mode != "late":
                controller.attach(parent)
            parent.stdin.write(b"go\n")
            parent.stdin.flush()
            child = psutil.Process(int(parent.stdout.readline()))
            if mode == "late":
                controller.attach(parent)
            trees.append((parent, child))
        assert controller.active_count == 2
        controller.cancel()
        controller.cancel()
        for parent, child in trees:
            assert parent.wait(timeout=4) != 0
            controller.detach(parent)
            assert not child.is_running()
        assert not controller.active_count and sibling.poll() is None
        (tmp_path / "writing.csv").unlink()


def test_detach_and_attach_after_cancel(tmp_path):
    controller = process_runner.ProcessController()
    with ExitStack() as stack:
        finished = _sleeper(stack, tmp_path)
        controller.attach(finished)
        controller.detach(finished)
        controller.cancel()
        late = _sleeper(stack, tmp_path)
        controller.attach(late)
        assert late.wait(timeout=4) != 0 and finished.poll() is None
        controller.detach(late)
    with pytest.raises(process_runner.ProcessCancelled):
        process_runner.run_process([sys.executable, "-c", "raise AssertionError"], tmp_path, controller=controller)


def test_upgrade_still_waits_for_safe_completion(tmp_path):
    controller = UpgradeBatchController()
    with ExitStack() as stack:
        proc = _sleeper(stack, tmp_path)
        controller.attach(proc)
        controller.cancel()
        assert controller.stop_requested and not controller.cancel_requested
        assert proc.poll() is None
        controller.detach(proc)


def test_detach_joins_pending_file_release(tmp_path, monkeypatch):
    entered, release, detached = Event(), Event(), Event()
    controller = MultiProcessController()

    def snapshot(_process):
        entered.set()
        assert release.wait(5)
        return []

    monkeypatch.setattr(worker_tree, "_descendants", snapshot)
    with ExitStack() as stack:
        proc = _sleeper(stack, tmp_path)
        controller.attach(proc)
        cancel = Thread(target=controller.cancel)
        cancel.start()
        assert entered.wait(5)
        cleanup = Thread(target=lambda: (controller.detach(proc), detached.set()))
        cleanup.start()
        try:
            assert not detached.wait(.1)
        finally:
            release.set()
            cancel.join(5)
            cleanup.join(5)
        assert detached.is_set() and proc.wait(timeout=4) != 0
