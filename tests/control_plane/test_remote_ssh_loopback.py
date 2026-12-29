"""Windows-only integration through a pinned, one-job loopback SSH/SFTP endpoint."""

from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from queue import Empty, Queue
from threading import Event, Thread
from types import SimpleNamespace
from unittest.mock import Mock

import paramiko
import pytest

from modules.control_plane import remote_jobs as jobs
from modules.control_plane.remote_servers import _profile_from_payload
from modules.submitter.remote_connection import (
    RemoteConnectionManager,
    _powershell_encoded_command,
    _powershell_encoded_script,
    key_fingerprint,
)
from tests.control_plane.test_api import api_request, running_control_plane
from tests.control_plane.test_remote_job_recovery import (
    create,
    request_for,
    view,
    wait_for,
)
from tests.control_plane.test_remote_servers_api import command, profile_payload

pytestmark = pytest.mark.skipif(
    sys.platform != "win32" or not shutil.which("powershell.exe"),
    reason="requires Windows PowerShell and a project-local GPTWork fixture",
)


def _command_for(script, **config):
    # Generate the permitted command locally, including its full operation-specific
    # configuration. Nothing received over the wire is passed to subprocess.
    service = SimpleNamespace(execute_powershell=Mock(return_value="{}"))
    jobs.RemoteJobOperationManager._run_json_script(SimpleNamespace(_service=service), script, config)
    return _powershell_encoded_script(service.execute_powershell.call_args.args[0])


class _OneInput(paramiko.SFTPServerInterface):
    """Only allow a new part file and an atomic commit to this one job's case.inp."""

    def __init__(self, server):
        super().__init__(server)
        self.target = server.work / "case.inp"
        self.part = None
        self.server = server

    def stat(self, path):
        if self.part and path == self.part.as_posix():
            return paramiko.SFTPAttributes.from_stat(self.part.stat())
        if path == self.target.as_posix():
            if not self.target.exists():
                return paramiko.SFTP_NO_SUCH_FILE
            return paramiko.SFTPAttributes.from_stat(self.target.stat())
        return paramiko.SFTP_PERMISSION_DENIED

    def open(self, path, flags, attr):
        if self.part or not re.fullmatch(re.escape(self.target.as_posix()) + r"\.part-[0-9a-f]{32}", path):
            return paramiko.SFTP_PERMISSION_DENIED
        if self.target.parent.resolve() != self.target.parent:
            return paramiko.SFTP_PERMISSION_DENIED
        self.part = Path(path)
        handle = paramiko.SFTPHandle(flags)
        handle.writefile = self.part.open("xb")
        return handle

    def posix_rename(self, oldpath, newpath):
        if not self.part or oldpath != self.part.as_posix() or newpath != self.target.as_posix():
            return paramiko.SFTP_PERMISSION_DENIED
        if self.target.exists() or self.part.read_bytes() != self.server.source.read_bytes():
            return paramiko.SFTP_PERMISSION_DENIED
        self.part.rename(self.target)
        self.server.events.append("upload")
        return paramiko.SFTP_OK


class _OneJob(paramiko.ServerInterface):
    def __init__(self, root, port, drop_ack):
        self.key = paramiko.ECDSAKey.generate()
        self.password = secrets.token_urlsafe(32)
        self.source = root / "case.inp"
        self.compute = root / "compute"
        self.compute.mkdir()
        self.launcher = root / "fixture.cmd"
        self.launcher.write_text(
            "@echo off\necho called>>launch-count.txt\necho Abaqus JOB case COMPLETED>case.log\n",
            encoding="ascii",
        )
        self.profile = dict(
            profile_payload(), host="127.0.0.1", port=port, hostFingerprint=key_fingerprint(self.key),
            abaqusCommand=str(self.launcher), computeRoot=str(self.compute), allowedRoots=[str(self.compute)],
        )
        self.snapshot = _powershell_encoded_command(_profile_from_payload(self.profile))
        self.drop_ack = drop_ack
        self.drop_monitor = False
        self.pending = Queue()
        self.ready = Event()
        self.stop = Event()
        self.events = []
        self.failure = None

    def set_job(self, oid):
        if not re.fullmatch("[0-9a-f]{32}", oid):
            raise ValueError("Unexpected operation identifier")
        self.oid = oid
        self.work = self.compute / ("case_" + oid)
        self.receipt = self.work / ".abaqus-tools-launch.json"
        self.ready.set()

    def get_allowed_auths(self, username):
        return "password"

    def check_auth_password(self, username, password):
        if username == self.profile["username"] and secrets.compare_digest(self.password, password):
            return paramiko.AUTH_SUCCESSFUL
        return paramiko.AUTH_FAILED

    def check_channel_request(self, kind, chanid):
        if kind == "session":
            return paramiko.OPEN_SUCCEEDED
        return paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED

    def check_channel_subsystem_request(self, channel, name):
        return name == "sftp" and self.ready.is_set() and super().check_channel_subsystem_request(channel, name)

    def check_channel_exec_request(self, channel, command):
        self.pending.put((channel, command))
        return True

    def allowed(self, incoming):
        if incoming == self.snapshot.encode("ascii"):
            return "snapshot", self.snapshot
        if not self.ready.wait(8):
            raise RuntimeError("Job request timed out")
        work = str(self.work)
        known = {
            "workspace": _command_for(
                jobs._workspace_script(), compute_root=str(self.compute), job_name="case", operation_id=self.oid,
            ),
            "launch": _command_for(
                jobs._start_job_script(), abaqus_command=str(self.launcher), work_directory=work,
                job_name="case", input_name="case.inp", oldjob_name="", fortran_name="", cpus=1,
                execution_arguments=[], memory="90%", datacheck=False, operation_id=self.oid,
            ),
            "recover": _command_for(jobs._recover_launch_script(), work_directory=work, operation_id=self.oid),
        }
        if self.receipt.exists():
            receipt = json.loads(self.receipt.read_bytes())
            if self.drop_monitor:
                known["terminate"] = _command_for(
                    jobs._control_job_script(), abaqus_command=str(self.launcher), work_directory=work,
                    job_name="case", action="terminate", operation_id=self.oid,
                )
            known["confirm"] = _command_for(jobs._history_probe(), work_directory=work, job_name="case")
            known["status"] = _command_for(
                jobs._job_status_script(), work_directory=work, job_name="case",
                process_id=receipt["process_id"], process_start_ticks=receipt["process_start_ticks"],
                operation_id=self.oid,
            )
        for name, expected in known.items():
            if incoming == expected.encode("ascii"):
                return name, expected
        raise PermissionError("Rejected command outside the loopback test allowlist")

    def serve(self, listener):
        try:
            while not self.stop.is_set():
                try:
                    connection, _ = listener.accept()
                except TimeoutError:
                    continue
                with connection, paramiko.Transport(connection) as session:
                    session.add_server_key(self.key)
                    session.set_subsystem_handler("sftp", paramiko.SFTPServer, _OneInput)
                    session.start_server(server=self)
                    channels = []
                    while session.is_active() and not self.stop.is_set():
                        accepted = session.accept(.05)
                        if accepted is not None:
                            channels.append(accepted)
                        try:
                            channel, incoming = self.pending.get_nowait()
                        except Empty:
                            continue
                        name, expected = self.allowed(incoming)
                        self.events.append(name)
                        process = subprocess.run(
                            expected.split(), capture_output=True, timeout=20, check=True,
                            cwd=self.compute, creationflags=subprocess.CREATE_NO_WINDOW,
                            env=dict(os.environ, TEMP=str(self.compute), TMP=str(self.compute)),
                        )
                        if name == "launch" and self.drop_ack:
                            # The receipt exists on the host. Disconnect before sending
                            # any response to the original start RPC.
                            self.events.append("lost-ack")
                            session.close()
                            break
                        if self.drop_monitor and name == "status" and "lost-status" not in self.events:
                            self.events.append("lost-status")
                            session.close()
                            break
                        if self.drop_monitor and name == "terminate":
                            # Only the mock job lock is released. The launcher and
                            # termination command both ran via the actual SSH transport.
                            assert self.work.resolve() == self.work and self.work.parent == self.compute
                            (self.work / "case.lck").rename(self.work / "case.released")
                            self.events.append("lost-terminate-ack")
                            session.close()
                            break
                        channel.sendall(process.stdout)
                        channel.send_exit_status(0)
                        channel.close()
        except Exception as exc:  # noqa: BLE001 - re-raised on the parent test thread
            self.failure = exc


@contextmanager
def _endpoint(root, drop_ack):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.settimeout(.2)
        listener.listen(1)
        server = _OneJob(root, listener.getsockname()[1], drop_ack)
        thread = Thread(target=server.serve, args=(listener,), daemon=True)
        thread.start()
        try:
            yield server
        finally:
            server.stop.set()
            thread.join(22)
            assert not thread.is_alive()
            if server.failure:
                raise server.failure


def test_remote_completion_rejects_fatal_before_rolling_tail(tmp_path):
    root = tmp_path.resolve()
    if root.drive.upper() == "C:" or not root.is_relative_to(Path(__file__).resolve().parents[2] / "GPTWork"):
        pytest.skip("Requires a non-C: project GPTWork basetemp")
    with _endpoint(root, False) as server, running_control_plane(root, remote_manager=RemoteConnectionManager()) as runtime:
        server.launcher.write_text(
            '@echo off\necho ***ERROR: input rejected>case.msg\n'
            'for /L %%n in (1,1,240) do @echo detail %%n>>case.msg\n'
            'echo Abaqus JOB case COMPLETED>case.log\n', encoding="ascii",
        )
        reply = api_request(runtime, "/api/v1/remote-server-commands", method="POST", timeout=25,
                            payload=command("connect", profile=server.profile,
                                            credentials={"password": server.password}, saveProfile=False))
        assert reply[0] == 200
        oid = create(runtime, request_for(server.source))
        server.set_job(oid)
        wait_for(lambda: view(runtime, oid)["status"] in {"succeeded", "failed"}, seconds=35)
        result = view(runtime, oid)
        assert result["status"] == "failed"
        assert result["error"]["code"] == "ABAQUS_REMOTE_ERROR"
        assert any("MSG" in line and "错误" in line for line in result["logs"])
        assert "detail 240" in result["logs"] and "detail 1" not in result["logs"]
        assert server.events.count("confirm") == 1
        assert server.events.count("launch") == 1


@pytest.mark.parametrize("drop_ack", [False, True], ids=["normal", "lost-launch-ack"])
def test_remote_receipts_over_pinned_ssh_and_sftp(tmp_path, drop_ack):
    root = tmp_path.resolve()
    if root.drive.upper() == "C:" or not root.is_relative_to(Path(__file__).resolve().parents[2] / "GPTWork"):
        pytest.skip("Requires a non-C: project GPTWork basetemp")
    manager = RemoteConnectionManager()
    with _endpoint(root, drop_ack) as server, running_control_plane(root, remote_manager=manager) as runtime:
        def connect():
            response = api_request(
                runtime, "/api/v1/remote-server-commands", method="POST", timeout=25,
                payload=command(
                    "connect", profile=server.profile, credentials={"password": server.password}, saveProfile=False,
                ),
            )
            assert response[0] == 200, response
            assert manager.connected_profile.host_fingerprint == key_fingerprint(server.key)

        connect()
        request = request_for(server.source)
        oid = create(runtime, request)
        server.set_job(oid)

        def observed():
            if server.failure:
                raise server.failure
            current = view(runtime, oid)
            assert current["status"] not in ("failed", "cancelled"), current.get("error")
            return current

        if drop_ack:
            wait_for(lambda: observed()["trackingState"] == "reconnecting", seconds=25)
            original = server.receipt.read_bytes()
            assert observed()["processId"] == 0
            assert not runtime.remote_job_manager.prepare_shutdown(reserve=False)["safeToStop"]
            assert create(runtime, request) == oid
            connect()
        wait_for(lambda: observed()["status"] == "succeeded", seconds=35)
        result = view(runtime, oid)
        receipt = json.loads(server.receipt.read_bytes())
        if drop_ack:
            assert server.receipt.read_bytes() == original
        assert receipt["state"] == "started" and receipt["operation_id"] == oid
        assert receipt["process_id"] == result["processId"] > 0
        assert runtime.remote_job_manager.prepare_shutdown(reserve=False)["safeToStop"]
        assert (server.work / "case.inp").read_bytes() == server.source.read_bytes()
        assert not list(server.work.glob("*.part-*"))
        assert (server.work / "launch-count.txt").read_text().splitlines() == ["called"]
        assert create(runtime, request) == oid
        assert server.events.count("launch") == server.events.count("workspace") == server.events.count("upload") == 1
        assert server.events.count("recover") == int(drop_ack)
        assert server.events.count("snapshot") == 1 + int(drop_ack)
        assert server.events.count("status") >= 2
        assert server.events.count("confirm") == 1
        proof = {
            "status": result["status"], "operationId": oid, "processId": result["processId"], "dropAck": drop_ack,
            "events": server.events, "sameInput": True, "pinned": True, "launchCount": 1, "safeToStop": True,
            "originalReceiptPreserved": True if drop_ack else None,
        }
    (root / "verification.json").write_text(json.dumps(proof, indent=2), encoding="utf-8")


def test_monitor_disconnect_offline_cancel_restart_and_lost_control_ack(tmp_path):
    """Two TCP disconnects and a fresh backend, with the original signed-in identity."""
    root = tmp_path.resolve()
    if root.drive.upper() == "C:" or not root.is_relative_to(Path(__file__).resolve().parents[2] / "GPTWork"):
        pytest.skip("Requires a non-C: project GPTWork basetemp")
    with _endpoint(root, False) as server:
        server.drop_monitor = True
        server.launcher.write_text(
            '@echo off\nif /i "%~1"=="terminate" goto stop\n'
            'echo called>>launch-count.txt\necho running>case.lck\nexit /b 0\n'
            ':stop\necho called>>terminate-count.txt\necho Abaqus JOB case TERMINATED>case.log\n',
            encoding="ascii",
        )

        def connect(runtime):
            response = api_request(
                runtime, "/api/v1/remote-server-commands", method="POST", timeout=25,
                payload=command("connect", profile=server.profile,
                                credentials={"password": server.password}, saveProfile=False),
            )
            assert response[0] == 200, response

        with running_control_plane(root, remote_manager=RemoteConnectionManager()) as runtime:
            connect(runtime)
            request = request_for(server.source)
            oid = create(runtime, request)
            server.set_job(oid)
            wait_for(lambda: view(runtime, oid)["trackingState"] == "reconnecting", seconds=35)
            assert "lost-status" in server.events
            receipt = server.receipt.read_bytes()
            original = view(runtime, oid)
            assert original["processId"] > 0 and original["status"] == "running"
            result = api_request(runtime, f"/api/v1/remote-jobs/{oid}/control", method="POST",
                                 payload={"schemaVersion": 1, "action": "cancel"})
            assert result[0] == 202 and "terminate" not in server.events
            assert view(runtime, oid)["status"] == "cancelling"
            assert not runtime.remote_job_manager.prepare_shutdown(reserve=False)["safeToStop"]

        with running_control_plane(root, remote_manager=RemoteConnectionManager()) as runtime:
            restored = view(runtime, oid)
            assert restored["trackingState"] == "reconnecting" and restored["status"] == "cancelling"
            assert create(runtime, request) == oid
            connect(runtime)
            wait_for(lambda: "lost-terminate-ack" in server.events
                     and view(runtime, oid)["trackingState"] == "reconnecting", seconds=30)
            assert view(runtime, oid)["status"] == "cancelling"
            assert not runtime.remote_job_manager.prepare_shutdown(reserve=False)["safeToStop"]
            connect(runtime)
            wait_for(lambda: view(runtime, oid)["status"] == "cancelled", seconds=35)
            final = view(runtime, oid)
            assert final["processId"] == original["processId"] and final["trackingState"] == "finished"
            assert runtime.remote_job_manager.prepare_shutdown(reserve=False)["safeToStop"]
            assert server.receipt.read_bytes() == receipt
            assert server.events.count("status") >= 5
            assert server.events.count("confirm") == 1
            assert server.events.count("snapshot") == 3 and "recover" not in server.events
            for event in ("workspace", "upload", "launch", "terminate"):
                assert server.events.count(event) == 1
            for event in ("launch", "terminate"):
                assert (server.work / (event + "-count.txt")).read_text().splitlines() == ["called"]
            proof = dict(events=server.events, operationId=oid, processId=final["processId"],
                         before=original["status"], restored=restored["status"], final=final["status"],
                         originalReceiptPreserved=True, safeToStop=True)
    (root / "verification.json").write_text(json.dumps(proof, indent=2), encoding="utf-8")
