"""Verified CAE nodal XY reads for single assembly loading points.

Only the requested vectors are batched. Frame numbers, increments and times
still come from live frames. A rejected batch never contributes partial rows.
"""

import math
import struct
from time import perf_counter


def _extract(session, viewport, odb, data, active, variables, node, nodal):
    """This worker owns a private CAE session. Restore it even on VisError."""
    current = session.currentViewportName
    previous = data.activeFrames
    try:
        viewport.makeCurrent()
        data.setValues(activeFrames=active)
        curves = session.xyDataListFromField(
            odb=odb,
            outputPosition=nodal,
            variable=variables,
            nodeLabels=(("ASSEMBLY", (str(node),)),),
        )
        return [(curve.name, tuple(curve.data)) for curve in curves]
    finally:
        # The caller refuses to run with any pre-existing XY objects.
        # A failed restore must abort the scan, never contaminate the next one.
        try:
            for key in list(session.xyDataObjects.keys()):
                del session.xyDataObjects[key]
            data.setValues(activeFrames=previous)
            if current != session.currentViewportName:
                session.viewports[current].makeCurrent()
        except Exception as error:
            raise _RestoreError("无法恢复加载点批读前的 CAE 状态") from error


class _RestoreError(RuntimeError):
    pass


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
        session, viewport, odb, data, active, tuple(variables), node, nodal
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
