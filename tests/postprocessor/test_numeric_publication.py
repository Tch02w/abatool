"""Run the real group pipeline with isolated source files and surrogate CAE workers."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import pytest

from modules.postprocessor import numeric_publication
from modules.postprocessor import postprocess_execution as execution
from modules.postprocessor.postprocess_core import build_xlsx
from modules.postprocessor.process_runner import ProcessCancelled
from modules.postprocessor.result_assets import (
    ASSET_MANIFEST_NAME,
    GROUP_MEMBER_MANIFEST_NAME,
    INCOMPLETE_OUTPUT_MARKER,
    numeric_asset_is_valid,
    resolve_group_member_asset,
)
from modules.postprocessor.runner_parallel import MultiProcessController
from modules.postprocessor.source_identity import capture_odb_identity
from tests.postprocessor.test_result_assets import write_valid_numeric_payload


@pytest.fixture
def pipeline(tmp_path, monkeypatch):
    source = tmp_path / "case.odb"
    source.write_bytes(b"source")
    group = execution.PostprocessGroup("g", "comparison", (source,))
    settings = {"local_abaqus_release": "2024", "abaqus_command": "abaqus"}
    options = execution.PostprocessOptions(
        "abaqus", tmp_path, 1, True, False, "element_cut", 0, settings,
    )
    plan = execution.PostprocessPlan(
        jobs={source: execution.PostprocessJob(source, "Load", "Load")},
        groups=(group,), options=options,
    )
    monkeypatch.setattr(execution, "batch_temp_dir", lambda batch: tmp_path / "scratch" / batch)
    monkeypatch.setattr(execution, "scan_field_ranges", lambda *args: {
        "frame_catalog": [{"SequenceIndex": 0, "ranges": {"PILE_U_MAG": {"min": 0, "max": 1}}}],
    })
    monkeypatch.setattr(execution, "render_group_contours", lambda *args, notify_frames=False: None)
    monkeypatch.setattr(execution, "finalize_render_output", lambda *args, **kwargs: None)
    monkeypatch.setattr(execution, "finalize_numeric_output", build_xlsx)
    calls = []

    def extract(command, config, *args):
        directory = Path(json.loads(config.read_bytes())["output_dir"])
        calls.append(directory)
        write_valid_numeric_payload(directory)

    monkeypatch.setattr(execution, "run_job", extract)

    def run(batch, release="2024", controller=None):
        current = replace(options, settings=dict(settings, local_abaqus_release=release))
        result = execution._execute_group(
            replace(plan, options=current, batch_id=batch), group, 0, lambda *a: None,
            None, controller or MultiProcessController(), threading.Lock(),
        )
        return Path(result[0])

    return source, run, calls


def identity(asset):
    manifest = json.loads((asset / ASSET_MANIFEST_NAME).read_bytes())
    return {key: manifest[key] for key in ("content_fingerprint", "numeric_config_hash", "abaqus_version")}


@pytest.fixture
def publish_copy(tmp_path):
    calls = []
    cache = tmp_path / "cache"

    def publish(source, edition):
        def extract(config):
            calls.append(source)
            write_valid_numeric_payload(config.parent)
            (config.parent / "metadata.json").write_text(json.dumps({"producer": source.name}), encoding="utf8")

        return numeric_publication.prepare_numeric_asset(
            capture_odb_identity(source), payload={}, result_root=tmp_path / edition, cache_root=cache,
            abaqus_version="2025", numeric_hash="b" * 64, numeric_snapshot={}, extract=extract,
            finalize=build_xlsx, check_cancelled=lambda: None, log=lambda text: None,
        )
    return publish, cache, calls


def test_concurrent_copies_restore_independently_after_cache_publication(tmp_path, monkeypatch, publish_copy):
    publish, cache, calls = publish_copy
    sources = [tmp_path / "a.odb", tmp_path / "b.odb"]
    for i, path in enumerate(sources):
        path.write_bytes(b"same")
        os.utime(path, (1700000000 + i, 1700000000 + i))
    barrier = threading.Barrier(2, timeout=10)
    copy = numeric_publication.copy_numeric_payload

    def simultaneous_copy(source, target):
        if target.parent.parent == cache:
            barrier.wait()  # Both preparations must run outside the shared publication lock.
        copy(source, target)

    with monkeypatch.context() as patch, ThreadPoolExecutor(max_workers=2) as pool:
        patch.setattr(numeric_publication, "copy_numeric_payload", simultaneous_copy)
        list(pool.map(lambda path: publish(path, "first"), sources))
    entries = {Path(json.loads(p.read_bytes())["odb_path"]): p.parent
               for p in (cache / "numeric").rglob("cache_metadata.json")}
    assert entries.keys() == set(sources)
    assert not list(cache.rglob("invalid-*"))
    private, primary = sorted(entries, key=lambda p: not entries[p].name.startswith("s-"))
    assert entries[private].name.startswith("s-") and not entries[primary].name.startswith("s-")
    for source in sources:
        meta = json.loads((publish(source, "restored") / "metadata.json").read_bytes())
        assert meta["producer"] == source.name and meta["numeric_cache_reused"]
    assert sorted(calls) == sources

    (entries[private] / "data/timeline_alignment.csv").write_bytes(b"damaged")
    os.utime(private, (primary.stat().st_mtime, primary.stat().st_mtime))
    for source in (private, primary):
        meta = json.loads((publish(source, "repaired") / "metadata.json").read_bytes())
        assert meta["producer"] == source.name
        assert meta["numeric_cache_reused"] == (source == primary)
    assert calls[2:] == [private] and len(list(cache.rglob("invalid-*"))) == 1

    # An otherwise valid primary with the same timestamp cannot be used
    # under a different path's private key, including after a mistaken copy.
    metadata = entries[private] / "cache_metadata.json"
    saved = json.loads(metadata.read_bytes())
    saved["odb_path"] = str(primary)
    metadata.write_text(json.dumps(saved), encoding="utf8")
    repaired = publish(private, "foreign")
    assert calls[3:] == [private]
    assert not json.loads((repaired / "metadata.json").read_bytes())["numeric_cache_reused"]


def test_source_change_during_cache_copy_keeps_publication_but_blocks_cache_and_group(
    pipeline, tmp_path, monkeypatch,
):
    source, run, calls = pipeline
    copy = numeric_publication.copy_numeric_payload

    def change_after_copy(origin, target):
        copy(origin, target)
        source.write_bytes(b"changed")

    monkeypatch.setattr(numeric_publication, "copy_numeric_payload", change_after_copy)
    with pytest.raises(RuntimeError, match="ODB"):
        run("changed")
    assert len(calls) == 1 and len(list(tmp_path.rglob(ASSET_MANIFEST_NAME))) == 1
    assert not list((tmp_path / "cache" / "numeric").rglob("cache_metadata.json"))
    assert not list(tmp_path.rglob(GROUP_MEMBER_MANIFEST_NAME))
    assert not list((tmp_path / "cache").rglob("build-*"))


@pytest.mark.parametrize("restore", [False, True])
def test_copy_damage_cannot_be_blessed_by_a_new_inventory(tmp_path, monkeypatch, publish_copy, restore):
    publish, cache, calls = publish_copy
    source = tmp_path / "a.odb"
    source.write_bytes(b"same")
    copy = numeric_publication.copy_numeric_payload
    if restore:
        publish(source, "before")

    def damaged_copy(origin, target):
        copy(origin, target)
        (target / "data/extra.csv").write_bytes(b"unlisted")

    monkeypatch.setattr(numeric_publication, "copy_numeric_payload", damaged_copy)
    with pytest.raises(ValueError, match="副本.*清单不一致"):
        publish(source, "after")
    assert len(list((tmp_path / "after").rglob(ASSET_MANIFEST_NAME))) == int(not restore)
    assert len(list(cache.rglob("cache_metadata.json"))) == int(restore)
    assert not list(tmp_path.rglob("build-*")) and calls == [source]


def test_rebase_only_rewrites_json_containing_temporary_paths(tmp_path, monkeypatch):
    unchanged = tmp_path / "metadata.json"
    unchanged.write_bytes(b'{ "value" : 3 }')
    config = tmp_path / "job_config.json"
    config.write_text(json.dumps({"paths": [str(tmp_path / "sub")]}), encoding="utf8")
    hidden = []
    monkeypatch.setattr(numeric_publication, "ensure_windows_hidden", hidden.append)
    target = tmp_path.parent / "published"
    numeric_publication._rebase_paths(tmp_path, target)
    assert json.loads(config.read_bytes()) == {"paths": [str(target / "sub")]}
    assert unchanged.read_bytes() == b'{ "value" : 3 }' and set(hidden) == {config, unchanged}


def test_private_inputs_commit_once_with_final_paths_and_identity(tmp_path, monkeypatch):
    source = tmp_path / "selected.odb"
    source.write_bytes(b"example")
    committed = []
    save = numeric_publication.save_json

    def saving(path, obj):
        committed.append((path.name, obj.copy()))
        save(path, obj)

    def extract(config):
        assert json.loads(config.read_bytes())["output_dir"] == str(config.parent)
        assert not committed
        write_valid_numeric_payload(config.parent)
        (config.parent / "metadata.json").unlink()
        return {"producer": "selected"}

    monkeypatch.setattr(numeric_publication, "save_json", saving)
    result = numeric_publication.prepare_numeric_asset(
        capture_odb_identity(source), payload={}, result_root=tmp_path / "results", cache_root=tmp_path / "cache",
        abaqus_version="2025", numeric_hash="c" * 64, numeric_snapshot={}, extract=extract,
        finalize=build_xlsx, check_cancelled=lambda: None, log=lambda text: None,
    )
    assert [name for name, _ in committed] == ["metadata.json", "job_config.json"]
    assert committed[0][1]["producer"] == "selected" and committed[0][1]["odb_path"] == str(source)
    assert committed[1][1]["output_dir"] == str(result)
    assert numeric_asset_is_valid(result, **identity(result))


@pytest.mark.parametrize("action", ["fail", "cancel", "success"])
def test_release_change_preserves_published_reference(pipeline, monkeypatch, action):
    _, run, calls = pipeline
    member = run("original")
    original = resolve_group_member_asset(member)
    before = {p: p.read_bytes() for p in original.rglob("*") if p.is_file()}
    old_identity = identity(original)
    assert numeric_asset_is_valid(original, **old_identity)
    if action == "success":
        other = resolve_group_member_asset(run("next", "2025"))
        assert other != original
        assert numeric_asset_is_valid(other, **identity(other))
        assert resolve_group_member_asset(run("reused")) == original
        assert len(calls) == 2
    else:
        def stop(command, config, log, controller, session=None):
            if action == "cancel":
                controller.cancel()
                return
            raise RuntimeError("worker failure")
        monkeypatch.setattr(execution, "run_job", stop)
        with pytest.raises(ProcessCancelled if action == "cancel" else RuntimeError):
            run("next", "2025")
    assert resolve_group_member_asset(member) == original
    assert all(p.is_file() and p.read_bytes() == data for p, data in before.items())
    assert numeric_asset_is_valid(original, **old_identity)


def test_concurrent_groups_publish_once(pipeline):
    _, run, calls = pipeline
    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = pool.map(run, ("first", "second"))
    shared = resolve_group_member_asset(first)
    assert shared == resolve_group_member_asset(second)
    assert numeric_asset_is_valid(shared, **identity(shared))
    assert len(calls) == 1


def test_cancelled_waiter_cannot_stop_or_replace_first_writer(pipeline, monkeypatch):
    _, run, calls = pipeline
    hold, release = threading.Event(), threading.Event()
    worker = execution.run_job
    lock = numeric_publication.json_file_lock
    blocked = threading.Event()

    def observed_lock(path, *, check_wait):
        attempts = 0

        def check():
            nonlocal attempts
            attempts += 1
            if attempts > 1:
                blocked.set()
            check_wait()

        return lock(path, check_wait=check)

    def slow(*args):
        hold.set()
        assert release.wait(10)
        worker(*args)

    monkeypatch.setattr(execution, "run_job", slow)
    monkeypatch.setattr(numeric_publication, "json_file_lock", observed_lock)
    waiting = MultiProcessController()
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(run, "first")
        assert hold.wait(10)
        try:
            second = pool.submit(run, "second", controller=waiting)
            assert blocked.wait(5)
            waiting.cancel()
            with pytest.raises(ProcessCancelled):
                second.result(timeout=5)
        finally:
            release.set()
        shared = resolve_group_member_asset(first.result())
    assert numeric_asset_is_valid(shared, **identity(shared))
    assert len(calls) == 1


def test_process_exit_before_publish_preserves_old_version_and_retry(pipeline):
    source, run, _ = pipeline
    old = resolve_group_member_asset(run("old"))
    old_identity = identity(old)
    program = """
import os, sys
from pathlib import Path
from modules.postprocessor.numeric_publication import prepare_numeric_asset
from modules.postprocessor.source_identity import capture_odb_identity
from modules.postprocessor.paths import result_root_for_odb
from tests.postprocessor.test_result_assets import write_valid_numeric_payload

source = Path(sys.argv[1])
prepare_numeric_asset(capture_odb_identity(source), payload={}, result_root=result_root_for_odb(source),
    cache_root=source.parent/'cache', abaqus_version='2025|abaqus', numeric_hash=sys.argv[2],
    numeric_snapshot={}, extract=lambda config: write_valid_numeric_payload(config.parent),
    finalize=lambda _: os._exit(37), check_cancelled=lambda: None, log=lambda _: None)
"""
    child = subprocess.run([sys.executable, "-B", "-c", program, str(source), old_identity["numeric_config_hash"]],
                           timeout=30, check=False)
    assert child.returncode == 37
    assert numeric_asset_is_valid(old, **old_identity)
    assert list(old.parent.iterdir()) == [old]
    new = resolve_group_member_asset(run("retry", "2025"))
    assert new != old and numeric_asset_is_valid(new, **identity(new))
    assert numeric_asset_is_valid(old, **old_identity)


def test_change_while_committing_numeric_manifest_is_not_published(tmp_path, pipeline, monkeypatch):
    source, run, _ = pipeline
    write = numeric_publication.write_numeric_asset_manifest

    def mutate(*args, **kwargs):
        result = write(*args, **kwargs)
        source.write_bytes(b"new")
        return result

    monkeypatch.setattr(numeric_publication, "write_numeric_asset_manifest", mutate)
    with pytest.raises(RuntimeError, match="ODB"):
        run("interrupted")
    assert not list(tmp_path.rglob(ASSET_MANIFEST_NAME))
    assert not list(tmp_path.rglob(GROUP_MEMBER_MANIFEST_NAME))


@pytest.mark.parametrize("stage", ["prescan", "extract", "render"])
def test_changed_source_blocks_publication(tmp_path, pipeline, monkeypatch, stage):
    source, run, _ = pipeline
    name = {"prescan": "scan_field_ranges", "extract": "run_job", "render": "render_group_contours"}[stage]
    worker = getattr(execution, name)

    def change(*args, **kwargs):
        result = worker(*args, **kwargs)
        source.write_bytes(b"changed")
        return result

    monkeypatch.setattr(execution, name, change)
    with pytest.raises(RuntimeError):
        run("failure")
    assert not list(tmp_path.rglob(GROUP_MEMBER_MANIFEST_NAME))
    if stage == "render":
        assert list(tmp_path.rglob(INCOMPLETE_OUTPUT_MARKER))
    else:
        assert not list(tmp_path.rglob(ASSET_MANIFEST_NAME))
    if stage == "prescan":
        assert not list((tmp_path / "cache" / "prescan").rglob("payload.json"))


@pytest.mark.parametrize("damage", ["truncate", "duplicate", "unmatched", "other_workbook", "edit_value"])
def test_invalid_numeric_data_cannot_be_reused(pipeline, damage):
    _, run, _ = pipeline
    asset = resolve_group_member_asset(run("original"))
    original = identity(asset)
    workbook = asset / "summary.xlsx"
    timeline = asset / "data" / "timeline_alignment.csv"
    stress = asset / "rebar" / "rebar_element_stress_force_timehistory.csv"
    if damage == "truncate":
        workbook.write_bytes(workbook.read_bytes()[:64])
    elif damage == "duplicate":
        timeline.write_bytes(timeline.read_bytes() + timeline.read_bytes().splitlines(keepends=True)[-1])
    elif damage == "unmatched":
        stress.write_bytes(stress.read_bytes().replace(b"0,REBAR", b"2,REBAR"))
    elif damage == "edit_value":
        stress.write_bytes(stress.read_bytes().replace(b"10.0", b"20.0"))
    else:
        from openpyxl import Workbook
        Workbook().save(workbook)
    assert not numeric_asset_is_valid(asset, **original)
