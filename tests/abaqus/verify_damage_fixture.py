"""Run with project Python and an installed Abaqus. No solver is used."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def create_run(repo):
    parent = repo / "GPTWork"
    if parent.drive.upper() == "C:" or parent.resolve() != parent:
        raise ValueError("Run from a non-C drive checkout with a local GPTWork")
    parent.mkdir(exist_ok=True)
    folder = Path(tempfile.mkdtemp(dir=parent, prefix="damage-ring-")).resolve()
    if folder.parent != parent:
        raise ValueError("Unsafe run directory")
    for name in (
        "TEMP",
        "TMP",
        "TMPDIR",
        "ABQ_TMPDIR",
        "MPLCONFIGDIR",
        "ABAQUS_POSTPROCESSOR_DATA_DIR",
        "ABAQUS_SUBMITTER_DATA_DIR",
    ):
        os.environ[name] = str(folder)
    tempfile.tempdir = None
    if Path(tempfile.gettempdir()).resolve() != folder:
        raise ValueError("Temporary files escaped the run directory")
    return folder


def verify_missing_stress(folder, config, command):
    """Check a view-only scan against raw field names and known values."""
    from modules.postprocessor.process_runner import scan_field_ranges

    field = "PILE_CON_S_MISES"
    config = dict(config, scan_fields=[field], output_selection={
        "data": [field], "staticFields": [], "animationFields": [],
    })
    config.pop("static_ranges_v1", None)
    job = folder / "missing-stress.json"
    job.write_text(json.dumps(config), encoding="utf-8")
    scan = scan_field_ranges(command, job, folder / "stress.json", print)
    assert scan["unavailable_fields"] == {field: {"field_absent": [1, 4]}}
    assert len(scan["frame_catalog"]) == 5
    for row, value in zip(scan["frame_catalog"], [10, None, 12, 14, None], strict=True):
        if value is None:
            assert field not in row["ranges"]
        else:
            for limit in ("min", "max"):
                assert math.isclose(row["ranges"][field][limit], value, rel_tol=1e-5)
    return scan["unavailable_fields"]


def verify(folder, files, command):
    from modules.postprocessor.config import load_defaults
    from modules.postprocessor.paths import batch_temp_dir
    from modules.postprocessor.postprocess_execution import (
        PostprocessGroup,
        PostprocessJob,
        PostprocessOptions,
        PostprocessPlan,
        execute_postprocess_plan,
    )
    from modules.postprocessor.render_integrity import verify_render_manifest

    jobs = {
        folder / name: PostprocessJob(
            path=folder / name,
            start_step="A",
            end_step="B",
            load_direction="3",
            load_set="TOP",
            pile_display_set="PILE",
            pile_concrete_set="CONCRETE",
            soil_set="AUX",
            reinforcement_mode="none",
        )
        for name in files
    }
    settings = load_defaults()
    settings.update(
        image_width=480, image_height=360, export_transparent_background_png=False
    )
    field = "PILE_U_MAG"
    selection = {"data": ["U3"], "staticFields": [field], "animationFields": []}
    group = PostprocessGroup("known", "Known", tuple(jobs))
    options = PostprocessOptions(
        command, folder, 1, True, False, "element_cut", 0, settings, selection
    )
    plan = PostprocessPlan(jobs, (group,), options)
    result = execute_postprocess_plan(plan, log=lambda line: print(line, flush=True))
    assert len(result["outputs"]) == 2
    prescan = batch_temp_dir(plan.batch_id + "_01") / "prescan"
    report = {}
    for value in result["outputs"]:
        output = Path(value)
        name = output.name
        (entry,) = prescan.glob("*_" + name + "/frame_catalog_and_ranges.json")
        scan = json.loads(entry.read_bytes())
        auto = scan["auto_detection"]
        index, count = {
            "late": (2, [0, 12, 32, 33, 36]),
            "early": (0, [0, 33, 33, 35, 36]),
        }[name]
        expected = [index, 4]
        assert auto["damage_threshold"] == auto["coverage_threshold"] == 0.9
        assert auto["first_fracture_sequence_index"] == index + 1
        assert auto["prefracture_sequence_index"] == index
        rows = scan["frame_catalog"]
        assert [r["TotalTime"] for r in rows] == [0, 0.5, 1, 1.5, 2]
        assert [r["load"]["U3"] for r in rows] == [8, 70, 31, 18, 4]
        for row, sectors in zip(rows, count, strict=True):
            assert math.isclose(row["DamageAngularCoverage"], sectors / 36)
            assert row["FractureCandidate"] == (sectors >= 33)
            assert (field in row["ranges"]) == (row["SequenceIndex"] in expected)
        config = json.loads((output / "job_config.json").read_bytes())
        assert config["selected_sequence_indices"] == expected
        assert config["legend_ranges"][field]["observed_max"] == 31
        metadata = json.loads((output / "metadata.json").read_bytes())
        assert metadata["applied_legend_ranges"]["static"][field]["max"] == 31
        asset = Path(config["source_output_dir"])
        with (asset / "data/selected_timeline_alignment.csv").open(
            encoding="utf-8-sig", newline=""
        ) as f:
            assert [int(row["SequenceIndex"]) for row in csv.DictReader(f)] == expected
        manifest = json.loads((output / "_group_member_manifest.json").read_bytes())
        verify_render_manifest(
            output,
            expected_digest=manifest["render_manifest_sha256"],
            selection=selection,
        )
        assert not (output / "_postprocess_incomplete.json").exists()
        report[name] = {
            "selected": expected,
            "detection": auto,
            "limits": config["legend_ranges"][field],
        }
        if name == "early":
            report[name]["missing_stress"] = verify_missing_stress(
                folder, json.loads((entry.parent / "job_config.json").read_bytes()), command
            )
    assert set(report) == {"early", "late"}
    return report


def main():
    if not __debug__:
        raise RuntimeError("This acceptance check requires assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("--abaqus", required=True)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[2]
    if Path(sys.executable).resolve() != (repo / ".venv/Scripts/python.exe").resolve():
        raise RuntimeError("Run with project Python")
    folder = create_run(repo)
    print(folder, flush=True)
    sys.path.insert(0, str(repo))
    writer = Path(__file__).with_name("create_damage_fixture.py").resolve()
    with (folder / "create.log").open("wb") as log:
        subprocess.run(
            [args.abaqus, "python", str(writer), str(folder)],
            cwd=folder,
            check=True,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
    marker = folder / "sources.json"
    if not marker.is_file():
        raise RuntimeError(
            f"Fixture creation did not finish. Inspect {folder / 'create.log'}"
        )
    hashes = json.loads(marker.read_bytes())
    assert set(hashes) == {"late.odb", "early.odb"}
    report = verify(folder, hashes, args.abaqus)
    for name, digest in hashes.items():
        assert hashlib.sha256((folder / name).read_bytes()).hexdigest() == digest
    (folder / "verified.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    print("Verified", sorted(report))


if __name__ == "__main__":
    main()
