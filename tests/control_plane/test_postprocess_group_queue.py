"""Exercise durable group dispatch with the real parser, child manager and publication layout."""

import json
import os
import re
import sqlite3
import threading
import time
from contextlib import ExitStack, contextmanager
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from PIL import Image

from modules.control_plane.contracts import ApiProblem
from modules.control_plane.events import EventStore
from modules.control_plane.postprocess_group_queue import (
    ACTIVE,
    TERMINAL,
    PostprocessGroupQueueManager,
    _finish,
    _missing_history_hint,
)
from modules.control_plane.postprocessing import PostprocessOperationManager
from modules.control_plane.results import discover_result_scopes
from modules.postprocessor import postprocess_execution as execution
from modules.postprocessor.cache import abaqus_cache_version, quick_odb_fingerprint
from modules.postprocessor.file_attributes import clear_windows_hidden
from modules.postprocessor.postprocess_core import build_xlsx, finalize_render_output
from modules.postprocessor.postprocess_execution import safe_folder_name
from modules.postprocessor.process_runner import ProcessCancelled
from modules.postprocessor.render_integrity import FIELD_SETS
from modules.postprocessor.result_assets import (
    GROUP_MEMBER_MANIFEST_NAME,
    numeric_asset_dir,
    resolve_group_member_asset,
    write_group_member_manifest,
    write_numeric_asset_manifest,
)
from modules.postprocessor.source_identity import capture_odb_identity
from tests.control_plane.test_postprocessing_api import _run_payload, _settings
from tests.postprocessor.test_result_assets import write_valid_numeric_payload

# Publishing a real workbook, GIF and receipts can take longer than an
# in-memory state transition, particularly during concurrent render tests.
PUBLISH_IDLE_SECONDS = 30


@pytest.fixture
def source(tmp_path):
    if tmp_path.drive.upper() == "C:":
        pytest.skip("需要非 C 盘测试目录")
    path = tmp_path / "member.odb"
    path.write_bytes(b"synthetic")
    return path


def run(source, *groups):
    payload = _run_payload(source.parent, source, uuid4().hex)
    template = payload["groups"][0]
    payload["groups"] = [dict(template, id=f"group-{i}", name=g) for i, g in enumerate(groups, 1)]
    return payload


def publish(plan, *, versioned=False):
    group = plan.groups[0]
    outputs = []
    for source in group.members:
        root = source.parent / "AbaqusODBPostProcessor_Results"
        fingerprint = quick_odb_fingerprint(source)
        config_hash = "c" * 64
        version = abaqus_cache_version(dict(plan.options.settings))
        asset = numeric_asset_dir(root, source, fingerprint, config_hash, version if versioned else None)
        if not asset.is_dir():
            write_valid_numeric_payload(asset)
            write_numeric_asset_manifest(asset, odb_path=source, content_fingerprint=fingerprint,
                                         numeric_config_hash=config_hash,
                                         source_identity=capture_odb_identity(source) if versioned else None,
                                         abaqus_version=version)
        folder = "未分组" if group.standalone else safe_folder_name(group.name)
        output = root / folder / (plan.batch_id + "_01") / safe_folder_name(source.stem)
        (output / "frames" / "U").mkdir(parents=True)
        Image.new("RGB", (8, 8), "red").save(output / "frames/U/0000.png")
        finalize_render_output(output, export_transparent_background_png=False)
        write_group_member_manifest(output, asset_dir=asset, odb_path=source, comparison_group=group.name,
                                    content_fingerprint=fingerprint, numeric_config_hash=config_hash)
        outputs.append(str(output))
    return {"outputCount": len(outputs), "outputs": outputs}


@contextmanager
def manager(source, runner, *, settings_provider=_settings):
    children = PostprocessOperationManager(EventStore(), run_runner=runner, settings_provider=settings_provider)
    queues = PostprocessGroupQueueManager(children, source.parent / "queues.sqlite3")
    try:
        yield queues
    finally:
        queues.close()
        children.close()


def test_sharing_gaps_follow_verified_members_across_queue_reload(source, monkeypatch):
    from modules.control_plane import postprocess_group_queue as backend

    verify = backend._member_output

    def check(record, group, path):
        output, root, warning = verify(record, group, path)
        assert not warning
        return output, root, group["name"] == "A"

    monkeypatch.setattr(backend, "_member_output", check)
    with manager(source, lambda plan, *args: publish(plan)) as queues:
        oid = queues.create(run(source, "A", "B"))["operationId"]
        snapshot = until(queues, oid, timeout=PUBLISH_IDLE_SECONDS)
        assert snapshot["status"] == "succeeded"
        assert [g["sharingWarnings"] for g in snapshot["groups"]] == [1, 0]
    with manager(source, None) as queues:
        assert queues.get(oid)["groups"] == snapshot["groups"]


def test_missing_bookmark_fences_delayed_creation_after_input_validation(source, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor

    from modules.control_plane import postprocess_group_queue as module

    payload = run(source, "A")
    missing = {
        "schemaVersion": 1, "root": str(source.parent), "clientRequestId": payload["clientRequestId"], "operationId": "",
    }
    parsed, proceed = threading.Event(), threading.Event()
    original = module._group_inputs

    def delayed(*args):
        validated = original(*args)
        parsed.set()
        assert proceed.wait(10)
        return validated

    monkeypatch.setattr(module, "_group_inputs", delayed)
    with manager(source, None) as queues, ThreadPoolExecutor(1) as pool:
        submission = pool.submit(queues.create, payload)
        try:
            assert parsed.wait(5)
            assert queues.withdraw_missing(missing) == dict(missing, withdrawn=True)
            assert queues.withdraw_missing(missing) == dict(missing, withdrawn=True)
            with pytest.raises(ApiProblem, match="不一致"):
                queues.withdraw_missing(dict(missing, operationId=uuid4().hex))
        finally:
            proceed.set()
        with pytest.raises(ApiProblem, match="已在当前后台撤回"):
            submission.result(timeout=5)
        with pytest.raises(ApiProblem, match="已在当前后台撤回"):
            queues.create(payload)
        assert queues.list_snapshots() == []


def until(queues, oid, predicate=lambda s: s["status"] in TERMINAL, *, timeout=10, clock=time):
    started = advanced = clock.monotonic()
    state = queues.get(oid)
    # A group may register a child and then publish a terminal state. Repeated
    # snapshots, version churn and log updates cannot extend either deadline.
    total_limit = timeout * (2 * len(state["groups"]) + 1)
    furthest = 0
    while True:
        now = clock.monotonic()
        if now - started >= total_limit:
            pytest.fail(f"Queue exceeded {total_limit}s total: {state}")
        if predicate(state):
            return state
        progress = sum(bool(g["childOperationId"]) + (g["status"] not in ACTIVE) for g in state["groups"])
        if progress > furthest:
            advanced, furthest = now, progress
        if now - advanced >= timeout:
            pytest.fail(f"No group progress for {timeout}s: {state}")
        clock.sleep(.01)
        state = queues.get(oid)


@pytest.mark.parametrize("case", ["progress", "heartbeats", "late_poll"])
def test_group_wait_tracks_child_registration_and_completion(case):
    seconds = 0

    def advance(_):
        nonlocal seconds
        seconds += 50 if case == "late_poll" else 1

    def snapshot(_):
        elapsed = 0 if case == "heartbeats" else seconds
        return {
            "version": seconds,
            "status": "succeeded" if elapsed >= 32 else "running",
            "groups": [
                {"childOperationId": str(i) if elapsed >= 8 + 16 * i else "",
                 "status": "succeeded" if elapsed >= 16 + 16 * i else "queued"}
                for i in range(2)
            ],
        }

    clock = SimpleNamespace(monotonic=lambda: seconds, sleep=advance)
    queues = SimpleNamespace(get=snapshot)
    if case == "progress":
        assert until(queues, "id", clock=clock)["status"] == "succeeded" and seconds == 32
    else:
        reason = "No group progress" if case == "heartbeats" else "exceeded 50s total"
        with pytest.raises(pytest.fail.Exception, match=reason):
            until(queues, "id", clock=clock)
        assert seconds == (10 if case == "heartbeats" else 50)


def command(state, **extra):
    return dict(schemaVersion=1, clientRequestId=uuid4().hex, expectedVersion=state["version"], **extra)


@pytest.mark.parametrize("fail_save", [False, True])
def test_poll_during_queue_commit_reads_only_published_version(source, monkeypatch, fail_save):
    from concurrent.futures import ThreadPoolExecutor

    saving, release = threading.Event(), threading.Event()
    with manager(source, None) as queues, ThreadPoolExecutor(2) as pool:
        monkeypatch.setattr(queues, "_start", lambda oid: None)
        original = queues.create(run(source, "A", "B"))
        oid = original["operationId"]
        saved = queues._journal.save

        def delayed_save(record):
            saving.set()
            assert release.wait(15)
            if fail_save:
                raise OSError("unavailable disk")
            saved(record)

        def poll():
            assert queues.get_if_changed(oid, original["version"]) is None
            assert queues.list_snapshots(active_only=True) == [original]
            return queues.get(oid)

        monkeypatch.setattr(queues._journal, "save", delayed_save)
        skip = command(original, expectedGroupId=original["groups"][1]["groupId"])
        writing = pool.submit(queues.command, oid, "skip-pending", skip)
        try:
            assert saving.wait(5)
            copy = pool.submit(poll).result(timeout=2)
            assert copy == original and not writing.done()
            copy["groups"][0]["run"].clear()
            assert queues.get(oid) == original
        finally:
            release.set()
        if fail_save:
            with pytest.raises(ApiProblem, match="unavailable disk"):
                writing.result(timeout=10)
            with pytest.raises(ApiProblem, match="unavailable disk"):
                queues.get_if_changed(oid, original["version"])
            assert not queues.prepare_shutdown()["safeToStop"]
        else:
            latest = writing.result(timeout=30)
            assert latest["groups"][1]["status"] == "skipped"
            assert queues.get_if_changed(oid, original["version"]) == latest
            assert queues.get_if_changed(oid, latest["version"]) is None
            # An unchanged poll during commit cannot authorize a later edit.
            with pytest.raises(ApiProblem, match="已变化"):
                queues.command(oid, "clear-pending", command(original))
            assert queues.get(oid) == latest


def test_group_dispatch_validates_published_edition_and_recovers_to_a_new_reference(source, monkeypatch):
    """Use real preflight, caches, publication, GIF encoding and queue checks, with no CAE process."""
    def scan(*args, **kwargs):
        assert kwargs["source_identities"][source] == capture_odb_identity(source)
        assert kwargs["parameters_only"] and kwargs["counts_only"]
        return {"odbs": [{
            "path": str(source), "steps": ["Load-1", "Load-2"], "assembly_node_sets": ["SET-LOAD"],
            "assembly_element_sets": ["SET-PILE", "SET-PILE_CON", "SET-SOIL_CUT", "SET-REBAR"],
        }]}

    fields = {name: {"min": 0, "max": 1} for name, role in FIELD_SETS.items() if role != "pile_steel_set"}
    extractions = []
    section = -2.75

    def scan_ranges(command, config, *args):
        assert json.loads(config.read_bytes())["settings"]["soil_section_coordinate"] == section
        return {"frame_catalog": [{"SequenceIndex": 0, "ranges": fields}]}

    def extract(command, config, *args):
        assert json.loads(config.read_bytes())["settings"]["soil_section_coordinate"] == section
        extractions.append(config)
        write_valid_numeric_payload(config.parent)

    def render(command, config, *args, notify_frames=False):
        payload = json.loads(config.read_bytes())
        assert payload["settings"]["soil_section_coordinate"] == section
        root = config.parent
        metadata = {
            "group_render_receipt": {"request_id": payload["render_request_id"], "status": "succeeded"},
            "applied_legend_ranges": {"static": fields, "animation": fields}, "unavailable_fields": {},
        }
        (root / "metadata.json").write_text(json.dumps(metadata), encoding="utf-8")
        (root / "contours").mkdir()
        for field in fields:
            frames = root / "frames" / field
            frames.mkdir(parents=True)
            Image.new("RGB", (8, 8), "red").save(frames / "0000_Load_F0000.png")
            Image.new("RGB", (8, 8), "red").save(root / "contours" / f"{field}_LAST.png")

    monkeypatch.setattr(execution, "scan_folder", scan)
    monkeypatch.setattr(execution, "batch_temp_dir", lambda batch: source.parent / "scratch" / batch)
    monkeypatch.setattr(execution, "scan_field_ranges", scan_ranges)
    monkeypatch.setattr(execution, "run_job", extract)
    monkeypatch.setattr(execution, "finalize_numeric_output", build_xlsx)
    monkeypatch.setattr(execution, "render_group_contours", render)
    with manager(source, execution.execute_postprocess_plan) as queues:
        def submit(name):
            oid = queues.create(dict(run(source, name), soilSectionCoordinate=section))["operationId"]
            state = until(queues, oid, timeout=PUBLISH_IDLE_SECONDS)
            assert state["status"] == "succeeded", state["groups"][0]["message"]
            return Path(state["result"]["outputs"][0])

        first = submit("first")
        previous = resolve_group_member_asset(first)
        (previous / "summary.xlsx").write_bytes(b"truncated")
        repaired = resolve_group_member_asset(submit("second"))
        assert repaired != previous and repaired.name.startswith(previous.name + "-r")
        assert len(extractions) == 1
        assert resolve_group_member_asset(first) == previous
        assert (previous / "summary.xlsx").read_bytes() == b"truncated"
        assert (repaired / "summary.xlsx").read_bytes().startswith(b"PK")


@pytest.mark.parametrize(("old_force", "new_force"), [(False, True), (True, False)])
def test_pending_settings_replace_the_target_only_and_survive_reload(source, monkeypatch, old_force, new_force):
    with manager(source, None) as queues:
        # Leave the last committed, undispatched revision for the recovery manager.
        monkeypatch.setattr(queues, "_start", lambda oid: None)
        monkeypatch.setattr(queues, "cancel", lambda oid: None)
        payload = run(source, "A", "B", "C")
        payload["forceRescan"] = old_force
        initial = queues.create(payload)
        oid = initial["operationId"]
        update = run(source, "B")
        update["forceRescan"] = new_force
        update["groups"][0]["legendOverrides"] = {"PILE_U_MAG": {"mode": "manual", "min": 0, "max": 150}}
        update["outputSelection"] = {"data": ["RF3"], "staticFields": [], "animationFields": ["PILE_U_MAG"]}
        request = command(initial, run=update)
        edited = queues.command(oid, "update-pending", request)
        assert queues.command(oid, "update-pending", request) == edited
        assert [g["groupId"] for g in edited["groups"]] == [g["groupId"] for g in initial["groups"]]
        assert edited["groups"][::2] == initial["groups"][::2]
        target = edited["groups"][1]["run"]
        assert target["forceRescan"] is new_force
        assert target["outputSelection"] == update["outputSelection"]
        assert target["groups"][0]["legendOverrides"] == update["groups"][0]["legendOverrides"]
    with manager(source, None) as restored:
        assert restored.get(oid)["groups"][1]["run"] == target


def test_soil_section_coordinate_survives_queue_edit_restart_and_receipt_check(source, monkeypatch):
    from modules.postprocessor.postprocess_execution import _job_payload

    with manager(source, None) as pending:
        monkeypatch.setattr(pending, "_start", lambda oid: None)
        monkeypatch.setattr(pending, "cancel", lambda oid: None)
        payload = dict(run(source, "A", "B"), soilSectionCoordinate=-12.5)
        state = pending.create(payload)
        oid = state["operationId"]
        assert pending.create(payload) == state
        with pytest.raises(ApiProblem):
            pending.create(dict(payload, soilSectionCoordinate=0))
        update = command(state, run=dict(run(source, "B"), soilSectionCoordinate=0))
        edited = pending.command(oid, "update-pending", update)
        assert pending.command(oid, "update-pending", update) == edited
        assert [g["run"]["soilSectionCoordinate"] for g in edited["groups"]] == [-12.5, 0]

    seen = []

    def runner(plan, *args):
        result = publish(plan)
        member = Path(result["outputs"][0])
        job = _job_payload(plan.jobs[source], member, plan.options, plan.groups[0].name)
        seen.append(job["settings"]["soil_section_coordinate"])
        (member / "job_config.json").write_text(json.dumps(job), encoding="utf-8")
        return result

    with manager(source, runner) as restored:
        state = restored.get(oid)
        assert [g["run"]["soilSectionCoordinate"] for g in state["groups"]] == [-12.5, 0]
        restored.command(oid, "resume", command(state))
        done = until(restored, oid, timeout=PUBLISH_IDLE_SECONDS)
        assert done["status"] == "succeeded" and seen == [-12.5, 0]
        assert [g["soilSectionCoordinate"] for g in done["groups"]] == [-12.5, 0]
    # Simulate a stale member request at the pre-commit crash boundary.
    job_file = Path(done["result"]["outputs"][0]) / "job_config.json"
    job = json.loads(job_file.read_bytes())
    job["settings"]["soil_section_coordinate"] = 0
    job_file.write_text(json.dumps(job), encoding="utf-8")
    _interrupt_checkpoint(source, oid)
    with manager(source, runner) as recovery:
        with pytest.raises(ApiProblem, match="土体切面 Y 坐标"):
            recovery.command(oid, "resume", command(recovery.get(oid)))
        assert seen == [-12.5, 0]


@pytest.mark.parametrize("case", ["legacy", "zero", "wrong_type"])
def test_soil_section_coordinate_freezes_new_defaults_and_accepts_legacy_queues(source, monkeypatch, case):
    settings = _settings()
    if case != "legacy":
        settings[2]["soil_section_coordinate"] = 0.0
    with manager(source, None, settings_provider=lambda: settings) as pending:
        monkeypatch.setattr(pending, "_start", lambda oid: None)
        monkeypatch.setattr(pending, "cancel", lambda oid: None)
        state = pending.create(run(source, "A"))
        oid = state["operationId"]
        request = state["groups"][0]["run"]
        if case == "legacy":
            assert "soilSectionCoordinate" not in request
        else:
            assert request["soilSectionCoordinate"] == 0

    settings[2]["soil_section_coordinate"] = 4.5
    received = []

    def runner(plan, *args):
        received.append(plan.options.settings["soil_section_coordinate"])
        result = publish(plan)
        if case != "legacy":
            # False compares equal to 0 in Python, but cannot stand for a coordinate.
            value = False if case == "wrong_type" else 0
            config = Path(result["outputs"][0]) / "job_config.json"
            config.write_text(json.dumps({"settings": {"soil_section_coordinate": value}}))
        return result

    with manager(source, runner, settings_provider=lambda: settings) as restored:
        restored.command(oid, "resume", command(restored.get(oid)))
        done = until(restored, oid, timeout=PUBLISH_IDLE_SECONDS)
        assert received == [4.5 if case == "legacy" else 0]
        if case == "wrong_type":
            assert done["status"] == "failed" and done["result"]["outputCount"] == 0
            assert "土体切面 Y 坐标" in done["groups"][0]["message"]
        else:
            assert done["status"] == "succeeded" and done["result"]["outputCount"] == 1


def test_pending_edit_cannot_repin_an_odb_replaced_since_submission(source, monkeypatch):
    with manager(source, None) as queues:
        monkeypatch.setattr(queues, "_start", lambda oid: None)
        initial = queues.create(run(source, "A", "B"))
        oid = initial["operationId"]
        source.write_bytes(b"replacement model")
        with pytest.raises(ApiProblem, match="ODB"):
            queues.command(oid, "update-pending", command(initial, run=run(source, "B")))
        assert queues.get(oid) == initial


def test_edit_members_orders_jobs_by_path_and_keeps_other_groups_on_reload(source, monkeypatch):
    other = source.parent / "other" / source.name
    other.parent.mkdir()
    other.write_bytes(b"same file name in another folder")
    extra = source.with_name("extra.odb")
    extra.write_bytes(b"added source")
    with manager(source, None) as queues:
        monkeypatch.setattr(queues, "_start", lambda oid: None)
        monkeypatch.setattr(queues, "cancel", lambda oid: None)
        initial = run(source, "A", "B", "C")
        initial["jobs"].extend(run(other, "B")["jobs"])
        initial["groups"][1]["members"].append(str(other))
        state = queues.create(initial)
        oid = state["operationId"]
        target = state["groups"][1]
        revision = run(source, "B")
        revision["jobs"] += run(other, "B")["jobs"] + run(extra, "B")["jobs"]
        for job, direction in zip(revision["jobs"], ("1", "3", "1+3"), strict=True):
            job["loadDirection"] = direction
        revision["groups"][0]["members"] = [str(extra), str(other), str(source)]
        updated = queues.command(oid, "update-pending", command(state, run=revision))
        current = updated["groups"][1]
        assert current["groupId"] == target["groupId"] and current["batchId"] == target["batchId"]
        assert updated["groups"][::2] == state["groups"][::2]
        assert [(j["path"], j["loadDirection"]) for j in current["run"]["jobs"]] == [
            (str(extra), "1+3"), (str(other), "3"), (str(source), "1"),
        ]
        revision["jobs"].pop(0)
        revision["groups"][0]["members"].remove(str(source))
        trimmed = queues.command(oid, "update-pending", command(updated, run=revision))
        skipped = queues.command(oid, "skip-pending", command(trimmed, expectedGroupId=state["groups"][2]["groupId"]))
        assert skipped["groups"][1]["members"] == [str(extra), str(other)]
        assert skipped["groups"][2]["status"] == "skipped"
    with manager(source, None) as restored:
        saved = restored.get(oid)["groups"]
        assert saved[0] == state["groups"][0]
        assert saved[1]["run"] == trimmed["groups"][1]["run"]
        assert saved[2]["status"] == "skipped" and not saved[2]["childOperationId"]


def test_fifo_live_append_update_skip_and_stale_commands(source):
    waiting, release = threading.Event(), threading.Event()
    started = []

    def runner(plan, progress, log, controller):
        group = plan.groups[0]
        started.append((group.name, plan.jobs[source].load_direction, plan.options.force_rescan))
        if group.name == "A":
            waiting.set()
            # Hold A until the test has durably appended, edited and skipped.
            # The scope cleanup also releases it if a command assertion fails.
            assert release.wait(60)
        return publish(plan)

    with manager(source, runner) as queues, ExitStack() as cleanup:
        cleanup.callback(release.set)
        payload = run(source, "A", "B", "C")
        oid = queues.create(payload)["operationId"]
        assert waiting.wait(5)
        state = queues.create(payload)
        assert state["currentGroupId"] == state["groups"][0]["groupId"]
        stale_clear = command(state)
        addition = command(state, run=run(source, "A", "D"))
        state = queues.command(oid, "append", addition)
        assert [g["name"] for g in state["groups"]] == ["A", "B", "C", "D"]
        replay = queues.command(oid, "append", addition)
        assert replay == state
        with pytest.raises(ApiProblem, match="已变化"):
            queues.command(oid, "clear-pending", stale_clear)
        update = run(source, "B")
        update["forceRescan"] = True
        update["jobs"][0]["loadDirection"] = "3"
        state = queues.command(oid, "update-pending", command(state, run=update))
        assert state["groups"][1]["run"]["jobs"][0]["loadDirection"] == "3"
        with pytest.raises(ApiProblem):
            queues.command(oid, "update-pending", command(state, run=run(source, "A")))
        state = queues.command(oid, "skip-pending", command(state, expectedGroupId=state["groups"][2]["groupId"]))
        release.set()
        done = until(queues, oid, timeout=PUBLISH_IDLE_SECONDS)
        assert started == [("A", "1+3", False), ("B", "3", True), ("D", "1+3", False)]
        assert done["status"] == "partial"
        assert [g["status"] for g in done["groups"]] == ["succeeded", "succeeded", "skipped", "succeeded"]
        assert len(done["result"]["resultRoots"]) == 1 and done["result"]["outputCount"] == 3
        scopes = discover_result_scopes({"schemaVersion": 1, "root": done["result"]["resultRoots"][0]})["nodes"]
        assert {s["path"] for s in scopes if s["kind"] == "odb"} == set(done["result"]["outputs"])
        assert all(re.fullmatch(r"[0-9]{8}_[0-9]{6}_[0-9]{6}_[0-9a-f]{8}_01", s["name"])
                   for s in scopes if s["kind"] == "batch")
        assert queues.get_if_changed(oid, done["version"]) is None
        assert queues.get_if_changed(oid, done["version"] + 1) == done
        assert queues.command(oid, "append", addition) == done
        assert queues.create(payload) == done
        with pytest.raises(ApiProblem):
            queues.create(dict(payload, animationFps=12))


def test_cancel_arriving_during_child_read_does_not_sleep_through_notification(source, monkeypatch):
    reading, resume, cancelled = threading.Event(), threading.Event(), threading.Event()
    sleeps = []

    def runner(plan, progress, log, controller):
        assert cancelled.wait(6)
        raise ProcessCancelled("fixture")

    with manager(source, runner) as queues:
        get_child, cancel_child = queues._children.get, queues._children.cancel
        wait = queues._condition.wait
        save = queues._journal.save
        revisions = []

        def track_commit(record):
            item = record["snapshot"]
            revisions.append((item["status"], item["groups"][0]["status"]))
            save(record)

        def delayed_read(child_id):
            state = get_child(child_id)
            reading.set()
            assert resume.wait(6)
            return state

        def cancel(child_id):
            state = cancel_child(child_id)
            cancelled.set()
            return state

        def observe_wait(timeout):
            if not cancelled.is_set():
                sleeps.append(timeout)
            return wait(timeout)

        monkeypatch.setattr(queues._children, "get", delayed_read)
        monkeypatch.setattr(queues._children, "cancel", cancel)
        monkeypatch.setattr(queues._condition, "wait", observe_wait)
        monkeypatch.setattr(queues._journal, "save", track_commit)
        oid = queues.create(run(source, "A"))["operationId"]
        try:
            assert reading.wait(5)
            state = queues.get(oid)
            queues.command(oid, "cancel-current", command(state, expectedGroupId=state["currentGroupId"]))
        finally:
            resume.set()
        assert until(queues, oid)["status"] == "cancelled"
        assert cancelled.is_set() and not sleeps
        assert [state for state, group in revisions if group == "cancelled"] == ["cancelled"]


def test_cancel_current_waits_for_cleanup_and_failure_continues(source, monkeypatch):
    started, unwinding, release = [], threading.Event(), threading.Event()

    def runner(plan, progress, log, controller):
        name = plan.groups[0].name
        started.append(name)
        if name == "A":
            deadline = time.monotonic() + 6
            while not controller.cancel_requested and time.monotonic() < deadline:
                time.sleep(.01)
            assert controller.cancel_requested
            unwinding.set()
            assert release.wait(5)
            raise ProcessCancelled("fixture")
        if name == "B":
            raise ValueError("isolated failure")
        return publish(plan)

    with manager(source, runner) as queues:
        waiting = threading.Event()
        wait_for_terminal = queues._children.wait_for_terminal

        def observe_wait(child_id, *, timeout):
            waiting.set()
            return wait_for_terminal(child_id, timeout=timeout)

        monkeypatch.setattr(queues._children, "wait_for_terminal", observe_wait)
        oid = queues.create(run(source, "A", "B", "C"))["operationId"]
        state = until(queues, oid, lambda s: started and s["groups"][0]["childOperationId"])
        with pytest.raises(ApiProblem):
            queues.command(oid, "cancel-current", command(state, expectedGroupId=state["groups"][1]["groupId"]))
        state = queues.command(oid, "cancel-current", command(state, expectedGroupId=state["currentGroupId"]))
        assert unwinding.wait(5) and waiting.wait(5)
        child_id = state["groups"][0]["childOperationId"]
        assert not wait_for_terminal(child_id, timeout=0)
        assert started == ["A"] and queues.get(oid)["groups"][0]["status"] == "cancelling"
        release.set()
        done = until(queues, oid)
        assert [g["status"] for g in done["groups"]] == ["cancelled", "failed", "succeeded"]
        assert wait_for_terminal(child_id, timeout=0)
        assert done["status"] == "partial" and done["result"]["outputCount"] == 1


def _interrupt_checkpoint(source, oid):
    # Rewind only the isolated journal to a durable crash boundary: A finishing, B not yet started.
    with sqlite3.connect(source.parent / "queues.sqlite3") as conn:
        query = "SELECT payload FROM postprocess_group_queues WHERE operation_id=?"
        record = json.loads(conn.execute(query, (oid,)).fetchone()[0])
        item = record["snapshot"]
        a, b = item["groups"]
        item.update(status="running", currentGroupId=a["groupId"])
        a.update(status="running", message="")
        b.update(status="queued", childOperationId="")
        for row in (item, a, b):
            row["result"] = {"outputCount": 0, "outputs": [], "resultRoots": []}
        conn.execute("UPDATE postprocess_group_queues SET payload=? WHERE operation_id=?", (json.dumps(record), oid))


@pytest.mark.parametrize("damage", [
    "none", "ack-intact", "missing-image", "empty-folder", "missing-csv", "external-asset", "changed-source",
    "empty-png", "replaced-png", "damaged-gif", "replaced-gif", "legacy-render-receipt",
    "versioned", "replaced-source", "truncated-workbook", "changed-numeric-receipt",
])
def test_cold_restart_verifies_original_outputs_and_never_resubmits_attempt(source, damage):
    started = []

    def runner(plan, *args):
        name = plan.groups[0].name
        started.append(name)
        if name == "B" and started == ["A", "B"]:
            raise ValueError("first B not published")
        return publish(plan, versioned=damage in {"versioned", "truncated-workbook", "changed-numeric-receipt"})

    with manager(source, runner) as first:
        oid = first.create(run(source, "A", "B"))["operationId"]
        done = until(first, oid, timeout=PUBLISH_IDLE_SECONDS)
    member = Path(done["result"]["outputs"][0])
    manifest = member / GROUP_MEMBER_MANIFEST_NAME
    data = json.loads(manifest.read_text(encoding="utf-8"))
    if damage == "missing-image":
        (member / "frames").rename(member / "removed-frames")
    elif damage == "empty-folder":
        (member / "frames/U/0000.png").rename(member / "missing.png")
    elif damage == "empty-png":
        (member / "frames/U/0000.png").write_bytes(b"")
    elif damage == "replaced-png":
        Image.new("RGB", (8, 8), "blue").save(member / "frames/U/0000.png")
    elif damage == "damaged-gif":
        (member / "animations/U.gif").write_bytes(b"GIF89a")
    elif damage == "replaced-gif":
        Image.new("RGB", (8, 8), "blue").save(member / "animations/U.gif", duration=200)
    elif damage == "legacy-render-receipt":
        receipt = member / "render_postprocess_manifest.json"
        clear_windows_hidden(receipt)
        receipt.write_text(json.dumps({"white_png_count": 1, "transparent_png_count": 0, "animations": {"U": 1}}))
        data.pop("render_manifest_sha256", None)
        clear_windows_hidden(manifest)
        manifest.write_text(json.dumps(data), encoding="utf-8")
    elif damage == "changed-source":
        source.write_bytes(b"different")
    elif damage == "replaced-source":
        before = source.stat()
        replacement = source.with_suffix(".replacement")
        replacement.write_bytes(source.read_bytes())
        os.utime(replacement, ns=(before.st_atime_ns, before.st_mtime_ns))
        replacement.replace(source)
    elif damage == "truncated-workbook":
        workbook = Path(data["shared_data_absolute_path"]) / "summary.xlsx"
        workbook.write_bytes(workbook.read_bytes()[:64])
    elif damage == "changed-numeric-receipt":
        receipt = Path(data["shared_data_absolute_path"]) / "_odb_data_manifest.json"
        clear_windows_hidden(receipt)
        receipt.write_bytes(receipt.read_bytes() + b"\n")
    elif damage == "missing-csv":
        asset = Path(data["shared_data_absolute_path"])
        (asset / "data" / "timeline_alignment.csv").rename(asset / "timeline-removed.csv")
    elif damage == "external-asset":
        wrong = source.parent / "external"
        wrong.mkdir()
        data.update(shared_data_relative_path="", shared_data_absolute_path=str(wrong))
        clear_windows_hidden(manifest)
        manifest.write_text(json.dumps(data), encoding="utf-8")
    _interrupt_checkpoint(source, oid)
    with manager(source, runner) as restored:
        state = restored.get(oid)
        assert not restored.list_snapshots(active_only=True)
        assert state["status"] == "suspended" and state["groups"][0]["status"] == "interrupted"
        with pytest.raises(ApiProblem, match="待核对"):
            restored.withdraw_missing({
                "schemaVersion": 1, "root": str(source.parent), "clientRequestId": uuid4().hex, "operationId": "",
            })
        assert restored.get(oid) == state
        assert state["groups"][1]["run"]["groups"][0]["name"] == "B"
        if damage in {"none", "ack-intact", "versioned"}:
            if damage == "ack-intact":
                state = restored.command(oid, "acknowledge-interrupted", command(state, expectedGroupId=state["currentGroupId"]))
                assert state["groups"][0]["status"] == "succeeded" and not state["currentGroupId"]
            restored.command(oid, "resume", command(state))
            done = until(restored, oid, timeout=PUBLISH_IDLE_SECONDS)
            assert done["status"] == "succeeded" and done["result"]["outputCount"] == 2
            assert started == ["A", "B", "B"]
        else:
            for action in ("resume", "stop"):
                with pytest.raises(ApiProblem):
                    restored.command(oid, action, command(state))
            ack = command(state, expectedGroupId=state["currentGroupId"])
            state = restored.command(oid, "acknowledge-interrupted", ack)
            assert restored.command(oid, "acknowledge-interrupted", ack) == state
            assert not state["currentGroupId"] and state["groups"][0]["status"] == "interrupted"
            assert state["result"]["outputCount"] == 0
            done = restored.command(oid, "stop", command(state))
            assert done["status"] == "failed" and started == ["A", "B"]


def test_clear_pending_keeps_current_and_source_changes_fail_only_affected_group(source):
    hold, release = threading.Event(), threading.Event()
    started = []

    def runner(plan, *args):
        started.append(plan.groups[0].name)
        hold.set()
        assert release.wait(6)
        return publish(plan)

    other = source.with_name("changed.odb")
    other.write_bytes(b"before")
    payload = run(source, "A")
    pending = run(other, "B")
    payload["jobs"] += pending["jobs"]
    payload["groups"] += pending["groups"]
    with manager(source, runner) as queues:
        oid = queues.create(payload)["operationId"]
        assert hold.wait(5)
        other.write_bytes(b"after")
        release.set()
        done = until(queues, oid)
        assert started == ["A"] and done["status"] == "partial"
        assert "ODB" in done["groups"][1]["message"]
        hold.clear()
        release.clear()
        oid = queues.create(run(source, "kept", "removed"))["operationId"]
        try:
            assert hold.wait(5)
            # The runner may start before its child ID is durably published.
            state = until(queues, oid, lambda s: s["groups"][0]["childOperationId"])
            state = queues.command(oid, "clear-pending", command(state))
            assert state["groups"][0]["status"] == "running" and state["groups"][1]["status"] == "cancelled"
        finally:
            release.set()
        assert until(queues, oid)["status"] == "partial" and started == ["A", "kept"]


def test_validation_allows_concurrent_reads_and_commands_without_losing_append(source, monkeypatch):
    from modules.control_plane import postprocess_group_queue as backend

    entered, release = threading.Event(), threading.Event()
    original = backend._outputs_on_disk

    def gated(record, group):
        if group["name"] == "A":
            entered.set()
            assert release.wait(6)
        return original(record, group)

    monkeypatch.setattr(backend, "_outputs_on_disk", gated)
    with manager(source, lambda plan, *args: publish(plan)) as queues:
        oid = queues.create(run(source, "A"))["operationId"]
        assert entered.wait(5)
        try:
            current = queues.get(oid)
            assert current["status"] == "running"
            queued = queues.command(oid, "append", command(current, run=run(source, "B")))
            assert queued["groups"][1]["status"] == "queued"
        finally:
            release.set()
        done = until(queues, oid)
        assert done["status"] == "succeeded" and done["result"]["outputCount"] == 2


def test_unavailable_child_suspends_without_dispatching_another_group(source, monkeypatch):
    release = threading.Event()
    started = []

    def runner(plan, *args):
        started.append(plan.groups[0].name)
        assert release.wait(6)
        return publish(plan)

    with manager(source, runner) as queues:
        def unavailable(_):
            raise ApiProblem(404, "UNKNOWN_CHILD", "missing")

        monkeypatch.setattr(queues._children, "get", unavailable)
        oid = queues.create(run(source, "A", "B"))["operationId"]
        try:
            state = until(queues, oid, lambda s: s["status"] == "suspended")
            assert state["currentGroupId"] == state["groups"][0]["groupId"]
            assert [g["status"] for g in state["groups"]] == ["interrupted", "queued"]
            with pytest.raises(ApiProblem):
                queues.command(oid, "stop", command(state))
        finally:
            release.set()
        assert "B" not in started


def test_history_corruption_blocks_admission_and_idle_shutdown(source):
    journal = source.parent / "queues.sqlite3"
    journal.write_bytes(b"invalid sqlite journal")
    with manager(source, lambda *args: pytest.fail("No dispatch for unreadable history")) as queues:
        with pytest.raises(ApiProblem) as error:
            queues.create(run(source, "A"))
        assert error.value.status == 503
        shutdown = queues.prepare_shutdown()
        assert not shutdown["safeToStop"] and shutdown["operations"][0]["status"] == "unavailable"


@pytest.mark.parametrize(("detail", "shown"), [("CFT1", "CFT1"), ("CFN2, CFT1", "CFN2、CFT1")])
def test_missing_selected_history_is_actionable_after_restart(source, detail, shown):
    def runner(plan, progress, log, controller):
        raise RuntimeError(f"{source.name} · 预扫描失败 · No history output for {detail}")

    payload = run(source, "A")
    payload["outputSelection"] = {"data": ["H_CFT1", "H_CFN2"], "staticFields": [], "animationFields": []}
    with manager(source, runner) as queues:
        oid = queues.create(payload)["operationId"]
        done = until(queues, oid)
        group, = done["groups"]
        assert done["status"] == group["status"] == "failed"
        assert done["result"]["outputCount"] == 0
        assert f"缺少 {shown} 接触历程" in group["message"] and "选择输出变量" in group["message"]
        assert group["message"] in done["phase"]
        assert "No history output" not in json.dumps(queues._journal.get(oid))
    with manager(source, lambda *_: pytest.fail("must not re-run")) as restored:
        assert restored.get(oid) == done


def test_history_hint_only_for_exact_selected_worker_failure():
    group = {"members": ["a.odb", "b.odb"]}
    draft = {"outputSelection": {"data": ["H_CFNM", "H_CFS2"]}}
    detail = "b.odb · 预扫描失败 · No history output for CFNM"

    def hint(message=detail, request=draft, status="failed", code="ODB_POSTPROCESS_FAILED"):
        child = {"status": status, "error": {"code": code, "message": message}}
        return _missing_history_hint(child, group, request)

    assert "CFNM" in hint() and "CFS2" in hint(detail.replace("CFNM", "CFS2"))
    queue = {"groups": [
        {"status": "failed", "message": hint(), "result": {"outputs": []}},
        {"status": "failed", "message": hint(detail.replace("CFNM", "CFS2")), "result": {"outputs": []}},
        {"status": "succeeded", "result": {"outputs": ["published"]}},
    ]}
    _finish(queue)
    assert queue["status"] == "partial" and "请查看各组详情" in queue["phase"]
    queue["groups"][1]["message"] = "private"
    _finish(queue)
    assert queue["status"] == "partial" and "CFNM" in queue["phase"] and "private" not in queue["phase"]
    combined = hint(detail + ", CFS2")
    assert "CFNM、CFS2" in combined
    queue["groups"][0]["message"] = combined
    queue["groups"][1]["message"] = combined + " private"
    _finish(queue)
    assert combined in queue["phase"] and "private" not in queue["phase"]
    for invalid in ("CFNM, CFT2", "CFNM, CFNM", "CFS2, CFNM", "CFNM, ", "CFNM,CFS2", "CFNM, CFS2 private"):
        assert hint(detail.replace("CFNM", invalid)) is None
    assert hint(request={}) is None and hint(status="cancelled") is None
    assert hint(code="ODB_POSTPROCESS_SCAN_FAILED") is None
    for message in (None, detail + " private", "other" + detail, detail.replace("CFNM", "CFT1"),
                    detail.replace("预扫描失败", "启动失败"), detail.replace("CFNM", "private")):
        assert hint(message) is None


@pytest.mark.parametrize("failure", [False, True])
def test_parent_retains_bounded_receipt_without_child_or_raw_worker_log(source, failure):
    def runner(plan, progress, log, controller):
        for i in range(511):
            log(f"private-output-{i}")
        log("INDEX_INCREMENTAL|private-output-final")
        if failure:
            raise RuntimeError("private-output-error")
        return publish(plan)

    with manager(source, runner) as queues:
        oid = queues.create(run(source, "A"))["operationId"]
        done = until(queues, oid)
        child_id = done["groups"][0]["childOperationId"]
        child = queues._children.get(child_id)
        assert child["logOffset"] > 0
    with manager(source, lambda *_: pytest.fail("must not re-run")) as restored:
        assert restored.get(oid) == done
        assert done["status"] == ("failed" if failure else "succeeded")
        summary = done["groups"][0]["childSummary"]
        assert summary["logPosition"] == 512
        assert summary["lastLogAt"] == child["logTimestamps"][-1]
        assert summary["logSummary"] == "已发布成员结果"
        assert summary["percent"] == (0 if failure else 100)
        assert "private-output" not in json.dumps(restored._journal.get(oid))
        with pytest.raises(ApiProblem) as error:
            restored._children.get(child_id)
        assert error.value.status == 404
        assert restored.prepare_shutdown()["safeToStop"]


def test_running_checkpoint_survives_restart_and_acknowledgement_without_invalidating_commands(source, monkeypatch):
    release = threading.Event()
    stored = threading.Event()
    checkpoints = []

    def runner(plan, progress, log, controller):
        progress(31, "对比组 A · 预扫描 · private-output")
        log("SCAN_DONE|2|5|private-output")
        assert release.wait(10)
        raise ProcessCancelled("fixture stopped before publication")

    with manager(source, runner) as queues:
        original = queues._journal.save

        def save(record):
            original(record)
            summary = record["snapshot"]["groups"][0].get("childSummary")
            if summary and summary["logPosition"]:
                checkpoints.append(record["snapshot"]["version"])
                stored.set()

        monkeypatch.setattr(queues._journal, "save", save)
        oid = queues.create(run(source, "A", "B"))["operationId"]
        try:
            current = until(queues, oid, lambda s: s["groups"][0]["childOperationId"])
            assert stored.wait(4)
            child_id = current["groups"][0]["childOperationId"]
            queues._children._on_log(child_id, "private-output-2")
            time.sleep(.55)
            assert checkpoints == [current["version"]]
            assert queues.get_if_changed(oid, current["version"]) is None
            checkpoint = queues._journal.get(oid)
            assert "private-output" not in json.dumps(checkpoint)
            captured = checkpoint["snapshot"]["groups"][0]["childSummary"]
            assert captured["phase"] == "预扫描" and captured["percent"] == 31
            assert captured["logPosition"] == 1 and captured["logSummary"] == "已读取模型结构"
            queues.command(oid, "clear-pending", command(current))
        finally:
            release.set()
        until(queues, oid)

    # Reopen a copy of the actual in-flight checkpoint, with no child manager
    # history. Its member directory is deliberately absent to prevent adoption.
    with sqlite3.connect(source.parent / "queues.sqlite3") as conn:
        conn.execute("UPDATE postprocess_group_queues SET payload=? WHERE operation_id=?", (json.dumps(checkpoint), oid))
    with manager(source, lambda *_: pytest.fail("no auto-replay")) as restored:
        interrupted = restored.get(oid)
        assert interrupted["status"] == "suspended" and interrupted["currentGroupId"]
        assert interrupted["groups"][0]["childSummary"] == captured
        with pytest.raises(ApiProblem, match="不会再提交"):
            restored.command(oid, "resume", command(interrupted))
        paused = restored.command(oid, "acknowledge-interrupted",
                                  command(interrupted, expectedGroupId=interrupted["currentGroupId"]))
    with manager(source, lambda plan, *_: publish(plan)) as restarted:
        assert restarted.get(oid) == paused
        assert not paused["currentGroupId"] and paused["status"] == "suspended"
        assert paused["groups"][0]["childSummary"] == captured
        restarted.command(oid, "resume", command(paused))
        done = until(restarted, oid)
        assert done["status"] == "partial"
        assert [g["status"] for g in done["groups"]] == ["interrupted", "succeeded"]
        assert done["groups"][0]["childSummary"] == captured


@pytest.mark.parametrize("old", [True, False])
def test_legacy_or_invalid_optional_child_diagnostics_do_not_block_parent(source, old):
    with manager(source, lambda plan, *_: publish(plan)) as queues:
        oid = queues.create(run(source, "A"))["operationId"]
        done = until(queues, oid)
    with sqlite3.connect(source.parent / "queues.sqlite3") as conn:
        record = json.loads(conn.execute("SELECT payload FROM postprocess_group_queues").fetchone()[0])
        group = record["snapshot"]["groups"][0]
        if old:
            group.pop("childSummary")
        else:
            group["childSummary"]["lastLogAt"] = "not-a-time"
        conn.execute("UPDATE postprocess_group_queues SET payload=?", (json.dumps(record),))
    with manager(source, lambda *_: pytest.fail("no auto-replay")) as restored:
        done["groups"][0].pop("childSummary")
        assert restored.get(oid) == done
        assert restored.prepare_shutdown()["safeToStop"]


def test_stopping_a_waiting_workspace_does_not_wait_for_another_workspace(source):
    entered, release = threading.Event(), threading.Event()
    started = []

    def runner(plan, *args):
        started.append(plan.groups[0].name)
        entered.set()
        assert release.wait(6)
        return publish(plan)

    other = source.parent / "other" / "other.odb"
    other.parent.mkdir()
    other.write_bytes(b"a separate workspace")
    with manager(source, runner) as queues:
        first = queues.create(run(source, "A"))
        assert entered.wait(5)
        try:
            second = queues.create(run(other, "B"))
            done = queues.command(second["operationId"], "stop", command(second))
            assert done["status"] == "cancelled" and not done["currentGroupId"]
        finally:
            release.set()
        assert until(queues, first["operationId"])["status"] == "succeeded"
        assert started == ["A"]


def test_partial_multi_member_result_retains_only_verified_outputs(source):
    other = source.parent / "nested" / "second.odb"
    other.parent.mkdir()
    other.write_bytes(b"second synthetic source")
    payload = run(source, "mixed")
    payload["jobs"] += run(other, "mixed")["jobs"]
    payload["groups"][0]["members"].append(str(other))

    def runner(plan, *args):
        publish(plan)
        other.write_bytes(b"changed during processing")
        raise ValueError("interrupted after publication")

    with manager(source, runner) as queues:
        oid = queues.create(payload)["operationId"]
        done = until(queues, oid)
        assert done["status"] == "partial" and done["groups"][0]["status"] == "failed"
        assert done["result"]["outputCount"] == 1
        assert Path(done["result"]["outputs"][0]).name == source.stem
        assert Path(done["result"]["resultRoots"][0]).parent == source.parent
