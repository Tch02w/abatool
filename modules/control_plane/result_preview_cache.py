"""Bounded, process-local result pages. No open files or shared mutable response objects."""

from __future__ import annotations

import json
import threading
from collections import OrderedDict
from dataclasses import replace
from typing import Any, NamedTuple

from modules.postprocessor.result_catalog import CsvRowIndex


class _StoredPage(NamedTuple):
    raw: bytes
    last: bool
    viewed: bool


class TablePreviewCache:
    """Recent deep pages belonging to one control plane, keyed by file revision and view."""

    def __init__(self, *, max_pages: int = 24, max_bytes: int = 4 * 1024 * 1024):
        self._pages: OrderedDict[tuple[str, str | None, int, int], _StoredPage] = OrderedDict()
        self._lock = threading.Lock()
        self._max_pages = max_pages
        self._max_bytes = max_bytes
        self._bytes = 0
        self._csv: OrderedDict[str, dict[str, CsvRowIndex]] = OrderedDict()
        self._selection = 0

    def forget(self, revision: str) -> None:
        # A fresh selection is an explicit re-read, even on file systems where
        # a replacement might preserve size and all available timestamps.
        with self._lock:
            self._selection += 1
            self._csv.pop(revision, None)
            for key in list(self._pages):
                if key[0] == revision:
                    self._bytes -= len(self._pages.pop(key).raw)

    def selection(self) -> int:
        """Guard delayed workbook reads against an intervening file selection."""
        with self._lock:
            return self._selection

    def workbook_neighbors(
        self, revision: str, worksheet: str | None, size: int, offset: int, candidates: list[int],
    ) -> set[int]:
        """Leave room for an immediate return along the just-viewed sequence."""
        view = (revision, worksheet, size)
        with self._lock:
            recent = [key for key in reversed(self._pages) if self._pages[key].viewed]
        # Consecutive hits move the displayed pages to the end of the LRU.
        # A jump, another sheet or a different page size starts a new sequence.
        trail = 0
        if recent and abs(step := recent[0][3] - offset) == size:
            for key in recent:
                if key != (*view, offset + step * (trail + 1)):
                    break
                trail += 1
        if not trail:
            return set(candidates)
        # Keep at least a few slots for further movement on a long scan.
        slots = max(self._max_pages // 6, self._max_pages - 1 - trail)
        seen = {key[3] for key in recent[:trail]}
        unseen = sorted(set(candidates) - seen, key=lambda pos: (abs(pos - offset), pos))
        return set(unseen[:slots])

    def csv_indexes(self, revision: str) -> tuple[int, dict[str, CsvRowIndex]]:
        """Give the reader its own working copies. Never hold a lock during file I/O."""
        with self._lock:
            indexes = self._csv.get(revision, {})
            return self._selection, {k: replace(v, marks=v.marks.copy()) for k, v in indexes.items()}

    def remember_csv(self, revision: str, selection: int, indexes: dict[str, CsvRowIndex]) -> None:
        with self._lock:
            if selection != self._selection:
                return
            for codec, index in indexes.items():
                if not index.marks:
                    continue
                stored = self._csv.setdefault(revision, {})
                self._csv.move_to_end(revision)
                if codec not in stored or index.marks[-1][0] > stored[codec].marks[-1][0]:
                    stored[codec] = replace(index, marks=index.marks.copy())
            while len(self._csv) > 4:
                self._csv.popitem(last=False)

    def get(self, revision: str, worksheet: str | None, size: int, offset: int | None) -> dict[str, Any] | None:
        with self._lock:
            view = (revision, worksheet, size)
            if offset is None:
                key = next((k for k in reversed(self._pages) if k[:3] == view and self._pages[k].last), None)
                if key is None:
                    return None
            else:
                key = (*view, offset)
                if key not in self._pages:
                    return None
            self._pages.move_to_end(key)
            page = self._pages[key]
            if not page.viewed:
                self._pages[key] = page._replace(viewed=True)
        return json.loads(page.raw)

    def put(
        self, worksheet: str | None, page: dict[str, Any], *, selection: int | None = None, neighbor: bool = False,
    ) -> None:
        # Opening a file or switching sheets always reads the bounded first page.
        if not page["rowOffset"]:
            return
        # Avoid serializing huge sparse grids a second time for an optional cache.
        rows = page["rows"]
        if (sum(map(len, rows)) > 16_384
                or sum(len(cell) for row in rows for cell in row) > self._max_bytes
                or sum(map(len, page.get("headers", ()))) > self._max_bytes):
            return
        raw = json.dumps(page, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if len(raw) > self._max_bytes:
            return
        key = (page["fileRevision"], worksheet, page["pageSize"], page["rowOffset"])
        with self._lock:
            if selection is not None and selection != self._selection:
                return
            if neighbor and key in self._pages:
                return
            old = self._pages.pop(key, None)
            if old:
                self._bytes -= len(old.raw)
            self._pages[key] = _StoredPage(raw, not page["truncated"], not neighbor)
            self._bytes += len(raw)
            while len(self._pages) > self._max_pages or self._bytes > self._max_bytes:
                _, discarded = self._pages.popitem(last=False)
                self._bytes -= len(discarded.raw)
