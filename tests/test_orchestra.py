from pathlib import Path
import json
import sys
from subprocess import CompletedProcess
import tempfile
from threading import Event
import unittest
from unittest.mock import patch

from PIL import Image
import trimesh

from aethryx_adaptive import HardwareSnapshot, RESOURCE_PRESETS
from aethryx_geometry_recovery import review_boundary_groups, sha256_file
from aethryx_orchestra import MODES, admission, job_parameters, missing_dependencies, run_stage, select_engine


class OrchestraTests(unittest.TestCase):
    def test_regional_worker_limits_the_face_diagnostic_to_face_and_head(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source, runner = root / "crop.png", root / "worker.py"
            image = Image.new("RGBA", (4, 4))
            image.putpixel((1, 1), (255, 0, 0, 255))
            image.save(source)
            fixture = root / "fixture.glb"
            trimesh.creation.icosphere().export(fixture)
            runner.write_text("import shutil, sys\n"
                              "shutil.copyfile(sys.argv[4], sys.argv[2])\n", encoding="utf-8")
            runtime = {"python": sys.executable, "runner": str(runner), "source": str(fixture),
                       "weights": folder, "overlay": ""}
            for region in ("face", "hair"):
                data = job_parameters("hunyuan_shape", source, region=region)
                result = run_stage(data, runtime, root / region, RESOURCE_PRESETS["gaming"], Event())
                evidence = json.loads((result.parent / "provenance.json").read_text(encoding="utf-8"))
                self.assertEqual(evidence["input_sha256"], sha256_file(source))
                self.assertEqual(evidence["output_sha256"], sha256_file(fixture))
                review = evidence["regional_review"]
                self.assertEqual(review["acceptance"], "pending_review")
                self.assertEqual(review["region"], region)
                self.assertEqual(review["triangle_list_face_count"], 1280)
                self.assertEqual("facial_topology" in review, region == "face")

    @patch("aethryx_orchestra.subprocess.run")
    def test_native_import_failure_blocks_an_otherwise_discoverable_runtime(self, run):
        run.side_effect = [CompletedProcess([], 0, stdout="[]"), CompletedProcess([], 1)]
        runtime = {"python": "mesh-python.exe", "overlay": "mesh-overlay",
                   "modules": ("torch", "nvdiffrast", "xatlas"), "native_probe": True}
        self.assertEqual(missing_dependencies(runtime), [
            "carga nativa de nvdiffrast/xatlas en el runtime configurado",
        ])
        native = run.call_args
        self.assertEqual(native.args[0][0], runtime["python"])
        self.assertIn("import nvdiffrast.torch; import xatlas", native.args[0][-1])
        self.assertEqual(native.kwargs["env"]["PYTHONPATH"], runtime["overlay"])

    def test_gaming_uses_real_capacity_and_budget(self):
        hardware = HardwareSnapshot(32, 12227 / 1024, 8, "GPU", 100, ram_available_gib=24,
                                    nvidia_adapters=({"vram_total_mib": 12227, "vram_free_mib": 10000,
                                                      "compute_utilization_percent": 3},))
        self.assertTrue(admission("instantmesh_views", RESOURCE_PRESETS["gaming"], hardware, 100))
        self.assertEqual(admission("instantmesh_mesh", RESOURCE_PRESETS["gaming"], hardware, 100), [])
        self.assertIsNone(select_engine(MODES[0], {}, reviewed_views=True))
        self.assertEqual(select_engine(MODES[3], {"instantmesh_views": True}), "instantmesh_views")
        self.assertEqual(select_engine(MODES[3], {"instantmesh_views": False, "charactergen": True}),
                         "charactergen")
        self.assertIsNone(select_engine(MODES[4], {"instantmesh_views": True}))

    def test_reviewed_sheet_is_bound_to_exact_bytes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            sheet = root / "sheet.png"
            Image.new("RGB", (640, 960), "white").save(sheet)
            digest = sha256_file(sheet)
            job = job_parameters("instantmesh_mesh", sheet, accepted_views=digest)
            Image.new("RGB", (640, 960), "black").save(sheet)
            with self.assertRaisesRegex(ValueError, "Cambió"):
                run_stage(job, {}, root / "attempt", RESOURCE_PRESETS["gaming"], Event())

    def test_lightweight_worker_creates_reviewable_sheet_and_provenance(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source, runner = root / "source.png", root / "worker.py"
            image = Image.new("RGBA", (4, 4))
            image.putpixel((1, 1), (255, 0, 0, 255))
            image.save(source)
            runner.write_text("import sys\nfrom PIL import Image\n"
                              "Image.new('RGB', (640, 960)).save(sys.argv[3])\n", encoding="utf-8")
            data = job_parameters("instantmesh_views", source)
            runtime = {"python": sys.executable, "runner": str(runner), "source": folder,
                       "weights": folder, "overlay": ""}
            policy = RESOURCE_PRESETS["gaming"]
            result = run_stage(data, runtime, root / "attempt", policy, Event())
            self.assertEqual(result.name, "views.png")
            self.assertTrue((result.parent / "provenance.json").is_file())
            cancelled = Event()
            cancelled.set()
            self.assertIsNone(run_stage(data, runtime, root / "cancelled", policy, cancelled))

    def test_closed_fixture_has_no_geometric_boundaries(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "box.glb"
            trimesh.creation.box().export(path)
            report = review_boundary_groups(path)
            self.assertEqual(report["geometric"]["boundary_edges"], 0)
            self.assertEqual(report["groups"], [])
