import json
import os

import pytest

from modules.postprocessor import cache as cache_store
from modules.postprocessor.cache import (
    cache_entry_dir,
    prescan_config_snapshot,
    save_json_cache,
    stable_config_hash,
)
from modules.postprocessor.legends import (
    aggregate_group_animation_ranges,
    aggregate_group_ranges,
    choose_sequences,
)
from modules.postprocessor.output_selection import (
    COMPONENTS,
    SHARING_COMPONENTS,
    configure_scan,
    normalize_selection,
)
from modules.postprocessor.prescan_reuse import prepare_prescan
from modules.postprocessor.process_runner import ProcessCancelled
from modules.postprocessor.source_identity import (
    OdbSourceChangedError,
    capture_odb_identity,
)

U = "PILE_U_MAG"
S = "PILE_CON_S_MISES"
D = "PILE_CON_DAMAGET"
R = "REBAR_LONG_S11_UNDEFORMED"
M = "REBAR_LONG_S_MISES_UNDEFORMED"


def job(data=(), static=(), animated=(), **kwargs):
    payload = {
        "odb_path": "sample.odb",
        "start_step": "Load",
        "end_step": "Load",
        "frame_mode": "manual",
        "prefracture_sequence_index": -1,
        "load_set": "LOAD",
        "pile_display_set": "PILE",
        "pile_concrete_set": "CON",
        "rebar_set": "BAR",
        "settings": {"soil_section_coordinate": 2, "damage_threshold": 0.9},
        **kwargs,
    }
    if data or static or animated:
        configure_scan(
            payload,
            normalize_selection(
                {
                    "data": list(data),
                    "staticFields": list(static),
                    "animationFields": list(animated),
                }
            ),
        )
    return payload


def sample(payload):
    fields = payload.get("scan_fields", [U, S, D])
    values = payload.get("output_selection", {}).get("data", [])
    frames = []
    scan = {"frame_catalog": frames, "unavailable_fields": {}, "auto_detection": {}}
    for i in range(3):
        loads = {
            k: i + (100 if payload["load_set"] == "OTHER" else 0)
            for k in values
            if k in COMPONENTS
        }
        row = {
            "SequenceIndex": i,
            "StepIndex": 1,
            "StepName": "Load",
            "FrameIndex": i,
            "IncrementNumber": i,
            "StepTime": float(i),
            "TotalTime": float(i + 1),
            "ranges": {key: {"min": -i, "max": i + 1} for key in fields},
        }
        if loads:
            row["load"] = loads
        if D in fields:
            row.update(
                MaxDAMAGET=i,
                DamageAngularCoverage=float(i > 0),
                FractureCandidate=i > 0,
            )
        frames.append(row)
    if D in fields:
        scan["auto_detection"] = {
            "prefracture_sequence_index": 0,
            "total_frames": 3,
            "evaluated_frames": 3,
        }
    if R in fields or M in fields:
        scan["longitudinal_labels"] = {"BAR-1": [5, 6]}
    for channel in values:
        if channel.startswith("H_"):
            scan.setdefault("history_samples", {})[channel[2:]] = [
                ["Load", "Node 1", channel[2:] + " ASSEMBLY", 0.1, 8.0]
            ]
    return scan


@pytest.fixture
def cache(tmp_path):
    path = tmp_path / "sample.odb"
    path.write_bytes(b"sample")
    source = capture_odb_identity(path)
    calls, logs = [], []

    def seed(payload, scan=None):
        snapshot = prescan_config_snapshot(payload)
        return save_json_cache(
            tmp_path,
            "prescan",
            path,
            source.fingerprint,
            "2025",
            sample(payload) if scan is None else scan,
            config_hash=stable_config_hash(snapshot),
            config_snapshot=snapshot,
            source_identity=source,
        )

    def invoke(
        payload, *, force=False, version="2025", worker=sample, cancel=lambda: None
    ):
        def record(request):
            calls.append(request)
            return worker(request)

        return prepare_prescan(
            tmp_path,
            source,
            version,
            payload,
            force=force,
            worker=record,
            log=logs.append,
            check_cancelled=cancel,
        )

    return seed, invoke, calls, logs, source


def contact_scan(request):
    scan = dict(sample(request), odb_path=request["odb_path"])
    if request.get("collect_contact_v1"):
        scan["contact_history_v1"] = {
            "columns": ["KEY_1_CFN3_N"],
            "rows": [[-i] for i in range(3)],
        }
    return scan


def test_two_sources_keep_private_contact_history_when_switching_to_data_only(tmp_path):
    calls = []
    paths = [tmp_path / "主模型.odb", tmp_path / "对照模型.odb"]
    for i, path in enumerate(paths):
        path.write_bytes(b"test")
        stamp = 1_700_000_000 + i * 10
        os.utime(path, (stamp, stamp))

    def invoke(path, images, *, force=False):
        def worker(request):
            calls.append(path)
            scan = contact_scan(request)
            scan["contact_history_v1"]["rows"][1][0] = -10 - paths.index(path)
            return scan

        return prepare_prescan(
            tmp_path, capture_odb_identity(path), "2025",
            job(["H_CFN3", "LOAD_SHARING"], animated=images, odb_path=str(path)),
            force=force, worker=worker, log=lambda _: None, check_cancelled=lambda: None,
        )

    for path in paths:
        assert not invoke(path, [U, S])[1]
    for images in ([U, S], [], [U]):
        for path in reversed(paths):
            scan, hit = invoke(path, images)
            assert hit and scan["odb_path"] == str(path)
            assert scan["contact_history_v1"]["rows"][1] == [-10 - paths.index(path)]
    assert calls == paths
    assert not invoke(paths[1], [U, S], force=True)[1]
    assert all(invoke(path, [])[1] for path in paths)
    assert calls == [*paths, paths[1]]


def test_sharing_has_private_inputs_and_reuses_exact_and_partial_results(cache):
    _, invoke, calls, _, source = cache
    first = job(["H_CFN3", "LOAD_SHARING", "U1"], odb_path=str(source.path))
    original = json.dumps(first)
    scan, hit = invoke(first, worker=contact_scan)
    assert not hit and json.dumps(first) == original
    assert calls[0]["collect_contact_v1"] is True
    assert set(calls[0]["output_selection"]["data"]) == {
        *SHARING_COMPONENTS,
        "H_CFN3",
        "LOAD_SHARING",
    }
    assert invoke(first) == (scan, True)
    subset = job(["LOAD_SHARING"], odb_path=str(source.path))
    limited, hit = invoke(subset)
    assert hit and len(calls) == 1
    assert "history_samples" not in limited
    assert limited["contact_history_v1"] == scan["contact_history_v1"]
    assert set(limited["frame_catalog"][1]["load"]) == set(SHARING_COMPONENTS)
    assert not invoke(subset, force=True, worker=contact_scan)[1]
    assert len(calls) == 2 and "verified_timeline" not in calls[-1]
    assert invoke(subset)[1]
    # A different node set must reread all loads, not the contact histories.
    other, hit = invoke(dict(subset, load_set="OTHER"), worker=contact_scan)
    assert not hit and calls[-1]["collect_contact_v1"] is False
    assert set(calls[-1]["output_selection"]["data"]) == set(SHARING_COMPONENTS)
    assert "verified_timeline" not in calls[-1]
    assert other["frame_catalog"][0]["load"]["RF1"] == 100
    assert other["contact_history_v1"] == limited["contact_history_v1"]


@pytest.mark.parametrize(
    "channels", [["H_CFS3"], ["LOAD_SHARING"], ["H_CFS3", "LOAD_SHARING"]]
)
def test_only_contact_supplement_never_requests_vectors_again(cache, channels):
    _, invoke, calls, _, source = cache
    invoke(job(SHARING_COMPONENTS, odb_path=str(source.path)), worker=contact_scan)
    target = job(channels, odb_path=str(source.path))
    result, hit = invoke(target, worker=contact_scan)
    assert not hit and len(calls) == 2
    assert len(calls[-1]["verified_timeline"]) == 3
    assert calls[-1]["output_selection"]["data"] == [
        k for k in channels if k.startswith("H_")
    ]
    assert bool(calls[-1].get("collect_contact_v1")) == ("LOAD_SHARING" in channels)
    assert ("contact_history_v1" in result) == ("LOAD_SHARING" in channels)
    assert ("history_samples" in result) == ("H_CFS3" in channels)
    assert invoke(target)[1] and len(calls) == 2


@pytest.mark.parametrize(
    "error", ["missing", "width", "blank", "nan", "short", "names", "load"]
)
def test_never_publish_bad_prescan_contacts(cache, error):
    _, invoke, calls, _, source = cache

    def broken(request):
        scan = contact_scan(request)
        contact = scan["contact_history_v1"]
        if error == "missing":
            del scan["contact_history_v1"]
        elif error == "width":
            contact["rows"][1].append(2.0)
        elif error == "blank":
            contact["rows"][1] = [""]
        elif error == "nan":
            contact["rows"][1] = [float("nan")]
        elif error == "short":
            contact["rows"].pop()
        elif error == "names":
            contact["columns"] = ["StepTime"]
        else:
            del scan["frame_catalog"][1]["load"]["U2"]
        return scan

    request = job(["LOAD_SHARING"], odb_path=str(source.path))
    with pytest.raises(ValueError, match="荷载分担"):
        invoke(request, worker=broken)
    assert not invoke(request, worker=contact_scan)[1] and len(calls) == 2


@pytest.mark.parametrize("other", ["REBAR", "AXIAL", "MOMENT"])
def test_mixed_engineering_tables_read_private_channels_once(cache, other):
    _, invoke, calls, _, source = cache
    target = job([other, "LOAD_SHARING"], odb_path=str(source.path))
    original = json.dumps(target)
    scan, hit = invoke(target, worker=contact_scan)
    assert not hit and json.dumps(target) == original
    assert calls[0]["collect_contact_v1"] is True
    assert set(calls[0]["output_selection"]["data"]) == {
        other, "LOAD_SHARING", *SHARING_COMPONENTS
    }
    assert scan["contact_history_v1"]["rows"][1] == [-1]
    assert set(scan["frame_catalog"][1]["load"]) == set(SHARING_COMPONENTS)
    assert invoke(target) == (scan, True)
    assert invoke(job(["LOAD_SHARING"], odb_path=str(source.path)))[1]
    assert len(calls) == 1


def test_forced_prescan_reads_again_and_publishes_only_changed_values(
    cache, monkeypatch
):
    _, invoke, calls, _, _ = cache
    request = job(["U3", "RF3"], [U, D])
    first, hit = invoke(request)
    assert not hit
    writes = []
    save = cache_store.save_json

    def record(path, value):
        writes.append(path.name)
        save(path, value)

    def changed(payload):
        result = sample(payload)
        result["frame_catalog"][1]["load"]["RF3"] = -4.25
        return result

    monkeypatch.setattr(cache_store, "save_json", record)
    assert invoke(request, force=True) == (first, False)
    assert writes == [] and len(calls) == 2
    refreshed, hit = invoke(request, force=True, worker=changed)
    assert not hit and refreshed != first
    assert writes == ["payload.json", "cache_metadata.json"]
    assert invoke(request) == (refreshed, True)
    assert len(calls) == 3


def test_merges_two_verified_entries_and_removes_unused_fields(cache):
    seed, invoke, calls, logs, _ = cache
    seed(job(["U3", "RF3"], [U, D]))
    seed(job(["H_CFN3", "H_CFS1"], [S, R]))
    request = job(["U3", "H_CFN3"], [U], [S])
    result, hit = invoke(request)
    assert hit and not calls and "按变量复用" in logs[-1]
    assert result["auto_detection"] == {} and "longitudinal_labels" not in result
    assert set(result["history_samples"]) == {"CFN3"}
    assert result["frame_catalog"] == sample(request)["frame_catalog"]
    assert choose_sequences(result, "auto") == [2]
    jobs = [
        {
            "comparison_group": "new",
            "range_scan": result,
            "selected_sequence_indices": [1],
        }
    ]
    assert aggregate_group_ranges(jobs)["new"][U]["max"] == 2
    assert aggregate_group_animation_ranges(jobs)["new"][S]["max"] == 3


def test_prescan_cache_measurement_excludes_supplement_and_unchanged_hit(cache):
    from contextlib import contextmanager

    from modules.common.io_timing import measure_io

    seed, invoke, _, _, _ = cache
    seed(job(["U3"], [U]))
    request = job(["U3", "RF3"], [U])
    seen = []
    active = []

    @contextmanager
    def timer(name):
        active.append(name)
        seen.append(tuple(active))
        try:
            yield
        finally:
            assert active.pop() == name

    def supplement(query):
        assert not active
        return sample(query)

    with measure_io(timer):
        assert not invoke(request, worker=supplement)[1]
        assert ("prescanLookup",) in seen
        assert ("prescanStore", "fileSync") in seen
        seen.clear()
        assert invoke(request)[1]
        assert ("prescanLookup",) in seen and not any("prescanStore" in x for x in seen)
    assert not active


def test_incremental_channels_use_python_then_only_new_field_uses_cae(cache):
    seed, invoke, calls, logs, _ = cache
    seed(job(["U3"], [U]))
    request = job(["U3", "RF3", "H_CFN3"], [U])
    result, hit = invoke(request)
    assert not hit and calls[0]["scan_fields"] == []
    assert calls[0]["output_selection"]["data"] == ["H_CFN3", "RF3"]
    assert "仅补读" in logs[-1]
    assert result["frame_catalog"] == sample(request)["frame_catalog"]
    assert invoke(request) == (result, True)
    expanded = job(["U3", "RF3", "H_CFN3"], [U], [S])
    mixed, hit = invoke(expanded)
    assert not hit and len(calls) == 2 and calls[-1]["scan_fields"] == [S]
    assert not calls[-1]["output_selection"]["data"]
    assert mixed["frame_catalog"] == sample(expanded)["frame_catalog"]
    assert mixed["history_samples"] == result["history_samples"]
    assert expanded["scan_fields"] == sorted([U, S])


def test_raw_channels_cannot_cross_load_set_but_history_and_contours_can(cache):
    seed, invoke, calls, _, _ = cache
    seed(job(["U3", "H_CFN3"], [S]))
    result, hit = invoke(job(["U3", "H_CFN3"], [S], load_set="OTHER"))
    assert not hit and calls[-1]["scan_fields"] == []
    assert calls[-1]["output_selection"]["data"] == ["U3"]
    assert result["frame_catalog"][0]["load"] == {"U3": 100}


@pytest.mark.parametrize("field,mate", [("U", "RF"), ("RF", "U")])
def test_section_load_pair_is_private_and_supplements_only_contacts(cache, field, mate):
    _, invoke, calls, logs, source = cache
    first = job([field + "3", "AXIAL"], odb_path=str(source.path))

    def read(request):
        return dict(
            sample(request), odb_path=str(source.path),
            load_siblings_v1={field + "1": [9, 8, 7], field + "2": [3, 4, 5]},
            load_pair_v1={mate + str(i): [i, i + 1, i + 2] for i in range(1, 4)},
        )

    initial, hit = invoke(first, worker=read)
    assert not hit and "load_pair_v1" not in initial
    assert any(f"{mate} 的三个分量" in message and "只导出勾选项" in message for message in logs)
    assert invoke(first) == (initial, True)
    result, hit = invoke(job([mate + "1"]))
    assert hit and "load_pair_v1" not in result
    assert [r["load"] for r in result["frame_catalog"]] == [{mate + "1": i} for i in (1, 2, 3)]
    target = job(["AXIAL", "LOAD_SHARING", "H_CFN3"], odb_path=str(source.path))
    mixed, hit = invoke(target, worker=contact_scan)
    assert not hit and len(calls) == 2
    assert calls[-1]["output_selection"]["data"] == ["H_CFN3"]
    assert calls[-1]["collect_contact_v1"] and len(calls[-1]["verified_timeline"]) == 3
    assert mixed["frame_catalog"][2]["load"][mate + "3"] == 5
    assert mixed["frame_catalog"][1]["load"][field + "1"] == 8
    assert "load_pair_v1" not in mixed
    assert invoke(target) == (mixed, True)
    assert not invoke(target, force=True, worker=contact_scan)[1]
    assert "verified_timeline" not in calls[-1]
    assert set(SHARING_COMPONENTS) <= set(calls[-1]["output_selection"]["data"])


@pytest.mark.parametrize("defect", [
    "steps", "path", "node", "legacy", "partial", "short", "nan", "bool", "duplicate",
    "unrequested", "no_parent", "image", "digest", "version",
])
def test_untrusted_or_incomplete_pair_requires_new_read(cache, defect):
    seed, invoke, calls, _, source = cache
    first = job(["U1"] if defect == "unrequested" else ["U1", "MOMENT"],
                static=[S] if defect == "image" else [])
    target = job(["RF3"])
    scan = dict(sample(first), odb_path=str(source.path))
    pair = {f"RF{i}": [1, 2, 3] for i in range(1, 4)}
    if defect == "steps":
        target["start_step"] = "Other"
    elif defect == "path":
        scan["odb_path"] = "renamed.odb"
    elif defect == "node":
        target["load_set"] = "OTHER"
    elif defect == "partial":
        del pair["RF1"]
    elif defect in {"bool", "nan", "short"}:
        pair["RF2"] = {"bool": [False, 1, 2], "nan": [0, float("nan"), 2], "short": [1, 2]}[defect]
    elif defect == "duplicate":
        scan["frame_catalog"][1]["load"]["RF1"] = 0
    elif defect == "no_parent":
        del scan["frame_catalog"][0]["load"]["U1"]
    if defect != "legacy":
        scan["load_pair_v1"] = pair
    entry = seed(first, scan)
    if defect == "digest":
        (entry / "payload.json").write_text("{}", encoding="utf-8")
    result, hit = invoke(target, version="2024" if defect == "version" else "2025")
    assert not hit and len(calls) == 1
    assert calls[0]["output_selection"]["data"] == ["RF3"]
    assert result["frame_catalog"] == sample(target)["frame_catalog"]


def test_cached_vector_directions_are_private_even_on_exact_hit(cache):
    _, invoke, calls, _, source = cache
    first = job(["U1", "RF1"], [S])

    def read(request):
        return dict(
            sample(request),
            odb_path=str(source.path),
            load_siblings_v1={"U3": [0, -1, 2.5], "RF2": [2, 3, 4]},
        )

    initial, hit = invoke(first, worker=read)
    assert not hit and "load_siblings_v1" not in initial
    assert invoke(first) == (initial, True)
    result, hit = invoke(job(["U3", "RF2"], [S]))
    assert hit and len(calls) == 1 and "load_siblings_v1" not in result
    assert [row["load"] for row in result["frame_catalog"]] == [
        {"U3": x, "RF2": y} for x, y in [(0, 2), (-1, 3), (2.5, 4)]
    ]
    assert invoke(job(["U3"], [S]), force=True)[1] is False


def test_vector_supplement_only_reads_missing_field_and_saves_its_directions(cache):
    seed, invoke, calls, _, source = cache
    a = job(["U1"])
    seed(
        a,
        dict(sample(a), odb_path=str(source.path), load_siblings_v1={"U2": [0, 1, 2]}),
    )

    def read(request):
        return dict(
            sample(request),
            odb_path=str(source.path),
            load_siblings_v1={"RF2": [0, 1, 2], "RF3": [-1, -2, -3]},
        )

    request = job(["U2", "RF1"])
    combined, hit = invoke(request, worker=read)
    assert not hit and calls[0]["output_selection"]["data"] == ["RF1"]
    assert combined["frame_catalog"] == sample(request)["frame_catalog"]
    assert "load_siblings_v1" not in combined
    third, hit = invoke(job(["U1", "RF3"]))
    assert hit and len(calls) == 1
    assert third["frame_catalog"][2]["load"] == {"U1": 2, "RF3": -3}


@pytest.mark.parametrize(
    "defect",
    [
        "set",
        "field",
        "path",
        "digest",
        "hint",
        "legacy",
        "parent",
        "steps",
        "short",
        "long",
        "bool",
        "text",
        "nan",
        "duplicate",
        "mapping",
    ],
)
def test_invalid_or_unrelated_vector_cache_falls_back_to_real_read(cache, defect):
    seed, invoke, calls, _, source = cache
    a = job(["RF1" if defect == "field" else "U1"])
    options = {"set": {"load_set": "OTHER"}, "steps": {"end_step": "Other"}}
    request = job(["U3"], **options.get(defect, {}))
    bad = {
        "short": [1, 2],
        "long": [1, 2, 3, 4],
        "bool": [1, True, 3],
        "text": [1, "2", 3],
        "nan": [1, float("nan"), 3],
        "mapping": {"1": 42},
    }
    scan = dict(sample(a), odb_path=str(source.path))
    if defect not in {"hint", "legacy"}:
        scan["load_siblings_v1"] = {"U3": bad.get(defect, [40, 41, 42])}
    if defect == "path":
        scan["odb_path"] = "other.odb"
    if defect == "parent":
        scan["frame_catalog"][0]["load"].clear()
    if defect == "duplicate":
        scan["frame_catalog"][0]["load"]["U3"] = 99
    folder = seed(a, scan)
    if defect == "hint":
        path = folder / "cache_metadata.json"
        path.write_text(
            json.dumps(dict(json.loads(path.read_bytes()), load_siblings_v1=["U3"]))
        )
    if defect == "digest":
        (folder / "payload.json").write_text(json.dumps(scan) + " ")
    result, hit = invoke(request)
    assert not hit and calls == [request] and result == sample(request)


def test_original_catalog_can_supply_ranges_but_not_rebar_labels(cache):
    seed, invoke, calls, _, _ = cache
    seed(job())
    result, hit = invoke(job(static=[U], frame_mode="auto"))
    assert hit and not calls
    assert choose_sequences(result, "auto") == [0, 2]
    assert set(result["frame_catalog"][0]["ranges"]) == {U, D}
    result, hit = invoke(job(static=[R, U]))
    assert not hit and calls[-1]["scan_fields"] == [R]
    assert result["longitudinal_labels"] == {"BAR-1": [5, 6]}


def test_absence_is_preserved_and_not_promoted_to_zero(cache):
    seed, invoke, calls, _, _ = cache
    original = job(static=[U, S])
    scan = sample(original)
    del scan["frame_catalog"][0]["ranges"][U]
    scan["unavailable_fields"] = {U: {"field_absent": [0]}}
    seed(original, scan)
    result, hit = invoke(job(animated=[U]))
    assert hit and not calls
    assert result["frame_catalog"][0]["ranges"] == {}
    assert result["unavailable_fields"] == scan["unavailable_fields"]


@pytest.mark.parametrize("cached_second", [True, False])
def test_conflicting_longitudinal_label_maps_are_never_combined(cache, cached_second):
    seed, invoke, _, _, _ = cache
    seed(job(static=[R]))

    def different(request):
        scan = sample(request)
        scan["longitudinal_labels"] = {"BAR-1": [7]}
        return scan

    if cached_second:
        request = job(static=[M])
        seed(request, different(request))
    with pytest.raises(ValueError, match="纵筋单元标签"):
        invoke(job(static=[R, M]), worker=different)


@pytest.mark.parametrize("key", ["payload_sha256", "config_snapshot"])
def test_exact_custom_entry_also_requires_integrity_evidence(cache, key):
    seed, invoke, calls, _, _ = cache
    request = job(["U3"], [U])
    meta = seed(request) / "cache_metadata.json"
    metadata = json.loads(meta.read_bytes())
    del metadata[key]
    meta.write_text(json.dumps(metadata), encoding="utf8")
    result, hit = invoke(request)
    assert not hit and calls == [request] and result == sample(request)


def test_changed_cut_reads_only_soil_and_keeps_current_extrema(cache):
    seed, invoke, calls, _, source = cache
    soil = "SOIL_S33_XZ"
    old = job(["U3", "RF3", soil], [U, soil], [U, soil], soil_set="SOIL")
    seed(old, dict(sample(old), odb_path=str(source.path)))
    request = dict(old, settings=dict(old["settings"], soil_section_coordinate=10))

    def fresh(payload):
        result = sample(payload)
        for row in result["frame_catalog"]:
            row["ranges"][soil] = {"min": -100, "max": 100}
        return result

    result, hit = invoke(request, worker=fresh)
    assert not hit and len(calls) == 1
    assert calls[0]["scan_fields"] == [soil]
    assert calls[0]["output_selection"]["data"] == []
    assert calls[0]["settings"]["soil_section_coordinate"] == 10
    assert result["frame_catalog"] == fresh(request)["frame_catalog"]
    assert invoke(request, worker=pytest.fail) == (result, True)
    assert invoke(old, worker=pytest.fail)[0]["frame_catalog"] == sample(old)["frame_catalog"]


@pytest.mark.parametrize("change", ["cut", "other", "path", "unknown", "force", "rebar"])
def test_changed_cut_is_limited_to_verified_pile_and_load_columns(cache, change):
    seed, invoke, calls, _, source = cache
    fields = [U, S, D, "PILE_CON_DAMAGEC", "PILE_STEEL_S_MISES"]
    if change == "rebar":
        fields.append(R)
    old = job(["U3", "RF3"], fields, fields, pile_steel_set="STEEL")
    if change == "unknown":
        del old["settings"]["soil_section_coordinate"]
    seed(old, dict(sample(old), odb_path="other.odb" if change == "path" else str(source.path)))
    request = dict(old, settings=dict(old["settings"], soil_section_coordinate=10))
    if change == "other":
        request["settings"]["damage_threshold"] = 0.8
    result, hit = invoke(request, force=change == "force")
    assert hit == (change == "cut")
    if hit:
        assert not calls
    elif change == "rebar":
        assert len(calls) == 1 and calls[0]["scan_fields"] == [R]
        assert result["longitudinal_labels"] == sample(request)["longitudinal_labels"]
    else:
        assert calls == [request]
    assert result["frame_catalog"] == sample(request)["frame_catalog"]
    assert result["auto_detection"] == sample(request)["auto_detection"]


@pytest.mark.parametrize(
    "change",
    ["version", "start_step", "pile_display_set", "settings", "force", "legacy"],
)
def test_new_context_and_forced_scan_bypass_reuse(cache, change):
    seed, invoke, calls, _, _ = cache
    seed(job(["RF3"], [U, S]))
    request = job(static=[U]) if change != "legacy" else job()
    if change in ("start_step", "pile_display_set"):
        request[change] = "DIFFERENT"
    if change == "settings":
        request["settings"]["damage_threshold"] = 0.8
    result, hit = invoke(
        request,
        version="2026" if change == "version" else "2025",
        force=change == "force",
    )
    assert not hit and calls == [request] and result == sample(request)


@pytest.mark.parametrize(
    "defect",
    ["digest", "source", "snapshot", "truncated", "missing_row", "nan", "conflict"],
)
def test_bad_sibling_never_supplies_data(cache, defect):
    seed, invoke, calls, _, _ = cache
    original = job(["RF3"], [U, S])
    scan = sample(original)
    if defect == "missing_row":
        del scan["frame_catalog"][0]["ranges"][U]
    if defect == "nan":
        scan["frame_catalog"][1]["ranges"][U]["min"] = float("nan")
    if defect == "conflict":
        scan["unavailable_fields"] = {U: {"field_absent": [0]}}
    folder = seed(original, scan)
    meta = folder / "cache_metadata.json"
    metadata = json.loads(meta.read_bytes())
    if defect == "digest":
        metadata.pop("payload_sha256")
    if defect == "source":
        metadata["source_identity"]["mtime_ns"] += 1
    if defect == "snapshot":
        metadata["config_snapshot"]["read_values"] = []
    if defect == "truncated":
        (folder / "payload.json").write_bytes(b"{")
    meta.write_text(json.dumps(metadata), encoding="utf8")
    request = job(static=[U])
    _, hit = invoke(request)
    assert not hit and calls == [request]


@pytest.mark.parametrize(
    "mismatch", ["StepName", "IncrementNumber", "FrameIndex", "TotalTime", "StepTime"]
)
def test_mismatched_supplement_cannot_be_published(cache, mismatch):
    seed, invoke, _, _, source = cache
    seed(job(["RF3"], [U]))

    def changed(request):
        result = sample(request)
        result["frame_catalog"][1][mismatch] = (
            "Different" if mismatch == "StepName" else 20
        )
        return result

    payload = job(["RF3"], [U, S])
    with pytest.raises(ValueError, match="时间轴"):
        invoke(payload, worker=changed)
    folder = cache_entry_dir(
        source.path.parent,
        "prescan",
        source.fingerprint,
        stable_config_hash(prescan_config_snapshot(payload)),
    )
    assert not (folder / "cache_metadata.json").exists()


def test_cancel_and_source_change_prevent_publication(cache):
    seed, invoke, calls, _, source = cache
    seed(job(["RF3"], [U]))

    def cancel():
        raise ProcessCancelled("cancel")

    with pytest.raises(ProcessCancelled):
        invoke(job(["RF3"], [U, S]), cancel=cancel)
    assert not calls

    def overwrite(request):
        source.path.write_bytes(b"other")
        return sample(request)

    with pytest.raises(OdbSourceChangedError):
        invoke(job(["RF3"], [U, S]), worker=overwrite)


def limited_sample(request):
    scan = sample(request)
    plan = request.get("static_ranges_v1")
    if plan:
        selected = choose_sequences(
            scan,
            plan["mode"],
            plan["expression"],
            prefracture_override=plan["override"],
        )
        for row in scan["frame_catalog"]:
            for name in plan["fields"]:
                needed = plan.get("remaining", {}).get(name, selected)
                if row["SequenceIndex"] not in needed:
                    del row["ranges"][name]
    for name, needed in request.get("full_range_gaps_v1", {}).items():
        for row in scan["frame_catalog"]:
            if row["SequenceIndex"] not in needed:
                del row["ranges"][name]
    return scan


def still(expression, fields=(S,)):
    return job(static=fields, manual_sequence_expression=expression)


def test_subset_and_union_use_actual_frame_ids_and_current_legend(cache):
    _, invoke, calls, _, _ = cache
    invoke(still("2-1"), worker=limited_sample)
    invoke(still("0"), worker=limited_sample)
    for expression in ("1", "1，2,2", "0,2", "0-2"):
        request = still(expression)
        result, hit = invoke(request, worker=limited_sample)
        assert hit and len(calls) == 2
        selected = choose_sequences(result, "manual", expression)
        assert [
            i for i, row in enumerate(result["frame_catalog"]) if S in row["ranges"]
        ] == selected
        jobs = [
            {
                "comparison_group": "new",
                "selected_sequence_indices": selected,
                "range_scan": result,
            }
        ]
        limits = aggregate_group_ranges(jobs)["new"][S]
        assert (limits["min"], limits["max"]) == (-max(selected), max(selected) + 1)


def test_different_missing_frames_share_one_supplement_and_publish_full_result(cache):
    _, invoke, calls, logs, _ = cache
    invoke(still("0,1"), worker=limited_sample)
    invoke(still("1,2", [U]), worker=limited_sample)
    request = still("0-2", [S, U, R])
    combined, hit = invoke(request, worker=limited_sample)
    assert not hit and len(calls) == 3
    assert calls[-1]["static_ranges_v1"]["remaining"] == {S: [2], U: [0]}
    assert any("补读缺少的范围" in line for line in logs)
    assert combined["frame_catalog"] == sample(request)["frame_catalog"]
    assert invoke(request) == (combined, True)
    assert invoke(still("2"), force=True, worker=limited_sample)[1] is False
    assert "remaining" not in calls[-1]["static_ranges_v1"]


@pytest.mark.parametrize("request_kind", ["extra", "more", "disjoint", "animation"])
def test_only_verified_frame_metadata_reaches_the_cae_supplement(cache, request_kind):
    seed, invoke, calls, _, source = cache
    initial = still("0,1")
    scan = sample(initial)
    scan["odb_path"] = str(source.path)
    seed(initial, scan)
    target = {
        "extra": still("0,1", [S, U]),
        "more": still("1,2"),
        "disjoint": still("0,1", [U]),
        "animation": job(animated=[S]),
    }[request_kind]
    result, hit = invoke(target, worker=limited_sample)
    assert not hit and len(calls) == 1
    assert calls[0]["verified_timeline"] == [
        (i, 1, "Load", i, i, float(i), float(i + 1)) for i in range(3)
    ]
    assert "verified_timeline" not in target
    if request_kind == "animation":
        assert all(S in row["ranges"] for row in result["frame_catalog"])
    if request_kind == "disjoint":
        assert not any(S in row["ranges"] for row in result["frame_catalog"])
    assert invoke(target)[1] and len(calls) == 1


@pytest.mark.parametrize(
    "change", ["path", "damage", "compression", "loads", "force", "digest"]
)
def test_no_cached_timeline_for_other_sources_or_raw_reads(cache, change):
    seed, invoke, calls, _, source = cache
    initial = still("0,1")
    scan = sample(initial)
    scan["odb_path"] = str(
        source.path if change != "path" else source.path.with_name("copy.odb")
    )
    directory = seed(initial, scan)
    if change == "digest":
        with (directory / "payload.json").open("ab") as stream:
            stream.write(b" ")
    request = {
        "damage": job(animated=[D]),
        "compression": job(animated=["PILE_CON_DAMAGEC"]),
        "loads": job(["U1"], [S, U], manual_sequence_expression="0,1"),
    }.get(change, still("0,1", [S, U]))
    assert not invoke(request, force=change == "force")[1]
    assert len(calls) == 1 and "verified_timeline" not in calls[0]


def test_auto_reuse_requires_verified_damage_or_explicit_override(cache):
    _, invoke, calls, _, _ = cache
    invoke(still("0,2"), worker=limited_sample)
    explicit = job(static=[S], frame_mode="auto", prefracture_sequence_index=0)
    assert invoke(explicit, worker=limited_sample)[1]
    automatic = job(static=[S], frame_mode="auto")
    assert not invoke(automatic, worker=limited_sample)[1]
    assert set(calls[-1]["scan_fields"]) == {D, S}
    invoke(still("1-2", [U]), worker=limited_sample)
    result, hit = invoke(job(static=[U], frame_mode="auto"), worker=limited_sample)
    assert not hit and calls[-1]["static_ranges_v1"]["remaining"] == {U: [0]}
    assert result["auto_detection"]["prefracture_sequence_index"] == 0
    assert [
        i for i, row in enumerate(result["frame_catalog"]) if U in row["ranges"]
    ] == [0, 2]


@pytest.mark.parametrize("defect", ["missing", "nan", "absence", "overlap", "timeline"])
def test_broken_frame_supplement_is_not_published(cache, defect):
    _, invoke, calls, _, _ = cache
    invoke(still("1"), worker=limited_sample)

    def broken(request):
        scan = limited_sample(request)
        frames = scan["frame_catalog"]
        if defect == "missing":
            del frames[2]["ranges"][S]
        elif defect == "nan":
            frames[2]["ranges"][S]["min"] = float("nan")
        elif defect == "absence":
            scan["unavailable_fields"][S] = {"field_absent": [0]}
        elif defect == "overlap":
            frames[1]["ranges"][S] = {"min": 0, "max": 100}
        else:
            frames[2]["StepTime"] = 999
        return scan

    with pytest.raises(ValueError, match="不一致|不完整"):
        invoke(still("1-2"), worker=broken)
    _, hit = invoke(still("1-2"), worker=limited_sample)
    assert not hit and len(calls) == 3


def test_unbound_partial_scan_keeps_absences_but_cannot_supply_full_animation(cache):
    seed, invoke, calls, _, _ = cache
    request = still("0-2")
    scan = sample(request)
    del scan["frame_catalog"][1]["ranges"][S]
    scan["unavailable_fields"][S] = {"field_absent": [1]}
    seed(request, scan)
    reduced, hit = invoke(still("1,2"))
    assert hit and reduced["unavailable_fields"] == scan["unavailable_fields"]
    assert [row["ranges"] for row in reduced["frame_catalog"]][:2] == [{}, {}]
    assert not invoke(job(animated=[S]), worker=lambda _: scan)[1]
    assert len(calls) == 1


@pytest.mark.parametrize("mode", ["animation", "extrema", "all"])
def test_promote_still_intervals_only_with_proven_complete_coverage(cache, mode):
    seed, invoke, calls, _, source = cache
    for frames in ("0,1", "2"):
        request = still(frames)
        scan = limited_sample(request)
        scan["odb_path"] = str(source.path)
        seed(request, scan)
    target = {
        "animation": job(animated=[S]),
        "extrema": job([S]),
        "all": job(static=[S], frame_mode="all"),
    }[mode]
    result, hit = invoke(target, worker=limited_sample)
    assert hit and not calls
    assert result["frame_catalog"] == sample(target)["frame_catalog"]
    assert invoke(target, force=True, worker=limited_sample)[1] is False
    assert len(calls) == 1 and "full_range_gaps_v1" not in calls[0]


def test_mixed_still_and_animation_fill_different_holes_in_one_worker(cache):
    seed, invoke, calls, _, source = cache
    for frames, field in [("0", S), ("1,2", U), ("1", R)]:
        request = still(frames, [field])
        seed(request, dict(limited_sample(request), odb_path=str(source.path)))
    target = job([U], [R, S], [S], manual_sequence_expression="1,2")
    result, hit = invoke(target, worker=limited_sample)
    assert not hit and len(calls) == 1
    assert calls[0]["full_range_gaps_v1"] == {S: [1, 2], U: [0]}
    assert calls[0]["static_ranges_v1"]["remaining"] == {R: [2]}
    assert (
        result["frame_catalog"]
        == limited_sample(
            dict(
                target,
                static_ranges_v1=prescan_config_snapshot(target)["static_ranges_v1"],
            )
        )["frame_catalog"]
    )
    assert "full_range_gaps_v1" not in target
    assert invoke(target) == (result, True)


def test_auto_still_without_detection_does_not_limit_an_animation(cache):
    seed, invoke, calls, _, source = cache
    initial = still("1", [U, S])
    seed(initial, dict(limited_sample(initial), odb_path=str(source.path)))
    result, hit = invoke(
        job(static=[U], animated=[S], frame_mode="auto"), worker=limited_sample
    )
    assert not hit and calls[0]["full_range_gaps_v1"] == {S: [0, 2]}
    assert "verified_timeline" not in calls[0]
    assert "remaining" not in calls[0]["static_ranges_v1"]
    assert all(S in row["ranges"] for row in result["frame_catalog"])
    assert [
        i for i, row in enumerate(result["frame_catalog"]) if U in row["ranges"]
    ] == [0, 2]


def test_full_animation_keeps_actual_absences_and_ignores_undeclared_bounds(cache):
    seed, invoke, calls, _, source = cache
    request = still("0,1")
    cached = sample(request)
    cached["odb_path"] = str(source.path)
    del cached["frame_catalog"][1]["ranges"][S]
    cached["frame_catalog"][2]["ranges"][S]["max"] = 900
    cached["unavailable_fields"][S] = {"field_absent": [1]}
    seed(request, cached)

    def supplement(payload):
        scan = limited_sample(payload)
        scan["unavailable_fields"][S] = {"field_absent": [1]}
        return scan

    result, hit = invoke(job(animated=[S]), worker=supplement)
    assert not hit and calls[0]["full_range_gaps_v1"] == {S: [2]}
    assert result["unavailable_fields"] == cached["unavailable_fields"]
    assert result["frame_catalog"][1]["ranges"] == {}
    assert result["frame_catalog"][2]["ranges"][S]["max"] == 3


@pytest.mark.parametrize("change", ["missing", "time", "absence", "bounds", "cancel"])
def test_rejected_animation_supplement_cannot_become_a_complete_cache_hit(
    cache, change
):
    seed, invoke, calls, _, source = cache
    request = still("0-1")
    seed(request, dict(limited_sample(request), odb_path=str(source.path)))

    def bad(payload):
        scan = limited_sample(payload)
        rows = scan["frame_catalog"]
        if change == "missing":
            del rows[2]["ranges"][S]
        if change == "time":
            rows[0]["IncrementNumber"] += 1
        if change == "absence":
            scan["unavailable_fields"][S] = {"field_absent": [1]}
        if change == "bounds":
            rows[0]["ranges"][S] = {"min": 0, "max": 23}
        if change == "cancel":
            raise ProcessCancelled("cancel")
        return scan

    target = job(animated=[S])
    with pytest.raises(ProcessCancelled if change == "cancel" else ValueError):
        invoke(target, worker=bad)
    repaired, hit = invoke(target, worker=limited_sample)
    assert not hit and len(calls) == 2
    assert repaired["frame_catalog"] == sample(target)["frame_catalog"]


@pytest.mark.parametrize("invalid", [[], [D], [[S]], [S, U], S])
def test_unusable_still_fields_metadata_falls_back_to_a_full_read(cache, invalid):
    _, invoke, calls, _, source = cache
    request = still("0,1")
    snapshot = prescan_config_snapshot(request)
    snapshot["static_ranges_v1"]["fields"] = invalid
    save_json_cache(
        source.path.parent,
        "prescan",
        source.path,
        source.fingerprint,
        "2025",
        sample(request),
        config_hash=stable_config_hash(snapshot),
        config_snapshot=snapshot,
        source_identity=source,
    )
    target = job(animated=[S])
    result, hit = invoke(target, worker=limited_sample)
    assert not hit and calls == [target] and result == sample(target)


def test_malformed_full_cache_entry_cannot_hide_a_gap(cache):
    seed, invoke, calls, _, _ = cache
    request = job(animated=[S])
    bad = sample(request)
    del bad["frame_catalog"][1]["ranges"][S]
    seed(request, bad)
    result, hit = invoke(request, worker=limited_sample)
    assert not hit and len(calls) == 1
    assert result["frame_catalog"] == sample(request)["frame_catalog"]
    assert invoke(request) == (result, True)


def test_partial_candidate_must_prove_its_own_selection_and_ignore_extra_bounds(cache):
    seed, invoke, calls, _, _ = cache
    request = still("0,1")
    broken = sample(request)
    del broken["frame_catalog"][0]["ranges"][S]
    seed(request, broken)
    # Frame 1 itself is valid, but this entry does not cover its own request.
    assert not invoke(still("1"), worker=limited_sample)[1]
    seed(request, sample(request))
    # A bound outside the declared selection cannot extend the coverage.
    assert not invoke(still("2"), worker=limited_sample)[1]
    assert len(calls) == 2


def test_cross_batch_stills_reject_conflicting_frame_ranges(cache):
    seed, invoke, _, _, _ = cache
    seed(still("0,1"))
    request = still("1,2")
    changed = sample(request)
    changed["frame_catalog"][1]["ranges"][S]["max"] = 2000
    seed(request, changed)
    with pytest.raises(ValueError, match="同帧范围不一致"):
        invoke(still("0-2"))


def test_last_still_uses_no_implicit_damage_and_cannot_truncate_animation(cache):
    _, invoke, calls, _, source = cache

    def scan(request):
        return dict(limited_sample(request), odb_path=str(source.path))

    request = job(static=[U], frame_mode="last")
    result, hit = invoke(request, worker=scan)
    assert not hit and calls[-1]["scan_fields"] == [U]
    assert calls[-1]["static_ranges_v1"]["mode"] == "last"
    assert [U in r["ranges"] for r in result["frame_catalog"]] == [False, False, True]
    assert invoke(still("2", [U]))[1] and len(calls) == 1
    result, hit = invoke(job(static=[U], animated=[U], frame_mode="last"), worker=scan)
    assert not hit and len(calls) == 2 and calls[-1]["full_range_gaps_v1"] == {U: [0, 1]}
    assert all(U in row["ranges"] for row in result["frame_catalog"])
    _, hit = invoke(job(static=[U], animated=[U], frame_mode="auto"), worker=scan)
    assert not hit and calls[-1]["scan_fields"] == [D]


def test_only_still_fields_skip_unselected_ranges(cache):
    _, invoke, calls, _, _ = cache
    request = job([U], [U, S, D, R], [R], manual_sequence_expression="2,1")
    result, hit = invoke(request, worker=limited_sample)
    assert not hit and calls[-1]["static_ranges_v1"]["fields"] == [S]
    assert set(result["frame_catalog"][0]["ranges"]) == {U, D, R}
    assert all(set(row["ranges"]) == {U, S, D, R} for row in result["frame_catalog"][1:])
    assert invoke(request) == (result, True) and len(calls) == 1
    assert "static_ranges_v1" not in prescan_config_snapshot(job(static=[S], frame_mode="all"))


@pytest.mark.parametrize("change", ["data", "animation", "frames", "all", "auto"])
def test_limited_cache_cannot_hide_unscanned_values(cache, change):
    _, invoke, calls, _, _ = cache
    invoke(job([U], [S], manual_sequence_expression="2"), worker=limited_sample)
    request = {
        "data": job([U, S]),
        "animation": job([U], [S], [S], manual_sequence_expression="2"),
        "frames": job([U], [S], manual_sequence_expression="1,2"),
        "all": job([U], [S], frame_mode="all"),
        "auto": job([U], [S], frame_mode="auto"),
    }[change]
    result, hit = invoke(request, worker=limited_sample)
    assert not hit and len(calls) == 2
    assert set(calls[-1]["scan_fields"]) == ({S, D} if change == "auto" else {S})
    assert [i for i, row in enumerate(result["frame_catalog"]) if S in row["ranges"]] == (
        {"frames": [1, 2], "auto": [0, 2]}.get(change, [0, 1, 2])
    )


def test_incremental_stills_reuse_auto_detection_including_frame_zero(cache):
    _, invoke, calls, _, _ = cache
    invoke(job(static=[U], frame_mode="auto"), worker=limited_sample)
    result, hit = invoke(job(static=[U, S], frame_mode="auto"), worker=limited_sample)
    assert not hit and calls[-1]["scan_fields"] == [S]
    assert calls[-1]["static_ranges_v1"]["override"] == 0
    assert result["auto_detection"]["prefracture_sequence_index"] == 0
    assert set(result["frame_catalog"][0]["ranges"]) == {D, U, S}
    assert set(result["frame_catalog"][1]["ranges"]) == {D}
    assert invoke(job(static=[S], frame_mode="auto"))[1] and len(calls) == 2


def test_corrupt_partial_selection_cannot_pass_validation_or_be_published(cache):
    seed, invoke, calls, _, _ = cache
    request = job(static=[S], manual_sequence_expression="1,2")
    bad = sample(request)
    del bad["frame_catalog"][1]["ranges"][S]
    seed(request, bad)
    with pytest.raises(ValueError, match="所选帧"):
        invoke(request, worker=lambda _: bad)
    assert len(calls) == 1
    bad["unavailable_fields"][S] = {"field_absent": [1]}
    recovered, hit = invoke(request, worker=lambda _: bad)
    assert not hit and S not in recovered["frame_catalog"][1]["ranges"]
    assert invoke(request)[1]


def raw_contact_scan(request):
    scan = dict(sample(request), odb_path=request["odb_path"])
    scan["raw_contact_sources_v1"] = [["Load", "R", "CFN3 KEY-1", 2]]
    scan["history_samples"] = {"CFN3": [
        ["Load", "R", "CFN3 KEY-1", 0, 0], ["Load", "R", "CFN3 KEY-1", 2, -12]
    ]}
    return scan


def test_sharing_replays_verified_history_and_keeps_unrequested_samples_private(cache):
    _, invoke, calls, logs, source = cache
    raw = job([*SHARING_COMPONENTS, "H_CFN3"], odb_path=str(source.path))
    first, hit = invoke(raw, worker=raw_contact_scan)
    assert not hit and "raw_contact_sources_v1" not in first
    assert invoke(raw) == (first, True)
    target = job(["LOAD_SHARING"], odb_path=str(source.path))
    result, hit = invoke(target)
    assert hit and len(calls) == 1
    assert result["contact_history_v1"]["rows"] == [[0], [-6], [-12]]
    assert "history_samples" not in result and "raw_contact_sources_v1" not in result
    assert any("复用完整原始历程" in line for line in logs)
    changed, hit = invoke(dict(target, load_set="OTHER"), worker=contact_scan)
    assert not hit and calls[-1]["collect_contact_v1"] is False
    assert changed["contact_history_v1"] == result["contact_history_v1"]
    assert changed["frame_catalog"][0]["load"]["RF3"] == 100
    assert not invoke(target, force=True, worker=contact_scan)[1]
    assert calls[-1]["collect_contact_v1"] is True


@pytest.mark.parametrize("issue", [
    "legacy", "count", "region", "name", "step", "duplicate", "truncated",
    "extra", "wrong_channel", "empty", "renamed", "not_numeric",
])
def test_unproven_raw_contact_coverage_supplements_from_source(cache, issue):
    seed, invoke, calls, logs, source = cache
    raw = job([*SHARING_COMPONENTS, "H_CFN3"], odb_path=str(source.path))
    scan = raw_contact_scan(raw)
    record = scan["raw_contact_sources_v1"][0]
    samples = scan["history_samples"]["CFN3"]
    if issue == "legacy":
        del scan["raw_contact_sources_v1"]
    elif issue == "count":
        record[3] = 1
    elif issue == "region":
        record[1] = "Other"
    elif issue == "name":
        samples[1][2] = "CFN3 KEY-2"
    elif issue == "step":
        record[0] = "Another"
    elif issue == "duplicate":
        record[3] = 1
        scan["raw_contact_sources_v1"].append(record)
    elif issue == "truncated":
        samples.pop()
    elif issue == "extra":
        scan["history_samples"]["CFN1"] = samples
    elif issue == "wrong_channel":
        record[2] = "CFS1 PILE"
    elif issue == "empty":
        samples.clear()
    elif issue == "renamed":
        scan["odb_path"] = "different.odb"
    elif issue == "not_numeric":
        samples[1][-1] = "12"
    seed(raw, scan)
    target = job(["LOAD_SHARING"], odb_path=str(source.path))
    result, hit = invoke(target, worker=contact_scan)
    assert not hit and len(calls) == 1 and calls[0]["collect_contact_v1"]
    assert result["contact_history_v1"]["rows"] == [[0], [-1], [-2]]
    assert not any("复用完整原始历程" in line for line in logs)


def test_cancel_while_replaying_raw_contact_history_stops_alignment():
    from modules.postprocessor.abaqus_scripts.selected_values import contact_from_raw

    def stop():
        raise ProcessCancelled("cancel")

    raw = raw_contact_scan(job(["H_CFN3"]))
    with pytest.raises(ProcessCancelled):
        contact_from_raw(raw, {"CFN3"}, stop)


def test_replay_saves_one_aligned_matrix_across_directions_and_subsets(cache, monkeypatch):
    from modules.postprocessor import prescan_reuse

    _, invoke, calls, _, source = cache
    raw = job([*SHARING_COMPONENTS, "H_CFN3"], odb_path=str(source.path))
    invoke(raw, worker=raw_contact_scan)
    target = job(["LOAD_SHARING", "H_CFN3"], odb_path=str(source.path), load_direction="3")
    result, hit = invoke(target)
    assert hit and result["contact_history_v1"]["rows"] == [[0], [-6], [-12]]

    def unexpected(*args):
        pytest.fail("Replayed the same complete raw series twice")

    monkeypatch.setattr(prescan_reuse, "contact_from_raw", unexpected)
    assert invoke(dict(target, load_direction="1")) == (result, True)
    # Even a newer raw scan should lose to a ready matrix of equal coverage.
    assert not invoke(raw, worker=raw_contact_scan, force=True)[1]
    subset = job(["LOAD_SHARING"], odb_path=str(source.path), load_direction="1+3")
    partial, hit = invoke(subset)
    assert hit and partial["contact_history_v1"] == result["contact_history_v1"]
    assert "history_samples" not in partial
    assert len(calls) == 2
