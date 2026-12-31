"""Abaqus Python fixture for section integration. Prescribed fields, no solver."""

import hashlib
import json
import os
import sys
from pathlib import Path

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


def block(odb, name, x0, x1, y0, y1):
    part = odb.Part(name=name, embeddedSpace=THREE_D, type=DEFORMABLE_BODY)
    labels = tuple(range(1, 9))
    part.addNodes(
        labels=labels,
        coordinates=tuple(
            (x, y, z) for z in (0.0, 6.0)
            for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))
        ),
    )
    part.addElements(labels=(1,), connectivity=(labels,), type="C3D8R")
    instance = odb.rootAssembly.Instance(name=name + "-1", object=part)
    region = instance.ElementSetFromElementLabels(name="PICK", elementLabels=(1,))
    instance.assignSection(region=region, section=odb.sections["SOLID"])
    return instance


def layers(odb, name, joined):
    """Three brick layers, with either shared or coincident interface nodes."""
    part = odb.Part(name=name, embeddedSpace=THREE_D, type=DEFORMABLE_BODY)
    heights = (0, 2, 4, 6) if joined else (0, 2, 2, 4, 4, 6)
    part.addNodes(labels=tuple(range(1, len(heights) * 4 + 1)), coordinates=tuple(
        (float(x), float(y), float(z)) for z in heights
        for x, y in ((0, 0), (2, 0), (2, 3), (0, 3))
    ))
    stride = 4 if joined else 8
    connectivity = tuple(tuple(range(i * stride + 1, i * stride + 9)) for i in range(3))
    part.addElements(labels=(1, 2, 3), connectivity=connectivity, type="C3D8R")
    instance = odb.rootAssembly.Instance(name=name + "-1", object=part)
    region = instance.ElementSetFromElementLabels(name="PICK", elementLabels=(1, 2, 3))
    instance.assignSection(region=region, section=odb.sections["SOLID"])
    return instance


def create(path):
    path = Path(path).resolve()
    if path.suffix.lower() != ".odb" or path.exists() or path.drive.upper().endswith("C:"):
        raise ValueError("Expected a new non-system-drive ODB")
    if any(Path(os.environ[key]).resolve() != path.parent for key in ("TEMP", "TMP", "TMPDIR", "ABQ_TMPDIR")):
        raise ValueError("Use the isolated fixture directory for all temporary files")
    odb = Odb(name="Section pairs", path=str(path), description="Known piecewise stress, no solve")
    try:
        odb.Material(name="TEST").Elastic(table=((1000.0, 0.3),))
        odb.HomogeneousSolidSection(name="SOLID", material="TEST", thickness=1.0)
        # All three instances deliberately share element and node labels.
        left = block(odb, "LEFT", -4.0, -2.0, -1.0, 1.0)
        right = block(odb, "RIGHT", 1.0, 5.0, 0.0, 2.0)
        other = block(odb, "OUTSIDE", 7.0, 9.0, 0.0, 1.0)
        odb.rootAssembly.ElementSetFromElementLabels(
            name="PAIR", elementLabels=(("LEFT-1", (1,)), ("RIGHT-1", (1,))),
        )
        columns = (layers(odb, "JOINED", True), layers(odb, "SEPARATE", False))
        # S11, S22, S33, S12, S13, S23. The first pair has exactly zero
        # resultant on any horizontal section but a nonzero couple.
        for name, a, b in (
            ("Couple", (4, 8, 10, -2, 2, -3), (7, 2, -5, 5, -1, 1.5)),
            ("Combined", (-8, 4, 6, 1, -2, 3), (4, 7, 4, -3, 5, 1)),
        ):
            step = odb.Step(name=name, description="Piecewise stress", domain=TIME, timePeriod=1.0)
            for index, factor in enumerate((1.0, -2.0)):
                frame = step.Frame(incrementNumber=7 * index, frameValue=float(index))
                field = frame.FieldOutput(name="S", description="Stress", type=TENSOR_3D_FULL)
                disp = frame.FieldOutput(name="U", description="Displacement", type=VECTOR)
                for instance, values in ((left, a), (right, b), (other, (200,) * 6)):
                    field.addData(position=INTEGRATION_POINT, instance=instance, labels=(1,),
                                  data=(tuple(factor * v for v in values),))
                    disp.addData(position=NODAL, instance=instance, labels=tuple(range(1, 9)),
                                 data=((0.0, 0.0, 0.0),) * 8)
                for column in columns:
                    field.addData(position=INTEGRATION_POINT, instance=column, labels=(1, 2, 3),
                                  data=tuple((0., 0., s * factor, 0., 0., 0.) for s in (10, 20, 40)))
                    disp.addData(position=NODAL, instance=column,
                                 labels=tuple(n.label for n in column.nodes),
                                 data=((0., 0., 0.),) * len(column.nodes))
                step.setDefaultDeformedField(disp)
        odb.save()
    finally:
        odb.close()
    with Path(str(path) + ".created.json").open("x", encoding="utf-8") as stream:
        json.dump({"frames": 4, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}, stream)


if __name__ == "__main__":
    create(sys.argv[1])
