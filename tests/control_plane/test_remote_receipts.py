"""Exercise malformed receipts through loopback HTTP, never a real SSH server."""
from __future__ import annotations

import json
import threading
from contextlib import contextmanager

import pytest

from modules.submitter.remote_connection import (
    RemoteConnectionError,
    RemoteTransferCancelled,
)
from tests.control_plane.test_api import (
    api_request,
    running_control_plane,
)
from tests.control_plane.test_remote_job_recovery import (
    RecoverableRemote,
    create,
    request_for,
    view,
    wait_for,
)
from tests.control_plane.test_remote_transfers_api import _connect


class FaultyReceipts(RecoverableRemote):
    def __init__(self, stage, fault):
        super().__init__()
        self.stage = stage
        self.fault = fault
        self.uploads = 0
        self.lookups = 0
        self.late = threading.Event()
        self.observed = threading.Event()

    def upload_file(self, *args, **kwargs):
        self.uploads += 1
        self.progress = kwargs["progress"]
        receipt = super().upload_file(*args, **kwargs)
        if self.stage == "upload" or self.stage == "upload2" and self.uploads == 2:
            self.observed.set()
            return self.fault(receipt)
        return receipt

    def execute_powershell(self, script, *, timeout=30):
        stage = next((name for signal, name in (
            ("$base=Join-Path", "workspace"),
            ("$copied=0", "family"),
            ("copied=$true", "copy"),
            ("process_id=[int]$process.Id", "launch"),
            ("$existing|ConvertTo-Json -Compress", "lookup"),
            ("process_active=$active", "status"),
            ("exit_code=[int]$process.ExitCode", "control"),
        ) if signal in script), "")
        result = super().execute_powershell(script, timeout=timeout)
        if stage == "lookup":
            self.lookups += 1
            if not self.late.is_set():
                return '{"state":"unknown"}'
        if self.stage == stage:
            self.observed.set()
            return json.dumps(self.fault(json.loads(result)))
        return result


@contextmanager
def connected(root, remote):
    with running_control_plane(root, remote_manager=remote) as runtime:
        _connect(runtime)
        yield runtime


def ended(manager, operation_id):
    with manager._lock:
        return operation_id not in manager._futures


@pytest.mark.parametrize(("stage", "fault"), [
    ("workspace", lambda _: {}),
    ("workspace", lambda _: {"work_directory": 3}),
    ("workspace", lambda _: {"work_directory": r"D:\Abaqus_Cal\another"}),
    ("upload", lambda _: {}),
    ("upload", lambda _: None),
    ("upload", lambda r: dict(r, sizeBytes=True)),
    ("upload", lambda r: dict(r, sizeBytes=0)),
    ("upload", lambda r: dict(r, destination="other")),
    ("upload", lambda r: dict(r, source="other")),
    ("upload", lambda r: dict(r, direction="download")),
    ("upload", lambda r: dict(r, profileName="other-server")),
    ("upload2", lambda _: {}),
    ("copy", lambda _: {"copied": 1}),
    ("copy", lambda _: {}),
    ("family", lambda _: {"copied": False}),
    ("family", lambda _: {"copied": 0}),
])
def test_preparation_rejects_bad_receipt_before_launch_and_allows_close(tmp_path, stage, fault):
    remote = FaultyReceipts(stage, fault)
    request = request_for(tmp_path / "case.inp")
    if stage in ("copy", "family"):
        request.update(inputMode="existing", inputPath=r"D:\Abaqus_Cal\case.inp")
    if stage == "family":
        request.update(oldjobPath=r"D:\Abaqus_Cal\parent.odb")
    if stage == "upload2":
        old = tmp_path / "parent.res"
        old.write_bytes(b"fixture")
        request.update(oldjobPath=str(old))
    with connected(tmp_path, remote) as runtime:
        oid = create(runtime, request)
        manager = runtime.remote_job_manager
        assert remote.observed.wait(5)
        wait_for(lambda: remote.starts or ended(manager, oid))
        assert remote.starts == 0
        result = view(runtime, oid)
        assert result["status"] == "failed" and result["error"]["message"]
        assert create(runtime, request) == oid
        assert manager.prepare_shutdown(reserve=False)["safeToStop"]
    with running_control_plane(tmp_path, remote_manager=remote) as runtime:
        assert view(runtime, oid)["status"] == "failed"
        assert create(runtime, request) == oid and remote.starts == 0


def _raise(error):
    raise error


@pytest.mark.parametrize("fault", [
    lambda r: dict(r, process_id=True),
    lambda r: dict(r, process_id=3.5),
    lambda r: dict(r, process_id="4321"),
    lambda r: dict(r, process_start_ticks={}),
    lambda r: dict(r, process_start_ticks="bad"),
    lambda r: dict(r, operation_id="different"),
    lambda _: {},
    lambda _: _raise(TypeError("unexpected internal exception")),
    lambda _: _raise(RemoteTransferCancelled("after intent")),
])
def test_uncertain_launch_keeps_identity_and_accepts_only_late_original_receipt(tmp_path, fault):
    remote = FaultyReceipts("launch", fault)
    request = request_for(tmp_path / "case.inp")
    with connected(tmp_path, remote) as runtime:
        oid = create(runtime, request)
        assert remote.observed.wait(5)
        manager = runtime.remote_job_manager
        wait_for(lambda: remote.probes or ended(manager, oid) or remote.lookups)
        snapshot = view(runtime, oid)
        assert snapshot["status"] == "running"
        assert snapshot["trackingState"] in ("submission_unknown", "reconnecting")
        assert snapshot["processId"] == 0 and not remote.probes
        assert not manager.prepare_shutdown(reserve=False)["safeToStop"]
        assert create(runtime, request) == oid and remote.starts == 1
    remote.late.set()
    with connected(tmp_path, remote) as runtime:
        wait_for(lambda: view(runtime, oid)["trackingState"] == "tracking")
        assert view(runtime, oid)["processId"] == 4321
        assert create(runtime, request) == oid
        assert remote.uploads == remote.starts == 1 and remote.lookups > 0


def test_unexpected_future_exception_is_durable_and_does_not_leak_details(tmp_path, monkeypatch):
    remote = RecoverableRemote()
    request = request_for(tmp_path / "case.inp")
    with connected(tmp_path, remote) as runtime:
        manager = runtime.remote_job_manager
        monkeypatch.setattr(manager, "_run", lambda _: _raise(KeyError("hidden payload")))
        oid = create(runtime, request)
        wait_for(lambda: ended(manager, oid))
        snapshot = view(runtime, oid)
        assert snapshot["status"] == "failed" and snapshot["error"] and not remote.starts
        assert "hidden payload" not in str(snapshot)
        assert manager.prepare_shutdown(reserve=False)["safeToStop"]
    with running_control_plane(tmp_path, remote_manager=remote) as runtime:
        assert view(runtime, oid)["error"] == snapshot["error"]


def test_callback_exception_cannot_reverse_terminal_state_or_duplicate_notification(tmp_path, monkeypatch):
    remote = FaultyReceipts("workspace", lambda _: {})
    request = request_for(tmp_path / "case.inp")
    notified = []

    def broken_sink(operation):
        notified.append(operation.operation_id)
        raise RuntimeError("hidden payload")

    with connected(tmp_path, remote) as runtime:
        manager = runtime.remote_job_manager
        monkeypatch.setattr(manager, "_completion_sink", broken_sink)
        oid = create(runtime, request)
        wait_for(lambda: ended(manager, oid))
        snapshot = view(runtime, oid)
        assert snapshot["status"] == "failed" and not remote.starts
        assert "hidden payload" not in str(snapshot) and "RuntimeError" in snapshot["logs"][-1]
        assert create(runtime, request) == oid and notified == [oid]
        assert manager.prepare_shutdown(reserve=False)["safeToStop"]
    with running_control_plane(tmp_path, remote_manager=remote) as runtime:
        assert view(runtime, oid)["logs"] == snapshot["logs"]


def test_late_upload_progress_cannot_modify_a_failed_operation(tmp_path):
    remote = FaultyReceipts("upload", lambda _: _raise(RemoteConnectionError("offline")))
    with connected(tmp_path, remote) as runtime:
        oid = create(runtime, request_for(tmp_path / "case.inp"))
        wait_for(lambda: view(runtime, oid)["status"] == "failed")
        before = view(runtime, oid)
        remote.progress(1, 9)
        assert view(runtime, oid) == before and not remote.starts


def test_malformed_probe_keeps_original_job_unconfirmed_and_disables_controls(tmp_path):
    remote = FaultyReceipts("status", lambda r: dict(r, process_active="false"))
    with connected(tmp_path, remote) as runtime:
        oid = create(runtime, request_for(tmp_path / "case.inp"))
        assert remote.observed.wait(5)
        wait_for(lambda: view(runtime, oid)["trackingState"] == "unverified")
        response = api_request(runtime, f"/api/v1/remote-jobs/{oid}/control", method="POST",
                               payload={"schemaVersion": 1, "action": "pause"})
        assert response[0] == 409 and remote.controls == 0
        remote.stage = ""
        wait_for(lambda: view(runtime, oid)["trackingState"] == "tracking")
        assert remote.starts == 1


def test_boolean_exit_code_cannot_confirm_pause(tmp_path):
    remote = FaultyReceipts("control", lambda _: {"exit_code": False})
    with connected(tmp_path, remote) as runtime:
        oid = create(runtime, request_for(tmp_path / "case.inp"))
        wait_for(lambda: view(runtime, oid)["trackingState"] == "tracking")
        response = api_request(runtime, f"/api/v1/remote-jobs/{oid}/control", method="POST",
                               payload={"schemaVersion": 1, "action": "pause"})
        assert response[0] == 502 and not view(runtime, oid)["paused"]
        assert remote.starts == 1
