import tempfile
import unittest
from pathlib import Path

import trimesh
import numpy as np

from face_quality import screen_head
from scripts.review_hunyuan_field import classify_air, extract_field


class FaceQualityTests(unittest.TestCase):
    def test_air_classification_preserves_diagonal_exterior_passage(self):
        field = np.ones((8, 8, 8), dtype=np.float32)
        for index in range(4):
            field[index, index, index] = -1
        field[5:7, 2:4, 4:6] = -1
        cavities, report = classify_air(field, 0)
        self.assertFalse(cavities[3, 3, 3])
        self.assertTrue(cavities[5:7, 2:4, 4:6].all())
        self.assertEqual(report["exterior_air_voxels"], 4)
        self.assertEqual(report["enclosed_regions"], 1)
        self.assertEqual(report["enclosed_air_voxels"], 8)

    def test_grid_extraction_round_trip_preserves_topology(self):
        xyz = np.indices((17, 17, 17), dtype=np.float32) - 8
        field = (np.sum(xyz**2, axis=0) - 24.5)[None]
        mesh = extract_field(field)
        report = self.screen(mesh)
        self.assertEqual(report["faces"], len(mesh.faces))
        self.assertEqual(report["components"], 1)
        self.assertEqual(report["estimated_genus"], 0)
        self.assertGreater(abs(report["volume"]), 0)

    def screen(self, mesh):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "candidate.glb"
            mesh.export(path)
            before = path.read_bytes()
            result = screen_head(path)
            self.assertEqual(before, path.read_bytes())
            return result

    def test_sphere_requires_visual_review(self):
        report = self.screen(trimesh.creation.icosphere())
        self.assertEqual(report["estimated_genus"], 0)
        self.assertEqual(report["status"], "visual_review_required")

    def test_thin_closed_volume_flagged(self):
        report = self.screen(trimesh.creation.box(extents=[1, 1, .001]))
        self.assertIn("very_low_compactness", report["flags"])

    def test_open_surface_flagged(self):
        mesh = trimesh.creation.box()
        mesh.update_faces([i for i in range(len(mesh.faces)) if i != 0])
        self.assertIn("open_or_invalid_dominant_surface", self.screen(mesh)["flags"])

    def test_fragmented_scene_flagged(self):
        meshes = [trimesh.creation.box().apply_translation([i * 2, 0, 0]) for i in range(33)]
        self.assertIn("fragmentation", self.screen(trimesh.util.concatenate(meshes))["flags"])
