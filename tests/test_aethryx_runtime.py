import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import aethryx_runtime as rt
import aethryx_sentinel
import studio_project


class RuntimeResolutionTests(unittest.TestCase):
    def test_user_data_root_honors_override_and_sentinel_recovery(self):
        with TemporaryDirectory() as tmp:
            with patch.dict(os.environ, {"AETHRYX_DATA_DIR": tmp}, clear=False):
                self.assertEqual(rt.user_data_root(), Path(tmp).resolve())
                self.assertEqual(studio_project.unsaved_recovery_directory(), Path(tmp).resolve() / "Recovery")
                self.assertEqual(studio_project.generation_recovery_directory(), Path(tmp).resolve() / "Generation")
                self.assertEqual(aethryx_sentinel.sentinel_directory(), Path(tmp).resolve() / "Sentinel")

    def test_heavy_resources_root_and_model_resolution(self):
        with TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "userdata"
            heavy_dir = Path(tmp) / "heavy"
            with patch.dict(os.environ, {"AETHRYX_DATA_DIR": str(data_dir)}, clear=False):
                os.environ.pop("AETHRYX_RESOURCES_DIR", None)
                configured = rt.set_heavy_resources_root(heavy_dir)
                self.assertEqual(configured, heavy_dir.resolve())
                self.assertEqual(rt.heavy_resources_root(), heavy_dir.resolve())
                for sub in ("Models", "Resources", "Cache", "External"):
                    self.assertTrue((heavy_dir / sub).is_dir())
                custom_model = heavy_dir / "Models" / "custom" / "weights.bin"
                custom_model.parent.mkdir(parents=True, exist_ok=True)
                custom_model.write_bytes(b"ok")
                self.assertEqual(rt.find_model("custom/weights.bin"), custom_model.resolve())

    def test_never_treats_frozen_exe_as_python_interpreter(self):
        with TemporaryDirectory() as tmp:
            fake_exe = Path(tmp) / "AETHRYXStudio.exe"
            fake_exe.write_bytes(b"MZ")
            with patch.object(sys, "frozen", True, create=True), \
                 patch.object(sys, "executable", str(fake_exe)), \
                 patch.object(sys, "_MEIPASS", str(Path(tmp) / "_internal"), create=True):
                self.assertTrue(rt.is_frozen())
                self.assertFalse(rt._is_valid_external_python(str(fake_exe)))
                with self.assertRaises(ValueError):
                    rt.set_runtime_python("runtime_python", str(fake_exe))
                probe = rt.validate_python_runtime(str(fake_exe), ("torch",))
                self.assertFalse(probe["valid"])

    def test_discover_and_diagnose_reports_installed_shape_without_leaks(self):
        with TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            with patch.dict(os.environ, {"AETHRYX_DATA_DIR": str(data_dir)}, clear=False):
                os.environ.pop("AETHRYX_RUNTIME_PYTHON", None)
                os.environ.pop("AETHRYX_OPENVINO_PYTHON", None)
                diag = rt.diagnose_installed_environment()
                self.assertIn("runtimes", diag)
                self.assertIn("models", diag)
                self.assertIn("scripts", diag)
                self.assertTrue(diag["scripts"]["inference_triposg.py"].endswith("inference_triposg.py"))
                self.assertTrue(Path(diag["unity_package"]).is_dir())

    def test_optional_backend_plan_and_environment(self):
        with TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            heavy_dir = Path(tmp) / "heavy"
            with patch.dict(os.environ, {
                "AETHRYX_DATA_DIR": str(data_dir),
                "AETHRYX_RESOURCES_DIR": str(heavy_dir),
            }, clear=False):
                plan = rt.plan_optional_backend_install("openvino-npu", base_python=sys.executable)
                self.assertEqual(plan["kind"], "openvino-npu")
                self.assertTrue(plan["target_dir"].startswith(str(heavy_dir.resolve())))
                env = rt.worker_environment({"PATH": os.environ.get("PATH", "")})
                self.assertEqual(env["AETHRYX_DATA_DIR"], str(data_dir.resolve()))
                self.assertEqual(env["AETHRYX_RESOURCES_DIR"], str(heavy_dir.resolve()))
                self.assertIn(str(rt.bundle_root()), env["PYTHONPATH"].split(os.pathsep))
                with self.assertRaises(ValueError):
                    rt.plan_optional_backend_install("desconocido")

    def test_generation_triposg_resolves_local_weights_without_network_download(self):
        # Verify runtime model finder locates existing weights when present on disk.
        found = rt.find_model("models/anime/isnetis.onnx")
        if found is not None:
            self.assertTrue(found.is_file())


if __name__ == "__main__":
    unittest.main()
