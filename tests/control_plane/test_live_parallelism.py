"""Admission control through the real HTTP routes. Never start a solver."""

from __future__ import annotations

import time
from threading import Event

import pytest

from modules.control_plane import postprocessing
from modules.postprocessor import runner
from tests.control_plane.test_api import (
    api_request,
    json_response,
    running_control_plane,
)
from tests.control_plane.test_postprocess_scan_changes import (
    OPERATIONS,
    paths_for,
    reply,
    sources,
    start,
)
from tests.control_plane.test_postprocessing_api import _settings, _wait


def adjust(runtime, snapshot, limit, **overrides):
    settings = snapshot["parallelism"]
    payload = {"schemaVersion": 1, "attemptId": snapshot["attemptId"],
                   "expectedRevision": settings["revision"], "parallelWorkers": limit}
    return api_request(runtime, f"{OPERATIONS}/{snapshot['operationId']}/parallelism",
                       method="POST", payload={**payload, **overrides})


def test_live_scan_raises_immediately_and_drains_without_killing(tmp_path, monkeypatch):
    paths = sources(tmp_path, 5)
    gates = [Event() for _ in paths]
    reading = [Event() for _ in paths]
    starts = []

    def worker(args, *_):
        path, report = paths_for(args)
        i = paths.index(path)
        starts.append(i)
        reading[i].set()
        assert gates[i].wait(25)
        reply(path, report)

    monkeypatch.setattr(runner, "run_process", worker)
    monkeypatch.setattr(postprocessing, "logical_cpu_count", lambda: 3)
    with running_control_plane(tmp_path, postprocess_settings_provider=_settings) as runtime:
        oid = start(runtime, tmp_path, paths)
        url = f"{OPERATIONS}/{oid}"
        try:
            assert reading[0].wait(10)
            first = json_response(api_request(runtime, url))
            assert first["parallelism"]["waiting"] == 4
            for bad in (True, 0, 4, "2", 1.5):
                assert adjust(runtime, first, bad)[0] == 400
            assert adjust(runtime, first, 2, attemptId="wrong")[0] == 409
            raised = adjust(runtime, first, 3)
            assert raised[0] == 200
            assert reading[1].wait(5) and reading[2].wait(5)
            assert adjust(runtime, first, 2)[0] == 409
            newer = json_response(raised)
            assert newer["parallelism"]["revision"] == 2
            lowered = json_response(adjust(runtime, newer, 1))
            assert lowered["parallelism"]["active"] == 3
            assert lowered["parallelism"]["limit"] == 1
            assert lowered["parallelism"]["waitReason"]
            gates[0].set()
            gates[1].set()
            deadline = time.monotonic() + 10
            while True:
                live = json_response(api_request(runtime, url))["parallelism"]
                if live["active"] == 1:
                    break
                assert time.monotonic() < deadline
                time.sleep(.03)
            assert not reading[3].wait(.3)
            gates[2].set()
            assert reading[3].wait(5) and not reading[4].is_set()
        finally:
            for gate in gates:
                gate.set()
        final = _wait(runtime, oid, timeout=25)
        assert final["status"] == "succeeded" and sorted(starts) == list(range(5))
        state = final["parallelism"]
        assert (state["active"], state["waiting"], state["peakActive"]) == (0, 0, 3)
        assert state["completed"] == 5 and state["stages"][0]["queueWaitMs"] > 0
        assert final["request"]["parallelWorkers"] == 1
        assert adjust(runtime, final, 2)[0] == 409
        cached = _wait(runtime, start(runtime, tmp_path, paths, request="warm"), timeout=25)
        assert cached["parallelism"]["stages"][0]["cacheHits"] == 5
        assert len(starts) == 5


@pytest.mark.parametrize("count", [2, 5])
def test_cancellation_freezes_measurements_and_stops_admission(tmp_path, monkeypatch, count):
    files = sources(tmp_path, count)
    entered, release = Event(), Event()
    starts = []

    def worker(args, *_):
        starts.append(paths_for(args)[0])
        entered.set()
        assert release.wait(15)
        raise runner.ProcessCancelled("stopped")

    monkeypatch.setattr(runner, "run_process", worker)
    with running_control_plane(tmp_path, postprocess_settings_provider=_settings) as runtime:
        oid = start(runtime, tmp_path, files)
        try:
            assert entered.wait(10)
            cancelled = json_response(api_request(runtime, f"{OPERATIONS}/{oid}/cancel", method="POST"))
            assert adjust(runtime, cancelled, 1)[0] == 409
        finally:
            release.set()
        last = _wait(runtime, oid)
        assert last["status"] == "cancelled" and starts == files[:1]
        p = last["parallelism"]
        assert p["waiting"] == p["active"] == 0
        assert p["stages"][0]["cancelled"] == count
        assert json_response(api_request(runtime, f"{OPERATIONS}/{oid}"))["parallelism"] == p


def test_retry_counts_only_previously_incomplete_paths_and_clears_after_success(tmp_path, monkeypatch):
    files = sources(tmp_path, 3)
    calls = []

    def worker(args, *_):
        path, report = paths_for(args)
        error = "not readable" if path == files[1] and path not in calls else ""
        calls.append(path)
        reply(path, report, error)

    monkeypatch.setattr(runner, "run_process", worker)
    with running_control_plane(tmp_path, postprocess_settings_provider=_settings) as runtime:
        first = _wait(runtime, start(runtime, tmp_path, files), timeout=25)["parallelism"]
        assert (first["retriedPaths"], first["completed"], first["failed"]) == (0, 2, 1)
        retry = _wait(runtime, start(runtime, tmp_path, files, "retry"), timeout=25)["parallelism"]
        assert (retry["retriedPaths"], retry["completed"], retry["failed"]) == (1, 3, 0)
        assert retry["stages"][0]["cacheHits"] == 2
        cached = _wait(runtime, start(runtime, tmp_path, files, "warm"), timeout=25)["parallelism"]
        assert cached["retriedPaths"] == 0
        assert cached["stages"][0]["cacheHits"] == 3
        assert calls == [*files, files[1]]
