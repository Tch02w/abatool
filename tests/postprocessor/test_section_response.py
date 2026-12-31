import csv
import math
from types import SimpleNamespace

import pytest

from tests.abaqus.section_response_worker import read_patch, replay_stress
from tests.abaqus.verify_section_response import (
    compare_frame,
    reconstruct,
    reported,
    run_stage,
)


def test_traction_response_preserves_couple_with_zero_force():
    # Two rectangles of area 4 and 8 centered at (-3,0) and (3,1).
    weights = [(4, 0, 12), (8, 8, -24)]
    stress = [(2, -3, 10), (-1, 1.5, -5)]
    for point in ((0, 0, 0), (4, -2, 1), (80, -120, 900)):
        assert reconstruct(weights, stress, 4, point) == [0, 0, 0, -40, 240, 80]
    assert reconstruct(weights[:1], stress[:1], 4, (4, -2, 1)) == [
        8,
        -12,
        40,
        116,
        304,
        68,
    ]


def test_traction_response_keeps_small_remainder_and_sign():
    weights = [(1, 1, -1)] * 3
    stress = [(0, a, -a) for a in (1e18, -1.0, -1e18)]
    assert reconstruct(weights, stress, 0, (0, 0, 0)) == [0, -1, 1, 1, -1, -1]


@pytest.mark.parametrize(
    "weights,stress",
    [
        ([], []),
        ([(1, 0, 0)], []),
        ([(0, 0, 0)], [(0, 0, 0)]),
        ([(1, math.inf, 0)], [(0, 0, 0)]),
        ([(1, 0, 0)], [(0, 0, math.nan)]),
    ],
)
def test_invalid_influence_cells_rejected(weights, stress):
    with pytest.raises(ValueError):
        reconstruct(weights, stress, 2.0, (0, 0, 0))


def patch():
    names = ("B", "A")
    assembly = SimpleNamespace(instances={}, elementSets={})
    values = []
    members = []
    for name in names:
        nodes = [
            SimpleNamespace(
                label=i + 1,
                coordinates=(float(i % 2), float(i // 2 % 2), float(i // 4)),
            )
            for i in range(16)
        ]
        instance = SimpleNamespace(name=name, nodes=nodes)
        assembly.instances[name] = instance
        elements = []
        for i in range(1, 4):
            elements.append(
                SimpleNamespace(
                    label=i,
                    connectivity=tuple(range(4 * i - 3, 4 * i + 5)),
                    type="C3D8R",
                )
            )
            values.append(
                SimpleNamespace(
                    instance=instance,
                    elementLabel=i,
                    integrationPoint=1,
                    position="INTEGRATION_POINT",
                    localCoordSystem=None,
                    data=(i, ord(name), -i, 4, 5, 6),
                )
            )
        members.append(elements)
    assembly.elementSets["PAIR"] = SimpleNamespace(
        instanceNames=names, elements=members
    )
    field = SimpleNamespace(
        isComplex=False,
        componentLabels=("S33", "S13", "S23", "S12", "S11", "S22"),
        values=values,
    )
    odb = SimpleNamespace(
        rootAssembly=assembly,
        steps={
            "Load": SimpleNamespace(frames=[SimpleNamespace(fieldOutputs={"S": field})])
        },
    )
    return (
        odb,
        {"region": {"name": "PAIR"}, "frames": [{"step": "Load", "index": 0}]},
        values,
    )


def test_patch_keeps_only_immediate_neighbours_and_instance_keys():
    odb, request, values = patch()
    parts, keys, frames = read_patch(odb, request, 0.5, 4)
    assert [len(p[1]) for p in parts] == [2, 2]
    assert keys == [("A", 1), ("A", 2), ("B", 1), ("B", 2)]
    assert frames == [
        [
            [5, 6, 1, 4, 65, -1],
            [5, 6, 2, 4, 65, -2],
            [5, 6, 1, 4, 66, -1],
            [5, 6, 2, 4, 66, -2],
        ]
    ]
    with pytest.raises(ValueError, match="max-elements"):
        read_patch(odb, request, 0.5, 3)
    with pytest.raises(ValueError, match="mesh nodes"):
        read_patch(odb, request, 1.0, 4)
    values[1].localCoordSystem = (1, 0, 0)
    with pytest.raises(ValueError, match="global stress"):
        read_patch(odb, request, 0.5, 4)
    values.pop(1)
    with pytest.raises(ValueError, match="Missing patch stress"):
        read_patch(odb, request, 0.5, 4)


def test_csv_must_match_cae_and_reference_point(tmp_path):
    (tmp_path / "raw_sections").mkdir()
    raw = tmp_path / "raw_sections/frame_0_cut_0.csv"
    raw.write_text(
        "CutName,CutX,CutY,CutZ,StepName,FrameId,Fx,Fy,Fz,Mx,My,Mz\n"
        "RegionCut_0_0,0,0,3,Load,5,0,0,0,-40,240,80\n",
        encoding="utf8",
    )
    csv_path = tmp_path / "region_values.csv"
    names = (
        "Fx",
        "Fy",
        "Fz",
        "Mx",
        "My",
        "Mz",
        "N_normal",
        "M_torsion",
        "M_bending_magnitude",
    )
    with csv_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            (
                "step",
                "frame",
                "cut_index",
                "method",
                "plane_z",
                "normal_x",
                "normal_y",
                "normal_z",
                "moment_reference_x",
                "moment_reference_y",
                "moment_reference_z",
                "component",
                "value",
            )
        )
        for name, value in zip(
            names, [0, 0, 0, -40, 240, 80, 0, 80, math.hypot(40, 240)], strict=True
        ):
            writer.writerow(
                ("Load", 5, 0, "solid_section", 1, 0, 0, 1, 0, 0, 3, name, value)
            )
    request = {
        "frames": [{"step": "Load", "index": 5}],
        "section": {"momentPoint": [0, 0, 3]},
    }
    assert reported(tmp_path, request, 0, 1.0) == [[0, 0, 0, -40, 240, 80]]
    text = raw.read_text(encoding="utf8")
    for change in (
        text.replace("-40", "40"),
        text.replace(",3,Load", ",4,Load"),
        text.replace("Load,5", "Load,4"),
    ):
        raw.write_text(change, encoding="utf8")
        with pytest.raises(ValueError):
            reported(tmp_path, request, 0, 1.0)


def test_zero_exit_missing_response_is_not_success(tmp_path, monkeypatch):
    def run(*args, **kwargs):
        assert all(
            kwargs["env"][k] == str(tmp_path)
            for k in ("TMP", "TEMP", "TMPDIR", "ABQ_TMPDIR")
        )
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr("tests.abaqus.verify_section_response.subprocess.run", run)
    with pytest.raises(RuntimeError, match="No measure receipt"):
        run_stage(tmp_path, "fake.bat", "measure", "response.json")


def test_replay_preserves_raw_tensor_and_separates_in_plane_stress():
    s = (1, 2, 3, 4, 5, 6)
    assert replay_stress(s, "full") == s
    assert replay_stress(s, "inPlane") == (1, 2, 0, 4, 0, 0)
    assert replay_stress(s, "traction") == (0, 0, 3, 0, 5, 6)
    with pytest.raises(ValueError):
        replay_stress(s, "unknown")


def test_full_tensor_and_unit_differences_are_independent():
    target = [5, 7, 3, 0, 0, 0]
    replay = {
        "full": [5, 7, 3, 0, 0, -1],
        "inPlane": [0, 1, 0, 0, 0, 0],
        "traction": [5, 6, 3, 0, 0, 0],
    }

    def compare():
        return compare_frame(
            target, [(1, 0, 0)], [(1, 2, 3, 4, 5, 6)], 2, [0, 0, 2], replay
        )

    actual = compare()
    assert actual["delta"] == [0, -1, 0, 0, 0, 0] and not actual["signDifferences"]
    assert actual["replayDelta"] == [0, 0, 0, 0, 0, -1] and actual[
        "replaySignDifferences"
    ] == ["Mz"]
    replay["inPlane"][0] = math.nan
    with pytest.raises(ValueError, match="Invalid replay"):
        compare()
