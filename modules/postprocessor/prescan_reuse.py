"""Reuse verified per-frame observations, never an earlier group's display limits."""

from __future__ import annotations

import json
import math
from pathlib import Path

from .abaqus_scripts.selected_values import static_sequences
from .cache import (
    cache_entry_dir,
    load_json_cache,
    metadata_matches,
    prescan_config_snapshot,
    save_json_cache,
    stable_config_hash,
)
from .output_selection import COMPONENTS, FIELD_SETS, HISTORIES, TIME
from .source_identity import OdbSourceIdentity, require_odb_identity, source_matches

_DAMAGE = "PILE_CON_DAMAGET"
_SELECTION = {"scan_fields_v1", "load_set", "read_values", "static_ranges_v1"}
_INVALID_CACHE = (
    ValueError,
    KeyError,
    TypeError,
    IndexError,
    AttributeError,
    OverflowError,
)


def _candidates(root, source, version, target, exact_key, wanted, check_cancelled):
    """Look at small metadata files first. Read payloads only for useful matches."""
    directory = cache_entry_dir(root, "prescan", source.fingerprint)
    try:
        entries = list(directory.iterdir())
    except OSError:
        return
    common = {k: v for k, v in target.items() if k not in _SELECTION}
    candidates = []
    for entry in entries:
        check_cancelled()
        if entry.name == exact_key or len(entry.name) != 64:
            continue
        try:
            meta_file = entry / "cache_metadata.json"
            meta = json.loads(meta_file.read_bytes())
            if not metadata_matches(
                meta,
                kind="prescan",
                content_fingerprint=source.fingerprint,
                abaqus_version=version,
                config_hash=entry.name,
            ):
                continue
            if not source_matches(meta, source) or not meta.get("payload_sha256"):
                continue
            snapshot = meta["config_snapshot"]
            if stable_config_hash(snapshot) != entry.name:
                continue
            if {k: v for k, v in snapshot.items() if k not in _SELECTION} != common:
                continue
            # Original complete scans did not include the longitudinal label map.
            fields = snapshot.get("scan_fields_v1")
            available = (
                {k for k in FIELD_SETS if not k.startswith("REBAR_")}
                if fields is None
                else set(fields) & FIELD_SETS.keys()
            )
            # A partial column is eligible only for a matching still request.
            # Other columns (including DAMAGET) remain reusable in full.
            partial = snapshot.get("static_ranges_v1")
            if partial:
                plan = target.get("static_ranges_v1", {})
                same_frames = all(
                    partial[k] == plan.get(k) for k in ("mode", "expression", "override")
                )
                allowed = set(plan["fields"]) if same_frames else set()
                available.difference_update(set(partial["fields"]) - allowed)
            values = set(snapshot.get("read_values", []))
            available.update(values & HISTORIES)
            if snapshot.get("load_set") == target["load_set"]:
                available.update(values & COMPONENTS.keys())
            useful = available & wanted
            if useful:
                candidates.append(
                    (len(useful), meta_file.stat().st_mtime_ns, entry.name, useful)
                )
        except (OSError, *_INVALID_CACHE):
            continue
    for _, _, key, useful in sorted(candidates, reverse=True):
        check_cancelled()
        if useful & wanted:
            scan = load_json_cache(
                root,
                "prescan",
                source.fingerprint,
                version,
                key,
                source_identity=source,
                verify_snapshot=True,
            )
            if scan is not None:
                yield scan, useful & wanted


def _timeline(scan):
    rows = scan["frame_catalog"]
    if not rows or not isinstance(rows, list):
        raise ValueError("预扫描没有有效帧")
    times = [tuple(row[k] for k in TIME) for row in rows]
    if any(
        t[0] != index or not all(math.isfinite(t[k]) for k in (1, 3, 4, 5, 6))
        for index, t in enumerate(times)
    ):
        raise ValueError("预扫描帧序号或时间无效")
    return times


def _valid(scan, name, required=None):
    """Account for each required frame, and validate explicit absences everywhere."""
    frames = scan["frame_catalog"]
    if name in COMPONENTS:
        return all(math.isfinite(row["load"][name]) for row in frames)
    if name in HISTORIES:
        samples = scan["history_samples"][name[2:]]
        return bool(samples) and all(
            len(s) == 5
            and s[2].upper().split()[0] == name[2:]
            and math.isfinite(s[3])
            and math.isfinite(s[4])
            for s in samples
        )
    if name.startswith("REBAR_") and not scan.get("longitudinal_labels"):
        return False
    reasons = scan["unavailable_fields"].get(name, {})
    absent = [i for indices in reasons.values() for i in indices]
    missing = set(absent)
    if len(missing) != len(absent) or not missing.issubset(range(len(frames))):
        return False
    if name == _DAMAGE:
        info = scan["auto_detection"]
        if (
            info["total_frames"] != len(frames)
            or info["evaluated_frames"] != len(frames) - len(absent)
            or "prefracture_sequence_index" not in info
            or any(
                not {
                    "MaxDAMAGET",
                    "DamageAngularCoverage",
                    "FractureCandidate",
                }.issubset(row)
                for row in frames
            )
        ):
            return False
    for index, row in enumerate(frames):
        bounds = row["ranges"].get(name)
        if index in missing:
            if bounds is not None:
                return False
        elif bounds is None and required is not None and index not in required:
            continue
        elif (
            bounds is None
            or not math.isfinite(bounds["min"])
            or not math.isfinite(bounds["max"])
            or bounds["min"] > bounds["max"]
        ):
            return False
    return True


def _valid_columns(scan, names, plan, *, detection=None):
    partial = names.intersection(plan["fields"]) if plan else set()
    required = None
    if partial:
        view = scan if detection is None else dict(scan, auto_detection=detection)
        required = static_sequences(view, plan)
    return all(_valid(scan, k, required if k in partial else None) for k in names)


def _merge(result, scan, names):
    """Copy only requested columns. Detection and labels travel with their source field."""
    if any(key.startswith("REBAR_") for key in names):
        labels = scan["longitudinal_labels"]
        if result.get("longitudinal_labels", labels) != labels:
            raise ValueError("纵筋单元标签不一致，请勾选“本次强制重扫”重新读取")
        result["longitudinal_labels"] = labels
    if _DAMAGE in names:
        result["auto_detection"] = scan["auto_detection"]
    for name in names & HISTORIES:
        result.setdefault("history_samples", {})[name[2:]] = scan["history_samples"][
            name[2:]
        ]
    fields = names & FIELD_SETS.keys()
    loads = names & COMPONENTS.keys()
    for name in fields:
        if name in scan["unavailable_fields"]:
            result["unavailable_fields"][name] = scan["unavailable_fields"][name]
    for row, source in zip(result["frame_catalog"], scan["frame_catalog"], strict=True):
        row["ranges"].update(
            {k: source["ranges"][k] for k in fields if k in source["ranges"]}
        )
        if loads:
            row.setdefault("load", {}).update({k: source["load"][k] for k in loads})
        if _DAMAGE in names:
            for k in ("MaxDAMAGET", "DamageAngularCoverage", "FractureCandidate"):
                row[k] = source[k]


def _reuse(root, source, version, snapshot, key, run, log, check_cancelled):
    plan = snapshot.get("static_ranges_v1")
    wanted = set(snapshot["scan_fields_v1"])
    wanted.update(set(snapshot["read_values"]) & (COMPONENTS.keys() | HISTORIES))
    missing = wanted.copy()
    result = timeline = None
    if not wanted:
        return None, False
    for cached, names in _candidates(
        root, source, version, snapshot, key, missing, check_cancelled
    ):
        try:
            times = _timeline(cached)
            if result is not None and times != timeline:
                continue
            if not _valid_columns(cached, names, plan):
                continue
        except _INVALID_CACHE:
            continue
        if result is None:
            timeline = times
            result = {
                "odb_path": str(source.path),
                "unavailable_fields": {},
                "auto_detection": {},
                "frame_catalog": [
                    dict(zip(TIME, t, strict=True), ranges={}) for t in timeline
                ],
            }
        _merge(result, cached, names)
        missing.difference_update(names)
        if not missing:
            break
    if result is None:
        return None, False
    reused = "、".join(sorted(wanted - missing))
    if not missing:
        log(f"命中预扫描缓存，按变量复用 {reused}")
        return result, True

    log(f"按变量复用 {reused}，仅补读 {'、'.join(sorted(missing))}")
    extra = run(missing, result["auto_detection"])
    if _timeline(extra) != timeline:
        raise ValueError("补读帧与缓存时间轴不一致，请勾选“本次强制重扫”重新读取")
    detection = None if _DAMAGE in missing else result["auto_detection"]
    if not _valid_columns(extra, missing, plan, detection=detection):
        raise ValueError("预扫描补读结果不完整，请检查所选变量及可用帧")
    _merge(result, extra, missing)
    return result, False


def prepare_prescan(
    root: Path,
    source: OdbSourceIdentity,
    version: str,
    payload: dict,
    *,
    force: bool,
    worker,
    log,
    check_cancelled,
):
    """Return (scan, fully_cached). Keep ordinary full runs on the exact-key path."""
    snapshot = prescan_config_snapshot(payload)
    key = stable_config_hash(snapshot)

    plan = snapshot.get("static_ranges_v1")

    def run(missing=None, detection=None):
        check_cancelled()
        require_odb_identity(source.path, source)
        request = payload
        if plan:
            fields = set(plan["fields"])
            if missing is not None:
                fields.intersection_update(missing)
            if fields:
                policy = dict(plan, fields=sorted(fields))
                if detection and plan["mode"] == "auto" and plan["override"] < 0:
                    before = detection.get("prefracture_sequence_index")
                    if before is not None:
                        policy["override"] = int(before)
                request = dict(payload, static_ranges_v1=policy)
        if missing is None:
            return worker(request)
        # The worker reads only raw channels from data, and CAE fields from scan_fields.
        # A channels-only supplement runs Abaqus Python without starting CAE.
        fields = sorted(missing & FIELD_SETS.keys())
        data = sorted(missing & (COMPONENTS.keys() | HISTORIES))
        return worker(
            dict(
                request,
                scan_fields=fields,
                output_selection={
                    "data": data,
                    "staticFields": fields,
                    "animationFields": [],
                },
            )
        )

    scan, hit = None, False
    if not force:
        scan = load_json_cache(
            root,
            "prescan",
            source.fingerprint,
            version,
            key,
            source_identity=source,
            verify_snapshot="scan_fields" in payload,
        )
        if scan is not None and plan:
            try:
                _timeline(scan)
                if not _valid_columns(scan, set(snapshot["scan_fields_v1"]), plan):
                    scan = None
            except _INVALID_CACHE:
                scan = None
        if scan is not None:
            log(f"命中预扫描缓存：{source.fingerprint[:12]}/{key[:12]}")
            return scan, True
        if "scan_fields" in payload:
            scan, hit = _reuse(
                root, source, version, snapshot, key, run, log, check_cancelled
            )
    if scan is None:
        scan = run()
    check_cancelled()
    if plan:
        _timeline(scan)
        if not _valid_columns(scan, set(snapshot["scan_fields_v1"]), plan):
            raise ValueError("预扫描所选帧的范围不完整，请检查变量或强制重扫")
    if hit:
        return scan, True
    save_json_cache(
        root,
        "prescan",
        source.path,
        source.fingerprint,
        version,
        scan,
        config_hash=key,
        config_snapshot=snapshot,
        source_identity=source,
    )
    return scan, False
