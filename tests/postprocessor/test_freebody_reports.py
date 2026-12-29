"""Exercise report selection, independent native checkpoints and reset on failure."""

from pathlib import Path

import pytest

from modules.postprocessor.abaqus_scripts.freebody_reports import (
    _plan,
    report_viewport,
    write_section_report,
)
from modules.postprocessor.runner_parallel import _numeric_progress

HEAD = "CutName,CutX,CutY,CutZ,StepName,FrameId,Time,Fx,Fy,Fz,Mx,My,Mz\r\n"
FRAME = {"StepName": "Load", "FrameIndex": 3}


def report(positions):
    return (
        HEAD
        + "".join(
            f"PILE_CON_XY_100{index or ''}, 0, 0, {z + 200}, Load, 3, +1.00, 0, 0, {z * 2}, 0, 0, 0 \r\n"
            for index, z in enumerate(positions)
        )
    ).encode("ascii")


class Fixture:
    def __init__(self, fault=""):
        self.position = 0.0
        self.fault = fault
        self.mode = 100
        self.requests = []
        self.calls = []

    def setValues(self, *, position):
        self.position = position

    def set_count(self, n):
        self.mode = n

    def write(self, path):
        self.calls.append(self.mode)
        if self.mode == 100:
            assert self.position == 0.0
            raw = b"original report"
        elif self.mode == 9:
            # independent specification of the native CAE 9-cut sampling grid
            raw = report([-49.0, -35.0, -21.0, -7.0, 0.0, 7.0, 21.0, 35.0, 49.0])
            if self.fault == "probe":
                raw = raw.replace(b" -70.0,", b" -99.0,")
        else:
            assert self.mode == 1
            self.requests.append(self.position)
            raw = report([self.position])
            if self.position == -48.0:
                if self.fault == "missing":
                    raw = HEAD.encode("ascii")
                if self.fault == "frame":
                    raw = raw.replace(b" Load, 3,", b" Load, 9,")
                if self.fault == "time":
                    raw = raw.replace(b"+1.00", b"+4.00")
                if self.fault == "nan":
                    raw = raw.replace(b" -96.0,", b" NaN,")
                if self.fault == "elevation":
                    raw = raw.replace(b" 152.0,", b" 152.2,")
                if self.fault == "io":
                    raise OSError("worker could not write")
        Path(path).write_bytes(raw)

    def execute(self, path, version="2025"):
        return write_section_report(
            path, FRAME, version, 100, (-49.0, 49.0), self, self.set_count, self.write
        )


def test_preserves_original_binary_csv_order_and_repeated_plane(tmp_path):
    case = Fixture()
    path = tmp_path / "raw.csv"
    assert case.execute(path) == ("verified", 9)
    positions = [float(z) for z in range(-49, 1)] + [float(z) for z in range(50)]
    assert case.requests == positions
    assert path.read_bytes() == report(positions)
    assert list(tmp_path.iterdir()) == [path]
    assert case.mode == 100 and case.position == 0.0


@pytest.mark.parametrize(("limit", "matches"), [(4244.6875, 8), (7240.9375, 6)])
def test_observed_native_position_rounding(limit, matches):
    values, probes = _plan("2025", 100, -limit, limit, 0.0)
    assert len(values) == 100 and values[49:51] == [0.0, 0.0]
    assert values == sorted(values)
    assert len(set(probes) & set(values)) == matches


@pytest.mark.parametrize(
    "fault", ["probe", "missing", "frame", "time", "nan", "elevation"]
)
def test_invalid_row_or_disagreement_recomputes_entire_frame(tmp_path, fault):
    case = Fixture(fault)
    path = tmp_path / "raw.csv"
    assert case.execute(path) == ("fallback", 0)
    assert case.calls[-1] == 100 and case.calls.count(100) == 1
    assert path.read_bytes() == b"original report"
    assert list(tmp_path.iterdir()) == [path]


def test_io_failure_never_creates_final_file(tmp_path):
    case = Fixture("io")
    with pytest.raises(OSError, match="worker could not write"):
        case.execute(tmp_path / "raw.csv")
    assert not list(tmp_path.iterdir())
    assert case.mode == 100 and case.position == 0.0


def test_other_configurations_retain_standard_report(tmp_path):
    case = Fixture()
    assert case.execute(tmp_path / "raw.csv", "2024") == ("native", 0)
    assert case.calls == [100]
    assert _plan("2025", 18, -49, 49, 0) is None
    assert _plan("2025", 100, -49, 48, 0) is None
    assert _plan("2025", 100, -49, 49, 1) is None
    assert _plan("2025", 100, -0.1, 0.1, 0) is None


def test_method_log_reports_verified_and_native_paths():
    assert "已核对 8 个位置" in _numeric_progress("FREEBODY_REPORT|2|verified|8|1.081")
    assert "已改用整帧计算" in _numeric_progress("FREEBODY_REPORT|7|fallback|0|18.410")
    assert "整帧计算" in _numeric_progress("FREEBODY_REPORT|0|native|0|15.920")
    assert _numeric_progress("FREEBODY_REPORT|1|unknown") == "FREEBODY_REPORT|1|unknown"


class Viewport:
    def __init__(self):
        self.operations = []

    def disableRefresh(self):
        self.operations.append("pause")

    def enableRefresh(self):
        self.operations.append("resume")


def test_redraw_is_restored_once_after_all_reports_and_on_failure():
    viewport = Viewport()
    with report_viewport(viewport, "2025", 100):
        viewport.operations.extend(["first", "last"])
    assert viewport.operations == ["pause", "first", "last", "resume"]
    with pytest.raises(OSError, match="report"), report_viewport(viewport, "2025", 100):
        raise OSError("report failed")
    assert viewport.operations[-2:] == ["pause", "resume"]


def test_other_versions_counts_and_missing_viewport_keep_original_behavior():
    viewport = Viewport()
    with report_viewport(viewport, "2024", 100), report_viewport(viewport, "2025", 5):
        assert not viewport.operations
    viewport.enableRefresh = None
    with report_viewport(viewport, "2025", 100), report_viewport(None, "2025", 100):
        assert not viewport.operations
    assert not viewport.operations
