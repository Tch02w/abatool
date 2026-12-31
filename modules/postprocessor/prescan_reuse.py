"""Reuse verified per-frame observations, never an earlier group's display limits."""

from __future__ import annotations

import json
import math
from pathlib import Path

from modules.common.io_timing import io_span

from .abaqus_scripts.selected_values import (
    contact_from_raw,
    paired_vector,
    static_sequences,
)
from .cache import (
    cache_entry_dir,
    load_json_cache,
    metadata_matches,
    prescan_config_snapshot,
    save_json_cache,
    source_cache_entry,
    stable_config_hash,
)
from .output_selection import (
    COMPONENTS,
    FIELD_SETS,
    HISTORIES,
    SHARING_COMPONENTS,
    TIME,
)
from .render_integrity import UNCUT_PILE_FIELDS, pile_comparison
from .source_identity import OdbSourceIdentity, require_odb_identity, source_matches

_DAMAGE = "PILE_CON_DAMAGET"
_VIEW_FIELDS = FIELD_SETS.keys() - {_DAMAGE, "PILE_CON_DAMAGEC"}
_SHARING = "LOAD_SHARING"
_TIMELINE_ONLY = _VIEW_FIELDS | HISTORIES | {_SHARING}
_SELECTION = {
    "scan_fields_v1",
    "load_set",
    "read_values",
    "static_ranges_v1",
    "collect_contact_v1",
}
_INVALID_CACHE = (
    ValueError,
    KeyError,
    TypeError,
    IndexError,
    AttributeError,
    OverflowError,
)


def _restore_siblings(scan, requested, loads):
    """Promote only complete numeric columns from the verified private payload."""
    columns = scan.get("load_siblings_v1")
    rows = scan.get("frame_catalog")
    restored = set()
    if not isinstance(columns, dict) or not isinstance(rows, list) or not rows:
        return restored
    for key in requested:
        values = columns.get(key)
        if not isinstance(values, list) or len(values) != len(rows):
            continue
        try:
            if not all(type(v) in (int, float) and math.isfinite(v) for v in values):
                continue
            if not any(k[:-1] == key[:-1] and _valid(scan, k) for k in loads) or any(
                key in row["load"] for row in rows
            ):
                continue
        except _INVALID_CACHE:
            continue
        for row, value in zip(rows, values, strict=True):
            row["load"][key] = value
        restored.add(key)
    return restored


def _restore_pair(scan, vector, requested, loads):
    """Only a complete vector from the same verified single-node scan can be promoted."""
    columns = scan.get("load_pair_v1")
    rows = scan.get("frame_catalog")
    if not isinstance(columns, dict) or set(columns) != set(vector) or not rows:
        return set()
    try:
        if not loads or not all(_valid(scan, key) for key in loads):
            return set()
        for key, values in columns.items():
            if (not isinstance(values, list) or len(values) != len(rows)
                    or not all(type(v) in (float, int) and math.isfinite(v) for v in values)
                    or any(key in row["load"] for row in rows)):
                return set()
    except _INVALID_CACHE:
        return set()
    for key in requested:
        for row, value in zip(rows, columns[key], strict=True):
            row["load"][key] = value
    return requested


def _restore_contact(scan, raw_keys, check_cancelled):
    """A stale inventory must not hide otherwise useful observations."""
    try:
        contact = contact_from_raw(scan, raw_keys, check_cancelled)
        if contact and _valid({**scan, "contact_history_v1": contact}, _SHARING):
            scan["contact_history_v1"] = contact
            return True
    except _INVALID_CACHE:
        pass
    return False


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
        if entry.name == exact_key or len(entry.name) != 64 or entry.name.startswith("s-"):
            continue
        try:
            meta_file = source_cache_entry(entry, source) / "cache_metadata.json"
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
            previous = {k: v for k, v in snapshot.items() if k not in _SELECTION}
            same_path = meta["odb_path"] == str(source.path)
            changed_cut = previous != common
            if changed_cut and (not same_path or pile_comparison(previous, common) != common):
                continue
            # Original complete scans did not include the longitudinal label map.
            fields = snapshot.get("scan_fields_v1")
            available = (
                {k for k in FIELD_SETS if not k.startswith("REBAR_")}
                if fields is None
                else set(fields) & FIELD_SETS.keys()
            )
            # Resolve sparse coverage only after verifying the payload. A
            # complete timeline may draw on several still selections.
            partial = snapshot.get("static_ranges_v1")
            if partial is not None:
                sparse = partial["fields"]
                if (
                    not isinstance(sparse, list)
                    or not sparse
                    or _DAMAGE in sparse
                    or not set(sparse).issubset(available)
                ):
                    continue  # Fracture diagnostics can never be sparse.
            values = set(snapshot.get("read_values", []))
            available.update(values & HISTORIES)
            raw_keys = set()
            if (
                same_path and not changed_cut and _SHARING in wanted
                and _SHARING not in values and not snapshot.get("collect_contact_v1")
                and meta.get("raw_contact_sources_v1") is True
            ):
                raw_keys = {name[2:] for name in values & HISTORIES}
                if raw_keys:
                    available.add(_SHARING)
            if (
                same_path
                and snapshot.get("collect_contact_v1") is True
                and _SHARING in values
            ):
                available.add(_SHARING)
            siblings = set()
            pair = ()
            if snapshot.get("load_set") == target["load_set"]:
                loads = values & COMPONENTS.keys()
                available.update(loads)
                vectors = {name[:-1] for name in loads}
                hints = meta.get("load_siblings_v1")
                if isinstance(hints, list):
                    siblings = {
                        key
                        for key in (wanted & COMPONENTS.keys()) - loads
                        if key[:-1] in vectors and key in hints
                    }
                if same_path and fields == []:
                    keys = paired_vector(values)
                    if keys and meta.get("load_pair_v1") == list(keys):
                        pair = keys
            useful = (available & wanted) | siblings | wanted.intersection(pair)
            if changed_cut:
                # The worker samples loads directly and clears the cut before
                # each pile range. Never merge soil bounds from a different cut.
                useful.intersection_update(UNCUT_PILE_FIELDS | COMPONENTS.keys())
                if not useful:
                    continue
            # Even a different output selection can provide a time axis,
            # but never take that shortcut across renamed or copied files.
            if useful or (same_path and wanted <= _TIMELINE_ONLY):
                candidates.append(
                    (
                        _DAMAGE in useful,
                        len(useful),
                        _SHARING in useful and not raw_keys,
                        meta_file.stat().st_mtime_ns,
                        entry.name,
                        useful,
                        partial,
                        same_path,
                        siblings,
                        pair,
                        values & COMPONENTS.keys(),
                        changed_cut,
                        raw_keys,
                    )
                )
        except (OSError, *_INVALID_CACHE):
            continue
    for candidate in sorted(candidates, reverse=True):
        (_, _, _, _, key, useful, partial, same_path, siblings, pair,
         loads, changed_cut, raw_keys) = candidate
        check_cancelled()
        if not useful or useful & wanted:
            scan = load_json_cache(
                root,
                "prescan",
                source.fingerprint,
                version,
                key,
                source_identity=source,
                verify_snapshot=True,
                check_wait=check_cancelled,
            )
            if scan is not None:
                same_file = same_path and scan.get("odb_path") == str(source.path)
                if changed_cut and not same_file:
                    continue
                if not same_file or (
                    raw_keys and _SHARING in wanted
                    and not _restore_contact(scan, raw_keys, check_cancelled)
                ):
                    useful.discard(_SHARING)
                if partial and not same_file:
                    # Preserve historical still-to-still reuse across renames.
                    # Only a verified same-file scan can supply full-range gaps.
                    limited = target.get("static_ranges_v1", {}).get("fields", ())
                    useful.difference_update(set(partial["fields"]).difference(limited))
                if pair:
                    useful.difference_update(pair)
                    if same_file and wanted.intersection(pair):
                        useful.update(_restore_pair(scan, pair, wanted.intersection(pair), loads))
                if siblings:
                    useful -= siblings
                    if same_file:
                        useful.update(_restore_siblings(scan, siblings & wanted, loads))
                    if not useful & wanted:
                        continue
                if useful or same_file:
                    yield scan, useful & wanted, partial, same_file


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
        return all(
            type(value) in (float, int) and math.isfinite(value)
            for value in (row.get("load", {}).get(name) for row in frames)
        )
    if name == _SHARING:
        contact = scan.get("contact_history_v1")
        if not isinstance(contact, dict):
            return False
        columns, rows = contact.get("columns"), contact.get("rows")
        return (
            isinstance(columns, list)
            and bool(columns)
            and all(isinstance(k, str) and k and k not in TIME for k in columns)
            and columns == sorted(set(columns))
            and isinstance(rows, list)
            and len(rows) == len(frames)
            and all(
                isinstance(row, list)
                and len(row) == len(columns)
                and any(v != "" for v in row)
                and all(
                    v == "" or (type(v) in (int, float) and math.isfinite(v))
                    for v in row
                )
                for row in rows
            )
        )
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


def _still_portions(scan, names, original, target, detection):
    """Match declared source frames to the current selection on one timeline."""
    if not original:
        return {}
    sparse = names.intersection(original["fields"])
    if not sparse:
        return {}
    if (
        original["mode"] == "auto"
        and original["override"] < 0
        and not _valid(scan, _DAMAGE)
    ):
        raise ValueError("静图缓存缺少有效的损伤判定")
    covered = frozenset(static_sequences(scan, original))
    portions = dict.fromkeys(sparse, covered)
    limited = sparse.intersection(target["fields"]) if target else set()
    if limited:
        # A pending fracture decision affects stills, never a full timeline.
        if target["mode"] == "auto" and target["override"] < 0 and not detection:
            selected = frozenset()
        else:
            selected = covered & static_sequences(
                dict(scan, auto_detection=detection), target
            )
        portions.update(dict.fromkeys(limited, selected))
    return portions


def _merge(result, scan, names, *, portions=None, continuing=()):
    """Copy only requested columns. Detection and labels travel with their source field."""
    if any(key.startswith("REBAR_") for key in names):
        labels = scan["longitudinal_labels"]
        if result.get("longitudinal_labels", labels) != labels:
            raise ValueError("纵筋单元标签不一致，请勾选“本次强制重扫”重新读取")
        result["longitudinal_labels"] = labels
    if _DAMAGE in names:
        result["auto_detection"] = scan["auto_detection"]
    if _SHARING in names:
        result["contact_history_v1"] = scan["contact_history_v1"]
    for name in names & HISTORIES:
        result.setdefault("history_samples", {})[name[2:]] = scan["history_samples"][
            name[2:]
        ]
    fields = names & FIELD_SETS.keys()
    loads = names & COMPONENTS.keys()
    portions = portions or {}
    for name in fields:
        if name in continuing and result["unavailable_fields"].get(name, {}) != scan[
            "unavailable_fields"
        ].get(name, {}):
            raise ValueError(f"{name} 缺场记录不一致，请勾选“本次强制重扫”重新读取")
        if name in scan["unavailable_fields"]:
            result["unavailable_fields"][name] = scan["unavailable_fields"][name]
    for row, source in zip(result["frame_catalog"], scan["frame_catalog"], strict=True):
        for key in fields:
            if key in portions and row["SequenceIndex"] not in portions[key]:
                continue
            if key in source["ranges"]:
                bounds = source["ranges"][key]
                if key in row["ranges"] and row["ranges"][key] != bounds:
                    raise ValueError(
                        f"{key} 同帧范围不一致，请勾选“本次强制重扫”重新读取"
                    )
                row["ranges"][key] = bounds
        if loads:
            row.setdefault("load", {}).update({k: source["load"][k] for k in loads})
        if _DAMAGE in names:
            for k in ("MaxDAMAGET", "DamageAngularCoverage", "FractureCandidate"):
                row[k] = source[k]


def _reuse(root, source, version, snapshot, key, run, log, check_cancelled):
    """Return the scan, whether no worker ran, and whether a contact table was built."""
    plan = snapshot.get("static_ranges_v1")
    wanted = set(snapshot["scan_fields_v1"])
    wanted.update(set(snapshot["read_values"]) & (COMPONENTS.keys() | HISTORIES))
    if snapshot.get("collect_contact_v1"):
        wanted.add(_SHARING)
    missing = wanted.copy()
    gaps = {}
    result = timeline = verified = None
    replayed = False
    if not wanted:
        return None, False, False
    with io_span("prescanLookup"):
        for cached, names, original, same_file in _candidates(
            root, source, version, snapshot, key, missing, check_cancelled
        ):
            # Timeline-only candidates come last. Stop after the first valid one.
            timeline_only = not names
            if timeline_only and result is not None:
                break
            try:
                times = _timeline(cached)
                if result is not None and times != timeline:
                    continue
                if not _valid_columns(cached, names, original):
                    continue
                detection = (cached if _DAMAGE in names else result or {}).get(
                    "auto_detection", {}
                )
                portions = _still_portions(cached, names, original, plan, detection)
                for name, indices in portions.items():
                    if not indices or (
                        name in gaps and not gaps[name].intersection(indices)
                    ):
                        names.discard(name)
                if not names and not timeline_only:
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
            if same_file:
                verified = times
            if timeline_only:
                break
            if _SHARING in names and cached.get("raw_contact_sources_v1"):
                replayed = True
                log("复用完整原始历程 · 按场帧时间计算荷载分担输入")
            _merge(result, cached, names, portions=portions, continuing=gaps)
            missing.difference_update(names)
            for name in names:
                if name in portions:
                    if name not in gaps:
                        gaps[name] = (
                            static_sequences(result, plan)
                            if plan and name in plan["fields"]
                            else set(range(len(timeline)))
                        )
                    gaps[name].difference_update(portions[name])
                    if gaps[name]:
                        missing.add(name)
                        continue
                gaps.pop(name, None)
            if not missing:
                break
    if result is None:
        return None, False, False
    reused = "、".join(sorted(wanted - missing))
    if not missing:
        log(f"命中预扫描缓存，按变量复用 {reused}")
        return result, True, replayed

    if gaps:
        details = "、".join(f"{k} {len(gaps[k])} 帧" for k in sorted(gaps))
        log(f"复用已扫描静图帧，仅补读缺少的范围 · {details}")
    if other := missing - gaps.keys():
        prefix = f"按变量复用 {reused}，仅补读" if reused else "另需读取"
        log(f"{prefix} {'、'.join(sorted(other))}")
    extra = run(missing, result["auto_detection"], gaps, verified)
    if _timeline(extra) != timeline:
        raise ValueError("补读帧与缓存时间轴不一致，请勾选“本次强制重扫”重新读取")
    detection = None if _DAMAGE in missing else result["auto_detection"]
    if not _valid_columns(
        extra, missing - gaps.keys(), plan, detection=detection
    ) or any(not _valid(extra, name, indices) for name, indices in gaps.items()):
        raise ValueError("预扫描补读结果不完整，请检查所选变量及可用帧")
    _merge(result, extra, missing, continuing=gaps)
    if "load_siblings_v1" in extra:
        # A supplement may also observe directions already supplied by a hit.
        siblings = {
            k: v for k, v in extra["load_siblings_v1"].items() if k not in wanted
        }
        if siblings:
            result["load_siblings_v1"] = siblings
    return result, False, replayed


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
    # Only the scan sees the six internal load components. Preserve the
    # user's selection for the numeric asset, workbook and image manifest.
    selection = payload.get("output_selection")
    sharing = bool(selection and _SHARING in selection["data"])
    if sharing:
        data = sorted(set(selection["data"]).union(SHARING_COMPONENTS))
        payload = dict(
            payload,
            output_selection=dict(selection, data=data),
            collect_contact_v1=True,
        )
    snapshot = prescan_config_snapshot(payload)
    if sharing:
        snapshot["collect_contact_v1"] = True
        required_data = {*SHARING_COMPONENTS, _SHARING} | (
            set(selection["data"]) & (COMPONENTS.keys() | HISTORIES)
        )
    key = stable_config_hash(snapshot)

    plan = snapshot.get("static_ranges_v1")

    def run(missing=None, detection=None, gaps=None, verified=None):
        check_cancelled()
        require_odb_identity(source.path, source)
        request = payload
        if plan:
            fields = set(plan["fields"])
            if missing is not None:
                fields.intersection_update(missing)
            if fields:
                policy = dict(plan, fields=sorted(fields))
                if gaps and fields.intersection(gaps):
                    policy["remaining"] = {
                        k: sorted(gaps[k]) for k in fields.intersection(gaps)
                    }
                if detection and plan["mode"] == "auto" and plan["override"] < 0:
                    before = detection.get("prefracture_sequence_index")
                    if before is not None:
                        policy["override"] = int(before)
                request = dict(payload, static_ranges_v1=policy)
        if missing is None:
            return worker(request)
        if gaps:
            complete = gaps.keys() - (plan["fields"] if plan else ())
            if complete:
                request = dict(
                    request, full_range_gaps_v1={k: sorted(gaps[k]) for k in complete}
                )
        if verified and missing <= _TIMELINE_ONLY:
            request = dict(request, verified_timeline=verified)
            if missing.intersection(HISTORIES | {_SHARING}):
                log(f"复用时间轴 · 核对 {len(verified)} 帧并补读接触历程")
        if sharing and _SHARING not in missing:
            request = dict(request, collect_contact_v1=False)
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

    scan, hit, replayed = None, False, False
    if not force:
        with io_span("prescanLookup"):
            scan = load_json_cache(
                root,
                "prescan",
                source.fingerprint,
                version,
                key,
                source_identity=source,
                verify_snapshot="scan_fields" in payload,
                check_wait=check_cancelled,
            )
            if scan is not None and (snapshot.get("scan_fields_v1") or sharing):
                try:
                    _timeline(scan)
                    if (
                        not _valid_columns(scan, set(snapshot["scan_fields_v1"]), plan)
                        or sharing
                        and (
                            scan.get("odb_path") != str(source.path)
                            or not _valid_columns(scan, required_data, None)
                        )
                    ):
                        scan = None
                except _INVALID_CACHE:
                    scan = None
        if scan is not None:
            log(f"命中预扫描缓存：{source.fingerprint[:12]}/{key[:12]}")
            scan.pop("load_siblings_v1", None)
            scan.pop("load_pair_v1", None)
            scan.pop("raw_contact_sources_v1", None)
            return scan, True
        if "scan_fields" in payload:
            scan, hit, replayed = _reuse(
                root, source, version, snapshot, key, run, log, check_cancelled
            )
    if scan is None:
        scan = run()
    check_cancelled()
    if sharing:
        _timeline(scan)
        if not _valid_columns(scan, required_data, None):
            raise ValueError("预扫描缺少荷载分担所需的加载点或接触历程")
    if snapshot.get("scan_fields_v1"):
        _timeline(scan)
        if not _valid_columns(scan, set(snapshot["scan_fields_v1"]), plan):
            raise ValueError("预扫描所选帧的范围不完整，请检查变量或强制重扫")
    # Changing direction only affects the derived force table. Keep the
    # verified contact matrix so the next direction needs no interpolation.
    if hit and not replayed:
        return scan, True
    with io_span("prescanStore"):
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
            check_wait=check_cancelled,
        )
    scan.pop("load_siblings_v1", None)
    scan.pop("raw_contact_sources_v1", None)
    pair = scan.pop("load_pair_v1", None)
    if pair and tuple(sorted(pair)) == paired_vector(snapshot.get("read_values", [])):
        label = "位移 U" if "U1" in pair else "反力 RF"
        log(f"已同时缓存加载点{label} 的三个分量，结果只导出勾选项")
    return scan, hit
