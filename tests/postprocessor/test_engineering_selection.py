"""Regression checks for selective engineering tables and reuse of full editions."""

import csv
import json
from types import SimpleNamespace

import pytest
from openpyxl import load_workbook

from modules.postprocessor.abaqus_scripts.selected_values import (
    _verified_timeline,
    attach_engineering_frames,
)
from modules.postprocessor.cache import (
    numeric_config_snapshot,
    numeric_payload_validation_errors,
    stable_config_hash,
)
from modules.postprocessor.numeric_integrity import AXIAL, DIAGNOSTICS, REBAR
from modules.postprocessor.numeric_publication import (
    full_numeric_source,
    prepare_numeric_asset,
    selected_numeric_source,
)
from modules.postprocessor.output_selection import (
    ENGINEERING,
    TIME,
    _write,
    derive_sharing,
    finalize_engineering_tables,
    finalize_selected,
    prepare_section_request,
    write_selected,
)
from modules.postprocessor.process_runner import ProcessCancelled
from modules.postprocessor.result_assets import (
    numeric_asset_dir,
    write_numeric_asset_manifest,
)
from modules.postprocessor.runner_parallel import _numeric_progress
from modules.postprocessor.source_identity import (
    OdbSourceChangedError,
    capture_odb_identity,
)
from tests.postprocessor.test_rebar_worker import _worker_functions
from tests.postprocessor.test_result_assets import write_valid_numeric_payload


@pytest.mark.parametrize(
    "tables", [["REBAR"], ["LOAD_SHARING"], ["LOAD_SHARING", "REBAR"]]
)
def test_only_internal_numeric_jobs_can_skip_cuts(tables):
    parse = _worker_functions("requested_tables")["requested_tables"]
    assert not parse({})
    job = {
        "render_outputs": False,
        "engineering_tables_only": tables,
        "output_selection": {"data": [*tables, "U3"]},
    }
    assert parse(job) == set(tables)
    for addition in ("AXIAL", "MOMENT", "FULL"):
        with pytest.raises(ValueError):
            parse(dict(job, output_selection={"data": [*tables, addition]}))
    with pytest.raises(ValueError):
        parse(dict(job, render_outputs=True))
    if "REBAR" in tables:
        with pytest.raises(ValueError):
            parse(dict(job, reinforcement_mode="none"))


def test_worker_progress_preserves_unknown_output():
    assert (
        _numeric_progress("FREEBODY_START|2|3|9|100")
        == "截面力 2/3 · 帧序号 9 · 100 个截面 · 开始计算"
    )
    assert _numeric_progress("FREEBODY_DONE|2|3|9|100|20.45").endswith(
        "完成，用时 20.45 秒"
    )
    for line in ("other", "FREEBODY_DONE|1|3|2|100", "FREEBODY_START|bad"):
        assert _numeric_progress(line) == line


def temporary_job(work, error=""):
    work.mkdir()
    frames = [
        (0, 1, "Load", 0, 0, 0.0, 2.0),
        (1, 1, "Load", 1, 3, 0.1, 2.10000000149012),
    ]
    scan = {"frame_catalog": [dict(zip(TIME, frame, strict=True)) for frame in frames]}
    scan["frame_catalog"][-1]["TotalTime"] = 2.100000001490116
    tables = ["LOAD_SHARING", "REBAR"]
    job = {
        "odb_path": str(work / "test.odb"),
        "selected_sequence_indices": [1],
        "output_selection": {"data": tables},
        "engineering_tables_only": tables,
    }
    receipt = dict(
        job,
        freebody_targets=[],
        canonical_timeline_points=2,
        render_outputs=False,
        rebar_element_count=2,
        contact_history_columns=["KEY_1_CFN3_N"],
    )
    if error == "receipt":
        receipt["selected_sequence_indices"] = [0]
    if error == "count":
        receipt["rebar_element_count"] = 0
    (work / "metadata.json").write_text(json.dumps(receipt), encoding="utf-8")
    load = [(t + (0, 0, 1, 0, 0, 2000)) for t in frames]
    if error == "nan":
        load[0] = load[0][:-1] + ("nan",)
    _write(
        work,
        "data/load_point_raw.csv",
        (*TIME, "U1_mm", "U2_mm", "U3_mm", "RF1_N", "RF2_N", "RF3_N"),
        load,
    )
    if error == "time":
        frames[1] = frames[1][:-1] + (2.3,)
    contact = [t + ("" if error == "blank" else 1000,) for t in frames]
    _write(
        work,
        "History_Output/contact_history_raw.csv",
        (*TIME, "KEY_1_CFN3_N"),
        contact[:-1] if error == "short" else contact,
    )
    steel = [frames[1] + (z, 1, 0.0, 0.0) for z in (1, 2)]
    if error == "lost":
        steel.pop()
    if error == "duplicate":
        steel[1] = steel[0]
    _write(
        work,
        ENGINEERING["REBAR"][1],
        (
            *TIME,
            "CentroidZ_mm",
            "ElementCount",
            "S11_Mean_MPa",
            "SteelForce_TensionPositive_N",
        ),
        steel,
    )
    return job, scan


@pytest.mark.parametrize("error", ["receipt", "nan", "time", "short", "blank", "count"])
def test_missing_inputs_refused_and_handles_released(tmp_path, error):
    work = tmp_path / "temp"
    job, scan = temporary_job(work, error)
    with pytest.raises(ValueError) as failure:
        finalize_engineering_tables(work, job, scan)
    assert failure.value
    # Keep the traceback alive to reproduce Windows locking during staging cleanup.
    for path in work.rglob("*.csv"):
        path.rename(path.with_suffix(".closed"))
    assert not (work / ENGINEERING["LOAD_SHARING"][1]).exists()


@pytest.mark.parametrize("error", ["", "duplicate", "lost"])
def test_derived_table_coverage_and_rounding(tmp_path, error):
    work = tmp_path / "temp"
    job, scan = temporary_job(work, error)
    finalize_engineering_tables(work, job, scan)
    root = tmp_path / "published"
    write_selected(root, job, scan, work)
    finalize_selected(root)
    errors = numeric_payload_validation_errors(root)
    if error:
        assert errors and "纵筋" in errors[0]
    else:
        assert not errors
        assert not (root / "freebody").exists()
        assert not (root / "data/load_point_raw.csv").exists()
        assert (root / ENGINEERING["REBAR"][1]).read_bytes() == (
            work / ENGINEERING["REBAR"][1]
        ).read_bytes()


def _prior_selection(tmp_path, keys):
    work = tmp_path / "private"
    job, scan = temporary_job(work)
    job.update(load_direction="3", rebar_diameter_mm=22.0, settings={"axial_cut_count": 100})
    path = work / "test.odb"
    path.write_bytes(b"synthetic")
    source = capture_odb_identity(path)
    for i, row in enumerate(scan["frame_catalog"]):
        row["load"] = {"U1": 5, "U2": 6, "U3": i, "RF1": 7, "RF2": 8, "RF3": 2000}
    scan["contact_history_v1"] = {"columns": ["KEY_1_CFN3_N"], "rows": [[1000], [1000]]}
    finalize_engineering_tables(work, job, scan)
    job["output_selection"] = {"data": sorted(keys)}
    digest = stable_config_hash(numeric_config_snapshot(job))
    base = numeric_asset_dir(tmp_path, path, source.fingerprint, digest, "2025")
    asset = base.with_name(base.name + "-r0123456789ab")
    metadata = write_selected(asset, job, scan, work, defer_metadata=True)
    metadata.update(numeric_config_hash=digest, content_fingerprint=source.fingerprint,
                    numeric_worker_ms={"section": 111})
    (asset / "metadata.json").write_text(json.dumps(metadata), encoding="utf-8")
    finalize_selected(asset)
    write_numeric_asset_manifest(
        asset, odb_path=path, content_fingerprint=source.fingerprint,
        numeric_config_hash=digest, abaqus_version="2025", source_identity=source,
    )
    return source, job, scan, asset


@pytest.mark.parametrize("sharing", [False, True])
def test_reselect_channels_preserves_verified_table_without_leaking_previous_data(tmp_path, sharing):
    old = ["U3", "REBAR"] + ([] if sharing else ["LOAD_SHARING"])
    source, job, scan, asset = _prior_selection(tmp_path, old)
    keys = sorted(["REBAR", "RF3"] + (["LOAD_SHARING"] if sharing else []))
    job["output_selection"] = {"data": keys}
    folder, manifest = selected_numeric_source(source, tmp_path, "2025", job, scan, lambda: None)
    assert folder == asset
    private = None
    if sharing:
        private = tmp_path / "sharing"
        derive_sharing(private, job, scan)
    root = tmp_path / "new"
    metadata = write_selected(root, job, scan, folder, manifest=manifest, sharing_dir=private)
    finalize_selected(root)
    assert not numeric_payload_validation_errors(root)
    assert metadata["derived_from_selected"] == asset.name
    assert metadata["rebar_element_count"] == 2
    assert "numeric_worker_ms" not in metadata and "derived_from_full" not in metadata
    assert ("load_sharing_coverage" in metadata) == sharing
    assert ("load_sharing_source" in metadata) == sharing
    assert (root / ENGINEERING["LOAD_SHARING"][1]).exists() == sharing
    assert not (root / "History_Output/contact_history_raw.csv").exists()
    with (root / "data/load_point_raw.csv").open(encoding="utf-8-sig") as stream:
        assert next(csv.reader(stream)) == [*TIME, "RF3_N"]
    relative = ENGINEERING["REBAR"][1]
    assert (root / relative).read_bytes() == (asset / relative).read_bytes()
    assert not (root / relative).samefile(asset / relative)


def test_selected_source_rechecks_physics_clocks_integrity_and_cancellation(tmp_path):
    source, job, scan, asset = _prior_selection(tmp_path, ["REBAR", "U3"])
    job["output_selection"] = {"data": ["REBAR", "RF3"]}

    def find(request=job, version="2025", check=lambda: None):
        return selected_numeric_source(source, tmp_path, version, request, scan, check)

    def cancel():
        raise ProcessCancelled("stop")

    with pytest.raises(ProcessCancelled):
        find(check=cancel)
    assert find(version="2024") is None
    for changes in [
        {"selected_sequence_indices": [0]}, {"rebar_diameter_mm": 24.0},
        {"settings": {"axial_cut_count": 99}}, {"load_direction": "1"},
        {"output_selection": {"data": ["AXIAL", "REBAR"]}},
        {"output_selection": {"data": ["LOAD_SHARING"]}},
    ]:
        assert find(dict(job, **changes)) is None
    for frame in scan["frame_catalog"]:
        original = frame["StepTime"]
        frame["StepTime"] = 100.0
        assert find() is None
        frame["StepTime"] = original
    _, manifest = find()
    source.path.write_bytes(b"changed source")
    with pytest.raises(OdbSourceChangedError):
        find()
    (asset / ENGINEERING["REBAR"][1]).write_bytes(b"damaged")
    assert find() is None
    with pytest.raises(ValueError, match="发生变化"):
        write_selected(tmp_path / "new", job, scan, asset, manifest=manifest)


@pytest.mark.parametrize("field", ["SOIL_PEEQ_XZ", "SOIL_PEMAG_XZ", "SOIL_S33_XZ", "SOIL_S_MISES_XZ"])
def test_soil_extrema_follow_the_cut_in_shared_assets_and_persistent_cache(tmp_path, field):
    path = tmp_path / "source.fixture"
    path.write_bytes(b"synthetic")
    source = capture_odb_identity(path)
    calls = []

    def publish(result, coordinate):
        payload = {
            "odb_path": str(path), "selected_sequence_indices": [0], "soil_set": "SOIL",
            "output_selection": {"data": [field]}, "settings": {"soil_section_coordinate": coordinate},
        }
        snapshot = numeric_config_snapshot(payload)

        def extract(config):
            calls.append(coordinate)
            row = dict(zip(TIME, (0, 1, "Load", 0, 0, 0, 0), strict=True))
            row["ranges"] = {field: {"min": coordinate - 1, "max": coordinate + 1}}
            return write_selected(config.parent, payload, {"frame_catalog": [row]}, defer_metadata=True)

        folder = prepare_numeric_asset(
            source, payload=payload, result_root=tmp_path / result, cache_root=tmp_path / "cache",
            abaqus_version="2025", numeric_hash=stable_config_hash(snapshot), numeric_snapshot=snapshot,
            extract=extract, finalize=finalize_selected, check_cancelled=lambda: None, log=lambda _: None,
        )
        expected = (coordinate - 1, coordinate + 1)
        with (folder / "data" / f"{field}.csv").open(encoding="utf-8-sig", newline="") as stream:
            assert tuple(map(float, list(csv.reader(stream))[1][-2:])) == expected
        book = load_workbook(folder / "summary.xlsx", read_only=True, data_only=True)
        try:
            assert list(book[field].values)[1][-2:] == expected
        finally:
            book.close()
        return folder

    first = publish("original", 0.0)
    assert publish("original", 10.0) != first
    assert publish("original", 0.0) == first
    for value in (10.0, 0.0):
        publish("restored", value)
    assert calls == [0.0, 10.0]


@pytest.mark.parametrize("data", [[], ["FULL"], ["U3"], ["AXIAL"], ["PILE_U_MAG"]])
def test_soil_images_never_change_unrelated_numeric_keys(data):
    payload = {"output_selection": {
        "data": data, "staticFields": ["SOIL_PEEQ_XZ"], "animationFields": ["SOIL_S33_XZ"],
    }}
    before = numeric_config_snapshot(payload)
    assert numeric_config_snapshot(dict(payload, settings={"soil_section_coordinate": 10.0})) == before


@pytest.mark.parametrize("keys", [["AXIAL"], ["AXIAL", "SOIL_S33_XZ"]])
def test_only_exact_complete_unchanged_edition_can_supply_sections(tmp_path, keys):
    path = tmp_path / "fixture.odb"
    path.write_bytes(b"synthetic")
    source = capture_odb_identity(path)
    request = {"selected_sequence_indices": [0], "settings": {"axial_cut_count": 100}}
    digest = stable_config_hash(numeric_config_snapshot(request))
    asset = numeric_asset_dir(tmp_path, path, source.fingerprint, digest, "2025")
    asset = asset.with_name(asset.name + "-r0123456789ab")
    write_valid_numeric_payload(asset)
    write_numeric_asset_manifest(
        asset,
        odb_path=path,
        content_fingerprint=source.fingerprint,
        numeric_config_hash=digest,
        abaqus_version="2025",
        source_identity=source,
    )
    request["settings"]["soil_section_coordinate"] = 10.0
    selected = numeric_config_snapshot(dict(request, output_selection={"data": keys}))
    relative = ENGINEERING["AXIAL"][1]

    def find(config=selected, version="2025", required=relative, check=lambda: None):
        return full_numeric_source(source, tmp_path, version, config, {required}, check)

    def cancel():
        raise ProcessCancelled("stop")

    assert find(version="2024") is None
    assert find(required=ENGINEERING["MOMENT"][1]) is None
    assert find(dict(selected, selected_sequence_indices=[1])) is None
    assert find(dict(selected, settings={"axial_cut_count": 99})) is None
    with pytest.raises(ProcessCancelled):
        find(check=cancel)
    original, manifest = find()
    assert original == asset
    (asset / relative).write_text("damaged", encoding="utf-8")
    assert find() is None
    payload = {
        "odb_path": str(path),
        "selected_sequence_indices": [0],
        "output_selection": {"data": ["AXIAL"]},
    }
    scan = {"frame_catalog": [dict(zip(TIME, (0, 1, "Load", 0, 0, 0, 0), strict=True))]}
    with pytest.raises(ValueError, match="发生变化"):
        write_selected(tmp_path / "pending", payload, scan, asset, manifest=manifest)


@pytest.mark.parametrize(
    "tables", [["AXIAL"], ["MOMENT"], ["AXIAL", "MOMENT", "REBAR"], ["REBAR"]]
)
def test_temporary_section_request_contains_only_timestamps(tables):
    parse = _worker_functions("requested_tables")["requested_tables"]
    job = {"output_selection": {"data": [*tables, "RF3"]}, "render_outputs": False}
    row = (0, 1, "Load", 0, 4, 0.0, 5.0)
    scan = {"frame_catalog": [dict(zip(TIME, row, strict=True), load={"RF3": 100})]}
    prepare_section_request(job, scan)
    assert job["verified_timeline"] == [list(row)]
    assert parse(job) == set(tables)
    if "REBAR" not in tables:
        assert parse(dict(job, reinforcement_mode="none")) == set(tables)
    if "AXIAL" in tables or "MOMENT" in tables:
        with pytest.raises(ValueError):
            parse(dict(job, verified_timeline=None))
    with pytest.raises(ValueError):
        parse(dict(job, render_outputs=True))
    with pytest.raises(ValueError):
        prepare_section_request(
            dict(job, output_selection={"data": [*tables, "LOAD_SHARING"]}), scan
        )


@pytest.mark.parametrize("other", [["REBAR"], ["AXIAL"], ["AXIAL", "REBAR", "MOMENT"]])
def test_prescan_sharing_never_enters_private_section_work(other):
    selection = {"data": ["LOAD_SHARING", *other, "U3"], "staticFields": ["PILE_U_MAG"]}
    job = {"output_selection": selection, "render_outputs": False}
    row = (0, 1, "Load", 0, 4, 0.0, 5.0)
    scan = {
        "frame_catalog": [dict(zip(TIME, row, strict=True), load={"U3": 9})],
        "contact_history_v1": {"columns": ["KEY_1_CFN3_N"], "rows": [[37]]},
    }
    prepare_section_request(job, scan)
    assert selection["data"] == ["LOAD_SHARING", *other, "U3"]
    assert job["output_selection"]["data"] == [*other, "U3"]
    assert job["verified_timeline"] == [list(row)]
    assert "contact_history_v1" not in job
    assert _worker_functions("requested_tables")["requested_tables"](job) == set(other)


def test_prescan_sharing_keeps_section_receipt_and_requested_columns(tmp_path):
    work = tmp_path / "derived"
    job, scan = temporary_job(work)
    job.update(load_direction="3", render_outputs=False)
    for i, row in enumerate(scan["frame_catalog"]):
        row["load"] = {"U1": 5, "U2": 6, "U3": i, "RF1": 7, "RF2": 8, "RF3": 2000}
    scan["contact_history_v1"] = {"columns": ["KEY_1_CFN3_N"], "rows": [[1000], [1000]]}
    private = dict(job)
    prepare_section_request(private, scan)
    receipt_path = work / "metadata.json"
    receipt = json.loads(receipt_path.read_bytes())
    receipt.update(engineering_tables_only=["REBAR"], numeric_worker_ms={"loadPoint": 0})
    receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
    checked = finalize_engineering_tables(work, private, scan)
    derive_sharing(work, job, scan, engineering_receipt=checked)
    root = tmp_path / "published"
    metadata = write_selected(root, job, scan, work)
    finalize_selected(root)
    assert metadata["load_sharing_source"] == "prescan"
    assert metadata["rebar_element_count"] == 2
    assert metadata["numeric_worker_ms"] == {"loadPoint": 0}
    assert metadata["load_sharing_coverage"]["frames"] == 2
    assert not (root / "data/load_point_raw.csv").exists()
    assert not (root / "History_Output/contact_history_raw.csv").exists()
    assert not numeric_payload_validation_errors(root)


def test_sparse_engineering_frames_verify_prior_tail_and_skip_interior_frames():
    reads = []

    class Frames(list):
        def __getitem__(self, index):
            frame = super().__getitem__(index)
            reads.append((frame.label, index))
            return frame

    def step(label, times):
        return SimpleNamespace(
            frames=Frames(
                SimpleNamespace(label=label, incrementNumber=i, frameValue=t)
                for i, t in enumerate(times)
            )
        )

    steps = {
        "Initial": step("Initial", [0, 1, 2]),
        "Load": step("Load", [0, 2, 5]),
        "Empty": step("Empty", []),
        "Hold": step("Hold", [3]),
        "Unload": step("Unload", [0, 4, 6]),
    }
    names = list(steps)
    verified = [
        [0, 1, "Load", 0, 0, 0, 2],
        [1, 1, "Load", 1, 1, 2, 4],
        [2, 1, "Load", 2, 2, 5, 7],
        [3, 4, "Unload", 1, 1, 4, 14],
        [4, 4, "Unload", 2, 2, 6, 16],
    ]
    rows = _verified_timeline(steps, names, 1, 4, verified, None)
    attach_engineering_frames(steps, names, [rows[0], rows[3], rows[4]])
    assert reads == [
        ("Initial", 2),
        ("Load", 0),
        ("Load", 2),
        ("Hold", 0),
        ("Unload", 1),
        ("Unload", 2),
    ]
    assert ["frame" in row for row in rows] == [True, False, False, True, True]
    for field in ("StepTime", "IncrementNumber", "TotalTime"):
        with pytest.raises(ValueError, match="原始帧"):
            attach_engineering_frames(steps, names, [{**rows[4], field: 77}])
    with pytest.raises(ValueError, match="帧号"):
        _verified_timeline(steps, names, 1, 4, verified[:-1], None)
    steps["Initial"].frames[-1].frameValue = 3
    with pytest.raises(ValueError, match="原始帧"):
        attach_engineering_frames(steps, names, [rows[4]])


@pytest.mark.parametrize(
    "failure", ["", "label", "cut", "invalid", "missing", "wrong-frame"]
)
def test_section_contract_without_private_workbook(tmp_path, failure):
    write_valid_numeric_payload(tmp_path)
    (tmp_path / "summary.xlsx").unlink()
    for name in (AXIAL, DIAGNOSTICS):
        path = tmp_path / name
        with path.open(encoding="utf-8-sig", newline="") as stream:
            row = next(csv.DictReader(stream))
        row.update(
            CutIndex="2" if failure == "cut" else "1",
            Fz_N="1",
            Mx_Nmm="1",
            My_Nmm="1",
            DepthFromGround_mm="0",
            FrameIndex="1" if failure == "wrong-frame" else "0",
            StepIndex="0",
            StepName="Load",
            TotalTime="0",
        )
        if failure == "invalid":
            row["RebarSectionForceValid"] = "False"
        _write(tmp_path, name, list(row), [list(row.values())])
    # Provide one longitudinal bar exactly at the cut elevation.
    rebar = tmp_path / "rebar/rebar_metadata.json"
    data = json.loads(rebar.read_bytes())
    data["rebar_z_extent_mm"] = [0.0, 0.0]
    rebar.write_text(json.dumps(data), encoding="utf-8")
    _write(
        tmp_path,
        REBAR,
        [
            "SequenceIndex",
            "InstanceName",
            "ElementLabel",
            "CentroidX_mm",
            "CentroidY_mm",
            "CentroidZ_mm",
            "ElementAxialForce_TensionPositive_N",
            "ElementAxialForce_CompressionPositive_N",
        ],
        [[0, "MR", 1, 0, 0, 0, 10, -10]],
    )
    job = {
        "odb_path": str(tmp_path / "input.odb"),
        "frame_mode": "auto",
        "full_timehistory_freebody": False,
        "prefracture_sequence_index": -1,
        "engineering_tables_only": ["MOMENT"],
        "render_outputs": False,
        "selected_sequence_indices": [0],
        "settings": {"axial_cut_count": 2 if failure == "missing" else 1},
    }
    receipt = dict(
        job,
        canonical_timeline_points=1,
        freebody_targets=["LAST" if failure == "label" else "SEQ0000"],
    )
    (tmp_path / "metadata.json").write_text(json.dumps(receipt), encoding="utf-8")
    scan = {"frame_catalog": [{"SequenceIndex": 0}]}
    if failure:
        reason = {
            "label": "工程表提取记录",
            "wrong-frame": "时间轴不符",
            "cut": "全部目标帧和切面",
            "missing": "全部目标帧和切面",
            "invalid": "钢筋截面力无效",
        }
        with pytest.raises(ValueError, match=reason[failure]):
            finalize_engineering_tables(tmp_path, job, scan)
    else:
        finalize_engineering_tables(tmp_path, job, scan)
        assert (tmp_path / ENGINEERING["MOMENT"][1]).is_file()
        assert numeric_payload_validation_errors(
            tmp_path
        )  # Cannot publish the private job directly.
