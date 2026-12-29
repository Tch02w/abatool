"""Publish a validated, immutable numeric edition shared by the Qt and native pipelines."""
from __future__ import annotations

import copy
import json
import re
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from modules.common.json_io import json_file_lock

from .cache import (
    NUMERIC_PIPELINE_VERSION,
    cache_entry_dir,
    numeric_cache_is_valid,
    stable_config_hash,
    write_numeric_cache_metadata,
)
from .config import save_json
from .file_attributes import ensure_windows_hidden
from .load_sharing import SHARING_VERSION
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
            save_json(path, rebase(json.loads(path.read_bytes())))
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


def prepare_numeric_asset(
    source: OdbSourceIdentity, *, payload: dict, result_root: Path, cache_root: Path,
    abaqus_version: str, numeric_hash: str, numeric_snapshot: dict,
    extract, finalize, check_cancelled, log,
) -> Path:
    """A cancelled or failed worker cannot remove an edition used by another group."""
    path, fingerprint = source.path, source.fingerprint
    base = numeric_asset_dir(result_root, path, fingerprint, numeric_hash, abaqus_version)
    identity = dict(content_fingerprint=fingerprint, numeric_config_hash=numeric_hash,
                    abaqus_version=abaqus_version)
    cache_key = stable_config_hash([numeric_hash, abaqus_version, NUMERIC_PIPELINE_VERSION, WORKBOOK_VERSION])
    entry = cache_entry_dir(cache_root, "numeric", fingerprint, cache_key)
    cache_identity = dict(content_fingerprint=fingerprint, config_hash=numeric_hash, abaqus_version=abaqus_version)

    def check():
        check_cancelled()
        require_odb_identity(path, source)

    def cached():
        return numeric_cache_is_valid(entry, source_identity=source, **cache_identity)

    def cache_lock():
        key = stable_config_hash([fingerprint, cache_key])
        return json_file_lock(cache_root / "_numeric_locks" / key, check_wait=check_cancelled)

    check()
    lock_name = stable_config_hash([str(base.parent).casefold(), base.name])
    with json_file_lock(result_root / "_numeric_locks" / lock_name, check_wait=check_cancelled):
        check()
        base.parent.mkdir(parents=True, exist_ok=True)
        if base.parent.resolve() != base.parent.absolute():
            raise ValueError(f"公共数据目录不能重定向：{base.parent}")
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
            with cache_lock():
                cache_ready = cached()
                if cache_ready:
                    copy_numeric_payload(entry, staging)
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
                save_json(config_path, config)
                check()
                log(f"提取一次 ODB 公共数值数据，配置={numeric_hash[:12]}")
                extract(config_path)
            check()
            metadata_path = staging / "metadata.json"
            metadata = json.loads(metadata_path.read_bytes())
            metadata.update(
                odb_path=str(path), numeric_cache_reused=cache_ready, content_fingerprint=fingerprint,
                numeric_config_hash=numeric_hash, result_layout_version=RESULT_LAYOUT_VERSION,
                numeric_pipeline_version=NUMERIC_PIPELINE_VERSION, comparison_group_independent=True,
            )
            save_json(metadata_path, metadata)
            finalize(staging)
            _rebase_paths(staging, target)
            write_numeric_asset_manifest(staging, odb_path=path, asset_id=target.name,
                                         source_identity=source, **identity)
            check()
            staging.rename(target)

        # The cache is a disposable copy, independent of the published asset.
        if not cache_ready:
            with cache_lock():
                if not cached():
                    with _stage(cache_root) as temporary:
                        copy_numeric_payload(target, temporary)
                        write_numeric_cache_metadata(temporary, odb_path=path, config_snapshot=numeric_snapshot,
                                                     source_identity=source, **cache_identity)
                        check()
                        entry.parent.mkdir(parents=True, exist_ok=True)
                        if entry.exists():
                            # Keep the rejected cache for diagnosis, outside the hit path.
                            entry.rename(temporary.parent / f"invalid-{uuid4().hex}")
                        temporary.rename(entry)
                        log("已写入持久数值缓存")
        check()
        return target
