import json
import sys
from pathlib import Path

import pytest

from modules.postprocessor import process_runner


def test_mixed_windows_and_worker_output_keeps_file_errors(tmp_path, monkeypatch):
    monkeypatch.setattr(process_runner, "_native_output_encodings", lambda: ("cp936",))
    message = "另一个程序正在使用此文件，进程无法访问。"
    progress = "读取结构与集合"
    payload = message.encode("cp936") + b"\r\n" + progress.encode("utf-8") + b"\n"
    script = tmp_path / "emit.py"
    script.write_text(f"import sys\nsys.stdout.buffer.write({payload!r})\n", encoding="ascii")
    lines = []
    process_runner.run_process([sys.executable, str(script)], tmp_path, log=lines.append)
    assert lines == [message, progress]


@pytest.mark.parametrize("python_only", [True, False])
@pytest.mark.parametrize("failure", ["silent", "broken", "wrong", "order", "diagnostic", "cancel", None])
def test_prescan_retries_cannot_reuse_an_old_result(tmp_path, monkeypatch, python_only, failure):
    from modules.postprocessor.runner_parallel import (
        MultiProcessController,
        scan_field_ranges,
    )

    job = tmp_path / "job.json"
    result = tmp_path / "previous.json"
    source = str(tmp_path / "model.odb")
    job.write_text(json.dumps({"odb_path": source, "scan_fields": [] if python_only else ["PILE_U_MAG"]}))
    old = b'{"frame_catalog":[{"SequenceIndex":0,"ranges":{}}]}'
    result.write_bytes(old)
    answer = {"odb_path": source, "frame_catalog": [{"SequenceIndex": 0, "ranges": {}}]}
    lines = []
    control = MultiProcessController()

    def worker(args, cwd, log, controller):
        assert args[1] == ("python" if python_only else "cae")
        dest = Path(args[-1])
        assert dest.parent.parent == result.parent and not dest.exists()
        assert cwd == job.parent and controller is control
        log("预扫描 · 正在读取帧目录和场输出")
        log("预扫描 · 变量 1/1 · PILE_U_MAG · 已检查 2/3 帧 · 缺场 0 帧")
        if failure == "silent":
            return  # CAE script error with exit code 0
        if failure == "wrong":
            answer.update(odb_path=str(tmp_path / "other.odb"))
        if failure == "order":
            answer["frame_catalog"][0]["SequenceIndex"] = 1
        dest.write_text("{" if failure == "broken" else json.dumps(answer))
        if failure == "cancel":
            controller.cancel()
        if failure == "diagnostic":
            log("预扫描失败 · 找不到分析步“加载”")

    monkeypatch.setattr(process_runner, "run_process", worker)
    if failure:
        error = process_runner.ProcessCancelled if failure == "cancel" else RuntimeError
        with pytest.raises(error, match="找不到分析步" if failure == "diagnostic" else None):
            scan_field_ranges("abaqus", job, result, lines.append, control)
        assert result.read_bytes() == old
    else:
        assert scan_field_ranges("abaqus", job, result, lines.append, control) == answer
        assert json.loads(result.read_bytes()) == answer
    assert lines[0].startswith("预扫描 · ")
    assert "桩身位移大小（PILE_U_MAG） · 已检查 2/3 帧" in lines[1]
    assert not list(tmp_path.glob(".scan-*"))
