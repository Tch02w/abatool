"""UTF-8 JSON persistence primitives shared by both Abaqus workflows."""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from .io_timing import io_span


def _acquire_interruptibly(acquire: Callable[[], None], busy: type[OSError], check_wait: Callable[[], None]) -> None:
    # Short cache publications often finish within one scheduler tick.
    # Retain the old polling ceiling for long ODB extractions.
    check_wait()
    try:
        acquire()
        return
    except busy:
        pass
    # Only count contention, never the critical section or an uncontested lock.
    delay = 0.005
    with io_span("fileLockWait"):
        while True:
            time.sleep(delay)
            check_wait()
            try:
                acquire()
                return
            except busy:
                delay = min(delay * 2, 0.1)


@contextmanager
def json_file_lock(path: Path, *, check_wait: Callable[[], None] | None = None) -> Iterator[None]:
    """Serialize revision checks across threads and separate control-plane processes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix(path.suffix + ".lock").open("a+b") as stream:
        stream.seek(0)
        if os.name == "nt":
            import msvcrt

            if check_wait is None:
                msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
            else:
                # LK_LOCK times out after ten attempts. A numeric extraction can
                # take hours, and another group must remain cancellable while waiting.
                _acquire_interruptibly(
                    lambda: msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1), PermissionError, check_wait
                )
        else:
            import fcntl

            if check_wait is None:
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
            else:
                _acquire_interruptibly(
                    lambda: fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB), BlockingIOError, check_wait
                )
        try:
            # The byte-range lock can extend beyond EOF. Initialize the legacy
            # marker under that lock so first-time writers cannot race.
            if not os.fstat(stream.fileno()).st_size:
                stream.write(b"\0")
                stream.flush()
            yield
        finally:
            if os.name == "nt":
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def load_json_mapping(path: Path) -> dict[str, Any]:
    """Load a JSON object, returning an empty mapping for unavailable data."""

    try:
        with path.open("r", encoding="utf-8") as stream:
            payload = json.load(stream)
    except (FileNotFoundError, OSError, json.JSONDecodeError):
        return {}
    return dict(payload) if isinstance(payload, dict) else {}


def save_json_mapping(path: Path, payload: dict[str, Any]) -> None:
    """Atomically replace a JSON object while preserving UTF-8 Chinese text."""

    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_name(f"{path.name}.tmp")
    with temporary_path.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
        stream.flush()
        with io_span("fileSync"):
            os.fsync(stream.fileno())
    os.replace(temporary_path, path)
