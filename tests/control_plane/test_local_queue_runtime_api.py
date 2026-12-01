from __future__ import annotations

import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from modules.submitter.constants import (
    STATUS_COMPLETED,
    STATUS_PENDING_RUN,
    STATUS_TERMINATED,
)
from modules.submitter.local_job_execution import LocalJobExecutionResult
from modules.submitter.models import QueueItem
from modules.submitter.queue_store import save_joblist_state
from tests.control_plane.test_api import (
    api_request,
    json_response,
    running_control_plane,
)


def runtime_control(runtime, action: str, **fields: object):
    return api_request(
        runtime,
        "/api/v1/local-queue-controls",
        method="POST",
        payload={"schemaVersion": 1, "action": action, **fields},
    )


def runtime_snapshot(runtime) -> dict:
    return json_response(api_request(runtime, "/api/v1/local-queue-runtime"))


def wait_until(predicate, timeout: float = 4.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.03)
    raise AssertionError("condition did not become true")


def queue_item(tmp_path: Path, name: str) -> QueueItem:
    inp = tmp_path / f"{name}.inp"
    inp.write_text("*Heading\n", encoding="utf-8")
    return QueueItem(
        inp_path=str(inp),
        source_inp_path=str(inp),
        job_name=name,
        status=STATUS_PENDING_RUN,
        message="待提交",
        selected=False,
        cores=1,
    )


def test_local_queue_runs_up_to_parallel_limit_and_persists_completion(
    tmp_path: Path,
) -> None:
    joblist = tmp_path / "joblist.json"
    items = [queue_item(tmp_path, "one"), queue_item(tmp_path, "two")]
    save_joblist_state([], items, joblist)
    release = threading.Event()
    active = 0
    maximum_active = 0
    gate = threading.Lock()

    def runner(item, policy, controller, progress, log):
        nonlocal active, maximum_active
        assert policy == "backup"
        with gate:
            active += 1
            maximum_active = max(maximum_active, active)
        progress("solving", "运行中", 50, "Step 1")
        log(f"running {item.job_name}")
        assert release.wait(timeout=3)
        with gate:
            active -= 1
        return LocalJobExecutionResult(
            STATUS_COMPLETED,
            "完成",
            str(Path(item.inp_path).parent),
            "fake",
        )

    with running_control_plane(
        tmp_path,
        joblist_path=joblist,
        local_job_runner=runner,
    ) as runtime:
        started = runtime_control(
            runtime,
            "start",
            maxParallel=2,
            existingResultPolicy="backup",
        )
        assert started[0] == 202
        wait_until(lambda: len(runtime_snapshot(runtime)["activeItemIds"]) == 2)
        release.set()
        wait_until(lambda: runtime_snapshot(runtime)["active"] is False)
        snapshot = runtime_snapshot(runtime)

    assert maximum_active == 2
    assert snapshot["queue"]["statusCounts"] == {STATUS_COMPLETED: 2}
    assert all(operation["logs"] for operation in snapshot["operations"])


def test_stop_prevents_new_dispatch_without_terminating_running_job(
    tmp_path: Path,
) -> None:
    joblist = tmp_path / "joblist.json"
    items = [queue_item(tmp_path, "one"), queue_item(tmp_path, "two")]
    save_joblist_state([], items, joblist)
    release = threading.Event()

    def runner(item, policy, controller, progress, log):
        progress("solving", "运行中", 50, "")
        assert release.wait(timeout=3)
        return LocalJobExecutionResult(
            STATUS_COMPLETED,
            "完成",
            str(Path(item.inp_path).parent),
            "fake",
        )

    with running_control_plane(
        tmp_path,
        joblist_path=joblist,
        local_job_runner=runner,
    ) as runtime:
        runtime_control(
            runtime,
            "start",
            maxParallel=1,
            existingResultPolicy="backup",
        )
        wait_until(lambda: len(runtime_snapshot(runtime)["activeItemIds"]) == 1)
        stopped = runtime_control(runtime, "stop")
        assert json_response(stopped)["stopRequested"] is True
        release.set()
        wait_until(lambda: not runtime_snapshot(runtime)["activeItemIds"])
        snapshot = runtime_snapshot(runtime)

    assert snapshot["active"] is False
    assert snapshot["queue"]["statusCounts"] == {
        STATUS_COMPLETED: 1,
        STATUS_PENDING_RUN: 1,
    }


def test_terminate_selected_active_job_reaches_terminated_state(tmp_path: Path) -> None:
    joblist = tmp_path / "joblist.json"
    item = queue_item(tmp_path, "one")
    save_joblist_state([], [item], joblist)

    def runner(item, policy, controller, progress, log):
        progress("solving", "运行中", 50, "")
        while not controller.cancel_requested:
            time.sleep(0.02)
        return LocalJobExecutionResult(
            STATUS_TERMINATED,
            "用户手动终止",
            str(Path(item.inp_path).parent),
            "fake",
        )

    with running_control_plane(
        tmp_path,
        joblist_path=joblist,
        local_job_runner=runner,
    ) as runtime:
        runtime_control(
            runtime,
            "start",
            maxParallel=1,
            existingResultPolicy="backup",
        )
        wait_until(lambda: runtime_snapshot(runtime)["activeItemIds"] == [item.item_id])
        terminated = runtime_control(runtime, "terminate", itemIds=[item.item_id])
        assert terminated[0] == 202
        wait_until(lambda: not runtime_snapshot(runtime)["activeItemIds"])
        snapshot = runtime_snapshot(runtime)

    assert snapshot["queue"]["statusCounts"] == {STATUS_TERMINATED: 1}
    assert snapshot["operations"][0]["status"] == STATUS_TERMINATED


def test_pause_resume_observes_exit_code_and_never_overwrites_a_finished_attempt(tmp_path, monkeypatch):
    item = queue_item(tmp_path, "one")
    script = tmp_path / "control.py"
    script.write_text(
        "from pathlib import Path\nimport sys, time\n"
        "Path('received').write_text(sys.argv[1])\n"
        "for _ in range(300):\n"
        "    if not Path('hold-reply').exists(): break\n"
        "    time.sleep(.02)\n"
        "sys.exit(int(Path('exit-code').read_text()))\n",
        encoding="utf8",
    )
    item.abaqus_command = f'"{sys.executable}" "{script}"'
    joblist = tmp_path / "joblist.json"
    save_joblist_state([], [item], joblist)
    done = threading.Event()

    def runner(_item, _policy, _controller, progress, _log):
        while not done.is_set():
            progress("solving", "运行中", 50, "")
            done.wait(.1)
        return LocalJobExecutionResult(STATUS_COMPLETED, "done", str(tmp_path), "test")

    code, received, hold = (tmp_path / name for name in ("exit-code", "received", "hold-reply"))
    with running_control_plane(tmp_path, joblist_path=joblist, local_job_runner=runner) as runtime:
        def control(action):
            return runtime_control(runtime, action, itemIds=[item.item_id])

        try:
            runtime_control(runtime, "start")
            wait_until(lambda: any(op["phase"] == "solving" for op in runtime_snapshot(runtime)["operations"]))
            code.write_text("7")
            failed = control("suspend")
            assert failed[0] == 409 and "7" in json_response(failed)["error"]["message"]
            assert not runtime_snapshot(runtime)["operations"][0]["paused"]

            code.write_text("0")
            # A slow command releases the HTTP request while keeping exclusive
            # ownership of this operation. Its late success is applied once.
            monkeypatch.setattr("modules.control_plane.local_queue_runtime.LOCAL_CONTROL_REPLY_TIMEOUT", .2)
            hold.touch()
            slow = control("suspend")
            assert slow[0] == 409 and json_response(slow)["error"]["code"] == "LOCAL_CONTROL_PENDING"
            assert not runtime_snapshot(runtime)["operations"][0]["paused"]
            assert json_response(control("suspend"))["error"]["code"] == "LOCAL_CONTROL_BUSY"
            hold.unlink()
            wait_until(lambda: runtime_snapshot(runtime)["operations"][0]["paused"])
            monkeypatch.setattr("modules.control_plane.local_queue_runtime.LOCAL_CONTROL_REPLY_TIMEOUT", 4.)
            code.write_text("8")
            failed = control("resume")
            assert failed[0] == 409 and "8" in json_response(failed)["error"]["message"]
            assert runtime_snapshot(runtime)["operations"][0]["paused"]

            received.unlink()
            code.write_text("0")
            hold.touch()
            with ThreadPoolExecutor(max_workers=1) as executor:
                in_flight = executor.submit(control, "resume")
                wait_until(lambda: received.exists())
                assert runtime_snapshot(runtime)["operations"][0]["paused"]
                assert json_response(control("resume"))["error"]["code"] == "LOCAL_CONTROL_BUSY"
                done.set()
                wait_until(lambda: not runtime_snapshot(runtime)["activeItemIds"])
                hold.unlink()
                stale = in_flight.result(timeout=5)
            assert stale[0] == 409 and json_response(stale)["error"]["code"] == "LOCAL_CONTROL_STALE"
            assert runtime_snapshot(runtime)["queue"]["queueItems"][0]["status"] == STATUS_COMPLETED
        finally:
            done.set()
            hold.unlink(missing_ok=True)
