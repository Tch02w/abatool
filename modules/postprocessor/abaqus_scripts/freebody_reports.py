"""Abaqus 2025 XY FreeBody reports. Preserve the original 100-row CSV contract."""

import csv
import math
import struct
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

_HEADER = b"CutName,CutX,CutY,CutZ,StepName,FrameId,Time,Fx,Fy,Fz,Mx,My,Mz"
_NAME = b"PILE_CON_XY_100"


class ReportMismatch(ValueError):
    """The single-cut path cannot demonstrate agreement with this CAE report."""


@contextmanager
def report_viewport(viewport, release, count):
    """Pause redraw in the worker's private viewport, never frame selection."""
    pause = getattr(viewport, "disableRefresh", None)
    resume = getattr(viewport, "enableRefresh", None)
    if str(release) != "2025" or count != 100 or not callable(pause) or not callable(resume):
        yield
        return
    pause()
    try:
        yield
    finally:
        resume()


def _single(value):
    return struct.unpack("f", struct.pack("f", value))[0]


def _offsets(low, high, count):
    # Observed in CAE 2025: count-1 samples and the active plane, in order.
    # Round the pitch and product separately, just as in the native report.
    pitch = _single(_single(high - low) / (count - 2))
    result = [_single(low + _single(pitch * i)) for i in range(count - 1)]
    result.insert(count // 2, 0.0)
    return result


def _plan(release, count, low, high, position):
    if str(release) != "2025" or count != 100 or position != 0.0:
        return None
    if not (0 < high < 1e30 and low == -high and high == _single(high)):
        return None
    offsets = _offsets(low, high, count)
    if offsets[49] != 0.0 or offsets[-1] != high or len(set(offsets)) != 99:
        return None
    probes = _offsets(low, high, 9)
    shared = set(offsets).intersection(probes)
    if not {low, 0.0, high}.issubset(shared) or len(shared) < 5:
        return None
    return offsets, probes


def _read_report(path, count, item):
    lines = path.read_bytes().splitlines(keepends=True)
    path.unlink()
    if len(lines) != count + 1 or lines[0].rstrip(b"\r\n") != _HEADER:
        raise ReportMismatch("unexpected CSV header or row count")
    result = []
    for index, line in enumerate(lines[1:]):
        name, _, rest = line.partition(b",")
        if name != _NAME + (str(index).encode("ascii") if index else b""):
            raise ReportMismatch("unexpected cut label")
        try:
            fields = next(csv.reader([line.decode("utf-8")], strict=True))
            if (
                len(fields) != 13
                or fields[4].strip() != item["StepName"]
                or int(fields[5]) != item["FrameIndex"]
                or not all(math.isfinite(float(v)) for v in fields[1:4] + fields[6:])
            ):
                raise ReportMismatch("different step, frame or nonfinite result")
        except (ValueError, csv.Error, StopIteration) as exc:
            raise ReportMismatch("invalid cut row") from exc
        result.append((float(fields[3]), fields[6], rest))
    return lines[0], result


def _assemble(folder, plan, item, cut, set_count, write):
    offsets, probes = plan
    scratch = Path(folder) / "report.csv"
    set_count(len(probes))
    write(str(scratch))
    header, reference = _read_report(scratch, len(probes), item)
    anchors = dict(zip(probes, reference))
    center, frame_time, _ = anchors[0.0]
    set_count(1)
    result = [header]
    previous = None
    for index, offset in enumerate(offsets):
        cut.setValues(position=offset)
        if cut.position != offset:
            raise ReportMismatch("cut position changed")
        write(str(scratch))
        current, rows = _read_report(scratch, 1, item)
        z, row_time, values = rows[0]
        if current != header or (offset in anchors and anchors[offset] != rows[0]):
            raise ReportMismatch("native cross-check failed")
        # The original XY cut is perpendicular to Z. Abaqus rounds the
        # centroid in single precision. Reject drift even outside the probes.
        tolerance = 8 * 2**-23 * max(1.0, abs(center), abs(offset), abs(z))
        if row_time != frame_time or abs((z - center) - offset) > tolerance:
            raise ReportMismatch("inconsistent frame time or cut elevation")
        if previous is not None and (z < previous or (z == previous) != (index == 50)):
            raise ReportMismatch("unexpected section order")
        previous = z
        suffix = str(index).encode("ascii") if index else b""
        result.append(_NAME + suffix + b"," + values)
    return b"".join(result), len(set(probes).intersection(offsets))


def write_section_report(path, item, release, count, bounds, cut, set_count, write):
    """Run the original full-frame operation if the guarded fast path is unsuitable."""
    position = cut.position
    plan = _plan(release, count, bounds[0], bounds[1], position)
    if plan is None:
        write(path)
        return "native", 0
    try:
        try:
            with TemporaryDirectory(dir=Path(path).parent, prefix=".cut-") as folder:
                report, anchors = _assemble(folder, plan, item, cut, set_count, write)
        finally:
            cut.setValues(position=position)
            set_count(count)
    except ReportMismatch:
        write(path)
        return "fallback", 0
    Path(path).write_bytes(report)
    return "verified", anchors
