import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image
import trimesh

from scripts.partition_iris_surfaces import partition_iris_surfaces


class IrisSurfaceTests(unittest.TestCase):
    def test_partition_preserves_every_triangle_and_names_material_slots(self):
        mesh = trimesh.creation.icosphere(subdivisions=3)
        image = Image.new("RGB", (8, 8), "white")
        mesh.visual = trimesh.visual.TextureVisuals(
            uv=(mesh.vertices[:, :2] + 1) / 2,
            material=trimesh.visual.material.PBRMaterial(baseColorTexture=image),
        )
        with tempfile.TemporaryDirectory() as folder:
            source, output = (Path(folder) / name for name in ("native.glb", "partition.glb"))
            mesh.export(source)
            initial = source.read_bytes()
            with self.assertRaises(ValueError):
                partition_iris_surfaces(source, output, {"iris_pink": [1], "iris_cyan": [1]})
            report = partition_iris_surfaces(source, output, {"iris_pink": [1], "iris_cyan": [2]})
            self.assertEqual(sum(report["faces"].values()), len(mesh.faces))
            self.assertFalse(report["independent_eyeballs"])
            self.assertEqual(source.read_bytes(), initial)
            scene = trimesh.load(output, force="scene", process=False)
            for piece in scene.geometry.values():
                np.testing.assert_array_equal(piece.visual.material.baseColorTexture, image)
            with self.assertRaises(FileExistsError):
                partition_iris_surfaces(source, output, {"iris_pink": [1], "iris_cyan": [2]})
