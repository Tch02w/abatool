"""Exercise actual scan orchestration and HTTP polling with a surrogate ODB process."""

from __future__ import annotations

import json
from pathlib import Path
from threading import Event

import pytest

from modules.postprocessor import runner
from tests.control_plane.test_api import (
    api_request,
    json_response,
    running_control_plane,
)
from tests.control_plane.test_postprocessing_api import _scan_payload, _settings, _wait

OPERATIONS = "/api/v1/odb-postprocess-operations"


def sources(root, count):
    if root.resolve().drive.upper() == "C:":
        pytest.skip("需要非 C 盘测试目录")
    paths = []
    for n in range(count):
        path = root / str(n) / "same.odb"
        path.parent.mkdir()
        path.write_bytes(f"content-{n}".encode())
        paths.append(path.resolve())
    return paths


def start(runtime, root, paths, request="scan", workers=1):
    payload = dict(_scan_payload(root, paths[0], request), paths=list(map(str, paths)), parallelWorkers=workers)
    response = api_request(runtime, "/api/v1/odb-postprocess-scans", method="POST", payload=payload)
    assert response[0] == 202
    return json_response(response)["operationId"]


def paths_for(arguments):
    selection = Path(arguments[arguments.index("--selection") + 1])
    return Path(json.loads(selection.read_bytes())["paths"][0]), Path(arguments[arguments.index("--output") + 1])


def reply(path, report, error=""):
    runner.save_json(report, {"odbs": [{"path": str(path), "steps": [path.parent.name], "error": error}]})


def test_scan_details_distinguish_abaqus_cache_and_final_report(tmp_path, monkeypatch):
    paths = sources(tmp_path, 2)
    reading, saving, publishing = Event(), Event(), Event()
    release_jobs, release_report = Event(), Event()
    cache_write, report_write = runner.save_json_cache, runner.save_json

    def worker(args, *_):
        path, report = paths_for(args)
        if path == paths[1]:
            reading.set()
            assert release_jobs.wait(30)
        reply(path, report)

    def save_cache(*args, **kwargs):
        saving.set()
        assert release_jobs.wait(30)
        return cache_write(*args, **kwargs)

    def save_report(path, data):
        if "completed_count" in data:
            publishing.set()
            assert release_report.wait(30)
        return report_write(path, data)

    monkeypatch.setattr(runner, "run_process", worker)
    monkeypatch.setattr(runner, "save_json_cache", save_cache)
    monkeypatch.setattr(runner, "save_json", save_report)
    with running_control_plane(tmp_path, postprocess_settings_provider=_settings) as runtime:
        oid = start(runtime, tmp_path, paths, workers=2)
        try:
            assert reading.wait(30) and saving.wait(30)
            live = json_response(api_request(runtime, f"{OPERATIONS}/{oid}"))
            assert live["progress"]["phase"] != "等待执行"
            assert live["progress"]["scanDetail"] == "正在读取 1 项 · 正在核验或保存缓存 1 项"
            assert live["parallelism"]["stages"][0]["activeTasks"] == {"scanWorker": 1, "scanCacheWrite": 1}
            assert live["parallelism"]["completed"] == 0
            assert [x["status"] for x in live["scanChanges"]] == ["running", "running"]
            release_jobs.set()
            assert publishing.wait(30)
            finalizing = json_response(api_request(runtime, f"{OPERATIONS}/{oid}"))
            assert finalizing["status"] == "running" and finalizing["progress"]["percent"] == 99
            assert "发布结构报告" in finalizing["progress"]["scanDetail"]
            assert finalizing["parallelism"]["stages"][0]["activeTasks"] == {"scanPublish": 1}
        finally:
            release_jobs.set()
            release_report.set()
        done = _wait(runtime, oid)
        assert done["status"] == "succeeded" and "scanDetail" not in done["progress"]
        stage, = done["parallelism"]["stages"]
        assert not stage["activeTasks"]
        assert stage["taskMs"].keys() == {
            "scanIdentity", "scanLookup", "scanBeforeRead", "scanWorker", "scanValidate", "scanCacheWrite",
            "scanPublish", "sourceRecheck", "fileSync",
        }
        assert stage["queueWaitMs"] >= 0
        assert any("结构读取用时" in line and "Abaqus 读取" in line for line in done["logs"])
        assert any("ODB 来源复核" in line and "磁盘同步" in line for line in done["logs"])
        for n in (1, 2):
            warm = _wait(runtime, start(runtime, tmp_path, paths, f"warm-{n}"))
            stage, = warm["parallelism"]["stages"]
            assert warm["status"] == "succeeded" and stage["cacheHits"] == 2
            assert "scanWorker" not in stage["taskMs"] and "scanCacheWrite" not in stage["taskMs"]
            assert "sourceRecheck" in stage["taskMs"] and "scanBeforeRead" not in stage["taskMs"]
            assert ("fileSync" in stage["taskMs"]) == (n == 1)
            assert any("保留原文件" in line for line in warm["logs"]) == (n == 2)


@pytest.mark.parametrize(("data", "still", "gif", "quick"), [
    (["RF3", "U3"], [], [], True),
    (["H_CFN3"], [], [], True),
    (["RF3", "U3", "H_CFN3", "LOAD_SHARING"], [], [], False),
    (["UR2", "H_CFSM", "RM1"], [], [], True),
    (["U3"], ["PILE_U_MAG"], [], False),
    (["RF3"], [], ["PILE_CON_S_MISES"], False),
    (["U3", "AXIAL"], [], [], False),
    (["PILE_U_MAG"], [], [], False),
    (["FULL"], [], [], False),
])
def test_structure_scope_depends_on_all_output_columns(tmp_path, monkeypatch, data, still, gif, quick):
    path, = sources(tmp_path, 1)
    modes = []

    def worker(args, *_):
        _, out = paths_for(args)
        assert "--assembly-only" not in args
        modes.append("--parameters-only" in args)
        catalog = {"scope": "parameters"} if modes[-1] else {"schemaVersion": 1}
        runner.save_json(out, {"odbs": [{"path": str(path), "steps": ["Load"], "structure_catalog": catalog}]})

    monkeypatch.setattr(runner, "run_process", worker)
    with running_control_plane(tmp_path, postprocess_settings_provider=_settings) as runtime:
        def create(**options):
            payload = dict(_scan_payload(tmp_path, path), **options)
            return api_request(runtime, "/api/v1/odb-postprocess-scans", method="POST", payload=payload)

        selection = {"data": data, "staticFields": still, "animationFields": gif}
        response = create(outputSelection=selection)
        assert response[0] == 202
        final = _wait(runtime, json_response(response)["operationId"])
        assert final["status"] == "succeeded"
        assert final["request"]["outputSelection"]["data"] == sorted(data)
        item, = final["result"]["items"]
        assert (item["structureCatalog"].get("scope") == "parameters") == quick
        assert item["suggested"]["startStep"] == "Load"
        assert create()[0] == 409
        assert create(outputSelection=dict(selection, data=["invalid"]))[0] == 400
        assert modes == [quick]


def test_parameter_scan_is_opt_in_for_plots_and_full_output(tmp_path, monkeypatch):
    path, = sources(tmp_path, 1)
    modes = []

    def worker(args, *_):
        _, report = paths_for(args)
        counts = "--frame-counts" in args
        quick = "--parameters-only" in args
        assert "--assembly-only" not in args
        modes.append((quick, counts))
        catalog = {"schemaVersion": 1}
        if quick:
            catalog["scope"] = "parameters"
        if counts:
            catalog.update(frameAvailability="counts_only", steps=[{"name": "A", "frameCount": 5}])
        runner.save_json(report, {"odbs": [{
            "path": str(path), "steps": ["A"], "step_details": [{"name": "A", "frame_count": 5}],
            "structure_catalog": catalog,
        }]})

    monkeypatch.setattr(runner, "run_process", worker)
    with running_control_plane(tmp_path, postprocess_settings_provider=_settings) as runtime:
        def create(key, **options):
            payload = dict(_scan_payload(tmp_path, path, key), forceRescan=True, **options)
            return api_request(runtime, "/api/v1/odb-postprocess-scans", method="POST", payload=payload)

        channels = {"data": ["U3"], "staticFields": [], "animationFields": []}
        plot = dict(channels, staticFields=["PILE_U_MAG"], animationFields=["PILE_CON_S_MISES"])
        editor = {"parametersOnly": True, "acceptFrameCounts": True}
        for key, options, mode in [
            ("counts", {"outputSelection": channels, "acceptFrameCounts": True}, (True, True)),
            ("legacy", {"outputSelection": channels}, (True, False)),
            ("explicit", {"outputSelection": channels, "acceptFrameCounts": False}, (True, False)),
            ("all", {"acceptFrameCounts": True}, (False, False)),
            ("plot", {"acceptFrameCounts": True, "outputSelection": plot}, (False, False)),
            ("default", editor, (True, True)),
            ("images", dict(editor, outputSelection=plot), (True, True)),
            ("timed", {"parametersOnly": True, "outputSelection": plot}, (True, False)),
            ("full", dict(editor, outputSelection=dict(channels, data=["FULL"])), (True, True)),
            ("engineering", dict(editor, outputSelection=dict(channels, data=["AXIAL"])), (True, True)),
            ("browse", {}, (False, False)),
        ]:
            response = create(key, **options)
            assert response[0] == 202
            final = _wait(runtime, json_response(response)["operationId"])
            assert final["status"] == "succeeded"
            catalog = final["result"]["items"][0]["structureCatalog"]
            assert final["request"].get("parametersOnly", False) == options.get("parametersOnly", False)
            assert modes[-1] == mode
            assert (catalog.get("scope") == "parameters", "frameAvailability" in catalog) == mode
            assert final["result"]["items"][0]["suggested"]["startStep"] == "A"
        assert create("images", outputSelection=plot, acceptFrameCounts=True)[0] == 409
        assert create("counts", outputSelection=channels)[0] == 409
        assert create("bad", outputSelection=channels, acceptFrameCounts=1)[0] == 400
        assert create("bad-parameters", parametersOnly="true")[0] == 400
        assert create("bad-selection", **editor, outputSelection=dict(plot, data=["unknown"]))[0] == 400
        assert len(modes) == 11


def test_assembly_opt_in_reuses_only_sufficient_catalogs(tmp_path, monkeypatch):
    path, = sources(tmp_path, 1)
    seen = []

    def worker(args, *_):
        _, report = paths_for(args)
        assert "--frame-counts" in args and "--parameters-only" in args
        scope = "assembly" if "--assembly-only" in args else "parameters"
        seen.append(scope)
        runner.save_json(report, {"odbs": [{
            "path": str(path), "steps": ["Load"], "step_details": [{"name": "Load", "frame_count": 2}],
            "assembly_node_sets": ["SET-LOAD"], "assembly_element_sets": ["SET-PILE"],
            "set_details": {"SET-LOAD": {"node_count": 1}, "SET-PILE": {"element_count": 6}},
            "structure_catalog": {
                "schemaVersion": 1, "scope": scope, "frameAvailability": "counts_only",
                "steps": [{"name": "Load", "frameCount": 2}],
                "regions": [
                    {"scope": "assembly", "kind": "node_set", "name": "SET-LOAD", "nodeCount": 1},
                    {"scope": "assembly", "kind": "element_set", "name": "SET-PILE", "elementCount": 6},
                ],
            },
        }]})

    monkeypatch.setattr(runner, "run_process", worker)
    channels = {"data": ["RF3", "U3"], "staticFields": [], "animationFields": []}
    plots = dict(channels, staticFields=["PILE_U_MAG"], animationFields=["SOIL_S33_XZ"])
    with running_control_plane(tmp_path, postprocess_settings_provider=_settings) as runtime:
        def create(key, selection, **options):
            payload = dict(_scan_payload(tmp_path, path, key), outputSelection=selection, forceRescan=False,
                           parametersOnly=True, acceptFrameCounts=True, acceptAssemblyCounts=True)
            payload.update(options)
            return api_request(runtime, "/api/v1/odb-postprocess-scans", method="POST", payload=payload)

        def check(key, selection, scope, hits, **options):
            response = create(key, selection, **options)
            assert response[0] == 202
            op = _wait(runtime, json_response(response)["operationId"])
            assert op["status"] == "succeeded"
            assert op["request"].get("acceptAssemblyCounts", False) == options.get("acceptAssemblyCounts", True)
            assert op["result"]["cacheHits"] == hits
            item, = op["result"]["items"]
            assert item["structureCatalog"]["scope"] == scope
            assert item["suggested"]["loadSet"] == "SET-LOAD"
            assert item["suggested"]["pileDisplaySet"] == "SET-PILE"
            assert op["scanChanges"][-1]["item"]["structureCatalog"] == item["structureCatalog"]

        check("data", channels, "assembly", 0)
        check("plots", plots, "assembly", 1)
        assert create("plots", plots, acceptAssemblyCounts=False)[0] == 409
        assert create("wrong", plots, acceptAssemblyCounts="true")[0] == 400
        check("bars", dict(plots, data=["REBAR"]), "parameters", 0)
        check("rich", plots, "parameters", 1)
        check("rescan", plots, "assembly", 0, forceRescan=True)
        check("old", plots, "parameters", 0, acceptAssemblyCounts=False, forceRescan=True)
        check("without-editor", channels, "parameters", 0, parametersOnly=False, forceRescan=True)
        assert seen == ["assembly", "parameters", "assembly", "parameters", "parameters"]


def test_incremental_scan_same_filename_uses_paths_and_verified_cache(tmp_path, monkeypatch):
    files = sources(tmp_path, 3)
    started, release = Event(), Event()
    calls = []

    def worker(args, cwd, log, controller):
        path, report = paths_for(args)
        calls.append(path)
        if path == files[1]:
            log("SCAN_DONE|9|10|same.odb")
            started.set()
            assert release.wait(10)
        reply(path, report, "missing field" if path == files[1] else "")

    monkeypatch.setattr(runner, "run_process", worker)
    monkeypatch.setattr("modules.control_plane.postprocessing.MAX_OPERATION_LOG_LINES", 1)
    with running_control_plane(tmp_path, postprocess_settings_provider=_settings) as runtime:
        oid = start(runtime, tmp_path, files)
        url = f"{OPERATIONS}/{oid}"
        try:
            assert started.wait(10)
            first = json_response(api_request(runtime, url))
            a, b = first["scanChanges"]
            assert a["status"] == "succeeded" and a["path"] == str(files[0])
            assert a["item"]["suggested"]["startStep"] == "0"
            assert b["status"] == "running" and b["path"] == str(files[1])
            assert first["progress"]["phase"] == f"已返回 1/3 项 · 最近返回 {files[0].name}"
            cursor = first["scanSequence"]
            assert a["sequence"] < b["sequence"] == cursor
            active = json_response(api_request(runtime, OPERATIONS + "?activeOnly=true"))["operations"][0]
            assert active["scanSequence"] == cursor and "scanChanges" not in active
            assert json_response(api_request(runtime, f"{url}?afterScanSequence={cursor}"))["scanChanges"] == []
            assert json_response(api_request(runtime, f"{url}?afterScanSequence=0"))["scanChanges"] == [a, b]
            assert len(first["logs"]) == 1 and first["logOffset"] > 0
        finally:
            release.set()
        final = _wait(runtime, oid)
        assert final["status"] == "succeeded"
        assert [item["path"] for item in final["result"]["items"]] == list(map(str, files))
        delta = json_response(api_request(runtime, f"{url}?afterScanSequence={cursor}"))
        failed, complete = delta["scanChanges"]
        assert cursor < failed["sequence"] < complete["sequence"] == delta["scanSequence"]
        assert failed["status"] == "failed" and failed["item"]["error"] == "missing field"
        assert complete["item"]["suggested"]["startStep"] == "2"
        assert [a, failed, complete] == final["scanChanges"]
    with running_control_plane(tmp_path, postprocess_settings_provider=_settings) as runtime:
        resumed = _wait(runtime, start(runtime, tmp_path, files, "retry"))
        assert resumed["result"]["cacheHits"] == 2
        assert [item["status"] for item in resumed["scanChanges"]] == ["cached", "cached", "failed"]
        assert calls == files + [files[1]]


@pytest.mark.parametrize("failure", ["worker", "cancel", "source"])
def test_failed_or_cancelled_scan_preserves_only_verified_rows(tmp_path, monkeypatch, failure):
    files = sources(tmp_path, 10)
    started, release = Event(), Event()
    calls = []
    submitted = []
    original = runner.ThreadPoolExecutor.submit

    def submit(pool, fn, *args, **kwargs):
        if fn.__name__ == "scan_one":
            submitted.append(args[-1])
        return original(pool, fn, *args, **kwargs)

    def worker(args, cwd, log, controller):
        path, report = paths_for(args)
        calls.append(path)
        if path == files[1]:
            started.set()
            assert release.wait(10)
            if failure == "worker":
                raise RuntimeError("worker stopped")
            if failure == "cancel":
                assert controller.cancel_requested
                raise runner.ProcessCancelled("cancelled")
            files[0].write_bytes(b"new source")
        reply(path, report)

    monkeypatch.setattr(runner.ThreadPoolExecutor, "submit", submit)
    monkeypatch.setattr(runner, "run_process", worker)
    with running_control_plane(tmp_path, postprocess_settings_provider=_settings) as runtime:
        oid = start(runtime, tmp_path, files)
        try:
            assert started.wait(10)
            if failure == "cancel":
                api_request(runtime, f"{OPERATIONS}/{oid}/cancel", method="POST")
        finally:
            release.set()
        # The source-change case writes and rechecks all ten files on the project drive.
        final = _wait(runtime, oid, timeout=30)
        assert final["status"] == ("cancelled" if failure == "cancel" else "failed")
        assert not (tmp_path / "cache/scan_report.json").exists()
        if failure != "source":
            assert submitted == files[:2] and calls == files[:2]
        changes = {x["path"]: x for x in final["scanChanges"]}
        assert len(changes) == len(files)
        if failure == "source":
            assert changes[str(files[0])]["status"] == "failed"
            assert not changes[str(files[0])].get("item")
            assert changes[str(files[1])]["status"] == "succeeded"
        else:
            assert changes[str(files[0])]["item"]["suggested"]["startStep"] == "0"
            assert changes[str(files[1])]["status"] == ("cancelled" if failure == "cancel" else "failed")
            assert all(changes[str(p)]["status"] == "cancelled" for p in files[2:])
        assert json_response(api_request(runtime, f"{OPERATIONS}/{oid}"))["scanChanges"] == final["scanChanges"]


def test_scan_cursor_requires_valid_nonnegative_known_version(tmp_path, monkeypatch):
    files = sources(tmp_path, 1)
    monkeypatch.setattr(runner, "run_process", lambda args, *_: reply(*paths_for(args)))
    with running_control_plane(tmp_path, postprocess_settings_provider=_settings) as runtime:
        oid = start(runtime, tmp_path, files)
        _wait(runtime, oid)
        for args in ["", "-1", "0&afterScanSequence=1", "888", "0&unrelated=1", "xyz", "9" * 100]:
            response = api_request(runtime, f"{OPERATIONS}/{oid}?afterScanSequence={args}")
            assert response[0] == 400


def test_parallel_failure_during_completion_stops_refill_and_rechecks_rows(tmp_path, monkeypatch):
    files = sources(tmp_path, 6)
    second_started, first_reported, second_failed = Event(), Event(), Event()
    submitted = []
    submit = runner.ThreadPoolExecutor.submit

    def observe_submit(pool, fn, *args):
        future = submit(pool, fn, *args)
        submitted.append(args[-1])
        if args[-1] == files[1]:
            future.add_done_callback(lambda _: second_failed.set())
        return future

    def worker(args, *_):
        path, report = paths_for(args)
        if path == files[0]:
            assert second_started.wait(10)
        elif path == files[1]:
            second_started.set()
            assert first_reported.wait(10)
            files[0].write_bytes(b"changed after first verification")
            raise RuntimeError("worker stopped")
        reply(path, report)

    changes = {}

    def report(path, status, message, item):
        changes[path] = (status, item)
        if path == files[0] and status == "succeeded":
            first_reported.set()
            assert second_failed.wait(10)

    monkeypatch.setattr(runner, "logical_cpu_count", lambda: 2)
    monkeypatch.setattr(runner.ThreadPoolExecutor, "submit", observe_submit)
    monkeypatch.setattr(runner, "run_process", worker)
    with pytest.raises(RuntimeError, match="worker stopped"):
        runner.scan_folder(
            "unused", tmp_path, tmp_path / "cache", selected_paths=files, parallel_workers=2,
            scan_event=report, controller=runner.MultiProcessController(),
        )
    assert submitted == files[:2]
    assert changes == {files[0]: ("failed", None), files[1]: ("failed", None)}
    assert not (tmp_path / "cache/scan_report.json").exists()


def test_unreadable_source_does_not_block_other_rows(tmp_path, monkeypatch):
    files = sources(tmp_path, 3)
    capture = runner.capture_odb_identity

    def change(path):
        if path == files[1]:
            raise PermissionError("no access")
        return capture(path)

    monkeypatch.setattr(runner, "capture_odb_identity", change)
    monkeypatch.setattr(runner, "run_process", lambda args, *_: reply(*paths_for(args)))
    with running_control_plane(tmp_path, postprocess_settings_provider=_settings) as runtime:
        final = _wait(runtime, start(runtime, tmp_path, files))
        assert final["status"] == "failed"
        changes = {row["path"]: row for row in final["scanChanges"]}
        assert "no access" in changes[str(files[1])]["message"]
        assert [changes[str(path)]["status"] for path in files] == ["succeeded", "failed", "succeeded"]
        assert not (tmp_path / "cache/scan_report.json").exists()
