"""Use the production member protocol with tiny CAE stand-ins in child processes."""

import json
import shutil
import sys
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest

from modules.postprocessor import member_cae, runner_parallel
from modules.postprocessor import postprocess_execution as execution
from modules.postprocessor.config import abaqus_script, write_worker_request
from modules.postprocessor.parallel_activity import ParallelActivity
from modules.postprocessor.postprocess_execution import (
    PostprocessOptions,
    _cae_for_member,
)
from modules.postprocessor.process_runner import ProcessCancelled, scan_field_ranges


@pytest.fixture
def pipeline(tmp_path, monkeypatch):
    if tmp_path.resolve().drive.upper() == "C:":
        pytest.skip("需要非 C 盘测试目录")
    folder = tmp_path / "验收 目录"
    folder.mkdir()
    script = "cae_session_worker.py"
    shutil.copyfile(abaqus_script(script), folder / script)
    (folder / "abaqus.py").write_text(
        """
from types import SimpleNamespace as NS
def select():
    session.currentViewportName = "start"
session = NS(viewports={"start":NS(makeCurrent=select)}, currentViewportName="start", odbs={})
""",
        encoding="utf-8",
    )
    (folder / "selected_values.py").write_text("", encoding="utf-8")
    (folder / "scan_legend_limits.py").write_text(
        """
from pathlib import Path
import json,os
def write_scan(reader, job, reply, reusable):
    assert reusable
    cfg = json.loads(Path(job).read_bytes())
    if cfg.get("mode") == "history":
        raise ValueError("No history output for CFT1, CFT2")
    odb = cfg["odb_path"]
    result = dict(odb_path=odb, frame_catalog=[dict(SequenceIndex=0, ranges={})], pid=os.getpid())
    Path(reply).write_text(json.dumps(result), encoding="utf-8")
""",
        encoding="utf-8",
    )
    (folder / "extract_job_worker_base.py").write_text(
        """
from abaqus import session
from pathlib import Path
import os, sys, json
def run(script):
    assert script == sys.argv[0]
    job = Path(sys.argv[1])
    mode = json.loads(job.read_bytes()).get("mode")
    if mode == "exit":
        os._exit(0)
    if mode == "stale":
        print("CAE_RESULT|" + "a"*32,flush=True)
        return
    if mode == "failed":
        raise RuntimeError("missing field")
    if mode == "leak":
        session.odbs[1] = "left open"
    session.viewports["ODB PostProcessor"] = True
    session.currentViewportName = "ODB PostProcessor"
    job.with_suffix(".pid").write_text(str(os.getpid()))
    print("FREEBODY_DONE|1|1|4|100|0.31", flush=True)
""",
        encoding="utf-8",
    )
    (folder / "render_group_contours.py").write_text(
        """
from pathlib import Path
from abaqus import session
import sys,os,json
assert session.currentViewportName == "start" and len(session.viewports) == 1 and not session.odbs
assert "--notify-frames" in sys.argv
cfg = json.loads(Path(sys.argv[1]).read_bytes())
session.viewports["Group contour renderer"] = True
receipt = dict(status="succeeded", request_id="other" if cfg.get("mode")=="other" else cfg["render_request_id"])
out = Path(cfg["output_dir"])
(out / "metadata.json").write_text(json.dumps(dict(group_render_receipt=receipt, pid=os.getpid())))
print("GIF_READY|test|U|1|1",flush=True)
""",
        encoding="utf-8",
    )
    monkeypatch.setattr(member_cae, "abaqus_script", lambda name: folder / name)
    monkeypatch.setattr(member_cae, "temp_root", lambda: folder)
    command = member_cae._bat_command
    monkeypatch.setattr(
        member_cae,
        "_bat_command",
        lambda args: command([sys.executable, folder / script]),
    )
    controller = runner_parallel.MultiProcessController()
    model = folder / "测试.odb"
    model.write_bytes(b"fixture")
    logs = []

    def job(stage, mode="", source=model):
        file = folder / stage / "job_config.json"
        write_worker_request(
            file,
            {
                "odb_path": str(source),
                "output_dir": str(file.parent),
                "render_request_id": "test",
                "mode": mode,
            },
        )
        return file

    yield controller, job, logs
    assert not controller.active_count and not controller._processes
    assert not list(folder.glob("member-*"))


@pytest.mark.parametrize("selected", [["H_CFT1", "H_CFT2"], ["H_CFT1"]])
def test_cae_missing_history_identifies_member_and_translates_only_selected_channels(pipeline, selected):
    controller, job, logs = pipeline
    scan = job("scan", "history")
    cfg = json.loads(scan.read_bytes())
    cfg["output_selection"] = {"data": selected}
    scan.write_text(json.dumps(cfg), encoding="utf-8")
    out = scan.parent / "out.json"
    diagnostic = "预扫描失败 · No history output for CFT1, CFT2"
    with (
        pytest.raises(RuntimeError) as failure,
        member_cae.MemberCae("test", controller) as cae,
    ):
        scan_field_ranges("test", scan, out, logs.append, controller, cae)
    assert str(failure.value) == "测试.odb · " + diagnostic
    if len(selected) == 2:
        assert "缺少 CFT1、CFT2 接触历程" in logs[-1]
    else:
        assert logs[-1] == diagnostic
    assert not out.exists()


def test_singleton_handoff_restores_view_and_checks_each_receipt(pipeline):
    controller, job, logs = pipeline
    with member_cae.MemberCae("test", controller) as cae:
        assert not controller.active_count
        scan = job("scan")
        result = scan_field_ranges(
            "test", scan, scan.parent / "out.json", logs.append, controller, cae
        )
        assert controller.active_count == 1
        numeric = job("numeric")
        runner_parallel.run_job("test", numeric, logs.append, controller, cae)
        assert int(numeric.with_suffix(".pid").read_text()) == result["pid"]
        shutil.rmtree(numeric.parent)
        render = job("render")
        runner_parallel.render_group_contours(
            "test", render, logs.append, controller, cae, notify_frames=True
        )
        assert (
            json.loads((render.parent / "metadata.json").read_bytes())["pid"]
            == result["pid"]
        )
        assert not controller.active_count
        assert any("截面力 1/1" in line for line in logs)
        assert "GIF_READY|test|U|1|1" in logs
        assert sum("复用本模型" in line for line in logs) == 2
        assert sum("CAE 启动就绪" in line for line in logs) == 1


def test_group_handoff_keeps_one_pid_per_odb_across_both_dispatches(
    pipeline, tmp_path, monkeypatch
):
    controller, _, logs = pipeline
    controller.activity = ParallelActivity(2, 2)
    # Identical stems in different directories require two separate sessions.
    paths = [tmp_path / group / "same.odb" for group in ("first", "second")]
    for path in paths:
        path.parent.mkdir()
        path.write_bytes(path.parent.name.encode())
    plan = execution.PostprocessPlan(
        jobs={path: execution.PostprocessJob(path, "Load", "Load") for path in paths},
        groups=(execution.PostprocessGroup("group", "pair", tuple(paths)),),
        options=PostprocessOptions(
            "test",
            tmp_path,
            2,
            True,
            False,
            "element_cut",
            0,
            {"local_abaqus_release": "2025"},
        ),
    )
    pids = {}

    def scan(*args):
        response = scan_field_ranges(*args)
        pids[Path(response["odb_path"])] = response["pid"]
        return response

    def prepare(source, *, payload, extract, **kwargs):
        assert len(pids) == 2
        config = source.path.parent / "asset" / "job_config.json"
        write_worker_request(config, payload)
        extract(config)
        assert int(config.with_suffix(".pid").read_text()) == pids[source.path]
        (config.parent / "metadata.json").write_text("{}", encoding="utf-8")
        return config.parent

    @contextmanager
    def frames(config_path, config, *args, reuse_render, **kwargs):
        assert reuse_render is not None
        reuse_render(config_path, SimpleNamespace(receive=logs.append, future=True))
        yield None

    monkeypatch.setattr(
        execution,
        "scan_folder",
        lambda *a, **kw: {"odbs": [{"path": str(p)} for p in paths]},
    )
    monkeypatch.setattr(execution, "job_scan_issues", lambda *a: [])
    monkeypatch.setattr(execution, "scan_field_ranges", scan)
    monkeypatch.setattr(execution, "prepare_numeric_asset", prepare)
    monkeypatch.setattr(execution, "render_frames", frames)
    monkeypatch.setattr(execution, "finalize_render_output", lambda *a, **kw: None)
    monkeypatch.setattr(execution, "write_group_member_manifest", lambda *a, **kw: None)
    try:
        result = execution.execute_postprocess_plan(
            plan, log=logs.append, controller=controller
        )
    finally:
        controller.activity.finish()
    assert len(set(pids.values())) == 2
    for path, out in zip(paths, result["outputs"], strict=True):
        assert (
            json.loads((Path(out) / "metadata.json").read_bytes())["pid"] == pids[path]
        )
    assert controller.activity.snapshot()["peakProcesses"] == 2


@pytest.mark.parametrize(
    "mode, text",
    [
        ("exit", "未返回"),
        ("leak", "未释放"),
        ("failed", "missing field"),
        ("stale", "其他任务"),
    ],
)
def test_bad_or_missing_completion_never_publishes(mode, text, pipeline):
    controller, job, logs = pipeline
    with (
        pytest.raises(RuntimeError, match=text),
        member_cae.MemberCae("test", controller) as cae,
    ):
        runner_parallel.run_job(
            "test", job("numeric", mode), logs.append, controller, cae
        )


@pytest.mark.parametrize(
    "failure, text",
    [
        ("model", "不能切换"),
        ("repeat", "重复"),
        ("receipt", "渲染回执不属于本次请求"),
    ],
)
def test_worker_and_control_plane_both_validate_identity(failure, text, pipeline):
    controller, job, logs = pipeline
    with (
        pytest.raises(RuntimeError, match=text),
        member_cae.MemberCae("test", controller) as cae,
    ):
        numeric = job("numeric")
        runner_parallel.run_job("test", numeric, logs.append, controller, cae)
        if failure == "repeat":
            runner_parallel.run_job("test", numeric, logs.append, controller, cae)
        if failure == "model":
            cae.request(
                "render", job("render", source=numeric), logs.append, notify=True
            )
        runner_parallel.render_group_contours(
            "test",
            job("render", "other"),
            logs.append,
            controller,
            cae,
            notify_frames=True,
        )


def test_cancel_between_stages_closes_only_this_worker(pipeline):
    controller, job, logs = pipeline
    with (
        pytest.raises(ProcessCancelled),
        member_cae.MemberCae("test", controller) as cae,
    ):
        runner_parallel.run_job("test", job("numeric"), logs.append, controller, cae)
        controller.cancel()
        runner_parallel.render_group_contours(
            "test", job("render"), logs.append, controller, cae, notify_frames=True
        )


@pytest.mark.parametrize(
    "version, split, single, data, draw, eligible",
    [
        ("2024", False, True, "FULL", True, False),
        ("2025", True, True, "FULL", True, True),
        ("2025", True, True, "RF3", False, False),
        ("2025", True, False, "FULL", True, True),
        ("2025", False, True, "RF3", False, False),
        ("2025", False, True, "RF3", True, True),
        ("2025", False, True, "AXIAL", False, True),
        ("2025", False, False, "AXIAL", False, False),
    ],
)
def test_slot_eligibility_never_starts_a_process(
    tmp_path, version, split, single, data, draw, eligible
):
    selection = {
        "data": [data],
        "staticFields": ["PILE_U_MAG"] if draw else [],
        "animationFields": [],
    }
    options = PostprocessOptions(
        "test",
        tmp_path,
        1,
        False,
        False,
        "element_cut",
        0,
        {"local_abaqus_release": version},
        selection,
        parallel_field_rendering=split,
    )
    controller = runner_parallel.MultiProcessController()
    with _cae_for_member(options, controller, single=single) as cae:
        assert (cae is not None) == eligible
        assert controller.active_count == 0
