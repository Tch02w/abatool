"""Encode custom animations while CAE writes PNGs. Publication stays with the finalizer."""

from __future__ import annotations

import csv
import hashlib
import os
import queue
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import psutil
from PIL import Image

from .gif_playback import Playback
from .postprocess_core import _write_gif
from .render_integrity import FIELD_SETS, animation_paths


@dataclass
class EncodedField:
    path: Path
    playback: Playback
    runs: list[tuple[int, bytes]]
    size: tuple[int, int]
    layout: list
    encode_ms: int


@dataclass
class PendingAnimations:
    fields: dict[str, EncodedField] = field(default_factory=dict)
    sources: dict[str, str] = field(default_factory=dict)
    drain_ms: int = 0


# One sequential encoder per admitted CAE process. Never block a renderer
# waiting for space, even when users raise the Abaqus parallelism limit.
_lock = threading.Lock()
_reserved = 0
_slots = threading.BoundedSemaphore(min(4, (os.process_cpu_count() or 1) // 2))


@contextmanager
def _reserve(size):
    global _reserved
    needed = (16 << 20) + 32 * size[0] * size[1]
    try:
        budget = min(256 << 20, psutil.virtual_memory().available // 8)
    except (OSError, psutil.Error):
        budget = 0
    with _lock:
        admitted = 0 < needed <= budget - _reserved and _slots.acquire(blocking=False)
        if admitted:
            _reserved += needed
    try:
        yield admitted
    finally:
        if admitted:
            with _lock:
                _reserved -= needed
                _slots.release()


class _Incomplete(Exception):
    """No trustworthy stream of completion notices. Use the regular encoder."""


class FrameStream:
    def __init__(self, config, check: Callable[[], None], log: Callable[[str], None]):
        self.config = config
        self.check = check
        self.log = log
        self.fields = set((config.get("output_selection") or {}).get("animationFields", ()))
        self.prefix = f"GIF_READY|{config['render_request_id']}|"
        self.events = queue.Queue(maxsize=256)
        self.aborted = threading.Event()
        self.last_update = 0.0
        self.future = None

    def receive(self, line):
        if not line.startswith("GIF_READY|"):
            self.log(line)
            return
        if not line.startswith(self.prefix):
            return
        name, _, progress = line[len(self.prefix):].partition("|")
        count, _, total = progress.partition("|")
        if name not in self.fields or not all(
            v.isascii() and v.isdigit() and len(v) <= 10 for v in (count, total)
        ):
            return
        if not 0 < int(count) <= int(total):
            return
        if self.future is not None and not self.future.done():
            try:
                self.events.put_nowait((name, int(count)))
            except queue.Full:
                self.aborted.set()
        if count == total or perf_counter() - self.last_update >= 5:
            from .result_catalog import VARIABLE_LABELS

            self.log(f"正在绘制动画 · {VARIABLE_LABELS.get(name, name)} · 已写出 {count}/{total} 帧")
            self.last_update = perf_counter()

    def _next(self):
        while not self.aborted.is_set():
            self.check()
            try:
                return self.events.get(timeout=0.2)
            except queue.Empty:
                continue
        raise _Incomplete

    def encode(self, stage, size):
        data = Path(self.config["source_output_dir"]) / "data" / "timeline_alignment.csv"
        with data.open(encoding="utf-8-sig", newline="") as source:
            timeline = list(csv.DictReader(source))
        pending = PendingAnimations()
        while (event := self._next()) is not None:
            name, first = event
            if name in pending.fields or first != 1:
                raise _Incomplete
            pending.fields[name] = self._encode_field(name, stage, size, timeline, pending.sources)
        if pending.fields.keys() != self.fields:
            raise _Incomplete
        return pending

    def _encode_field(self, name, stage, size, timeline, sources):
        root = Path(self.config["output_dir"])
        settings = self.config["settings"]
        absent = self.config["unavailable_fields"].get(name, {})
        skipped = {int(i) for missing in absent.values() for i in missing}
        paths = list(animation_paths(timeline, name, skipped))
        playback = Playback(
            len(paths), int(settings.get("animation_fps", 5)), settings.get("animation_duration_seconds")
        )
        waiting = 0.0

        def ready_paths():
            nonlocal waiting
            for i, path in enumerate(paths, 1):
                if i > 1:
                    start = perf_counter()
                    if self._next() != (name, i):
                        raise _Incomplete
                    waiting += perf_counter() - start
                yield root / path

        def open_frame(path):
            # Derive paths from the frozen timeline, never from process output.
            if path.parent != root / "frames" / name or path.resolve(strict=True) != path:
                raise _Incomplete
            raw = path.read_bytes()
            sources[path.relative_to(root).as_posix()] = hashlib.sha256(raw).hexdigest()
            image = Image.open(BytesIO(raw), formats=["PNG"])
            if image.size != size:
                image.close()
                raise _Incomplete
            return image

        start = perf_counter()
        target = stage / (name + ".gif")
        with target.open("xb") as stream:
            runs, actual, layout = _write_gif(
                stream, ready_paths(), playback.delays(), self.check, open_frame=open_frame
            )
        elapsed = round(1000 * (perf_counter() - start - waiting))
        return EncodedField(target, playback, runs, actual, layout, elapsed)

    def finish(self):
        if self.future is None:
            return None
        self.check()
        start = perf_counter()
        try:
            if not self.future.done():
                try:
                    self.events.put_nowait(None)
                except queue.Full:
                    self.aborted.set()
            pending = self.future.result()
        except (_Incomplete, OSError, ValueError):
            self.check()
            self.log("提前编码未完成，将按原图重新编码 GIF")
            return None
        pending.drain_ms = round(1000 * (perf_counter() - start))
        return pending


@contextmanager
def stream_animations(config, check, log):
    stream = FrameStream(config, check, log)
    settings = config["settings"]
    if (
        not stream.fields or not stream.fields.issubset(FIELD_SETS)
        or "unavailable_fields" not in config or settings.get("image_size_unit", "px") != "px"
    ):
        yield stream
        return
    size = int(settings.get("image_width", 1500)), int(settings.get("image_height", 1000))
    with _reserve(size) as granted:
        if not granted:
            yield stream
            return
        with (
            TemporaryDirectory(dir=config["output_dir"], prefix=".gif-work-") as stage,
            ThreadPoolExecutor(1, thread_name_prefix="render-gif") as pool,
        ):
            stream.future = pool.submit(stream.encode, Path(stage), size)
            try:
                yield stream
            finally:
                stream.aborted.set()
