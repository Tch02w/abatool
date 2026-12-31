import json
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

from modules.postprocessor import gif_stream, image_tasks
from modules.postprocessor import postprocess_execution as execution
from modules.postprocessor.parallel_activity import ParallelActivity
from modules.postprocessor.process_runner import ProcessCancelled
from modules.postprocessor.render_integrity import verify_render_manifest
from modules.postprocessor.runner_parallel import MultiProcessController


@pytest.mark.parametrize("early", [False, True])
@pytest.mark.parametrize("mode", ["auto", "all", "manual", "last"])
def test_group_results_preserve_requested_order_after_parallel_completion(tmp_path, monkeypatch, early, mode):
    paths = [tmp_path / name for name in ("z-last-alphabetically.odb", "a-first-alphabetically.odb")]
    counts = dict(zip(paths, (3, 7), strict=True))
    expression = "2，1-0, 2" if mode == "manual" else "123"

    def expected(count):
        if mode == "all":
            return list(range(count))
        if mode == "manual":
            return [0, 1, 2]
        return [count - 1]

    def worker_expression(count):
        return {"manual": "0-2", "last": str(count - 1)}.get(mode, "")

    for path in paths:
        path.write_bytes(path.name.encode())
    group = execution.PostprocessGroup("g", "comparison", tuple(paths))
    plan = execution.PostprocessPlan(
        jobs={path: execution.PostprocessJob(path=path, start_step="Load", end_step="Load",
                                            frame_mode=mode, manual_sequence_expression=expression,
                                            prefracture_sequence_index=88 if mode == "last" else -1,
                                            pile_display_set="PILE", reinforcement_mode="none") for path in paths},
        groups=(group,), options=execution.PostprocessOptions(
            "abaqus", tmp_path, 2, True, False, "element_cut", 0,
            {"animation_duration_seconds": 4, "export_transparent_background_png": False,
             "image_width": 8, "image_height": 8}), batch_id="ordered",
    )
    monkeypatch.setattr(execution, "batch_temp_dir", lambda batch: tmp_path / "scratch" / batch)
    def prescan(command, config_path, *args):
        path = Path(json.loads(config_path.read_text(encoding="utf-8"))["odb_path"])
        return {**({"unavailable_fields": {}} if early else {}), "frame_catalog": [
            {"SequenceIndex": i, "ranges": {"PILE_U_MAG": {"min": 0, "max": 1}}}
            for i in range(counts[path])
        ]}

    def prepare(source, **kwargs):
        count = counts[source.path]
        assert kwargs["numeric_snapshot"]["manual_sequence_expression"] == worker_expression(count)
        assert kwargs["numeric_snapshot"]["selected_sequence_indices"] == expected(count)
        asset = tmp_path / source.path.stem
        (asset / "data").mkdir(parents=True)
        metadata = {}
        if source.path == paths[0]:
            metadata["load_sharing_coverage"] = {
                "direction": "1", "frames": 3, "incomplete": 1, "first_issue": "Load 帧序号 1，桩侧缺 CFS 方向 1",
            }
        (asset / "metadata.json").write_text(json.dumps(metadata), encoding="utf-8")
        (asset / "data/timeline_alignment.csv").write_text(
            "SequenceIndex,StepIndex,StepName,FrameIndex\n"
            + "".join(f"{i},0,Load,{i}\n" for i in range(counts[source.path])),
            encoding="utf-8",
        )
        return asset

    monkeypatch.setattr(execution, "scan_field_ranges", prescan)
    monkeypatch.setattr(execution, "prepare_numeric_asset", prepare)
    second_done = threading.Event()

    def render(command, config_path, receive, *args, notify_frames=False):
        payload = json.loads(config_path.read_text(encoding="utf-8"))
        output = Path(payload["output_dir"])
        frames = output / "frames" / "PILE_U_MAG"
        frames.mkdir(parents=True)
        count = counts[Path(payload["odb_path"])]
        assert payload["manual_sequence_expression"] == worker_expression(count)
        assert payload["selected_sequence_indices"] == expected(count)
        assert payload["frame_mode"] == ("manual" if mode == "last" else mode)
        if mode == "last":
            assert payload["prefracture_sequence_index"] == -1
        for index in range(count):
            Image.new("RGB", (8, 8), (index, 0, 0)).save(frames / f"{index:04d}_Load_F{index:04d}.png")
            if notify_frames and Path(payload["odb_path"]) == paths[0]:
                receive(f"GIF_READY|{payload['render_request_id']}|PILE_U_MAG|{index + 1}|{count}")
                row = next(r for r in controller.activity.snapshot()["activeMembers"] if r["path"] == str(paths[0]))
                assert row["task"] == "renderWorker"
                assert (row["framesDone"], row["framesTotal"]) == (index + 1, count)
        (output / "contours").mkdir()
        Image.new("RGB", (8, 8)).save(output / "contours/PILE_U_MAG_LAST.png")
        (output / "metadata.json").write_text(json.dumps({
            "group_render_receipt": {"request_id": payload["render_request_id"], "status": "succeeded"},
            "applied_legend_ranges": {"animation": {"PILE_U_MAG": {}}, "static": {"PILE_U_MAG": {}}},
            "unavailable_fields": {},
        }), encoding="utf-8")
        if Path(payload["odb_path"]) == paths[0]:
            assert second_done.wait(5)
        else:
            second_done.set()

    monkeypatch.setattr(execution, "render_group_contours", render)
    monkeypatch.setattr(execution, "write_group_member_manifest", lambda *a, **kw: None)
    controller = MultiProcessController()
    if early:
        # Simulate one complete stream and one missing notification stream.
        # Both pass real PNG/GIF validation in distinct member directories.
        controller.activity = ParallelActivity(2, 2)
        monkeypatch.setattr(image_tasks.os, "process_cpu_count", lambda: 4)
        monkeypatch.setattr(image_tasks.psutil, "virtual_memory", lambda: SimpleNamespace(available=8 << 30))
        monkeypatch.setattr(gif_stream, "_slots", threading.BoundedSemaphore(2))
        real_finalize = execution.finalize_render_output
        rendezvous = threading.Barrier(2, timeout=5)

        def finalize(directory, *args, **kwargs):
            first = directory.name == paths[0].stem
            assert (kwargs["prepared"] is not None) == first
            assert kwargs["worker_cap"] == (1 if first else 3)
            rendezvous.wait()
            assert controller.activity.snapshot()["waitReason"] == "2 个模型正在并行整理图像"
            rendezvous.wait()
            return real_finalize(directory, *args, **kwargs)

        monkeypatch.setattr(execution, "finalize_render_output", finalize)
    messages = []
    outputs = execution._execute_group(plan, group, 0, lambda *a: None, messages.append,
                                       controller, threading.Lock())
    if early:
        controller.activity.finish()
        assert gif_stream._reserved == 0
        assert "finalizeWait" not in controller.activity.snapshot()["stages"][-1]["taskMs"]
    assert all(job.manual_sequence_expression == expression for job in plan.jobs.values())
    summary = "共 7 帧" if mode == "all" else "0、1、2" if mode == "manual" else "6"
    assert any(f"[a-first-alphabetically.odb] 帧选择 {summary}" in message for message in messages)
    warnings = [message for message in messages if "荷载分担 ·" in message]
    assert len(warnings) == 1 and "[z-last-alphabetically.odb]" in warnings[0] and "1/3" in warnings[0]
    assert [Path(output).name for output in outputs] == [path.stem for path in paths]
    for output, count in zip(outputs, (3, 7)):
        verify_render_manifest(Path(output))
        with Image.open(Path(output) / "animations" / "PILE_U_MAG.gif") as gif:
            assert gif.n_frames == count
            total = 0
            for index in range(count):
                gif.seek(index)
                total += gif.info["duration"]
            assert total == 4000
    records = list(tmp_path.rglob("comparison_group_legends.json"))
    assert records
    for record in records:
        data = json.loads(record.read_text(encoding="utf-8"))["g"]
        assert data["members"] == list(data["frame_selection"]) == [str(path) for path in paths]
        for path in paths:
            item = data["frame_selection"][str(path)]
            assert item["selected"] == [{"SequenceIndex": i} for i in expected(counts[path])]
            assert item["mode"] == mode
            assert item["reason"] == ("unknown" if mode == "auto" else mode)


@pytest.mark.parametrize("name", ["case.odb", "case .odb"])
def test_refuse_duplicate_member_destinations_before_writing(tmp_path, name):
    members = (tmp_path / "case.odb", tmp_path / name)
    group = execution.PostprocessGroup("g", "overlap", members)
    with pytest.raises(ValueError, match="输出目录重名"):
        execution._execute_group(None, group, 0, None, None, MultiProcessController(), threading.Lock())
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("cpu,memory,expected", [(3, 8192, 3), (8, 1024, 3), (8, None, 3), (8, 8192, 1)])
def test_image_slot_rechecks_capacity_and_releases_after_error(monkeypatch, cpu, memory, expected):
    def sample():
        if memory is None:
            raise OSError("cannot sample")
        return SimpleNamespace(available=memory << 20)

    monkeypatch.setattr(image_tasks.os, "process_cpu_count", lambda: cpu)
    monkeypatch.setattr(image_tasks.psutil, "virtual_memory", sample)
    activity = ParallelActivity(2, 2)
    primary, extra = threading.Lock(), threading.Lock()
    prepared = gif_stream.PendingAnimations(fields={"test": SimpleNamespace(size=(3840, 2160))})
    with pytest.raises(ValueError, match="bad image"), execution._render_slot(
        primary, extra, prepared, lambda: None, activity.timed
    ) as cap:
        assert cap == expected
        assert extra.locked() == (expected == 1)
        assert primary.locked() == (expected == 3)
        raise ValueError("bad image")
    assert not primary.locked() and not extra.locked()

    def stop():
        raise ProcessCancelled("stopped")

    with pytest.raises(ProcessCancelled), execution._render_slot(primary, extra, prepared, stop, activity.timed):
        pytest.fail("cancelled model was admitted")
    assert not primary.locked() and not extra.locked()
    with extra, execution._render_slot(primary, extra, prepared, lambda: None, activity.timed) as cap:
        assert primary.locked() and cap == 3
    with execution._render_slot(primary, None, prepared, lambda: None, activity.timed) as cap:
        assert primary.locked() and cap == 4


def test_same_named_odbs_have_isolated_parallel_prescan_configs(tmp_path, monkeypatch):
    paths = [tmp_path / folder / "case.odb" for folder in ("model-a", "model-b")]
    for path in paths:
        path.parent.mkdir()
        path.write_bytes(b"odb")
    jobs = {path: execution.PostprocessJob(path=path, start_step="Load", end_step="Load") for path in paths}
    group = execution.PostprocessGroup("g", "comparison", tuple(paths))
    plan = execution.PostprocessPlan(
        jobs=jobs, groups=(group,),
        options=execution.PostprocessOptions(
            abaqus_command="abaqus", root=tmp_path, parallel_workers=2, force_rescan=True,
            full_timehistory_freebody=False, rebar_method="element_cut",
            expected_longitudinal_rebar_count=0, settings={},
        ),
    )
    monkeypatch.setattr(execution, "batch_temp_dir", lambda batch: tmp_path / "scratch" / batch)
    barrier = threading.Barrier(2)
    observations = []

    def inspect_prescan(command, config_path, *args):
        # Both configs have been written before either simulated worker reads one.
        barrier.wait(timeout=5)
        payload = json.loads(config_path.read_text(encoding="utf-8"))
        observations.append((config_path, Path(payload["odb_path"])))
        raise ValueError("stop after observing prescan inputs")

    monkeypatch.setattr(execution, "scan_field_ranges", inspect_prescan)
    with pytest.raises(ValueError, match="stop after observing"):
        execution._execute_group(plan, group, 0, lambda *args: None, None, MultiProcessController(), threading.Lock())
    assert len({config for config, _ in observations}) == 2
    assert {source for _, source in observations} == set(paths)
