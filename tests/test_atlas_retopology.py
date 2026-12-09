import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image
import trimesh

from scripts.retopology_atlas import propose


class AtlasRetopologyTests(unittest.TestCase):
    def test_textured_grid_round_trip_preserves_source_and_topology(self):
        axis = np.linspace(0, 1, 65)
        uv = np.stack(np.meshgrid(axis, axis), axis=-1).reshape(-1, 2)
        vertices = np.column_stack((uv, np.zeros(len(uv))))
        row, col = np.indices((64, 64))
        a = (row * 65 + col).ravel()
        faces = np.concatenate((np.column_stack((a, a + 1, a + 66)),
                                np.column_stack((a, a + 66, a + 65))))
        material = trimesh.visual.material.PBRMaterial(baseColorTexture=Image.new("RGB", (10, 10), "cyan"))
        visual = trimesh.visual.TextureVisuals(uv=uv, material=material)
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "original.glb"
            trimesh.Trimesh(vertices=vertices, faces=faces, visual=visual, process=False).export(source)
            original = source.read_bytes()
            with self.assertRaises(ValueError):
                propose(source, len(faces))
            payload, metrics = propose(source, 7900)
            self.assertIsNotNone(payload)
            self.assertLess(metrics["faces_out"], metrics["faces_in"])
            self.assertEqual(source.read_bytes(), original)
            self.assertTrue(metrics["review_required"])
            self.assertEqual(metrics["topology_in"], metrics["topology_out"])
            self.assertEqual(metrics["status"], "review_candidate")
