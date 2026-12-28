"""One process-local baseline for the job queue page, independent of write revisions."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

from .contracts import SCHEMA_VERSION, utc_now_text


class LocalQueueChanges:
    """Called under the runtime lock. Keep one immutable projection, never a per-client history."""

    def __init__(self) -> None:
        self._epoch = uuid4().hex
        self._sequence = 0
        self._previous = None

    def observe(self, runtime: dict[str, Any], after: str) -> dict[str, Any]:
        # Capture time is not a data change. Rows are shared read-only with the projection cache.
        queue = runtime["queue"]
        queue.pop("capturedAt", None)
        previous = self._previous
        base = f"{self._epoch}-{self._sequence}"
        if previous != runtime:
            self._sequence += 1
            self._previous = runtime
        revision = f"{self._epoch}-{self._sequence}"
        if previous is not None and after == base == revision:
            return {"schemaVersion": SCHEMA_VERSION, "revision": revision, "unchanged": True}

        body = dict(queue, capturedAt=utc_now_text())
        response = dict(runtime, queue=body, revision=revision)
        if previous is None or after != base:
            return response

        response["baseRevision"] = base
        for key, order in (("candidates", "candidateOrder"), ("queueItems", "queueOrder")):
            old = previous["queue"][key]
            latest = queue[key]
            if old is latest:
                body[key] = []
                continue
            by_id = {item["itemId"]: item for item in old}
            ids = [item["itemId"] for item in latest]
            if ids != list(by_id):
                # The new order specifies membership too. Removing the first row
                # should not resend all remaining rows just to change their index.
                response[order] = ids
            body[key] = [
                item for item in latest
                if (prior := by_id.get(item["itemId"])) is None
                or (prior != item and dict(prior, index=item["index"]) != item)
            ]
        return response
