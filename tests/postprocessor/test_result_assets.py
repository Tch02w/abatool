from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from modules.postprocessor.cache import (
    NUMERIC_PAYLOAD_REQUIRED_CSV_COLUMNS,
    NUMERIC_PIPELINE_VERSION,
)
from modules.postprocessor.file_attributes import clear_windows_hidden
from modules.postprocessor.postprocess_core import build_xlsx
from modules.postprocessor.result_assets import (
    ASSET_MANIFEST_NAME,
    RESULT_LAYOUT_VERSION,
    numeric_asset_dir,
    numeric_asset_is_valid,
    resolve_group_member_asset,
    restore_previous_numeric_payload,
    write_group_member_manifest,
    write_numeric_asset_manifest,
)
from modules.postprocessor.source_identity import capture_odb_identity


def write_valid_numeric_payload(root: Path) -> None:
    rows = {
        "data/timeline_alignment.csv": {
            "SequenceIndex": 0,
            "StepIndex": 0,
            "StepName": "Load",
            "FrameIndex": 0,
            "TotalTime": 0.0,
        },
        "rebar/rebar_element_stress_force_timehistory.csv": {
            "SequenceIndex": 0,
            "InstanceName": "REBAR-1",
            "ElementLabel": 1,
            "ElementAxialForce_TensionPositive_N": 10.0,
            "ElementAxialForce_CompressionPositive_N": -10.0,
        },
    }
    diagnostic_row = {
        "SequenceIndex": 0,
        "Elevation_mm": 0.0,
        "RebarMethod": "element_cut",
        "RebarSectionRule": "section_t3d2_intersection",
        "RebarInterpolationRule": "linear_between_element_centroids",
        "RebarActiveRule": "section_t3d2_intersection",
        "RebarAxial_Section_TensionPositive_N": 10.0,
        "RebarAxial_Section_CompressionPositive_N": -10.0,
        "RebarAxial_Interpolated_TensionPositive_N": 9.5,
        "RebarAxial_Interpolated_CompressionPositive_N": -9.5,
        "CrossingT3D2ElementCount": 24,
        "CrossingT3D2WithS11Count": 24,
        "MissingS11CrossingCount": 0,
        "RebarSectionForceValid": True,
        "ExpectedLongitudinalRebarCount": 24,
        "ExpectedLongitudinalRebarCountSource": "odb_detected",
        "CrossingCountMatchesExpected": True,
        "CrossingCountValidationApplicable": True,
        "DuplicateCrossingCandidateCount": 0,
        "RebarDirectionCoordinateSource": "COORD",
        "RebarDirectionCOORDNodeCount": 48,
        "RebarDirectionReferencePlusUNodeCount": 0,
        "RebarDirectionReferenceNodeCount": 0,
    }
    rows["freebody/pile_total_axial_force_time_aligned.csv"] = diagnostic_row
    rows["freebody/rebar_section_diagnostics.csv"] = diagnostic_row
    for relative, required_columns in NUMERIC_PAYLOAD_REQUIRED_CSV_COLUMNS.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(required_columns))
            writer.writeheader()
            writer.writerow(rows[relative])
    (root / "rebar" / "rebar_metadata.json").write_text(
        json.dumps(
            {
                "method": "element_cut",
                "legacy_method": "linear_between_element_centroids",
                "element_cut_rule": "section_t3d2_intersection",
                "cut_tolerance_mm": 0.0001,
                "longitudinal_element_count": 24,
            }
        ),
        encoding="utf-8",
    )
    (root / "metadata.json").write_text("{}", encoding="utf-8")
    build_xlsx(root)


def test_new_workbook_can_reuse_old_numbers_without_changing_previous_outputs(tmp_path: Path):
    odb = tmp_path / "A.odb"
    odb.write_bytes(b"synthetic")
    source = capture_odb_identity(odb)
    identity = dict(content_fingerprint=source.fingerprint, numeric_config_hash="b" * 64,
                    abaqus_version="2025", source_identity=source)
    target = numeric_asset_dir(tmp_path, odb, source.fingerprint, "b" * 64)
    legacy = target.with_name(f"{source.fingerprint[:12]}-bbbbbbbbbbbb")
    write_valid_numeric_payload(legacy)
    old_workbook = (legacy / "summary.xlsx").read_bytes()
    manifest = write_numeric_asset_manifest(legacy, odb_path=odb, **identity)
    clear_windows_hidden(manifest)
    metadata = json.loads(manifest.read_bytes())
    metadata.pop("workbook_version")
    metadata["asset_id"] = legacy.name
    manifest.write_text(json.dumps(metadata), encoding="utf-8")
    assert not numeric_asset_is_valid(legacy, **identity)
    assert not restore_previous_numeric_payload(target, **(identity | {"abaqus_version": "wrong"}))
    assert not target.exists()
    assert restore_previous_numeric_payload(target, **identity)
    assert (target / "data/timeline_alignment.csv").read_bytes() == (legacy / "data/timeline_alignment.csv").read_bytes()
    (target / "summary.xlsx").write_bytes(b"updated")
    assert (legacy / "summary.xlsx").read_bytes() == old_workbook
    assert not (target / ASSET_MANIFEST_NAME).exists()


@pytest.mark.parametrize("missing", ["source_identity", "files"])
def test_unverified_legacy_payload_cannot_seed_new_publication(tmp_path, missing):
    odb = tmp_path / "B.odb"
    odb.write_bytes(b"synthetic")
    source = capture_odb_identity(odb)
    identity = dict(content_fingerprint=source.fingerprint, numeric_config_hash="b" * 64,
                    abaqus_version="2025", source_identity=source)
    legacy = tmp_path / f"{source.fingerprint[:12]}-bbbbbbbbbbbb"
    write_valid_numeric_payload(legacy)
    manifest = write_numeric_asset_manifest(legacy, odb_path=odb, **identity)
    clear_windows_hidden(manifest)
    receipt = json.loads(manifest.read_bytes())
    receipt.pop("workbook_version")
    receipt.pop(missing)
    manifest.write_text(json.dumps(receipt), encoding="utf-8")
    target = tmp_path / "new"
    assert not restore_previous_numeric_payload(target, **identity)
    assert not target.exists()
    assert (legacy / "summary.xlsx").is_file()


@pytest.mark.parametrize("damage", ["duplicate-frame", "unknown-sequence", "missing-sheet", "partial-row", "missing-load", "bad-step"])
def test_invalid_first_publication_does_not_issue_a_numeric_receipt(tmp_path, damage):
    asset = tmp_path / "in-progress"
    write_valid_numeric_payload(asset)
    timeline = asset / "data/timeline_alignment.csv"
    stress = asset / "rebar/rebar_element_stress_force_timehistory.csv"
    if damage == "duplicate-frame":
        with timeline.open("a", encoding="utf-8") as stream:
            stream.write("1,0,Load,0,0.0\n")
    elif damage == "unknown-sequence":
        stress.write_bytes(stress.read_bytes().replace(b"0,REBAR", b"9,REBAR"))
    elif damage == "missing-sheet":
        from openpyxl import Workbook
        Workbook().save(asset / "summary.xlsx")
    elif damage == "partial-row":
        with stress.open("a", encoding="utf-8") as stream:
            stream.write("0,REBAR-2,1\n")
    elif damage == "missing-load":
        (asset / "metadata.json").write_text('{"load_timehistory_points":1}', encoding="utf-8")
    else:
        selected = timeline.with_name("selected_timeline_alignment.csv")
        selected.write_bytes(timeline.read_bytes().replace(b"Load", b"Wrong"))
    with pytest.raises(ValueError, match="不完整"):
        write_numeric_asset_manifest(asset, odb_path=tmp_path / "A.odb",
                                     content_fingerprint="a" * 64, numeric_config_hash="b" * 64,
                                     abaqus_version="2025")
    assert not (asset / ASSET_MANIFEST_NAME).exists()


def test_group_member_resolves_shared_numeric_asset(tmp_path: Path) -> None:
    asset = numeric_asset_dir(tmp_path, tmp_path / "A.odb", "a" * 64, "b" * 64)
    write_valid_numeric_payload(asset)
    write_numeric_asset_manifest(
        asset,
        odb_path=tmp_path / "A.odb",
        content_fingerprint="a" * 64,
        numeric_config_hash="b" * 64,
        abaqus_version="2025",
    )
    manifest = json.loads(
        (asset / ASSET_MANIFEST_NAME).read_text(encoding="utf-8")
    )
    assert manifest["layout_version"] == RESULT_LAYOUT_VERSION
    assert manifest["numeric_pipeline_version"] == NUMERIC_PIPELINE_VERSION
    assert manifest["required_csv_columns"][
        "freebody/rebar_section_diagnostics.csv"
    ] == list(
        NUMERIC_PAYLOAD_REQUIRED_CSV_COLUMNS[
            "freebody/rebar_section_diagnostics.csv"
        ]
    )
    assert numeric_asset_is_valid(
        asset,
        content_fingerprint="a" * 64,
        numeric_config_hash="b" * 64,
        abaqus_version="2025",
    )

    group_output = tmp_path / "组A" / "batch" / "A"
    group_output.mkdir(parents=True)
    write_group_member_manifest(
        group_output,
        asset_dir=asset,
        comparison_group="组A",
        odb_path=tmp_path / "A.odb",
        content_fingerprint="a" * 64,
        numeric_config_hash="b" * 64,
    )
    assert resolve_group_member_asset(group_output) == asset.resolve()


def test_empty_legacy_numeric_directories_are_not_reusable(tmp_path: Path) -> None:
    asset = tmp_path / "legacy"
    (asset / "data").mkdir(parents=True)
    (asset / "data" / "timeline_alignment.csv").write_text(
        "SequenceIndex\n0\n", encoding="utf-8"
    )
    (asset / "rebar").mkdir()
    (asset / "freebody").mkdir()
    (asset / "metadata.json").write_text("{}", encoding="utf-8")
    (asset / "summary.xlsx").write_bytes(b"xlsx")

    with pytest.raises(ValueError, match="数值资产不完整"):
        write_numeric_asset_manifest(
            asset,
            odb_path=tmp_path / "A.odb",
            content_fingerprint="a" * 64,
            numeric_config_hash="b" * 64,
            abaqus_version="2025",
        )


def test_legacy_manifest_and_missing_diagnostic_column_are_invalid(
    tmp_path: Path,
) -> None:
    asset = tmp_path / "asset"
    write_valid_numeric_payload(asset)
    write_numeric_asset_manifest(
        asset,
        odb_path=tmp_path / "A.odb",
        content_fingerprint="a" * 64,
        numeric_config_hash="b" * 64,
        abaqus_version="2025",
    )
    manifest_path = asset / ASSET_MANIFEST_NAME
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest.pop("numeric_pipeline_version")
    manifest["layout_version"] = RESULT_LAYOUT_VERSION - 1
    clear_windows_hidden(manifest_path)
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    assert not numeric_asset_is_valid(
        asset,
        content_fingerprint="a" * 64,
        numeric_config_hash="b" * 64,
        abaqus_version="2025",
    )

    write_valid_numeric_payload(asset)
    write_numeric_asset_manifest(
        asset,
        odb_path=tmp_path / "A.odb",
        content_fingerprint="a" * 64,
        numeric_config_hash="b" * 64,
        abaqus_version="2025",
    )
    diagnostic_path = asset / "freebody" / "rebar_section_diagnostics.csv"
    required = list(
        NUMERIC_PAYLOAD_REQUIRED_CSV_COLUMNS[
            "freebody/rebar_section_diagnostics.csv"
        ]
    )
    required.remove("MissingS11CrossingCount")
    with diagnostic_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=required)
        writer.writeheader()
        writer.writerow({name: "0" for name in required})
    assert not numeric_asset_is_valid(
        asset,
        content_fingerprint="a" * 64,
        numeric_config_hash="b" * 64,
        abaqus_version="2025",
    )


def test_numeric_asset_rejects_ambiguous_duplicate_rebar_crossing(
    tmp_path: Path,
) -> None:
    asset = tmp_path / "asset"
    write_valid_numeric_payload(asset)
    write_numeric_asset_manifest(
        asset,
        odb_path=tmp_path / "A.odb",
        content_fingerprint="a" * 64,
        numeric_config_hash="b" * 64,
        abaqus_version="2025",
    )
    diagnostic_path = asset / "freebody" / "rebar_section_diagnostics.csv"
    with diagnostic_path.open("r", encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        fieldnames = list(reader.fieldnames or ())
        rows = list(reader)
    rows[0]["DuplicateCrossingCandidateCount"] = "1"
    with diagnostic_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    assert not numeric_asset_is_valid(
        asset,
        content_fingerprint="a" * 64,
        numeric_config_hash="b" * 64,
        abaqus_version="2025",
    )
