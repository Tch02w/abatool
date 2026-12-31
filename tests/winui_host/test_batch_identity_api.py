"""Lose a POST acknowledgement after durable admission, then create a newer batch."""

import subprocess

from modules.control_plane.contracts import ApiProblem
from tests.control_plane.test_api import running_control_plane
from tests.control_plane.test_odb_result_batches import graph, publish, wait
from tests.winui_host import test_shutdown_api

close_client = test_shutdown_api.close_client


def test_unacknowledged_request_is_not_replaced_by_newer_batch(tmp_path, close_client, monkeypatch):
    service = graph(tmp_path)
    with running_control_plane(
        tmp_path,
        odb_result_graph_path=service.path,
        odb_merge_runner=publish,
        odb_merge_command_provider=lambda: "fixture",
    ) as runtime:
        batches = runtime.httpd.context.odb_result_batch_manager
        create = batches.create
        admitted = []

        def lose_first_ack(payload):
            snapshot = create(payload)
            admitted.append(snapshot["operationId"])
            if len(admitted) == 1:
                assert wait(batches, admitted[0])["status"] == "succeeded"
                raise ApiProblem(503, "TEST_ACK_UNAVAILABLE", "模拟受理后回执不可用")
            return snapshot

        monkeypatch.setattr(batches, "create", lose_first_ack)
        result = subprocess.run(
            ["dotnet", str(close_client), "--batch-identity-api", str(runtime.descriptor_path)],
            capture_output=True, timeout=60, check=False,
        )
        assert result.returncode == 0, (result.stdout, result.stderr)
        assert len(admitted) == len(set(admitted)) == 2
        assert [entry["operationId"] for entry in batches.list_snapshots()] == admitted[::-1]
