import json
import threading
from pathlib import Path

import pytest
from PIL import Image

from modules.postprocessor import postprocess_execution as execution
from modules.postprocessor.runner_parallel import MultiProcessController


def test_group_results_preserve_requested_order_after_parallel_completion(tmp_path, monkeypatch):
    paths = [tmp_path / name for name in ("z-last-alphabetically.odb", "a-first-alphabetically.odb")]
    counts = dict(zip(paths, (3, 7), strict=True))
    for path in paths:
        path.write_bytes(path.name.encode())
    group = execution.PostprocessGroup("g", "comparison", tuple(paths))
    plan = execution.PostprocessPlan(
        jobs={path: execution.PostprocessJob(path=path, start_step="Load", end_step="Load",
                                            pile_display_set="PILE", reinforcement_mode="none") for path in paths},
        groups=(group,), options=execution.PostprocessOptions(
            "abaqus", tmp_path, 2, True, False, "element_cut", 0,
            {"animation_duration_seconds": 4, "export_transparent_background_png": False}), batch_id="ordered",
    )
    monkeypatch.setattr(execution, "batch_temp_dir", lambda batch: tmp_path / "scratch" / batch)
    def prescan(command, config_path, *args):
        path = Path(json.loads(config_path.read_text(encoding="utf-8"))["odb_path"])
        return {"frame_catalog": [
            {"SequenceIndex": i, "ranges": {"PILE_U_MAG": {"min": 0, "max": 1}}}
            for i in range(counts[path])
        ]}

    def prepare(source, **kwargs):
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

    def render(command, config_path, *args, notify_frames=False):
        payload = json.loads(config_path.read_text(encoding="utf-8"))
        output = Path(payload["output_dir"])
        frames = output / "frames" / "PILE_U_MAG"
        frames.mkdir(parents=True)
        count = counts[Path(payload["odb_path"])]
        for index in range(count):
            Image.new("RGB", (8, 8), (index, 0, 0)).save(frames / f"{index:04d}_Load_F{index:04d}.png")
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
    messages = []
    outputs = execution._execute_group(plan, group, 0, lambda *a: None, messages.append,
                                       MultiProcessController(), threading.Lock())
    assert any("[a-first-alphabetically.odb] 帧选择 6" in message for message in messages)
    warnings = [message for message in messages if "荷载分担 ·" in message]
    assert len(warnings) == 1 and "[z-last-alphabetically.odb]" in warnings[0] and "1/3" in warnings[0]
    assert [Path(output).name for output in outputs] == [path.stem for path in paths]
    for output, count in zip(outputs, (3, 7)):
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
            assert item["selected"] == [{"SequenceIndex": counts[path] - 1}]
            assert item["reason"] == "unknown"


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
