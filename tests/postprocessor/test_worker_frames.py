"""Exercise CAE frame policies without importing an Abaqus kernel."""

import json
import runpy
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from modules.postprocessor.abaqus_scripts.extract_job_worker_base import (
    processing_frames,
    section_targets,
)
from modules.postprocessor.abaqus_scripts.selected_values import (
    TIME,
    iter_timed_frames,
    timeline,
)


def test_canonical_clock_reads_boundaries_once_and_keeps_prior_offsets():
    accesses = []

    class Frames:
        def __init__(self, name, times):
            self.name = name
            self.times = times

        def __len__(self):
            return len(self.times)

        def __getitem__(self, index):
            accesses.append((self.name, index))
            return SimpleNamespace(frameValue=self.times[index], incrementNumber=index * 10)

    times = {"prior": [0, 2], "A": [0, 0.25, 1], "empty": [], "B": [3], "C": [0, 0.5], "later": [1]}
    steps = {name: SimpleNamespace(frames=Frames(name, values)) for name, values in times.items()}
    pairs = list(iter_timed_frames(steps, list(steps), 1, 4))
    assert accesses == [("prior", 1), ("A", 0), ("A", 1), ("A", 2), ("B", 0), ("C", 1)]
    rows = [row for row, _ in pairs]
    assert all(tuple(row) == TIME and row["IncrementNumber"] == f.incrementNumber for row, f in pairs)
    assert [row["TotalTime"] for row in rows] == [2, 2.25, 3, 6.5]
    assert [row["SequenceIndex"] for row in rows] == [0, 1, 2, 3]
    lightweight = timeline(SimpleNamespace(steps=steps), {"start_step": "A", "end_step": "C"})
    assert lightweight == [dict(row, ranges={}) for row in rows]


def test_sparse_selection_retains_physical_order_and_canonical_section_ids():
    rows = [{"SequenceIndex": i} for i in range(10)]
    selected = processing_frames(rows, [8, "5", 1, 5])
    assert selected == [rows[1], rows[5], rows[8]]
    assert processing_frames(rows, None) == rows
    assert section_targets(selected, "all", False, 5) == [("LAST", rows[8]), ("PRE_FRACTURE", rows[5])]
    for index in (-1, 2, 8):
        assert section_targets(selected, "all", False, index) == [("LAST", rows[8])]
    for mode, flag in (("manual", False), ("auto", False), ("all", True)):
        assert section_targets(selected, mode, flag, 5) == [
            ("SEQ0001", rows[1]), ("SEQ0005", rows[5]), ("SEQ0008", rows[8])
        ]
    with pytest.raises(RuntimeError, match="no timeline"):
        processing_frames(rows, [])
    with pytest.raises(ValueError, match="unknown"):
        processing_frames(rows, [1, 10])


@pytest.mark.parametrize("kind", ["worker", "frame_compatibility", "compatibility", "pipeline", "visualization"])
def test_cae_entry_runs_unmodified_adjacent_script_and_restores_argv(tmp_path, monkeypatch, kind):
    root = Path(__file__).parents[2] / "modules/postprocessor/abaqus_scripts"
    script = tmp_path / f"extract_job_{kind}.py"
    for target in (script, tmp_path / "extract_job_worker_base.py"):
        shutil.copyfile(root / target.name, target)
        source = target.read_text(encoding="utf-8")
        assert "source.replace" not in source and "exec(compile(" not in source
    config = tmp_path / "two words.json"
    worker = tmp_path / "extract_job.py"
    worker.write_text(
        "import sys\n"
        f"assert worker_entry == {script.name!r}\n"
        f"assert sys.argv == {[str(worker), str(config)]!r}\n"
        "raise ValueError('worker failure')\n",
        encoding="utf-8",
    )
    argv = ["cae", "-noGUI", str(script), "--", str(config)]
    monkeypatch.setattr(sys, "argv", argv)
    monkeypatch.delitem(sys.modules, "extract_job_worker_base", raising=False)
    original_path = sys.path.copy()
    try:
        with pytest.raises(ValueError, match="worker failure"):
            runpy.run_path(str(script))
        assert sys.argv is argv and sys.path == original_path
        monkeypatch.setattr(sys, "argv", [str(script)])
        with pytest.raises(RuntimeError, match="Missing extraction job"):
            runpy.run_path(str(script))
    finally:
        sys.modules.pop("extract_job_worker_base", None)


@pytest.mark.parametrize("stage", ["before_config", "no_id", "write_error", "previous_success"])
def test_group_renderer_preserves_original_error_and_request_identity(monkeypatch, tmp_path, stage):
    script = tmp_path / "render_group_contours.py"
    shutil.copyfile(Path(__file__).parents[2] / "modules/postprocessor/abaqus_scripts" / script.name, script)
    receipt = tmp_path / "metadata.json"
    old = {"group_render_receipt": {"request_id": "old", "status": "succeeded"}}
    receipt.write_text(json.dumps(old), encoding="utf-8")
    cfg = {"output_dir": str(tmp_path / "missing" if stage == "write_error" else tmp_path)}
    if stage != "no_id":
        cfg["render_request_id"] = "current"
    prefix = "" if stage == "before_config" else f"config = {cfg!r}\n"
    (tmp_path / "render_group_contours_core.py").write_text(
        prefix + "raise RuntimeError('frame lost')\n", encoding="utf-8"
    )
    monkeypatch.setattr(sys, "argv", [str(script), "--", "job.json"])
    with pytest.raises(RuntimeError, match="frame lost"):
        runpy.run_path(str(script))
    expected = {"request_id": "current", "status": "failed", "error": "frame lost"}
    assert json.loads(receipt.read_bytes()) == (
        {"group_render_receipt": expected} if stage == "previous_success" else old
    )


def test_workers_never_rewrite_source_at_runtime():
    scripts = Path(__file__).parents[2] / "modules/postprocessor/abaqus_scripts"
    for path in scripts.glob("*.py"):
        source = path.read_text(encoding="utf-8")
        assert "exec(compile(" not in source and "source = source.replace(" not in source, path.name
