"""Bind a read-only ODB operation to one observed file, independent of its cache key."""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from modules.common.io_timing import io_span

SAMPLE_SIZE = 64 * 1024


class OdbSourceChangedError(RuntimeError):
    """The selected ODB can no longer be identified as the file being processed."""


@dataclass(frozen=True, slots=True)
class OdbSourceIdentity:
    path: Path
    device: int
    file_id: int
    size: int
    mtime_ns: int
    fingerprint: str


def source_record(source: OdbSourceIdentity) -> dict[str, int]:
    """The manifest already records the source path and sampled content hash separately."""
    return dict(device=source.device, file_id=source.file_id, size=source.size, mtime_ns=source.mtime_ns)


def discovery_stamp(device: int, file_id: int, size: int, mtime_ns: int) -> str:
    """Compare discovery and checked rows without reopening each ODB for sampling."""
    if not file_id:
        return ""
    values = f"{device}:{file_id}:{size}:{mtime_ns}"
    return hashlib.sha256(values.encode("ascii")).hexdigest()


def source_matches(metadata: dict[str, Any], source: OdbSourceIdentity | None) -> bool:
    """Reject in-place changes while supporting renames and timestamp-preserving copies."""
    if source is None:
        return True
    saved = metadata.get("source_identity")
    path = metadata.get("odb_path")
    if (not isinstance(saved, dict) or not isinstance(path, str) or not path
            or metadata.get("content_fingerprint") != source.fingerprint):
        return False
    if Path(path) == source.path:
        return saved == source_record(source)
    return saved.get("size") == source.size and saved.get("mtime_ns") == source.mtime_ns


def _stamp(state: os.stat_result) -> tuple[int, int, int, int]:
    return state.st_dev, state.st_ino, state.st_size, state.st_mtime_ns


def capture_odb_identity(path: Path, sample_size: int = SAMPLE_SIZE) -> OdbSourceIdentity:
    """Keep the existing head/middle/tail hash, checking the open file and path together."""
    source = path.resolve(strict=True)
    before = _stamp(source.stat())
    size = before[2]
    digest = hashlib.sha256()
    digest.update(str(size).encode("ascii"))
    offsets = (0, max((size - sample_size) // 2, 0), max(size - sample_size, 0))
    with source.open("rb") as stream:
        if _stamp(os.fstat(stream.fileno())) != before:
            raise OdbSourceChangedError(f"ODB 文件在打开时发生变化：{path}")
        for offset in offsets:
            stream.seek(offset)
            block = stream.read(sample_size)
            digest.update(offset.to_bytes(8, "big", signed=False))
            digest.update(len(block).to_bytes(8, "big", signed=False))
            digest.update(block)
        after = _stamp(os.fstat(stream.fileno()))
    if after != before or path.resolve(strict=True) != source or _stamp(source.stat()) != before:
        raise OdbSourceChangedError(f"ODB 文件在生成缓存指纹时发生变化：{path}")
    return OdbSourceIdentity(source, *before, digest.hexdigest())


def require_odb_identity(path: Path, expected: OdbSourceIdentity) -> None:
    """Reject an unavailable, replaced or modified source before making its outputs visible."""
    try:
        with io_span("sourceRecheck"):
            observed = capture_odb_identity(path)
    except OSError as error:
        raise OdbSourceChangedError(f"ODB 文件不可读取，请重新检查：{path}") from error
    if observed != expected:
        raise OdbSourceChangedError(f"ODB 文件在处理期间发生变化，请重新读取结构：{path}")
