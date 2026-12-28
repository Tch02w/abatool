"""GIF timing for first export and lossless speed changes of our own verified files."""

from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from .render_integrity import FIELD_SETS, check_gif


@dataclass(frozen=True)
class Playback:
    count: int
    fps: int
    duration: float | None

    def __post_init__(self):
        if type(self.count) is not int or self.count <= 0:
            raise ValueError("GIF 缺少源帧")
        if self.duration is None:
            if not 1 <= self.fps <= 100:
                raise ValueError("GIF 帧率必须在 1 到 100 帧/秒之间")
        elif not math.isfinite(self.duration) or self.duration <= 0:
            raise ValueError("GIF 单轮时长必须是有限正数")
        if not self.count <= self.ticks <= 65535 * self.count:
            raise ValueError(
                f"{self.count} 个源帧的 GIF 单轮时长需在 {self.count / 100:.2f} 至 {65535 * self.count / 100:.2f} 秒之间"
            )

    @property
    def ticks(self):
        if self.duration is None:
            return (200 * self.count + self.fps) // (2 * self.fps)
        return int(
            (Decimal(str(self.duration)) * 100).to_integral_value(
                rounding=ROUND_HALF_UP
            )
        )

    def delays(self):
        # Round cumulative boundaries. Rounding each individual delay drifts.
        total = self.ticks
        start = 0
        for i in range(1, self.count + 1):
            if self.duration is None:
                end = (200 * i + self.fps) // (2 * self.fps)
            else:
                end = (i * total + self.count // 2) // self.count
            yield 10 * (end - start)
            start = end

    def summary(self):
        return {
            "source_frames": self.count,
            "seconds": self.ticks / 100,
            "average_fps": self.count * 100 / self.ticks,
        }


def validate_duration(config, scan):
    """Reject impossible loop lengths before the group's expensive render stage."""
    duration = config["settings"].get("animation_duration_seconds")
    if duration is None:
        return
    selection = config.get("output_selection")
    fields = selection["animationFields"] if selection else FIELD_SETS.keys()
    for field in fields:
        count = sum(field in frame.get("ranges", {}) for frame in scan["frame_catalog"])
        if not count:
            continue
        try:
            Playback(count, 25, duration)
        except ValueError as error:
            raise ValueError(f"{config['odb_path']} · {field} · {error}") from error


def timing(counts, fps, duration):
    return {
        "mode": "fps" if duration is None else "duration",
        "target_fps": fps if duration is None else None,
        "target_seconds": duration,
        "fields": {k: Playback(n, fps, duration).summary() for k, n in counts.items()},
    }


def retime_copy(path, layout, playback: Playback, check_cancelled):
    """Patch delay words on a private, hash-checked copy. Do not parse arbitrary GIFs."""
    expected = []
    delays = playback.delays()
    total = last_offset = 0
    with path.open("r+b") as stream:
        for offset, count, digest in layout["runs"]:
            check_cancelled()
            if type(count) is not int or count < 1 or total + count > playback.count:
                raise ValueError("GIF 源帧计数无效")
            if type(offset) is not int or offset <= last_offset or offset < 13:
                raise ValueError("GIF 延时记录位置无效")
            stream.seek(offset)
            control = stream.read(8)
            if len(control) != 8 or control[:3] != b"!\xf9\x04" or control[7] != 0:
                raise ValueError("GIF 延时记录与动画不一致")
            delay = sum(next(delays) for _ in range(count))
            if delay > 655350:
                # An identical run must be split differently for the new speed.
                raise ValueError("连续相同画面需重新分段")
            stream.seek(offset + 4)
            stream.write((delay // 10).to_bytes(2, "little"))
            expected.append((delay, bytes.fromhex(digest)))
            last_offset = offset + 8
            total += count
    if total != playback.count:
        raise ValueError("GIF 源帧计数不完整")
    check_gif(path, expected, tuple(layout["size"]), check_cancelled=check_cancelled)
