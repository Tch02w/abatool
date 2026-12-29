"""Terminal remote diagnostics must match the last stable, inactive snapshot."""

import json
import subprocess
import sys
import threading
from unittest.mock import Mock

import pytest

from modules.control_plane.events import EventStore
from modules.control_plane.remote_job_monitoring import RemoteCompletionState
from modules.control_plane.remote_job_receipts import valid_history
from modules.control_plane.remote_jobs import (
    RemoteJobOperation,
    RemoteJobOperationManager,
    RemoteJobRequest,
    _history_probe,
    _job_status_script,
)
from tests.control_plane.test_remote_ssh_loopback import _command_for


def status(version="stable", *, active=False, locked=False, readable=True):
    return dict(process_active=active, lock_exists=locked, probe_complete=readable,
                output_signature=version, sta_tail="", log_tail="", dat_tail="", msg_tail="")


def evidence(version="stable", **markers):
    return dict(history_signature=version, history=markers)


def exercise(probes):
    request = RemoteJobRequest("probe", "case", "upload", "case.inp", "", "", 1, "90%", False)
    operation = RemoteJobOperation(request, status="running", process_id=42, work_directory=r"G:\case")
    manager = RemoteJobOperationManager(EventStore(), None)
    manager._operations[operation.operation_id] = operation
    calls = []
    replies = iter(probes)

    def script(body, *args, **kwargs):
        expected, receipt = next(replies)
        assert body == (_history_probe() if expected == "confirm" else _job_status_script())
        calls.append(expected)
        return receipt

    manager._run_json_script = script
    manager._stop_event = Mock()
    manager._stop_event.is_set.return_value = False
    try:
        manager._monitor(operation)
        assert len(calls) == len(probes)
        return operation
    finally:
        manager._stop_event = threading.Event()
        manager.close()


@pytest.mark.parametrize("invalid", [
    {}, {"history": {}}, {"history_signature": "stable", "history": None},
    evidence("old", completed="log"), evidence(completed="unknown"), evidence(warning="sta"),
    evidence(completed=["log"]),
])
def test_missing_malformed_or_stale_history_cannot_confirm_success(invalid):
    tail = dict(status(), log_tail="Abaqus JOB case COMPLETED")
    op = exercise([("status", tail)] * 2 + [("confirm", invalid), ("status", tail)]
                  + [("status", tail)] * 2 + [("confirm", evidence(error="dat")), ("status", tail)])
    assert op.status == "failed" and op.error["code"] == "ABAQUS_REMOTE_ERROR"
    assert op.logs[-1] == "远端输出复核 · DAT 检出错误标记"


@pytest.mark.parametrize("changed", [
    status("changed"), status(locked=True), status(active=True), status(readable=False),
])
def test_changed_outputs_and_new_lock_discard_a_stale_success(changed):
    op = exercise([("status", status())] * 2
                  + [("confirm", evidence(completed="sta")), ("status", changed)]
                  + [("status", status("new"))] * 2
                  + [("confirm", evidence("new", terminated="log")), ("status", status("new"))])
    assert op.status == "failed" and op.error["code"] == "REMOTE_JOB_TERMINATED"
    assert op.logs == ["远端输出复核 · LOG 检出终止标记"]


def test_only_confirm_once_and_ignore_untrusted_history_in_active_status():
    active = dict(status(active=True), history={"error": "msg"})
    op = exercise([("status", active)] * 8 + [("status", status())] * 2
                  + [("confirm", evidence(completed="log")), ("status", status())])
    assert op.status == "succeeded" and op.logs == ["远端输出复核 · LOG 检出完成标记"]


def test_no_markers_still_requires_five_stable_probes():
    op = exercise([("status", status())] * 2 + [("confirm", evidence())] + [("status", status())] * 3)
    assert op.status == "failed" and op.error["code"] == "REMOTE_JOB_EXIT_UNCONFIRMED"


def test_overflow_probe_fits_windows_command_length_for_long_unicode_workdir():
    directory = "G:\\工程计算\\" + "".join(chr(0x4e00 + (i * 10967) % 14533) for i in range(240))
    args = dict(work_directory=directory, job_name="Model_" + "abCD1" * 14)
    assert len(_command_for(_history_probe(), **args)) < 8191
    assert len(_command_for(_job_status_script(), **args, process_id=12345,
                            process_start_ticks="639104578587247623", operation_id="d34f05631c822e19ce25032c70c9a388")) < 8191


@pytest.mark.skipif(sys.platform != "win32", reason="Production worker uses Windows PowerShell")
def test_real_marker_scan_respects_job_name_and_does_not_echo_file_contents(tmp_path):
    directory = tmp_path / "带空格 [+]"
    directory.mkdir()
    job = "GJA-8+2"
    command = _command_for(_history_probe(), work_directory=str(directory), job_name=job)
    status_command = _command_for(_job_status_script(), work_directory=str(directory), job_name=job,
                                  process_id=0, process_start_ticks="exited", operation_id="")

    def execute(script):
        result = subprocess.run(script.split(), check=True, timeout=20, capture_output=True,
                                creationflags=subprocess.CREATE_NO_WINDOW)
        return json.loads(result.stdout)

    def probe():
        receipt = execute(command)
        assert len(json.dumps(receipt)) < 500
        assert valid_history(receipt, receipt["history_signature"])
        return receipt["history"]

    padding = "line\n" * 220
    (directory / (job + ".msg")).write_text("***WARNING: ZERO PIVOT\n0 ERRORS DETECTED\n" + padding)
    (directory / (job + ".dat")).write_text("** ***ERROR: echoed input\n" + padding)
    log = directory / (job + ".log")
    log.write_text("Abaqus JOB GJA-882 COMPLETED\nAbaqus JOB another TERMINATED\n" + padding)
    seen = execute(status_command)
    assert seen["probe_complete"] and not seen["lock_exists"]
    assert seen["output_signature"].startswith("sta:missing|")
    assert seen["output_signature"] == execute(command)["history_signature"]
    assert probe() == {}
    log.write_text("  Abaqus JOB GJA-8+2 COMPLETED\n" + padding)
    assert probe() == {"completed": "log"}
    (directory / (job + ".sta")).write_text("  THE ANALYSIS HAS BEEN TERMINATED\n" + padding)
    (directory / (job + ".dat")).write_text("  ***ERROR: invalid\n" + padding)
    history = probe()
    assert history == {"error": "dat", "terminated": "sta", "completed": "log"}
    state = RemoteCompletionState()
    for _ in range(2):
        state.observe(status(), job_name=job)
    assert state.observe(status(), job_name=job, history=history)[2] == "ABAQUS_REMOTE_ERROR"
    (directory / (job + ".lck")).touch()
    assert execute(status_command)["lock_exists"]
    log.rename(directory / "previous.log")
    log.mkdir()
    assert not execute(status_command)["probe_complete"]
    assert execute(command)["history"] is None
