"""Exercise the retained PySide workbench against the WinUI navigation and queue contract."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

PAGES = (
    ("新建作业", "new-job"),
    ("作业队列", "job-queue"),
    ("作业概览", "job-overview"),
    ("计算资源", "compute-resources"),
    ("重启动链", "restart-chain"),
    ("ODB 合并", "odb-merge"),
    ("ODB 后处理", "odb-postprocessing"),
    ("结果浏览", "result-browser"),
)
# Keep both labels when a menu command was renamed in WinUI.
MENUS = {
    "文件(&F)": ("新建作业", "退出"),
    "作业(&J)": ("管理队列", "开始队列", "终止队列"),
    "服务器(&S)": ("连接 / 配置服务器", "刷新服务器资源", "断开服务器"),
    "后处理(&P)": ("在 ODB 后处理中打开当前作业", "打开 ODB 后处理", "打开结果浏览"),
}
WINUI_NAMES = {
    "开始队列": "开始本机队列",
    "终止队列": "终止整个队列…",
    "连接 / 配置服务器": "连接 / 配置",
    "刷新服务器资源": "刷新远端资源",
    "断开服务器": "断开远端连接",
    "在 ODB 后处理中打开当前作业": "当前作业送入后处理",
}


def test_winui_has_legacy_routes_and_commands():
    repo = Path(__file__).resolve().parents[2]
    shell = ElementTree.parse(repo / "winui/AbaqusTools.WinUI/MainWindow.xaml")
    routes = shell.findall(".//{*}NavigationViewItem")
    assert tuple((item.get("Content"), item.get("Tag")) for item in routes) == PAGES
    menus = shell.findall(".//{*}MenuBarItem")
    # Retain the four PySide menus unchanged. WinUI also ships local, page-specific help.
    expected = {**MENUS, "帮助(&H)": ("当前页面说明", "使用手册", "开发与交接")}
    assert [m.get("Title") for m in menus] == [key.replace("&", "") for key in expected]
    for menu, (name, commands) in zip(menus, expected.items(), strict=True):
        assert menu.get("AccessKey") == name[-2]
        wired = {
            item.get("Text")
            for item in menu.findall("{*}MenuFlyoutItem")
            if item.get("Click")
        }
        assert {WINUI_NAMES.get(label, label) for label in commands} <= wired


def test_legacy_workbench_round_trip(tmp_path):
    # Qt owns a process-wide application and caches profile paths at import time.
    repo = Path(__file__).resolve().parents[2]
    env = dict(os.environ, PYTHONPATH=str(repo), PYTHONUTF8="1")
    env.setdefault("QT_QPA_PLATFORM", "offscreen")
    for key in ("TEMP", "TMP", "TMPDIR", "ABQ_TMPDIR"):
        env[key] = str(tmp_path)
    for key in (
        "ABAQUS_SUBMITTER_DATA_DIR",
        "ABAQUS_POSTPROCESSOR_DATA_DIR",
        "ABAQUS_TOOLS_PROFILE_DIR",
        "MPLCONFIGDIR",
    ):
        env[key] = str(tmp_path / key)
    for phase in ("edit", "reopen"):
        child = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(Path(__file__).resolve()), phase],
            cwd=tmp_path,
            env=env,
            capture_output=True,
            check=False,
            encoding="utf8",
            errors="replace",
            timeout=60,
        )
        assert child.returncode == 0, (phase, child.stdout, child.stderr)
        assert f"checked {phase}" in child.stdout
        assert "Traceback (most recent call last)" not in child.stderr, child.stderr
        print(child.stdout.strip())


def _check_workbench(phase):
    from PySide6 import QtWidgets

    from modules.control_plane.job_queues import read_job_queues
    from modules.submitter.queue_store import JOBLIST_PATH
    from modules.workspace import AbaqusToolsWindow

    path = Path(JOBLIST_PATH).resolve()
    if path != Path.cwd() / "ABAQUS_SUBMITTER_DATA_DIR/joblist.json":
        raise RuntimeError("Expected an isolated workbench profile")
    if phase == "edit":
        # Use actual old JSON keys, independent of the current QueueItem serializer.
        path.parent.mkdir(exist_ok=True)
        sample = {
            "candidates": [
                {
                    "item_id": "draft",
                    "job_name": "Draft",
                    "selected": False,
                    "status": "待确认",
                    "inp_path": str(Path.cwd() / "Draft.inp"),
                }
            ],
            "queue_items": [
                {
                    "item_id": "job",
                    "job_name": "Example",
                    "status": "待运行",
                    "held": True,
                    "cores": 4,
                    "memory": "8GB",
                    "extra": "kept",
                    "inp_path": str(Path.cwd() / "Example.inp"),
                }
            ],
        }
        for name in ("Draft", "Example"):
            with Path(f"{name}.inp").open("x", encoding="ascii") as stream:
                stream.write("*Heading\n** UI sample only\n")
        with path.open("x", encoding="utf8") as stream:
            json.dump(sample, stream, ensure_ascii=False)

    app = QtWidgets.QApplication([])
    if os.environ["QT_QPA_PLATFORM"] == "windows":
        assert app.platformName() == "windows"
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    window = AbaqusToolsWindow()
    window.show()
    app.processEvents()
    try:
        (draft,) = window.candidate_queue_items
        (job,) = window.queue_items
        assert not draft.selected and draft.job_name == "Draft"
        assert job.job_name == "Example" and job.held and job.memory == "8GB"
        assert job.cores == (4 if phase == "edit" else 6)
        assert window.queue_summary_status_label.text() == "队列 1 · 运行 0 · 等待 1"
        assert window.remote_summary_status_label.text() == "远端 ○ 未连接"
        assert window.qt_binding_status_label.text() == "PySide6"
        if phase == "edit":
            _check_routes(window, app)
            job.cores = 6
            browser = window.result_browser_page.browser
            with patch.object(browser, "prepare_close", return_value=False):
                assert _message(app, window.close) == [
                    (
                        "结果读取仍在退出",
                        "后台目录读取或文件预览尚未安全结束，请稍后再关闭工作台。",
                    )
                ]
            assert (
                window.isVisible()
                and window._status_timer.isActive()
                and browser.isVisible()
            )
            # Inject only the last veto. Exercise the actual preparation, close and recovery.
            with patch.object(
                window.postprocessor_page.controller, "close", return_value=False
            ):
                assert not window.close()
            app.processEvents()
            assert window.isVisible() and window._status_timer.isActive()
            assert (
                browser.isVisible()
                and browser.result_root
                == window.postprocessor_page.current_result_root()
            )
            window.tabs.setCurrentIndex(0)
            assert window.tabs.currentWidget() is window.job_configuration
    finally:
        closed = window.close()
        app.processEvents()
    assert closed and not window._status_timer.isActive()
    assert (
        not window._dispatch_timer.isActive()
        and not window._joblist_save_timer.isActive()
    )
    assert (
        json.loads(path.read_text(encoding="utf8"))["queue_items"][0]["extra"] == "kept"
    )
    snapshot = read_job_queues(path)
    assert snapshot["candidateCount"] == 1 and snapshot["selectedCandidateCount"] == 0
    (row,) = snapshot["queueItems"]
    assert row["jobName"] == "Example" and row["cores"] == 6 and row["held"]
    assert snapshot["statusCounts"] == {"待运行": 1}
    print(f"checked {phase}", app.platformName(), flush=True)


def _check_routes(window, app):
    from PySide6 import QtWidgets

    # Keep the owners alive while using QMenu wrappers.
    actions = window.workbench_menu_bar.actions()
    menus = [action.menu() for action in actions]
    commands = {
        m.title(): {a.text(): a for a in m.actions() if not a.isSeparator()}
        for m in menus
    }
    assert {key: tuple(value) for key, value in commands.items()} == MENUS
    commands["服务器(&S)"]["连接 / 配置服务器"].trigger()
    app.processEvents()
    dialog = window._server_dialog
    assert (
        dialog.isVisible()
        and not dialog.isModal()
        and dialog.windowTitle() == "连接服务器"
    )
    assert dialog.secret_edit.echoMode() == QtWidgets.QLineEdit.EchoMode.Password
    dialog.secret_edit.setText("sample")
    assert dialog.close() and not dialog.secret_edit.text()

    post = commands["后处理(&P)"]
    assert _message(app, post["在 ODB 后处理中打开当前作业"].trigger) == [
        ("ODB 后处理", "当前没有可用的作业目录。请先选择或提交一个作业。")
    ]
    assert window.postprocessor_page is None and window.result_browser_page is None
    tabs = window.tabs
    assert tabs.count() == len(PAGES)
    for index, (name, _) in enumerate(PAGES):
        if index >= 6:
            action = post["打开 ODB 后处理" if index == 6 else "打开结果浏览"]
            assert action.shortcut().toString() == f"Ctrl+{index + 1}"
            action.trigger()
        else:
            tabs.setCurrentIndex(index)
        app.processEvents()
        assert tabs.currentIndex() == index and tabs.tabText(index) == name
        assert tabs.currentWidget().isVisible()
        assert window.module_status_label.text() == f"● {name}"
        assert window.project_explorer.isVisible() == (index < 6)
        if index < 6:
            assert window.windowTitle() == f"Abaqus Workbench — {name}"
            assert window.context_status_label.text() == "当前未选择作业"
        elif index == 6:
            assert tabs.currentWidget() is window.postprocessor_page
            assert window.result_browser_page is None
            window.show_postprocessor(Path.cwd())
            assert str(Path.cwd()) in window.context_status_label.text()
        else:
            assert tabs.currentWidget() is window.result_browser_page
            assert (
                str(Path.cwd() / "AbaqusODBPostProcessor_Results")
                in window.context_status_label.text()
            )


def _message(app, operation):
    from PySide6 import QtCore, QtWidgets

    messages = []

    def acknowledge():
        modal = app.activeModalWidget()
        if isinstance(modal, QtWidgets.QMessageBox):
            messages.append((modal.windowTitle(), modal.text()))
            modal.accept()

    QtCore.QTimer.singleShot(0, acknowledge)
    operation()
    return messages


if __name__ == "__main__":
    if sys.argv[1:] not in (["edit"], ["reopen"]):
        raise SystemExit("Run via pytest with an isolated temporary profile.")
    _check_workbench(sys.argv[1])
