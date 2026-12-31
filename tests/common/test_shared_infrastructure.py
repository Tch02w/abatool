from __future__ import annotations

import os
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock, call, patch

from modules.common import json_io
from modules.common import qt_compat as common_qt
from modules.common.app_paths import resolve_app_data_dir
from modules.common.io_timing import measure_io
from modules.common.json_io import json_file_lock, load_json_mapping, save_json_mapping
from modules.submitter import qt_compat as submitter_qt


class SharedInfrastructureTests(unittest.TestCase):
    def test_json_timings_are_local_to_the_current_worker(self) -> None:
        monitor = Mock(return_value=nullcontext())
        inner = Mock(return_value=nullcontext())
        with tempfile.TemporaryDirectory() as folder, ThreadPoolExecutor(1) as pool:
            # Use a worker that already exists before the observation starts.
            pool.submit(threading.get_ident).result(timeout=10)
            target = Path(folder) / "sample.json"
            with measure_io(monitor):
                pool.submit(save_json_mapping, target, {}).result(timeout=10)
                monitor.assert_not_called()
                with self.assertRaisesRegex(ValueError, "interrupted"), measure_io(inner):
                    save_json_mapping(target, {})
                    raise ValueError("interrupted")
                save_json_mapping(target, {})
            save_json_mapping(target, {})
        inner.assert_called_once_with("fileSync")
        monitor.assert_called_once_with("fileSync")

    def test_cancellable_lock_retries_quickly_then_caps_polling(self) -> None:
        for busy in (PermissionError, BlockingIOError):
            acquire = Mock(side_effect=[busy] * 7 + [None])
            check = Mock()
            with patch.object(json_io.time, "sleep") as sleep:
                json_io._acquire_interruptibly(acquire, busy, check)
            self.assertEqual(sleep.call_args_list, [call(t) for t in (0.005, 0.01, 0.02, 0.04, 0.08, 0.1, 0.1)])
            self.assertEqual(check.call_count, 8)

    def test_lock_retry_stops_on_cancellation_or_unrelated_error(self) -> None:
        acquire = Mock(side_effect=PermissionError)
        with patch.object(json_io.time, "sleep") as sleep:
            with self.assertRaisesRegex(PermissionError, "cancel"):
                json_io._acquire_interruptibly(
                    acquire, PermissionError, Mock(side_effect=[None, PermissionError("cancel")])
                )
            with self.assertRaisesRegex(OSError, "disk"):
                json_io._acquire_interruptibly(Mock(side_effect=OSError("disk")), PermissionError, Mock())
        self.assertEqual(acquire.call_count, 1)
        sleep.assert_called_once_with(0.005)

    @unittest.skipUnless(os.name == "nt", "Checks Windows byte-range locking")
    def test_first_writer_waits_before_initializing_empty_lock_file(self) -> None:
        import msvcrt

        attempting = threading.Event()
        lock_bytes = msvcrt.locking

        def observe_lock(fd, mode, size):
            if mode == msvcrt.LK_LOCK:
                attempting.set()
            return lock_bytes(fd, mode, size)

        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "graph.json"
            lock_path = path.with_suffix(".json.lock")

            def save():
                with json_file_lock(path):
                    save_json_mapping(path, {"version": 1})

            with lock_path.open("xb") as owner, ThreadPoolExecutor(max_workers=1) as pool:
                lock_bytes(owner.fileno(), msvcrt.LK_NBLCK, 1)
                with patch("msvcrt.locking", side_effect=observe_lock):
                    try:
                        writer = pool.submit(save)
                        self.assertTrue(attempting.wait(timeout=4))
                        self.assertFalse(path.exists())
                    finally:
                        lock_bytes(owner.fileno(), msvcrt.LK_UNLCK, 1)
                    writer.result(timeout=5)
            self.assertEqual(lock_path.read_bytes(), b"\0")
            self.assertEqual(load_json_mapping(path), {"version": 1})

    def test_qt_seam_is_pyside6_only_and_submitter_reexports_it(self) -> None:
        self.assertEqual(common_qt.QT_BINDING, "PySide6")
        self.assertIs(common_qt.Signal, common_qt.QtCore.Signal)
        self.assertIs(common_qt.Slot, common_qt.QtCore.Slot)
        self.assertIs(submitter_qt.QtCore, common_qt.QtCore)
        self.assertIs(submitter_qt.QtGui, common_qt.QtGui)
        self.assertIs(submitter_qt.QtWidgets, common_qt.QtWidgets)
        self.assertIs(submitter_qt.Signal, common_qt.Signal)
        self.assertIs(submitter_qt.Slot, common_qt.Slot)

    def test_json_mapping_round_trip_preserves_utf8(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            payload = {"状态": "待运行", "workers": 2}
            save_json_mapping(path, payload)
            self.assertEqual(load_json_mapping(path), payload)
            self.assertFalse(path.with_name("settings.json.tmp").exists())

    def test_json_mapping_handles_missing_or_invalid_data(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            self.assertEqual(load_json_mapping(path), {})
            path.write_text("[]", encoding="utf-8")
            self.assertEqual(load_json_mapping(path), {})

    def test_data_directory_honors_explicit_override(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            variable = "ABAQUS_TOOLS_SHARED_TEST_DIR"
            with patch.dict(os.environ, {variable: directory}, clear=False):
                self.assertEqual(
                    resolve_app_data_dir("Ignored", environment_variable=variable),
                    Path(directory).resolve(),
                )


if __name__ == "__main__":
    unittest.main()
