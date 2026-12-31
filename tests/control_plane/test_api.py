from __future__ import annotations

import json
import socket
import subprocess
import sys
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.client import HTTPConnection, HTTPResponse
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from modules.control_plane.__main__ import build_parser
from modules.control_plane.server import ControlPlaneRuntime

TEST_TOKEN = "control-plane-test-token"


def _poll(connection, path="/healthz", **headers):
    request_headers = {"Connection": "Keep-Alive", "Authorization": f"Bearer {TEST_TOKEN}"}
    connection.request("GET", path, headers={**request_headers, **headers})
    response = connection.getresponse()
    body = response.read()
    assert len(body) == int(response.getheader("Content-Length"))
    return response, json.loads(body)


def test_http_diagnostics_exclude_request_data_and_exception_values(tmp_path, caplog, monkeypatch):
    from modules.control_plane.server import ControlPlaneRequestHandler

    def fail(*args):
        raise ValueError("private-marker")

    caplog.set_level("INFO", logger="modules.control_plane.server")
    with running_control_plane(tmp_path) as runtime:
        missing = api_request(runtime, "/private-marker?folder=private-marker")
        unauthorized = api_request(runtime, "/healthz", token="private-marker")
        monkeypatch.setattr(ControlPlaneRequestHandler, "_handle_health", fail)
        broken = api_request(runtime, "/healthz")
        monkeypatch.setattr(ControlPlaneRequestHandler, "_handle_job_queue_command", fail)
        command = api_request(runtime, "/api/v1/job-queue-commands", method="POST", payload={"test": "private-marker"})
        assert (missing[0], unauthorized[0], broken[0], command[0]) == (404, 401, 500, 500)
        for code, headers, _ in (missing, unauthorized, broken, command):
            assert str(code) in caplog.text and headers["X-Trace-Id"] in caplog.text
        assert "ValueError" in caplog.text
        assert "private-marker" not in caplog.text and TEST_TOKEN not in caplog.text


def test_reused_poll_reauthorizes_each_request_and_closes_on_error(tmp_path):
    with running_control_plane(tmp_path) as runtime:
        client = HTTPConnection(runtime.host, runtime.port, timeout=5)
        try:
            health, state = _poll(client)
            assert state["instanceId"] == runtime.instance_id
            assert health.getheader("Keep-Alive") == "timeout=8"
            first = client.sock
            assert first is not None
            queue, data = _poll(client, "/api/v1/odb-postprocess-group-queues")
            assert client.sock is first and data["operations"] == []
            assert queue.getheader("X-Trace-Id") != health.getheader("X-Trace-Id")
            error, _ = _poll(client, Authorization="Bearer different")
            assert error.status == 401 and error.will_close and client.sock is None
        finally:
            client.close()


def test_reused_poll_allows_one_following_command_and_closes(tmp_path):
    with running_control_plane(tmp_path) as runtime:
        client = HTTPConnection(runtime.host, runtime.port, timeout=5)
        try:
            _poll(client)
            first = client.sock
            client.request("POST", "/api/v1/shutdown-requests",
                           body=b'{"schemaVersion":1,"clientRequestId":"close-after-poll"}',
                           headers={"Connection": "keep-alive", "Authorization": f"Bearer {TEST_TOKEN}",
                                    "Content-Type": "application/json"})
            assert first is not None and client.sock is first
            response = client.getresponse()
            assert response.status == 200 and json.loads(response.read())["safeToStop"]
            assert response.will_close and client.sock is None
        finally:
            client.close()


def test_idle_poll_limit_timeout_and_server_close(tmp_path):
    first = second = None
    try:
        with running_control_plane(tmp_path) as runtime:
            runtime.httpd.max_idle_connections = 1
            runtime.httpd.idle_seconds = 1
            first = HTTPConnection(runtime.host, runtime.port, timeout=5)
            second = HTTPConnection(runtime.host, runtime.port, timeout=5)
            assert not _poll(first)[0].will_close
            assert _poll(second)[0].will_close
            assert first.sock.recv(1) == b""
            runtime.httpd.idle_seconds = 60
            assert not _poll(second)[0].will_close
        assert second.sock.recv(1) == b""
    finally:
        for client in (first, second):
            if client is not None:
                client.close()


def test_default_close_and_ambiguous_framing_do_not_enable_reuse(tmp_path):
    with running_control_plane(tmp_path) as runtime:
        client = HTTPConnection(runtime.host, runtime.port, timeout=5)
        try:
            for headers in ([], [("Connection", "close")], [("Connection", "keep-alive, close")],
                            [("Connection", "keep-alive"), ("Connection", "close")],
                            [("Connection", "keep-alive"), ("Content-Length", "1")],
                            [("Connection", "keep-alive"), ("Transfer-Encoding", "chunked")]):
                client.putrequest("GET", "/healthz")
                client.putheader("Authorization", f"Bearer {TEST_TOKEN}")
                for key, value in headers:
                    client.putheader(key, value)
                client.endheaders()
                response = client.getresponse()
                assert response.status == 200 and response.will_close
                assert json.loads(response.read())["instanceId"] == runtime.instance_id
        finally:
            client.close()


@pytest.mark.parametrize("failure_point", ["LocalQueueRuntimeManager", "write_descriptor_atomic"])
def test_failed_startup_releases_services_and_allows_retry(tmp_path, monkeypatch, failure_point):
    from modules.control_plane import server

    descriptor = tmp_path / "runtime" / "control-plane.json"
    descriptor.parent.mkdir()
    descriptor.write_text('{"instanceId":"existing-instance"}', encoding="utf-8")
    started = []
    original = server.JobNotificationManager

    def capture_notifications(*args, **kwargs):
        manager = original(*args, **kwargs)
        started.append(manager)
        return manager

    def fail(*args, **kwargs):
        raise OSError("startup fixture")

    try:
        with monkeypatch.context() as scoped:
            scoped.setattr(server, "JobNotificationManager", capture_notifications)
            scoped.setattr(server, failure_point, fail)
            with pytest.raises(OSError, match="startup fixture"), running_control_plane(tmp_path):
                pytest.fail("unexpected startup")
        assert json.loads(descriptor.read_text(encoding="utf-8")) == {"instanceId": "existing-instance"}
        assert not started[0]._maintenance.is_alive()
        with running_control_plane(tmp_path) as runtime:
            assert api_request(runtime, "/api/v1/job-notifications")[0] == 200
    finally:
        for manager in started:
            manager.close()


def test_success_response_drains_delayed_optional_command_body(tmp_path, monkeypatch):
    seen = threading.Event()
    with running_control_plane(tmp_path, joblist_path=tmp_path / "joblist.json",
                               server_profiles_path=tmp_path / "profiles.json",
                               odb_result_graph_path=tmp_path / "graph.json") as runtime:
        def reserve(context):
            seen.set()
            return {"schemaVersion": 1, "safeToStop": True}
        monkeypatch.setattr(runtime.httpd.context.shutdown_protocol, "legacy_reserve", reserve)
        body = b'{"schemaVersion":1}'
        with socket.create_connection((runtime.host, runtime.port), timeout=5) as connection:
            headers = ("POST /api/v1/odb-upgrade-shutdown-check HTTP/1.1\r\n"
                       f"Host: 127.0.0.1\r\nAuthorization: Bearer {TEST_TOKEN}\r\n"
                       f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n").encode()
            connection.sendall(headers + body[:5])
            assert seen.wait(3)
            connection.settimeout(.05)
            # The command has completed, but the response must not close over unread bytes.
            with pytest.raises(TimeoutError):
                connection.recv(1)
            connection.settimeout(5)
            connection.sendall(body[5:])
            response = HTTPResponse(connection)
            response.begin()
            assert response.status == 200 and json.loads(response.read())["safeToStop"]


@contextmanager
def running_control_plane(
    tmp_path: Path,
    **runtime_options: Any,
) -> Iterator[ControlPlaneRuntime]:
    # Independent HTTP fixtures must not inherit queues written by legacy UI tests.
    # Reusing tmp_path still exercises durable restart; explicit paths remain supported.
    runtime_options.setdefault("joblist_path", tmp_path / "joblist.json")
    runtime_options.setdefault("server_profiles_path", tmp_path / "server_profiles.json")
    runtime_options.setdefault("odb_result_graph_path", tmp_path / "odb_result_graph.json")
    runtime = ControlPlaneRuntime(
        descriptor_path=tmp_path / "runtime" / "control-plane.json",
        port=0,
        token=TEST_TOKEN,
        **runtime_options,
    )
    thread = threading.Thread(target=runtime.serve_forever, daemon=True)
    thread.start()
    try:
        yield runtime
    finally:
        runtime.shutdown()
        thread.join(timeout=5)
        runtime.close()
        assert not thread.is_alive()


def api_request(
    runtime: ControlPlaneRuntime,
    path: str,
    *,
    method: str = "GET",
    payload: dict | None = None,
    token: str | None = TEST_TOKEN,
    timeout: float = 5,
) -> tuple[int, dict[str, str], bytes]:
    data = None
    headers: dict[str, str] = {}
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=utf-8"
    request = Request(
        f"{runtime.base_url}{path}",
        data=data,
        headers=headers,
        method=method,
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            return response.status, dict(response.headers.items()), response.read()
    except HTTPError as error:
        return error.code, dict(error.headers.items()), error.read()


def json_response(response: tuple[int, dict[str, str], bytes]) -> dict:
    return json.loads(response[2].decode("utf-8"))


def sse_data(body: bytes) -> list[dict]:
    return [
        json.loads(line.removeprefix("data: "))
        for line in body.decode("utf-8").splitlines()
        if line.startswith("data: ")
    ]


def test_health_requires_bearer_token_and_matches_descriptor(tmp_path: Path) -> None:
    with running_control_plane(tmp_path) as runtime:
        unauthorized = api_request(runtime, "/healthz", token=None)
        assert unauthorized[0] == 401
        assert json_response(unauthorized)["error"]["code"] == "UNAUTHORIZED"

        status, headers, body = api_request(runtime, "/healthz")
        descriptor = json.loads(runtime.descriptor_path.read_text(encoding="utf-8"))

        assert status == 200
        assert headers["Content-Type"] == "application/json; charset=utf-8"
        health = json.loads(body.decode("utf-8"))
        assert health["status"] == "ok"
        assert health["apiVersion"] == "v1"
        assert "jobQueue.scanExternalJobs" in health["capabilities"]
        assert health["instanceId"] == descriptor["instanceId"] == runtime.instance_id
        assert descriptor["host"] == "127.0.0.1"
        assert descriptor["port"] == runtime.port
        assert descriptor["baseUrl"] == runtime.base_url
        assert descriptor["token"] == TEST_TOKEN

    assert not runtime.descriptor_path.exists()


def test_discovery_legacy_settings_are_optional_and_errors_do_not_hide_models(tmp_path, monkeypatch):
    root = tmp_path / "当前工程"
    root.mkdir()
    profile = tmp_path / "legacy"
    profile.mkdir()
    monkeypatch.setenv("ABAQUS_POSTPROCESSOR_DATA_DIR", str(profile))
    source = profile / "project_state.json"
    source.write_text(json.dumps({"folders": {str(root): {"groups": {"a": {"name": "空组"}}}}}), encoding="utf8")
    with running_control_plane(tmp_path) as runtime:
        def discover(**options):
            return api_request(runtime, "/api/v1/odb-discoveries", method="POST",
                               payload={"schemaVersion": 1, "root": str(root), **options})
        assert "odb.postprocess.legacy-workspace-v1" in json_response(api_request(runtime, "/healthz"))["capabilities"]
        assert "legacyWorkspace" not in json_response(discover())
        assert json_response(discover(includeLegacyWorkspace=True))["legacyWorkspace"]["groups"][0]["name"] == "空组"
        assert discover(includeLegacyWorkspace=1)[0] == 400
        assert "odb.postprocess.literal-group-names-v1" in json_response(api_request(runtime, "/healthz"))["capabilities"]
        source.write_text(json.dumps({"folders": {str(root): {"groups": {"a": {"name": "甲；乙"}}}}}), encoding="utf8")
        old_client = json_response(discover(includeLegacyWorkspace=True))
        assert "legacyWorkspace" not in old_client and "更新 WinUI" in old_client["warnings"][0]
        current = json_response(discover(includeLegacyWorkspace=True, includeLiteralGroupNames=True))
        assert current["legacyWorkspace"]["groups"][0]["name"] == "甲；乙"
        assert discover(includeLiteralGroupNames="true")[0] == 400
        source.write_bytes(b"{damaged")
        assert not json_response(discover())["warnings"]
        res = discover(includeLegacyWorkspace=True)
        assert res[0] == 200 and "project_state.json" in json_response(res)["warnings"][0]
        assert "legacyWorkspace" not in json_response(res) and source.read_bytes() == b"{damaged"


def test_authentication_rejects_non_ascii_tokens_without_internal_error(
    tmp_path: Path,
) -> None:
    with running_control_plane(tmp_path) as runtime:
        connection = HTTPConnection(runtime.host, runtime.port, timeout=5)
        connection.request(
            "GET",
            "/healthz",
            headers={"Authorization": "Bearer é"},
        )
        response = connection.getresponse()
        payload = json.loads(response.read().decode("utf-8"))
        connection.close()

        assert response.status == 401
        assert payload["error"]["code"] == "UNAUTHORIZED"


def test_odb_discovery_api_returns_naturally_sorted_utf8_paths(tmp_path: Path) -> None:
    root = tmp_path / "工程 A"
    root.mkdir()
    for relative in (
        "case-10.odb",
        "case-2.ODB",
        "子目录/模型 1.odb",
        ".git/ignored.odb",
        "AbaqusODBPostProcessor_Results/ignored.odb",
    ):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(relative.encode("utf-8"))

    with running_control_plane(tmp_path) as runtime:
        response = api_request(
            runtime,
            "/api/v1/odb-discoveries",
            method="POST",
            payload={
                "schemaVersion": 1,
                "root": str(root),
                "recursive": True,
            },
        )

        assert response[0] == 200
        payload = json_response(response)
        assert payload["schemaVersion"] == 1
        assert payload["root"] == str(root.resolve())
        assert payload["recursive"] is True
        assert payload["count"] == 3
        assert payload["warnings"] == []
        assert [item["name"] for item in payload["odbs"]] == [
            "case-2.ODB",
            "case-10.odb",
            "模型 1.odb",
        ]
        assert all(Path(item["path"]).is_absolute() for item in payload["odbs"])
        assert "工程 A" in response[2].decode("utf-8")

        events_response = api_request(runtime, "/api/v1/events?after=0")
        assert events_response[0] == 200
        assert events_response[1]["Content-Type"] == "text/event-stream; charset=utf-8"
        events = sse_data(events_response[2])
        assert [event["kind"] for event in events] == [
            "odb.discovery.started",
            "odb.discovery.completed",
        ]
        assert all(event["aggregateId"] == payload["discoveryId"] for event in events)
        assert payload["eventCursor"] == events[-1]["sequence"]

        last_only = sse_data(
            api_request(
                runtime,
                f"/api/v1/events?after={payload['eventCursor'] - 1}",
            )[2]
        )
        assert [event["kind"] for event in last_only] == ["odb.discovery.completed"]
        no_new_events = api_request(
            runtime,
            f"/api/v1/events?after={payload['eventCursor']}",
        )
        assert sse_data(no_new_events[2]) == []
        assert no_new_events[1]["X-Event-Cursor"] == str(payload["eventCursor"])


def test_discovery_api_validates_schema_and_root(tmp_path: Path) -> None:
    with running_control_plane(tmp_path) as runtime:
        unsupported = api_request(
            runtime,
            "/api/v1/odb-discoveries",
            method="POST",
            payload={"schemaVersion": 2, "root": str(tmp_path)},
        )
        assert unsupported[0] == 400
        assert json_response(unsupported)["error"]["code"] == (
            "UNSUPPORTED_SCHEMA_VERSION"
        )

        missing = api_request(
            runtime,
            "/api/v1/odb-discoveries",
            method="POST",
            payload={
                "schemaVersion": 1,
                "root": str(tmp_path / "不存在"),
                "recursive": True,
            },
        )
        assert missing[0] == 400
        assert json_response(missing)["error"]["code"] == "ROOT_NOT_FOUND"

        events = sse_data(api_request(runtime, "/api/v1/events?after=0")[2])
        assert [event["kind"] for event in events] == [
            "odb.discovery.started",
            "odb.discovery.failed",
        ]


def test_cli_contract_and_import_graph_are_qt_free(tmp_path: Path) -> None:
    descriptor = tmp_path / "control-plane.json"
    args = build_parser().parse_args(["--port", "0", "--descriptor", str(descriptor)])
    assert args.port == 0
    assert args.descriptor == descriptor

    command = [
        sys.executable,
        "-c",
        (
            "import sys; import modules.control_plane; "
            "unexpected = {'PySide6', 'matplotlib', 'numpy', 'xlsxwriter'}.intersection(sys.modules); "
            "assert not unexpected, sorted(unexpected)"
        ),
    ]
    completed = subprocess.run(
        command,
        cwd=Path(__file__).resolve().parents[2],
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    assert completed.returncode == 0, completed.stderr
