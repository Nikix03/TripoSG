import tempfile
import unittest
from pathlib import Path

import trimesh
from face_quality import screen_head


class FaceQualityTests(unittest.TestCase):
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
