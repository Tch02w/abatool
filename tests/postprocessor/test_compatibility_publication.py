import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event

import pytest

from modules.postprocessor import runner
from modules.postprocessor.compatibility_results import CompatibilityResultError
from modules.postprocessor.process_runner import ProcessCancelled, ProcessController


REPORT = "odb_compatibility_check_report.json"


def worker_files(arguments):
    request = Path(arguments[arguments.index("--request") + 1])
    output = Path(arguments[arguments.index("--output") + 1])
    return json.loads(request.read_bytes())["paths"], output


def successful_worker(arguments, cwd, log, controller):
    paths, output = worker_files(arguments)
    rows = [{"path": path, "status": "valid", "step_count": 2} for path in reversed(paths)]
    runner.save_json(output, {"results": rows})


@pytest.mark.parametrize("failure,expected", [
    ("partial_json", ValueError), ("missing_row", CompatibilityResultError),
    ("duplicate", CompatibilityResultError), ("foreign", CompatibilityResultError),
    ("invalid_status", CompatibilityResultError), ("worker_crash", RuntimeError),
    ("cancelled", ProcessCancelled),
])
def test_unsuccessful_batch_preserves_last_report(tmp_path, monkeypatch, failure, expected):
    cache = tmp_path / "cache"
    sources = [tmp_path / "模型.odb", tmp_path / "second.odb"]
    for path in sources:
        path.write_bytes(path.name.encode())
    monkeypatch.setattr(runner, "run_process", successful_worker)
    runner.check_odb_compatibility("abaqus", sources[:1], cache)
    last_report = (cache / REPORT).read_bytes()
    controller = ProcessController()

    def interrupted(arguments, cwd, log, controller):
        paths, output = worker_files(arguments)
        assert output.parent != cache and output.parent.parent == cache
        assert (cache / REPORT).read_bytes() == last_report
        row = {"path": paths[0], "status": "valid"}
        rows = [row]
        if failure == "partial_json":
            output.write_text('{"results": [', encoding="utf8")
            return
        if failure == "duplicate":
            rows.append(row)
        elif failure == "foreign":
            rows.append(dict(row, path=str(tmp_path / "elsewhere.odb")))
        elif failure == "invalid_status":
            rows.append(dict(row, path=paths[1], status="unknown"))
        elif failure == "cancelled":
            rows.append(dict(row, path=paths[1]))
        runner.save_json(output, {"results": rows})
        if failure == "worker_crash":
            raise RuntimeError("worker stopped")
        if failure == "cancelled":
            controller.cancel()

    monkeypatch.setattr(runner, "run_process", interrupted)
    with pytest.raises(expected):
        runner.check_odb_compatibility("abaqus", sources, cache, controller=controller, force_rescan=True)
    assert (cache / REPORT).read_bytes() == last_report
    assert not list(cache.glob(".odb-check-*"))
    assert all(path.read_bytes() == path.name.encode() for path in sources)
    monkeypatch.setattr(runner, "run_process", successful_worker)
    recovered = runner.check_odb_compatibility("abaqus", sources[::-1], cache)
    assert (recovered["cache_hits"], recovered["cache_misses"]) == (1, 1)
    assert [row["path"] for row in recovered["results"]] == [str(path) for path in reversed(sources)]
    assert json.loads((cache / REPORT).read_bytes()) == recovered


def test_two_checks_publish_only_their_own_complete_selection(tmp_path, monkeypatch):
    cache = tmp_path / "cache"
    a, b, common = [tmp_path / name for name in ("a.odb", "b.odb", "common.odb")]
    for path in (a, b, common):
        path.write_bytes(path.name.encode())
    waiting = Event()
    finish = Event()
    private_directories = set()

    def overlapping(arguments, cwd, log, controller):
        paths, output = worker_files(arguments)
        private_directories.add(output.parent)
        if str(a) in paths:
            output.write_text('{"results":[', encoding="utf8")
            waiting.set()
            assert finish.wait(10)
        successful_worker(arguments, cwd, log, controller)

    monkeypatch.setattr(runner, "run_process", overlapping)
    with ThreadPoolExecutor(1) as pool:
        first = pool.submit(runner.check_odb_compatibility, "abaqus", [common, a], cache, force_rescan=True)
        try:
            assert waiting.wait(10)
            assert not (cache / REPORT).exists()
            second = runner.check_odb_compatibility("abaqus", [b, common], cache, force_rescan=True)
            assert [row["path"] for row in second["results"]] == [str(b), str(common)]
            assert json.loads((cache / REPORT).read_bytes()) == second
        finally:
            finish.set()
        completed = first.result(timeout=10)
    assert [row["path"] for row in completed["results"]] == [str(common), str(a)]
    assert len(private_directories) == 2
    assert json.loads((cache / REPORT).read_bytes()) == completed
    assert not list(cache.glob(".odb-check-*"))


def test_replaced_source_does_not_publish_or_cache_stale_verdict(tmp_path, monkeypatch):
    source = tmp_path / "changing.odb"
    cache = tmp_path / "cache"
    source.write_bytes(b"old test input")

    def changed(arguments, cwd, log, controller):
        successful_worker(arguments, cwd, log, controller)
        source.write_bytes(b"replacement test input")

    monkeypatch.setattr(runner, "run_process", changed)
    result = runner.check_odb_compatibility("abaqus", [source], cache)
    assert result["results"][0]["status"] == "invalid"
    assert "变化" in result["results"][0]["message"]
    assert "source_stamp" not in result["results"][0]
    assert not list(cache.rglob("payload.json"))
    monkeypatch.setattr(runner, "run_process", successful_worker)
    second = runner.check_odb_compatibility("abaqus", [source], cache)
    assert second["cache_hits"] == 0
    assert second["results"][0]["status"] == "valid"


def test_compatibility_stamps_are_rebound_to_the_current_source_on_cache_hits(tmp_path, monkeypatch):
    from modules.control_plane.compatibility import CompatibilityOperationManager
    from modules.control_plane.discovery import _to_dto

    first, second = tmp_path / "one.odb", tmp_path / "two.odb"
    for path in (first, second):
        path.write_bytes(b"same bytes")
    monkeypatch.setattr(runner, "run_process", successful_worker)
    stamps = []
    for path in (first, second):
        payload = runner.check_odb_compatibility("abaqus", [path], tmp_path / "cache")
        assert payload["cache_hits"] == int(path == second)
        row, = CompatibilityOperationManager._normalize_results((path,), payload)
        assert row["sourceStamp"] == _to_dto(path, tmp_path).source_stamp
        stamps.append(row["sourceStamp"])
    assert stamps[0] and stamps[0] != stamps[1]
