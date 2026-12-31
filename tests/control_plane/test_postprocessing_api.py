from __future__ import annotations

import threading
import time
from pathlib import Path

import pytest

from modules.control_plane.events import EventStore
from modules.control_plane.postprocessing import (
    PostprocessOperationManager,
    PostprocessScanRequest,
)
from modules.postprocessor.process_runner import ProcessCancelled
from tests.control_plane.test_api import (
    api_request,
    json_response,
    running_control_plane,
    sse_data,
)


def test_cancelling_scan_rejects_late_success_but_invalidates_changed_sources(tmp_path):
    started, release = threading.Event(), threading.Event()

    def scanner(request, progress, log, controller):
        progress(30, "读取中")
        started.set()
        assert release.wait(10)
        progress(100, "迟到的进度")
        return {"items": []}

    manager = PostprocessOperationManager(EventStore(), scan_runner=scanner)
    paths = tuple(tmp_path / name for name in ("verified", "pending", "changed"))
    try:
        oid = manager.create_scan(PostprocessScanRequest("test", tmp_path, paths, 1, False))["operationId"]
        assert started.wait(5)
        manager._on_scan_change(oid, paths[0], "succeeded", "已读取", {"steps": ["A"]})
        manager._on_scan_change(oid, paths[1], "running", "读取中", None)
        manager._on_scan_change(oid, paths[2], "cached", "已核对", {"steps": ["B"]})
        stopping = manager.cancel(oid)
        assert stopping["status"] == "cancelling" and "正在停止" in stopping["progress"]["phase"]
        manager._on_scan_change(oid, paths[1], "succeeded", "迟到的成功", {})
        manager._on_scan_change(oid, paths[2], "failed", "源已变化", None)
        release.set()
        manager._executor.submit(lambda: None).result(timeout=5)
        final = manager.get(oid)
        assert final["status"] == "cancelled" and final["progress"]["percent"] == 30
        rows = {r["path"]: r for r in final["scanChanges"]}
        assert [rows[str(p)]["status"] for p in paths] == ["succeeded", "cancelled", "failed"]
        assert "item" not in rows[str(paths[2])] and final["result"] is None
    finally:
        release.set()
        manager.close()


def test_completed_and_prestart_cancelled_scans_release_futures_but_keep_results(tmp_path):
    started, release = threading.Event(), threading.Event()

    def scanner(request, progress, log, controller):
        started.set()
        assert release.wait(10)
        return {"key": request.client_request_id}

    manager = PostprocessOperationManager(EventStore(), scan_runner=scanner)
    requests = [PostprocessScanRequest(name, tmp_path, (tmp_path / name,), 1, False) for name in ("a", "b")]
    try:
        first = manager.create_scan(requests[0])["operationId"]
        assert started.wait(5)
        second = manager.create_scan(requests[1])["operationId"]
        assert manager.cancel(second)["status"] == "cancelled"
        assert set(manager._futures) == {first}
        assert not manager.prepare_shutdown(reserve=False)["safeToStop"]
        release.set()
        # A barrier on the single worker ensures its completion callbacks ran.
        manager._executor.submit(lambda: None).result(timeout=5)
        assert not manager._futures
        assert manager.get(first)["result"] == {"key": "a"}
        for request, oid in zip(requests, (first, second), strict=True):
            assert manager.create_scan(request) == manager.get(oid)
        assert manager.prepare_shutdown(reserve=False)["safeToStop"]
    finally:
        release.set()
        manager.close()


def _settings() -> tuple[str, str, dict]:
    return (
        "abaqus",
        "2025",
        {
            "abaqus_command": "abaqus",
            "local_abaqus_release": "2025",
            "animation_fps": 5,
            "export_white_background_png": True,
            "export_transparent_background_png": True,
        },
    )


def _wait(runtime, operation_id: str, timeout: float = 5.0) -> dict:
    deadline = time.monotonic() + timeout
    latest = None
    while time.monotonic() < deadline:
        response = api_request(
            runtime,
            f"/api/v1/odb-postprocess-operations/{operation_id}",
        )
        assert response[0] == 200
        latest = json_response(response)
        if latest["status"] in {"succeeded", "cancelled", "failed"}:
            return latest
        time.sleep(0.01)
    raise AssertionError(f"ODB postprocess operation timed out: {latest}")


def _scan_payload(root: Path, odb: Path, request_id: str = "scan-1") -> dict:
    return {
        "schemaVersion": 1,
        "clientRequestId": request_id,
        "root": str(root),
        "paths": [str(odb)],
        "parallelWorkers": 2,
        "forceRescan": False,
    }


def _run_payload(root: Path, odb: Path, request_id: str = "run-1") -> dict:
    return {
        "schemaVersion": 1,
        "clientRequestId": request_id,
        "root": str(root),
        "parallelWorkers": 2,
        "forceRescan": False,
        "fullTimehistoryFreebody": False,
        "rebarMethod": "element_cut",
        "expectedLongitudinalRebarCount": 0,
        "imageSizeUnit": "px",
        "imageWidth": 1500,
        "imageHeight": 1000,
        "exportWhiteBackgroundPng": True,
        "exportTransparentBackgroundPng": True,
        "animationFps": 5,
        "rebarCutToleranceMm": 0.0001,
        "jobs": [
            {
                "path": str(odb),
                "startStep": "Load-1",
                "endStep": "Load-2",
                "frameMode": "auto",
                "manualSequenceExpression": "",
                "loadDirection": "1+3",
                "loadSet": "SET-LOAD",
                "pileType": "RC",
                "pileDisplaySet": "SET-PILE",
                "pileConcreteSet": "SET-PILE_CON",
                "pileSteelSet": "",
                "soilSet": "SET-SOIL_CUT",
                "rebarSet": "SET-REBAR",
                "longitudinalMaterial": "HRB400",
                "rebarDiameterMm": 32.0,
                "prefractureSequenceIndex": -1,
            }
        ],
        "groups": [
            {
                "id": "group-1",
                "name": "对比组 A",
                "members": [str(odb)],
                "standalone": False,
                "legendOverrides": {},
            }
        ],
    }


def test_postprocess_scan_is_async_idempotent_and_returns_editable_defaults(
    tmp_path: Path, monkeypatch,
) -> None:
    monkeypatch.setattr("modules.control_plane.postprocessing.MAX_OPERATION_LOG_LINES", 1)
    root = tmp_path / "odbs"
    root.mkdir()
    odb = root / "GJA-18-U2D-V1D-R.odb"
    odb.write_bytes(b"odb")
    calls = []

    def scanner(request, progress, log, controller):
        calls.append(request)
        assert not controller.cancel_requested
        progress(60, "正在读取 ODB 结构")
        log("SCAN_START")
        log("SCAN_DONE|1|1|GJA-18-U2D-V1D-R.odb")
        return {
            "root": str(root),
            "count": 1,
            "cacheHits": 0,
            "parallelWorkers": 1,
            "items": [
                {
                    "path": str(odb),
                    "name": odb.name,
                    "error": "",
                    "steps": ["Load-1", "Load-2"],
                    "assemblyNodeSets": ["SET-LOAD"],
                    "assemblyElementSets": ["SET-PILE", "SET-REBAR"],
                    "fieldOutputs": ["S", "U"],
                    "historyOutputDetails": [],
                    "setDetails": {},
                    "contentFingerprint": "fingerprint",
                    "suggested": {"loadDirection": "1+3"},
                    "nameMetadata": {"condition": "U2D_V1D"},
                }
            ],
        }

    with running_control_plane(
        tmp_path,
        postprocess_scan_runner=scanner,
        postprocess_settings_provider=_settings,
    ) as runtime:
        first = api_request(
            runtime,
            "/api/v1/odb-postprocess-scans",
            method="POST",
            payload=_scan_payload(root, odb),
        )
        second = api_request(
            runtime,
            "/api/v1/odb-postprocess-scans",
            method="POST",
            payload=_scan_payload(root, odb),
        )
        assert first[0] == second[0] == 202
        accepted = json_response(first)
        assert json_response(second)["operationId"] == accepted["operationId"]

        final = _wait(runtime, accepted["operationId"])
        assert final["status"] == "succeeded"
        assert final["kind"] == "odb.postprocess.scan"
        assert final["result"]["items"][0]["suggested"]["loadDirection"] == "1+3"
        assert final["logs"] == ["SCAN_DONE|1|1|GJA-18-U2D-V1D-R.odb"]
        events = sse_data(api_request(runtime, "/api/v1/events?after=0")[2])
        log_events = [e for e in events if e["aggregateId"] == final["operationId"] and e["kind"].endswith(".log")]
        assert final["logTimestamps"] == [log_events[-1]["occurredAt"]]
        assert final["logOffset"] == 1
        assert len(calls) == 1


@pytest.mark.parametrize("duration", [None, 3.25])
def test_postprocess_run_preserves_group_plan_and_reports_outputs(tmp_path: Path, duration) -> None:
    root = tmp_path / "odbs"
    root.mkdir()
    odb = root / "case.odb"
    odb.write_bytes(b"odb")
    calls = []

    def runner(plan, progress, log, controller):
        calls.append(plan)
        assert plan.groups[0].name == "对比组 A"
        assert plan.options.settings["animation_fps"] == 5
        assert plan.options.settings.get("animation_duration_seconds") == duration
        assert plan.jobs[odb.resolve()].load_set == "SET-LOAD"
        assert not controller.cancel_requested
        progress(80, "正在渲染云图")
        log("INDEX_INCREMENTAL|result")
        return {
            "batchId": plan.batch_id,
            "resultRoots": [str(root / "AbaqusODBPostProcessor_Results")],
            "outputCount": 1,
            "outputs": [str(root / "result")],
            "groups": [],
        }

    with running_control_plane(
        tmp_path,
        postprocess_run_runner=runner,
        postprocess_settings_provider=_settings,
    ) as runtime:
        payload = _run_payload(root, odb)
        if duration is not None:
            payload["animationDurationSeconds"] = duration
        accepted = json_response(
            api_request(
                runtime,
                "/api/v1/odb-postprocess-operations",
                method="POST",
                payload=payload,
            )
        )
        final = _wait(runtime, accepted["operationId"])
        assert final["status"] == "succeeded"
        assert final["kind"] == "odb.postprocess.run"
        assert final["result"]["outputCount"] == 1
        assert final["request"]["groupCount"] == 1
        assert len(calls) == 1

        history = json_response(
            api_request(runtime, "/api/v1/odb-postprocess-operations")
        )
        assert [item["operationId"] for item in history["operations"]] == [
            accepted["operationId"]
        ]


def test_last_frame_keeps_distinct_request_identity_and_ignores_hidden_fields(tmp_path):
    from modules.postprocessor.postprocess_execution import _job_payload

    if tmp_path.drive.upper() == "C:":
        pytest.skip("需要非 C 盘测试目录")
    odb = tmp_path / "input.odb"
    odb.write_bytes(b"synthetic")
    seen = []

    def run(plan, *args):
        seen.append(_job_payload(plan.jobs[odb], tmp_path, plan.options, plan.groups[0].name))
        return {"outputCount": 0, "outputs": [], "groups": [], "resultRoots": []}

    url = "/api/v1/odb-postprocess-operations"
    with running_control_plane(tmp_path, postprocess_run_runner=run, postprocess_settings_provider=_settings) as runtime:
        request = _run_payload(tmp_path, odb, "verify-last")
        request["jobs"][0].update(frameMode="last", manualSequenceExpression="99", prefractureSequenceIndex=88)
        response = api_request(runtime, url, method="POST", payload=request)
        assert response[0] == 202
        oid = json_response(response)["operationId"]
        assert _wait(runtime, oid)["status"] == "succeeded"
        assert json_response(api_request(runtime, url, method="POST", payload=request))["operationId"] == oid
        request["jobs"][0]["frameMode"] = "auto"
        assert api_request(runtime, url, method="POST", payload=request)[0] == 409
    assert len(seen) == 1 and seen[0]["frame_mode"] == "last"
    assert seen[0]["manual_sequence_expression"] == "" and seen[0]["prefracture_sequence_index"] == -1


def test_soil_section_coordinate_reaches_job_and_history_without_changing_defaults(tmp_path):
    from modules.postprocessor.postprocess_execution import _job_payload

    if tmp_path.drive.upper() == "C:":
        pytest.skip("需要非 C 盘测试目录")
    odb = tmp_path / "input.odb"
    odb.write_bytes(b"synthetic")
    defaults = _settings()
    defaults[2]["soil_section_coordinate"] = 3.25
    seen = []

    def runner(plan, *args):
        job = _job_payload(plan.jobs[odb], tmp_path, plan.options, plan.groups[0].name)
        seen.append(job["settings"]["soil_section_coordinate"])
        return {"outputCount": 0, "outputs": [], "groups": [], "resultRoots": []}

    url = "/api/v1/odb-postprocess-operations"
    with running_control_plane(
        tmp_path, postprocess_run_runner=runner, postprocess_settings_provider=lambda: defaults
    ) as runtime:
        health = json_response(api_request(runtime, "/healthz"))
        assert "odb.postprocess.soil-section-coordinate-v1" in health["capabilities"]
        assert "odb.postprocess.assembly-counts-v1" in health["capabilities"]
        assert "odb.postprocess.last-frame-v1" in health["capabilities"]
        assert "odb.postprocess.contact-area-v1" in health["capabilities"]
        for value in (None, False, True, "0", {}, [], float("nan"), float("inf"), -float("inf"), 10**400):
            request = dict(_run_payload(tmp_path, odb), soilSectionCoordinate=value)
            response = api_request(runtime, url, method="POST", payload=request)
            assert response[0] == 400
            error = json_response(response)["error"]
            assert error["code"] == "INVALID_POSTPROCESS_FIELD"
            assert error["details"]["field"] == "soilSectionCoordinate"
        assert not seen
        for i, value in enumerate((0, -7.25, 2.5e49, None)):
            request = _run_payload(tmp_path, odb, f"coord-{i}")
            if value is not None:
                request["soilSectionCoordinate"] = value
            response = api_request(runtime, url, method="POST", payload=request)
            assert response[0] == 202
            oid = json_response(response)["operationId"]
            final = _wait(runtime, oid)
            assert final["status"] == "succeeded"
            assert final["request"]["soilSectionCoordinate"] == (value if value is not None else 3.25)
            assert json_response(api_request(runtime, url, method="POST", payload=request))["operationId"] == oid
            changed = dict(request, soilSectionCoordinate=-5)
            assert api_request(runtime, url, method="POST", payload=changed)[0] == 409
        history = json_response(api_request(runtime, url))["operations"]
        assert {entry["request"]["clientRequestId"]: entry["request"]["soilSectionCoordinate"]
                for entry in history} == {f"coord-{i}": value for i, value in enumerate(seen)}
    assert seen == [0, -7.25, 2.5e49, 3.25]
    assert defaults[2]["soil_section_coordinate"] == 3.25


@pytest.mark.parametrize(("key", "attr"), [
    ("reuseMatchingGroupImages", "reuse_matching_group_images"),
    ("parallelFieldRendering", "parallel_field_rendering"),
])
def test_cross_group_image_reuse_requires_explicit_boolean(tmp_path, key, attr):
    odb = tmp_path / "input.odb"
    odb.write_bytes(b"fixture")
    received = []

    def runner(plan, *args):
        received.append(getattr(plan.options, attr))
        return {"outputCount": 0, "outputs": [], "groups": [], "resultRoots": []}

    url = "/api/v1/odb-postprocess-operations"
    with running_control_plane(tmp_path, postprocess_run_runner=runner, postprocess_settings_provider=_settings) as runtime:
        for i, option in enumerate((None, 1, "true", {}, [])):
            body = dict(_run_payload(tmp_path, odb, f"bad-{i}"), **{key: option})
            assert api_request(runtime, url, method="POST", payload=body)[0] == 400
        for i, option in enumerate(({}, {key: False}, {key: True})):
            body = dict(_run_payload(tmp_path, odb, f"allowed-{i}"), **option)
            accepted = json_response(api_request(runtime, url, method="POST", payload=body))
            final = _wait(runtime, accepted["operationId"])
            assert final["status"] == "succeeded"
            assert final["request"].get(key, False) is (i == 2)
    assert received == [False, False, True]


def test_optional_variable_selection_validated_before_launch(tmp_path):
    odb = tmp_path / "input.odb"
    odb.write_bytes(b"fixture")
    captured = []

    def runner(plan, *args):
        captured.append(plan.options.selection)
        return {"outputCount": 0, "outputs": [], "groups": [], "resultRoots": []}

    url = "/api/v1/odb-postprocess-operations"
    with running_control_plane(tmp_path, postprocess_run_runner=runner, postprocess_settings_provider=_settings) as runtime:
        request = _run_payload(tmp_path, odb)
        request.update(exportWhiteBackgroundPng=False, exportTransparentBackgroundPng=False)
        plan = {"data": ["U3", "RF3", "H_CAREA"], "staticFields": [], "animationFields": []}
        for choice, problem in (
            (dict(plan, data=[]), "INVALID_OUTPUT_SELECTION"),
            (dict(plan, data=["H_CAREA1"]), "INVALID_OUTPUT_SELECTION"),
            (dict(plan, data=["H_CAREAM"]), "INVALID_OUTPUT_SELECTION"),
            (dict(plan, animationFields=["H_CAREA"]), "INVALID_OUTPUT_SELECTION"),
            (dict(plan, staticFields=["U3"]), "INVALID_OUTPUT_SELECTION"),
            (dict(plan, staticFields=["PILE_U_MAG"]), "NO_IMAGE_OUTPUT"),
        ):
            request["outputSelection"] = choice
            response = api_request(runtime, url, method="POST", payload=request)
            assert response[0] == 400
            assert json_response(response)["error"]["code"] == problem
        request["outputSelection"] = plan
        response = api_request(runtime, url, method="POST", payload=request)
        assert response[0] == 202
        final = _wait(runtime, json_response(response)["operationId"])
        assert final["status"] == "succeeded"
        assert captured == [dict(plan, data=["H_CAREA", "RF3", "U3"])] == [final["request"]["outputSelection"]]
        request["clientRequestId"] = "incompatible-rebar"
        request["jobs"][0].update(reinforcementMode="none", rebarSet="", longitudinalMaterial="")
        request["outputSelection"] = dict(plan, data=["REBAR"])
        response = api_request(runtime, url, method="POST", payload=request)
        assert response[0] == 400
        assert json_response(response)["error"]["code"] == "INCOMPATIBLE_OUTPUT_SELECTION"
        assert len(captured) == 1


def test_unselected_rebar_does_not_block_a_mixed_request_or_change_the_job(tmp_path):
    odb = tmp_path / "case.odb"
    odb.write_bytes(b"fixture")
    captured = []

    def runner(plan, *args):
        captured.append(plan.jobs[odb.resolve()])
        return {"outputCount": 0, "outputs": [], "groups": [], "resultRoots": []}

    url = "/api/v1/odb-postprocess-operations"
    with running_control_plane(tmp_path, postprocess_run_runner=runner, postprocess_settings_provider=_settings) as runtime:
        request = _run_payload(tmp_path, odb)
        request["jobs"][0].update(rebarSet="", longitudinalMaterial="")
        plan = {"data": ["U3", "RF3"], "staticFields": ["PILE_U_MAG"], "animationFields": ["PILE_CON_S_MISES"]}
        request["outputSelection"] = plan
        accepted = api_request(runtime, url, method="POST", payload=request)
        assert accepted[0] == 202
        assert _wait(runtime, json_response(accepted)["operationId"])["status"] == "succeeded"
        assert captured[0].reinforcement_mode == "required" and not captured[0].rebar_set
        for i, key in enumerate(("FULL", "REBAR", "AXIAL", "MOMENT")):
            request["clientRequestId"] = f"strict-{i}"
            request["outputSelection"] = dict(plan, data=[key])
            assert api_request(runtime, url, method="POST", payload=request)[0] == 400
        assert len(captured) == 1


def test_explicit_no_rebar_mode_reaches_execution_plan(tmp_path):
    odb = tmp_path / "plain.odb"
    odb.write_bytes(b"fixture")
    captured = []
    def runner(plan, progress, log, controller):
        captured.append(plan.jobs[odb.resolve()])
        return {"outputCount": 0, "outputs": [], "groups": [], "resultRoots": []}
    with running_control_plane(tmp_path, postprocess_run_runner=runner, postprocess_settings_provider=_settings) as runtime:
        payload = _run_payload(tmp_path, odb)
        payload["jobs"][0].update(reinforcementMode="none", rebarSet="", longitudinalMaterial="")
        response = api_request(runtime, "/api/v1/odb-postprocess-operations", method="POST", payload=payload)
        assert response[0] == 202
        assert _wait(runtime, json_response(response)["operationId"])["status"] == "succeeded"
        assert captured[0].reinforcement_mode == "none" and captured[0].rebar_set == ""
        payload["clientRequestId"] = "invalid-mode"
        payload["jobs"][0]["reinforcementMode"] = "guess"
        response = api_request(runtime, "/api/v1/odb-postprocess-operations", method="POST", payload=payload)
        assert response[0] == 400
        assert json_response(response)["error"]["code"] == "INVALID_REINFORCEMENT_MODE"


@pytest.mark.parametrize("cancel_error", [ProcessCancelled, RuntimeError])
def test_postprocess_cancel_is_cooperative(tmp_path: Path, cancel_error) -> None:
    root = tmp_path / "odbs"
    root.mkdir()
    odb = root / "case.odb"
    odb.write_bytes(b"odb")
    started = threading.Event()

    def runner(_plan, progress, log, controller):
        progress(20, "正在预扫描")
        started.set()
        deadline = time.monotonic() + 5
        while not controller.cancel_requested and time.monotonic() < deadline:
            time.sleep(0.01)
        progress(100, "迟到的完成消息")
        raise cancel_error("cancelled by test")

    with running_control_plane(
        tmp_path,
        postprocess_run_runner=runner,
        postprocess_settings_provider=_settings,
    ) as runtime:
        accepted = json_response(
            api_request(
                runtime,
                "/api/v1/odb-postprocess-operations",
                method="POST",
                payload=_run_payload(root, odb),
            )
        )
        assert started.wait(5)
        cancelled = api_request(
            runtime,
            f"/api/v1/odb-postprocess-operations/{accepted['operationId']}/cancel",
            method="POST",
        )
        assert cancelled[0] == 202
        final = _wait(runtime, accepted["operationId"])
        assert final["status"] == "cancelled"
        assert final["progress"] == {"percent": 20, "phase": "ODB 后处理操作已取消"}
        assert final["error"] is None


def test_prescan_failure_is_not_hidden_by_sibling_cleanup(tmp_path: Path, monkeypatch) -> None:
    from modules.postprocessor import postprocess_execution as execution

    root = tmp_path / "odbs"
    root.mkdir()
    odb = root / "case.odb"
    odb.write_bytes(b"odb")
    controllers = []

    def fail_prescan(*args, **kwargs):
        raise ValueError("所选分析步没有可用帧")

    monkeypatch.setattr(execution, "scan_field_ranges", fail_prescan)
    monkeypatch.setattr(execution, "scan_folder", lambda *args, **kwargs: {"odbs": [{
        "path": str(odb), "steps": ["Load-1", "Load-2"],
        "assembly_node_sets": ["SET-LOAD"],
        "assembly_element_sets": ["SET-PILE", "SET-PILE_CON", "SET-SOIL_CUT", "SET-REBAR"],
    }]})
    monkeypatch.setattr(execution, "batch_temp_dir", lambda batch: tmp_path / "scratch" / batch)
    monkeypatch.setattr(execution, "scan_cache_dir", lambda root: tmp_path / "cache")

    def runner(plan, progress, log, controller):
        controllers.append(controller)
        return execution.execute_postprocess_plan(plan, progress, log, controller)

    with running_control_plane(
        tmp_path,
        postprocess_run_runner=runner,
        postprocess_settings_provider=_settings,
    ) as runtime:
        response = api_request(
            runtime, "/api/v1/odb-postprocess-operations",
            method="POST", payload=_run_payload(root, odb),
        )
        assert response[0] == 202
        final = _wait(runtime, json_response(response)["operationId"])
        # The real parallel pipeline stops siblings after a worker fails.
        assert controllers[0].cancel_requested
        assert final["status"] == "failed"
        assert final["error"]["message"] == "所选分析步没有可用帧"
        assert final["error"]["code"] == "ODB_POSTPROCESS_FAILED"
        assert final["result"] is None


def test_postprocess_rejects_path_escape_and_invalid_manual_frames(tmp_path: Path) -> None:
    root = tmp_path / "odbs"
    root.mkdir()
    outside = tmp_path / "outside.odb"
    outside.write_bytes(b"odb")
    inside = root / "inside.odb"
    inside.write_bytes(b"odb")

    with running_control_plane(
        tmp_path,
        postprocess_settings_provider=_settings,
    ) as runtime:
        escaped = api_request(
            runtime,
            "/api/v1/odb-postprocess-scans",
            method="POST",
            payload=_scan_payload(root, outside),
        )
        assert escaped[0] == 400
        assert json_response(escaped)["error"]["code"] == "PATH_OUTSIDE_ROOT"

        invalid = _run_payload(root, inside)
        response = api_request(
            runtime, "/api/v1/odb-postprocess-operations", method="POST",
            payload={**invalid, "animationDurationSeconds": 0},
        )
        assert response[0] == 400
        assert json_response(response)["error"]["details"]["field"] == "animationDurationSeconds"
        invalid["jobs"][0]["frameMode"] = "manual"
        invalid["jobs"][0]["manualSequenceExpression"] = ""
        response = api_request(
            runtime,
            "/api/v1/odb-postprocess-operations",
            method="POST",
            payload=invalid,
        )
        assert response[0] == 400
        assert (
            json_response(response)["error"]["code"]
            == "MANUAL_FRAME_EXPRESSION_REQUIRED"
        )
