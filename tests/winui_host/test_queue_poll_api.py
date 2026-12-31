"""Native automatic polling can defer; explicit reads wait for the committed queue."""

import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from modules.submitter.constants import STATUS_FAILED
from modules.submitter.queue_store import save_joblist_state
from tests.control_plane.test_api import api_request, running_control_plane
from tests.control_plane.test_remote_job_recovery import RecoverableRemote, request_for
from tests.control_plane.test_remote_submission_reconcile import connect
from tests.control_plane.test_restart_dependency_edits import job
from tests.winui_host import test_shutdown_api

queue_client = test_shutdown_api.close_client


def test_candidate_clicks_coalesce_and_reconcile_failed_writes(tmp_path, queue_client):
    from modules.submitter.queue_store import load_joblist_state
    from tests.control_plane.test_job_queue_commands_api import command, post_command

    paths = [tmp_path / f"{name}.inp" for name in ("A", "B", "C")]
    for path in paths:
        path.write_text("*Heading\n", encoding="ascii")
    queue = tmp_path / "joblist.json"
    with running_control_plane(tmp_path, joblist_path=queue) as runtime:
        assert post_command(runtime, command("addCandidates", paths=list(map(str, paths)), source="文件",
                                             skipRestartNames=False, skipExistingResults=False))[0] == 200
        result = subprocess.run(
            ["dotnet", str(queue_client), "--candidate-selection-api", str(runtime.descriptor_path)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=40, check=False,
        )
        assert result.returncode == 0, (result.stdout, result.stderr)
    candidates, formal, error = load_joblist_state(queue, restore_active_state=False)
    assert not error
    assert [(row.job_name, row.selected) for row in candidates] == [("B", False)]
    assert [row.job_name for row in formal] == ["A"]


def test_resource_counters_never_turn_unreadable_data_into_zeroes(tmp_path, queue_client):
    with running_control_plane(tmp_path) as runtime:
        path = tmp_path / "joblist.json"
        path.write_bytes(b'{"queue_items": [')
        result = subprocess.run(
            ["dotnet", str(queue_client), "--resource-error-api", str(runtime.descriptor_path)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=False,
        )
        assert result.returncode == 0, (result.stdout, result.stderr)
        assert path.read_bytes() == b'{"queue_items": ['


@pytest.mark.parametrize("legacy", [False, True])
def test_command_poll_native_client_and_legacy_fallback(tmp_path, monkeypatch, queue_client, legacy):
    from modules.control_plane.contracts import ApiProblem
    from modules.control_plane.server import ControlPlaneRequestHandler
    from tests.control_plane.test_local_queue_runtime_api import queue_item

    with running_control_plane(tmp_path) as runtime:
        save_joblist_state([], [queue_item(tmp_path, "scheduled")], tmp_path / "joblist.json")
        reads = []
        original = ControlPlaneRequestHandler.do_GET

        def observe(handler):
            reads.append((handler.path, handler.headers.get("X-Abaqus-Log-For")))
            if legacy and handler.path == "/api/v1/local-queue-command-state":
                handler._send_problem(ApiProblem(404, "ENDPOINT_NOT_FOUND", "old endpoint"), "old")
                return
            return original(handler)

        monkeypatch.setattr(ControlPlaneRequestHandler, "do_GET", observe)
        if legacy:
            def without_tags(handler, payload, tag, trace_id, **options):
                handler._send_json(200, payload, trace_id)
            monkeypatch.setattr(ControlPlaneRequestHandler, "_send_conditional", without_tags)
        mode = "--legacy-poll-api" if legacy else "--command-poll-api"
        result = subprocess.run(
            ["dotnet", str(queue_client), mode, str(runtime.descriptor_path)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=False,
        )
        assert result.returncode == 0, (result.stdout, result.stderr)
        assert reads.count(("/api/v1/local-queue-command-state", None)) == 1
        assert reads.count(("/api/v1/local-queue-runtime", "none")) == int(legacy)


@pytest.mark.parametrize(("owner", "next_owner"), [
    ("job_queue_service", None),
    ("local_queue_runtime", None),
    ("local_queue_runtime", "job_queue_service"),
])
def test_native_poll_defers_on_either_lock_then_reads_committed_failure(
    tmp_path, monkeypatch, queue_client, owner, next_owner,
):
    row = job(tmp_path, "Example")
    queue = tmp_path / "joblist.json"
    save_joblist_state([], [row], queue)
    row.status = STATUS_FAILED
    row.message = "Workspace refused"
    with running_control_plane(tmp_path, joblist_path=queue) as runtime, ThreadPoolExecutor(max_workers=1) as pool:
        strict_read = threading.Event()
        confirmed, next_locked, deferred_again = threading.Event(), threading.Event(), threading.Event()
        snapshot = runtime.local_queue_runtime.snapshot

        def observe_request(*, wait=True, **options):
            if wait:
                strict_read.set()
            result = snapshot(wait=wait, **options)
            if wait and next_owner:
                # Hold the confirmed HTTP response until the next writer has the other lock.
                confirmed.set()
                assert next_locked.wait(5)
            elif not wait and next_locked.is_set() and result is None:
                deferred_again.set()
            return result

        monkeypatch.setattr(runtime.local_queue_runtime, "snapshot", observe_request)
        with getattr(runtime, owner)._lock:
            client = pool.submit(subprocess.run,
                ["dotnet", str(queue_client), "--queue-poll-api", str(runtime.descriptor_path), row.message],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20, check=False)
            assert strict_read.wait(8), "Client must reach its strict request while the writer still holds the lock"
            assert not client.done()
            save_joblist_state([], [row], queue)
        if next_owner:
            assert confirmed.wait(5)
            with getattr(runtime, next_owner)._lock:
                next_locked.set()
                assert deferred_again.wait(5)
        result = client.result()
        assert result.returncode == 0, (result.stdout, result.stderr)


def test_overview_poll_reads_local_while_remote_journal_is_saving(tmp_path, monkeypatch, queue_client):
    row = job(tmp_path, "Example")
    queue = tmp_path / "joblist.json"
    save_joblist_state([], [row], queue)
    remote = RecoverableRemote()
    with running_control_plane(tmp_path, joblist_path=queue, remote_manager=remote) as runtime, ThreadPoolExecutor(max_workers=2) as pool:
        request = request_for(tmp_path / "withdrawn.inp") | {"expectedProfile": connect(runtime, "127.0.0.1")}
        saving, release, strict_read = threading.Event(), threading.Event(), threading.Event()
        manager = runtime.remote_job_manager
        save = manager._journal.save
        snapshot = manager.list_snapshots

        def hold_write(record):
            saving.set()
            assert release.wait(30)
            return save(record)

        def observe_request(*, wait=True, **options):
            if wait:
                strict_read.set()
            return snapshot(wait=wait, **options)

        monkeypatch.setattr(manager._journal, "save", hold_write)
        monkeypatch.setattr(manager, "list_snapshots", observe_request)
        writer = pool.submit(api_request, runtime, "/api/v1/remote-job-withdrawals",
                             method="POST", payload=request, timeout=35)
        try:
            assert saving.wait(5)
            client = pool.submit(subprocess.run,
                ["dotnet", str(queue_client), "--remote-poll-api", str(runtime.descriptor_path), row.job_name],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20, check=False)
            assert strict_read.wait(15), "Automatic reads must reach the explicit read while the write is held"
            assert not client.done()
        finally:
            release.set()
        assert writer.result()[0] == 200 and remote.starts == 0
        result = client.result()
        assert result.returncode == 0, (result.stdout, result.stderr)
