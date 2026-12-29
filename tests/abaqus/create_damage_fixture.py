"""Write two prescribed damage histories in a fresh, isolated test directory.

Only run via the opt-in host test. No analysis job or user ODB is involved.
"""

import hashlib
import json
import math
import os
import sys
from pathlib import Path

from abaqusConstants import (
    DEFORMABLE_BODY,
    INTEGRATION_POINT,
    MAGNITUDE,
    MISES,
    NODAL,
    SCALAR,
    TENSOR_3D_FULL,
    THREE_D,
    TIME,
    VECTOR,
)
from odbAccess import Odb

SECTORS = 36


def node(level, outer, sector):
    return 1 + (level * 2 + outer) * SECTORS + sector % SECTORS


def mesh(odb):
    part = odb.Part(name="RING", embeddedSpace=THREE_D, type=DEFORMABLE_BODY)
    coordinates = []
    for z in (0.0, 100.0, 200.0):
        for radius in (90.0, 100.0):
            for sector in range(SECTORS):
                angle = sector * math.tau / SECTORS
                coordinates.append(
                    (radius * math.cos(angle), radius * math.sin(angle), z)
                )
    nodes = tuple(range(1, len(coordinates) + 1))
    part.addNodes(labels=nodes, coordinates=tuple(coordinates))
    cells = []
    for level in range(2):
        for sector in range(SECTORS):
            cells.append(
                tuple(
                    node(z, outer, i)
                    for z in (level, level + 1)
                    for outer, i in (
                        (0, sector),
                        (1, sector),
                        (1, sector + 1),
                        (0, sector + 1),
                    )
                )
            )
    labels = tuple(range(1, len(cells) + 1))
    part.addElements(labels=labels, connectivity=tuple(cells), type="C3D8R")
    assembly = odb.rootAssembly
    instance = assembly.Instance(name="RING-1", object=part)
    instance.ElementSetFromElementLabels(name="ALL", elementLabels=labels)
    odb.Material(name="TEST").Elastic(table=((1000.0, 0.3),))
    section = odb.HomogeneousSolidSection(name="TEST", material="TEST", thickness=1.0)
    instance.assignSection(region=instance.elementSets["ALL"], section=section)
    for name in ("PILE", "CONCRETE", "AUX"):
        assembly.ElementSetFromElementLabels(
            name=name, elementLabels=(("RING-1", labels),)
        )
    # Drop the first four sectors only at the lower depth. The field still
    # contains all 72 values, including those outside this concrete set.
    assembly.ElementSetFromElementLabels(
        name="PARTIAL", elementLabels=(("RING-1", labels[4:]),)
    )
    assembly.NodeSetFromNodeLabels(name="TOP", nodeLabels=(("RING-1", (nodes[-1],)),))
    return instance, nodes, coordinates, labels


def create(path, counts):
    if os.path.lexists(path):
        raise FileExistsError(path)
    odb = Odb(name=path.stem, path=str(path), description="Prescribed values only")
    try:
        instance, nodes, coordinates, labels = mesh(odb)
        # The boundary frame at the beginning of B must be omitted, even
        # though it contains the highest displacement and a complete ring.
        levels = (8.0, 70.0, 31.0, 999.0, 18.0, 4.0)
        for offset, name in ((0, "A"), (3, "B")):
            step = odb.Step(
                name=name, description="Known damage", domain=TIME, timePeriod=1.0
            )
            for i in range(3):
                index = offset + i
                frame = step.Frame(incrementNumber=i, frameValue=i / 2.0)
                u = frame.FieldOutput(
                    name="U",
                    type=VECTOR,
                    description="Displacement",
                    componentLabels=("U1", "U2", "U3"),
                    validInvariants=(MAGNITUDE,),
                )
                u.addData(
                    position=NODAL,
                    instance=instance,
                    labels=nodes,
                    data=tuple(
                        (0.0, 0.0, levels[index] * z / 200.0) for _, _, z in coordinates
                    ),
                )
                step.setDefaultDeformedField(u)
                # A missing frame within A and another at the end of B. A stale
                # viewport must never turn either absence into a stress value.
                if index not in (1, 5):
                    stress = frame.FieldOutput(
                        name="S", type=TENSOR_3D_FULL, description="Stress",
                        validInvariants=(MISES,),
                    )
                    stress.addData(
                        position=INTEGRATION_POINT,
                        instance=instance,
                        labels=labels,
                        data=tuple((10.0 + index, 0., 0., 0., 0., 0.) for _ in labels),
                    )
                damage = frame.FieldOutput(
                    name="DAMAGET", type=SCALAR, description="Damage"
                )
                # At 32/36 the other four sectors are damaged at another depth.
                # Combining depths would produce a premature positive.
                n = counts[index]
                high = set(range(1, n + 1))
                if n == 32:
                    high.update(range(69, 73))
                damage.addData(
                    position=INTEGRATION_POINT,
                    instance=instance,
                    labels=labels,
                    data=tuple((0.97 if k in high else 0.1,) for k in labels),
                )
        odb.save()
    finally:
        odb.close()
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(folder):
    work = (Path(__file__).resolve().parents[2] / "GPTWork").resolve(strict=True)
    if (
        folder.drive.upper() == "C:"
        or folder.parent != work
        or folder != Path.cwd().resolve()
        or not folder.name.startswith("damage-ring-")
        or any(
            Path(os.environ[k]).resolve() != folder
            for k in ("TEMP", "TMP", "TMPDIR", "ABQ_TMPDIR")
        )
    ):
        raise RuntimeError("Use a private non-C drive test folder under GPTWork")
    result = {
        "late.odb": create(folder / "late.odb", (0, 12, 32, 36, 33, 36)),
        "early.odb": create(folder / "early.odb", (0, 33, 33, 36, 35, 36)),
    }
    with (folder / "sources.json").open("x", encoding="utf-8") as out:
        json.dump(result, out)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(strict=True))
