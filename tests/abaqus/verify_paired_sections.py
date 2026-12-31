"""Check the seven CSVs from create_paired_sections, without any CAE imports.

Pass the name of a case and its region_values.csv. The layer comparison is
an empirical regression for the tested C3D8R fixture and Abaqus version.
"""

import argparse
import csv
import math
from pathlib import Path

COMPONENTS = ("Fx", "Fy", "Fz", "Mx", "My", "Mz", "N_normal", "M_torsion", "M_bending_magnitude")
LAYERS = {"JOINED-1": (67.5, 82.5, 112.5, 157.5, 195, 225), "SEPARATE-1": (60, 60, 120, 120, 240, 240)}
CASES = ("request", "local", "centroid", "reverse", "inclined", *LAYERS)
POINT = (4, -2, 1)


def resultants(case, step, frame, cut):
    """Yield pairs of section centroid and integrated traction per block."""
    if case in LAYERS:
        yield (1, 1.5, cut + 0.5), (0, 0, LAYERS[case][cut])
        return
    # Area vectors are (0,0,A) or (A/4,0,A) on z = 3 - x/4.
    if step == "Couple":
        horizontal = ((8, -12, 40), (-8, 12, -40))
        inclined = ((12, -14, 42), (6, 22, -42))
    else:
        horizontal = ((-8, 12, 24), (40, 8, 32))
        inclined = ((-16, 13, 22), (48, 2, 42))
    factor = (1, -2)[frame] * (-1 if case == "reverse" else 1)
    for i, (x, y) in enumerate(((-3, 0), (3, 1))):
        if i and case == "local":
            break
        z = 3 - x / 4 if case == "inclined" else (1, 4)[cut]
        force = inclined[i] if case == "inclined" else horizontal[i]
        yield (x, y, z), tuple(factor * f for f in force)


def expected(case):
    normal = (0, 0, -1 if case == "reverse" else 1)
    levels = (1, 4)
    frames = [(s, f) for s in ("Couple", "Combined") for f in (0, 1)]
    if case == "inclined":
        normal = (1 / math.sqrt(17), 0, 4 / math.sqrt(17))
        levels = (3,)
    if case in LAYERS:
        frames = frames[:1]
        levels = tuple(i + 0.5 for i in range(6))
    for step, frame in frames:
        for cut, level in enumerate(levels):
            point = (1, 2 / 3, level) if case == "centroid" else POINT
            fx = fy = fz = mx = my = mz = 0
            for center, (u, v, w) in resultants(case, step, frame, cut):
                x, y, z = (a - b for a, b in zip(center, point))
                fx, fy, fz = fx + u, fy + v, fz + w
                mx, my, mz = mx + y*w - z*v, my + z*u - x*w, mz + x*v - y*u
            nx, _, nz = normal
            values = (fx, fy, fz, mx, my, mz, nx*fx + nz*fz, nx*mx + nz*mz, math.hypot(nz*mx - nx*mz, my))
            for name, value in zip(COMPONENTS, values, strict=True):
                yield (step, frame, cut, name), (value, 0, 0, level, *normal, *point)


def verify(case, path):
    if case not in CASES:
        raise ValueError("Unknown fixture case")
    remaining = dict(expected(case))
    count = len(remaining)
    instance = case if case in LAYERS else "LEFT-1" if case == "local" else ""
    names = ["value", *(f"{prefix}_{axis}" for prefix in ("plane", "normal", "moment_reference") for axis in "xyz")]
    worst = 0
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            key = row["step"], int(row["frame"]), int(row["cut_index"]), row["component"]
            if (row["method"], row["position"], row["instance"]) != ("solid_section", "SECTION_CUT", instance):
                raise ValueError(f"Incorrect region or method at {key}")
            if key not in remaining:
                raise ValueError(f"Unexpected or duplicate component {key}")
            for name, target in zip(names, remaining.pop(key), strict=True):
                actual = float(row[name])
                if not math.isclose(actual, target, rel_tol=1e-5, abs_tol=1e-3 if name == "value" else 1e-6):
                    raise ValueError(f"{key} {name} = {actual}, expected {target}")
                if name == "value":
                    worst = max(worst, abs(actual - target))
    if remaining:
        raise ValueError(f"Missing {len(remaining)} components")
    return count, worst


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=CASES)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    print(verify(args.case, args.csv))
