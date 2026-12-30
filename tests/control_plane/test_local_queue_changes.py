"""Bounded, restart-safe polling of the native job queue."""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from urllib.request import Request, urlopen

import pytest

from modules.control_plane import job_queue_commands, job_queues
from modules.submitter.queue_store import load_joblist_snapshot, save_joblist_state
from tests.control_plane.test_api import (
    TEST_TOKEN,
    api_request,
    json_response,
    running_control_plane,
)
from tests.control_plane.test_local_queue_runtime_api import queue_item

URL = "/api/v1/local-queue-runtime"


def poll(runtime, revision="0"):
    response = api_request(runtime, URL + "?afterRevision=" + revision)
    assert response[0] == 200, response[2]
    return json_response(response)


def test_idle_one_row_and_missing_baseline(tmp_path, monkeypatch):
    path = tmp_path / "joblist.json"
    a, b, c = [queue_item(tmp_path, name) for name in ("a", "b", "c")]
    save_joblist_state([a], [b, c], path)
    with running_control_plane(tmp_path) as runtime:
        first = poll(runtime)
        assert first["queue"]["queueCount"] == 2 and "baseRevision" not in first
        initial = first["revision"]
        with monkeypatch.context() as local:
            local.setattr(job_queue_commands, "project_job_queues", lambda *_: pytest.fail("idle projection"))
            assert poll(runtime, initial) == {"schemaVersion": 1, "revision": initial, "unchanged": True}
        original = path.stat()
        # Startup recovery initializes schedulerState. Keep unrelated persisted fields unchanged.
        b, c = load_joblist_snapshot(path).queue_items
        a.selected = True
        save_joblist_state([a], [b, c], path)
        os.utime(path, ns=(original.st_atime_ns, original.st_mtime_ns))
        delta = poll(runtime, initial)
        assert delta["baseRevision"] == initial and delta["revision"] != initial
        assert delta["queue"]["queueItems"] == []
        assert [i["itemId"] for i in delta["queue"]["candidates"]] == [a.item_id]
        assert "candidateOrder" not in delta and "queueOrder" not in delta
        assert "operations" not in delta and "operations" in json_response(api_request(runtime, URL))
        assert poll(runtime, delta["revision"])["unchanged"]
        restart = poll(runtime, initial)
        assert restart["revision"] == delta["revision"] and "baseRevision" not in restart
        assert len(restart["queue"]["queueItems"]) == 2
    with running_control_plane(tmp_path) as runtime:
        new = poll(runtime, delta["revision"])
        assert new["revision"] != delta["revision"] and "baseRevision" not in new
        assert new["queue"]["candidates"][0]["selected"]


def test_add_delete_reorder_and_runtime_only_changes(tmp_path):
    path = tmp_path / "joblist.json"
    a, b, c, d = [queue_item(tmp_path, name) for name in ("a", "b", "c", "d")]
    save_joblist_state([a], [b, c], path)
    with running_control_plane(tmp_path) as runtime:
        first = poll(runtime)
        b, c = load_joblist_snapshot(path).queue_items
        save_joblist_state([], [d, c, b], path)
        delta = poll(runtime, first["revision"])
        assert delta["candidateOrder"] == [] and delta["queueOrder"] == [d.item_id, c.item_id, b.item_id]
        assert [row["itemId"] for row in delta["queue"]["queueItems"]] == [d.item_id]
        save_joblist_state([], [c, b], path)
        deleted = poll(runtime, delta["revision"])
        assert deleted["queueOrder"] == [c.item_id, b.item_id] and deleted["queue"]["queueItems"] == []
        manager = runtime.httpd.context.local_queue_runtime
        with manager._lock:
            manager._scheduler_error = "notice"
        notice = poll(runtime, deleted["revision"])
        assert notice["schedulerMessage"] == "notice" and notice["queue"]["queueItems"] == []
        with manager.queue_service._external_scan_lock:
            scan = poll(runtime, notice["revision"])
            assert scan["queue"]["externalScanActive"]
        assert not poll(runtime, scan["revision"])["queue"]["externalScanActive"]


def test_corrupt_file_and_invalid_cursor_cannot_appear_idle(tmp_path):
    path = tmp_path / "joblist.json"
    with running_control_plane(tmp_path) as runtime:
        initial = poll(runtime)
        path.write_text("not json", encoding="utf-8")
        assert api_request(runtime, URL + "?afterRevision=" + initial["revision"])[0] == 500
        path.write_text(json.dumps({"queue_items": []}), encoding="utf-8")
        assert poll(runtime)["queue"]["queueItems"] == []
        for query in ("afterRevision=", "afterRevision=0&afterRevision=0", "afterRevision=-1", "x=2"):
            assert api_request(runtime, URL + "?" + query)[0] == 400


def test_busy_read_does_not_advance_cursor_and_memory_still_expires(tmp_path, monkeypatch):
    path = tmp_path / "joblist.json"
    with running_control_plane(tmp_path) as runtime:
        item = queue_item(tmp_path, "tracked")
        item.memory_observation_status = "observed"
        item.memory_observed_at = 500
        save_joblist_state([], [item], path)
        clock = SimpleNamespace(time=lambda: 505)
        monkeypatch.setattr(job_queues, "time", clock)
        first = poll(runtime)
        assert first["queue"]["queueItems"][0]["memoryObservationStatus"] == "observed"
        clock.time = lambda: 511
        request = Request(runtime.base_url + URL + "?afterRevision=" + first["revision"],
                          headers={"Authorization": f"Bearer {TEST_TOKEN}", "Prefer": "wait=0"})
        with runtime.httpd.context.job_queue_service._lock, urlopen(request, timeout=5) as response:
            assert json.load(response) == {"schemaVersion": 1, "refreshPending": True}
        delta = poll(runtime, first["revision"])
        assert delta["baseRevision"] == first["revision"]
        assert delta["queue"]["queueItems"][0]["memoryObservationStatus"] == "stale"


def test_two_clients_can_share_a_cursor_without_losing_updates(tmp_path):
    path = tmp_path / "joblist.json"
    with running_control_plane(tmp_path) as runtime:
        first = poll(runtime)
        save_joblist_state([queue_item(tmp_path, "first")], [], path)
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda _: poll(runtime, first["revision"]), range(2)))
        assert len({body["revision"] for body in responses}) == 1
        assert sum("baseRevision" in body for body in responses) == 1
        assert all(body["queue"]["candidates"][0]["jobName"] == "first" for body in responses)


def test_rss_transitions_keep_baselines_and_never_reproject_unchanged_file(tmp_path, monkeypatch):
    clock = SimpleNamespace(time=lambda: 500)
    monkeypatch.setattr(job_queues, "time", clock)
    with running_control_plane(tmp_path) as runtime:
        candidate, current, future = [queue_item(tmp_path, label) for label in ("pick", "live", "future")]
        for row, stamp in ((candidate, 500), (current, 499), (future, 501)):
            row.memory_observation_status = "observed"
            row.memory_observed_at = stamp
        save_joblist_state([candidate], [current, future], tmp_path / "joblist.json")
        service = runtime.job_queue_service
        original = service.poll_snapshot(wait=True)
        previous = poll(runtime)["revision"]
        monkeypatch.setattr(job_queue_commands, "project_job_queues", lambda *_: pytest.fail("reprojection"))
        assert poll(runtime, previous)["unchanged"]
        for now, selected, formal in [
            (501, [], [("future", "observed")]),
            (509, [], []),
            (510, [], [("live", "stale")]),
            (511, [("pick", "stale")], []),
            (512, [], [("future", "stale")]),
            (500, [("pick", "observed")], [("live", "observed")]),
        ]:
            clock.time = lambda: now
            result = poll(runtime, previous)
            if selected or formal:
                assert result["baseRevision"] == previous
                for key, expected in (("candidates", selected), ("queueItems", formal)):
                    assert [(r["jobName"], r["memoryObservationStatus"]) for r in result["queue"][key]] == expected
            else:
                assert result["unchanged"]
            previous = result["revision"]
        assert original["queueItems"][1]["memoryObservationStatus"] == "stale"
        assert original["candidates"][0]["memoryObservationStatus"] == "observed"
