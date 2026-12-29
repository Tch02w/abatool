"""Real loopback requests with in-memory run records. No solver is launched."""

import json
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import ProxyHandler, Request, build_opener

import pytest

from modules.control_plane.local_queue_runtime import LocalJobProcessController, _RuntimeRecord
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
