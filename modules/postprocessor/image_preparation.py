"""Use spare capacity during CAE rendering. Only the finalizer publishes files."""

from __future__ import annotations

import os
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from time import perf_counter

import psutil

from .image_tasks import transparent_png
from .render_integrity import _file_record, check_gif


class ImagePreparation:
    """One optional worker. Retain at most 8 × 512 KiB of compressed frames."""

    def __init__(self, stage: Path, check, *, transparent: bool):
        self.stage = stage
        self.check = check
        self.transparent = transparent
        self.hashes: dict[str, str] = {}
        self.gif_ms: dict[str, int] = {}
        self._pool = ThreadPoolExecutor(1, thread_name_prefix="render-prepare")
        self._jobs = deque()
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
        if not self.transparent or len(raw) > 512 << 10 or not self._has_capacity():
            return
        while self._jobs and self._jobs[0].done():
            self._jobs.popleft().result()
        # Leave the rest to the finalizer rather than delay the encoder.
        if len(self._jobs) < 8:
            self._jobs.append(self._pool.submit(self._convert, name, raw))

    def _convert(self, name, raw):
        self.check()
        # Same immutable bytes already checked and decoded by the GIF encoder.
        target = name.replace("frames/", "frames_transparent/", 1)
        path = self.stage / target
        transparent_png(BytesIO(raw), path)
        self.hashes[target] = _file_record(path, decode=True)["sha256"]

    def animation(self, name, ready):
        # At most one per known field. Verification happens after the GIF closes.
        if self._has_capacity():
            self._jobs.append(self._pool.submit(self._verify, name, ready))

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
        for job in self._jobs:
            if not job.cancelled():
                job.result()
