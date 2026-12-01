from __future__ import annotations

import os
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from modules.submitter.constants import STATUS_COMPLETED, STATUS_RUNNING
from modules.submitter.local_job_execution import LocalJobExecutionResult
from modules.submitter.queue_store import load_joblist_state, save_joblist_state
from tests.control_plane.test_api import json_response, running_control_plane
from tests.control_plane.test_job_queue_commands_api import command, post_command
from tests.control_plane.test_local_queue_runtime_api import (
    queue_item,
    runtime_control,
    runtime_snapshot,
    wait_until,
)


@pytest.mark.skipif(os.name != "nt", reason="requires a real Windows handle without delete sharing")
@pytest.mark.parametrize("release_after_first_conflict", [True, False])
def test_draft_enqueue_with_open_joblist_preserves_running_attempt(tmp_path, monkeypatch, release_after_first_conflict):
    joblist = tmp_path / "joblist.json"
    first = queue_item(tmp_path, "first")
    save_joblist_state([], [first], joblist)
    source = tmp_path / "second.inp"
    source.write_text("*Heading\n", encoding="utf8")
    draft = command("enqueueDraft", draft={"schemaVersion": 1, "inpFile": str(source), "jobName": source.stem})
    finish = threading.Event()
    conflicts = threading.Event()
    original_replace = os.replace

    def observe_real_replace(src, dst):
        try:
            return original_replace(src, dst)
        except OSError as error:
            if Path(dst) == joblist and error.winerror in {5, 32, 33}:
                conflicts.set()
            raise

    def runner(_item, _policy, _controller, progress, _log):
        progress("solving", "running", 50, "")
        assert finish.wait(12)
        return LocalJobExecutionResult(STATUS_COMPLETED, "done", str(tmp_path), "test")

    with running_control_plane(tmp_path, joblist_path=joblist, local_job_runner=runner) as runtime:
        try:
            runtime_control(runtime, "start", maxParallel=1)
            wait_until(lambda: runtime_snapshot(runtime)["queue"]["queueItems"][0]["status"] == STATUS_RUNNING)
            attempt = runtime_snapshot(runtime)["queue"]["queueItems"][0]["attemptId"]
            before = joblist.read_bytes()
            monkeypatch.setattr(os, "replace", observe_real_replace)
            with ThreadPoolExecutor(max_workers=1) as pool, joblist.open("rb") as reader:
                response = pool.submit(post_command, runtime, draft)
                assert conflicts.wait(2), "the actual Windows replace must encounter the open handle"
                if release_after_first_conflict:
                    reader.close()
                status, _, body = response.result(timeout=3)
            if not release_after_first_conflict:
                assert status == 503, body
                error = json_response((status, {}, body))["error"]
                assert error["code"] == "JOB_QUEUE_SAVE_FAILED" and error["retryable"]
                assert "占用" in error["message"] and str(joblist) == error["details"]["path"]
                assert joblist.read_bytes() == before
                assert not list(tmp_path.glob(".joblist.json.*.tmp"))
                status, _, body = post_command(runtime, draft)
            assert status == 200, body
            rows = load_joblist_state(joblist, restore_active_state=False)[1]
            assert [r.job_name for r in rows] == ["first", "second"]
            assert rows[0].status == STATUS_RUNNING and rows[0].attempt_id == attempt and not rows[1].attempt_id
        finally:
            runtime_control(runtime, "stop")
            finish.set()
