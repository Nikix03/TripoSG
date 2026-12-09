from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image
import trimesh

from aethryx_analytics import summarize_attempts
from aethryx_jobs import ComponentJobs
from scripts.attach_floor_extension import attach_floor_extension


class OverlordTests(unittest.TestCase):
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
