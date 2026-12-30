"""A single model's CAE stages. Only the launcher is shared between requests."""

import json
import os
import re
import runpy
import sys


def emit(line):
    os.write(1, (line + "\n").encode("utf-8", errors="replace"))


def serve(folder):
    import scan_legend_limits
    import selected_values
    from abaqus import session
    from extract_job_worker_base import run

    initial = set(session.viewports.keys())
    default = session.currentViewportName
    if default not in initial or len(session.odbs):
        raise RuntimeError("CAE 初始视口或 ODB 状态异常")
    emit("CAE_READY")
    source = None
    last = -1
    stages = ("scan", "numeric", "render")
    with os.fdopen(os.dup(0), "rb") as commands:
        for raw in commands:
            token = raw.decode("ascii").rstrip("\r\n")
            if not re.fullmatch("[0-9a-f]{32}", token):
                raise ValueError("无效的 CAE 任务编号")
            with open(token + ".json", encoding="utf-8") as ticket:
                request = json.load(ticket)
            stage = request["stage"]
            if stages.index(stage) <= last:
                raise ValueError("同一模型的 CAE 阶段重复或顺序错误")
            last = stages.index(stage)
            job = request["job"]
            with open(job, encoding="utf-8") as stream:
                config = json.load(stream)
            current = os.path.normcase(os.path.realpath(config["odb_path"]))
            if source is not None and source != current:
                raise ValueError("同一 CAE 进程不能切换 ODB")
            source = current
            previous = sys.argv
            try:
                if stage == "scan":
                    scan_legend_limits.write_scan(
                        selected_values, job, request["reply"], reusable=True
                    )
                elif stage == "numeric":
                    script = os.path.join(folder, "extract_job_worker.py")
                    sys.argv = [script, job]
                    run(script)
                    session.viewports[default].makeCurrent()
                    del session.viewports["ODB PostProcessor"]
                else:
                    script = os.path.join(folder, "render_group_contours.py")
                    sys.argv = [script, job]
                    if request["notify"]:
                        sys.argv.append("--notify-frames")
                    runpy.run_path(script, run_name="__main__")
                    session.viewports[default].makeCurrent()
                    del session.viewports["Group contour renderer"]
            finally:
                sys.argv = previous
            if len(session.odbs) or set(session.viewports.keys()) != initial:
                raise RuntimeError("CAE 阶段结束后仍有未释放的 ODB 或视口")
            emit("CAE_RESULT|" + token)


if __name__ == "__main__":
    entry = next(
        arg
        for arg in sys.argv
        if os.path.basename(arg).lower() == "cae_session_worker.py"
    )
    directory = os.path.dirname(os.path.abspath(entry))
    sys.path.insert(0, directory)
    try:
        serve(directory)
    except Exception as exc:
        emit("CAE_ERROR|" + " ".join(str(exc).splitlines()))
        raise
    finally:
        sys.path.pop(0)
