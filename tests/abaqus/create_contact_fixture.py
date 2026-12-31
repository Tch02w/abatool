"""Abaqus Python only. Prescribed history samples, no analysis or user inputs."""

import hashlib
import json
import os
import sys
from pathlib import Path

from abaqusConstants import MAGNITUDE, NODAL, SCALAR, TIME, VECTOR
from create_damage_fixture import mesh
from odbAccess import HistoryPoint, Odb


def add_histories(step, assembly, gap):
    region = step.HistoryRegion(
        name="Assembly ASSEMBLY",
        description="Prescribed contact histories",
        point=HistoryPoint(assembly=assembly),
    )
    # Different sampling grids for the two faces of the same root key.
    # On B, the last CFS sample is deliberately before the last field frame.
    rising = step.name == "A"
    primary = ((0, 0), (1, 4)) if rising else ((0, 4), (0.5, 0), (1, -2))
    other = (
        ((0, 0), (0.5, 2), (1, 4)) if rising else ((0, 4), (0.25, 2), (0.5, 0), (1, -2))
    )
    shear = primary if rising else ((0, 4), (0.5, 0), (0.875, -2))

    def store(name, coefficient, samples):
        channel = region.HistoryOutput(name=name, description=name, type=SCALAR)
        channel.addData(
            data=tuple((float(t), float(coefficient * x)) for t, x in samples)
        )

    for axis, factors in (("1", (200, 400, -600)), ("3", (-600, -200, 800))):
        store("CFN" + axis + " KEY-1-1 FACE-A", factors[0], primary)
        store("CFN" + axis + " KEY-1-1 FACE-B", factors[1], other)
        if not (gap and axis == "3" and not rising):
            store("CFN" + axis + " KEY-1-2", factors[2], primary)
    # A magnitude can be available even when its contributing direction is absent.
    for key in ("KEY-1-1", "KEY-1-2"):
        store("CFN2 " + key, 0, primary)
        store("CFNM " + key, 1000, [(t, abs(v)) for t, v in primary])
    for variable, coefficient in (("CFS1", 1800), ("CFS2", 0), ("CFS3", -2400)):
        store(variable + " PILE", coefficient, shear)
    store("CFSM PILE", 3000, [(t, abs(v)) for t, v in shear])
    for axis, factor in zip("123M", (300, 0, -400, 500)):
        store("CFT" + axis + " OTHER", factor, [(0.125, 1), (0.875, 2)])
    store("ALLIE", 99, primary)


def create(path, gap):
    if os.path.lexists(path):
        raise FileExistsError(path)
    odb = Odb(name=path.stem, path=str(path), description="History reference")
    try:
        instance, nodes, coords, _ = mesh(odb)
        for name, levels in (
            ("A", ((0, 0), (0.25, 1), (0.75, 3), (1, 4))),
            ("B", ((0, 20), (0.25, 2), (0.5, 0), (1, -2))),
        ):
            step = odb.Step(
                name=name, description="History", domain=TIME, timePeriod=1.0
            )
            for i, (time, x) in enumerate(levels):
                frame = step.Frame(incrementNumber=i, frameValue=float(time))
                for key, factor in (("U", 1.0), ("RF", 8000.0)):
                    field = frame.FieldOutput(
                        name=key,
                        description=key,
                        type=VECTOR,
                        componentLabels=tuple(key + a for a in "123"),
                        validInvariants=(MAGNITUDE,),
                    )
                    field.addData(
                        position=NODAL,
                        instance=instance,
                        labels=nodes,
                        data=tuple(
                            (0.75 * v, 0.0, -v)
                            for v in (x * factor * z / 200.0 for _, _, z in coords)
                        ),
                    )
                    if key == "U":
                        step.setDefaultDeformedField(field)
            add_histories(step, odb.rootAssembly, gap)
        odb.save()
    finally:
        odb.close()
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(folder):
    repo = Path(__file__).resolve().parents[2]
    work = repo / "GPTWork"
    if (
        folder.drive.upper() != "G:"
        or work.resolve(strict=True) != work
        or folder.parent != work
        or folder != Path.cwd().resolve()
        or not folder.name.startswith("history-reference-")
        or any(
            Path(os.environ[k]).resolve() != folder
            for k in ("TEMP", "TMP", "TMPDIR", "ABQ_TMPDIR")
        )
        or any(
            os.path.lexists(folder / p)
            for p in ("complete.odb", "gap.odb", "sources.json")
        )
    ):
        raise RuntimeError("Use a fresh G: history-reference directory in GPTWork")
    hashes = {
        name: create(folder / name, name == "gap.odb")
        for name in ("complete.odb", "gap.odb")
    }
    with (folder / "sources.json").open("x", encoding="utf-8") as out:
        json.dump(hashes, out)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(strict=True))
