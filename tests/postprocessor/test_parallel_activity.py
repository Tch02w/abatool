"""Admission and accounting independent of a real Abaqus installation."""

from __future__ import annotations

import threading
import time
import weakref

import psutil
import pytest

from modules.postprocessor.parallel_activity import (
    ParallelActivity,
    dispatch,
    run_timing_lines,
)
from modules.postprocessor.postprocess_execution import _finalize_slot
from modules.postprocessor.process_runner import ProcessCancelled
from modules.postprocessor.runner_parallel import MultiProcessController
from modules.postprocessor.scan_timing import scan_summary


def test_process_crossing_stage_boundary_counts_only_new_io(monkeypatch):
    from contextlib import nullcontext
    from types import SimpleNamespace

    activity = ParallelActivity(1, 2)
    process = SimpleNamespace(
        pid=101, create_time=lambda: 17, children=lambda **kw: [], oneshot=nullcontext,
        io_counters=lambda: SimpleNamespace(read_bytes=read_bytes),
        memory_info=lambda: SimpleNamespace(rss=800),
    )
    monkeypatch.setattr(psutil, "Process", lambda pid: process)
    # Drive the real sampler synchronously, one observation at a time.
    activity._sampler = object()
    monkeypatch.setattr(activity._stop, "wait", lambda seconds: activity._stop.set())
    activity.begin("预扫描", 1)
    activity.track(process)
    read_bytes = 300
    activity._sample()
    activity.begin("提取与渲染", 1)
    for read_bytes in (350, 350, 500):
        activity._stop.clear()
        activity._sample()
    activity.untrack(process)
    activity.finish()
    summary = activity.snapshot()
    assert [stage["peakProcesses"] for stage in summary["stages"]] == [1, 1]
    assert [stage["readBytes"] for stage in summary["stages"]] == [300, 200]
    assert summary["readBytes"] == 500 and summary["peakProcesses"] == 1
    assert "进程采样 · 峰值工作集 800 B · 累计读取 500 B（含系统缓存）" in list(run_timing_lines(summary))


@pytest.mark.parametrize("inputs, expected", [
    ({"peakWorkingSetBytes": 3 << 29, "readBytes": 40 << 20},
     "进程采样 · 峰值工作集 1.50 GiB · 累计读取 40.00 MiB（含系统缓存）"),
    ({"peakWorkingSetBytes": 8192, "readBytes": None}, "进程采样 · 峰值工作集 8.00 KiB"),
    ({"peakWorkingSetBytes": None, "readBytes": 0}, "进程采样 · 累计读取 0 B（含系统缓存）"),
    ({"peakWorkingSetBytes": None, "readBytes": None}, None),
])
def test_resource_line_uses_operation_totals_only_when_sampled(inputs, expected):
    stage = {"phase": "预扫描", "elapsedMs": 1000, "taskMs": {}, "peakWorkingSetBytes": 500, "readBytes": 100}
    lines = list(run_timing_lines({"elapsedMs": 2000, "stages": [stage, stage], **inputs}))
    assert lines[1:] == ([expected] if expected else [])


def test_short_steps_keep_millisecond_precision_in_structure_and_batch_logs():
    scan = dict(elapsedMs=99, cacheHits=1, total=2, queueWaitMs=0,
                taskMs={"scanLookup": 2, "scanPublish": 100})
    line = scan_summary(scan, unchanged=True)
    assert "结构读取用时 99 毫秒 · 缓存命中 1/2 · 派发前累计等待 0 毫秒" in line
    assert "缓存查询 2 毫秒 · 报告核对与发布 0.10 秒 · 报告内容相同" in line
    stage = dict(phase="提取与渲染", elapsedMs=43, taskMs={"renderLookup": 1, "finalizeWait": 15})
    elapsed, work = run_timing_lines(dict(elapsedMs=86, stages=[stage, stage]))
    assert elapsed == "后处理用时 86 毫秒 · 提取与渲染 86 毫秒"
    assert work.endswith("核对已有图像 2 毫秒 · 等待整理 30 毫秒")


def test_elapsed_and_overlapping_model_work_are_reported_separately():
    sample = dict(elapsedMs=7500, stages=[
        dict(phase="结构读取", elapsedMs=1000, taskMs={"scanWorker": 1600}),
        dict(phase="预扫描", elapsedMs=500, taskMs={}),
        dict(phase="提取与渲染", elapsedMs=4000, taskMs={"renderWorker": 7300, "finalizeWait": 120}),
        dict(phase="预扫描", elapsedMs=200, taskMs={}),
        dict(phase="提取与渲染", elapsedMs=1700, taskMs={"renderWorker": 2000, "gifDrain": 260}),
    ])
    elapsed, work = run_timing_lines(sample)
    assert elapsed == "后处理用时 7.50 秒 · 结构读取 1.00 秒 · 预扫描 0.70 秒 · 提取与渲染 5.70 秒"
    assert "CAE 绘图 9.30 秒" in work and "等待整理 0.12 秒" in work and "等待 GIF 编码 0.26 秒" in work
    assert "整理图像" not in work
    assert list(run_timing_lines({"stages": []})) == []
    only_cached = dict(elapsedMs=25, stages=[dict(phase="提取与渲染", elapsedMs=23, taskMs={})])
    assert len(list(run_timing_lines(only_cached))) == 1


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
    ("numericWait", "1 个模型等待数据锁"),
    ("numericLookup", "正在核对已有数据"),
    ("numericPublish", "正在校验并发布数值"),
    ("numericStore", "正在保存数值缓存"),
    ("groupPublish", "正在发布成员记录"),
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
