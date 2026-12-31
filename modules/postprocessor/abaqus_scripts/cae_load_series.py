"""Verified CAE XY reads for loading points and concrete field availability.

Only the requested vectors are batched. The optional static-step index also
serves plots without loading points. A rejected batch contributes no rows.
"""

import math
import os
import re
import struct
from time import perf_counter


def _indexed_step(odb, display, index, name, first):
    """Join saved frame times to converged increments in the same live ODB."""
    job = odb.jobData
    if (
        str(job.analysisCode) != "ABAQUS_STANDARD"
        or str(job.version) != "Abaqus/Standard 2025"
        or str(job.precision) != "SINGLE_PRECISION"
        or os.path.normcase(os.path.abspath(display.name))
        != os.path.normcase(os.path.abspath(odb.name))
    ):
        return None
    steps = odb.steps
    step = steps[name]
    frames = step.frames
    size = len(frames)
    if (
        size - first <= 2
        or str(step.domain) != "TIME"
        or str(step.procedure) != "*STATIC"
        or len(step.loadCases)
    ):
        return None
    catalog = display.fieldSteps
    diagnostics = odb.diagnosticData.steps
    if len(catalog) != len(steps) or len(diagnostics) != len(steps):
        return None
    entry = catalog[index]
    record = diagnostics[index]
    if (
        len(entry) != 11
        or entry[0] != name
        or entry[2] != step.totalTime
        or record.number != step.number
        or record.isRiks
        or record.isPerturbation
    ):
        return None
    labels, times = entry[7:9]
    if (
        not isinstance(times, tuple)
        or len(times) != size
        or len(labels) != size
        or times[0] != 0.0
        or any(type(t) is not float or not math.isfinite(t) for t in times)
        or any(times[i - 1] >= times[i] for i in range(1, size))
    ):
        return None

    # A long run may have millions of increments and very few saved frames.
    # Bound the extra work and retain only matching times. A single-precision
    # collision at ANY saved time invalidates the entire step.
    increments = record.increments
    if len(increments) > max(1024, size * 32):
        return None
    wanted = set(times)
    numbers = {0.0: 0}
    for inc in increments:
        if not inc.isConverged:
            continue
        stamp = struct.unpack("f", struct.pack("f", inc.stepTimeCompleted))[0]
        if stamp in wanted:
            if stamp in numbers:
                return None
            numbers[stamp] = inc.number
    if len(numbers) != size:
        return None
    result = {}
    previous = -1
    for i, stamp in enumerate(times):
        number = numbers[stamp]
        # Descriptions alone are editable and contain rounded times. They
        # may veto a number, never supply one or adjust a timestamp.
        match = re.match(r"^Increment\s+([0-9]+):\s+Step Time\s*=", labels[i])
        if (
            type(number) is not int
            or number <= previous
            or not match
            or match[1] != str(number)
        ):
            return None
        previous = number
        if i < first:
            continue
        frame = None
        if i in (first, size - 1):
            frame = frames[i]
            if frame.frameValue != stamp or frame.incrementNumber != number:
                return None
        result[i] = stamp, number, frame
    return result


def indexed_step(odb, display, index, name, first, log):
    """An optional CAE catalog. Unavailable metadata means use raw frames."""
    try:
        result = _indexed_step(odb, display, index, name, first)
    except Exception as error:
        if not isinstance(
            error,
            (
                AttributeError,
                LookupError,
                TypeError,
                ValueError,
                OverflowError,
                RuntimeError,
                struct.error,
            ),
        ) and type(error).__name__ not in {"OdbError", "VisError", "AbaqusException"}:
            raise
        return None
    if result is not None:
        log(f"时间轴批读 · {name} · {len(result)} 帧 · 收敛增量与首尾原帧已核对")
    return result


def _extract(session, viewport, odb, data, active, variables, position, **labels):
    """This worker owns a private CAE session. Restore it even on VisError."""
    current = session.currentViewportName
    previous = data.activeFrames
    try:
        viewport.makeCurrent()
        data.setValues(activeFrames=active)
        curves = session.xyDataListFromField(
            odb=odb,
            outputPosition=position,
            variable=variables,
            **labels,
        )
        return [(curve.name, tuple(curve.data)) for curve in curves]
    finally:
        # The caller refuses to run with any pre-existing XY objects.
        # A failed restore must abort the scan, never contaminate the next one.
        try:
            try:
                for key in list(session.xyDataObjects.keys()):
                    del session.xyDataObjects[key]
                data.setValues(activeFrames=previous)
            finally:
                if current != session.currentViewportName:
                    session.viewports[current].makeCurrent()
        except Exception as error:
            raise _RestoreError("无法恢复 XY 批读前的 CAE 状态") from error


class _RestoreError(RuntimeError):
    pass


def _check_damage_step(session, viewport, odb, region, name, indexed, fields, ip):
    """Prove a concrete IP exists at every retained time, never infer a peak."""
    if len(session.xyDataObjects) or len(region.instanceNames) != len(region.elements):
        return False
    owner, element = next(
        (owner, group[0])
        for owner, group in zip(region.instanceNames, region.elements)
        if len(group)
    )
    # This check uses exactly one unambiguous scalar integration point.
    if not owner or element.type != "C3D8R":
        return False
    label = element.label
    first, last = min(indexed), max(indexed)
    data = session.odbData[odb.name]
    curves = _extract(
        session,
        viewport,
        odb,
        data,
        ((name, (f"{first}:-1",)),),
        tuple((field, ip) for field in sorted(fields)),
        ip,
        elementLabels=((owner, (str(label),)),),
    )
    expected = {f"{f} PI: {owner} E: {label} IP: 1": f for f in fields}
    base = float(odb.steps[name].totalTime)
    for key, points in curves:
        if key not in expected or len(points) != len(indexed):
            return False
        field = expected.pop(key)
        previous = -math.inf
        for i, (x, y) in enumerate(points, first):
            step_time, _, frame = indexed[i]
            stamp = struct.unpack("f", struct.pack("f", base + step_time))[0]
            if (
                x != stamp
                or not math.isfinite(x)
                or x <= previous
                or not math.isfinite(y)
            ):
                return False
            previous = x
            raw = data.steps[name].frames[f"Frame: {i}"].rawFieldVariables
            if tuple(raw[field].components):
                return False
            if i in (first, last):
                subset = frame.fieldOutputs[field].getSubset(
                    region=element, position=ip, readOnly=True
                )
                if len(subset.values) != 1:
                    return False
                value = subset.values[0]
                if (
                    value.instance.name != owner
                    or value.elementLabel != label
                    or value.position != ip
                    or value.integrationPoint != 1
                    or value.sectionPoint is not None
                    or str(value.precision) != "SINGLE_PRECISION"
                    or float(value.data) != y
                ):
                    return False
    return not expected


def damage_step(session, viewport, odb, region, name, indexed, fields, ip, log):
    """Only called with a validated static-step index and live endpoint frames."""
    try:
        if _check_damage_step(
            session, viewport, odb, region, name, indexed, fields, ip
        ):
            return True
    except (_RestoreError, MemoryError):
        raise
    except Exception as error:
        if not isinstance(
            error,
            (
                AttributeError,
                LookupError,
                OverflowError,
                RuntimeError,
                StopIteration,
                TypeError,
                ValueError,
                struct.error,
            ),
        ) and type(error).__name__ not in {"VisError", "OdbError", "AbaqusException"}:
            raise
    log(f"混凝土损伤场批读未通过核对 · {name} · 改用逐帧读取")
    return False


def _curves(
    session, viewport, odb, data, active, vectors, node, count, nodal, component
):
    expected = {}
    variables = []
    for field in vectors:
        components = tuple((component, field + str(i)) for i in (1, 2, 3))
        variables.append((field, nodal, components))
        for _, name in components:
            expected[f"{field}:{name} PI: ASSEMBLY N: {node}"] = name
    curves = _extract(
        session,
        viewport,
        odb,
        data,
        active,
        tuple(variables),
        nodal,
        nodeLabels=(("ASSEMBLY", (str(node),)),),
    )
    series = {}
    for label, points in curves:
        if label not in expected or len(points) != count:
            raise ValueError("加载点曲线名称或长度不匹配")
        series[expected.pop(label)] = points
    if expected:
        raise ValueError("缺少加载点曲线")
    return series


def _check_anchor(frame, region, node, vectors, load):
    outputs = frame.fieldOutputs
    for field in vectors:
        values = outputs[field].getSubset(region=region).values
        if len(values) != 1:
            raise ValueError("加载点原始场数量不匹配")
        value = values[0]
        if (
            str(value.precision) != "SINGLE_PRECISION"
            or str(value.position) != "NODAL"
            or value.nodeLabel != node
            or value.localCoordSystem is not None
            or len(value.data) != 3
        ):
            raise ValueError("加载点原始场精度或坐标系不适用")
        if any(float(v) != load[field + str(i)] for i, v in enumerate(value.data, 1)):
            raise ValueError("加载点曲线与原始场不匹配")


def _read(
    session, viewport, odb, region, vectors, steps, frames, progress, nodal, component
):
    job = odb.jobData
    if (
        str(job.analysisCode) != "ABAQUS_STANDARD"
        or str(job.precision) != "SINGLE_PRECISION"
        or str(job.version) != "Abaqus/Standard 2025"
        or tuple(region.instanceNames) != ("ASSEMBLY",)
        or len(region.nodes) != 1
        or len(region.nodes[0]) != 1
        or len(session.xyDataObjects)
    ):
        return None
    node = region.nodes[0][0].label
    data = session.odbData[odb.name]
    active = []
    intervals = {}
    count = 0
    for i, name in enumerate(steps):
        step = odb.steps[name]
        first = int(i > 0)
        size = len(step.frames)
        if (
            str(step.domain) != "TIME"
            or str(step.procedure) != "*STATIC"
            or len(step.loadCases)
            or size <= first
        ):
            return None
        active.append((name, (f"{first}:-1",)))
        intervals[name] = first, size - 1, float(step.totalTime)
        count += size - first
    if count <= 2 * len(steps):
        return None
    series = _curves(
        session,
        viewport,
        odb,
        data,
        tuple(active),
        vectors,
        node,
        count,
        nodal,
        component,
    )
    rows = []
    previous = -math.inf
    for row, frame in frames:
        name, index = row["StepName"], row["FrameIndex"]
        first, last, base = intervals[name]
        # XY abscissae are float32 absolute times (including restart offset).
        # Do not publish them or align by nearest time. Reject collisions.
        time = struct.unpack("f", struct.pack("f", base + row["StepTime"]))[0]
        if not math.isfinite(time) or time <= previous:
            raise ValueError("加载点时间不唯一")
        previous = time
        raw = data.steps[name].frames[f"Frame: {index}"].rawFieldVariables
        for field in vectors:
            if tuple(raw[field].components) != tuple(field + str(i) for i in (1, 2, 3)):
                raise ValueError("场分量不完整")
        load = {}
        for key, values in series.items():
            x, y = values[len(rows)]
            if x != time or not math.isfinite(y):
                raise ValueError("加载点曲线时刻或数值无效")
            load[key] = float(y)
        if index in (first, last):
            _check_anchor(frame, region, node, vectors, load)
        row.update(load=load, ranges={})
        rows.append(row)
        if progress:
            progress(row)
    if len(rows) != count:
        raise ValueError("批读帧数与原始帧数不同")
    return rows


def try_read(
    session,
    viewport,
    odb,
    region,
    vectors,
    steps,
    frames,
    progress,
    nodal,
    component,
    log,
):
    if not vectors.keys() <= {"U", "RF"}:
        return None
    started = perf_counter()
    try:
        result = _read(
            session,
            viewport,
            odb,
            region,
            vectors,
            steps,
            frames,
            progress,
            nodal,
            component,
        )
    except (_RestoreError, MemoryError):
        raise
    except Exception as error:
        # VisError has no importable module in CAE 2025. Don't turn unrelated
        # failures such as OS errors, cancellation or coding mistakes into retries.
        if not isinstance(
            error,
            (
                ValueError,
                TypeError,
                LookupError,
                AttributeError,
                OverflowError,
                RuntimeError,
            ),
        ) and type(error).__name__ not in {"VisError", "OdbError", "AbaqusException"}:
            raise
        log(f"加载点批读未通过核对（{type(error).__name__}），改用逐帧读取")
        return None
    if result is not None:
        log(
            f"加载点批读 · {len(result)} 帧 · 各步首尾已核对 · 用时 {perf_counter() - started:.2f} 秒"
        )
    return result
