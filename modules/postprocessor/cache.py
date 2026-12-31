"""Persistent ODB scan and extraction cache helpers.

Cache identity is based on sampled file content rather than the file name.
This lets a renamed or copied ODB reuse completed work without hashing the
entire (potentially very large) file.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import shutil
import tempfile
from collections.abc import Callable
from contextlib import ExitStack
from pathlib import Path
from typing import Any

from modules.common.json_io import json_file_lock

from .config import save_json
from .load_sharing import SHARING_VERSION
from .numeric_integrity import (
    inventory_matches,
    numeric_inventory,
    validate_numeric_tables,
)
from .source_identity import (
    SAMPLE_SIZE,
    OdbSourceChangedError,
    OdbSourceIdentity,
    capture_odb_identity,
    require_odb_identity,
    source_matches,
    source_record,
)

CACHE_SCHEMA_VERSION = 2
NUMERIC_PIPELINE_VERSION = 3
CACHE_KINDS = ("compatibility", "initial", "prescan", "numeric", "render", "png_conversion")

# A successful current numeric extraction must expose both the element-cut
# result and the legacy interpolation result.  These contracts deliberately
# live beside the cache schema so a cache hit cannot bless a legacy directory
# merely because its top-level folders still exist.
NUMERIC_PAYLOAD_REQUIRED_CSV_COLUMNS: dict[str, tuple[str, ...]] = {
    "data/timeline_alignment.csv": (
        "SequenceIndex",
        "StepIndex",
        "StepName",
        "FrameIndex",
        "TotalTime",
    ),
    "rebar/rebar_element_stress_force_timehistory.csv": (
        "SequenceIndex",
        "InstanceName",
        "ElementLabel",
        "ElementAxialForce_TensionPositive_N",
        "ElementAxialForce_CompressionPositive_N",
    ),
    "freebody/pile_total_axial_force_time_aligned.csv": (
        "SequenceIndex",
        "Elevation_mm",
        "RebarMethod",
        "RebarSectionRule",
        "RebarInterpolationRule",
        "RebarActiveRule",
        "RebarAxial_Section_TensionPositive_N",
        "RebarAxial_Section_CompressionPositive_N",
        "RebarAxial_Interpolated_TensionPositive_N",
        "RebarAxial_Interpolated_CompressionPositive_N",
        "CrossingT3D2ElementCount",
        "CrossingT3D2WithS11Count",
        "MissingS11CrossingCount",
        "RebarSectionForceValid",
        "ExpectedLongitudinalRebarCount",
        "ExpectedLongitudinalRebarCountSource",
        "CrossingCountMatchesExpected",
        "CrossingCountValidationApplicable",
        "DuplicateCrossingCandidateCount",
        "RebarDirectionCoordinateSource",
        "RebarDirectionCOORDNodeCount",
        "RebarDirectionReferencePlusUNodeCount",
        "RebarDirectionReferenceNodeCount",
    ),
    "freebody/rebar_section_diagnostics.csv": (
        "SequenceIndex",
        "Elevation_mm",
        "RebarMethod",
        "RebarSectionRule",
        "RebarInterpolationRule",
        "RebarActiveRule",
        "RebarAxial_Section_TensionPositive_N",
        "RebarAxial_Section_CompressionPositive_N",
        "RebarAxial_Interpolated_TensionPositive_N",
        "RebarAxial_Interpolated_CompressionPositive_N",
        "CrossingT3D2ElementCount",
        "CrossingT3D2WithS11Count",
        "MissingS11CrossingCount",
        "RebarSectionForceValid",
        "ExpectedLongitudinalRebarCount",
        "ExpectedLongitudinalRebarCountSource",
        "CrossingCountMatchesExpected",
        "CrossingCountValidationApplicable",
        "DuplicateCrossingCandidateCount",
        "RebarDirectionCoordinateSource",
        "RebarDirectionCOORDNodeCount",
        "RebarDirectionReferencePlusUNodeCount",
        "RebarDirectionReferenceNodeCount",
    ),
}
NUMERIC_PAYLOAD_REQUIRED_REBAR_METADATA_FIELDS = (
    "method",
    "legacy_method",
    "element_cut_rule",
    "cut_tolerance_mm",
    "longitudinal_element_count",
)


def quick_odb_fingerprint(path: Path, sample_size: int = SAMPLE_SIZE) -> str:
    """Hash file size plus fixed head/middle/tail samples with SHA-256."""

    return capture_odb_identity(path, sample_size).fingerprint


def stable_config_hash(payload: Any) -> str:
    encoded = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def odb_file_metadata(path: Path) -> dict[str, Any]:
    source = path.resolve()
    stat = source.stat()
    return {
        "odb_path": str(source),
        "file_size": int(stat.st_size),
        "mtime_ns": int(stat.st_mtime_ns),
    }


def _load_json_mapping(path: Path) -> dict[str, Any] | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None
    return payload if isinstance(payload, dict) else None


def _csv_contract_error(
    path: Path,
    required_columns: tuple[str, ...],
    *, allow_empty: bool = False,
) -> str | None:
    if not path.is_file() or path.stat().st_size <= 0:
        return f"缺少或为空：{path}"
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            fieldnames = tuple(reader.fieldnames or ())
            missing = [name for name in required_columns if name not in fieldnames]
            if missing:
                return f"{path} 缺少列：{', '.join(missing)}"
            first_row = next(reader, None)
    except (OSError, UnicodeError, csv.Error) as error:
        return f"{path} 无法读取：{error}"
    if first_row is None and not allow_empty:
        return f"没有数值记录：{path}"
    return None


def _diagnostic_values_error(path: Path, *, unreinforced: bool = False) -> str | None:
    force_columns = (
        "RebarAxial_Section_TensionPositive_N",
        "RebarAxial_Section_CompressionPositive_N",
        "RebarAxial_Interpolated_TensionPositive_N",
        "RebarAxial_Interpolated_CompressionPositive_N",
    )
    crossing_columns = (
        "CrossingT3D2ElementCount",
        "CrossingT3D2WithS11Count",
        "MissingS11CrossingCount",
    )
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as stream:
            for row_number, row in enumerate(csv.DictReader(stream), 2):
                method = str(row.get("RebarMethod", "")).strip().casefold()
                methods = {"element_cut", "legacy_interpolation"}
                if unreinforced:
                    methods.add("not_applicable_unreinforced")
                    try:
                        if any(float(row.get(name, "")) != 0 for name in force_columns + crossing_columns):
                            return f"{path}:{row_number} 无纵筋模型含非零纵筋结果"
                    except (ValueError, TypeError):
                        return f"{path}:{row_number} 无纵筋结果不完整"
                if method not in methods:
                    return f"{path}:{row_number} 的 RebarMethod 无效"
                missing_forces = [
                    name
                    for name in force_columns
                    if str(row.get(name, "")).strip() == ""
                ]
                if missing_forces:
                    return (
                        f"{path}:{row_number} 缺少钢筋力："
                        f"{', '.join(missing_forces)}"
                    )
                section_valid = str(
                    row.get("RebarSectionForceValid", "")
                ).strip().casefold()
                if section_valid not in {"1", "true", "yes"}:
                    return f"{path}:{row_number} 的钢筋截面力无效"
                try:
                    crossing_values = {
                        name: int(float(str(row.get(name, "")).strip()))
                        for name in crossing_columns
                    }
                    duplicate_crossings = int(
                        float(
                            str(
                                row.get("DuplicateCrossingCandidateCount", "")
                            ).strip()
                        )
                    )
                except (TypeError, ValueError, OverflowError):
                    return f"{path}:{row_number} 缺少 S11 交叉诊断"
                crossing_count = crossing_values["CrossingT3D2ElementCount"]
                with_s11_count = crossing_values["CrossingT3D2WithS11Count"]
                missing_s11 = crossing_values["MissingS11CrossingCount"]
                if (
                    min(crossing_values.values()) < 0
                    or with_s11_count > crossing_count
                    or crossing_count - with_s11_count != missing_s11
                ):
                    return f"{path}:{row_number} 的 S11 交叉计数不一致"
                if missing_s11 != 0:
                    return f"{path}:{row_number} 有 {missing_s11} 个交叉单元缺少 S11"
                if duplicate_crossings != 0:
                    return (
                        f"{path}:{row_number} 有 {duplicate_crossings} 个"
                        "无法唯一归属的纵筋交叉候选"
                    )
    except (OSError, UnicodeError, csv.Error) as error:
        return f"{path} 无法读取：{error}"
    return None


def numeric_payload_validation_errors(root: Path | str) -> list[str]:
    """Return reasons why a numeric payload cannot be reused safely."""

    payload_root = Path(root)
    metadata = _load_json_mapping(payload_root / "metadata.json")
    if metadata and "selected_data" in metadata:
        error = validate_numeric_tables(payload_root, metadata)
        return [error] if error else []
    errors = section_payload_errors(payload_root)
    if metadata is None:
        errors.append(f"缺少或无法读取：{payload_root / 'metadata.json'}")
    summary_path = payload_root / "summary.xlsx"
    try:
        summary_ready = summary_path.is_file() and summary_path.stat().st_size > 0
    except OSError:
        summary_ready = False
    if not summary_ready:
        errors.append(f"缺少或为空：{summary_path}")
    if not errors and metadata is not None:
        error = validate_numeric_tables(payload_root, metadata)
        if error:
            errors.append(error)
    return errors


def section_payload_errors(payload_root: Path) -> list[str]:
    """Shared CSV and metadata contracts for full and private section runs."""
    errors: list[str] = []
    rebar_metadata = _load_json_mapping(payload_root / "rebar" / "rebar_metadata.json")
    unreinforced = bool(rebar_metadata and rebar_metadata.get("reinforcement_mode") == "none"
                        and rebar_metadata.get("longitudinal_element_count") == 0)
    for relative, columns in NUMERIC_PAYLOAD_REQUIRED_CSV_COLUMNS.items():
        path = payload_root / Path(relative)
        try:
            error = _csv_contract_error(path, columns, allow_empty=unreinforced and relative.startswith("rebar/"))
        except OSError as exc:
            error = f"{path} 无法读取：{exc}"
        if error:
            errors.append(error)
        elif relative.startswith("freebody/"):
            diagnostic_error = _diagnostic_values_error(path, unreinforced=unreinforced)
            if diagnostic_error:
                errors.append(diagnostic_error)

    rebar_metadata_path = payload_root / "rebar" / "rebar_metadata.json"
    if rebar_metadata is None:
        errors.append(f"缺少或无法读取：{rebar_metadata_path}")
    else:
        missing = [
            field
            for field in NUMERIC_PAYLOAD_REQUIRED_REBAR_METADATA_FIELDS
            if field not in rebar_metadata
        ]
        if missing:
            errors.append(
                f"{rebar_metadata_path} 缺少字段：{', '.join(missing)}"
            )

    return errors


def numeric_payload_is_valid(root: Path | str) -> bool:
    """Require current non-empty CSV and metadata contracts."""

    return not numeric_payload_validation_errors(root)


def cache_entry_dir(
    cache_root: Path,
    kind: str,
    content_fingerprint: str,
    config_hash: str = "",
) -> Path:
    path = cache_root / kind / content_fingerprint
    if config_hash:
        path /= config_hash
    return path


def source_cache_entry(entry: Path, source: OdbSourceIdentity, *, publish: bool = False) -> Path:
    """Keep the legacy slot for its first writer, even when two sources race.

    The common configuration directory remains the index for partial scans.
    A second path gets a stable sibling, independent of mtime and file ID:
    replacing the file must invalidate that slot, not expose an older fallback.
    """
    key = stable_config_hash([entry.name, os.path.normcase(str(source.path))])
    # Stay below the fingerprint for invalidation, including unkeyed entries.
    parent = entry if entry.name == source.fingerprint else entry.parent
    alternate = parent / ("s-" + key[:62])
    if alternate.is_dir():
        return alternate
    if publish:
        # Only called while holding the shared slot's publication lock.
        try:
            owner = json.loads((entry / "cache_metadata.json").read_bytes())
        except (FileNotFoundError, ValueError):
            owner = None
        path = owner.get("odb_path") if isinstance(owner, dict) else None
        if isinstance(path, str) and path and Path(path) != source.path:
            return alternate
    return entry


def invalidate_content_fingerprint(
    cache_root: Path,
    content_fingerprint: str,
) -> list[Path]:
    """Remove every known cache layer associated with one ODB fingerprint."""

    removed: list[Path] = []
    root = cache_root.resolve()
    for kind in CACHE_KINDS:
        target = root / kind / content_fingerprint
        if not target.is_dir():
            continue
        shutil.rmtree(target)
        removed.append(target)
    return removed


def cache_metadata(
    *,
    kind: str,
    odb_path: Path,
    content_fingerprint: str,
    abaqus_version: str,
    config_hash: str,
    config_snapshot: Any,
    source_identity: OdbSourceIdentity | None = None,
) -> dict[str, Any]:
    metadata = {
        "schema_version": CACHE_SCHEMA_VERSION,
        "kind": kind,
        "content_fingerprint": content_fingerprint,
        "abaqus_version": str(abaqus_version),
        "config_hash": config_hash,
        "config_snapshot": config_snapshot,
    }
    if source_identity is None:
        metadata.update(odb_file_metadata(odb_path))
    else:
        metadata.update(
            odb_path=str(source_identity.path), source_identity=source_record(source_identity),
            file_size=source_identity.size,
            mtime_ns=source_identity.mtime_ns,
        )
    if kind == "numeric":
        metadata["numeric_pipeline_version"] = NUMERIC_PIPELINE_VERSION
    return metadata


def metadata_matches(
    metadata: dict[str, Any],
    *,
    kind: str,
    content_fingerprint: str,
    abaqus_version: str,
    config_hash: str,
) -> bool:
    """Validate identity fields; mtime/path are intentionally informational."""

    if not isinstance(metadata, dict):
        return False
    try:
        schema_version = int(metadata.get("schema_version", -1))
        numeric_pipeline_version = int(
            metadata.get("numeric_pipeline_version", -1)
        )
    except (TypeError, ValueError):
        return False
    return (
        schema_version == CACHE_SCHEMA_VERSION
        and metadata.get("kind") == kind
        and metadata.get("content_fingerprint") == content_fingerprint
        and str(metadata.get("abaqus_version", "")) == str(abaqus_version)
        and metadata.get("config_hash", "") == config_hash
        and (
            kind != "numeric"
            or numeric_pipeline_version == NUMERIC_PIPELINE_VERSION
        )
    )


def load_json_cache(
    cache_root: Path,
    kind: str,
    content_fingerprint: str,
    abaqus_version: str,
    config_hash: str = "",
    *,
    source_identity: OdbSourceIdentity | None = None,
    verify_snapshot: bool = False,
    check_wait: Callable[[], None] | None = None,
) -> dict[str, Any] | None:
    primary = cache_entry_dir(cache_root, kind, content_fingerprint, config_hash)
    entry = primary
    if source_identity is not None and kind in ("initial", "prescan"):
        entry = source_cache_entry(primary, source_identity)
    metadata_path = entry / "cache_metadata.json"
    payload_path = entry / "payload.json"
    if not metadata_path.is_file() or not payload_path.is_file():
        return None
    try:
        with json_file_lock(metadata_path, check_wait=check_wait):
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            if not metadata_matches(
                metadata,
                kind=kind,
                content_fingerprint=content_fingerprint,
                abaqus_version=abaqus_version,
                config_hash=config_hash,
            ):
                return None
            if not source_matches(metadata, source_identity):
                return None
            # A private slot cannot be repopulated with another path's
            # timestamp-preserving copy, even if the sample hashes match.
            if entry != primary and Path(metadata["odb_path"]) != source_identity.path:
                return None
            if verify_snapshot and (
                not metadata.get("payload_sha256")
                or stable_config_hash(metadata.get("config_snapshot")) != config_hash
            ):
                return None
            data = payload_path.read_bytes()
            if "payload_sha256" in metadata and hashlib.sha256(data).hexdigest() != metadata["payload_sha256"]:
                return None
            payload = json.loads(data)
            return payload if isinstance(payload, dict) else None
    except (OSError, ValueError, TypeError):
        return None


def _scan_cache_unchanged(
    entry: Path, payload: dict[str, Any], metadata: dict[str, Any],
    check_wait: Callable[[], None] | None = None,
) -> bool:
    """Compare both published files, including their exact serialized content."""
    info = entry / "cache_metadata.json"
    data = entry / "payload.json"
    if not info.is_file() or not data.is_file():
        return False
    # Match save_json_mapping, including the final newline. A format change
    # simply takes the normal rewrite path. Do not copy a whole frame catalog.
    digest = hashlib.sha256()
    for part in json.JSONEncoder(ensure_ascii=False, indent=2).iterencode(payload):
        digest.update(part.encode("utf-8"))
    digest.update(b"\n")
    checksum = digest.hexdigest()
    expected = {**metadata, "payload_sha256": checksum}
    encoded = (json.dumps(expected, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    with json_file_lock(info, check_wait=check_wait):
        try:
            with info.open("rb") as stream:
                if stream.read(len(encoded) + 1) != encoded:
                    return False
            with data.open("rb") as stream:
                return hashlib.file_digest(stream, "sha256").hexdigest() == checksum
        except FileNotFoundError:
            return False


def save_json_cache(
    cache_root: Path,
    kind: str,
    odb_path: Path,
    content_fingerprint: str,
    abaqus_version: str,
    payload: dict[str, Any],
    *,
    config_hash: str = "",
    config_snapshot: Any = None,
    source_identity: OdbSourceIdentity | None = None,
    check_wait: Callable[[], None] | None = None,
) -> Path:
    entry = cache_entry_dir(cache_root, kind, content_fingerprint, config_hash)
    entry.mkdir(parents=True, exist_ok=True)
    metadata_path = entry / "cache_metadata.json"
    if source_identity is not None and source_identity.fingerprint != content_fingerprint:
        raise OdbSourceChangedError(f"ODB 文件与缓存指纹不一致：{odb_path}")
    metadata = cache_metadata(
        kind=kind,
        odb_path=odb_path,
        content_fingerprint=content_fingerprint,
        abaqus_version=abaqus_version,
        config_hash=config_hash,
        config_snapshot=config_snapshot,
        source_identity=source_identity,
    )
    if kind == "prescan":
        # A lookup hint only. Consumers verify the payload and its columns.
        for name in ("load_siblings_v1", "load_pair_v1"):
            if payload.get(name):
                metadata[name] = sorted(payload[name])
        if payload.get("raw_contact_sources_v1"):
            metadata["raw_contact_sources_v1"] = True
    scan_source = source_identity if kind in ("initial", "prescan") else None
    if scan_source is not None:
        current = source_cache_entry(entry, scan_source)
        if _scan_cache_unchanged(current, payload, metadata, check_wait):
            require_odb_identity(odb_path, scan_source)
            return current
    with tempfile.TemporaryDirectory(dir=entry, prefix=".new-") as staging:
        staged_payload = Path(staging) / "payload.json"
        staged_metadata = Path(staging) / "cache_metadata.json"
        save_json(staged_payload, payload)
        with staged_payload.open("rb") as stream:
            metadata["payload_sha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
        save_json(staged_metadata, metadata)
        with ExitStack() as locks:
            locks.enter_context(json_file_lock(metadata_path, check_wait=check_wait))
            if scan_source is not None:
                target = source_cache_entry(entry, scan_source, publish=True)
                if target != entry:
                    entry = target
                    metadata_path = entry / "cache_metadata.json"
                    locks.enter_context(json_file_lock(metadata_path, check_wait=check_wait))
            if source_identity is not None:
                require_odb_identity(odb_path, source_identity)
            elif kind in ("initial", "prescan") and quick_odb_fingerprint(odb_path) != content_fingerprint:
                raise OdbSourceChangedError(f"ODB 文件在写入缓存前发生变化：{odb_path}")
            # Readers require both files. If interrupted, leave a miss, never a
            # payload from the new release paired with the previous metadata.
            if check_wait:
                check_wait()
            metadata_path.unlink(missing_ok=True)
            staged_payload.replace(entry / "payload.json")
            staged_metadata.replace(metadata_path)
    return entry


def numeric_config_snapshot(payload: dict[str, Any]) -> dict[str, Any]:
    """Return the frozen fields that can affect extracted numeric results."""

    keys = (
        "start_step",
        "end_step",
        "frame_mode",
        "manual_sequence_expression",
        "selected_sequence_indices",
        "load_direction",
        "load_set",
        "pile_type",
        "pile_display_set",
        "pile_concrete_set",
        "pile_steel_set",
        "soil_set",
        "rebar_set",
        "reinforcement_mode",
        "longitudinal_material",
        "rebar_diameter_mm",
        "prefracture_sequence_index",
        "full_timehistory_freebody",
        "rebar_method",
        "expected_longitudinal_rebar_count",
    )
    settings = payload.get("settings", {})
    numeric_setting_keys = (
        "axial_cut_count",
        "pile_head_above_ground_mm",
        "longitudinal_orientation_threshold",
        "rebar_cut_tolerance_mm",
        "damage_threshold",
    )
    data = (payload.get("output_selection") or {}).get("data", ["FULL"])
    return {
        "numeric_pipeline_version": NUMERIC_PIPELINE_VERSION,
        # The old element-set lookup missed nodal displacement even when the
        # instance supplied it. Only reinforced section products depend on it.
        **({"rebar_node_lookup_version": 2} if payload.get("reinforcement_mode", "required") == "required"
           and {"FULL", "AXIAL", "MOMENT"}.intersection(data) else {}),
        **({"load_sharing_version": SHARING_VERSION} if "FULL" in data or "LOAD_SHARING" in data else {}),
        **{key: payload.get(key) for key in keys},
        **({"selected_data_v1": payload["output_selection"]["data"]}
           if "output_selection" in payload and payload["output_selection"]["data"] != ["FULL"] else {}),
        # Soil extrema are measured on the active XZ cut. A soil image alone
        # does not change numeric output. Old extrema keys lack this evidence.
        **({"selected_soil_section_coordinate": settings.get("soil_section_coordinate")}
           if any(field.startswith("SOIL_") for field in data) else {}),
        "settings": {
            key: settings.get(key) for key in numeric_setting_keys
        },
    }


def _static_range_plan(payload: dict[str, Any]) -> dict[str, Any]:
    """Only still-only fields may omit bounds outside the selected frames."""
    selection = payload.get("output_selection")
    mode = payload.get("frame_mode")
    if not selection or mode not in ("manual", "auto", "last"):
        return {}
    expression = payload.get("manual_sequence_expression", "") if mode == "manual" else ""
    if mode == "manual" and not expression:
        return {}
    # Even a manually selected DAMAGET still reports full fracture diagnostics.
    fields = set(selection["staticFields"]).difference(
        selection["animationFields"], selection["data"], {"PILE_CON_DAMAGET"}
    )
    if not fields:
        return {}
    return {
        "static_ranges_v1": {
            "fields": sorted(fields),
            "mode": mode,
            "expression": expression,
            "override": int(payload.get("prefracture_sequence_index", -1)),
        }
    }


def prescan_config_snapshot(payload: dict[str, Any]) -> dict[str, Any]:
    """Return inputs used by the field-range/damage prescan."""

    keys = (
        "start_step",
        "end_step",
        "pile_display_set",
        "pile_concrete_set",
        "pile_steel_set",
        "soil_set",
        "rebar_set",
        "reinforcement_mode",
        "longitudinal_material",
    )
    settings = payload.get("settings", {})
    prescan_setting_keys = (
        "longitudinal_orientation_threshold",
        "soil_section_coordinate",
        "damage_threshold",
        "damage_angular_coverage",
    )
    return {
        "prescan_pipeline_version": 2,
        **_static_range_plan(payload),
        **({"scan_fields_v1": payload["scan_fields"], "load_set": payload["load_set"],
            "read_values": payload["output_selection"]["data"]} if "scan_fields" in payload else {}),
        **{key: payload.get(key) for key in keys},
        "settings": {
            key: settings.get(key) for key in prescan_setting_keys
        },
    }


def numeric_cache_is_valid(
    entry: Path,
    *,
    content_fingerprint: str,
    abaqus_version: str,
    config_hash: str,
    source_identity: OdbSourceIdentity | None = None,
    private: bool = False,
) -> bool:
    metadata_path = entry / "cache_metadata.json"
    if not metadata_path.is_file():
        return False
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return metadata_matches(
        metadata,
        kind="numeric",
        content_fingerprint=content_fingerprint,
        abaqus_version=abaqus_version,
        config_hash=config_hash,
    ) and source_matches(metadata, source_identity) and (
        not private or source_identity is not None and Path(metadata["odb_path"]) == source_identity.path
    ) and inventory_matches(entry, metadata.get("files")) and numeric_payload_is_valid(entry)


def write_numeric_cache_metadata(
    entry: Path,
    *,
    odb_path: Path,
    content_fingerprint: str,
    abaqus_version: str,
    config_hash: str,
    config_snapshot: dict[str, Any],
    source_identity: OdbSourceIdentity | None = None,
    expected_files: dict[str, Any] | None = None,
) -> None:
    entry.mkdir(parents=True, exist_ok=True)
    metadata = cache_metadata(
        kind="numeric", odb_path=odb_path, content_fingerprint=content_fingerprint,
        abaqus_version=abaqus_version, config_hash=config_hash, config_snapshot=config_snapshot,
        source_identity=source_identity,
    )
    metadata["files"] = numeric_inventory(entry)
    if expected_files is not None and metadata["files"] != expected_files:
        raise ValueError(f"数值缓存副本与已发布清单不一致：{odb_path}")
    save_json(entry / "cache_metadata.json", metadata)


def abaqus_cache_version(defaults: dict[str, Any]) -> str:
    """Keep release and executable identity separate from the content key."""

    return "{}|{}".format(
        defaults.get("local_abaqus_release", ""),
        os.path.normcase(str(defaults.get("abaqus_command", ""))),
    )
