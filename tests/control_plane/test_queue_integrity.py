"""Lost-update and damaged-joblist regressions. All paths are isolated by pytest."""

import json
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import pytest

from modules.control_plane.contracts import ApiProblem
from modules.control_plane.job_queue_commands import JobQueueService
from modules.submitter import queue_store
from modules.submitter.constants import STATUS_PENDING_RUN
from modules.submitter.models import QueueItem
from tests.control_plane.test_job_queue_commands_api import command


@pytest.fixture
def queue(tmp_path):
    path = tmp_path / "joblist.json"
    queue_store.save_joblist_state([QueueItem(job_name="a", inp_path="a.inp")], [], path)
    with closing(JobQueueService(path, external_monitor_interval=3600)) as service:
        yield service


@pytest.mark.parametrize("bad,field", [
    ({"saved": {"job_name": "b"}}, "queue_items"),
    (None, "queue_items"),
    ([{"job_name": "b"}, "oops"], "queue_items[1]"),
    ([{}], "queue_items[0]"),
    ([{"job_name": ["b"]}], "queue_items[0].job_name"),
    ([{"job_name": "b", "status": {}}], "queue_items[0].status"),
    ([{"job_name": "b", "dependency_job_ids": [3]}], "queue_items[0].dependency_job_ids"),
    ([{"job_name": "b", "selected": "false"}], "queue_items[0].selected"),
    ([{"item_id": "same", "job_name": "a"}, {"item_id": "same", "job_name": "b"}], "queue_items[1].item_id"),
])
def test_malformed_formal_queue_is_never_replaced_by_candidate_command(queue, bad, field):
    data = json.loads(queue.path.read_bytes())
    queue_store.atomic_write_json(queue.path, {**data, "queue_items": bad})
    before = queue.path.read_bytes()
    with pytest.raises(ApiProblem) as exc:
        queue.execute(command("invertCandidateSelection"))
    assert exc.value.code == "JOB_QUEUE_STATE_UNREADABLE"
    assert field in exc.value.details["reason"]
    assert queue.path.read_bytes() == before
    with pytest.raises(OSError):
        queue_store.save_joblist_state([], [], queue.path)
    assert queue.path.read_bytes() == before


def test_external_replace_invalidates_saved_payload(queue):
    payload = json.loads(queue.path.read_bytes())
    row = payload["candidates"][0]
    row["selected"] = False
    queue_store.atomic_write_json(queue.path, payload)
    result = queue.execute(command("setCandidateSelection", itemIds=[row["item_id"]], selected=True))
    assert result["changed"] == 1
    assert result["snapshot"]["candidates"][0]["selected"] is True
    assert queue.snapshot()["candidates"][0]["selected"] is True


def test_mutating_a_dependency_list_in_place_does_not_mutate_the_disk_baseline(queue):
    queue.runtime_transaction(lambda candidates, _: candidates[0].dependency_job_ids.append("parent"))
    assert queue.snapshot()["candidates"][0]["dependencyJobIds"] == ["parent"]


def test_legacy_optional_fields_and_unknown_metadata_survive_selection(queue):
    row = {"job_name": "a", "future": {"keep": True}}
    queue_store.atomic_write_json(queue.path, {"candidates": [row], "extra": 2})
    item_id = queue.snapshot()["candidates"][0]["itemId"]
    queue.execute(command("setCandidateSelection", itemIds=[item_id], selected=False))
    after = json.loads(queue.path.read_bytes())
    assert after["extra"] == 2
    assert after["candidates"][0]["future"] == row["future"]
    assert after["candidates"][0]["selected"] is False


def test_overlapping_mutations_from_independent_services_are_serialized(queue):
    entered = threading.Event()
    second_started = threading.Event()
    second_loaded = threading.Event()

    def first(candidates, _formal):
        entered.set()
        assert second_started.wait(3)
        assert not second_loaded.wait(0.2)
        candidates[0].cores = 4

    def second(candidates, _formal):
        second_loaded.set()
        assert candidates[0].cores == 4
        candidates[0].priority = 8

    with closing(JobQueueService(queue.path)) as other, ThreadPoolExecutor(max_workers=2) as pool:
        def overlapping():
            second_started.set()
            other.runtime_transaction(second)

        task = pool.submit(queue.runtime_transaction, first)
        assert entered.wait(3)
        overlap = pool.submit(overlapping)
        task.result(timeout=6)
        overlap.result(timeout=6)
    row = queue.snapshot()["candidates"][0]
    assert (row["cores"], row["priority"]) == (4, 8)


def test_uncoordinated_writer_during_mutation_returns_conflict(queue):
    def replace(candidates, _formal):
        data = json.loads(queue.path.read_bytes())
        data["candidates"][0]["cores"] = 12
        queue_store.atomic_write_json(queue.path, data)
        candidates[0].selected = False

    with pytest.raises(ApiProblem) as exc:
        queue.runtime_transaction(replace)
    assert (exc.value.status, exc.value.code) == (409, "JOB_QUEUE_REVISION_CONFLICT")
    assert queue.snapshot()["candidates"][0]["cores"] == 12


def test_other_process_waits_then_merges_latest_changes(queue):
    child_code = """
from contextlib import closing
from pathlib import Path
import sys
from modules.control_plane.job_queue_commands import JobQueueService
path = Path(sys.argv[1])
with closing(JobQueueService(path)) as service:
    path.with_suffix('.ready').touch()
    service.execute(dict(schemaVersion=1, action='invertCandidateSelection'))
"""
    child = None

    def race(candidates, _formal):
        nonlocal child
        child = subprocess.Popen([sys.executable, "-B", "-c", child_code, str(queue.path)])
        deadline = time.monotonic() + 10
        while not queue.path.with_suffix(".ready").exists():
            assert child.poll() is None and time.monotonic() < deadline
            time.sleep(.02)
        with pytest.raises(subprocess.TimeoutExpired):
            child.wait(timeout=.2)
        candidates[0].priority = 47

    try:
        queue.runtime_transaction(race)
    finally:
        if child is not None:
            assert child.wait(timeout=12) == 0
    row = queue.snapshot()["candidates"][0]
    assert row["priority"] == 47 and not row["selected"]


def test_batch_revision_failure_preserves_every_member(queue):
    rows = [QueueItem(job_name=name, inp_path=name + ".inp") for name in ("a", "b")]
    queue_store.save_joblist_state(rows, [], queue.path)
    revisions = {row["itemId"]: row["editRevision"] for row in queue.snapshot()["candidates"]}
    queue.runtime_transaction(lambda candidates, _: setattr(candidates[1], "priority", 2))
    before = queue.path.read_bytes()
    with pytest.raises(ApiProblem) as exc:
        queue.execute(command("setCandidateDirectories", itemIds=list(revisions),
                              calculationRootDir=str(queue.path.parent), expectedEditRevisions=revisions))
    assert exc.value.code == "JOB_QUEUE_REVISION_CONFLICT"
    assert queue.path.read_bytes() == before


@pytest.mark.parametrize("candidate", [False, True])
def test_edit_revision_covers_changes_to_settings_but_not_selection_or_memory(queue, candidate):
    source = queue.path.parent / "case.inp"
    source.write_text("*Heading\n", encoding="utf8")
    row = QueueItem(job_name="case", inp_path=str(source), status=STATUS_PENDING_RUN)
    queue_store.save_joblist_state([row] if candidate else [], [] if candidate else [row], queue.path)
    key = "candidates" if candidate else "queueItems"
    before = queue.snapshot()[key][0]["editRevision"]

    def observe(candidates, formal):
        item = (candidates if candidate else formal)[0]
        item.selected = not item.selected
        item.rss_bytes = 2048

    queue.runtime_transaction(observe)
    edit = command("updateCandidate" if candidate else "updateQueueItem",
                   itemId=row.item_id, expectedEditRevision=before, cores=2)
    saved = queue.execute(edit)
    assert saved["snapshot"][key][0]["editRevision"] != before
    with pytest.raises(ApiProblem) as exc:
        queue.execute({**edit, "cores": 1})
    assert (exc.value.status, exc.value.code) == (409, "JOB_QUEUE_REVISION_CONFLICT")
    assert queue.snapshot()[key][0]["cores"] == 2
