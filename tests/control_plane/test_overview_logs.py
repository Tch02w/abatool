"""Real loopback requests with in-memory run records. No solver is launched."""

import json
from contextlib import closing
from http.client import HTTPConnection
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import ProxyHandler, Request, build_opener

import pytest

from modules.control_plane.local_queue_runtime import (
    LocalJobProcessController,
    _RuntimeRecord,
)
from modules.control_plane.remote_jobs import RemoteJobOperation, RemoteJobRequest
from modules.submitter.queue_store import save_joblist_state
from tests.control_plane.test_api import TEST_TOKEN, running_control_plane
from tests.control_plane.test_restart_dependency_edits import job

LOCAL = "/api/v1/local-queue-runtime"
REMOTE = "/api/v1/remote-jobs"


def read(runtime, path, scope=None):
    headers = {"Authorization": f"Bearer {TEST_TOKEN}", "Prefer": "wait=0"}
    if scope is not None:
        headers["X-Abaqus-Log-For"] = scope
    req = Request(runtime.base_url + path, headers=headers)
    with build_opener(ProxyHandler({})).open(req, timeout=8) as response:
        return json.load(response)


def conditional(client, path, scope, tag=None, *, no_wait=False):
    headers = {"Authorization": f"Bearer {TEST_TOKEN}", "Connection": "keep-alive"}
    if no_wait:
        headers["Prefer"] = "wait=0"
    if scope is not None:
        headers["X-Abaqus-Log-For"] = scope
    if tag:
        headers["If-None-Match"] = tag
    client.request("GET", path, headers=headers)
    response = client.getresponse()
    raw = response.read()
    if response.status == 304:
        assert response.getheader("ETag") == tag and not raw
        assert response.getheader("Content-Length") is None
        return tag, None
    assert response.status == 200
    return response.getheader("ETag"), json.loads(raw)


@pytest.mark.parametrize("path", [LOCAL, REMOTE])
def test_conditional_read_is_scoped_and_busy_is_never_unchanged(tmp_path, path):
    with running_control_plane(tmp_path) as runtime, closing(HTTPConnection(runtime.host, runtime.port, timeout=5)) as client:
        manager = runtime.local_queue_runtime if path == LOCAL else runtime.remote_job_manager
        tag, data = conditional(client, path, "none")
        sock = client.sock
        assert tag.startswith('W/"') and data["operations"] == []
        assert conditional(client, path, "none", tag) == (tag, None)
        with manager._lock:
            assert conditional(client, path, "none", tag, no_wait=True) == (
                None, {"schemaVersion": 1, "refreshPending": True},
            )
        assert conditional(client, path, "none", tag) == (tag, None)
        assert sock is not None and client.sock is sock
        # Identical rows are not sufficient if the requested selection differs.
        changed, payload = conditional(client, path, "id=missing", tag)
        assert changed and changed != tag and payload["operations"] == []
        assert conditional(client, path, "none", tag)[1] is not None
        assert conditional(client, path, None, tag)[0] is None
        other = REMOTE if path == LOCAL else LOCAL
        assert conditional(client, other, "none", tag)[1] is not None
        last, _ = conditional(client, path, "none")
    with running_control_plane(tmp_path) as new, closing(HTTPConnection(new.host, new.port, timeout=5)) as client:
        after, payload = conditional(client, path, "none", last)
        assert after != last and payload["operations"] == []


def test_local_rollover_attempt_and_queue_changes_invalidate_overview(tmp_path):
    item = job(tmp_path, "roll")
    save_joblist_state([], [item], tmp_path / "joblist.json")
    with running_control_plane(tmp_path) as runtime, closing(HTTPConnection(runtime.host, runtime.port, timeout=5)) as client:
        manager = runtime.local_queue_runtime
        with manager._lock:
            record = _RuntimeRecord(
                item.item_id, item.job_name, LocalJobProcessController(),
                finished_at="2026-12-02T00:00:00Z", logs=["old", "same"],
            )
            manager._runs[item.item_id] = record
        scope = "id=" + item.item_id
        initial, snapshot = conditional(client, LOCAL, scope)
        assert snapshot["queue"]["capturedAt"] and snapshot["operations"][0]["logs"] == ["old", "same"]
        assert conditional(client, LOCAL, scope, initial) == (initial, None)
        with manager._lock:
            record.logs[:] = ["new", "same"]
        tag, result = conditional(client, LOCAL, scope, initial)
        assert tag != initial and result["operations"][0]["logs"] == ["new", "same"]
        with manager._lock:
            record.progress = 77
        next_tag, update = conditional(client, LOCAL, scope, tag)
        assert next_tag != tag and update["operations"][0]["progress"] == 77
        item.attempt_id = "rerun"
        save_joblist_state([], [item], tmp_path / "joblist.json")
        tag, changed = conditional(client, LOCAL, scope, next_tag)
        assert changed["operations"] == [] and changed["queue"]["queueItems"][0]["attemptId"] == "rerun"
        save_joblist_state([], [], tmp_path / "joblist.json")
        assert conditional(client, LOCAL, scope, tag)[1]["queue"]["queueItems"] == []


def test_remote_nested_values_and_filter_invalidate_overview(tmp_path):
    with running_control_plane(tmp_path) as runtime, closing(HTTPConnection(runtime.host, runtime.port, timeout=5)) as client:
        manager = runtime.remote_job_manager
        operation = RemoteJobOperation(
            RemoteJobRequest("remote", "case", "upload", "case.inp", "", "", 1, "90%", False),
            status="failed", tracking_state="finished", logs=["A"], error={"code": "TEST", "message": "first"},
        )
        with manager._lock:
            manager._operations[operation.operation_id] = operation
        scope = "id=" + operation.operation_id
        tag, _ = conditional(client, REMOTE, scope)
        assert conditional(client, REMOTE, scope, tag) == (tag, None)
        for field, edit in (("logs", lambda: operation.logs.append("B")),
                            ("files", lambda: operation.files.update(sta="case.sta")),
                            ("error", lambda: operation.error.update(message="next"))):
            with manager._lock:
                edit()
            next_tag, payload = conditional(client, REMOTE, scope, tag)
            assert next_tag != tag and payload["operations"][0][field] == getattr(operation, field)
            tag = next_tag
        assert conditional(client, REMOTE + "?activeOnly=true", scope, tag)[1]["operations"] == []


def test_local_active_beyond_recent_and_older_selected_log(tmp_path):
    items = [job(tmp_path, f"Model{i}") for i in range(104)]
    items[1].item_id = "历史 1/+%"
    save_joblist_state([], items, tmp_path / "joblist.json")
    with running_control_plane(tmp_path) as runtime:
        manager = runtime.local_queue_runtime
        with manager._lock:
            for i, item in enumerate(items):
                manager._runs[item.item_id] = _RuntimeRecord(
                    item.item_id, item.job_name, LocalJobProcessController(),
                    started_at=f"2026-12-01T00:{i // 60:02}:{i % 60:02}Z",
                    finished_at="2026-12-02T00:00:00Z" if i else "",
                    logs=[f"log-{i}"],
                )
        legacy = read(runtime, LOCAL)
        assert legacy["activeItemIds"] == ["Model0"]
        assert any(op["itemId"] == "Model0" and op["active"] for op in legacy["operations"])
        assert legacy["operations"][0]["logs"] == ["log-103"]
        selected = read(runtime, LOCAL, "id=" + quote(items[1].item_id, safe=""))
        records = {op["itemId"]: op for op in selected["operations"]}
        assert records["Model0"]["active"] and records["Model0"]["logsOmitted"]
        assert records[items[1].item_id]["logs"] == ["log-1"]
        assert [op["logs"] for op in records.values() if op["logs"]] == [["log-1"]]
        assert all(not op["logs"] for op in read(runtime, LOCAL, "none")["operations"])
        assert read(runtime, LOCAL)["operations"][0]["logs"] == ["log-103"]


def test_selected_log_excludes_old_attempt_and_rejects_incremental_request(tmp_path):
    item = job(tmp_path, "Rerun")
    item.attempt_id = "next"
    save_joblist_state([], [item], tmp_path / "joblist.json")
    with running_control_plane(tmp_path) as runtime:
        manager = runtime.local_queue_runtime
        with manager._lock:
            manager._runs[item.item_id] = _RuntimeRecord(
                item.item_id, item.job_name, LocalJobProcessController(),
                attempt_id="previous", finished_at="2026-12-02T00:00:00Z", logs=["previous"],
            )
        scope = "id=" + item.item_id
        result = read(runtime, LOCAL, scope)
        assert result["queue"]["queueItems"][0]["attemptId"] == "next"
        assert result["operations"] == []
        with pytest.raises(HTTPError) as error:
            read(runtime, LOCAL + "?afterRevision=0", scope)
        assert error.value.code == 400


def test_remote_selection_keeps_summary_and_distinguishes_empty_from_omitted(tmp_path):
    with running_control_plane(tmp_path) as runtime:
        manager = runtime.remote_job_manager
        ops = [
            RemoteJobOperation(
                RemoteJobRequest(str(i), "case", "upload", "case.inp", "", "", 1, "90%", False),
                status="succeeded", tracking_state="finished", logs=[str(i)] if i else [],
            )
            for i in range(3)
        ]
        with manager._lock:
            manager._operations.update({op.operation_id: op for op in ops})
        selected = read(runtime, REMOTE, "id=" + ops[1].operation_id)["operations"]
        assert [op["logs"] for op in selected] == [[], ["1"], []]
        assert [op.get("logsOmitted", False) for op in selected] == [True, False, False]
        assert read(runtime, REMOTE + "?activeOnly=true", "none")["operations"] == []
        assert all(not op["logs"] for op in read(runtime, REMOTE, "id=gone")["operations"])
        assert read(runtime, REMOTE)["operations"][0]["logs"] == ["2"]
        assert read(runtime, REMOTE + "/" + ops[2].operation_id)["logs"] == ["2"]


@pytest.mark.parametrize("scope", ["*", "id=", "id=%GG", "id=%FF", "id=%00", "id=foo,none"])
def test_invalid_log_scope_cannot_fall_back_to_all_logs(tmp_path, scope):
    with running_control_plane(tmp_path) as runtime:
        for path in (LOCAL, REMOTE):
            with pytest.raises(HTTPError) as error:
                read(runtime, path, scope)
            assert error.value.code == 400
