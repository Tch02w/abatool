import unittest
from pathlib import Path
from types import SimpleNamespace

import pytest

from modules.submitter.command import SubmitOptions
from modules.submitter.constants import STATUS_CANCELED, STATUS_FAILED, STATUS_STARTING
from modules.submitter.job_controller import JobController
from modules.submitter.models import QueueItem
from modules.submitter.workspace_prepare import WorkspacePreparePlan


def test_first_scheduled_ssd_preparation_is_enqueued_once(tmp_path):
    enqueued = []

    def enqueue(task):
        enqueued.append(task)
        return True

    host = SimpleNamespace(
        _workspace_prepare_contexts={},
        workspace_prepare_service=SimpleNamespace(enqueue=enqueue),
        refresh_visible_queue_manager=lambda: None,
        update_queue_status_label=lambda: None,
    )
    controller = JobController(host)
    options = SubmitOptions(inp_file=str(tmp_path / "source.inp"), job_name="Model")
    item = QueueItem(job_name="Model", status=STATUS_STARTING)
    plan = WorkspacePreparePlan(True, "Model", options.inp_file, str(tmp_path / "scratch" / "Model"))
    for _ in range(2):
        assert controller.enqueue_workspace_prepare(
            options=options, queue_item=item, queue_mode=False, plan=plan, workspace_info={}
        )
    assert len(enqueued) == 1 and enqueued[0].item_id == item.item_id


@pytest.mark.parametrize("action", ["cancel", "backup", "overwrite"])
def test_sta_alone_obeys_existing_result_decision(tmp_path, action):
    sta = tmp_path / "Model.sta"
    sta.write_bytes(b"previous status")
    probed = []

    def decide(name, path, queued):
        probed.append((name, path, queued))
        return action

    host = SimpleNamespace(ask_existing_odb_action=decide, append_history=lambda message: None,
                           queue_active=True, queue_stop_requested=False)
    item = QueueItem(job_name="Model")
    controller = JobController(host)
    options = SubmitOptions(inp_file=str(tmp_path / "source.inp"), job_name="Model")
    allowed, _, result = controller.handle_existing_job_results(options, str(tmp_path), item, queue_mode=True)
    assert probed == [("Model", sta, True)]
    assert allowed is (action != "cancel")
    assert result["action"] == action
    if action == "cancel":
        assert item.status == STATUS_CANCELED and not host.queue_active and host.queue_stop_requested
        assert sta.read_bytes() == b"previous status"
    elif action == "backup":
        assert not sta.exists() and Path(result["sta"]).read_bytes() == b"previous status"
    else:
        assert not sta.exists() and result["sta"] == str(sta)


@pytest.mark.parametrize("obstacle", ["lock", "directory", "dangling", "lock_during_decision"])
def test_unsafe_existing_result_prevents_launch(tmp_path, monkeypatch, obstacle):
    sta = tmp_path / "Model.sta"
    lock = tmp_path / "Model.lck"
    if obstacle == "directory":
        sta.mkdir()
    elif obstacle == "dangling":
        try:
            sta.symlink_to(tmp_path / "missing")
        except OSError:
            import _winapi

            # Junctions also exercise broken reparse points without symlink privileges.
            target = tmp_path / "empty"
            target.mkdir()
            _winapi.CreateJunction(str(target), str(sta))
            target.rmdir()
    else:
        sta.write_bytes(b"preserve this file")
    if obstacle == "lock":
        lock.touch()
    decisions = []

    def decide(*args):
        decisions.append(args)
        lock.touch()
        return "overwrite"

    host = SimpleNamespace(ask_existing_odb_action=decide, append_history=lambda message: None)
    controller = JobController(host)
    alerts = []
    monkeypatch.setattr(controller, "_show_existing_lck_warning", alerts.append)
    monkeypatch.setattr(controller, "_show_existing_result_error", alerts.append)
    item = QueueItem(job_name="Model")
    options = SubmitOptions(inp_file=str(tmp_path / "source.inp"), job_name="Model")
    allowed, _, _ = controller.handle_existing_job_results(options, str(tmp_path), item)
    assert not allowed and item.status == STATUS_FAILED and len(alerts) == 1
    assert len(decisions) == int(obstacle == "lock_during_decision")
    if obstacle == "directory":
        assert sta.is_dir()
    elif obstacle == "dangling":
        assert (sta.is_symlink() or sta.is_junction()) and not sta.exists()
    else:
        assert sta.read_bytes() == b"preserve this file"


class JobOrchestrationInterfaceTests(unittest.TestCase):
    def test_finish_callbacks_forward_all_arguments_explicitly(self):
        calls = []
        host = SimpleNamespace(
            inspect_finished_job=lambda job_key: ("完成", job_key),
            notify_job_finished=lambda run, status, detail="": calls.append((run, status, detail)),
        )
        controller = JobController(host)
        run = {"job_name": "demo"}

        self.assertEqual(controller.inspect_finished_job("run-key"), ("完成", "run-key"))
        controller.notify_job_finished(run, "完成", "计算完成")

        self.assertEqual(calls, [(run, "完成", "计算完成")])

    def test_controller_has_no_reflective_forwarding_magic(self):
        self.assertNotIn("__getattr__", JobController.__dict__)
        self.assertNotIn("__setattr__", JobController.__dict__)


if __name__ == "__main__":
    unittest.main()
