from __future__ import annotations

import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from urllib.request import Request, urlopen

import pytest

from modules.common.json_io import save_json_mapping
from modules.control_plane import resources
from modules.submitter import queue_store
from tests.control_plane.test_api import (
    TEST_TOKEN,
    api_request,
    json_response,
    running_control_plane,
)


def test_local_resource_endpoint_returns_real_bounded_metrics(
    tmp_path: Path,
) -> None:
    joblist = tmp_path / "joblist.json"
    with running_control_plane(tmp_path, joblist_path=joblist) as runtime:
        # Publish current states after startup recovery, just as the live queue does.
        save_json_mapping(joblist, {"queue_items": [
            {"job_name": "running-1", "status": "运行中"},
            {"job_name": "waiting-1", "status": "等待运行"},
        ]})
        response = api_request(runtime, "/api/v1/local-resources")

    assert response[0] == 200
    payload = json_response(response)
    assert payload["schemaVersion"] == 1
    assert payload["resourceId"] == "local"
    assert payload["status"] == "online"
    assert payload["logicalCpus"] >= 1
    assert 0 <= payload["busyCpus"] <= payload["logicalCpus"]
    assert 0 <= payload["cpuPercent"] <= 100
    assert 0 <= payload["memoryUsedBytes"] <= payload["memoryTotalBytes"]
    assert 0 <= payload["memoryPercent"] <= 100
    assert payload["activeJobs"] == ["running-1"]
    assert payload["runningJobs"] == 1
    assert payload["waitingJobs"] == 1
    assert payload["totalJobs"] == 2
    assert payload["abaqusCommand"]
    assert isinstance(payload["abaqusRelease"], str)
    assert isinstance(payload["abaqusAvailable"], bool)


def optional_counts(runtime):
    request = Request(runtime.base_url + "/api/v1/local-resources", headers={
        "Authorization": "Bearer " + TEST_TOKEN, "X-Abaqus-Queue-Status": "optional",
    })
    with urlopen(request, timeout=5) as response:
        return json.load(response)


@pytest.mark.parametrize("bad", [
    b'{"queue_items": [',
    b'{"queue_items": [{"job_name": "A"}, {}]}',
    b'{"queue_items": [], "queue_items": []}',
    b'{"candidates": [{}], "queue_items":[]}',
    b'{"queue_items": "wrong"}',
    b'{}',
])
def test_bad_queue_keeps_hardware_but_never_returns_false_counts(tmp_path, bad):
    path = tmp_path / "joblist.json"
    with running_control_plane(tmp_path) as runtime:
        assert optional_counts(runtime)["totalJobs"] == 0
        save_json_mapping(path, {"queue_items": [{"job_name": "A", "status": "运行中"}]})
        saved = path.read_bytes()
        assert optional_counts(runtime)["activeJobs"] == ["A"]
        path.write_bytes(bad)
        result = optional_counts(runtime)
        assert result["queueError"] and result["logicalCpus"] > 0 and result["memoryTotalBytes"] > 0
        assert {"totalJobs", "runningJobs", "waitingJobs", "activeJobs"}.isdisjoint(result)
        legacy = api_request(runtime, "/api/v1/local-resources")
        assert legacy[0] == 500 and json_response(legacy)["error"]["code"] == "JOB_QUEUE_STATE_UNREADABLE"
        assert path.read_bytes() == bad
        path.write_bytes(saved)
        assert optional_counts(runtime)["activeJobs"] == ["A"]
        save_json_mapping(path, {"queue_items": []})
        assert optional_counts(runtime)["totalJobs"] == 0


def test_lost_file_never_clears_a_known_queue_or_allows_an_overwrite(tmp_path):
    path = tmp_path / "joblist.json"
    with running_control_plane(tmp_path) as runtime:
        assert optional_counts(runtime)["totalJobs"] == 0
        assert api_request(runtime, "/api/v1/local-queue-runtime?afterRevision=0")[0] == 200
        save_json_mapping(path, {"queue_items": [{"job_name": "A", "status": "等待前置"}]})
        assert optional_counts(runtime)["waitingJobs"] == 1
        moved = path.rename(tmp_path / "saved.json")
        assert "缺失" in optional_counts(runtime)["queueError"]
        for endpoint in ("job-queues", "local-queue-runtime", "local-queue-runtime?afterRevision=0",
                         "local-queue-command-state"):
            assert api_request(runtime, "/api/v1/" + endpoint)[0] == 500
        from modules.control_plane.contracts import ApiProblem
        with pytest.raises(ApiProblem, match="缺失"):
            runtime.job_queue_service.runtime_transaction(lambda *_: pytest.fail("mutation ran"))
        assert not path.exists()
        moved.rename(path)
        assert optional_counts(runtime)["waitingJobs"] == 1
        assert api_request(runtime, "/api/v1/local-queue-command-state")[0] == 200


def test_counts_cache_checks_bytes_and_is_independent_of_writer_lock(tmp_path, monkeypatch):
    path = tmp_path / "joblist.json"
    with running_control_plane(tmp_path) as runtime:
        save_json_mapping(path, {"queue_items": [{"job_name": "A", "status": "运行中"}]})
        stat = path.stat()
        service = runtime.job_queue_service
        first = service.resource_counts()
        first["activeJobs"].clear()
        with service._lock, monkeypatch.context() as patch:
            patch.setattr(queue_store, "_decode_snapshot", lambda *_: pytest.fail("duplicate decode"))
            assert optional_counts(runtime)["activeJobs"] == ["A"]
        with monkeypatch.context() as patch:
            patch.setattr(queue_store, "_read_bytes", lambda _: (_ for _ in ()).throw(PermissionError("busy")))
            assert "busy" in optional_counts(runtime)["queueError"]
        save_json_mapping(path, {"queue_items": [{"job_name": "B", "status": "运行中"}]})
        os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))
        assert path.stat().st_size == stat.st_size
        assert optional_counts(runtime)["activeJobs"] == ["B"]


def test_hardware_sampler_stays_on_one_thread_and_rechecks_queue_per_request(tmp_path, monkeypatch):
    calls = []
    clock = [100.0]

    def sample(interval):
        calls.append((threading.current_thread(), interval))
        return 25.0 if interval else 50.0

    monkeypatch.setattr(resources, "time", SimpleNamespace(monotonic=lambda: clock[0]))
    monkeypatch.setattr(resources.psutil, "cpu_percent", sample)
    with running_control_plane(tmp_path) as runtime:
        with ThreadPoolExecutor(max_workers=4) as pool:
            rows = list(pool.map(lambda _: optional_counts(runtime), range(4)))
        assert {row["cpuPercent"] for row in rows} == {25.0}
        assert len({row["capturedAt"] for row in rows}) == 1
        save_json_mapping(tmp_path / "joblist.json", {"queue_items": [{"job_name": "B", "status": "运行中"}]})
        assert optional_counts(runtime)["activeJobs"] == ["B"]
        clock[0] += .3
        assert optional_counts(runtime)["cpuPercent"] == 50
        clock[0] += 12
        assert optional_counts(runtime)["cpuPercent"] == 25
        assert [value for _, value in calls] == [.1, None, .1]
        assert len({worker for worker, _ in calls}) == 1
    assert not calls[0][0].is_alive()
