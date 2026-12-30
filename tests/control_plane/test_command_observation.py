"""Menu reads must not invalidate page data or copy job histories."""

import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from modules.control_plane.local_queue_runtime import LocalJobProcessController, _RuntimeRecord
from modules.control_plane.remote_jobs import RemoteJobOperation, RemoteJobRequest
from modules.submitter.constants import STATUS_FAILED, STATUS_WAITING_DEPENDENCY
from modules.submitter.queue_store import save_joblist_state
from tests.control_plane.test_api import TEST_TOKEN, api_request, running_control_plane
from tests.control_plane.test_local_queue_changes import poll
from tests.control_plane.test_local_queue_runtime_api import queue_item
from tests.control_plane.test_remote_servers_api import FakeRemoteManager
from tests.control_plane.test_remote_transfers_api import _connect

MENU = "/api/v1/local-queue-command-state"
LOCAL = "/api/v1/local-queue-runtime"
SERVERS = "/api/v1/remote-servers"


def get(runtime, path, tag=None, **headers):
    headers["Authorization"] = f"Bearer {TEST_TOKEN}"
    if tag:
        headers["If-None-Match"] = tag
    try:
        response = urlopen(Request(runtime.base_url + path, headers=headers), timeout=5)
    except HTTPError as exc:
        response = exc
    with response:
        body = response.read()
        return response.status, response.headers.get("ETag"), json.loads(body) if body else None


def test_menu_never_displaces_selected_log_or_queue_and_detects_writes(tmp_path):
    with running_control_plane(tmp_path) as runtime:
        picked, external, formal = [queue_item(tmp_path, name) for name in ("pick", "external", "formal")]
        external.is_external = True
        formal.status = STATUS_FAILED
        path = tmp_path / "joblist.json"
        save_joblist_state([picked], [external, formal], path)
        revision = poll(runtime)["revision"]
        scope = {"X-Abaqus-Log-For": "id=" + formal.item_id}
        _, tag, _ = get(runtime, LOCAL, **scope)
        assert tag
        empty = dict(schemaVersion=1, active=False, activeItemIds=[], hasPendingTerminationTargets=False)
        assert get(runtime, MENU) == (200, None, empty)
        assert get(runtime, LOCAL, tag, **scope) == (304, tag, None)
        assert poll(runtime, revision)["unchanged"]
        formal.status = STATUS_WAITING_DEPENDENCY
        save_joblist_state([], [formal], path)
        assert get(runtime, MENU)[2] == dict(empty, hasPendingTerminationTargets=True)
        assert get(runtime, LOCAL, tag, **scope)[0] == 200
        assert poll(runtime, revision)["queue"]["queueItems"][0]["status"] == STATUS_WAITING_DEPENDENCY
        path.write_text("{", encoding="utf-8")
        assert get(runtime, MENU)[0] == 500
        assert api_request(runtime, MENU, token=None)[0] == 401


@pytest.mark.parametrize("owner", ["local_queue_runtime", "job_queue_service"])
def test_busy_menu_read_is_not_an_idle_queue(tmp_path, owner):
    with running_control_plane(tmp_path) as runtime:
        with getattr(runtime, owner)._lock:
            assert get(runtime, MENU, Prefer="wait=0")[2] == {"schemaVersion": 1, "refreshPending": True}
        manager = runtime.local_queue_runtime
        record = _RuntimeRecord("sample", "example", LocalJobProcessController(), logs=["private"])
        with manager._lock:
            manager._runs["sample"] = record
        try:
            assert get(runtime, MENU)[2] == dict(schemaVersion=1, active=False, activeItemIds=["sample"],
                                                 hasPendingTerminationTargets=False)
        finally:
            with manager._lock:
                manager._runs.clear()


def test_server_tag_tracks_activity_and_does_not_build_operation_snapshots(tmp_path, monkeypatch):
    with running_control_plane(tmp_path, remote_manager=FakeRemoteManager()) as runtime:
        _, initial, _ = get(runtime, SERVERS)
        _connect(runtime)
        manager = runtime.remote_job_manager
        with monkeypatch.context() as patch:
            patch.setattr(manager, "_snapshot_locked", lambda *a, **kw: pytest.fail("unnecessary job snapshot"))
            status, tag, _ = get(runtime, SERVERS, initial)
            assert status == 200 and tag and tag != initial
            assert get(runtime, SERVERS, tag) == (304, tag, None)
            with manager._lock:
                for i, state in enumerate(("queued", "starting", "running", "cancelling", "succeeded", "failed")):
                    op = RemoteJobOperation(
                        RemoteJobRequest(str(i), f"job{i}", "upload", "case.inp", "", "", 1, "90%", False),
                        status=state, logs=["sample"] * 250,
                    )
                    manager._operations[op.operation_id] = op
            try:
                status, changed, body = get(runtime, SERVERS, tag)
                assert status == 200 and changed != tag
                resource = body["connection"]["resource"]
                assert (resource["running_jobs"], resource["waiting_jobs"]) == (3, 1)
                assert resource["active_jobs"] == ["job3", "job2", "job1", "job0"]
                assert get(runtime, SERVERS, changed) == (304, changed, None)
            finally:
                with manager._lock:
                    manager._operations.clear()
            assert get(runtime, SERVERS, changed)[2]["connection"]["resource"]["active_jobs"] == []
            with manager._lock:
                patch.setattr(manager, "_history_error", "unreadable")
            assert get(runtime, SERVERS, changed)[0] == 503
