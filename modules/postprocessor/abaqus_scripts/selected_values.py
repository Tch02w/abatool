"""Read only requested loading point components and original history samples.

Used by Abaqus Python and the CAE pre-scan. No GUI or host dependencies.
"""

import json
import math
import os
import sys


def timeline(odb, config):
    names = list(odb.steps.keys())
    start, end = names.index(config["start_step"]), names.index(config["end_step"])
    catalog = []
    offset = 0.0
    for step_index, name in enumerate(names[: end + 1]):
        frames = odb.steps[name].frames
        if step_index >= start:
            for index, frame in enumerate(frames):
                if step_index > start and index == 0:
                    continue
                catalog.append(
                    dict(
                        SequenceIndex=len(catalog),
                        StepIndex=step_index,
                        StepName=name,
                        FrameIndex=index,
                        IncrementNumber=int(frame.incrementNumber),
                        StepTime=float(frame.frameValue),
                        TotalTime=offset + float(frame.frameValue),
                        ranges={},
                    )
                )
        if frames:
            offset += float(frames[-1].frameValue)
    if not catalog:
        raise ValueError("No frames in requested steps")
    return catalog


def add_values(odb, config, result):
    selection = config["output_selection"]["data"]
    vectors = {}
    for name in selection:
        if name[:-1] in ("U", "UR", "RF", "RM") and name[-1:] in ("1", "2", "3"):
            vectors.setdefault(name[:-1], []).append(name)
    if vectors:
        region = odb.rootAssembly.nodeSets[config["load_set"]]
        for row in result["frame_catalog"]:
            frame = odb.steps[row["StepName"]].frames[row["FrameIndex"]]
            components = {}
            for field, names in vectors.items():
                if field not in frame.fieldOutputs:
                    raise ValueError(
                        "Missing {0} at sequence {1}".format(
                            field, row["SequenceIndex"]
                        )
                    )
                values = frame.fieldOutputs[field].getSubset(region=region).values
                if not len(values):
                    raise ValueError(
                        "No {0} for {1} at sequence {2}".format(
                            field, config["load_set"], row["SequenceIndex"]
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
                                "Invalid {0} at sequence {1}".format(
                                    name, row["SequenceIndex"]
                                )
                            )
                        sums[name] += float(data[index])
                components.update(sums)
            row["load"] = components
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
        for name in history:
            if not history[name]:
                raise ValueError("No history output for " + name)
        result["history_samples"] = history


def main():
    from odbAccess import openOdb

    with open(sys.argv[1], encoding="utf-8") as stream:
        config = json.load(stream)
    odb = openOdb(path=os.path.abspath(config["odb_path"]), readOnly=True)
    try:
        result = dict(
            odb_path=config["odb_path"],
            frame_catalog=timeline(odb, config),
            unavailable_fields={},
            auto_detection={},
        )
        add_values(odb, config, result)
        with open(sys.argv[2], "w", encoding="utf-8") as stream:
            json.dump(result, stream, allow_nan=False)
    finally:
        odb.close()


if __name__ == "__main__":
    main()
