"""Every queue consumer must use the queue owned by its backend instance."""
from __future__ import annotations

import hashlib
import json

import pytest

from modules.common.json_io import save_json_mapping
from modules.control_plane.job_queues import project_formal_items, project_job_queues
from modules.control_plane.restart_result_plans import build_restart_result_plan
from modules.submitter.models import QueueItem
from tests.control_plane.test_api import (
    api_request,
    json_response,
    running_control_plane,
)
from tests.control_plane.test_odb_result_batches import publish, wait


def test_restart_projection_preserves_queue_fields_and_detaches_dependencies():
    items = [
        QueueItem(job_name="Base", item_id="root", pids=[42], pid_create_times={"42": 12.0}),
        QueueItem(job_name="Next", item_id="child", run_mode="restart",
                  dependency_job_ids=["root"], oldjob_name="Base", memory="75%", cores=4),
    ]
    projected = project_formal_items(items)
    assert projected == project_job_queues([], items)["queueItems"]
    projected[1]["dependencyJobIds"].clear()
    assert items[1].dependency_job_ids == ["root"]


@pytest.fixture
def queues(tmp_path, monkeypatch):
    if tmp_path.resolve().drive.casefold() == "c:":
        pytest.skip("ODB fixtures require a non-system temporary directory")
    selected = tmp_path / "selected.json"
    foreign = tmp_path / "foreign.json"
    (tmp_path / "out").mkdir()
    for name in ("base", "restart"):
        (tmp_path / f"{name}.odb").write_bytes(name.encode())
    save_json_mapping(selected, {"queue_items": [
        {"item_id": "base", "job_id": "base", "job_name": "base", "status": "已完成",
         "effective_work_dir": str(tmp_path)},
        {"item_id": "restart", "job_id": "restart", "job_name": "restart", "status": "已完成",
         "run_mode": "restart", "oldjob_name": "base", "oldjob_path": str(tmp_path / "base.odb"),
         "dependency_job_ids": ["base"], "effective_work_dir": str(tmp_path)},
    ]})
    save_json_mapping(foreign, {"queue_items": [
        {"item_id": "foreign", "job_id": "foreign", "job_name": "foreign", "status": "已完成"},
    ]})
    for module in ("job_queue_commands", "job_queues", "resources"):
        monkeypatch.setattr(f"modules.control_plane.{module}.JOBLIST_PATH", foreign)
    before = hashlib.sha256(foreign.read_bytes()).hexdigest()
    yield selected
    assert hashlib.sha256(foreign.read_bytes()).hexdigest() == before


@pytest.mark.parametrize("consumer", ["resources", "chains", "plan"])
def test_read_models_use_the_runtime_queue(tmp_path, queues, consumer):
    with running_control_plane(tmp_path, joblist_path=queues) as runtime:
        queue = json_response(api_request(runtime, "/api/v1/job-queues"))
        assert {item["jobId"] for item in queue["queueItems"]} == {"base", "restart"}
        if consumer == "resources":
            response = api_request(runtime, "/api/v1/local-resources")
            assert response[0] == 200
            assert json_response(response)["totalJobs"] == 2
        elif consumer == "chains":
            response = api_request(runtime, "/api/v1/restart-chains")
            assert response[0] == 200
            nodes = json_response(response)["nodes"]
            assert {item["jobId"] for item in nodes} == {"restart"}
            assert nodes[0]["validationStatus"] == "valid"
        else:
            response = api_request(runtime, "/api/v1/restart-result-plans", method="POST", payload={
                "schemaVersion": 1, "itemId": "restart", "outputDirectory": str(tmp_path / "out"),
            })
            assert response[0] == 200, response
            plan = json_response(response)
            assert plan["valid"] and len(plan["steps"]) == 1
            assert plan["steps"][0]["originalOdb"] == str(tmp_path / "base.odb")


@pytest.mark.parametrize("first_reader", ["restart-chains", "restart-result-plans"])
def test_restart_readers_share_queue_history_and_reject_stale_batch(tmp_path, queues, first_reader):
    held = queues.rename(tmp_path / "held.json")
    original = held.read_bytes()
    preview = {"schemaVersion": 1, "itemId": "restart", "outputDirectory": str(tmp_path / "out")}
    plan = build_restart_result_plan(preview, joblist_path=held)
    assert plan["valid"]
    request = {
        "schemaVersion": 1, "clientRequestId": "stale-restart",
        "source": {"kind": "restart", "expectedPlan": plan},
        "options": {"includeHistory": True, "compressResult": False, "copyOriginal": False},
    }
    posts = {"restart-result-plans": preview, "odb-result-batches": request}

    with running_control_plane(tmp_path, joblist_path=queues) as runtime:
        def read(endpoint):
            payload = posts.get(endpoint)
            return api_request(runtime, "/api/v1/" + endpoint, method="POST" if payload else "GET", payload=payload)

        assert json_response(read("restart-chains"))["nodeCount"] == 0
        held.rename(queues)
        # Only this endpoint sees the file before it disappears. A simultaneous
        # dispatch must not block a read of the last committed document.
        with runtime.job_queue_service._lock:
            first = read(first_reader)
            assert first[0] == 200
            if first_reader == "restart-chains":
                assert json_response(first)["nodeCount"] == 1
            else:
                assert json_response(first) == plan
        queues.rename(held)
        for endpoint in ("restart-chains", *posts, "local-resources", "job-queues"):
            failed = read(endpoint)
            assert failed[0] == 500, (endpoint, failed)
            assert json_response(failed)["error"]["code"] == "JOB_QUEUE_STATE_UNREADABLE"
        assert not queues.exists() and held.read_bytes() == original
        assert not runtime.httpd.context.odb_result_batch_manager.list_snapshots()

        held.rename(queues)
        assert json_response(read("restart-chains"))["nodeCount"] == 1
        assert json_response(read("restart-result-plans")) == plan
        save_json_mapping(queues, {"queue_items": []})
        assert json_response(read("restart-chains"))["nodeCount"] == 0
        for endpoint in posts:
            missing = read(endpoint)
            assert missing[0] == 404
            assert json_response(missing)["error"]["code"] == "RESTART_JOB_NOT_FOUND"
    assert not list((tmp_path / "out").iterdir())


def test_changed_parent_requires_explicit_new_preview_and_admission(tmp_path, queues):
    options = {"includeHistory": False, "compressResult": True, "copyOriginal": True}
    payload = {"schemaVersion": 1, "itemId": "restart", "outputDirectory": str(tmp_path / "out")}
    with running_control_plane(tmp_path, joblist_path=queues, odb_merge_runner=publish,
                               odb_merge_command_provider=lambda: "fixture") as runtime:
        def preview():
            reply = api_request(runtime, "/api/v1/restart-result-plans", method="POST", payload=payload)
            assert reply[0] == 200
            assert json_response(reply)["valid"]
            return json_response(reply)

        def start(plan):
            return api_request(runtime, "/api/v1/odb-result-batches", method="POST", payload={
                "schemaVersion": 1, "clientRequestId": "recheck-parent",
                "source": {"kind": "restart", "expectedPlan": plan}, "options": options,
            })

        previous = preview()
        document = json.loads(queues.read_bytes())
        parent, child = document["queue_items"]
        (tmp_path / "other.odb").write_bytes(b"other")
        parent.update(job_name="other", job_id="other")
        child.update(oldjob_path=str(tmp_path / "other.odb"), oldjob_name="other", dependency_job_ids=["other"])
        save_json_mapping(queues, document)
        rejected = start(previous)
        assert rejected[0] == 409
        assert json_response(rejected)["error"]["code"] == "RESTART_PLAN_CHANGED"
        fresh = preview()
        assert fresh["finalOutputOdb"] == previous["finalOutputOdb"]
        assert fresh["steps"][0]["originalOdb"] == str(tmp_path / "other.odb")
        manager = runtime.httpd.context.odb_result_batch_manager
        assert not manager.list_snapshots() and not list((tmp_path / "out").iterdir())
        accepted = start(fresh)
        assert accepted[0] == 202
        operation = json_response(accepted)["operationId"]
        final = wait(manager, operation)
        assert final["status"] == "succeeded" and final["options"] == options
        assert final["plans"] == [fresh]
        assert json_response(start(fresh))["operationId"] == operation
        assert len(manager.list_snapshots()) == 1


def test_preview_prefers_exact_item_id_over_a_different_jobs_alias(tmp_path, queues):
    document = json.loads(queues.read_bytes())
    parent, child = document["queue_items"]
    parent["job_id"] = "restart"
    child.update(job_id="alternate-id", dependency_job_ids=["restart"])
    save_json_mapping(queues, document)
    with running_control_plane(tmp_path, joblist_path=queues) as runtime:
        def preview(key):
            return api_request(runtime, "/api/v1/restart-result-plans", method="POST", payload={
                "schemaVersion": 1, "itemId": key, "outputDirectory": str(tmp_path / "out"),
            })

        exact = preview("restart")
        assert exact[0] == 200 and json_response(exact)["valid"]
        assert json_response(exact)["targetJobId"] == "alternate-id"
        assert json_response(preview("alternate-id")) == json_response(exact)
        document["queue_items"].append(dict(child, item_id="another-row"))
        save_json_mapping(queues, document)
        ambiguous = preview("alternate-id")
        assert ambiguous[0] == 409
        assert json_response(ambiguous)["error"]["code"] == "AMBIGUOUS_RESTART_JOB"


def test_restart_preview_reports_corruption_instead_of_missing_job(tmp_path, queues):
    queues.write_bytes(b'{"queue_items":[')
    with running_control_plane(tmp_path, joblist_path=queues) as runtime:
        response = api_request(runtime, "/api/v1/restart-result-plans", method="POST", payload={
            "schemaVersion": 1, "itemId": "restart", "outputDirectory": str(tmp_path / "out"),
        })
        assert response[0] == 500
        assert json_response(response)["error"]["code"] == "JOB_QUEUE_STATE_UNREADABLE"
    assert queues.read_bytes() == b'{"queue_items":['
    assert not list((tmp_path / "out").iterdir())


def test_restart_batch_revalidates_against_the_runtime_queue(tmp_path, queues, monkeypatch):
    # Build the selected queue's preview independently, then restore the foreign default.
    with monkeypatch.context() as scoped:
        scoped.setattr("modules.control_plane.job_queues.JOBLIST_PATH", queues)
        plan = build_restart_result_plan({
            "schemaVersion": 1, "itemId": "restart", "outputDirectory": str(tmp_path / "out"),
        })
    assert plan["valid"], plan
    with running_control_plane(tmp_path, joblist_path=queues, odb_merge_runner=publish,
                               odb_merge_command_provider=lambda: "fixture") as runtime:
        response = api_request(runtime, "/api/v1/odb-result-batches", method="POST", payload={
            "schemaVersion": 1, "clientRequestId": "selected-queue-batch",
            "source": {"kind": "restart", "expectedPlan": plan},
            "options": {"includeHistory": True, "compressResult": False, "copyOriginal": False},
        })
        assert response[0] == 202, response
        result = wait(runtime.httpd.context.odb_result_batch_manager, json_response(response)["operationId"])
        assert result["status"] == "succeeded", result
        assert result["completedSteps"] == 1
        assert (tmp_path / "base.odb").read_bytes() == b"base"
        assert (tmp_path / "restart.odb").read_bytes() == b"restart"
