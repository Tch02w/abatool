import sys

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
