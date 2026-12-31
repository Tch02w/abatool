"""Run the actual scan protocol with a stand-in for the vendor's read-only ODB API."""

import json
import shutil
import sys

import pytest

from modules.postprocessor import runner, scan_sessions
from modules.postprocessor.parallel_activity import ParallelActivity


@pytest.fixture
def scan(tmp_path, monkeypatch):
    if tmp_path.resolve().drive.upper() == "C:":
        pytest.skip("需要非 C 盘测试目录")
    scripts = tmp_path / "worker"
    scripts.mkdir()
    for name in ("scan_odb.py", "scan_odb_core.py"):
        shutil.copyfile(runner.abaqus_script(name), scripts / name)
    (scripts / "odbAccess.py").write_text(
        """
import os
from pathlib import Path
from types import SimpleNamespace as NS
def openOdb(path, readOnly):
    assert readOnly
    source = Path(path)
    mode = source.read_text().splitlines()[0]
    if mode == 'crash':
        os._exit(9)
    if mode == 'error':
        raise ValueError('bad input')
    if mode == 'change':
        source.write_text('changed during read')
    name = source.parent.name
    return NS(
        rootAssembly=NS(instances={}, nodeSets={}, elementSets={}),
        steps={name: NS(frames=[None, None])},
        diagnosticData=NS(jobStatus=mode),
        close=lambda: source.with_suffix('.closed').write_text(str(os.getpid())),
    )
""",
        encoding="utf-8",
    )
    monkeypatch.setattr(scan_sessions, "abaqus_script", lambda name: scripts / name)
    # The local interpreter accepts the worker path directly.
    command = scan_sessions._bat_command
    monkeypatch.setattr(scan_sessions, "_bat_command", lambda args: command([sys.executable, *args[2:]]))
    paths = []
    controller = runner.MultiProcessController()
    controller.activity = ParallelActivity(1, 3)
    logs = []

    def run(modes, callback=None, *, assembly_only=False):
        if not paths:
            for i, mode in enumerate(modes):
                path = tmp_path / f"模型 {i}" / "same.odb"
                path.parent.mkdir()
                # Distinct ODB contents, even when all files have the same status.
                path.write_text(f"{mode}\n{i}")
                paths.append(path)
        return runner.scan_folder(
            "abaqus", tmp_path, tmp_path / "cache", logs.append, controller, paths,
            parameters_only=True, counts_only=True, scan_event=callback, assembly_only=assembly_only,
        )

    yield run, controller, paths, logs
    controller.activity.finish()
    assert controller.active_count == 0
    assert controller.activity.snapshot()["processes"] == 0
    assert not list((tmp_path / "cache").glob(".odb-scan-*"))


def test_reuse_rotates_workers_and_preserves_order_and_diagnostics(scan):
    run, controller, paths, logs = scan
    modes = ["JOB_STATUS_COMPLETED_SUCCESSFULLY"] * (scan_sessions.MAX_FILES + 1)
    modes[1] = "JOB_STATUS_TERMINATED_BY_EXTERNAL_REQUEST"
    result = run(modes)
    assert result["cache_hits"] == 0
    assert [r["path"] for r in result["odbs"]] == list(map(str, paths))
    assert [r["steps"] for r in result["odbs"]] == [[p.parent.name] for p in paths]
    assert [r["structure_catalog"]["jobStatus"] for r in result["odbs"]] == modes
    assert controller.activity.snapshot()["peakProcesses"] == 1
    ids = [p.with_suffix(".closed").read_text() for p in paths]
    assert len(set(ids[:-1])) == 1 and ids[-1] != ids[0]
    assert sum("原求解未完成" in line for line in logs) == 1
    logs.clear()
    again = run(modes)
    assert again["cache_hits"] == len(paths) and again["odbs"] == result["odbs"]
    assert sum("原求解未完成" in line for line in logs) == 1
    assert controller.activity.snapshot()["stages"][-1]["peakProcesses"] == 0


@pytest.mark.parametrize("assembly_only", [False, True])
def test_per_model_error_does_not_suppress_next_model(scan, assembly_only):
    run, _, paths, _ = scan
    rows = run(["error", "JOB_STATUS_EXITED_WITH_ERROR"], assembly_only=assembly_only)["odbs"]
    assert "bad input" in rows[0]["error"]
    assert not rows[1]["error"] and rows[1]["path"] == str(paths[1])
    assert rows[1]["structure_catalog"]["scope"] == ("assembly" if assembly_only else "parameters")
    assert "出错退出" in runner.analysis_warning(rows[1]["structure_catalog"])


@pytest.mark.parametrize("mode", ["change", "crash"])
@pytest.mark.parametrize("assembly_only", [False, True])
def test_worker_loss_or_source_change_preserves_previous_report(scan, tmp_path, mode, assembly_only):
    run, _, _, _ = scan
    report = tmp_path / "cache" / ("assembly_counts_report.json" if assembly_only else "parameter_counts_report.json")
    report.parent.mkdir()
    report.write_text('{"previous":true}')
    with pytest.raises(RuntimeError, match="变化|未返回|异常退出|通信失败"):
        run(["ok", mode], assembly_only=assembly_only)
    assert json.loads(report.read_bytes()) == {"previous": True}


@pytest.mark.parametrize("assembly_only", [False, True])
def test_cancel_stops_next_admission_keeps_verified_file(scan, tmp_path, assembly_only):
    run, controller, paths, _ = scan

    def cancel(path, state, *_):
        if state == "succeeded":
            controller.cancel()

    result = run(["ok", "ok"], cancel, assembly_only=assembly_only)
    assert result["cancelled"] and result["completed_count"] == 1
    assert paths[0].with_suffix(".closed").exists() and not paths[1].with_suffix(".closed").exists()
    assert not (tmp_path / "cache/parameter_counts_report.json").exists()
    assert not (tmp_path / "cache/assembly_counts_report.json").exists()
    assert len(list((tmp_path / "cache").rglob("payload.json"))) == 1
