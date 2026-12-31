"""Use spare capacity during CAE rendering. Only the finalizer publishes files."""

from __future__ import annotations

import hashlib
import os
import queue
import shutil
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
from time import perf_counter

import psutil

from .image_tasks import transparent_png
from .render_integrity import _file_record, check_gif
from .white_background import white_bytes

# These copies live alongside the original frames until GIF validation.
_WHITE_STAGE_LIMIT = 128 << 20
_FRAME_BYTES = 4 << 20
_MAX_FRAMES = 64


def _white_budget(stage: Path) -> int:
    try:
        return min(_WHITE_STAGE_LIMIT, shutil.disk_usage(stage).free // 16)
    except OSError:
        return 0


class ImagePreparation:
    """One optional worker. Retain up to 4 MiB of compressed frames."""

    def __init__(self, stage: Path, check, *, transparent: bool, white: bool = False, lanes: int = 1):
        self.stage = stage
        self.check = check
        self.transparent = transparent
        self.white_frames: dict[str, tuple[str, str]] = {}
        # Two renderers for one model must not double its staging allowance.
        self._white_left = _white_budget(stage) // lanes if white else 0
        self.hashes: dict[str, str] = {}
        self.gif_ms: dict[str, int] = {}
        self.live_gifs = 0
        self._pool = ThreadPoolExecutor(1, thread_name_prefix="render-prepare")
        self._jobs = deque()
        self._queued_bytes = 0
        self._available = False
        self._next_sample = 0.0
        self._has_capacity()

    def _has_capacity(self):
        # Sample only on the encoder thread. The initial reading runs while
        # CAE starts. Later calls never sleep or poll the renderer.
        if perf_counter() >= self._next_sample:
            try:
                busy = psutil.cpu_percent(interval=None if self._next_sample else 0.1)
                spare = (os.process_cpu_count() or 1) * (1 - busy / 100)
                self._available = 0 <= busy < 90 and spare >= 2
            except (OSError, psutil.Error):
                self._available = False
            self._next_sample = perf_counter() + 1
        return self._available

    def frame(self, name: str, raw: bytes):
        if not (self._white_left or self.transparent) or len(raw) > 512 << 10 or not self._has_capacity():
            return
        while self._jobs and self._jobs[0][0].done():
            job, size = self._jobs.popleft()
            self._queued_bytes -= size
            job.result()
        # A GIF check can span many small frames. Keep the same byte budget
        # and let the finalizer handle overflow rather than stall the encoder.
        if len(self._jobs) < _MAX_FRAMES and self._queued_bytes + len(raw) <= _FRAME_BYTES:
            white = not self.transparent or len(self._jobs) < 4
            job = self._pool.submit(self._convert, name, raw, white)
            self._jobs.append((job, len(raw)))
            self._queued_bytes += len(raw)

    def _convert(self, name, raw, white):
        self.check()
        # Same immutable bytes already checked and decoded by the GIF encoder.
        if self.transparent:
            target = name.replace("frames/", "frames_transparent/", 1)
            path = self.stage / target
            transparent_png(BytesIO(raw), path)
            self.hashes[target] = _file_record(path, decode=True)["sha256"]
        if white and self._white_left:
            self.check()
            fixed = white_bytes(raw, name)
            if fixed is None or len(fixed) > self._white_left:
                return
            path = self.stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(fixed)
            self._white_left -= len(fixed)
            self.white_frames[name] = hashlib.sha256(raw).hexdigest(), hashlib.sha256(fixed).hexdigest()

    def install_transparent_frames(self, output: Path, check) -> bool:
        """Move only our private, inventoried frame tree. Files are rehashed at publication."""
        target = output / "frames_transparent"
        names = {key for key in self.hashes if key.startswith("frames_transparent/")}
        if target.is_symlink() or target.is_junction():
            raise ValueError("透明图目标目录不允许链接")
        if not names or target.exists():
            return False
        folder = self.stage / target.name
        if folder.resolve(strict=True) != folder:
            raise ValueError("透明图暂存路径不允许链接")
        # No extra directories, hidden files or links may travel with the tree.
        fields = {key.split("/")[1] for key in names}
        for field in folder.iterdir():
            check()
            if field.name not in fields or not field.is_dir() or field.is_symlink() or field.is_junction():
                raise ValueError(f"透明图暂存目录异常 {field.name}")
            for png in field.iterdir():
                check()
                key = png.relative_to(self.stage).as_posix()
                if key not in names or not png.is_file() or png.is_symlink() or png.stat().st_nlink != 1:
                    raise ValueError(f"透明图暂存文件异常 {key}")
                names.remove(key)
        if names:
            raise ValueError(f"提前制作的透明图已丢失 {min(names)}")
        check()
        try:
            folder.rename(target)
        except OSError:
            # Some hosts keep a directory handle open. Fall back to individual moves.
            if target.exists() or not folder.is_dir():
                raise
            return False
        return True

    @contextmanager
    def live_animation(self, path, size):
        """Feed only completed GIF runs. Fall back to a final pass on overload."""
        if not self._has_capacity():
            yield None
            return
        events = queue.Queue(maxsize=_MAX_FRAMES)
        started = False
        stopped = False

        def notify(stream, run):
            nonlocal started, stopped
            if stopped:
                return
            try:
                if not self._has_capacity():
                    raise queue.Full
                stream.flush()
                events.put_nowait((stream.tell(), run))
                if not started:
                    job = self._pool.submit(self._verify_live, path, size, events)
                    self._jobs.append((job, 0))
                    started = True
            except queue.Full:
                stopped = True
                events.shutdown(immediate=True)

        try:
            yield notify
            # Only after the writer has appended the trailer and closed the file.
            if started and not stopped:
                try:
                    events.put_nowait(None)
                except queue.Full:
                    events.shutdown(immediate=True)
        finally:
            events.shutdown()

    def _verify_live(self, path, size, events):
        # Hash only the bytes already committed, before decoding that run.
        # Publication rehashes the complete file against this digest.
        digest = hashlib.sha256()
        waiting = 0.0

        def committed(source):
            nonlocal waiting
            while True:
                wait = perf_counter()
                event = events.get()
                waiting += perf_counter() - wait
                if event is None:
                    if source.read(2) != b";":
                        raise ValueError("GIF 结束标记不完整或存在额外内容")
                    digest.update(b";")
                    return
                end, run = event
                while source.tell() < end:
                    self.check()
                    chunk = source.read(min(65536, end - source.tell()))
                    if not chunk:
                        raise ValueError("GIF 校验期间文件被截断")
                    digest.update(chunk)
                yield run

        start = perf_counter()
        try:
            with path.open("rb") as source:
                check_gif(path, committed(source), size, check_cancelled=self.check)
        except queue.ShutDown:
            # An interrupted stream must never supply a verification receipt.
            return
        self.hashes[f"animations/{path.name}"] = digest.hexdigest()
        self.gif_ms[path.stem] = round(1000 * (perf_counter() - start - waiting))
        self.live_gifs += 1

    def animation(self, name, ready):
        # At most one per known field. Verification happens after the GIF closes.
        if self._has_capacity():
            self._jobs.append((self._pool.submit(self._verify, name, ready), 0))

    def _verify(self, name, ready):
        self.check()
        start = perf_counter()
        digest = _file_record(ready.path, decode=False)["sha256"]
        check_gif(ready.path, ready.runs, ready.size, check_cancelled=self.check)
        self.hashes[f"animations/{name}.gif"] = digest
        self.gif_ms[name] = round(1000 * (perf_counter() - start))

    def close(self):
        # A busy renderer may leave a backlog. Let normal parallel finalization
        # handle those files. Join the in-flight job before touching the stage.
        self._pool.shutdown(wait=True, cancel_futures=True)
        for job, _ in self._jobs:
            if not job.cancelled():
                job.result()
