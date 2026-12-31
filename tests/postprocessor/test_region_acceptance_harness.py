import csv
import math
import sys
from pathlib import Path, PureWindowsPath
from types import SimpleNamespace

import pytest

from tests.abaqus import verify_paired_sections, verify_region_fixture
from tests.abaqus.read_section_reference import cross_section, section_terms


def test_reference_cross_section_integrates_a_curved_face():
    # Height varies with x. At z=1 the section is bounded by y=1+1/(2+x).
    nodes = [(x, y, 0) for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))]
    nodes.extend((x, y, 2 + x) for x, y in ((0, 0), (1, 0), (1, 2), (0, 2)))
    a = math.log(1.5)
    exact = 1 + a, (1.5 - 2*a)/(1 + a), (0.5 + a + 1/12)/(1 + a)
    assert cross_section(nodes, 1) == pytest.approx(exact, abs=2e-12)
    assert cross_section(nodes, 4) is None
    with pytest.raises(ValueError, match="away from mesh nodes"):
        cross_section(nodes, 2)
    assert section_terms((4, -3, 0), (2, -3, 10), 1, (4, -2, 1)) == (8, -12, 40, 80, 280, 68)


def test_fixture_check_requires_every_component_once_and_preserves_sign(tmp_path):
    rows = list(verify_paired_sections.expected("request"))
    assert len(rows) == 72
    assert [values[0] for _, values in rows[:6]] == [0, 0, 0, -40, 240, 80]
    path = tmp_path / "cut.csv"

    def check(data):
        with path.open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.writer(stream)
            writer.writerow(("step", "frame", "cut_index", "component", "method", "position", "instance",
                             "value", "plane_x", "plane_y", "plane_z", "normal_x", "normal_y", "normal_z",
                             "moment_reference_x", "moment_reference_y", "moment_reference_z"))
            for key, values in data:
                writer.writerow((*key, "solid_section", "SECTION_CUT", "", *values))
        return verify_paired_sections.verify("request", path)

    assert check(reversed(rows)) == (72, 0)
    with pytest.raises(ValueError, match="duplicate"):
        check(rows[:-1] + [rows[0]])
    with pytest.raises(ValueError, match="Missing"):
        check(rows[:-1])
    key, values = rows[3]
    rows[3] = key, (40, *values[1:])
    with pytest.raises(ValueError, match="expected -40"):
        check(rows)


@pytest.mark.parametrize("path", [r"C:\Temp", r"c:\sample.odb", r"\\?\C:\Temp"])
def test_system_drive_rejected_without_creating_a_fixture(path):
    with pytest.raises(ValueError, match="non-C"):
        verify_region_fixture.check_drive(PureWindowsPath(path))


def test_incomplete_fixture_stops_before_any_extraction_even_when_exit_zero(tmp_path, monkeypatch):
    commands = []
    def run(command, **kwargs):
        commands.append(command)
        assert Path(command[-1]).parent == kwargs["cwd"]
        for key in ("TEMP", "TMP", "TMPDIR", "ABQ_TMPDIR"):
            assert Path(kwargs["env"][key]) == kwargs["cwd"]
        Path(command[-1]).write_bytes(b"incomplete ODB")
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr(verify_region_fixture.subprocess, "run", run)
    monkeypatch.setattr(sys, "argv", ["verify", "--abaqus", "fake.bat", "--output-parent", str(tmp_path)])
    with pytest.raises(RuntimeError, match="Fixture creation did not finish"):
        verify_region_fixture.main()
    assert len(commands) == 1
