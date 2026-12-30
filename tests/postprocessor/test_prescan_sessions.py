"""Exercise both real pre-scan entry points and pipes with read-only ODB stand-ins."""

import json
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest

from modules.postprocessor import process_runner, scan_sessions
from modules.postprocessor.config import write_worker_request
from modules.postprocessor.parallel_activity import ParallelActivity
from modules.postprocessor.runner_parallel import MultiProcessController


@pytest.fixture
def prescans(tmp_path, monkeypatch):
    if tmp_path.resolve().drive.upper() == "C:":
        pytest.skip("需要非 C 盘测试目录")
    scripts = tmp_path / "worker"
    scripts.mkdir()
    for name in ("scan_legend_worker.py", "scan_legend_limits.py", "selected_values.py",
                 "damage_blocks.py", "cae_load_series.py"):
        shutil.copyfile(scan_sessions.abaqus_script(name), scripts / name)
    (scripts / "abaqus.py").write_text(
        """
import os, sys
from types import SimpleNamespace as NS
from pathlib import Path
keys = "COMPONENT CONTOURS_ON_DEF INTEGRATION_POINT INVARIANT NODAL OFF ON PLANE"
sys.modules["abaqusConstants"] = NS(**{key:key for key in keys.split()})
sys.modules["displayGroupOdbToolset"] = NS(LeafFromElementSets=lambda elementSets: elementSets)
sys.modules["visualization"] = NS()
def ignore(**kwargs):
    pass
def viewport(name, **kwargs):
    assert not session.viewports
    display = NS(setValues=ignore, setPrimaryVariable=ignore, setFrame=ignore,
                 display=NS(setValues=ignore), displayGroup=NS(replace=ignore),
                 contourOptions=NS(setValues=ignore, autoMinValue=0, autoMaxValue=os.getpid()))
    view = NS(odbDisplay=display, forceRefresh=ignore, setValues=ignore)
    session.viewports[name] = view
    return view
def open_odb(name, readOnly):
    assert readOnly and not session.odbs
    mode = Path(name).read_text()
    if mode == 'silent':
        os._exit(0)
    if mode == 'broken':
        raise ValueError("bad input")
    frame = NS(incrementNumber=0, frameValue=0, fieldOutputs={"S":object()})
    obj = NS(steps={"Load": NS(frames=[frame])}, rootAssembly=NS(elementSets={"C":object()}),
             close=lambda: None if mode == "leak" else session.odbs.pop(name))
    session.odbs[name] = obj
    return obj
session = NS(viewports={}, odbs={}, openOdb=open_odb, Viewport=viewport)
""", encoding="utf-8")
    (scripts / "odbAccess.py").write_text(
        """
from pathlib import Path
from types import SimpleNamespace as NS
import os
busy = False
def openOdb(path, readOnly):
    global busy
    assert readOnly and not busy
    busy = True
    source = Path(path)
    mode = source.read_text()
    if mode == "channels-error":
        raise ValueError("invalid data source")
    if mode == "channels-silent":
        os._exit(0)
    def close():
        global busy
        if mode == "channels-close":
            raise RuntimeError("cannot close")
        source.with_suffix(".closed").write_text(str(os.getpid()))
        busy = False
    frame = NS(incrementNumber=int(source.parent.name), frameValue=0.25)
    return NS(steps={"Load":NS(frames=[frame])}, close=close)
""", encoding="utf-8")
    monkeypatch.setattr(scan_sessions, "abaqus_script", lambda name: scripts / name)
    command = scan_sessions._bat_command
    monkeypatch.setattr(scan_sessions, "_bat_command", lambda args: command([
        sys.executable, args[2].removeprefix("noGUI="), *args[3:],
    ]))
    root = tmp_path / "预扫描 目录"
    controller = MultiProcessController()
    sessions = scan_sessions.PrescanSessions("test", root, controller)
    logs = []

    def run(index, mode="normal"):
        directory = root / str(index)
        source = directory / "同名.odb"
        directory.mkdir(parents=True, exist_ok=True)
        source.write_text(mode)
        job = directory / "job_config.json"
        write_worker_request(job, {
            "odb_path": str(source), "start_step": "Load", "end_step": "Load", "soil_set": "",
            "pile_display_set": "P", "pile_concrete_set": "C", "reinforcement_mode": "none",
            "output_selection": {"data": []}, "settings": {"damage_threshold": 0.8},
            "scan_fields": [] if mode.startswith("channels") else ["PILE_CON_S_MISES"],
        })
        reply = directory / "report.json"
        result = process_runner.scan_field_ranges("test", job, reply, logs.append, controller, sessions)
        assert Path(result["odb_path"]) == source and json.loads(reply.read_bytes()) == result
        if mode == "channels":
            assert result["frame_catalog"][0]["IncrementNumber"] == index
            assert source.with_suffix(".closed").exists()
        return result["frame_catalog"][0]["ranges"].get("PILE_CON_S_MISES", {}).get("max")

    try:
        yield run, root, controller, sessions
    finally:
        sessions.close()
        assert not controller.active_count and not list(root.rglob(".scan-*"))


def test_cae_reuses_kernel_but_releases_every_view_and_odb(prescans):
    run, _, controller, sessions = prescans
    first = run(0)
    for n in range(1, scan_sessions.MAX_PRESCAN_FILES):
        assert controller.active_count == 1 and run(n) == first
    assert controller.active_count == 0
    assert run(0) and controller.active_count == 1
    assert sessions.files == scan_sessions.MAX_PRESCAN_FILES + 1 and sessions.launches == 2


@pytest.mark.parametrize("mode", ["broken", "silent", "leak"])
def test_invalid_cae_response_retires_worker_and_keeps_prior_report(prescans, mode):
    run, root, controller, _ = prescans
    run(0)
    path = root / "0/report.json"
    old = path.read_bytes()
    with pytest.raises(RuntimeError, match="预扫描失败|未返回"):
        run(0, mode)
    assert not controller.active_count and path.read_bytes() == old


def test_supplement_and_cae_share_one_slot_in_both_directions(prescans, monkeypatch):
    run, _, controller, sessions = prescans
    attach = controller.attach

    def only_one(process):
        assert not controller.active_count
        attach(process)

    monkeypatch.setattr(controller, "attach", only_one)
    assert run(0) and controller.active_count == 1
    assert run(1, "channels") is None and controller.active_count == 1
    assert run(2, "channels") is None and controller.active_count == 1
    assert run(3) and controller.active_count == 1
    assert (sessions.files, sessions.launches) == (2, 2)
    assert (sessions.channel_files, sessions.channel_launches) == (2, 1)


def test_channel_process_closes_each_source_and_rotates(prescans):
    run, root, controller, sessions = prescans
    ids = []
    for n in range(scan_sessions.MAX_PRESCAN_FILES + 1):
        run(n, "channels")
        ids.append((root / str(n) / "同名.closed").read_text())
        if n + 1 == scan_sessions.MAX_PRESCAN_FILES:
            assert not controller.active_count
    assert len(set(ids[:-1])) == 1 and ids[-1] != ids[0]
    assert sessions.channel_launches == 2 and not sessions.files


@pytest.mark.parametrize("mode", ["channels-error", "channels-silent", "channels-close"])
def test_channel_reader_failure_keeps_prior_result_and_retires_process(prescans, mode):
    run, root, controller, sessions = prescans
    run(0, "channels")
    previous = (root / "0/report.json").read_bytes()
    with pytest.raises(RuntimeError, match="预扫描失败|未返回"):
        run(0, mode)
    assert not controller.active_count and (root / "0/report.json").read_bytes() == previous
    assert sessions.channel_files == sessions.channel_launches == 1


@pytest.mark.parametrize("channels", [False, True])
def test_reader_rejects_unrelated_ticket_without_reading_a_model(prescans, channels):
    _, root, _, sessions = prescans
    root.mkdir()
    with pytest.raises(RuntimeError, match="未返回|异常退出"):
        sessions._run(root, "../.scan-not-a-job", lambda _: None,
                      command=sessions.channel_command if channels else sessions.command)


def test_channel_reader_rejects_already_used_output_directory(prescans):
    run, root, controller, sessions = prescans
    run(0, "channels")
    reply = root / "0/.scan-reused/result.json"
    reply.parent.mkdir()
    reply.write_bytes(b"previous")
    try:
        with pytest.raises(RuntimeError, match="未返回|异常退出"):
            sessions.run(root / "0/job_config.json", reply, lambda _: None, channels=True)
        assert reply.read_bytes() == b"previous" and not controller.active_count
    finally:
        reply.unlink()
        reply.parent.rmdir()


@pytest.mark.parametrize("mode", ["normal", "channels"])
def test_cancelled_group_never_reuses_an_idle_kernel(prescans, mode):
    run, root, controller, sessions = prescans
    run(1, mode)
    controller.cancel_requested = True
    with pytest.raises(process_runner.ProcessCancelled):
        run(2, mode)
    assert not (root / "2/report.json").exists()
    assert sessions.files + sessions.channel_files == sessions.launches + sessions.channel_launches == 1


@pytest.mark.parametrize("mode", ["normal", "channels"])
def test_reducing_limit_releases_only_idle_readers(prescans, monkeypatch, mode):
    run, _, controller, sessions = prescans
    meeting = Barrier(3, timeout=15)
    read = scan_sessions._Session.read

    def blocked(session, ticket, log):
        meeting.wait()
        meeting.wait()
        read(session, ticket, log)

    activity = controller.activity = ParallelActivity(2, 2)
    activity.begin("预扫描", 2)
    monkeypatch.setattr(scan_sessions._Session, "read", blocked)
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(run, i, mode) for i in (0, 1)]
            meeting.wait()
            assert activity.resize(1, 1)
            sessions.retire_excess()
            assert controller.active_count == 2
            meeting.wait()
            results = [f.result() for f in futures]
            if mode == "normal":
                assert len(set(results)) == 2
            else:
                assert results == [None, None]
        sessions.retire_excess()
        assert controller.active_count == 1
        assert sessions.files + sessions.channel_files == sessions.launches + sessions.channel_launches == 2
    finally:
        sessions.close()
        activity.finish()
    assert activity.snapshot()["processes"] == 0
