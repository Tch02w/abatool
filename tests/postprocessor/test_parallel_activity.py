"""Admission and accounting independent of a real Abaqus installation."""

from __future__ import annotations

import time
import weakref

import psutil
import pytest

from modules.postprocessor.parallel_activity import ParallelActivity, dispatch
from modules.postprocessor.runner_parallel import MultiProcessController


def test_finish_drops_sampler_without_losing_metrics_or_restarting():
    activity = ParallelActivity(1, 2)
    process = psutil.Process()
    activity.begin("预扫描", 1)
    activity.track(process)
    sampler = activity._sampler
    reference = weakref.ref(sampler)
    activity.untrack(process)
    activity.finish()
    sampler.join(timeout=5)
    assert not sampler.is_alive()
    del sampler
    assert reference() is None
    final = activity.snapshot()
    assert final["peakProcesses"] == 1
    activity.track(process)
    assert activity._sampler is None
    activity.finish()
    assert activity.snapshot() == final


def test_hard_failure_stops_submissions_and_freezes_phase():
    controller = MultiProcessController()
    controller.activity = activity = ParallelActivity(1, 3)
    activity.begin("预扫描", 3)
    started = []

    def worker(index, key):
        started.append((index, key))
        raise RuntimeError("missing field")

    with pytest.raises(RuntimeError, match="missing field"):
        dispatch(["b", "a", "c"], 1, controller, "test", worker, lambda _, f: f.result())
    activity.finish()
    assert controller.cancel_requested and started == [(1, "b")]
    assert not activity.resize(1, 2)
    state = activity.snapshot()
    assert state["failed"] == 1 and state["completed"] == 0
    assert state["stages"][0]["cancelled"] == 2
    assert state["active"] == state["waiting"] == state["processes"] == 0


def test_stage_samples_and_cache_counters_do_not_leak_into_next_stage():
    controller = MultiProcessController()
    controller.activity = activity = ParallelActivity(1, 2)
    activity.begin("预扫描", 1)
    process = psutil.Process()
    try:
        assert activity.claim("b")
        controller.attach(process)
        deadline = time.monotonic() + 10
        while activity.snapshot()["peakWorkingSetBytes"] is None:
            assert time.monotonic() < deadline
            time.sleep(.02)
        assert activity.snapshot()["processes"] == 1
        controller.detach(process)
        activity.report("b", "succeeded")
        assert activity.resize(1, 2)
        activity.begin("提取与渲染", 1)
        assert activity.claim("b")
        activity.hit("b")
        with activity.timed("renderWorker"):
            time.sleep(.01)
        activity.report("b", "succeeded")
    finally:
        activity.finish()
    metrics = activity.snapshot()
    first, last = metrics["stages"]
    assert metrics["limit"] == 2 and metrics["processes"] == 0
    assert first["peakProcesses"] == 1 and last["peakProcesses"] == 0
    assert first["peakWorkingSetBytes"] == metrics["peakWorkingSetBytes"] > 0
    assert first["readBytes"] == metrics["readBytes"] >= 0
    assert last["peakWorkingSetBytes"] is last["readBytes"] is None
    assert first["cacheHits"] == 0 and last["cacheHits"] == 1
    assert first["taskMs"] == {} and last["taskMs"]["renderWorker"] > 0
    assert activity.snapshot() == metrics
