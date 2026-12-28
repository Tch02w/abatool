"""Bounded, process-local result pages. No open files or shared mutable response objects."""

from __future__ import annotations

import json
import threading
from collections import OrderedDict
from typing import Any


class TablePreviewCache:
    """Recent deep pages belonging to one control plane, keyed by file revision and view."""

    def __init__(self, *, max_pages: int = 24, max_bytes: int = 4 * 1024 * 1024):
        self._pages: OrderedDict[tuple[str, str | None, int, int], tuple[bytes, bool]] = OrderedDict()
        self._lock = threading.Lock()
        self._max_pages = max_pages
        self._max_bytes = max_bytes
        self._bytes = 0

    def forget(self, revision: str) -> None:
        # A fresh selection is an explicit re-read, even on file systems where
        # a replacement might preserve size and all available timestamps.
        with self._lock:
            for key in list(self._pages):
                if key[0] == revision:
                    self._bytes -= len(self._pages.pop(key)[0])

    def get(self, revision: str, worksheet: str | None, size: int, offset: int | None) -> dict[str, Any] | None:
        with self._lock:
            view = (revision, worksheet, size)
            if offset is None:
                key = next((k for k in reversed(self._pages) if k[:3] == view and self._pages[k][1]), None)
                if key is None:
                    return None
            else:
                key = (*view, offset)
                if key not in self._pages:
                    return None
            self._pages.move_to_end(key)
            raw, _ = self._pages[key]
        return json.loads(raw)

    def put(self, worksheet: str | None, page: dict[str, Any]) -> None:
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
            old = self._pages.pop(key, None)
            if old:
                self._bytes -= len(old[0])
            self._pages[key] = raw, not page["truncated"]
            self._bytes += len(raw)
            while len(self._pages) > self._max_pages or self._bytes > self._max_bytes:
                _, (discarded, _) = self._pages.popitem(last=False)
                self._bytes -= len(discarded)
