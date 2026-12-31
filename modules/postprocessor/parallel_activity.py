"""Per-operation admission limits and measurements. No worker or GUI imports."""

from __future__ import annotations

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from threading import Event, Lock, Thread
from time import monotonic

import psutil

from .member_progress import ActiveMember, AnimationProgress
from .process_runner import ProcessCancelled
from .scan_timing import elapsed_text


def _sample_size(size):
    for suffix, unit in (("GiB", 1 << 30), ("MiB", 1 << 20), ("KiB", 1 << 10)):
        if size >= unit:
            return f"{size / unit:.2f} {suffix}"
    return f"{size} B"


def run_timing_lines(snapshot):
    """Keep elapsed time separate from work that can overlap across models."""
    phases = Counter()
    tasks = Counter()
    for stage in snapshot["stages"]:
        phases[stage["phase"]] += stage["elapsedMs"]
        tasks.update(stage["taskMs"])
    if not phases:
        return
    parts = [f"后处理用时 {elapsed_text(snapshot['elapsedMs'])}"]
    parts.extend(f"{name} {elapsed_text(ms)}" for name, ms in phases.items())
    yield " · ".join(parts)
    # Use whole-operation counters. Peaks across stages are not additive,
    # and the same CAE process can span several stages.
    usage = []
    if (rss := snapshot.get("peakWorkingSetBytes")) is not None:
        usage.append(f"峰值工作集 {_sample_size(rss)}")
    if (reads := snapshot.get("readBytes")) is not None:
        usage.append(f"累计读取 {_sample_size(reads)}（含系统缓存）")
    if usage:
        yield "进程采样 · " + " · ".join(usage)
    prescan = [
        f"{label} {elapsed_text(tasks[key])}"
        for key, label in (
            ("prescanLookup", "核对预扫缓存"), ("prescanData", "读取数据与时间轴"),
            ("prescanFields", "读取场值与时间轴"), ("prescanStore", "保存预扫缓存"),
            ("legendPublish", "写入分组色标"),
        )
        if key in tasks
    ]
    if prescan:
        yield "预扫描分项累计（可并行） · " + " · ".join(prescan)
    work = [
        f"{label} {elapsed_text(tasks[key])}"
        for key, label in (
            ("numericWait", "等待数据锁"), ("numericLookup", "核对已有数据"),
            ("numericWorker", "提取数值"), ("derive", "计算工程表"),
            ("numericFinalize", "整理数据"), ("numericPublish", "发布数值"),
            ("numericStore", "保存数值缓存"), ("groupPublish", "发布成员记录"),
            ("renderLookup", "核对已有图像"),
            ("renderWorker", "CAE 绘图"), ("gifDrain", "等待 GIF 编码"),
            ("renderFinalize", "整理图像"), ("finalizeWait", "等待整理"),
        )
        if tasks[key] > 0
    ]
    if work:
        yield "各模型累计用时（并行时段有重叠） · " + " · ".join(work)
    # These are nested costs. Structure scanning reports its own file I/O.
    for phase in ("预扫描", "提取与渲染"):
        io = Counter()
        for stage in snapshot["stages"]:
            if stage["phase"] == phase:
                io.update(stage["taskMs"])
        details = [
            f"{label} {elapsed_text(io[key])}"
            for key, label in (("fileLockWait", "文件锁等待"), ("fileSync", "JSON 磁盘同步"))
            if key in io
        ]
        if details:
            yield f"{phase}文件明细（已计入阶段耗时） · " + " · ".join(details)


class ParallelActivity:
    """The request remains immutable. A separate revision protects live edits."""

    def __init__(self, limit: int, maximum: int, retried_paths: int = 0):
        self.maximum = maximum
        self._retried_paths = retried_paths
        self._limit = limit
        self._revision = 1
        self._lock = Lock()
        self.wake = Event()
        self._start = self._phase_start = monotonic()
        self._end = None
        self._history = []
        self._phase = ""
        self._peak = 0
        self._results = {}
        self._members = {}
        self._roots = set()
        self._stop = Event()
        self._sampler = None
        self._reads = {}
        self._rss = None
        self._peak_processes = 0

    @property
    def limit(self):
        with self._lock:
            return self._limit

    def resize(self, expected_revision: int, limit: int) -> bool:
        with self._lock:
            if self._end is not None or not 1 <= limit <= self.maximum or self._revision != expected_revision:
                return False
            if limit != self._limit:
                self._limit = limit
                self._revision += 1
                self.wake.set()
            return True

    def begin(self, phase, total):
        with self._lock:
            now = monotonic()
            if self._phase:
                self._history.append(self._summary(now))
            self._phase, self._phase_start, self._total = phase, now, total
            self._results = {}
            self._members.clear()
            self._queue_wait = 0.0
            self._phase_peak = 0
            self._process_peak = len(self._roots)
            self._phase_rss = None
            self._phase_reads = {}
            self._active = 0
            self._timings = Counter()
            self._inflight = Counter()
            self._cache_hits = set()

    def claim(self, key):
        with self._lock:
            if self._active >= self._limit or self._end is not None:
                return False
            self._active += 1
            self._phase_peak = max(self._phase_peak, self._active)
            self._peak = max(self._peak, self._active)
            self._results[key] = "active"
            now = monotonic()
            self._queue_wait += now - self._phase_start
            if isinstance(key, Path):
                self._members[key] = ActiveMember(now)
            return True

    def report(self, key, status):
        with self._lock:
            if not self._phase or self._end is not None:
                return
            if self._results.get(key) == "active":
                self._active -= 1
                self._members.pop(key, None)
            self._results[key] = status
            if status == "cached":
                self._cache_hits.add(key)
            elif status in ("failed", "cancelled"):
                self._cache_hits.discard(key)

    def hit(self, key):
        with self._lock:
            self._cache_hits.add(key)

    def frame_reporter(self, key, totals):
        """Bind both lanes to this draw only. Ignore late events from an older draw."""
        if not totals:
            return None
        frames = AnimationProgress(totals)
        with self._lock:
            row = self._members.get(key)
            if row is None:
                return None
            row.frames = frames

        def report(field, count, total):
            with self._lock:
                if self._members.get(key) is row and row.frames is frames and row.task == "renderWorker":
                    frames.record(field, count, total, monotonic())

        return report

    @contextmanager
    def timed(self, name, *, member=None):
        with self._lock:
            row = self._members.get(member)
            if row:
                previous, row.task = row.task, name
            inflight = self._inflight
            inflight[name] += 1
        start = monotonic()
        try:
            yield
        finally:
            with self._lock:
                if row:
                    row.task = previous
                    if name == "renderWorker":
                        row.frames = None
                inflight[name] -= 1
                if self._inflight is inflight and self._end is None:
                    self._timings[name] += monotonic() - start

    def track(self, process):
        with self._lock:
            if self._end is not None:
                return
            self._roots.add(process.pid)
            size = len(self._roots)
            self._peak_processes = max(self._peak_processes, size)
            if self._phase:
                self._process_peak = max(self._process_peak, size)
            if self._sampler is None:
                self._sampler = Thread(target=self._sample, daemon=True, name="odb-process-samples")
                self._sampler.start()

    def untrack(self, process):
        with self._lock:
            self._roots.discard(process.pid)

    def _sample(self):
        # Do not walk the process tree while holding a scheduling or HTTP lock.
        while not self._stop.is_set():
            with self._lock:
                roots = tuple(self._roots)
                phase_start = self._phase_start
            samples = {}
            for pid in roots:
                try:
                    root = psutil.Process(pid)
                    children = [root, *root.children(recursive=True)]
                except (psutil.Error, OSError):
                    continue
                for child in children:
                    try:
                        with child.oneshot():
                            samples[child.pid, child.create_time()] = (
                                child.io_counters().read_bytes, child.memory_info().rss,
                            )
                    except (psutil.Error, OSError, AttributeError):
                        continue
            if samples:
                with self._lock:
                    if self._end is not None:
                        return
                    current = self._phase and self._phase_start == phase_start
                    rss = sum(memory for _, memory in samples.values())
                    for key, (size, _) in samples.items():
                        # An ODB can keep its CAE process into the next stage.
                        # IO counters cover the process lifetime, not one stage.
                        previous = self._reads.get(key, 0)
                        self._reads[key] = max(size, previous)
                        if current:
                            delta = max(0, size - previous)
                            self._phase_reads[key] = self._phase_reads.get(key, 0) + delta
                    self._rss = max(self._rss or 0, rss)
                    if current:
                        self._phase_rss = max(self._phase_rss or 0, rss)
            self._stop.wait(1)

    def finish(self):
        with self._lock:
            if self._end is not None:
                return
            self._end = monotonic()
            self._members.clear()
            self._stop.set()
            self.wake.set()
            # A retained Thread pins a Windows handle even after it exits. The
            # sampler checks _end under this lock, so never join it here.
            self._sampler = None

    def _summary(self, now):
        counts = Counter(self._results.values())
        ok, failed = counts["cached"] + counts["succeeded"], counts["failed"]
        active = self._active if self._end is None else 0
        waiting = self._total - len(self._results) if self._end is None else 0
        return dict(phase=self._phase, total=self._total, completed=ok, failed=failed,
                    cancelled=self._total - ok - failed - active - waiting,
                    active=active, waiting=waiting, cacheHits=len(self._cache_hits),
                    elapsedMs=round(1000 * (now - self._phase_start)), peakActive=self._phase_peak,
                    peakProcesses=self._process_peak, peakWorkingSetBytes=self._phase_rss,
                    readBytes=sum(self._phase_reads.values()) if self._phase_reads else None,
                    queueWaitMs=round(1000 * self._queue_wait),
                    activeTasks=dict(+self._inflight) if self._end is None else {},
                    taskMs={k: round(v * 1000) for k, v in self._timings.items()})

    def snapshot(self):
        with self._lock:
            now = self._end or monotonic()
            stages = [*self._history, self._summary(now)] if self._phase else []
            last = stages[-1] if stages else {}
            active, waiting = last.get("active", 0), last.get("waiting", 0)
            tasks = last.get("activeTasks", {})
            reason = ""
            if max(active, len(self._roots)) > self._limit:
                reason = "已调低上限，等待在途任务自然结束"
            elif self._phase != "结构读取" and tasks.get("fileLockWait"):
                reason = f"{tasks['fileLockWait']} 个模型等待文件锁"
            elif self._phase != "结构读取" and tasks.get("fileSync"):
                reason = "正在写入预扫描文件" if self._phase == "预扫描" else "正在写入结果文件"
            elif tasks.get("legendPublish"):
                reason = "正在写入分组色标"
            elif tasks.get("prescanStore"):
                reason = "正在保存预扫缓存"
            elif tasks.get("prescanFields"):
                reason = "正在读取场值与时间轴"
            elif tasks.get("prescanData"):
                reason = "正在读取数据与时间轴"
            elif tasks.get("prescanLookup"):
                reason = "正在核对预扫缓存"
            elif tasks.get("finalizeWait"):
                reason = f"{tasks['finalizeWait']} 个模型等待整理结果"
            elif tasks.get("gifDrain"):
                reason = "正在完成 GIF 编码"
            elif tasks.get("renderFinalize", 0) > 1:
                reason = f"{tasks['renderFinalize']} 个模型正在并行整理图像"
            elif tasks.get("renderFinalize"):
                reason = "正在校验并整理图像"
            elif tasks.get("numericFinalize") or tasks.get("derive"):
                reason = "正在整理数据表"
            elif tasks.get("numericWait"):
                reason = f"{tasks['numericWait']} 个模型等待数据锁"
            elif tasks.get("numericLookup"):
                reason = "正在核对已有数据"
            elif tasks.get("numericPublish"):
                reason = "正在校验并发布数值"
            elif tasks.get("numericStore"):
                reason = "正在保存数值缓存"
            elif tasks.get("groupPublish"):
                reason = "正在发布成员记录"
            elif waiting and active >= self._limit:
                reason = "已达并发上限"
            elif waiting:
                reason = "正在核对输入或准备派发"
            elif self._end is None and active and active > len(self._roots):
                reason = "含缓存核对、启动或文件整理"
            result = dict(revision=self._revision, limit=self._limit, maximum=self.maximum,
                        phase=self._phase or "等待调度", active=active, waiting=waiting,
                        processes=len(self._roots), waitReason=reason, peakActive=self._peak,
                        peakProcesses=self._peak_processes, retriedPaths=self._retried_paths,
                        completed=last.get("completed", 0), failed=last.get("failed", 0),
                        elapsedMs=round((now - self._start) * 1000),
                        readBytes=sum(self._reads.values()) if self._reads else None,
                        peakWorkingSetBytes=self._rss, stages=stages)
            if self._members:
                result["activeMembers"] = [row.snapshot(key, now) for key, row in self._members.items()]
            return result


def dispatch(items, workers, controller, name, work, receive, *, on_start=None, on_poll=None):
    """Recheck admission on completion, live resize or an optional idle deadline."""
    activity = getattr(controller, "activity", None)
    capacity = min(len(items), activity.maximum if activity else workers)
    if not capacity:
        return
    wake = activity.wake if activity else Event()
    pending = {}
    index = 0
    with ThreadPoolExecutor(max_workers=capacity, thread_name_prefix=name) as pool:
        try:
            while True:
                wake.clear()
                timeout = on_poll() if on_poll else None
                while index < len(items) and len(pending) < capacity:
                    if (controller and controller.cancel_requested) or any(f.done() for f in pending):
                        break
                    key = items[index]
                    if activity and not activity.claim(key):
                        break
                    index += 1
                    if on_start:
                        on_start(key)
                    future = pool.submit(work, index, key)
                    pending[future] = key
                    future.add_done_callback(lambda _: wake.set())
                if not pending:
                    break
                ready = [future for future in pending if future.done()]
                if not ready:
                    wake.wait(timeout)
                    continue
                for future in ready:
                    key = pending.pop(future)
                    error = future.exception()
                    if activity:
                        activity.report(key, "cancelled" if isinstance(error, ProcessCancelled)
                                        else "failed" if error else "succeeded")
                    if receive(key, future) is False:
                        index = len(items)
        except Exception:
            for future in pending:
                future.cancel()
            if controller:
                controller.cancel()
            raise
