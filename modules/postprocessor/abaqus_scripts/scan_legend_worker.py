"""Run the packaged CAE scanner with its adjacent Qt-free timeline reader."""

import importlib.util
import os
import sys


def load_local(folder, name):
    path = os.path.join(folder, name + ".py")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


candidates = [value for value in sys.argv if value.lower().replace("\\", "/").endswith("scan_legend_worker.py")]
if not candidates:
    raise RuntimeError("Cannot locate fast legend scanner in argv")
directory = os.path.dirname(os.path.abspath(candidates[-1]))
reader = load_local(directory, "selected_values")
try:
    sys.path.insert(0, directory)
    try:
        scanner = load_local(directory, "scan_legend_limits")
    finally:
        sys.path.pop(0)
    scanner.main(reader)
except Exception as error:
    reader.report_error(error)
    raise
