"""Offline CAE replay and superposition diagnostic for an existing, published +Z cut.

Run with project Python as a module. This is a consistency check using the
same CAE integration engine, not an independent physical reference solution.
"""

import argparse
import csv
import hashlib
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

from modules.postprocessor.abaqus_scripts.region_extract_core import (
    require_source_identity,
)

COMPONENTS = ("Fx", "Fy", "Fz", "Mx", "My", "Mz")


def reconstruct(weights, stress, z, point):
    """Response to a unit S33 is (A, integral y, -integral x) on z=constant."""
    if not weights or len(weights) != len(stress):
        raise ValueError("Incomplete influence basis")
    px, py, pz = point
    terms = []
    for (area, mx, my), (u, v, w) in zip(weights, stress, strict=True):
        if not (area > 0 and all(map(math.isfinite, (area, mx, my, u, v, w)))):
            raise ValueError("Invalid influence or stress")
        x, y, h = -my - px * area, mx - py * area, (z - pz) * area
        terms.append(
            (area * u, area * v, area * w, y * w - h * v, h * u - x * w, x * v - y * u)
        )
    return [math.fsum(column) for column in zip(*terms, strict=True)]


def compare_frame(target, weights, stresses, z, point, replay):
    """Compare separately. Same signs do not imply numerical agreement."""
    for mode in ("full", "inPlane", "traction"):
        if len(replay[mode]) != len(COMPONENTS) or not all(
            map(math.isfinite, replay[mode])
        ):
            raise ValueError("Invalid replay")

    def differences(values):
        delta = [x - y for x, y in zip(values, target, strict=True)]
        signs = [
            k
            for k, x, y in zip(COMPONENTS, values, target, strict=True)
            if (x > 0) - (x < 0) != (y > 0) - (y < 0)
        ]
        return delta, signs

    prediction = reconstruct(
        weights, [(x, y, c) for _, _, c, _, x, y in stresses], z, point
    )
    delta, signs = differences(prediction)
    full_delta, full_signs = differences(replay["full"])
    return {
        "reported": target,
        "recovered": prediction,
        "delta": delta,
        "signDifferences": signs,
        "replay": replay,
        "replayDelta": full_delta,
        "replaySignDifferences": full_signs,
    }


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def get_result(directory, source, index):
    csv_path = directory / "region_values.csv"
    manifest = json.loads((directory / "manifest.json").read_bytes())
    request = manifest["request"]
    if (
        manifest["status"] != "succeeded"
        or manifest["aggregation"] != "section_stress_integration"
        or (directory / "failure.json").exists()
        or any(
            (p / "_postprocess_incomplete.json").exists()
            for p in (directory, directory.parent)
        )
        or request["method"] != "solid_section"
        or Path(request["path"]) != source
        or manifest["sourceIdentity"] != request["sourceIdentity"]
        or Path(manifest["csv"]) != csv_path
        or csv_path.resolve() != csv_path
        or csv_path.stat().st_size != manifest["csvBytes"]
        or digest(csv_path) != manifest["csvSha256"]
    ):
        raise ValueError("Choose a complete, unmodified section result for this ODB")
    section = request["section"]
    region = request["region"]
    if (
        source.drive.upper().endswith("C:")
        or source.suffix.lower() != ".odb"
        or region["kind"] != "element_set"
        or region["scope"] != "assembly"
        or section["normal"] != [0, 0, 1]
        or section["momentReference"] != "point"
        or not 0 <= index < len(section["offsets"])
    ):
        raise ValueError(
            "Expected a non-C ODB, assembly solid set, fixed reference and valid +Z cut"
        )
    require_source_identity(source, request["sourceIdentity"])
    return request, manifest["csvSha256"]


def reported(directory, request, index, level):
    """Require identical report identity, reference and values in raw and final files."""
    with (directory / "region_values.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        rows = [r for r in csv.DictReader(stream) if int(r["cut_index"]) == index]
    frames = request["frames"]
    if len(rows) != 9 * len(frames):
        raise ValueError("Unexpected section row count")
    result = []
    for number, pick in enumerate(frames):
        with (directory / "raw_sections" / f"frame_{number}_cut_{index}.csv").open(
            encoding="utf-8-sig", newline=""
        ) as f:
            (raw,) = csv.DictReader(f)
        if (
            raw["CutName"].strip() != f"RegionCut_{number}_{index}"
            or raw["StepName"].strip() != pick["step"]
            or int(raw["FrameId"]) != pick["index"]
            or not all(
                math.isclose(
                    float(raw["Cut" + axis]), target, abs_tol=1e-6, rel_tol=1e-6
                )
                for axis, target in zip(
                    "XYZ", request["section"]["momentPoint"], strict=True
                )
            )
        ):
            raise ValueError("Raw section or reference mismatch")
        selected = [
            r
            for r in rows
            if (r["step"], int(r["frame"])) == (pick["step"], pick["index"])
        ]
        values = {r["component"]: float(r["value"]) for r in selected}
        if (
            len(selected) != 9
            or len(values) != 9
            or any(
                r["method"] != "solid_section"
                or float(r["plane_z"]) != level
                or [float(r["normal_" + a]) for a in "xyz"] != [0, 0, 1]
                or any(
                    float(r["moment_reference_" + a]) != float(raw["Cut" + a.upper()])
                    for a in "xyz"
                )
                for r in selected
            )
            or any(
                values[k] != float(raw[k]) or not math.isfinite(values[k])
                for k in COMPONENTS
            )
        ):
            raise ValueError("Reported values do not match the raw report")
        result.append([values[k] for k in COMPONENTS])
    return result


def run_stage(folder, abaqus, stage, receipt):
    worker = Path(__file__).with_name("section_response_worker.py").resolve(strict=True)
    env = os.environ.copy()
    for key in ("TMP", "TEMP", "TMPDIR", "ABQ_TMPDIR"):
        env[key] = str(folder)
    env["SECTION_TEST_STAGE"] = stage
    command = (
        ["python", str(worker)]
        if stage == "prepare"
        else ["cae", "noGUI=" + str(worker)]
    )
    with (folder / (stage + ".log")).open("xb") as output:
        subprocess.run(
            [abaqus, *command],
            cwd=folder,
            env=env,
            stdout=output,
            stderr=subprocess.STDOUT,
            check=True,
        )
    if not (folder / receipt).is_file():
        raise RuntimeError(f"No {stage} receipt. See {folder}")
    return json.loads((folder / receipt).read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--abaqus", required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--cut", type=int, required=True, help="Zero-based cut_index")
    parser.add_argument(
        "--max-elements",
        type=int,
        default=1500,
        help="Patch size cap for a quadratic-size fixture",
    )
    args = parser.parse_args()
    source = args.source.resolve(strict=True)
    directory = args.result.resolve(strict=True)
    request, csv_sha = get_result(directory, source, args.cut)
    section = request["section"]
    z = section["origin"][2] + section["offsets"][args.cut]
    actual = reported(directory, request, args.cut, z)
    initial = digest(source)
    work = Path(__file__).resolve().parents[2] / "GPTWork"
    if work.resolve() != work or work.drive.upper().endswith("C:"):
        raise ValueError("Use a non-C project with a local GPTWork")
    work.mkdir(exist_ok=True)
    folder = Path(tempfile.mkdtemp(dir=work, prefix="section-response-")).resolve(
        strict=True
    )
    if folder.parent != work:
        raise ValueError("Redirected output directory")
    print(folder, flush=True)
    cfg = {"request": request, "limit": args.max_elements, "level": z}
    (folder / "input.json").write_text(
        json.dumps(cfg, allow_nan=False), encoding="utf8"
    )
    patch = run_stage(folder, args.abaqus, "prepare", "patch.json")
    basis = run_stage(folder, args.abaqus, "measure", "response.json")
    count = len(basis["weights"])
    if (
        count != len(set(map(tuple, patch["keys"])))
        or count != len(patch["keys"])
        or patch["sha256"] != basis["sha256"]
        or digest(folder / "units.odb") != basis["sha256"]
        or digest(source) != initial
        or get_result(directory, source, args.cut) != (request, csv_sha)
        or reported(directory, request, args.cut, z) != actual
    ):
        raise ValueError("Fixture, source or original result changed")
    frames = []
    for label, target, stresses, replay in zip(
        request["frames"], actual, patch["frames"], basis["replay"], strict=True
    ):
        frames.append(
            {
                **label,
                **compare_frame(
                    target,
                    basis["weights"],
                    stresses,
                    z,
                    section["momentPoint"],
                    replay,
                ),
            }
        )
    report = {
        "method": "CAE tensor replay and unit S33 superposition",
        "sourceSha256": initial,
        "csvSha256": csv_sha,
        "unitSha256": basis["sha256"],
        "cells": count,
        "components": COMPONENTS,
        "cut": args.cut,
        "frames": frames,
    }
    data = json.dumps(report, allow_nan=False, indent=2)
    (folder / "comparison.json").write_text(data, encoding="utf8")
    print(
        f"Compared {len(frames)} frames over {count} cells. Review signed deltas in comparison.json."
    )


if __name__ == "__main__":
    main()
