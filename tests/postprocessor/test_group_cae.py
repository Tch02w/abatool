"""Keep a CAE only for its original model and only while the whole group fits."""

import threading
from contextlib import nullcontext

import pytest

from modules.postprocessor import postprocess_execution as execution
from modules.postprocessor.member_cae import IdleMemberCae
from modules.postprocessor.parallel_activity import ParallelActivity, dispatch
from modules.postprocessor.process_runner import ProcessCancelled
from modules.postprocessor.runner_parallel import MultiProcessController


class Session:
    def __init__(self):
        self.closed = threading.Event()
        self.busy = False
        self.started = True

    @property
    def active(self):
        return self.started and not self.closed.is_set()

    def close(self):
        assert not self.busy
        self.closed.set()


@pytest.mark.parametrize("reason", ["timeout", "resize"])
def test_release_while_sibling_waits_for_licence(monkeypatch, reason):
    sessions = {"slow": Session(), "fast": Session()}
    ctrl = MultiProcessController()
    activity = ctrl.activity = ParallelActivity(2, 2)
    activity.begin("预扫描", 2)
    messages = []
    parked = IdleMemberCae(
        sessions, activity, lambda path, text: messages.append((path, text))
    )
    monkeypatch.setattr(parked, "GRACE_SECONDS", 0.05 if reason == "timeout" else 60)
    slow_started = threading.Event()

    def scan(_, path):
        session = sessions[path]
        session.busy = True
        try:
            if path == "slow":
                slow_started.set()
                assert sessions["fast"].closed.wait(3), (
                    "idle CAE blocked a pending checkout"
                )
            else:
                assert slow_started.wait(3)
        finally:
            session.busy = False

    def receive(path, future):
        future.result()
        parked.park(path)
        if path == "fast" and reason == "resize":
            assert activity.resize(1, 1)

    dispatch(list(sessions), 2, ctrl, "test-scan", scan, receive, on_poll=parked.poll)
    assert not ctrl.cancel_requested
    assert messages[0][0] == "fast"
    assert ("等待同组" if reason == "timeout" else "调低") in messages[0][1]
    assert sessions["slow"].active == (reason == "timeout")
    assert activity.snapshot()["completed"] == 2
    activity.finish()


def test_live_reduction_protects_resumed_worker_and_ignores_cache_hit():
    activity = ParallelActivity(3, 3)
    sessions = {name: Session() for name in ("drawing", "pending", "cached")}
    sessions["cached"].started = False
    released = []
    idle = IdleMemberCae(sessions, activity, lambda name, _: released.append(name))
    for path in sessions:
        idle.park(path)
    idle.resume("drawing")
    sessions["drawing"].busy = True
    assert activity.resize(1, 1)
    assert idle.poll() is None
    assert released == ["pending"]
    assert sessions["drawing"].active
    assert not sessions["cached"].closed.is_set()
    activity.finish()


@pytest.mark.parametrize(
    "version,limit,fail",
    [
        ("2025", 2, None),
        ("2025", 1, None),
        ("2024", 2, None),
        ("2025", 2, ValueError),
        ("2025", 2, ProcessCancelled),
    ],
)
def test_run_owns_distinct_lazy_sessions_and_releases_on_failure(
    tmp_path, monkeypatch, version, limit, fail
):
    paths = tuple(tmp_path / f"{i}.odb" for i in range(2))
    plan = execution.PostprocessPlan(
        jobs={p: execution.PostprocessJob(p, "Step", "Step") for p in paths},
        groups=(execution.PostprocessGroup("id", "same group", paths),),
        options=execution.PostprocessOptions(
            "abaqus",
            tmp_path,
            limit,
            True,
            False,
            "element_cut",
            0,
            {"local_abaqus_release": version},
        ),
        source_identities={p: object() for p in paths},
    )
    monkeypatch.setattr(
        execution,
        "scan_folder",
        lambda *a, **kw: {"odbs": [{"path": str(p)} for p in paths]},
    )
    monkeypatch.setattr(execution, "job_scan_issues", lambda *a: [])
    owned = []

    def group(*args):
        bindings = args[-1]
        if version == "2025" and limit >= len(paths):
            assert set(bindings) == set(paths)
            assert len(set(bindings.values())) == len(paths)
            assert not any(session.active for session in bindings.values())
            for path, session in bindings.items():
                session._resources.callback(owned.append, path)
        else:
            assert not bindings
        if fail:
            raise fail("stop")
        return []

    monkeypatch.setattr(execution, "_execute_group", group)
    with pytest.raises(fail, match="stop") if fail else nullcontext():
        execution.execute_postprocess_plan(plan)
    assert owned == (list(reversed(paths)) if version == "2025" and limit >= 2 else [])
