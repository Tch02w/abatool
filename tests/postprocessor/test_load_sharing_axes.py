"""Directional load sharing must distinguish component gaps from physical zero."""

import json
from types import SimpleNamespace

import pytest
from openpyxl import load_workbook

from modules.postprocessor.abaqus_scripts.selected_values import loading_point_vectors
from modules.postprocessor.cache import (
    numeric_config_snapshot,
    numeric_payload_validation_errors,
)
from modules.postprocessor.load_sharing import SHARING_VERSION
from modules.postprocessor.output_selection import (
    finalize_engineering_tables,
    finalize_selected,
    write_selected,
)
from modules.postprocessor.postprocess_core import (
    build_load_resistance_table,
    build_xlsx,
    plot_load_resistance,
    read_csv,
)
from tests.postprocessor.test_engineering_selection import temporary_job
from tests.postprocessor.test_load_resistance import make_history_output, write_rows


def case(root, direction="1+3"):
    make_history_output(root)
    load = root / "data/load_point_raw.csv"
    contact = root / "History_Output/contact_history_raw.csv"
    (root / "metadata.json").write_text(
        json.dumps({"load_direction": direction}), encoding="utf8"
    )
    loads = read_csv(load)
    loads[0].update(U1_mm=0, RF1_N=0)
    loads[1].update(U1_mm=3, U3_mm=4, RF1_N=-6000, RF3_N=8000)
    write_rows(load, loads)
    rows = [
        {
            "SequenceIndex": i,
            "KEY_1_1_CFN1_N": i * 3000,
            "KEY_1_1_CFN3_N": -i * 4000,
            "KEY_1_1_CFNM_N": i * 7000,
            "PILE_CFS1_N": -i * 600,
            "PILE_CFS3_N": i * 800,
            "PILE_CFSM_N": i * 1600,
        }
        for i in range(2)
    ]
    write_rows(contact, rows)
    return load, contact, rows


def test_combined_axes_need_both_and_never_claim_signed_magnitude(tmp_path):
    case(tmp_path)
    zero, row = read_csv(build_load_resistance_table(tmp_path))
    assert float(zero["RootKeyTotalBearing_kN"]) == 0
    assert zero["RootKeyShare_percent"] == zero["UnresolvedShare_percent"] == ""
    assert row["ContactHistoryStatus"] == "aligned"
    for key in (
        "PileTopReactionSigned_kN",
        "KEY_1_1_HistorySigned_kN",
        "RootKeyHistorySignedSum_kN",
        "PileShaftFrictionSigned_kN",
    ):
        assert row[key] == ""
    for key, value in {
        "PileTopReaction_kN": 10,
        "PileTopDisplacement_mm": 5,
        "RootKeyTotalBearing_kN": 5,
        "PileShaftFriction_kN": 1,
        "UnresolvedResistance_kN": 4,
        "UnresolvedShare_percent": 40,
    }.items():
        assert float(row[key]) == value


@pytest.mark.parametrize("direction", ["1", "1+3"])
def test_magnitudes_are_reference_columns_only(tmp_path, direction):
    _, contact, rows = case(tmp_path, direction)
    for row in rows:
        del row["KEY_1_1_CFN1_N"], row["PILE_CFS1_N"]
    write_rows(contact, rows)
    row = read_csv(build_load_resistance_table(tmp_path))[-1]
    assert row["ContactHistoryStatus"] == "magnitude_only"
    assert "CFN 方向 1" in row["ContactHistoryDetail"]
    assert float(row["KEY_1_1_CFNM_Reference_kN"]) == 7
    assert float(row["PILE_CFSM_Reference_kN"]) == 1.6
    assert (
        row["KEY_1_1_HistorySigned_kN"]
        == row["RootKeyTotalBearing_kN"]
        == row["PileShaftFriction_kN"]
        == ""
    )
    assert plot_load_resistance(tmp_path).is_file()
    book = load_workbook(build_xlsx(tmp_path), read_only=True, data_only=True)
    try:
        assert "2/2" in " ".join(str(v) for r in book["Summary"].values for v in r)
        header, _, last = book["Load_Sharing"].values
        assert last[header.index("UnresolvedResistance_kN")] is None
        assert last[7] == "magnitude_only"
    finally:
        book.close()


def test_gaps_only_propagate_to_dependent_results(tmp_path):
    _, contact, rows = case(tmp_path, "3")
    for i, row in enumerate(rows):
        row.update(KEY_1_2_CFN3_N=i * 100, KEY_2_1_CFN3_N=i * 200)
    rows[1]["KEY_1_1_CFN3_N"] = ""
    write_rows(contact, rows)
    row = read_csv(build_load_resistance_table(tmp_path))[-1]
    assert row["ContactHistoryStatus"] == "partial"
    assert (
        row["KEY_1_GroupTotalBearing_kN"]
        == row["RootKeyAverageBearing_kN"]
        == row["UnresolvedShare_percent"]
        == ""
    )
    assert float(row["KEY_2_GroupTotalBearing_kN"]) == 0.2
    assert float(row["PileShaftShare_percent"]) == 10
    rows[1].update(KEY_1_1_CFN3_N=0, PILE_CFS3_N="")
    write_rows(contact, rows)
    row = read_csv(build_load_resistance_table(tmp_path))[-1]
    assert float(row["RootKeyTotalBearing_kN"]) == pytest.approx(0.3)
    assert row["PileShaftShare_percent"] == row["UnresolvedResistance_kN"] == ""
    write_rows(contact, rows[:1])
    row = read_csv(build_load_resistance_table(tmp_path))[-1]
    assert row["ContactHistoryStatus"] == "missing_for_sequence"
    assert row["RootKeyTotalBearing_kN"] == row["UnresolvedResistance_kN"] == ""


@pytest.mark.parametrize("bad", ["duplicate", "time", "axis", "infinite", "step"])
def test_invalid_alignment_and_load_components_fail(tmp_path, bad):
    load, contact, rows = case(tmp_path)
    if bad == "duplicate":
        write_rows(contact, rows + rows[-1:])
    elif bad in ("step", "time"):
        for r in rows:
            r["StepName" if bad == "step" else "StepTime"] = (
                "Wrong" if bad == "step" else 4
            )
        write_rows(contact, rows)
    else:
        values = read_csv(load)
        values[0]["RF1_N"] = "" if bad == "axis" else "inf"
        write_rows(load, values)
    with pytest.raises(ValueError):
        build_load_resistance_table(tmp_path)


def test_worker_requires_translations_and_supports_double_precision():
    def field(*vectors):
        points = [
            SimpleNamespace(precision="DOUBLE_PRECISION", dataDouble=v) for v in vectors
        ]
        return SimpleNamespace(getSubset=lambda region: SimpleNamespace(values=points))

    outputs = {"U": field([0, 1, 2]), "RF": field([-2, 2, 4], [1, 1, 1])}
    assert loading_point_vectors(17, outputs, object(), "Top")["RF"] == [-1, 3, 5]
    for data in [
        field(),
        field([0, 1]),
        field([0, float("nan"), 1]),
        field([0, 1, 1], [1, 2]),
    ]:
        with pytest.raises(ValueError, match="RF.*17"):
            loading_point_vectors(17, dict(outputs, RF=data), object(), "Top")
    with pytest.raises(ValueError, match="U.*17"):
        loading_point_vectors(17, {}, object(), "Top")


@pytest.mark.parametrize("bad", ["count", "missing", "imputed"])
def test_coverage_and_derived_values_verified_before_publication(tmp_path, bad):
    work = tmp_path / "temp"
    job, scan = temporary_job(work)
    finalize_engineering_tables(work, job, scan)
    root = tmp_path / "published"
    write_selected(root, job, scan, work)
    meta = root / "metadata.json"
    receipt = json.loads(meta.read_bytes())
    assert receipt["load_sharing_coverage"]["incomplete"] == 2
    if bad == "imputed":
        path = root / "History_Output/load_resistance_processed.csv"
        rows = read_csv(path)
        rows[0]["UnresolvedResistance_kN"] = 0
        write_rows(path, rows)
    elif bad == "count":
        receipt["load_sharing_coverage"]["incomplete"] = 0
    else:
        del receipt["load_sharing_coverage"]
    meta.write_text(json.dumps(receipt), encoding="utf8")
    finalize_selected(root)
    assert "荷载分担" in numeric_payload_validation_errors(root)[0]


def test_cache_change_is_limited_to_dependent_products():
    assert numeric_config_snapshot({})["load_sharing_version"] == SHARING_VERSION
    for keys in [["FULL"], ["LOAD_SHARING", "REBAR"], ["REBAR"], ["U1", "H_CFN3"], []]:
        config = numeric_config_snapshot({"output_selection": {"data": keys}})
        assert ("load_sharing_version" in config) == bool(
            {"FULL", "LOAD_SHARING"}.intersection(keys)
        )
