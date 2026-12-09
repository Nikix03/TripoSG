import csv
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image
import trimesh

from aethryx_analytics import export_attempts, summarize_attempts
from aethryx_jobs import ComponentJobs
from aethryx_unity import unity_license_diagnosis
from scripts.attach_floor_extension import attach_floor_extension
from scripts import benchmark_isnet
from uv_review_dialog import uv_review


class OverlordTests(unittest.TestCase):
    def test_simple_material_uv_review_retains_atlas_dimensions(self):
        mesh = trimesh.Trimesh(vertices=[[0, 0, 0], [1, 0, 0], [0, 1, 0]], faces=[[0, 1, 2]],
                               process=False)
        mesh.visual = trimesh.visual.TextureVisuals(
            uv=[[0, 0], [1, 0], [0, 1]], image=Image.new("RGB", (8, 4), "red"))
        preview, stats = uv_review(mesh)
        self.assertEqual(preview.size, (8, 4))
        self.assertEqual(stats["atlas"], (8, 4))
        self.assertEqual(stats["degenerate_uv"], 0)

    def test_unity_ipc_diagnosis_does_not_reveal_channel(self):
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / "Editor.log"
            log.write_text("LicensingClient started\nIPC channel fixture-private timed-out", encoding="utf-8")
            diagnosis = unity_license_diagnosis(log)
            self.assertIn("Unity Licensing Client", diagnosis)
            self.assertNotIn("fixture-private", diagnosis)

    def test_unity_inactive_entitlement_is_reported_after_ipc_connects(self):
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / "Editor.log"
            log.write_text("Successfully connected to LicensingClient\n"
                           "License is not active (com.unity.editor.headless)\n"
                           "No valid Unity Editor license found.", encoding="utf-8")
            self.assertIn("licencia activa", unity_license_diagnosis(log))

    def test_isnet_benchmark_rejects_invalid_cpu_scores(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            image, output = root / "image.png", root / "benchmark"
            Image.new("RGB", (2, 2), "white").save(image)
            session = Mock()
            session.run.return_value = (np.full((1, 1, 2, 2), np.nan),)
            cpu = SimpleNamespace(session=session, input=SimpleNamespace(name="pixels"))

            def worker(command, **_kwargs):
                np.save(command[-1], np.zeros((1, 1, 2, 2)), allow_pickle=False)
                return '{"warm_seconds": [0.01]}'

            argv = ["benchmark", str(image), "model.onnx", "openvino-python", str(output)]
            with patch.object(sys, "argv", argv), patch.object(benchmark_isnet, "AnimeSilhouette", return_value=cpu), \
                    patch.object(benchmark_isnet, "run_worker_checked", side_effect=worker):
                with self.assertRaisesRegex(ValueError, "scores must be finite"):
                    benchmark_isnet.main()
            self.assertEqual(session.run.call_count, 11)
            self.assertFalse((output / "report.json").exists())

    def test_floor_copy_retains_atlas_and_refuses_unrelated_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            source, extended, output = (folder / name for name in ("atlas.glb", "expanded.glb", "copy.glb"))
            box = trimesh.creation.box()
            bottom = np.all(box.vertices[box.faces, 1] == -.5, axis=1)
            uv = box.vertices[:, [0, 2]] + .5
            material = trimesh.visual.material.PBRMaterial(baseColorTexture=Image.new("RGB", (8, 8), "red"))
            visual = trimesh.visual.TextureVisuals(uv=uv, material=material)
            open_box = trimesh.Trimesh(vertices=box.vertices, faces=box.faces[~bottom], visual=visual, process=False)
            open_box.export(source)
            box.visual.vertex_colors = np.tile([50, 120, 205, 255], (len(box.vertices), 1))
            box.export(extended)
            result = attach_floor_extension(source, extended, output)
            self.assertEqual(result["added_floor_faces"], 2)
            self.assertEqual(result["geometry"]["boundary_edges"], 0)
            box.apply_translation([0, .1, 0])
            box.export(extended)
            with self.assertRaisesRegex(ValueError, "retain"):
                attach_floor_extension(source, extended, folder / "unexpected.glb")

    def test_analytics_counts_legacy_attempt_without_inventing_metrics(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            database = ComponentJobs(path / "components.sqlite3")
            failed = database.add("Fixture", {"engine": "triposg"})
            attempt = database.start(failed)
            database.transition(failed, "failed", attempt=attempt)
            (row,) = summarize_attempts(database.path, path / "Orchestra")
            self.assertEqual(row["statuses"]["failed"], 1)
            self.assertEqual(row["measured_attempts"], 0)
            self.assertIsNone(row["elapsed_seconds"])
            self.assertIsNone(row["peak_cuda_mib"])

    def test_cancel_failure_and_retry_survive_both_export_formats(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database = ComponentJobs(root / "components.sqlite3")
            job = database.add("Fixture", {"engine": "instantmesh_mesh"})
            for status in ("cancelled", "failed", "complete"):
                attempt = database.start(job)
                database.transition(job, status, attempt=attempt)
            orchestra = root / "Orchestra"
            artifact = orchestra / job / f"attempt-{attempt}"
            artifact.mkdir(parents=True)
            (artifact / "provenance.json").write_text('{"elapsed_seconds": 2.5}', encoding="utf-8")
            (artifact / "worker.log").write_text('{"peak_allocated_mib": 150}', encoding="utf-8")
            rows = summarize_attempts(database.path, orchestra)
            statuses = {"cancelled": 1, "failed": 1, "complete": 1}
            self.assertEqual(rows[0]["statuses"], statuses)
            self.assertEqual(rows[0]["measured_attempts"], 1)
            self.assertEqual(rows[0]["elapsed_seconds"], 2.5)
            self.assertEqual(rows[0]["peak_cuda_mib"], 150)
            json_path, csv_path = root / "report.json", root / "report.csv"
            export_attempts(rows, json_path)
            export_attempts(rows, csv_path)
            self.assertEqual(json.loads(json_path.read_text(encoding="utf-8")), rows)
            with csv_path.open(encoding="utf-8", newline="") as stream:
                (row,) = csv.DictReader(stream)
            self.assertEqual(json.loads(row["statuses"]), statuses)
            self.assertEqual(row["elapsed_seconds"], "2.5")
            with self.assertRaises(FileExistsError):
                export_attempts(rows, csv_path)
