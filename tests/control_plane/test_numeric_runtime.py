"""Thread limits belong to the control plane only, never to Abaqus jobs."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from modules.control_plane import __main__ as entry

_SETTINGS = ("OPENBLAS_NUM_THREADS", "OPENBLAS_DEFAULT_NUM_THREADS", "GOTO_NUM_THREADS", "OMP_NUM_THREADS")


@pytest.fixture
def numeric_imports(monkeypatch):
    for key in _SETTINGS:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.delitem(sys.modules, "numpy", raising=False)
    calls = []

    def observe(name):
        calls.append((name, os.environ.get("OPENBLAS_NUM_THREADS")))

    monkeypatch.setattr(entry.importlib, "import_module", observe)
    return calls


def test_only_numeric_import_sees_default(numeric_imports):
    entry._prepare_numeric_runtime()
    assert numeric_imports == [("numpy", "1")]
    assert all(key not in os.environ for key in _SETTINGS)


@pytest.mark.parametrize("setting", _SETTINGS)
def test_explicit_settings_are_preserved(numeric_imports, monkeypatch, setting):
    monkeypatch.setenv(setting, "6")
    entry._prepare_numeric_runtime()
    assert not numeric_imports
    assert {key: os.environ[key] for key in _SETTINGS if key in os.environ} == {setting: "6"}


def test_existing_import_is_not_reconfigured(numeric_imports, monkeypatch):
    monkeypatch.setitem(sys.modules, "numpy", object())
    entry._prepare_numeric_runtime()
    assert not numeric_imports


@pytest.mark.parametrize("failure", [OSError, ImportError])
def test_failed_preload_restores_environment(numeric_imports, monkeypatch, caplog, failure):
    def fail(name):
        assert name == "numpy" and os.environ["OPENBLAS_NUM_THREADS"] == "1"
        raise failure("test failure")

    monkeypatch.setattr(entry.importlib, "import_module", fail)
    entry._prepare_numeric_runtime()
    assert "无法预加载" in caplog.text
    assert "OPENBLAS_NUM_THREADS" not in os.environ


@pytest.mark.skipif(sys.platform != "win32", reason="Windows control-plane entry")
def test_real_entry_preloads_before_runtime_without_leaking_to_child(tmp_path):
    env = {key: value for key, value in os.environ.items() if key not in _SETTINGS}
    root = Path(__file__).resolve().parents[2]
    env["PYTHONPATH"] = str(root)
    probe = """
import sys, subprocess, json
from modules.control_plane import __main__ as entry
class Runtime:
    def __init__(self, **kwargs):
        assert 'numpy' in sys.modules
    def serve_forever(self):
        import numpy as np
        import openpyxl
        result = np.array([1, 2]) @ np.array([3, 4])
        code = 'import os;print(os.environ.get("OPENBLAS_NUM_THREADS", "absent"))'
        value = subprocess.check_output([sys.executable, '-B', '-c', code], text=True).strip()
        print(json.dumps([int(result), value]))
    def close(self):
        pass
entry.ControlPlaneRuntime = Runtime
sys.exit(entry.main(['--descriptor', 'unused.json']))
"""
    result = subprocess.run([sys.executable, "-B", "-c", probe], cwd=tmp_path, env=env,
                            check=True, capture_output=True, timeout=60)
    assert json.loads(result.stdout) == [11, "absent"]
