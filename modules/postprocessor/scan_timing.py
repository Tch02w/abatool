"""Structure scan measurements shared by the worker host and the HTTP snapshots."""

from contextlib import contextmanager, nullcontext

from modules.common.io_timing import measure_io


def elapsed_text(milliseconds: int) -> str:
    """Keep brief steps visible at the snapshot's native resolution."""
    return f"{milliseconds} 毫秒" if milliseconds < 100 else f"{milliseconds / 1000:.2f} 秒"


def scan_timer(controller, *, member=None):
    activity = getattr(controller, "activity", None)
    if not activity:
        return lambda _: nullcontext()

    @contextmanager
    def timed(name):
        # Each worker enters this scope itself. Never attribute unrelated HTTP,
        # queue or worker-log writes to the scan's cache and report files.
        with activity.timed(name, member=member):
            if name == "scanWorker":
                yield
            else:
                with measure_io(activity.timed):
                    yield

    return timed


def scan_detail(stage):
    """Report the current work, including parallel reads and writes in flight."""
    active = stage.get("activeTasks", {})
    if active.get("fileLockWait"):
        return "正在等待结构报告文件锁" if active.get("scanPublish") else "正在等待结构缓存文件锁"
    if active.get("fileSync"):
        return "正在将结构报告写入磁盘" if active.get("scanPublish") else "正在将结构缓存写入磁盘"
    if active.get("sourceRecheck"):
        return "正在复核 ODB 来源"
    if active.get("scanPublish"):
        return "正在核对来源并发布结构报告"
    if active.get("scanLookup"):
        return "正在核对结构缓存"
    if active.get("scanIdentity"):
        return "正在核对 ODB 来源"
    if active.get("scanCacheWrite"):
        saving = active["scanCacheWrite"]
        reading = active.get("scanWorker", 0)
        prefix = f"正在读取 {reading} 项 · " if reading else ""
        return f"{prefix}正在核验或保存缓存 {saving} 项"
    if active.get("scanValidate") and not active.get("scanWorker"):
        return "正在核验读取结果"
    return ""


def scan_summary(stage, unchanged):
    costs = stage["taskMs"]
    parts = [
        f"{label} {elapsed_text(costs[key])}"
        for key, label in (
            ("scanIdentity", "来源核对"),
            ("scanLookup", "缓存查询"),
            ("scanBeforeRead", "读取前复核"),
            ("scanWorker", "Abaqus 读取"),
            ("scanValidate", "结果核验"),
            ("scanCacheWrite", "缓存核验与写入"),
            ("scanPublish", "报告核对与发布"),
        )
        if key in costs
    ]
    suffix = " · 报告内容相同，保留原文件" if unchanged else ""
    return (
        f"结构读取用时 {elapsed_text(stage['elapsedMs'])} · 缓存命中 {stage['cacheHits']}/{stage['total']}"
        f" · 派发前累计等待 {elapsed_text(stage['queueWaitMs'])}"
        f" · 分项累计（可并行） · {' · '.join(parts)}{suffix}"
    )


def scan_io_summary(stage):
    """Nested timings overlap the phase costs and must not be added to them."""
    costs = stage["taskMs"]
    parts = [
        f"{label} {elapsed_text(costs[key])}"
        for key, label in (
            ("sourceRecheck", "ODB 来源复核"),
            ("fileLockWait", "文件锁等待"),
            ("fileSync", "磁盘同步"),
        )
        if key in costs
    ]
    return "结构读取明细（已计入上方耗时） · " + " · ".join(parts) if parts else ""
