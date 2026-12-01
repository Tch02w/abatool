import os

import pytest

from modules.submitter import local_workspace
from modules.submitter.local_job_execution import _prepare_workspace
from modules.submitter.models import QueueItem
from modules.submitter.workspace_prepare import (
    WorkspacePreparePlan,
    WorkspacePrepareTask,
    WorkspacePrepareWorker,
    execute_workspace_prepare,
)


def inputs(tmp_path):
    source, work = tmp_path / "source", tmp_path / "ssd/Child"
    source.mkdir()
    work.mkdir(parents=True)
    for name in ("Child.inp", "Parent.odb", "Parent.res"):
        (source / name).write_bytes(name.encode())
    item = QueueItem(job_name="Child", inp_path=str(source / "Child.inp"), oldjob_path=str(source / "Parent.odb"),
                     calculation_root_dir=str(work.parent), cores=1)
    return source, work, item


def prepare(frontend, source, work, item, policy="backup"):
    if frontend == "WinUI":
        return _prepare_workspace(item, policy=policy)
    local = local_workspace.plan_workspace(item) if frontend == "Qt direct" else None
    return execute_workspace_prepare(WorkspacePreparePlan(
        True, item.job_name, str(source / "Child.inp"), str(work), "Parent", str(source), local_plan=local,
    ))


@pytest.mark.parametrize("frontend", ["WinUI", "Qt direct", "Qt legacy"])
@pytest.mark.parametrize("filename", ["Child.inp", "Parent.odb", "Parent.res"])
def test_entire_family_checked_before_first_write_even_with_same_size_and_time(tmp_path, frontend, filename):
    source, work, item = inputs(tmp_path)
    original = tmp_path / "original"
    original.write_bytes(b"x" * (source / filename).stat().st_size)
    os.link(original, work / filename)
    timestamp = (source / filename).stat().st_mtime_ns
    os.utime(original, ns=(timestamp, timestamp))
    assert (work / filename).stat().st_mtime_ns == timestamp
    with pytest.raises(FileExistsError, match=filename):
        prepare(frontend, source, work, item)
    assert list(work.iterdir()) == [work / filename] and original.samefile(work / filename)
    assert original.read_bytes() == b"x" * len(filename)
    assert (source / filename).read_bytes() == filename.encode()


@pytest.mark.parametrize("policy", ["cancel", "overwrite"])
def test_existing_result_decision_never_authorizes_input_overwrite(tmp_path, policy):
    source, work, item = inputs(tmp_path)
    (work / "Parent.odb").write_bytes(b"original")
    with pytest.raises(FileExistsError, match="Parent.odb"):
        prepare("WinUI", source, work, item, policy)
    assert (work / "Parent.odb").read_bytes() == b"original"
    assert not (work / "Child.inp").exists()


@pytest.mark.parametrize("frontend", ["WinUI", "Qt direct", "Qt legacy"])
def test_equal_independent_files_are_streamed_once_and_reused_on_retry(tmp_path, monkeypatch, frontend):
    source, work, item = inputs(tmp_path)
    name = "Parent.odb"
    data = bytes(range(256)) * 16384
    (source / name).write_bytes(data)
    (work / name).write_bytes(data)
    original_id = (work / name).stat().st_ino
    assert not (source / name).samefile(work / name)
    real_compare = local_workspace._same_contents
    comparisons = []

    def count(source_file, target, *args):
        if source_file.name == name:
            comparisons.append(target)
        return real_compare(source_file, target, *args)

    monkeypatch.setattr(local_workspace, "_same_contents", count)
    result = prepare(frontend, source, work, item)
    if frontend.startswith("Qt"):
        assert result.copied_oldjob_files == (str(work / "Parent.res"),)
    result = prepare(frontend, source, work, item)
    if frontend.startswith("Qt"):
        assert result.copied_inp_path == "" and not result.copied_oldjob_files
    assert comparisons == [work / name, work / name]
    assert (work / name).stat().st_ino == original_id


@pytest.mark.parametrize("frontend", ["WinUI", "Qt legacy"])
@pytest.mark.parametrize("matching", [True, False])
def test_racing_exclusive_publication_never_replaces_the_winner(tmp_path, monkeypatch, frontend, matching):
    source, work, item = inputs(tmp_path)
    original = tmp_path / "concurrent-input"
    data = (source / "Child.inp").read_bytes() if matching else b"other"
    original.write_bytes(data)
    publish = local_workspace._publish_new

    def create_competing_destination(temporary, target):
        if target.name == "Child.inp":
            os.link(original, target)
        publish(temporary, target)

    monkeypatch.setattr(local_workspace, "_publish_new", create_competing_destination)
    if matching:
        result = prepare(frontend, source, work, item)
        if frontend.startswith("Qt"):
            assert result.copied_inp_path == ""
    else:
        with pytest.raises(FileExistsError, match="Child.inp"):
            prepare(frontend, source, work, item)
        assert not (work / "Parent.odb").exists()
    assert original.samefile(work / "Child.inp") and original.read_bytes() == data
    assert not list(work.glob(".*.tmp"))


@pytest.mark.parametrize("frontend", ["WinUI", "Qt direct", "Qt legacy"])
def test_orphan_restart_member_prevents_all_writes_but_unrelated_stem_is_allowed(tmp_path, frontend):
    source, work, item = inputs(tmp_path)
    stray = work / "PARENT.StT"
    stray.write_bytes(b"original")
    unrelated = work / "Parent2.stt"
    unrelated.write_bytes(b"other job")
    (source / "Parent.res").rename(source / "Parent.ReS")
    with pytest.raises(FileExistsError, match="PARENT.StT"):
        prepare(frontend, source, work, item)
    assert set(work.iterdir()) == {stray, unrelated} and stray.read_bytes() == b"original"
    stray.rename(tmp_path / "preserved")
    prepare(frontend, source, work, item)
    assert (work / "Parent.ReS").read_bytes() == b"Parent.res" and unrelated.read_bytes() == b"other job"


def test_legacy_qt_explicit_external_reference_does_not_stage_or_check_unrelated_local_family(tmp_path):
    source, work, item = inputs(tmp_path)
    dangling_member = work / "Parent.stt"
    dangling_member.write_bytes(b"not used by absolute oldjob")
    result = execute_workspace_prepare(WorkspacePreparePlan(
        True, item.job_name, item.inp_path, str(work), "Parent", str(source), copy_oldjob_dependencies=False,
    ))
    assert result.prepared_inp_path == str(work / "Child.inp") and not result.copied_oldjob_files
    assert set(work.iterdir()) == {work / "Child.inp", dangling_member}
    assert dangling_member.read_bytes() == b"not used by absolute oldjob"


def test_legacy_worker_reports_conflict_without_claiming_an_existing_input(tmp_path):
    source, work, item = inputs(tmp_path)
    (work / "Child.inp").write_bytes(b"Child.inp")
    (work / "Parent.res").write_bytes(b"original")
    task = WorkspacePrepareTask("proof", item.item_id, WorkspacePreparePlan(
        True, item.job_name, item.inp_path, str(work), "Parent", str(source),
    ))
    worker = WorkspacePrepareWorker(task)
    failures = []
    worker.failed.connect(lambda actual, message, copied: failures.append((actual, message, copied)))
    worker.run()
    assert len(failures) == 1 and failures[0][0] is task
    assert str(work / "Parent.res") in failures[0][1] and failures[0][2] == ""
    assert not (work / "Parent.odb").exists()


def test_cancelling_comparison_preserves_identical_target_and_does_not_begin_copying(tmp_path, monkeypatch):
    source, work, item = inputs(tmp_path)
    path = work / "Parent.odb"
    path.write_bytes((source / path.name).read_bytes())
    comparing = False
    original_compare = local_workspace._same_contents

    def compare(*args):
        nonlocal comparing
        comparing = True
        return original_compare(*args)

    monkeypatch.setattr(local_workspace, "_same_contents", compare)
    with pytest.raises(local_workspace.WorkspacePreparationCancelled):
        _prepare_workspace(item, cancelled=lambda: comparing)
    assert list(work.iterdir()) == [path] and path.read_bytes() == b"Parent.odb"
