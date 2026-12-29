from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

from modules.common.json_io import save_json_mapping

from .file_attributes import clear_windows_hidden

PACKAGE_DIR = Path(__file__).resolve().parent


def load_defaults() -> dict[str, Any]:
    with (PACKAGE_DIR / "defaults.json").open("r", encoding="utf-8") as stream:
        return json.load(stream)


def save_json(path: Path, payload: dict[str, Any]) -> None:
    if path.is_file():
        clear_windows_hidden(path)
    save_json_mapping(path, payload)


def write_worker_request(path: Path, payload: dict[str, Any]) -> None:
    """Hand a complete, disposable input to a worker in its private directory."""
    path.parent.mkdir(parents=True, exist_ok=True)
    # No worker is signalled before close and replace. Nothing resumes from this
    # file after power loss. Published artifacts continue to use save_json.
    pending = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, prefix=".request-", delete=False,
        ) as stream:
            pending = Path(stream.name)
            json.dump(payload, stream, ensure_ascii=False, separators=(",", ":"))
        pending.replace(path)
    except BaseException:
        if pending is not None:
            pending.unlink(missing_ok=True)
        raise


def project_root() -> Path:
    return PACKAGE_DIR.parent.parent


def abaqus_script(name: str) -> Path:
    return PACKAGE_DIR / "abaqus_scripts" / name
