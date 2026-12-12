from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import unittest
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image

from aethryx_inference_backend import SegmentationBackend
from aethryx_reference import AnimeSilhouette


class SegmentationBackendTests(unittest.TestCase):
    def test_explicit_npu_defers_cpu_session_until_fallback(self):
        with TemporaryDirectory() as folder:
            model = Path(folder) / "model.onnx"
            model.touch()
            segmenter = AnimeSilhouette(path=model, defer_cpu=True)
            segmenter.backend.mode = "prefer-npu"
            segmenter.backend.python = __file__
            scores = np.ones((1, 1, 1024, 1024), dtype=np.float32)
            image = Image.new("RGB", (2, 2))
            session = Mock()
            session.run.return_value = (scores,)
            report = {"devices": ["NPU"], "compile_seconds": 0.1, "first_seconds": 0.2}

            def load_cpu():
                segmenter.session = session
                segmenter.input = Mock()

            with patch.object(segmenter, "_load_session", side_effect=load_cpu) as load, \
                    patch.object(segmenter.backend, "_isolated_run", side_effect=[
                        (scores, report), OSError("fixture failure"), OSError("fixture failure"),
                    ]):
                self.assertEqual(segmenter.predict(image).getextrema(), (255, 255))
                load.assert_not_called()
                self.assertEqual(segmenter.predict(image).getextrema(), (255, 255))
                self.assertEqual(segmenter.predict(image).getextrema(), (255, 255))
                load.assert_called_once()
                self.assertEqual(session.run.call_count, 2)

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
                "compile_seconds": 8.0, "first_seconds": 0.2, "loaded_from_cache": None,
            })

    def test_auto_prefers_cpu_for_isolated_single_requests(self):
        with TemporaryDirectory() as folder:
            backend = SegmentationBackend("model.onnx", mode="auto", python=__file__)
            with patch.object(backend, "_isolated_run") as isolated:
                self.assertEqual(backend.run("input", lambda _: "cpu"), "cpu")
            isolated.assert_not_called()
            self.assertEqual(backend.last_run["npu_status"], "cpu_lower_end_to_end_latency")

    def test_cache_key_invalidates_on_model_runtime_and_driver_changes(self):
        from scripts.openvino_isnet_worker import cache_key
        with TemporaryDirectory() as folder:
            model = Path(folder) / "model.onnx"
            model.write_bytes(b"model")
            base = cache_key(model, "runtime", "driver", "device")
            self.assertNotEqual(base, cache_key(model, "new-runtime", "driver", "device"))
            self.assertNotEqual(base, cache_key(model, "runtime", "new-driver", "device"))
            model.write_bytes(b"changed")
            self.assertNotEqual(base, cache_key(model, "runtime", "driver", "device"))

    def test_four_views_share_one_worker_with_individual_crops(self):
        with TemporaryDirectory() as folder:
            model = Path(folder) / "isnet.onnx"
            model.touch()
            segmenter = AnimeSilhouette(path=model, defer_cpu=True)
            segmenter.backend.mode = "prefer-npu"
            segmenter.backend.python = __file__
            images = [Image.new("RGB", (3+i, 7-i)) for i in range(4)]
            report = dict(devices=["NPU"], compile_seconds=1., first_seconds=.2)
            values = np.broadcast_to(np.array([0., 1., 0., 1.])[:, None, None, None], (4, 1, 1024, 1024))
            with patch.object(segmenter.backend, "_isolated_run", return_value=(values, report)) as worker:
                masks = segmenter.predict_many(images)
                worker.assert_called_once()
                self.assertEqual([m.size for m in masks], [i.size for i in images])
                self.assertEqual([m.getpixel((0, 0)) for m in masks], [0, 255, 0, 255])
                self.assertIsNone(segmenter.session)
                with self.assertRaises(ValueError):
                    segmenter.predict_many(images + images)
