"""Transient display data only. Receipts and manifests still decide completion."""

from dataclasses import dataclass


class AnimationProgress:
    """Count each variable separately, including when two CAE workers share a model."""

    def __init__(self, totals):
        self.totals = dict(totals)
        self.total = sum(totals.values())
        self.counts = {}
        self.done = 0
        self.first = self.last = None

    def record(self, field, count, total, now):
        previous = self.counts.get(field, 0)
        if self.totals.get(field) != total or not previous < count <= total:
            return
        self.counts[field] = count
        self.done += count - previous
        if self.first is None:
            self.first = now
            self.initial = self.done
        self.last = now

    def snapshot(self, now):
        progress = dict(framesDone=self.done, framesTotal=self.total)
        if self.first is None or self.done == self.total or now - self.last > 5:
            return progress
        span = self.last - self.first
        count = self.done - self.initial
        if count >= 10 and span >= 2:
            # This estimates only outstanding animation images, never encoding,
            # stills, publication, or other members in the queue.
            progress["remainingMs"] = round(1000 * span * (self.total - self.done) / count)
        return progress


@dataclass
class ActiveMember:
    started: float
    task: str = ""
    frames: AnimationProgress | None = None

    def snapshot(self, key, now):
        row = dict(path=str(key), task=self.task, elapsedMs=round(1000 * (now - self.started)))
        if self.task == "renderWorker" and self.frames:
            row.update(self.frames.snapshot(now))
        return row
