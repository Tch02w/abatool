"""Regression checks for selective engineering tables and reuse of full editions."""

import json

import pytest

from modules.postprocessor.cache import (
    numeric_payload_validation_errors,
    stable_config_hash,
)
from modules.postprocessor.numeric_publication import full_numeric_source
from modules.postprocessor.output_selection import (
    ENGINEERING,
    TIME,
    _write,
    finalize_engineering_tables,
    finalize_selected,
    write_selected,
)
from modules.postprocessor.process_runner import ProcessCancelled
from modules.postprocessor.result_assets import (
    numeric_asset_dir,
    write_numeric_asset_manifest,
)
from modules.postprocessor.runner_parallel import _numeric_progress
from modules.postprocessor.source_identity import capture_odb_identity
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


def test_only_exact_complete_unchanged_edition_can_supply_sections(tmp_path):
    path = tmp_path / "fixture.odb"
    path.write_bytes(b"synthetic")
    source = capture_odb_identity(path)
    snapshot = {"selected_sequence_indices": [0], "settings": {"axial_cut_count": 100}}
    from modules.postprocessor.load_sharing import SHARING_VERSION
    digest = stable_config_hash(dict(snapshot, load_sharing_version=SHARING_VERSION))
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
    selected = dict(snapshot, selected_data_v1=["AXIAL"])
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
