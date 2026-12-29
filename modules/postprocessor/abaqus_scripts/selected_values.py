"""Read requested loading point vectors and original history samples.

Used by Abaqus Python and the CAE pre-scan. No GUI or host dependencies.
"""

from __future__ import annotations

import json
import math
import os
import sys
from collections.abc import Iterable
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


def _verified_timeline(steps, names, start, end, verified, observe):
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
            observe(row, None, None)
            rows.append(row)
    if not rows or len(rows) != len(verified):
        raise ValueError(mismatch)
    return rows


def timeline(odb, config, observe=None, *, verified=None, siblings=None):
    """Pass the live frame and any already needed load repository to the observer."""
    steps = odb.steps
    names = list(steps.keys())
    for key in ("start_step", "end_step"):
        if config[key] not in names:
            raise ValueError(f"找不到分析步“{config[key]}”，请重新读取结构并检查分析步范围。")
    start, end = names.index(config["start_step"]), names.index(config["end_step"])
    if end < start:
        raise ValueError("结束分析步早于起始分析步，请检查分析步范围。")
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
    if vectors:
        region = odb.rootAssembly.nodeSets[config["load_set"]]
    elif verified is not None and observe is not None:
        return _verified_timeline(steps, names, start, end, verified, observe)
    catalog = []
    offset = 0.0
    for step_index, name in enumerate(names[: end + 1]):
        frames = steps[name].frames
        count = len(frames)
        last_time = None
        if step_index >= start:
            # Avoid materializing the duplicate frame at a step boundary.
            for index in range(1 if step_index > start else 0, count):
                frame = frames[index]
                time = float(frame.frameValue)
                last_time = time
                row = {
                    "SequenceIndex": len(catalog),
                    "StepIndex": step_index,
                    "StepName": name,
                    "FrameIndex": index,
                    "IncrementNumber": int(frame.incrementNumber),
                    "StepTime": time,
                    "TotalTime": offset + time,
                    "ranges": {},
                }
                outputs = frame.fieldOutputs if vectors else None
                if observe is not None:
                    observe(row, frame, outputs)
                if vectors:
                    _load_components(row, outputs, vectors, region, config["load_set"], siblings)
                catalog.append(row)
        if step_index < end and count:
            # Only preceding steps and a one-frame continuation have no
            # retained timestamp. In that case the actual tail is required.
            offset += last_time if last_time is not None else float(frames[count - 1].frameValue)
    if not catalog:
        raise ValueError("No frames in requested steps")
    return catalog


def add_history(odb, config, result):
    selection = config["output_selection"]["data"]
    history = {key[2:]: [] for key in selection if key.startswith("H_")}
    if history:
        steps = list(odb.steps.keys())
        for name in steps[
            steps.index(config["start_step"]) : steps.index(config["end_step"]) + 1
        ]:
            for region, source in odb.steps[name].historyRegions.items():
                for channel, output in source.historyOutputs.items():
                    key = (channel.upper().split() or [""])[0]
                    if key not in history:
                        continue
                    for t, value in output.data:
                        if not math.isfinite(float(value)) or not math.isfinite(
                            float(t)
                        ):
                            raise ValueError("Invalid history sample: " + channel)
                        history[key].append(
                            [name, region, channel, float(t), float(value)]
                        )
        for name, samples in history.items():
            if not samples:
                raise ValueError("No history output for " + name)
        result["history_samples"] = history


def main():
    from odbAccess import openOdb

    with open(sys.argv[1], encoding="utf-8") as stream:
        config = json.load(stream)
    odb = openOdb(path=os.path.abspath(config["odb_path"]), readOnly=True)
    try:
        siblings = {}
        result = {
            "odb_path": config["odb_path"],
            "frame_catalog": timeline(odb, config, siblings=siblings),
            "unavailable_fields": {},
            "auto_detection": {},
        }
        if siblings:
            result["load_siblings_v1"] = siblings
        add_history(odb, config, result)
        with open(sys.argv[2], "w", encoding="utf-8") as stream:
            json.dump(result, stream, allow_nan=False)
    finally:
        odb.close()


def report_error(error):
    try:
        text = "预扫描失败 · " + " ".join(str(error).splitlines()) + "\n"
        os.write(1, text.encode("utf-8", errors="replace"))
    except OSError:
        pass


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        report_error(error)
        raise
