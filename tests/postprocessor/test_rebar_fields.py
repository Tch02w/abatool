from __future__ import annotations

import csv
from types import SimpleNamespace

import numpy as np
import pytest

from modules.postprocessor.abaqus_scripts.rebar_fields import (
    longitudinal_stresses,
    nodal_vectors,
)
from modules.postprocessor.cache import numeric_config_snapshot, stable_config_hash
from modules.postprocessor.postprocess import _bar_components


class CountsOnly:
    def __init__(self, count):
        self.count = count

    def __len__(self):
        return self.count

    def __iter__(self):
        raise AssertionError("complete blocks should not read individual values")


def block(owner, labels, data, *, variable="S"):
    nodal = variable != "S"
    return SimpleNamespace(
        instance=SimpleNamespace(name=owner),
        position="NODAL" if nodal else "IP",
        componentLabels=tuple(variable + str(i) for i in (1, 2, 3))
        if nodal
        else ("S11", "S22", "S12"),
        data=np.array(data, dtype=np.float32),
        elementLabels=None if nodal else np.array(labels),
        nodeLabels=np.array(labels) if nodal else None,
    )


def test_s11_scoped_blocks_keep_integration_points_and_instance_order():
    subset = SimpleNamespace(
        bulkDataBlocks=[
            block("B", [3, 3], [[-4, 100, 0], [-2, 100, 0]]),
            block("A", [3, 8], [[0.1, 1, 2], [56, 1, 2]]),
            block("B", [3], [[12, 0, 0]]),
        ],
        values=CountsOnly(5),
    )
    stresses = longitudinal_stresses(subset, "IP", {("A", 3), ("B", 3)})
    assert list(stresses.items()) == [
        (("B", 3), 2.0),
        (("A", 3), float(np.float32(0.1))),
    ]


@pytest.mark.parametrize(
    "problem", ["count", "owner", "position", "columns", "shape", "absent"]
)
def test_bad_block_discards_preceding_data_and_reads_scoped_values(problem):
    good = block("A", [3], [[88, 0, 0]])
    bad = block("A", [4], [[99, 0, 0]])
    if problem == "owner":
        bad.instance.name = "B"
    elif problem == "position":
        bad.position = "CENTROID"
    elif problem == "columns":
        bad.componentLabels = ("S22", "S11", "S12")
    elif problem == "shape":
        bad.data = bad.data.flatten()
    subset = SimpleNamespace(
        values=[
            SimpleNamespace(instance=good.instance, elementLabel=3, data=(-1.0,)),
            SimpleNamespace(
                instance=good.instance,
                elementLabel=4,
                dataDouble=(1.234567891,),
                precision="DOUBLE_PRECISION",
            ),
        ]
    )
    if problem != "absent":
        subset.bulkDataBlocks = [good, bad] + ([bad] if problem == "count" else [])
    assert longitudinal_stresses(subset, "IP", {("A", 3), ("A", 4)}) == {
        ("A", 3): -1.0,
        ("A", 4): 1.234567891,
    }


def test_missing_and_nonfinite_stresses_do_not_become_zero():
    subset = SimpleNamespace(values=[])
    assert longitudinal_stresses(subset, "IP", {("A", 3)}) == {}
    subset.values.append(
        SimpleNamespace(
            instance=SimpleNamespace(name="A"), elementLabel=3, data=float("nan")
        )
    )
    with pytest.raises(ValueError, match="S11 for A:3"):
        longitudinal_stresses(subset, "IP", {("A", 3)})


def test_vectors_resolve_by_instance_even_when_labels_overlap():
    fields = {k: SimpleNamespace(name=k) for k in ("A", "B", "C")}
    calls = []

    def read(*, region, position, readOnly):
        assert readOnly and position == "NODAL" and region is fields[region.name]
        calls.append(region.name)
        z = 12 if region.name == "A" else -1
        return SimpleNamespace(
            bulkDataBlocks=[
                block(region.name, [6, 9], [[3, 4, z], [1, 1, 1]], variable="U")
            ],
            values=CountsOnly(2),
        )

    values = nodal_vectors(
        SimpleNamespace(getSubset=read), fields, "NODAL", "U", {("A", 6), ("B", 6)}
    )
    assert values == {("A", 6): (3, 4, 12), ("B", 6): (3, 4, -1)}
    assert sorted(calls) == ["A", "B"]


def test_partial_nodal_vectors_keep_only_available_nodes_and_reject_invalid_values():
    owner = SimpleNamespace(name="MR")
    value = SimpleNamespace(
        instance=owner,
        nodeLabel=3,
        precision="DOUBLE_PRECISION",
        dataDouble=(1.01, 2, 3),
    )
    subset = SimpleNamespace(
        bulkDataBlocks=[block("MR", [3], [[9, 9, 9]], variable="COORD")], values=[value]
    )

    def read():
        return nodal_vectors(
            SimpleNamespace(getSubset=lambda **_: subset),
            {"MR": owner},
            "NODAL",
            "COORD",
            {("MR", 3), ("MR", 4)},
        )

    assert read() == {("MR", 3): (1.01, 2, 3)}
    value.dataDouble = (1, 2, float("inf"))
    with pytest.raises(ValueError, match="COORD for node MR:3"):
        read()


@pytest.mark.parametrize("keys", [["FULL"], ["AXIAL"], ["MOMENT"], ["REBAR", "AXIAL"]])
def test_only_reinforced_section_results_replace_previous_cache_identity(keys):
    payload = {"output_selection": {"data": keys}}
    snapshot = numeric_config_snapshot(payload)
    old = dict(snapshot)
    assert old.pop("rebar_node_lookup_version") == 2
    assert stable_config_hash(old) != stable_config_hash(snapshot)
    assert "rebar_node_lookup_version" not in numeric_config_snapshot(
        dict(payload, reinforcement_mode="none")
    )
    for unaffected in (["REBAR"], ["REBAR", "LOAD_SHARING"], ["RF3"], []):
        assert "rebar_node_lookup_version" not in numeric_config_snapshot(
            {"output_selection": {"data": unaffected}}
        )


def test_moment_components_stream_selected_frames_with_reordered_columns(tmp_path):
    path = tmp_path / "rows.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "Instance",
                "CentroidZ_mm",
                "CentroidY_mm",
                "ElementAxialForce_TensionPositive_N",
                "SequenceIndex",
                "CentroidX_mm",
            ]
        )
        writer.writerow(["excluded", "not read", "", "", 1, ""])
        writer.writerow(["MR,1", 2, 3, 4, "2.0", -1])
        writer.writerow([])
        writer.writerow(["MR,2", 2, -1, -2, 2, 5])
    assert _bar_components(path, {2}) == {2: {2.0: [2, 14, 14]}}
