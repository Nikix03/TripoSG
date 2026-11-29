from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import unittest
from unittest.mock import Mock, patch

from aethryx_inference_backend import SegmentationBackend


class SegmentationBackendTests(unittest.TestCase):
    def test_missing_runtime_keeps_cpu_available(self):
        backend = SegmentationBackend("model.onnx", mode="auto", python="missing-runtime.exe")
        run_cpu = Mock(return_value="cpu result")
        self.assertEqual(backend.run("input", run_cpu), "cpu result")
        self.assertEqual(backend.last_run["npu_status"], "runtime_missing")
        run_cpu.assert_called_once_with("input")

    def test_worker_failure_falls_back_and_reports_actual_device(self):
        with TemporaryDirectory() as folder:
            executable = Path(folder) / "python.exe"
            executable.touch()
            backend = SegmentationBackend("model.onnx", mode="prefer-npu", python=executable)
            with patch.object(backend, "_isolated_run", side_effect=subprocess.TimeoutExpired("worker", 1)):
                self.assertEqual(backend.run("input", lambda _: "cpu"), "cpu")
            self.assertEqual(backend.last_run["device"], "CPUExecutionProvider")
            self.assertEqual(backend.last_run["npu_status"], "failed")

    def test_verified_worker_reports_actual_device_and_timings(self):
        with TemporaryDirectory() as folder:
            executable = Path(folder) / "python.exe"
            executable.touch()
            backend = SegmentationBackend("model.onnx", mode="prefer-npu", python=executable)
            report = {"devices": ["NPU"], "compile_seconds": 8.0, "first_seconds": 0.2}
            cpu = Mock()
            with patch.object(backend, "_isolated_run", return_value=("mask", report)):
                self.assertEqual(backend.run("input", cpu), "mask")
            cpu.assert_not_called()
            self.assertEqual(backend.last_run, {
                "device": ["NPU"], "npu_status": "verified",
                "compile_seconds": 8.0, "first_seconds": 0.2,
            })
