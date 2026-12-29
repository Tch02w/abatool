"""Admission and accounting independent of a real Abaqus installation."""

from __future__ import annotations

import threading
import time
import weakref

import psutil
import pytest

from modules.postprocessor.parallel_activity import ParallelActivity, dispatch
from modules.postprocessor.postprocess_execution import _finalize_slot
from modules.postprocessor.process_runner import ProcessCancelled
from modules.postprocessor.runner_parallel import MultiProcessController


@pytest.mark.parametrize("cancel_while_waiting", [True, False])
def test_finalizer_wait_can_cancel_without_releasing_another_models_slot(cancel_while_waiting):
    activity = ParallelActivity(2, 2)
    activity.begin("提取与渲染", 2)
    assert activity.claim("A") and activity.claim("B")
    lock = threading.Lock()
    if cancel_while_waiting:
        lock.acquire()

    def cancel():
        now = activity.snapshot()
        if cancel_while_waiting:
            assert now["waitReason"] == "1 个模型等待整理结果"
            assert now["stages"][-1]["activeTasks"] == {"finalizeWait": 1}
        raise ProcessCancelled("stop")

    with pytest.raises(ProcessCancelled), _finalize_slot(lock, cancel, activity.timed):
        pytest.fail("cancelled task started finalizing")
    assert lock.locked() == cancel_while_waiting
    if cancel_while_waiting:
        lock.release()
    with _finalize_slot(lock, lambda: None, activity.timed):
        assert lock.locked()
    stage = activity.snapshot()["stages"][-1]
    assert not stage["activeTasks"]
    assert ("finalizeWait" in stage["taskMs"]) == cancel_while_waiting


@pytest.mark.parametrize("task,reason", [
    ("gifDrain", "正在完成 GIF 编码"),
    ("renderFinalize", "正在校验并整理图像"),
    ("numericFinalize", "正在整理数据表"),
    ("derive", "正在整理数据表"),
])
def test_live_reason_behind_process_count_and_lower_limit(task, reason):
    activity = ParallelActivity(2, 2)
    activity.begin("提取与渲染", 3)
    assert activity.claim("A") and activity.claim("B")
    with activity.timed(task):
        assert activity.snapshot()["waitReason"] == reason
        assert activity.resize(1, 1)
        assert "已调低上限" in activity.snapshot()["waitReason"]
        assert activity.resize(2, 2)
    assert activity.snapshot()["waitReason"] == "已达并发上限"
    activity.finish()
    assert activity.snapshot()["waitReason"] == ""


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
