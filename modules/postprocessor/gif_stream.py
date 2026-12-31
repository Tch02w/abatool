"""Encode animations while CAE writes PNGs. Publication stays with the finalizer."""

from __future__ import annotations

import hashlib
import os
import queue
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager, nullcontext
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import psutil

from .gif_playback import Playback
from .image_preparation import ImagePreparation
from .image_tasks import GIF_COMPARE_ROWS
from .postprocess_core import _write_gif
from .render_integrity import FIELD_SETS, image_plan, verified_png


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
    preparation: ImagePreparation | None = None


# Never block a renderer waiting for space. A pair of large exports can
# share one encoder, with separate bounded queues of frame numbers.
_MAX_BYTES = 256 << 20
_lock = threading.Lock()
_reserved = 0
_slots = threading.BoundedSemaphore(min(4, (os.process_cpu_count() or 1) // 2))
_assist_slots = threading.BoundedSemaphore(min(2, (os.process_cpu_count() or 1) // 4))


def _encoder_bytes(size):
    width, height = size
    full = (16 << 20) + 32 * width * height
    # Only credit one of the three banded RGBA buffers. Keep the original
    # allowance for smaller images and the full estimate for verification.
    saved = 4 * width * max(0, height - GIF_COMPARE_ROWS)
    return min(full, max(_MAX_BYTES // 2, full - saved))


@contextmanager
def _reserve(size, *, assist=False, parallelism=1):
    global _reserved
    slots = _assist_slots if assist else _slots
    needed = (16 << 20) + 32 * size[0] * size[1] if assist else _encoder_bytes(size)
    try:
        budget = min(_MAX_BYTES, psutil.virtual_memory().available // 8)
    except (OSError, psutil.Error):
        budget = 0
    if assist:
        # Leave room for other encoders in this group, even before their
        # individual CAE processes have started.
        budget -= needed * (min(4, max(1, parallelism)) - 1)
    with _lock:
        admitted = 0 < needed <= budget - _reserved and slots.acquire(blocking=False)
        if admitted:
            _reserved += needed
    try:
        yield admitted
    finally:
        if admitted:
            with _lock:
                _reserved -= needed
                slots.release()


class _Incomplete(Exception):
    """No trustworthy stream of completion notices. Use the regular encoder."""


class FrameStream:
    def __init__(self, config, check: Callable[[], None], log: Callable[[str], None]):
        self.config = config
        self.check = check
        self.log = log
        selection = config.get("output_selection")
        self.fields = set(selection["animationFields"] if selection else FIELD_SETS)
        self.keep_frames = not selection
        self.lanes = 1
        self.prefix = f"GIF_READY|{config['render_request_id']}|"
        self.events = queue.Queue(maxsize=256)
        self.aborted = threading.Event()
        self.input_closed = False
        self.last_update = 0.0
        self.on_frame: Callable[[str, int, int], None] | None = None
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
        if self.on_frame is not None:
            self.on_frame(name, int(count), int(total))
        if self.future is not None and not self.future.done():
            try:
                self.events.put_nowait((name, int(count), int(total)))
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

    def encode(self, stage, size, parallelism):
        with _reserve(size, assist=True, parallelism=parallelism) as granted:
            helper = None
            if granted:
                settings = self.config["settings"]
                helper = ImagePreparation(
                    stage, self.check, lanes=self.lanes,
                    transparent=self.keep_frames and settings.get("export_transparent_background_png", True),
                    white=self.keep_frames and settings.get("export_white_background_png", True),
                )
            try:
                return self._encode_fields(stage, size, helper)
            finally:
                if helper:
                    helper.close()

    def _encode_fields(self, stage, size, helper):
        # Full exports may omit steel, rebar or an entire unavailable field.
        # Match exactly the same timeline and field plan used at publication.
        plan = image_plan(self.config, self.config["unavailable_fields"])
        animations = {name: paths for (role, name), paths in plan.items() if role == "animation"}
        pending = PendingAnimations(preparation=helper)
        while (event := self._next()) is not None:
            name, first, total = event
            paths = animations.get(name)
            if not paths or name in pending.fields or first != 1 or total != len(paths):
                raise _Incomplete
            pending.fields[name] = self._encode_field(name, stage, size, paths, pending)
        if not animations or pending.fields.keys() != animations.keys():
            raise _Incomplete
        return pending

    def _encode_field(self, name, stage, size, paths, pending):
        root = Path(self.config["output_dir"])
        settings = self.config["settings"]
        playback = Playback(
            len(paths), int(settings.get("animation_fps", 5)), settings.get("animation_duration_seconds")
        )
        waiting = 0.0

        def ready_paths():
            nonlocal waiting
            for i, path in enumerate(paths, 1):
                if i > 1:
                    start = perf_counter()
                    if self._next() != (name, i, len(paths)):
                        raise _Incomplete
                    waiting += perf_counter() - start
                yield root / path

        @contextmanager
        def open_frame(path):
            # Derive paths from the frozen timeline, never from process output.
            if path.parent != root / "frames" / name or path.resolve(strict=True) != path:
                raise _Incomplete
            raw = path.read_bytes()
            key = path.relative_to(root).as_posix()
            digest = hashlib.sha256(raw).hexdigest()
            with verified_png(raw, path.name, expected_size=size) as image:
                pending.sources[key] = digest
                if self.keep_frames and pending.preparation:
                    pending.preparation.frame(key, raw)
                yield image

        start = perf_counter()
        target = stage / (name + ".gif")
        helper = pending.preparation
        # Full exports already use the assistant for individual PNGs.
        live = helper and not self.keep_frames and len(paths) > 3
        verification = helper.live_animation(target, size) if live else nullcontext()
        with verification as notify, target.open("xb") as stream:
            runs, actual, layout = _write_gif(
                stream, ready_paths(), playback.delays(), self.check, open_frame=open_frame, on_run=notify
            )
        elapsed = round(1000 * (perf_counter() - start - waiting))
        ready = EncodedField(target, playback, runs, actual, layout, elapsed)
        if helper and notify is None:
            helper.animation(name, ready)
        return ready

    def close_input(self):
        """The producer has returned. Let a shared encoder pick up its next job."""
        if self.input_closed:
            return
        self.input_closed = True
        if self.future is not None and not self.future.done():
            try:
                self.events.put_nowait(None)
            except queue.Full:
                self.aborted.set()

    def finish(self):
        if self.future is None:
            return None
        self.check()
        start = perf_counter()
        try:
            self.close_input()
            pending = self.future.result()
        except (_Incomplete, OSError, ValueError):
            self.check()
            self.log("提前编码未完成，将按原图重新编码 GIF")
            return None
        pending.drain_ms = round(1000 * (perf_counter() - start))
        return pending


def _stream_size(stream):
    config = stream.config
    settings = config["settings"]
    if (
        not stream.fields or not stream.fields.issubset(FIELD_SETS)
        or "unavailable_fields" not in config or settings.get("image_size_unit", "px") != "px"
    ):
        return None
    return int(settings.get("image_width", 1500)), int(settings.get("image_height", 1000))


@contextmanager
def stream_animation_batch(requests, check, *, parallelism, shared_first=0, keep_animation_frames=False):
    """Reserve all encoders of one model before admitting optional GIF checks."""
    streams = [FrameStream(config, check, log) for config, log in requests]
    sizes = [_stream_size(stream) for stream in streams]
    if not sizes or None in sizes:
        yield streams
        return
    shared = (
        len(sizes) == 2 and sizes[0] == sizes[1]
        and _MAX_BYTES // 2 < _encoder_bytes(sizes[0]) <= _MAX_BYTES
    )
    reservations = sizes[:1] if shared else sizes
    with ExitStack() as stack:
        # The finalizer can only consume a complete set. If one half cannot
        # stream, free any earlier reservations before the renderer starts.
        for size in reservations:
            if not stack.enter_context(_reserve(size)):
                stack.close()
                streams[0].log("提前编码名额或内存不足，绘图结束后再编码 GIF")
                yield streams
                return

        if shared:
            streams[0].log("两路 CAE 并行绘图，共用 1 个 GIF 编码线程")
        if keep_animation_frames:
            # Each CAE child gets a restricted field selection, even when
            # the parent owes every frame. Disjoint fields can safely use
            # one private tree until the finalizer verifies both receipts.
            seen = set()
            for stream in streams:
                if seen.intersection(stream.fields):
                    raise ValueError("并行绘图不能重复准备同一动画变量")
                seen.update(stream.fields)
                stream.keep_frames = True
                stream.lanes = len(streams)

        def stage(stream):
            directory = TemporaryDirectory(dir=stream.config["output_dir"], prefix=".gif-work-")
            return Path(stack.enter_context(directory))

        stages = [stage(streams[0])] * len(streams) if keep_animation_frames else [stage(s) for s in streams]
        pool = stack.enter_context(
            ThreadPoolExecutor(len(reservations), thread_name_prefix="render-gif")
        )
        # Each assistant already sees every reserved encoder in _reserved.
        # Protect capacity only for other processes still to be admitted.
        pending = max(0, parallelism - len(streams))
        # Only change encoder order. Keep streams, request IDs and receipts
        # in render order. Parallel producers close their own queues on return.
        order = (1, 0) if shared and shared_first == 1 else range(len(streams))
        for i in order:
            stream = streams[i]
            stack.callback(stream.aborted.set)
            stream.future = pool.submit(stream.encode, stages[i], sizes[i], pending + 1)
        yield streams


@contextmanager
def stream_animations(config, check, log, *, parallelism=1, keep_animation_frames=False):
    with stream_animation_batch(
        [(config, log)], check, parallelism=parallelism, keep_animation_frames=keep_animation_frames
    ) as streams:
        yield streams[0]
