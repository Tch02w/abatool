"""The same canonical source must survive lookup, worker reads and cache publication."""

import json
import os
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier, Event
from types import SimpleNamespace

import pytest

from modules.common import json_io
from modules.postprocessor import cache, config, runner
from modules.postprocessor.parallel_activity import ParallelActivity
from modules.postprocessor.scan_timing import scan_detail, scan_io_summary
from modules.postprocessor.source_identity import capture_odb_identity


def _scan(source, *, version="A", **kwargs):
    return runner.scan_folder(
        "unused", source.parent, source.parent / "cache", selected_paths=[source],
        abaqus_version=version, **kwargs,
    )


def _worker_paths(arguments):
    selection = Path(arguments[arguments.index("--selection") + 1])
    return (Path(json.loads(selection.read_bytes())["paths"][0]),
            Path(arguments[arguments.index("--output") + 1]))


def _reply(arguments, *_):
    source, report = _worker_paths(arguments)
    runner.save_json(report, {"odbs": [{"path": str(source), "marker": source.read_text()}]})


def test_discovery_and_scan_share_identity_even_when_replaced_copy_matches_display(tmp_path, monkeypatch):
    from modules.control_plane.discovery import _to_dto
    from modules.postprocessor.postprocess_execution import suggested_job_from_scan
    from modules.postprocessor.source_identity import discovery_stamp

    source = tmp_path / "one.odb"
    source.write_bytes(b"fixture")
    monkeypatch.setattr(runner, "run_process", _reply)

    def check():
        listing = _to_dto(source, tmp_path).as_payload()
        events = []
        result = _scan(source, scan_event=lambda *_args: events.append(_args[-1]))
        row = result["odbs"][0]
        assert listing["sourceStamp"] == events[-1]["source_stamp"] == row["source_stamp"]
        assert suggested_job_from_scan(row, {})["sourceStamp"] == listing["sourceStamp"]
        return listing

    assert discovery_stamp(1, 0, 1, 1) == ""
    assert discovery_stamp(1, 7, 1, 9) != discovery_stamp(1, 7, 1, 10)
    old = check()
    assert old["sourceStamp"] and check() == old
    replacement = tmp_path / "new"
    shutil.copy2(source, replacement)
    replacement.replace(source)
    current = check()
    assert old["modifiedAt"] == current["modifiedAt"] and old["sizeBytes"] == current["sizeBytes"]
    assert old["sourceStamp"] != current["sourceStamp"]


def test_private_scan_requests_do_not_force_a_disk_sync(tmp_path, monkeypatch):
    source = tmp_path / "模型甲.odb"
    source.write_bytes(b"original")
    syncs, starts = [], []
    sync = os.fsync

    def record(fd):
        syncs.append(fd)
        sync(fd)

    def worker(args, *_):
        selected, report = _worker_paths(args)
        assert selected == source
        starts.append(len(syncs))
        report.write_text(json.dumps({"odbs": [{"path": str(source)}]}), encoding="utf-8")

    monkeypatch.setattr(os, "fsync", record)
    monkeypatch.setattr(runner, "run_process", worker)
    assert _scan(source)["cache_hits"] == 0
    # The two persistent cache files and the final scan report remain durable.
    assert starts == [0] and len(syncs) == 3
    assert _scan(source, force_rescan=True)["cache_hits"] == 0
    # The worker ran again. The durable report is byte-identical.
    assert starts == [0, 3] and len(syncs) == 3
    assert _scan(source)["cache_hits"] == 1
    assert starts == [0, 3] and len(syncs) == 4  # cache_hits changed
    assert _scan(source)["cache_hits"] == 1
    assert starts == [0, 3] and len(syncs) == 4


def test_large_scan_report_requires_exact_bytes_and_final_source_check(tmp_path, monkeypatch):
    source = tmp_path / "模型甲.odb"
    source.write_text("模型" * 40000)
    monkeypatch.setattr(runner, "run_process", _reply)
    _scan(source)
    report = tmp_path / "cache" / "scan_report.json"
    cached = _scan(source)
    data = report.read_bytes()
    for changed in (data[:-2], data + b" ", data.replace(b'"cache_hits": 1', b'"cache_hits": 2')):
        assert changed != data
        report.write_bytes(changed)
        assert _scan(source) == cached
        assert report.read_bytes() == data
    matches = runner._same_scan_report

    def replace_source(*args):
        assert matches(*args)
        source.write_text("changed")
        return True

    monkeypatch.setattr(runner, "_same_scan_report", replace_source)
    with pytest.raises(RuntimeError, match="模型甲"):
        _scan(source)
    assert report.read_bytes() == data


def test_cancel_waiting_for_report_lock_does_not_publish(tmp_path, monkeypatch):
    source = tmp_path / "case.odb"
    source.write_bytes(b"original")
    monkeypatch.setattr(runner, "run_process", _reply)
    _scan(source)
    report = tmp_path / "cache" / "scan_report.json"
    original = report.read_bytes()
    controller = runner.MultiProcessController()
    controller.activity = ParallelActivity(1, 1)
    waiting = Event()
    lock = runner.json_file_lock

    def observe(delay):
        if controller.activity.snapshot()["stages"][-1]["activeTasks"].get("fileLockWait"):
            waiting.set()
            assert cancelled.wait(10)

    cancelled = Event()
    monkeypatch.setattr(json_io, "time", SimpleNamespace(sleep=observe))
    with ThreadPoolExecutor(1) as pool, lock(report):
        job = pool.submit(_scan, source, controller=controller)
        try:
            assert waiting.wait(10)
            stage, = controller.activity.snapshot()["stages"]
            assert scan_detail(stage) == "正在等待结构报告文件锁"
        finally:
            controller.cancel()
            cancelled.set()
        assert job.result(timeout=3)["cancelled"]
    stage, = controller.activity.snapshot()["stages"]
    assert not stage["activeTasks"] and "文件锁等待" in scan_io_summary(stage)
    assert report.read_bytes() == original
    assert not list(tmp_path.rglob(".odb-scan-*"))


def test_scan_sync_detail_tracks_only_real_flushes_and_resets_on_error(tmp_path, monkeypatch):
    source = tmp_path / "sample.odb"
    source.write_bytes(b"original")
    controller = runner.MultiProcessController()
    controller.activity = ParallelActivity(1, 1)
    events = []
    sync = os.fsync

    def observe(fd):
        stage, = controller.activity.snapshot()["stages"]
        if "fileSync" in stage["activeTasks"]:
            events.append(scan_detail(stage))
            if len(events) == 3:
                raise OSError("report write failed")
        sync(fd)

    monkeypatch.setattr(os, "fsync", observe)
    monkeypatch.setattr(runner, "run_process", _reply)
    with pytest.raises(OSError, match="report write failed"):
        _scan(source, controller=controller)
    # The simulated worker writes JSON too. Only the two cache files and the
    # final report belong to the host's measured writes.
    assert events == ["正在将结构缓存写入磁盘"] * 2 + ["正在将结构报告写入磁盘"]
    stage, = controller.activity.snapshot()["stages"]
    assert not stage["activeTasks"] and "fileLockWait" not in stage["taskMs"]
    assert not (tmp_path / "cache/scan_report.json").exists()
    runner.save_json(tmp_path / "outside.json", {})
    assert len(events) == 3


@pytest.mark.parametrize("when", ["worker", "cache", "report"])
def test_unchanged_size_and_timestamp_do_not_hide_sample_changes(tmp_path, monkeypatch, when):
    source = tmp_path / "sample.odb"
    source.write_bytes(b"original")
    monkeypatch.setattr(runner, "run_process", _reply)
    _scan(source)
    report = tmp_path / "cache/scan_report.json"
    original = report.read_bytes()

    def overwrite():
        state = source.stat()
        source.write_bytes(b"modified")
        os.utime(source, ns=(state.st_atime_ns, state.st_mtime_ns))

    def worker(*args):
        _reply(*args)
        if when == "worker":
            overwrite()

    save = cache.save_json

    def save_cache(path, payload):
        save(path, payload)
        if when == "cache" and path.name == "cache_metadata.json":
            overwrite()

    def log(line):
        if when == "report" and line.startswith("SCAN_DONE|"):
            overwrite()

    monkeypatch.setattr(runner, "run_process", worker)
    monkeypatch.setattr(cache, "save_json", save_cache)
    controller = runner.MultiProcessController()
    controller.activity = ParallelActivity(1, 1)
    with pytest.raises(runner.OdbSourceChangedError, match="sample.odb"):
        _scan(source, controller=controller, log=log, force_rescan=True, version="B")
    stage, = controller.activity.snapshot()["stages"]
    assert "sourceRecheck" in stage["taskMs"] and not stage["activeTasks"]
    assert report.read_bytes() == original


@pytest.mark.parametrize("phase", ["lookup", "compare", "publish"])
def test_cancel_while_waiting_for_individual_cache(tmp_path, monkeypatch, phase):
    source = tmp_path / "case.odb"
    source.write_bytes(b"original")
    monkeypatch.setattr(runner, "run_process", _reply)
    _scan(source)
    meta, = tmp_path.rglob("cache_metadata.json")
    before = {p: p.read_bytes() for p in tmp_path.rglob("*.json")}
    controller = runner.MultiProcessController()
    lock, waiting = cache.json_file_lock, Event()
    calls = []

    def observe(path, **kwargs):
        calls.append(path)
        # Let the unchanged check run before blocking the actual replacement.
        if phase == "publish" and len(calls) == 1:
            return lock(path, **kwargs)
        waiting.set()
        return lock(path, **kwargs)

    monkeypatch.setattr(cache, "json_file_lock", observe)
    with ThreadPoolExecutor(1) as pool:
        if phase == "publish":
            # Acquire the external lock after private metadata has been written.
            staged, resume = Event(), Event()
            save = cache.save_json

            def pause(path, value):
                save(path, value)
                if path.name == meta.name:
                    staged.set()
                    assert resume.wait(10)

            monkeypatch.setattr(cache, "save_json", pause)
            job = pool.submit(_scan, source, controller=controller, version="B", force_rescan=True)
            assert staged.wait(10)
        with lock(meta):
            if phase == "publish":
                resume.set()
            else:
                job = pool.submit(_scan, source, controller=controller, force_rescan=phase == "compare")
            assert waiting.wait(10)
            controller.cancel()
            if phase == "lookup":
                with pytest.raises(runner.ProcessCancelled):
                    job.result(timeout=3)
            else:
                assert job.result(timeout=3)["cancelled"]
    assert {p: p.read_bytes() for p in tmp_path.rglob("*.json")} == before
    assert not list(tmp_path.rglob(".new-*"))


def test_worker_request_failure_keeps_previous_input_and_never_launches(tmp_path, monkeypatch):
    target = tmp_path / "work" / "job_config.json"
    config.write_worker_request(target, {"label": "初值"})
    with pytest.raises(TypeError):
        config.write_worker_request(target, {"new": object()})
    assert json.loads(target.read_bytes()) == {"label": "初值"}
    assert list(target.parent.iterdir()) == [target]
    config.write_worker_request(target, {"label": "新值"})
    assert json.loads(target.read_bytes()) == {"label": "新值"}

    source = tmp_path / "case.odb"
    source.write_bytes(b"original")
    replace = Path.replace

    def denied(path, destination):
        if destination.name == "scan_selection.json":
            raise PermissionError("blocked input")
        return replace(path, destination)

    monkeypatch.setattr(Path, "replace", denied)
    monkeypatch.setattr(runner, "run_process", lambda *_: pytest.fail("input was not ready"))
    with pytest.raises(PermissionError, match="blocked input"):
        _scan(source)
    assert not list(tmp_path.rglob(".request-*"))
    assert not (tmp_path / "cache" / "scan_report.json").exists()


@pytest.mark.parametrize("kind", ["initial", "prescan"])
def test_identical_scan_cache_still_checks_source_and_both_files(tmp_path, monkeypatch, kind):
    source = tmp_path / "case.odb"
    source.write_bytes(b"original")
    pin = capture_odb_identity(source)
    args = (tmp_path / "cache", kind, source, pin.fingerprint)
    sample = {"name": "加载点", "values": [0, 1.5]}
    writes = []
    original = cache.save_json

    def record(path, data):
        writes.append(path.name)
        original(path, data)

    monkeypatch.setattr(cache, "save_json", record)

    def save(payload=sample, version="A"):
        return cache.save_json_cache(*args, version, payload, source_identity=pin)

    entry = save()
    assert save() == entry and len(writes) == 2
    data, meta = entry / "payload.json", entry / "cache_metadata.json"
    first = data.read_bytes(), meta.read_bytes()
    # Valid JSON with stale bytes must not be accepted on metadata alone.
    data.write_bytes(first[0].replace(b"1.5", b"1.6"))
    save()
    assert (data.read_bytes(), meta.read_bytes()) == first and len(writes) == 4
    meta.write_bytes(b"{")
    save()
    assert (data.read_bytes(), meta.read_bytes()) == first and len(writes) == 6
    save(version="B")
    assert len(writes) == 8 and json.loads(meta.read_bytes())["abaqus_version"] == "B"
    save({"values": [1.5, 0]}, version="B")
    assert len(writes) == 10 and json.loads(data.read_bytes())["values"] == [1.5, 0]
    source.write_bytes(b"changed")
    with pytest.raises(RuntimeError, match="case.odb"):
        save({"values": [1.5, 0]}, version="B")
    assert len(writes) == 10


def test_parameter_scan_isolated_with_full_fallback_and_source_recheck(tmp_path, monkeypatch):
    source = tmp_path / "one.odb"
    source.write_bytes(b"original")
    modes = []

    def worker(args, *_):
        path, out = _worker_paths(args)
        quick = "--parameters-only" in args
        modes.append(quick)
        catalog = {"scope": "parameters"} if quick else {"sections": []}
        runner.save_json(out, {"odbs": [{"path": str(path), "structure_catalog": catalog}]})

    monkeypatch.setattr(runner, "run_process", worker)
    report = tmp_path / "cache/scan_report.json"
    assert _scan(source, parameters_only=True)["cache_hits"] == 0
    assert not report.exists()
    assert _scan(source, parameters_only=True)["cache_hits"] == 1
    assert _scan(source)["cache_hits"] == 0
    full = report.read_bytes()
    assert _scan(source, parameters_only=True)["odbs"][0]["structure_catalog"] == {"sections": []}
    assert _scan(source, parameters_only=True, force_rescan=True)["cache_hits"] == 0
    assert report.read_bytes() == full
    assert _scan(source)["cache_hits"] == 1
    source.write_bytes(b"changed")
    assert _scan(source, parameters_only=True)["cache_hits"] == 0
    assert modes == [True, False, True, True]


def _count_result(count):
    return {
        "steps": ["Load"],
        "step_details": [{"name": "Load", "frame_count": count}],
        "structure_catalog": {
            "scope": "parameters", "frameAvailability": "counts_only", "schemaVersion": 1,
            "steps": [{"name": "Load", "frameCount": count}],
        },
    }


@pytest.mark.parametrize("invalid", [False, -1, None, 1.5, "1", 2**31])
def test_invalid_count_cannot_be_accepted_as_frames(invalid):
    assert not runner._matches_structure_report(_count_result(invalid), "counts")


def test_count_cache_does_not_replace_timed_or_full_catalog(tmp_path, monkeypatch):
    path = tmp_path / "one.odb"
    path.write_bytes(b"test")
    calls = []

    def worker(args, *_):
        _, out = _worker_paths(args)
        if "--frame-counts" in args:
            assert "--parameters-only" in args
            report = _count_result(3)
        elif "--parameters-only" in args:
            report = {"structure_catalog": {"scope": "parameters"}}
        else:
            report = {"structure_catalog": {"sections": []}}
        calls.append(report)
        runner.save_json(out, {"odbs": [dict(report, path=str(path))]})

    monkeypatch.setattr(runner, "run_process", worker)
    options = {"counts_only": True, "parameters_only": True}
    assert _scan(path, **options)["cache_hits"] == 0
    assert _scan(path, **options)["cache_hits"] == 1
    assert _scan(path, parameters_only=True)["cache_hits"] == 0
    timed = (tmp_path / "cache/parameters_report.json").read_bytes()
    assert _scan(path, **options)["odbs"][0]["structure_catalog"] == {"scope": "parameters"}
    assert _scan(path, force_rescan=True, **options)["cache_hits"] == 0
    assert (tmp_path / "cache/parameters_report.json").read_bytes() == timed
    assert _scan(path)["cache_hits"] == 0
    assert _scan(path, **options)["odbs"][0]["structure_catalog"] == {"sections": []}
    assert len(calls) == 4


def test_count_report_rejects_timeline_mismatch_and_changed_sources(tmp_path, monkeypatch):
    source = tmp_path / "a.odb"
    source.write_bytes(b"original")
    entry = _count_result(2)
    entry["step_details"][0]["frame_count"] = 3
    assert not runner._matches_structure_report(entry, "counts")
    assert not runner._matches_structure_report(_count_result(2), "parameters")

    def changed(args, *_):
        _, out = _worker_paths(args)
        runner.save_json(out, {"odbs": [dict(_count_result(2), path=str(source))]})
        source.write_bytes(b"changed")

    monkeypatch.setattr(runner, "run_process", changed)
    with pytest.raises(RuntimeError, match="a.odb"):
        _scan(source, parameters_only=True, counts_only=True)
    assert not list((tmp_path / "cache").rglob("payload.json"))
    assert not (tmp_path / "cache/parameter_counts_report.json").exists()


@pytest.mark.parametrize("quick", [True, False])
def test_reject_mismatched_scan_scope(tmp_path, monkeypatch, quick):
    path = tmp_path / "bad.odb"
    path.write_bytes(b"bad")

    def worker(args, *_):
        _, out = _worker_paths(args)
        catalog = {} if quick else {"scope": "parameters"}
        runner.save_json(out, {"odbs": [{"path": str(path), "structure_catalog": catalog}]})

    monkeypatch.setattr(runner, "run_process", worker)
    with pytest.raises(RuntimeError, match="读取范围"):
        _scan(path, parameters_only=quick)
    assert not list((tmp_path / "cache").rglob("payload.json"))


@pytest.mark.parametrize("change", ["rewrite", "replace_same_stat", "delete", "other_path"])
def test_changed_source_cannot_poison_initial_cache(tmp_path, monkeypatch, change):
    source = tmp_path / "case.odb"
    source.write_bytes(b"original")
    previous = tmp_path / "cache" / "scan_report.json"
    runner.save_json(previous, {"previous": True})

    def changed(arguments, *_):
        _, report = _worker_paths(arguments)
        if change == "delete":
            _reply(arguments)
            source.unlink()
        elif change == "other_path":
            runner.save_json(report, {"odbs": [{"path": str(tmp_path / "foreign.odb")}]})
        else:
            if change == "rewrite":
                source.write_bytes(b"replacement")
            else:
                replacement = tmp_path / "replaced.odb"
                replacement.write_bytes(source.read_bytes())
                stat = source.stat()
                os.utime(replacement, ns=(stat.st_atime_ns, stat.st_mtime_ns))
                replacement.replace(source)
            _reply(arguments)

    monkeypatch.setattr(runner, "run_process", changed)
    with pytest.raises(RuntimeError, match="case.odb"):
        _scan(source)
    assert json.loads(previous.read_bytes()) == {"previous": True}
    source.write_bytes(b"original")
    monkeypatch.setattr(runner, "run_process", _reply)
    result = _scan(source)
    assert result["cache_hits"] == 0
    assert result["odbs"][0]["marker"] == "original"


@pytest.mark.parametrize("event", ["SCAN_START", "CACHE_HIT", "SCAN_DONE"])
def test_change_during_lookup_or_scan_does_not_publish_report(tmp_path, monkeypatch, event):
    source = tmp_path / "case.odb"
    source.write_bytes(b"original")
    monkeypatch.setattr(runner, "run_process", _reply)
    if event == "CACHE_HIT":
        _scan(source)
    report = tmp_path / "cache" / "scan_report.json"
    runner.save_json(report, {"last": True})

    def on_log(line):
        if line.startswith(event):
            source.write_bytes(b"modified")

    with pytest.raises(RuntimeError, match="case.odb"):
        _scan(source, log=on_log)
    assert json.loads(report.read_bytes()) == {"last": True}


def test_changed_member_does_not_invalidate_independent_scan(tmp_path, monkeypatch):
    good = tmp_path / "good.odb"
    bad = tmp_path / "bad.odb"
    good.write_bytes(b"valid")
    bad.write_bytes(b"old")

    def changed(arguments, *_):
        source, _ = _worker_paths(arguments)
        if source == bad:
            bad.write_bytes(b"replacement")
        _reply(arguments)

    monkeypatch.setattr(runner, "run_process", changed)
    with pytest.raises(RuntimeError, match="bad.odb"):
        runner.scan_folder("unused", tmp_path, tmp_path / "cache", selected_paths=[good, bad],
                           abaqus_version="A")
    assert _scan(good)["cache_hits"] == 1


def test_same_path_rewritten_outside_sample_misses_cache(tmp_path, monkeypatch):
    source = tmp_path / "case.odb"
    source.write_bytes(b"A" * (1024 * 1024))

    def sample(arguments, *_):
        path, report = _worker_paths(arguments)
        runner.save_json(report, {"odbs": [{"path": str(path), "marker": path.read_text()[200_000]}]})

    monkeypatch.setattr(runner, "run_process", sample)
    before = _scan(source)["odbs"][0]
    with source.open("r+b") as stream:
        stream.seek(200_000)
        stream.write(b"B")
    changed_mtime = before["mtime_ns"] + 2_000_000_000
    os.utime(source, ns=(changed_mtime, changed_mtime))
    assert cache.quick_odb_fingerprint(source) == before["content_fingerprint"]
    after = _scan(source)
    assert after["cache_hits"] == 0
    assert after["odbs"][0]["marker"] == "B"


def test_replacement_is_not_a_rename_even_if_hash_and_mtime_match(tmp_path, monkeypatch):
    source = tmp_path / "case.odb"
    source.write_bytes(b"original")
    monkeypatch.setattr(runner, "run_process", _reply)
    _scan(source)
    duplicate = tmp_path / "copy.odb"
    shutil.copy2(source, duplicate)
    assert _scan(duplicate)["cache_hits"] == 1
    duplicate.replace(source)
    assert _scan(source)["cache_hits"] == 0


def test_same_samples_different_sources_survive_alternating_scans(tmp_path, monkeypatch):
    left, right = tmp_path / "原模型.odb", tmp_path / "副本.odb"
    left.write_bytes(b"A" * (1024 * 1024))
    shutil.copyfile(left, right)
    with right.open("r+b") as stream:
        stream.seek(200_000)  # Different content outside all three fingerprint samples.
        stream.write(b"B")
    stamp = left.stat().st_mtime_ns + 2_000_000_000
    os.utime(right, ns=(stamp, stamp))
    assert cache.quick_odb_fingerprint(left) == cache.quick_odb_fingerprint(right)
    calls = []

    def worker(args, *_):
        path, report = _worker_paths(args)
        calls.append(path)
        runner.save_json(report, {"odbs": [{"path": str(path), "marker": path.read_text()[200_000]}]})

    monkeypatch.setattr(runner, "run_process", worker)
    for cycle in range(3):
        for path, marker in ((left, "A"), (right, "B")):
            result = _scan(path)
            assert result["cache_hits"] == int(cycle > 0)
            assert result["odbs"][0]["marker"] == marker
            assert result["odbs"][0]["path"] == str(path)
    assert calls == [left, right]
    # Replacement now has the legacy owner's timestamp. Do not fall back to it.
    new = tmp_path / "替换.odb"
    shutil.copy2(left, new)
    new.replace(right)
    assert _scan(right)["cache_hits"] == 0
    assert _scan(left)["cache_hits"] == _scan(right)["cache_hits"] == 1
    assert calls == [left, right, right]


@pytest.mark.parametrize("kind", ["initial", "prescan"])
def test_first_publications_share_lock_but_not_payloads(tmp_path, monkeypatch, kind):
    root = tmp_path / "cache"
    sources = []
    for name in ("first", "second", "third"):
        path = tmp_path / (name + ".odb")
        path.write_bytes(b"same")
        sources.append(capture_odb_identity(path))
    fp = sources[0].fingerprint
    snapshot = {"version": 1}
    key = cache.stable_config_hash(snapshot)
    ready = Barrier(len(sources))
    save = cache.save_json

    def stage(path, content):
        save(path, content)
        if path.name == "cache_metadata.json":
            ready.wait(timeout=10)

    def publish(source):
        return cache.save_json_cache(
            root, kind, source.path, fp, "2025", {"owner": source.path.stem},
            config_hash=key, config_snapshot=snapshot, source_identity=source,
        )

    def read(source):
        return cache.load_json_cache(
            root, kind, fp, "2025", key, source_identity=source, verify_snapshot=True,
        )

    monkeypatch.setattr(cache, "save_json", stage)
    with ThreadPoolExecutor(len(sources)) as pool:
        entries = list(pool.map(publish, sources))
    assert len(set(entries)) == 3
    base = cache.cache_entry_dir(root, kind, fp, key)
    assert base in entries and all(e.parent == base.parent for e in entries)
    assert not list(root.rglob(".new-*"))
    monkeypatch.setattr(cache, "save_json", lambda *_: pytest.fail("unchanged scan rewritten"))
    for pin, entry in zip(sources, entries, strict=True):
        assert read(pin) == {"owner": pin.path.stem}
        assert publish(pin) == entry
    index = next(i for i, entry in enumerate(entries) if entry != base)
    (entries[index] / "payload.json").write_bytes(b"{}")
    assert read(sources[index]) is None
    assert sum(read(source) is not None for source in sources) == 2
    assert cache.invalidate_content_fingerprint(root, fp) == [base.parent]
    assert all(read(pin) is None for pin in sources)


@pytest.mark.parametrize("kind", ["initial", "prescan"])
def test_private_cache_rejects_other_source_and_cancelled_rewrite(tmp_path, kind):
    original, copy = tmp_path / "original.odb", tmp_path / "copy.odb"
    original.write_bytes(b"original")
    shutil.copy2(original, copy)
    left, right = map(capture_odb_identity, [original, copy])
    root = tmp_path / "cache"
    key = cache.stable_config_hash({})

    def save(source, text, check=None):
        return cache.save_json_cache(
            root, kind, source.path, source.fingerprint, "2025", {"text": text},
            config_hash=key, config_snapshot={}, source_identity=source, check_wait=check,
        )

    def read(source):
        return cache.load_json_cache(
            root, kind, source.fingerprint, "2025", key, source_identity=source, verify_snapshot=True,
        )

    primary = save(left, "left")
    assert read(right) == {"text": "left"}  # Preserve compatible copy reuse until its own write.
    private = save(right, "right")
    assert primary != private
    for filename in ("payload.json", "cache_metadata.json"):
        shutil.copyfile(primary / filename, private / filename)
    assert read(right) is None
    assert save(right, "right") == private
    cancelled = Event()

    def stop():
        if cancelled.is_set():
            raise runner.ProcessCancelled("cancel private cache")

    # A blocked private read must be cancellable and leave both records intact.
    with ThreadPoolExecutor(1) as pool, cache.json_file_lock(private / "cache_metadata.json"):
        job = pool.submit(save, right, "abandoned", stop)
        cancelled.set()
        with pytest.raises(runner.ProcessCancelled):
            job.result(timeout=5)
    assert read(left) == {"text": "left"}
    assert read(right) == {"text": "right"}


def test_preflight_pin_cannot_be_replaced_by_fresh_scan(tmp_path, monkeypatch):
    source = tmp_path / "case.odb"
    source.write_bytes(b"original")
    pins = {source: capture_odb_identity(source)}
    source.write_bytes(b"replacement")
    monkeypatch.setattr(runner, "run_process", lambda *_: pytest.fail("source no longer matches"))
    with pytest.raises(RuntimeError, match="case.odb"):
        _scan(source, source_identities=pins)
    assert not list(tmp_path.rglob("payload.json"))


@pytest.mark.parametrize("kind", ["initial", "prescan"])
def test_source_change_during_cache_commit_preserves_valid_entry(tmp_path, monkeypatch, kind):
    source = tmp_path / "case.odb"
    source.write_bytes(b"original")
    identity = capture_odb_identity(source)
    root = tmp_path / "cache"
    args = (root, kind, source, identity.fingerprint)
    cache.save_json_cache(*args, "A", {"version": "A"}, source_identity=identity)
    real_save = cache.save_json

    def replace_at_metadata(path, content):
        real_save(path, content)
        if path.name == "cache_metadata.json":
            source.write_bytes(b"replacement")

    monkeypatch.setattr(cache, "save_json", replace_at_metadata)
    with pytest.raises(RuntimeError, match="case.odb"):
        cache.save_json_cache(*args, "B", {"version": "B"}, source_identity=identity)
    assert cache.load_json_cache(root, kind, identity.fingerprint, "A") == {"version": "A"}
    assert cache.load_json_cache(root, kind, identity.fingerprint, "B") is None


def test_incomplete_or_overwritten_scan_cache_rebuilt(tmp_path, monkeypatch):
    source = tmp_path / "case.odb"
    source.write_bytes(b"original")
    monkeypatch.setattr(runner, "run_process", _reply)
    _scan(source)
    payload = next(tmp_path.rglob("payload.json"))
    payload.write_bytes(b'{"marker":"from other task"}')
    result = _scan(source)
    assert result["cache_hits"] == 0 and result["odbs"][0]["marker"] == "original"
    metadata = payload.with_name("cache_metadata.json")
    previous = json.loads(metadata.read_bytes())
    del previous["source_identity"]
    cache.save_json(metadata, previous)
    assert _scan(source)["cache_hits"] == 0
    assert _scan(source)["cache_hits"] == 1


@pytest.mark.parametrize("kind", ["initial", "prescan"])
def test_stopped_writer_cannot_pair_new_payload_with_old_version(tmp_path, monkeypatch, kind):
    source = tmp_path / "case.odb"
    source.write_bytes(b"original")
    args = (tmp_path / "cache", kind)
    fingerprint = cache.quick_odb_fingerprint(source)
    cache.save_json_cache(*args, source, fingerprint, "A", {"version": "A"})
    real_save = cache.save_json

    def fail_metadata(path, content):
        if path.name == "cache_metadata.json":
            raise OSError("simulated write error")
        real_save(path, content)

    monkeypatch.setattr(cache, "save_json", fail_metadata)
    with pytest.raises(OSError, match="simulated write error"):
        cache.save_json_cache(*args, source, fingerprint, "B", {"version": "B"})
    assert cache.load_json_cache(*args, fingerprint, "A") in (None, {"version": "A"})
    assert cache.load_json_cache(*args, fingerprint, "B") is None


def test_overlapping_scans_have_private_worker_reports(tmp_path, monkeypatch):
    source = tmp_path / "case.odb"
    source.write_bytes(b"original")
    waiting, finish = Event(), Event()
    directories = set()

    def overlap(arguments, cwd, *_):
        directories.add(cwd)
        _reply(arguments)
        if not waiting.is_set():
            waiting.set()
            assert finish.wait(10)

    monkeypatch.setattr(runner, "run_process", overlap)
    with ThreadPoolExecutor(1) as pool:
        worker = pool.submit(_scan, source)
        try:
            assert waiting.wait(10)
            assert _scan(source, version="B")["completed_count"] == 1
        finally:
            finish.set()
        assert worker.result(timeout=10)["completed_count"] == 1
    assert len(directories) == 2


def test_verified_report_published_once_and_not_overwritten_by_cancel(tmp_path, monkeypatch):
    sources = [tmp_path / f"{i}.odb" for i in range(8)]
    for source in sources:
        source.write_bytes(source.name.encode())
    report = tmp_path / "cache" / "scan_report.json"
    monkeypatch.setattr(runner, "run_process", _reply)
    writes = []
    save_report = runner.save_json

    def record(path, data):
        if path.name == report.name and "completed_count" in data:
            writes.append(data["completed_count"])
        save_report(path, data)

    monkeypatch.setattr(runner, "save_json", record)
    batch = runner.scan_folder("unused", tmp_path, report.parent, selected_paths=sources, parallel_workers=3)
    assert writes == [len(sources)]
    assert json.loads(report.read_bytes()) == batch
    controller = runner.MultiProcessController()
    result = _scan(sources[0], controller=controller,
                   log=lambda line: controller.cancel() if line.startswith("SCAN_DONE") else None)
    assert result["cancelled"]
    assert json.loads(report.read_bytes()) == batch
    assert not list(report.parent.glob(".odb-scan-*"))


def test_whole_folder_scan_checks_sources_before_replacing_report(tmp_path, monkeypatch):
    source = tmp_path / "legacy.odb"
    source.write_bytes(b"original")
    report = tmp_path / "cache" / "scan_report.json"
    runner.save_json(report, {"last": True})

    def legacy(arguments, *_):
        output = Path(arguments[arguments.index("--output") + 1])
        source.write_bytes(b"modified")
        runner.save_json(output, {"odbs": [{"path": str(source)}]})

    monkeypatch.setattr(runner, "run_process", legacy)
    with pytest.raises(RuntimeError, match="legacy.odb"):
        runner.scan_folder("unused", tmp_path, report.parent)
    assert json.loads(report.read_bytes()) == {"last": True}
