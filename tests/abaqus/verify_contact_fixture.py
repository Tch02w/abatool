"""Opt-in contact reference. Run with project Python and Abaqus, never a solver."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

# Step-local times, displacement multiplier, contact multiplier. Step B's
# first field frame differs from A's last one to expose an incorrect join.
AXIS = (
    ("A", 0, 0, 0, 0),
    ("A", 1, 0.25, 1, 1),
    ("A", 2, 0.75, 3, 3),
    ("A", 3, 1, 4, 4),
    ("B", 0, 0, 20, 4),
    ("B", 1, 0.25, 2, 2),
    ("B", 2, 0.5, 0, 0),
    ("B", 3, 1, -2, -2),
)
ALL = ["H_" + key + axis for key in ("CFN", "CFS", "CFT") for axis in "123M"]
CASES = {
    "raw": ("3", "A", [*ALL, "U3", "RF3"]),
    **{
        k: (d, "A", [*ALL, "U3", "RF3", "LOAD_SHARING"])
        for k, d in (("z", "3"), ("x", "1"), ("xz", "1+3"))
    },
    "subset": ("3", "A", ["H_CFN3", "LOAD_SHARING"]),
    "stepB": ("3", "B", [*ALL, "U3", "RF3", "LOAD_SHARING"]),
    "mixed": ("3", "A", ["H_CFS3", "RF3", "LOAD_SHARING"]),
}


def samples(channel, start, gap):
    """Expected raw samples by surface, before any sum or interpolation."""
    axis = "123M".index(channel[-1])
    for step in ("A", "B"):
        if step < start:
            continue
        main = [(0, 0), (1, 4)] if step == "A" else [(0, 4), (0.5, 0), (1, -2)]
        if channel.startswith("CFT"):
            series = [("OTHER", (300, 0, -400, 500)[axis], [(0.125, 1), (0.875, 2)])]
        elif channel.startswith("CFS"):
            grid = main if step == "A" else [(0, 4), (0.5, 0), (0.875, -2)]
            series = [("PILE", (1800, 0, -2400, 3000)[axis], grid)]
        else:
            series = []
            if axis in (0, 2):
                grid = (
                    [(0, 0), (0.5, 2), (1, 4)]
                    if step == "A"
                    else [(0, 4), (0.25, 2), (0.5, 0), (1, -2)]
                )
                series.append(("KEY-1-1 FACE-A", 200 if axis == 0 else -600, main))
                series.append(("KEY-1-1 FACE-B", 400 if axis == 0 else -200, grid))
            else:
                series.append(("KEY-1-1", 0 if axis == 1 else 1000, main))
            if not (gap and step == "B" and axis == 2):
                series.append(("KEY-1-2", (-600, 0, 800, 1000)[axis], main))
        for surface, factor, grid in series:
            for time, value in grid:
                yield (
                    step,
                    "Assembly ASSEMBLY",
                    channel + " " + surface,
                    time,
                    factor * (abs(value) if axis == 3 else value),
                )


def sharing(direction, step, gap, level, contact):
    # The prescribed force triangle is 6:8:10 kN per unit input.
    scale = {"1": 6, "3": -8, "1+3": 10}[direction]
    single = direction != "1+3"
    partial = gap and step == "B" and direction != "1"
    signed = scale * contact
    reaction = abs(scale * level)
    first = abs(signed) / 10
    friction = 3 * first
    residual = reaction - 5 * first
    return {
        "LoadDirection": direction,
        "ContactHistoryStatus": "partial" if partial else "aligned",
        "ContactHistoryDetail": "KEY_1_2 缺 CFN 方向 3。幅值仅供参考"
        if partial
        else None,
        "PileTopDisplacement_mm": scale * (level if single else abs(level)) / 8,
        "PileTopDisplacementAbs_mm": reaction / 8,
        "PileTopReactionSigned_kN": scale * level if single else None,
        "PileTopReaction_kN": reaction,
        "KEY_1_1_HistorySigned_kN": signed / 10 if single else None,
        "KEY_1_1_Bearing_kN": first,
        "KEY_1_2_HistorySigned_kN": -signed / 10 if single and not partial else None,
        "KEY_1_2_Bearing_kN": None if partial else first,
        "KEY_1_GroupCount": 2,
        "KEY_1_GroupTotalBearing_kN": None if partial else 2 * first,
        "KEY_1_GroupAverageBearing_kN": None if partial else first,
        "RootKeyCount": 2,
        "RootKeyHistorySignedSum_kN": 0 if single and not partial else None,
        "RootKeyTotalBearing_kN": None if partial else 2 * first,
        "RootKeyAverageBearing_kN": None if partial else first,
        "PileShaftFrictionSigned_kN": signed * 0.3 if single else None,
        "PileShaftFriction_kN": friction,
        "UnresolvedResistance_kN": None if partial else residual,
        "RootKeyShare_percent": 200 * first / reaction
        if reaction and not partial
        else None,
        "PileShaftShare_percent": 100 * friction / reaction if reaction else None,
        "UnresolvedShare_percent": 100 * residual / reaction
        if reaction and not partial
        else None,
        "KEY_1_1_CFNM_Reference_kN": abs(contact),
        "KEY_1_2_CFNM_Reference_kN": abs(contact),
        "PILE_CFSM_Reference_kN": 3 * abs(contact),
    }


def match(row, expected):
    assert row.keys() == expected.keys(), (row.keys(), expected.keys())
    for name, value in expected.items():
        actual = row[name]
        if value is None:
            assert actual in (None, ""), (name, actual)
        elif isinstance(value, str):
            assert str(actual) == value, (name, actual, value)
        else:
            assert actual not in (None, "") and math.isclose(
                float(actual), value, rel_tol=1e-12, abs_tol=1e-12
            ), (name, actual, value)


def check_asset(asset, case, gap):
    from openpyxl import load_workbook

    direction, start, data = CASES[case]
    frames = AXIS[4:] if start == "B" else AXIS[:4] + AXIS[5:]
    timeline, loads, shares = [], [], []
    for i, (step, frame, time, level, contact) in enumerate(frames):
        index = int(step == "B")
        row = {
            "SequenceIndex": i,
            "StepIndex": index,
            "StepName": step,
            "FrameIndex": frame,
            "IncrementNumber": frame,
            "StepTime": time,
            "TotalTime": index + time,
        }
        timeline.append(row)
        load = {"RF3_N": -8000 * level, "U3_mm": -level}
        loads.append(
            {**row, **{k: v for k, v in load.items() if k.split("_")[0] in data}}
        )
        shares.append({**row, **sharing(direction, step, gap, level, contact)})
    tables = {"Timeline": "data/timeline_alignment.csv"}
    if "RF3" in data:
        tables["Load_Raw"] = "data/load_point_raw.csv"
    if "LOAD_SHARING" in data:
        tables["Load_Sharing"] = "History_Output/load_resistance_processed.csv"
    tables.update({key: f"History_Output/{key}.csv" for key in data if key in ALL})
    selected = "data/selected_timeline_alignment.csv"
    assert {p.relative_to(asset).as_posix() for p in asset.rglob("*.csv")} == set(
        tables.values()
    ) | {selected}
    with (asset / selected).open(encoding="utf-8-sig", newline="") as f:
        (last,) = csv.DictReader(f)
        match(last, timeline[-1])
    partial = (
        sum(row["ContactHistoryStatus"] == "partial" for row in shares)
        if "LOAD_SHARING" in data
        else 0
    )
    book = load_workbook(asset / "summary.xlsx", read_only=True, data_only=True)
    counts = {}
    try:
        assert set(book.sheetnames) == {"Summary", *tables}
        assert bool(book["Summary"]["B4"].value) == bool(partial)
        for title, path in tables.items():
            with (asset / path).open(encoding="utf-8-sig", newline="") as f:
                csv_rows = list(csv.DictReader(f))
            values = book[title].values
            columns = next(values)
            xlsx_rows = [dict(zip(columns, row, strict=True)) for row in values]
            if title in ALL:
                expected = Counter(samples(title[2:], start, gap))
                for rows in (csv_rows, xlsx_rows):
                    assert (
                        Counter(
                            (
                                r["StepName"],
                                r["HistoryRegion"],
                                r["OutputName"],
                                float(r["StepTime"]),
                                float(r["Value"]),
                            )
                            for r in rows
                        )
                        == expected
                    ), title
                counts[title] = len(csv_rows)
            else:
                wanted = {
                    "Timeline": timeline,
                    "Load_Raw": loads,
                    "Load_Sharing": shares,
                }[title]
                for a, b, want in zip(csv_rows, xlsx_rows, wanted, strict=True):
                    match(a, want)
                    match(b, want)
    finally:
        book.close()
    meta = json.loads((asset / "metadata.json").read_bytes())
    assert (
        set(meta["selected_data"]) == set(data)
        and meta["history_sample_counts"] == counts
    )
    assert meta.get("load_sharing_coverage", {}).get("incomplete", 0) == partial
    return {
        "frames": len(frames),
        "samples": sum(counts.values()),
        "partial": partial,
        "sharing": len(frames) if "LOAD_SHARING" in data else 0,
        "sheets": len(tables) + 1,
    }


def verify_outputs(outputs, folder, case):
    from PIL import Image

    report = {}
    for name in outputs:
        directory = Path(name)
        assert directory.resolve(strict=True) == directory and directory.is_relative_to(
            folder
        )
        config = json.loads((directory / "job_config.json").read_bytes())
        source = Path(config["odb_path"])
        assert source.parent == folder and source.name not in report
        asset = Path(config["source_output_dir"])
        assert asset.resolve(strict=True) == asset and asset.is_relative_to(folder)
        result = check_asset(asset, case, source.name == "gap.odb")
        pictures = (
            {"contours/PILE_U_MAG_LAST.png": 1, "animations/PILE_U_MAG.gif": 7}
            if case == "mixed"
            else {}
        )
        for root in (directory, asset):
            found = {
                p.relative_to(root).as_posix()
                for p in root.rglob("*")
                if p.suffix.lower() in (".png", ".gif")
            }
            assert found == (pictures.keys() if root == directory else set()), found
        for file, frames in pictures.items():
            with Image.open(directory / file) as image:
                assert image.size == (480, 360) and image.n_frames == frames
                for i in range(frames):
                    image.seek(i)
                    image.load()
        report[source.name] = result
    assert set(report) == {"complete.odb", "gap.odb"}
    return report


def run_cases(folder, command):
    from modules.postprocessor.config import load_defaults
    from modules.postprocessor.postprocess_execution import (
        PostprocessGroup,
        PostprocessJob,
        PostprocessOptions,
        PostprocessPlan,
        execute_postprocess_plan,
    )

    settings = load_defaults()
    settings.update(
        image_width=480,
        image_height=360,
        export_white_background_png=True,
        export_transparent_background_png=False,
    )
    reports = {}
    for case, (direction, start, data) in CASES.items():
        jobs = {
            path: PostprocessJob(
                path=path,
                start_step=start,
                end_step="B",
                frame_mode="last",
                load_direction=direction,
                load_set="TOP",
                pile_display_set="PILE",
                pile_concrete_set="CONCRETE",
                soil_set="AUX",
                reinforcement_mode="none",
            )
            for path in (folder / "complete.odb", folder / "gap.odb")
        }
        group = PostprocessGroup("known", "Known", tuple(jobs))
        images = ["PILE_U_MAG"] if case == "mixed" else []
        selection = {
            "data": list(data),
            "staticFields": images,
            "animationFields": images.copy(),
        }
        options = PostprocessOptions(
            command, folder, 2, False, False, "element_cut", 0, settings, selection
        )
        plan = PostprocessPlan(jobs, (group,), options)
        result = execute_postprocess_plan(
            plan, log=lambda line: print(line, flush=True)
        )
        reports[case] = verify_outputs(result["outputs"], folder, case)
        print("Verified", case, reports[case], flush=True)
    return reports


def check_sources(folder, sources):
    if set(sources) != {"complete.odb", "gap.odb"}:
        raise RuntimeError("Missing or unexpected reference model")
    for name, digest in sources.items():
        path = folder / name
        if (
            path.resolve(strict=True) != path
            or hashlib.sha256(path.read_bytes()).hexdigest() != digest
        ):
            raise RuntimeError(f"Unexpected fixture contents: {name}")


def main():
    if not __debug__:
        raise RuntimeError("This acceptance check requires assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("--abaqus", required=True)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[2]
    if (
        repo.drive.upper() != "G:"
        or Path(sys.executable).resolve()
        != (repo / ".venv/Scripts/python.exe").resolve()
    ):
        raise RuntimeError("Run with project Python on G:")
    sys.path.insert(0, str(repo))
    from tests.abaqus.verify_damage_fixture import create_run

    folder = create_run(repo, prefix="history-reference-")
    print(folder, flush=True)
    os.environ["ABAQUS_TOOLS_PROFILE_DIR"] = str(folder / "profile")
    writer = Path(__file__).with_name("create_contact_fixture.py").resolve()
    with (folder / "create.log").open("xb") as log:
        subprocess.run(
            [args.abaqus, "python", str(writer), str(folder)],
            env={**os.environ, "PYTHONPATH": str(writer.parent)},
            cwd=folder,
            check=True,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
    marker = folder / "sources.json"
    if not marker.is_file():
        raise RuntimeError(f"Fixture incomplete. Inspect {folder / 'create.log'}")
    hashes = json.loads(marker.read_bytes())
    check_sources(folder, hashes)
    reports = run_cases(folder, args.abaqus)
    check_sources(folder, hashes)
    with (folder / "verified.json").open("x", encoding="utf-8") as out:
        json.dump(reports, out, indent=2)


if __name__ == "__main__":
    main()
