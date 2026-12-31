"""Read requested loading point vectors and original history samples.

Used by Abaqus Python and the CAE pre-scan. No GUI or host dependencies.
"""

from __future__ import annotations

import bisect
import json
import math
import os
import re
import sys
from collections.abc import Iterable
from time import perf_counter
from typing import Any

TIME = (
    "SequenceIndex",
    "StepIndex",
    "StepName",
    "FrameIndex",
    "IncrementNumber",
    "StepTime",
    "TotalTime",
)


# The control plane and isolated CAE scanner use the very same frame policy.
def parse_sequence_expression(text: str, available: Iterable[int]) -> list[int]:
    """Parse ``1,3,5-8`` against the canonical sequence-index catalog."""
    allowed = {int(value) for value in available}
    selected: set[int] = set()
    for raw_token in text.replace("，", ",").split(","):
        token = raw_token.strip()
        if not token:
            continue
        if "-" in token:
            left, right = token.split("-", 1)
            start, end = int(left.strip()), int(right.strip())
            if start > end:
                start, end = end, start
        else:
            start = end = int(token)
        # Stop at the first unavailable frame. An out-of-range endpoint must
        # not allocate indices that are absent from the actual ODB catalog.
        for index in range(start, end + 1):
            if index not in allowed:
                raise ValueError(f"时程序号不存在：{index}")
            selected.add(index)
    if not selected:
        raise ValueError("手动选择帧不能为空")
    return sorted(selected)


def choose_sequences(
    scan: dict[str, Any], mode: str, expression: str = "", *, prefracture_override: int = -1
) -> list[int]:
    catalog = [int(item["SequenceIndex"]) for item in scan["frame_catalog"]]
    if not catalog:
        raise ValueError("所选 Step 范围没有可用帧")
    if mode == "last":
        # Resolve against this member's canonical time rows, never the
        # last field-bearing frame or a frame count from a different ODB.
        return [catalog[-1]]
    if prefracture_override >= 0 and prefracture_override not in catalog:
        raise ValueError(f"断裂前帧序号不存在：{prefracture_override}")
    if mode == "all":
        return catalog
    if mode == "manual":
        return parse_sequence_expression(expression, catalog)
    if mode == "auto":
        chosen = [catalog[-1]]
        prefracture = (
            prefracture_override if prefracture_override >= 0
            else scan.get("auto_detection", {}).get("prefracture_sequence_index")
        )
        if prefracture is not None:
            if int(prefracture) not in catalog:
                raise ValueError(f"自动识别的断裂前帧序号不存在：{prefracture}")
            chosen.append(int(prefracture))
        return sorted(set(chosen))
    raise ValueError(f"未知帧模式：{mode}")


def static_sequences(scan, plan):
    return set(choose_sequences(
        scan, plan["mode"], plan["expression"], prefracture_override=plan["override"]
    ))


def loading_point_vectors(sequence, outputs, region, load_set):
    """The full 3D table promises all six translational components."""
    vectors = {"U": ("U1", "U2", "U3"), "RF": ("RF1", "RF2", "RF3")}
    row = {"SequenceIndex": sequence}
    _load_components(row, outputs, vectors, region, load_set, {})
    return {key: [row["load"][name] for name in names] for key, names in vectors.items()}


def _load_components(row, outputs, vectors, region, load_set, siblings):
    components = {}
    for field, names in vectors.items():
        if field not in outputs:
            raise ValueError(
                "Missing {} at sequence {}".format(field, row["SequenceIndex"])
            )
        values = outputs[field].getSubset(region=region).values
        if not len(values):
            raise ValueError(
                "No {} for {} at sequence {}".format(
                    field, load_set, row["SequenceIndex"]
                )
            )
        # One subset returns the entire vector. Retain another direction only
        # if it exists at every node and every frame, without opening more fields.
        sums = dict.fromkeys(names, 0.0)
        for i in (1, 2, 3):
            key = field + str(i)
            if key in siblings:
                sums[key] = 0.0
        for value in values:
            data = (
                value.dataDouble
                if str(getattr(value, "precision", "")) == "DOUBLE_PRECISION"
                else value.data
            )
            for name in tuple(sums):
                index = int(name[-1]) - 1
                try:
                    component = data[index]
                    if isinstance(component, bool):
                        raise TypeError
                    total = sums[name] + float(component)
                    if not math.isfinite(total):
                        raise ValueError
                except (IndexError, ValueError, TypeError, OverflowError):
                    if name in siblings:
                        del siblings[name], sums[name]
                        continue
                    raise ValueError(
                        "Invalid {} at sequence {}".format(
                            name, row["SequenceIndex"]
                        )
                    ) from None
                sums[name] = total
        for name, total in sums.items():
            if name in siblings:
                siblings[name].append(total)
            else:
                components[name] = total
    row["load"] = components


def _verified_timeline(steps, names, start, end, verified, observe, progress=None):
    """Recheck the live step layout, without opening every ODB frame object."""
    rows = []
    mismatch = "缓存时间轴与当前分析步或帧号不一致，请勾选“本次强制重扫”重新读取"
    for step_index in range(start, end + 1):
        name = names[step_index]
        count = len(steps[name].frames)
        for index in range(1 if step_index > start else 0, count):
            seq = len(rows)
            if seq >= len(verified):
                raise ValueError(mismatch)
            values = verified[seq]
            if (
                len(values) != len(TIME)
                or tuple(values[:4]) != (seq, step_index, name, index)
                or any(type(values[i]) is not int for i in (0, 1, 3, 4))
                or not all(math.isfinite(t) for t in values[5:])
            ):
                raise ValueError(mismatch)
            row = dict(zip(TIME, values), ranges={})
            if observe is not None:
                observe(row, None, None)
            rows.append(row)
            if progress:
                progress(row)
    if not rows or len(rows) != len(verified):
        raise ValueError(mismatch)
    return rows


def viewport_tails(display, config, steps, names, before):
    """Read only elapsed times of earlier steps from a matching CAE 2025 view.

    fieldSteps[8] contains numeric frame times. Step periods can exceed the
    final saved time and frame descriptions can contain arbitrary text.
    Return no shortcuts on a different layout, model or analysis domain.
    """
    if not before or display is None or str(config.get("settings", {}).get("local_abaqus_release")) != "2025":
        return {}
    try:
        if os.path.normcase(os.path.abspath(display.name)) != os.path.normcase(os.path.abspath(config["odb_path"])):
            return {}
        catalog = display.fieldSteps
        if len(catalog) != len(names) or any(s[0] != name for s, name in zip(catalog, names)):
            return {}
        tails = {}
        for name, item in zip(names[:before], catalog):
            step = steps[name]
            if str(step.domain) != "TIME" or len(item) != 11:
                return {}
            times = item[8]
            if not isinstance(times, tuple) or len(times) != len(step.frames) or len(item[7]) != len(times):
                return {}
            if times:
                last = times[-1]
                if type(last) is not float or not math.isfinite(last) or last < 0:
                    return {}
                tails[name] = last
        return tails
    except (AttributeError, IndexError, KeyError, RuntimeError, TypeError, ValueError):
        return {}


def _step_end(name, frames, count, tails):
    if tails and name in tails:
        return tails[name]
    return float(frames[count - 1].frameValue)


def attach_engineering_frames(steps, names, rows, *, tails=None):
    """Reopen only the target frames and the step tails needed for total time.

    The caller has checked the complete step layout with _verified_timeline.
    Never use cached values to compute a cut or a reinforcement stress.
    """
    offset = 0.0
    current = 0
    frames = steps[names[current]].frames
    for row in rows:
        step = row["StepIndex"]
        if step < current:
            raise ValueError("工程表选帧未按分析步排序")
        while current < step:
            count = len(frames)
            if count:
                offset += _step_end(names[current], frames, count, tails)
            current += 1
            frames = steps[names[current]].frames
        frame = frames[row["FrameIndex"]]
        time = float(frame.frameValue)
        if (
            time != row["StepTime"]
            or int(frame.incrementNumber) != row["IncrementNumber"]
            or offset + time != row["TotalTime"]
        ):
            raise ValueError("工程表原始帧与预扫描时间轴不一致，请勾选“本次强制重扫”重新读取")
        row["frame"] = frame


def iter_timed_frames(steps, names, start, end, *, tails=None, index_step=None):
    """Yield one timestamp row and a frame per canonical sequence.

    CAE pre-scans can omit interior frame handles after verifying a whole
    step. All raw consumers keep every handle. A start inside the analysis still
    includes time from earlier steps, even when their frames are not emitted.
    """
    sequence = 0
    offset = 0.0
    for step_index, name in enumerate(names[: end + 1]):
        frames = steps[name].frames
        count = len(frames)
        last_time = None
        if step_index >= start:
            # Avoid materializing the duplicate frame at a step boundary.
            first = int(step_index > start)
            indexed = index_step(step_index, name, first) if index_step else None
            for index in range(first, count):
                if indexed is None:
                    frame = frames[index]
                    time = float(frame.frameValue)
                    increment = int(frame.incrementNumber)
                else:
                    time, increment, frame = indexed[index]
                last_time = time
                row = {
                    "SequenceIndex": sequence,
                    "StepIndex": step_index,
                    "StepName": name,
                    "FrameIndex": index,
                    "IncrementNumber": increment,
                    "StepTime": time,
                    "TotalTime": offset + time,
                }
                yield row, frame
                sequence += 1
        if step_index < end and count:
            # Only preceding steps and a one-frame continuation have no
            # retained timestamp. In that case the actual tail is required.
            offset += last_time if last_time is not None else _step_end(name, frames, count, tails)


def _frame_progress(steps, names, start, end, log):
    """Count canonical frames only if a read lasts long enough to report."""
    started = last = perf_counter()
    total = None

    def completed(row):
        nonlocal last, total
        now = perf_counter()
        if now - last < 5:
            return
        if total is None:
            total = sum(
                max(0, len(steps[name].frames) - (index > start))
                for index, name in enumerate(names[start : end + 1], start)
            )
        name = " ".join(row["StepName"].splitlines())
        log(
            f"时间轴已核对 {row['SequenceIndex'] + 1}/{total} 帧 · {name} · "
            f"步内帧号 {row['FrameIndex']} · 已用 {now - started:.1f} 秒"
        )
        last = now

    return completed


def paired_vector(data):
    """Return the complementary translation vector for a section-table scan."""
    if not {"AXIAL", "MOMENT", "REBAR"}.intersection(data):
        return ()
    fields = {k[:-1] for k in data if k[:-1] in ("U", "RF", "UR", "RM")}
    if fields == {"U"}:
        return ("RF1", "RF2", "RF3")
    if fields == {"RF"}:
        return ("U1", "U2", "U3")
    return ()


def _start_pair(config, region, pair):
    if config.get("scan_fields") != []:
        return
    keys = paired_vector(config["output_selection"]["data"])
    if not keys:
        return
    try:
        nodes = region.nodes
        if len(nodes) == 1 and len(nodes[0]) == 1:
            pair.update((key, []) for key in keys)
    except (AttributeError, IndexError, TypeError, RuntimeError):
        return


def _read_pair(sequence, outputs, region, load_set, pair):
    # Reuse this frame's open field repository, never reopen a frame for a hint.
    row = {"SequenceIndex": sequence}
    field = next(iter(pair))[:-1]
    try:
        _load_components(row, outputs, {field: tuple(pair)}, region, load_set, {})
    except (ValueError, IndexError, KeyError, AttributeError, TypeError, ArithmeticError, RuntimeError):
        # Missing or invalid optional values cannot invalidate requested data.
        # An empty dictionary also disables this read for all subsequent frames.
        pair.clear()
        return
    for key, column in pair.items():
        column.append(row["load"][key])


def _step_range(names, config):
    for key in ("start_step", "end_step"):
        if config[key] not in names:
            raise ValueError(f"找不到分析步“{config[key]}”，请重新读取结构并检查分析步范围。")
    start, end = names.index(config["start_step"]), names.index(config["end_step"])
    if end < start:
        raise ValueError("结束分析步早于起始分析步，请检查分析步范围。")
    return start, end


def timeline(odb, config, observe=None, *, verified=None, siblings=None, display=None, log=None,
             batch=None, pair=None, index_step=None):
    """Pass the live frame and any already needed load repository to the observer."""
    if pair is not None:
        pair.clear()
    steps = odb.steps
    names = list(steps.keys())
    start, end = _step_range(names, config)
    vectors = {}
    for key in config.get("output_selection", {}).get("data", ()):
        if key[:-1] in ("U", "UR", "RF", "RM") and key[-1:] in ("1", "2", "3"):
            vectors.setdefault(key[:-1], []).append(key)
    if siblings is None:
        siblings = {}
    else:
        siblings.clear()
        for field, requested in vectors.items():
            for i in (1, 2, 3):
                key = field + str(i)
                if key not in requested:
                    siblings[key] = []
    progress = _frame_progress(steps, names, start, end, log) if log else None
    if vectors:
        region = odb.rootAssembly.nodeSets[config["load_set"]]
        if pair is not None:
            _start_pair(config, region, pair)
    elif verified is not None:
        return _verified_timeline(steps, names, start, end, verified, observe, progress)
    catalog = []
    tails = viewport_tails(display, config, steps, names, start)
    if vectors and batch is not None:
        frames = iter_timed_frames(steps, names, start, end, tails=tails, index_step=index_step)
        collected = batch(region, vectors, names[start : end + 1], frames, progress)
        if collected is not None:
            selected = {key for fields in vectors.values() for key in fields}
            for row in collected:
                values = row["load"]
                for key, column in siblings.items():
                    column.append(values[key])
                row["load"] = {key: value for key, value in values.items() if key in selected}
                if observe is not None:
                    observe(row, None, None)
            return collected
    # A rejected XY batch needs real fields on every frame, including interiors.
    for row, frame in iter_timed_frames(steps, names, start, end, tails=tails,
                                        index_step=None if vectors else index_step):
        row["ranges"] = {}
        outputs = frame.fieldOutputs if vectors else None
        if observe is not None:
            observe(row, frame, outputs)
        if vectors:
            _load_components(row, outputs, vectors, region, config["load_set"], siblings)
            if pair:
                _read_pair(row["SequenceIndex"], outputs, region, config["load_set"], pair)
        catalog.append(row)
        if progress:
            progress(row)
    if not catalog:
        raise ValueError("No frames in requested steps")
    return catalog


def history_value_at(data, times, target_time):
    """Linearly align one History Output series to a field-output frame time."""

    if not data:
        return None
    position = bisect.bisect_left(times, float(target_time))
    if position <= 0:
        return float(data[0][1])
    if position >= len(data):
        return float(data[-1][1])
    right_time, right_value = data[position]
    left_time, left_value = data[position - 1]
    right_time = float(right_time)
    left_time = float(left_time)
    if abs(right_time - float(target_time)) <= 1.0e-10:
        return float(right_value)
    if abs(right_time - left_time) <= 1.0e-14:
        return float(right_value)
    ratio = (float(target_time) - left_time) / (right_time - left_time)
    return float(left_value) + ratio * (float(right_value) - float(left_value))


def contact_history_column(output_name):
    """Return a stable column for root-key or pile-soil contact histories."""

    upper = str(output_name).upper()
    variable = upper.strip().split()[0] if upper.strip() else ""
    key_match = re.search(r"KEY(?:[_\- ]+\d+)+", upper)
    if key_match and variable in ("CFN1", "CFN2", "CFN3", "CFNM"):
        key_name = re.sub(r"[_\- ]+", "_", key_match.group(0))
        return f"{key_name}_{variable}_N"
    if (
        not key_match
        and "PILE" in upper
        and variable in (
            "CFN1", "CFN2", "CFN3", "CFNM",
            "CFS1", "CFS2", "CFS3", "CFSM",
        )
    ):
        return f"PILE_{variable}_N"
    if "KEY" in upper:
        return str(output_name).strip()
    return ""


class MissingHistoryError(ValueError):
    """Expected request failure, already explained by a complete worker diagnostic."""


def _history_sources(steps, names, history, *, align, inventory=None):
    """Read samples once. Keep only plain values, never ODB objects."""
    sources, metadata, columns = {}, [], set()
    for name in names:
        groups = sources[name] = {}
        for region, source in steps[name].historyRegions.items():
            for channel, output in source.historyOutputs.items():
                key = (channel.upper().split() or [""])[0]
                # An opt-in raw scan can prove that it read every channel the
                # engineering table would use. Never read extra data to do so.
                if inventory is not None and key not in history and contact_history_column(channel):
                    inventory.clear()
                    inventory = None
                column = contact_history_column(channel) if align else ""
                if key not in history and not column:
                    continue
                series = []
                data = output.data
                if data is None:
                    continue
                before = len(history[key]) if inventory is not None else 0
                for t, value in data:
                    t, value = float(t), float(value)
                    if not math.isfinite(value) or not math.isfinite(t):
                        raise ValueError("Invalid history sample: " + channel)
                    if key in history:
                        history[key].append([name, region, channel, t, value])
                    if column:
                        series.append((t, value))
                if inventory is not None and len(history[key]) > before:
                    inventory.append([name, str(region), channel, len(history[key]) - before])
                if not series:
                    continue
                groups.setdefault(column, []).append((series, [p[0] for p in series]))
                columns.add(column)
                metadata.append(
                    {
                        "step": name,
                        "column": column,
                        "region": str(region),
                        "region_description": str(getattr(source, "description", "")),
                        "history_output": str(channel),
                        "point_count": len(series),
                    }
                )
    missing = sorted(key for key, samples in history.items() if not samples)
    if missing:
        raise MissingHistoryError("No history output for " + ", ".join(missing))
    return sources, sorted(columns), metadata


def _align_history(sources, ordered, timeline, check_cancelled=None):
    aligned = []
    if ordered:
        for index, row in enumerate(timeline):
            if check_cancelled is not None and not index % 64:
                check_cancelled()
            groups = sources[row["StepName"]]
            aligned.append(
                [
                    sum(
                        history_value_at(series, times, row["StepTime"])
                        for series, times in groups[column]
                    )
                    if column in groups
                    else ""
                    for column in ordered
                ]
            )
    return aligned


def collect_history(steps, names, timeline, history, *, align):
    """Standalone reader for the full engineering export."""
    sources, columns, metadata = _history_sources(steps, names, history, align=align)
    return columns, _align_history(sources, columns, timeline), metadata


def contact_from_raw(scan, keys, check_cancelled):
    """Replay a complete, ordered channel inventory from one verified ODB scan."""
    samples = scan["history_samples"]
    inventory = scan["raw_contact_sources_v1"]
    if not isinstance(inventory, list) or not keys or set(samples) != keys:
        return None
    if any(not isinstance(data, list) or not data for data in samples.values()):
        return None
    frames = scan["frame_catalog"]
    groups = {row["StepName"]: {} for row in frames}
    offsets = dict.fromkeys(keys, 0)
    seen, columns = set(), set()
    for step, region, channel, count in inventory:
        check_cancelled()
        key = channel.upper().split()[0]
        identity = (step, region, channel)
        if (step not in groups or not isinstance(region, str) or identity in seen
                or type(count) is not int or count <= 0 or key not in keys):
            return None
        seen.add(identity)
        data = samples[key]
        start = offsets[key]
        end = start + count
        if end > len(data):
            return None
        offsets[key] = end
        column = contact_history_column(channel)
        series, times = [], []
        for i in range(start, end):
            if i > start and i % 4096 == 0:
                check_cancelled()
            name, source, variable, t, value = data[i]
            if ((name, source, variable) != identity
                    or type(t) not in (int, float) or not math.isfinite(t)
                    or type(value) not in (int, float) or not math.isfinite(value)):
                return None
            if column:
                series.append((t, value))
                times.append(t)
        if column:
            columns.add(column)
            groups[step].setdefault(column, []).append((series, times))
    if not columns or any(offsets[k] != len(samples[k]) for k in keys):
        return None
    ordered = sorted(columns)
    rows = _align_history(groups, ordered, frames, check_cancelled)
    return {"columns": ordered, "rows": rows}


def prepare_history(odb, config):
    """Check selected channels before traversing field frames or creating a viewport."""
    selection = config.get("output_selection", {}).get("data", ())
    history = {key[2:]: [] for key in selection if key.startswith("H_")}
    align = config.get("collect_contact_v1", False)
    if not history and not align:
        return None
    steps = odb.steps
    names = list(steps.keys())
    start, end = _step_range(names, config)
    inventory = [] if not align and any(k.startswith(("CFN", "CFS")) for k in history) else None
    sources, columns, _ = _history_sources(
        steps, names[start : end + 1], history, align=align, inventory=inventory
    )
    if align and not columns:
        raise ValueError("荷载分担需要接触历程输出")
    return history, sources, columns, inventory


def add_history(result, prepared):
    if prepared is None:
        return
    history, sources, columns, inventory = prepared
    if history:
        result["history_samples"] = history
    if inventory:
        result["raw_contact_sources_v1"] = inventory
    if columns:
        rows = _align_history(sources, columns, result["frame_catalog"])
        result["contact_history_v1"] = {"columns": columns, "rows": rows}


def _report(message):
    try:
        os.write(1, (message + "\n").encode("utf-8", errors="replace"))
    except OSError:
        pass


def write_channels(job, reply):
    from odbAccess import openOdb

    with open(job, encoding="utf-8") as stream:
        config = json.load(stream)
    if config.get("scan_fields"):
        raise ValueError("纯数据预扫描不能读取云图场值")
    started = perf_counter()
    odb = openOdb(path=os.path.abspath(config["odb_path"]), readOnly=True)
    try:
        prepared = prepare_history(odb, config)
        siblings, pair = {}, {}
        result = {
            "odb_path": config["odb_path"],
            "frame_catalog": timeline(
                odb, config, verified=config.get("verified_timeline"), siblings=siblings, pair=pair,
                log=lambda message: _report("预扫描 · " + message),
            ),
            "unavailable_fields": {},
            "auto_detection": {},
        }
        if siblings:
            result["load_siblings_v1"] = siblings
        if pair:
            result["load_pair_v1"] = pair
        add_history(result, prepared)
    finally:
        odb.close()
    with open(reply, "x", encoding="utf-8") as stream:
        json.dump(result, stream, allow_nan=False)
    elapsed = perf_counter() - started
    if elapsed >= 5:
        _report(f"预扫描 · 已写出 {len(result['frame_catalog'])} 帧 · 数据读取用时 {elapsed:.2f} 秒")


def serve_scans(directory, write):
    """Acknowledge only a closed ODB and a completed, invocation-specific response."""
    root = os.path.realpath(directory)
    # CAE redirects sys.stdin and sys.stdout. Both readers use the launcher pipes.
    with os.fdopen(os.dup(0), "rb") as commands:
        for line in commands:
            ticket = line.decode("ascii").rstrip("\r\n")
            if not re.fullmatch(r"[0-9]+/\.scan-[a-z0-9_]+", ticket):
                raise ValueError("无效的范围预扫描任务编号")
            ordinal, nonce = ticket.split("/")
            job = os.path.join(root, ordinal, "job_config.json")
            reply = os.path.join(root, ordinal, nonce, "result.json")
            if (os.path.realpath(job) != job or os.path.realpath(reply) != reply
                    or not os.path.isdir(os.path.dirname(reply)) or os.path.exists(reply)):
                raise ValueError("范围预扫描目录无效或已使用")
            write(job, reply)
            os.write(1, ("SCAN_RESULT|" + ticket + "\n").encode("ascii"))


def main():
    if sys.argv[1] == "--session":
        serve_scans(sys.argv[2], write_channels)
    else:
        write_channels(sys.argv[1], sys.argv[2])


def report_error(error):
    _report("预扫描失败 · " + " ".join(str(error).splitlines()))


if __name__ == "__main__":
    try:
        main()
    except MissingHistoryError as error:
        report_error(error)
        sys.exit(1)
    except Exception as error:
        report_error(error)
        raise
