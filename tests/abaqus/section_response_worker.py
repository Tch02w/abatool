"""Abaqus-only unit-stress and full-tensor test for horizontal, undeformed C3D8R sections.

Called by verify_section_response. No application modules or solver jobs.
"""

import csv
import hashlib
import json
import math
import os
from pathlib import Path


def read_patch(odb, request, z, limit):
    """Cut cells plus all members sharing at least one of their nodes."""
    group = odb.rootAssembly.elementSets[request["region"]["name"]]
    if len(group.instanceNames) != len(group.elements):
        raise ValueError("Incomplete assembly membership")
    parts = []
    keys = []
    for name, members in sorted(
        zip(group.instanceNames, group.elements), key=lambda pair: pair[0]
    ):
        coords = {
            n.label: tuple(map(float, n.coordinates))
            for n in odb.rootAssembly.instances[name].nodes
        }
        included = set()
        elements = {}
        for cell in members:
            if (
                cell.type != "C3D8R"
                or len(cell.connectivity) != 8
                or cell.label in elements
            ):
                raise ValueError("Expected unique C3D8R cells in each instance")
            nodes = tuple(cell.connectivity)
            heights = [coords[n][2] for n in nodes]
            if z in heights:
                raise ValueError("Choose a plane away from mesh nodes")
            if min(heights) < z < max(heights):
                included.update(nodes)
            elements[cell.label] = nodes
        if not included:
            continue
        labels = sorted(
            k for k, nodes in elements.items() if not included.isdisjoint(nodes)
        )
        if len(labels) + len(keys) > limit:
            raise ValueError(
                "Patch exceeds --max-elements. Unit database size grows quadratically."
            )
        keys.extend((name, k) for k in labels)
        ids = sorted({n for k in labels for n in elements[k]})
        remap = {n: j + 1 for j, n in enumerate(ids)}
        parts.append(
            (
                tuple(coords[n] for n in ids),
                tuple(tuple(remap[n] for n in elements[k]) for k in labels),
            )
        )
    if not keys or len(keys) != len(set(keys)):
        raise ValueError("No intersection or duplicate element keys")
    needed = set(keys)
    frames = []
    for pick in request["frames"]:
        stress = odb.steps[pick["step"]].frames[pick["index"]].fieldOutputs["S"]
        if stress.isComplex:
            raise ValueError("Complex stress")
        columns = [
            list(stress.componentLabels).index(label)
            for label in ("S11", "S22", "S33", "S12", "S13", "S23")
        ]
        values = {}
        for value in stress.values:
            key = (value.instance.name, value.elementLabel)
            if key not in needed:
                continue
            if (
                key in values
                or value.integrationPoint != 1
                or str(value.position) != "INTEGRATION_POINT"
                or value.localCoordSystem is not None
            ):
                raise ValueError("Expected one real, global stress per element")
            raw = value.data
            values[key] = [float(raw[k]) for k in columns]
        if values.keys() != needed:
            raise ValueError("Missing patch stress")
        frames.append([values[key] for key in keys])
    return parts, keys, frames


def replay_stress(row, mode):
    a, b, c, d, x, y = row
    if mode == "full":
        return a, b, c, d, x, y
    if mode == "inPlane":
        return a, b, 0.0, d, 0.0, 0.0
    if mode == "traction":
        return 0.0, 0.0, c, 0.0, x, y
    raise ValueError("Unexpected stress mode")


MODES = ("full", "inPlane", "traction")


def make_units(path, parts, count, frames):
    from abaqusConstants import (
        DEFORMABLE_BODY,
        INTEGRATION_POINT,
        NODAL,
        TENSOR_3D_FULL,
        THREE_D,
        TIME,
        VECTOR,
    )
    from odbAccess import Odb

    if path.exists() or path.resolve() != path:
        raise ValueError("Existing or redirected ODB")
    odb = Odb(
        name="Unit stress",
        path=str(path),
        description="One independent S33 influence per frame",
    )
    try:
        odb.Material(name="A").Elastic(table=((1000.0, 0.3),))
        odb.HomogeneousSolidSection(name="B", material="A", thickness=1.0)
        blocks = []
        for j, (coords, connectivity) in enumerate(parts):
            part = odb.Part(name=f"P{j}", embeddedSpace=THREE_D, type=DEFORMABLE_BODY)
            nodes = tuple(range(1, len(coords) + 1))
            labels = tuple(range(1, len(connectivity) + 1))
            part.addNodes(labels=nodes, coordinates=coords)
            part.addElements(labels=labels, connectivity=connectivity, type="C3D8R")
            instance = odb.rootAssembly.Instance(name=f"A-{j}", object=part)
            region = instance.ElementSetFromElementLabels(
                name="ALL", elementLabels=labels
            )
            instance.assignSection(region=region, section=odb.sections["B"])
            blocks.append((instance, nodes, labels))
        step = odb.Step(
            name="Unit",
            description="Basis loads",
            domain=TIME,
            timePeriod=float(count + 1),
        )
        for i in range(count):
            frame = step.Frame(incrementNumber=i, frameValue=float(i))
            stress = frame.FieldOutput(
                name="S", description="Unit stress", type=TENSOR_3D_FULL
            )
            disp = frame.FieldOutput(name="U", description="Zero", type=VECTOR)
            start = 0
            for instance, nodes, labels in blocks:
                data = [(0.0,) * 6] * len(labels)
                if 0 <= i - start < len(labels):
                    data[i - start] = (0.0, 0.0, 1.0, 0.0, 0.0, 0.0)
                start += len(labels)
                stress.addData(
                    position=INTEGRATION_POINT,
                    instance=instance,
                    labels=labels,
                    data=tuple(data),
                )
                disp.addData(
                    position=NODAL,
                    instance=instance,
                    labels=nodes,
                    data=((0.0,) * 3,) * len(nodes),
                )
            step.setDefaultDeformedField(disp)
        step = odb.Step(
            name="Replay",
            description="Source stresses",
            domain=TIME,
            timePeriod=float(len(frames) * len(MODES) + 1),
        )
        for j, field in enumerate(frames):
            for index, mode in enumerate(MODES):
                i = j * len(MODES) + index
                frame = step.Frame(incrementNumber=i, frameValue=float(i))
                stress = frame.FieldOutput(
                    name="S", description=mode, type=TENSOR_3D_FULL
                )
                disp = frame.FieldOutput(name="U", description="Zero", type=VECTOR)
                start = 0
                for instance, nodes, labels in blocks:
                    rows = tuple(
                        replay_stress(row, mode)
                        for row in field[start : start + len(labels)]
                    )
                    start += len(labels)
                    stress.addData(
                        position=INTEGRATION_POINT,
                        instance=instance,
                        labels=labels,
                        data=rows,
                    )
                    disp.addData(
                        position=NODAL,
                        instance=instance,
                        labels=nodes,
                        data=((0.0,) * 3,) * len(nodes),
                    )
                step.setDefaultDeformedField(disp)
        odb.save()
    finally:
        odb.close()


def measure(path, count, z, point, frame_count):
    import visualization  # noqa: F401 - registers visualization objects for noGUI
    from abaqus import session
    from abaqusConstants import (
        COMMA_SEPARATED_VALUES,
        CSYS,
        CURRENT_DISPLAY_GROUP,
        GLOBAL,
        OFF,
        ON,
        PLANE,
        SCIENTIFIC,
        SPECIFY,
        UNDEFORMED,
    )

    odb = session.openOdb(name=str(path), readOnly=True)
    try:
        viewport = session.Viewport(name="Response", width=120, height=90)
        viewport.makeCurrent()
        viewport.setValues(displayedObject=odb)
        display = viewport.odbDisplay
        display.display.setValues(plotState=(UNDEFORMED,))
        session.freeBodyReportOptions.setValues(
            numDigits=10,
            forceThreshold=1e-12,
            momentThreshold=1e-12,
            numberFormat=SCIENTIFIC,
            reportFormat=COMMA_SEPARATED_VALUES,
            csysType=GLOBAL,
        )
        display.viewCutOptions.setValues(
            freeBodyCutThru=CURRENT_DISPLAY_GROUP,
            summationLoc=SPECIFY,
            summationPoint=(0.0, 0.0, z),
            componentResolution=CSYS,
            csysName=GLOBAL,
        )
        cut = display.ViewCut(
            name="Horizontal",
            origin=(0.0, 0.0, z),
            normal=(0.0, 0.0, 1.0),
            shape=PLANE,
            axis2=(0.0, 1.0, 0.0),
            followDeformation=OFF,
        )
        cut.setValues(
            position=0.0,
            showModelAboveCut=OFF,
            showModelBelowCut=ON,
            showModelOnCut=ON,
            showFreeBodyCut=ON,
        )
        display.setValues(viewCut=ON, viewCutNames=("Horizontal",))

        def sample(step, i, reference):
            display.setFrame(step=step, frame=i)
            session.writeFreeBodyReport(
                fileName="unit.csv",
                append=OFF,
                step=step,
                frame=i,
                stepFrame=SPECIFY,
                odb=odb,
            )
            with open("unit.csv", encoding="utf-8-sig", newline="") as f:
                (row,) = csv.DictReader(f)
            data = [float(row[k]) for k in ("Fx", "Fy", "Fz", "Mx", "My", "Mz")]
            if (
                row["StepName"].strip() != ("Unit", "Replay")[step]
                or int(row["FrameId"]) != i
                or row["CutName"].strip() != "Horizontal"
                or not all(map(math.isfinite, data))
                or not all(
                    math.isclose(float(row["Cut" + k]), v, abs_tol=1e-6, rel_tol=1e-6)
                    for k, v in zip("XYZ", reference)
                )
            ):
                raise ValueError("Wrong section response report")
            return data

        weights = [sample(0, i, (0.0, 0.0, z))[2:5] for i in range(count)]
        display.viewCutOptions.setValues(
            summationLoc=SPECIFY, summationPoint=tuple(point)
        )
        replay = [
            {mode: sample(1, j * len(MODES) + k, point) for k, mode in enumerate(MODES)}
            for j in range(frame_count)
        ]
        return weights, replay
    finally:
        odb.close()


def digest(path):
    with path.open("rb") as f:
        d = hashlib.sha256()
        for block in iter(lambda: f.read(1048576), b""):
            d.update(block)
        return d.hexdigest()


def main():
    folder = Path.cwd().resolve()
    if (
        folder.drive.upper().endswith("C:")
        or folder.parent.name != "GPTWork"
        or not folder.name.startswith("section-response-")
        or any(
            Path(os.environ[k]).resolve() != folder
            for k in ("TMP", "TEMP", "TMPDIR", "ABQ_TMPDIR")
        )
    ):
        raise ValueError(
            "Use a private non-C GPTWork folder with isolated temporary directories"
        )
    cfg = json.loads(Path("input.json").read_bytes())
    path = folder / "units.odb"
    z = cfg["level"]
    if not math.isfinite(z):
        raise ValueError("Invalid plane")
    if os.environ["SECTION_TEST_STAGE"] == "prepare":
        from odbAccess import openOdb

        source = Path(cfg["request"]["path"]).resolve(strict=True)
        if source.drive.upper().endswith("C:"):
            raise ValueError("Use a non-C ODB")
        odb = openOdb(str(source), readOnly=True)
        try:
            parts, keys, frames = read_patch(odb, cfg["request"], z, cfg["limit"])
        finally:
            odb.close()
        make_units(path, parts, len(keys), frames)
        data = {"keys": keys, "frames": frames, "sha256": digest(path)}
        target = "patch.json"
    else:
        if os.environ["SECTION_TEST_STAGE"] != "measure":
            raise ValueError("Unknown stage")
        patch = json.loads(Path("patch.json").read_bytes())
        if path.resolve(strict=True) != path or digest(path) != patch["sha256"]:
            raise ValueError("Unit fixture changed")
        weights, replay = measure(
            path,
            len(patch["keys"]),
            z,
            cfg["request"]["section"]["momentPoint"],
            len(patch["frames"]),
        )
        data = {"weights": weights, "replay": replay, "sha256": digest(path)}
        target = "response.json"
    with open(target, "x", encoding="utf-8") as stream:
        json.dump(data, stream, allow_nan=False)


if __name__ == "__main__":
    main()
