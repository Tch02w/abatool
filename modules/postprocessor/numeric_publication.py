"""Publish a validated, immutable numeric edition shared by the Qt and native pipelines."""
from __future__ import annotations

import copy
import csv
import json
import re
from contextlib import ExitStack, contextmanager, nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from modules.common.json_io import json_file_lock

from .cache import (
    NUMERIC_PIPELINE_VERSION,
    cache_entry_dir,
    numeric_cache_is_valid,
    numeric_config_snapshot,
    source_cache_entry,
    stable_config_hash,
    write_numeric_cache_metadata,
)
from .config import save_json, write_worker_request
from .file_attributes import ensure_windows_hidden
from .load_sharing import SHARING_VERSION
from .numeric_integrity import SELECTED, TIMELINE, inventory_matches
from .output_selection import ENGINEERING, TIME, normalize_selection
from .result_assets import (
    ASSET_MANIFEST_NAME,
    RESULT_LAYOUT_VERSION,
    WORKBOOK_VERSION,
    copy_numeric_payload,
    numeric_asset_dir,
    numeric_asset_is_valid,
    restore_previous_numeric_payload,
    write_numeric_asset_manifest,
)
from .source_identity import OdbSourceIdentity, require_odb_identity


@contextmanager
def _stage(root: Path):
    # Never place an unfinished edition among the browser's ODB/version folders.
    work = root / "_numeric_staging"
    work.mkdir(parents=True, exist_ok=True)
    if work.resolve() != work.absolute():
        raise ValueError(f"暂存目录不能重定向：{work}")
    ensure_windows_hidden(work)
    with TemporaryDirectory(dir=work, prefix="build-") as temp:
        yield Path(temp)


def _rebase_paths(staging: Path, target: Path) -> None:
    """Update the producer's absolute paths before the directory rename."""
    def rebase(value):
        if isinstance(value, dict):
            return {key: rebase(item) for key, item in value.items()}
        if isinstance(value, list):
            return [rebase(item) for item in value]
        if isinstance(value, str) and value.startswith(str(staging)):
            return str(target) + value[len(str(staging)):]
        return value

    for name in ("job_config.json", "metadata.json", "numeric_postprocess_manifest.json"):
        path = staging / name
        if path.is_file():
            original = json.loads(path.read_bytes())
            rebased = rebase(original)
            if rebased != original:
                save_json(path, rebased)
            ensure_windows_hidden(path)


def _editions(base: Path):
    yield base
    for path in sorted(base.parent.glob(base.name + "-r*")):
        if re.fullmatch(re.escape(base.name) + r"-r[0-9a-f]{12}", path.name):
            yield path


def full_numeric_source(source, result_root, abaqus_version, snapshot, required, check_cancelled):
    """Find an immutable, current full edition with exactly the same physics and frames."""
    full = dict(snapshot)
    del full["selected_data_v1"]
    # Only the engineering tables come from this edition. Selected soil
    # extrema are always written from the current cut's pre-scan.
    full.pop("selected_soil_section_coordinate", None)
    full["load_sharing_version"] = SHARING_VERSION
    config_hash = stable_config_hash(full)
    base = numeric_asset_dir(result_root, source.path, source.fingerprint, config_hash, abaqus_version)
    if base.parent.resolve() != base.parent.absolute():
        raise ValueError(f"公共数据目录不能重定向：{base.parent}")
    for existing in _editions(base):
        check_cancelled()
        if not numeric_asset_is_valid(
            existing, source_identity=source, content_fingerprint=source.fingerprint,
            numeric_config_hash=config_hash, abaqus_version=abaqus_version,
        ):
            continue
        manifest = json.loads((existing / ASSET_MANIFEST_NAME).read_bytes())
        if "selected_data" in manifest or not required <= manifest["files"].keys():
            continue
        check_cancelled()
        require_odb_identity(source.path, source)
        return existing, manifest
    return None


def _same_clock(folder, frames, indices):
    """Custom tables preserve all seven prescan columns, including step times."""
    for relative in (TIMELINE, SELECTED):
        with (folder / relative).open(encoding="utf-8-sig", newline="") as stream:
            rows = csv.reader(stream, strict=True)
            if next(rows, None) != list(TIME):
                return False
            for frame in frames:
                if relative == SELECTED and frame["SequenceIndex"] not in indices:
                    continue
                if next(rows, None) != [str(frame[key]) for key in TIME]:
                    return False
            if next(rows, None) is not None:
                return False
    return True


def selected_numeric_source(source, result_root, abaqus_version, payload, scan, check_cancelled):
    """Reuse sections from one verified edition. Never combine different section runs."""
    required = (ENGINEERING.keys() & set(payload["output_selection"]["data"])) - {"LOAD_SHARING"}
    if not required:
        return None
    fingerprint = source.fingerprint
    current = stable_config_hash(numeric_config_snapshot(payload))
    parent = numeric_asset_dir(result_root, source.path, fingerprint, current, abaqus_version).parent
    if parent.resolve() != parent.absolute():
        raise ValueError(f"公共数据目录不能重定向：{parent}")
    for folder in sorted(parent.glob(f"{fingerprint[:12]}-*")):
        check_cancelled()
        path = folder / ASSET_MANIFEST_NAME
        try:
            if folder.is_symlink() or folder.is_junction() or path.is_symlink() or not path.is_file():
                continue
            manifest = json.loads(path.read_bytes())
            if not isinstance(manifest, dict) or "selected_data" not in manifest:
                continue
            old = normalize_selection({
                "data": manifest["selected_data"], "staticFields": [], "animationFields": [],
            })
            if old["data"] != manifest["selected_data"] or not required.issubset(old["data"]):
                continue
            # Recompute the original key using today's physics, frames and
            # conditional algorithm versions. Never trust a stored job config.
            config_hash = stable_config_hash(numeric_config_snapshot(dict(payload, output_selection=old)))
            if config_hash == current:  # Exact hits have already been handled by prepare_numeric_asset.
                continue
            base = numeric_asset_dir(result_root, source.path, fingerprint, config_hash, abaqus_version)
            if not re.fullmatch(re.escape(base.name) + r"(?:-r[0-9a-f]{12})?", folder.name):
                continue
            if not numeric_asset_is_valid(
                folder, source_identity=source, content_fingerprint=fingerprint,
                numeric_config_hash=config_hash, abaqus_version=abaqus_version,
            ):
                continue
            metadata = json.loads((folder / "metadata.json").read_bytes())
            indices = set(payload["selected_sequence_indices"])
            if (
                manifest != json.loads(path.read_bytes())
                or not isinstance(metadata, dict)
                or metadata.get("selected_data") != old["data"]
                or metadata.get("selected_sequence_indices") != sorted(indices)
                or metadata.get("numeric_config_hash") != config_hash
                or metadata.get("content_fingerprint") != fingerprint
                or not _same_clock(folder, scan["frame_catalog"], indices)
            ):
                continue
        except (OSError, ValueError, csv.Error):
            # Unreadable, unrecognized or incomplete prior editions are cache misses.
            continue
        check_cancelled()
        require_odb_identity(source.path, source)
        return folder, manifest
    return None


def prepare_numeric_asset(
    source: OdbSourceIdentity, *, payload: dict, result_root: Path, cache_root: Path,
    abaqus_version: str, numeric_hash: str, numeric_snapshot: dict,
    extract, finalize, check_cancelled, log, timed=nullcontext,
) -> Path:
    """A cancelled or failed worker cannot remove an edition used by another group."""
    path, fingerprint = source.path, source.fingerprint
    base = numeric_asset_dir(result_root, path, fingerprint, numeric_hash, abaqus_version)
    identity = {
        "content_fingerprint": fingerprint, "numeric_config_hash": numeric_hash,
        "abaqus_version": abaqus_version,
    }
    cache_key = stable_config_hash([numeric_hash, abaqus_version, NUMERIC_PIPELINE_VERSION, WORKBOOK_VERSION])
    primary = cache_entry_dir(cache_root, "numeric", fingerprint, cache_key)
    cache_identity = {
        "content_fingerprint": fingerprint, "config_hash": numeric_hash, "abaqus_version": abaqus_version,
    }

    def check():
        check_cancelled()
        require_odb_identity(path, source)

    def cached():
        entry = source_cache_entry(primary, source)
        if numeric_cache_is_valid(entry, source_identity=source, private=entry != primary, **cache_identity):
            return entry
        return None

    @contextmanager
    def locked(key):
        with ExitStack() as stack:
            with timed("numericWait"):
                stack.enter_context(json_file_lock(key, check_wait=check_cancelled))
            yield

    def cache_lock():
        key = stable_config_hash([fingerprint, cache_key])
        return locked(cache_root / "_numeric_locks" / key)

    check()
    lock_name = stable_config_hash([str(base.parent).casefold(), base.name])
    with locked(result_root / "_numeric_locks" / lock_name):
        check()
        base.parent.mkdir(parents=True, exist_ok=True)
        if base.parent.resolve() != base.parent.absolute():
            raise ValueError(f"公共数据目录不能重定向：{base.parent}")
        with timed("numericLookup"):
            for existing in _editions(base):
                if numeric_asset_is_valid(existing, source_identity=source, **identity):
                    check()
                    log(f"复用 ODB 公共数据，配置={numeric_hash[:12]}")
                    return existing
        # A damaged edition may still be referenced by other groups. Never replace it.
        target = base if not base.exists() and not base.is_symlink() else base.with_name(
            f"{base.name}-r{uuid4().hex[:12]}"
        )
        with _stage(result_root) as staging:
            metadata = None
            with cache_lock(), timed("numericLookup"):
                entry = cached()
                cache_ready = entry is not None
                if entry is not None:
                    files = json.loads((entry / "cache_metadata.json").read_bytes())["files"]
                    copy_numeric_payload(entry, staging)
                    if not inventory_matches(staging, files):
                        raise ValueError(f"恢复的数值副本与缓存清单不一致：{path}")
            if cache_ready:
                log(f"从持久缓存恢复 ODB 公共数据，配置={numeric_hash[:12]}")
            elif restore_previous_numeric_payload(
                staging, published_parent=base.parent, source_identity=source, **identity,
            ):
                log("从已校验的历史公共数据生成新版汇总工作簿")
            else:
                config = copy.deepcopy(payload)
                config.update(output_dir=str(staging), comparison_group="ODB公共数据",
                              legend_ranges={}, animation_legend_ranges={}, render_outputs=False)
                config_path = staging / "job_config.json"
                # The worker only consumes this temporary path. _rebase_paths
                # durably writes the final configuration before publication.
                write_worker_request(config_path, config)
                check()
                log(f"提取一次 ODB 公共数值数据，配置={numeric_hash[:12]}")
                metadata = extract(config_path)
            check()
            metadata_path = staging / "metadata.json"
            if metadata is None:
                metadata = json.loads(metadata_path.read_bytes())
            metadata.update(
                odb_path=str(path), numeric_cache_reused=cache_ready, content_fingerprint=fingerprint,
                numeric_config_hash=numeric_hash, result_layout_version=RESULT_LAYOUT_VERSION,
                numeric_pipeline_version=NUMERIC_PIPELINE_VERSION, comparison_group_independent=True,
            )
            save_json(metadata_path, metadata)
            finalize(staging)
            with timed("numericPublish"):
                _rebase_paths(staging, target)
                manifest = write_numeric_asset_manifest(staging, odb_path=path, asset_id=target.name,
                                                        source_identity=source, **identity)
                expected_files = json.loads(manifest.read_bytes())["files"]
                check()
                staging.rename(target)

        # The cache is a disposable copy, independent of the published asset.
        if not cache_ready:
            # Build and verify privately. A peer can publish the primary slot
            # during this copy, so recheck both the hit and the owner under lock.
            with _stage(cache_root) as temporary:
                with timed("numericStore"):
                    check()
                    copy_numeric_payload(target, temporary)
                    write_numeric_cache_metadata(
                        temporary, odb_path=path, config_snapshot=numeric_snapshot, expected_files=expected_files,
                        source_identity=source, **cache_identity,
                    )
                with cache_lock(), timed("numericStore"):
                    if cached() is None:
                        entry = source_cache_entry(primary, source, publish=True)
                        check()
                        entry.parent.mkdir(parents=True, exist_ok=True)
                        if entry.exists():
                            # Keep the rejected cache for diagnosis, outside the hit path.
                            entry.rename(temporary.parent / f"invalid-{uuid4().hex}")
                        temporary.rename(entry)
                        log("已写入持久数值缓存")
        check()
        return target
