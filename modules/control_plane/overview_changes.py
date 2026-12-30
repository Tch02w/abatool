"""A single conditional GET baseline per overview feed, independent of queue deltas."""

from threading import Lock
from typing import Any
from uuid import uuid4


class OverviewChanges:
    def __init__(self) -> None:
        self._lock = Lock()
        self._previous = None
        self._tag = ""

    def tag(self, payload: dict[str, Any], log_for: str, active_only: bool) -> str:
        # The queue projection is shared read-only. Do not edit it or retain
        # a history per selected job. A different reader just displaces this tag.
        if "queue" in payload:
            queue = dict(payload["queue"])
            queue.pop("capturedAt", None)
            payload = dict(payload, queue=queue)
        current = (log_for, active_only, payload)
        with self._lock:
            if self._previous != current:
                self._previous = current
                # Equivalent content may have different capture timestamps.
                self._tag = f'W/"{uuid4().hex}"'
            return self._tag
