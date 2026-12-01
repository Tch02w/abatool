"""Filesystem locations for code, user state, persistent cache, and results."""

from __future__ import annotations

import tempfile
from pathlib import Path

from modules.common.app_paths import resolve_app_data_dir

APP_NAME = "AbaqusODBPostProcessor"
APP_DATA_DIR_ENV = "ABAQUS_POSTPROCESSOR_DATA_DIR"


def temp_root() -> Path:
    root = Path(tempfile.gettempdir()) / APP_NAME
    root.mkdir(parents=True, exist_ok=True)
    return root


def scan_cache_dir(odb_root: Path | str) -> Path:
    """Return the single persistent cache directory for an ODB project root."""

    path = Path(odb_root).resolve() / "cache"
    path.mkdir(parents=True, exist_ok=True)
    return path


def batch_temp_dir(batch_id: str) -> Path:
    path = temp_root() / "batches" / batch_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def state_file(*, create_parent: bool = True) -> Path:
    path = (
        resolve_app_data_dir(
            APP_NAME,
            environment_variable=APP_DATA_DIR_ENV,
            roaming_on_windows=True,
        )
        / "project_state.json"
    )
    if create_parent:
        path.parent.mkdir(parents=True, exist_ok=True)
    return path


def result_root_for_odb(odb_path: Path) -> Path:
    path = odb_path.resolve().parent / f"{APP_NAME}_Results"
    path.mkdir(parents=True, exist_ok=True)
    return path
