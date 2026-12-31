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


def test_animation_counts_follow_actual_redraw_and_exclude_absent_frames():
    from modules.postprocessor.render_integrity import animation_frame_totals

    config = dict(pile_display_set="PILE", soil_set="SOIL", reinforcement_mode="none",
                  selected_sequence_indices=[9], output_selection={
                      "staticFields": ["SOIL_S33_XZ"],
                      "animationFields": ["PILE_U_MAG", "SOIL_PEEQ_XZ", "SOIL_PEMAG_XZ"],
                  }, unavailable_fields={
                      "SOIL_PEEQ_XZ": {"missing": [0, 1], "other": [1, 5]},
                      "SOIL_PEMAG_XZ": {"missing": list(range(10))},
                  })
    assert animation_frame_totals(config, 10) == {"PILE_U_MAG": 10, "SOIL_PEEQ_XZ": 7}
    config["output_selection"]["animationFields"] = []
    assert animation_frame_totals(config, 10) == {}


def test_member_snapshot_tracks_each_draw_and_ignores_stale_notifications(monkeypatch, tmp_path):
    clock = [200.0]
    monkeypatch.setattr("modules.postprocessor.parallel_activity.monotonic", lambda: clock[0])
    a = ParallelActivity(2, 2)
    first, other = tmp_path / "a" / "x.odb", tmp_path / "b" / "x.odb"
    a.begin("预扫描", 2)
    assert a.claim(first)
    clock[0] += 10
    a.report(first, "succeeded")
    assert "activeMembers" not in a.snapshot()
    a.begin("提取与渲染", 2)
    assert a.claim(first) and a.claim(other)
    report = a.frame_reporter(first, {"A": 12, "B": 9})
    with a.timed("numericWorker", member=other), a.timed("renderWorker", member=first):
        report("A", 1, 12)
        clock[0] += 1
        report("A", 8, 12)
        report("B", 3, 9)
        assert "remainingMs" not in a.snapshot()["activeMembers"][0]
        clock[0] += 1
        report("B", 4, 9)
        report("A", 8, 12)
        report("A", 2, 12)
        report("A", 12, 13)
        report("C", 12, 12)
        drawing, numeric = a.snapshot()["activeMembers"]
        assert drawing == dict(path=str(first), task="renderWorker", elapsedMs=2000,
                               framesDone=12, framesTotal=21, remainingMs=1636)
        assert numeric == dict(path=str(other), task="numericWorker", elapsedMs=2000)
        clock[0] += 6
        assert "remainingMs" not in a.snapshot()["activeMembers"][0]
        report("A", 12, 12)
        report("B", 9, 9)
        done = a.snapshot()["activeMembers"][0]
        assert done["framesDone"] == 21 and "remainingMs" not in done
        assert a.snapshot()["completed"] == 0
    with a.timed("renderFinalize", member=first):
        assert "framesTotal" not in a.snapshot()["activeMembers"][0]
    new = a.frame_reporter(first, {"A": 12})
    with a.timed("renderWorker", member=first):
        report("A", 10, 12)
        new("A", 1, 12)
        assert a.snapshot()["activeMembers"][0]["framesDone"] == 1
    a.report(first, "failed")
    assert len(a.snapshot()["activeMembers"]) == 1
    a.finish()
    assert "activeMembers" not in a.snapshot()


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
    ("fileSync", "正在写入结果文件"),
    ("fileLockWait", "1 个模型等待文件锁"),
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


def test_prescan_member_progress_tracks_nested_writes_and_restores_after_failure(tmp_path):
    activity = ParallelActivity(1, 2)
    activity.begin("预扫描", 1)
    model = tmp_path / "one.odb"
    assert activity.claim(model)
    for task, expected in [
        ("prescanLookup", "正在核对预扫缓存"),
        ("prescanFields", "正在读取场值与时间轴"),
        ("prescanData", "正在读取数据与时间轴"),
        ("prescanStore", "正在保存预扫缓存"),
    ]:
        with activity.timed(task, member=model):
            assert activity.snapshot()["waitReason"] == expected
            with pytest.raises(OSError, match="sync failed"), activity.timed("fileSync", member=model):
                current = activity.snapshot()
                assert current["waitReason"] == "正在写入预扫描文件"
                assert current["activeMembers"][0]["task"] == "fileSync"
                raise OSError("sync failed")
            assert activity.snapshot()["activeMembers"][0]["task"] == task
    activity.report(model, "succeeded")
    with activity.timed("legendPublish"):
        assert activity.snapshot()["waitReason"] == "正在写入分组色标"
    activity.finish()
    assert activity.snapshot()["stages"][0]["activeTasks"] == {}


def test_prescan_breakdown_keeps_overlapping_io_in_its_own_phase():
    sample = dict(elapsedMs=500, stages=[
        dict(phase="结构读取", elapsedMs=100, taskMs={"fileSync": 99}),
        dict(phase="预扫描", elapsedMs=140, taskMs={"prescanFields": 120, "prescanLookup": 0,
             "prescanStore": 22, "fileSync": 20, "fileLockWait": 1}),
        dict(phase="提取与渲染", elapsedMs=160, taskMs={"groupPublish": 33, "fileSync": 26}),
        dict(phase="预扫描", elapsedMs=100, taskMs={"prescanData": 43, "legendPublish": 15, "fileSync": 11}),
    ])
    elapsed, parts, work, scan_io, output_io = list(run_timing_lines(sample))
    assert "后处理用时 0.50 秒" in elapsed and "预扫描 0.24 秒" in elapsed
    assert "读取场值与时间轴 0.12 秒" in parts and "读取数据与时间轴 43 毫秒" in parts
    assert "保存预扫缓存 22 毫秒" in parts and "写入分组色标 15 毫秒" in parts
    assert "发布成员记录 33 毫秒" in work and "文件锁" not in work
    assert "预扫描文件明细" in scan_io and "文件锁等待 1 毫秒" in scan_io and "磁盘同步 31 毫秒" in scan_io
    assert "提取与渲染文件明细" in output_io and "磁盘同步 26 毫秒" in output_io and "文件锁" not in output_io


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
