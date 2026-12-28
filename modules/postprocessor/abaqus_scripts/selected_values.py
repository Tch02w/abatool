"""Read only requested loading point components and original history samples.

Used by Abaqus Python and the CAE pre-scan. No GUI or host dependencies.
"""

import json
import math
import os
import sys


def _load_components(row, outputs, vectors, region, load_set):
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
        sums = dict.fromkeys(names, 0.0)
        for value in values:
            data = (
                value.dataDouble
                if str(getattr(value, "precision", "")) == "DOUBLE_PRECISION"
                else value.data
            )
            for name in names:
                index = int(name[-1]) - 1
                if index >= len(data) or not math.isfinite(float(data[index])):
                    raise ValueError(
                        "Invalid {} at sequence {}".format(
                            name, row["SequenceIndex"]
                        )
                    )
                sums[name] += float(data[index])
        components.update(sums)
    row["load"] = components


def timeline(odb, config, observe=None):
    """Visit each retained frame once. Only scalar observations leave the loop."""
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
    if vectors:
        region = odb.rootAssembly.nodeSets[config["load_set"]]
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
                if observe is not None or vectors:
                    outputs = frame.fieldOutputs
                    if observe is not None:
                        observe(row, outputs)
                    if vectors:
                        _load_components(row, outputs, vectors, region, config["load_set"])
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
        result = {
            "odb_path": config["odb_path"],
            "frame_catalog": timeline(odb, config),
            "unavailable_fields": {},
            "auto_detection": {},
        }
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
