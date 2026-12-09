import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image
from trimesh.visual.material import PBRMaterial
from trimesh.visual.texture import TextureVisuals

from aethryx_geometry_recovery import (
    analyze_geometry,
    optimize_geometry_copy,
    repair_geometry_copy,
    sha256_file,
)


class GeometryRecoveryTests(unittest.TestCase):
    def test_retopology_rejects_textured_mesh_before_splitting_uv_seams(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source, output = root / "texture.glb", root / "optimized.glb"
            mesh = trimesh.creation.box()
            mesh.visual = TextureVisuals(uv=np.zeros((len(mesh.vertices), 2)),
                                         material=PBRMaterial(baseColorTexture=Image.new("RGB", (2, 2))))
            mesh.export(source)
            with patch("aethryx_geometry_recovery._component_entries") as split:
                result = optimize_geometry_copy(source, output, 4)
            self.assertEqual(result["status"], "rejected")
            split.assert_not_called()
            self.assertFalse(output.exists())

    def _save_scene(self, path, meshes):
        scene = trimesh.Scene()
        for index, (mesh, transform) in enumerate(meshes):
            scene.add_geometry(
                mesh,
                geom_name=f"geometry-{index}",
                node_name=f"node-{index}",
                transform=transform,
            )
        scene.export(str(path), file_type="glb")

    def test_inventory_keeps_topology_separate_from_semantic_classification(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "source.glb"
            moved = trimesh.creation.box()
            transform = trimesh.transformations.translation_matrix([3, 0, 0])
            self._save_scene(path, [
                (trimesh.creation.box(), np.eye(4)),
                (moved, transform),
            ])
            before = sha256_file(path)

            report = analyze_geometry(path, detect_intersections=False)

            self.assertEqual(report["status"], "available")
            self.assertEqual(report["summary"]["components"], 2)
            self.assertEqual(len(report["components"]), 2)
            self.assertTrue(all(item["classification"] == "unreviewed"
                                for item in report["components"]))
            self.assertTrue(all(item["watertight"] for item in report["components"]))
            self.assertEqual(report["self_intersections"]["status"], "not_requested")
            self.assertEqual(sha256_file(path), before)
            np.testing.assert_allclose(report["bounds"], [[-0.5, -0.5, -0.5],
                                                          [3.5, 0.5, 0.5]])

    def test_repair_removes_zero_surface_geometry_and_fixes_inward_normals(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "source.glb"
            output = root / "recovered.glb"
            sphere = trimesh.creation.icosphere(subdivisions=1)
            sphere.invert()
            degenerate = trimesh.Trimesh(
                vertices=[[0., 0., 0.], [.1, 0., 0.], [.2, 0., 0.]],
                faces=[[0, 1, 2]],
                process=False,
            )
            self._save_scene(source, [(sphere, np.eye(4)), (degenerate, np.eye(4))])
            source_bytes = source.read_bytes()

            result = repair_geometry_copy(source, output)

            self.assertEqual(result["status"], "available", result)
            self.assertTrue(result["source_preserved"])
            self.assertEqual(result["before"]["components"], 2)
            self.assertEqual(result["after"]["components"], 1)
            self.assertEqual(result["after"]["positive_volume_components"], 1)
            self.assertEqual(result["after"]["selected_self_intersection_faces"], 0)
            self.assertEqual(source.read_bytes(), source_bytes)
            recovered = trimesh.load(str(output), force="scene", process=False)
            mesh = next(iter(recovered.geometry.values()))
            self.assertTrue(mesh.is_volume)
            self.assertGreater(mesh.volume, 0)
            np.testing.assert_allclose(mesh.bounds, sphere.bounds)

    def test_repair_refuses_to_overwrite_the_source(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "source.glb"
            trimesh.creation.box().export(str(source), file_type="glb")
            before = source.read_bytes()

            result = repair_geometry_copy(source, source)

            self.assertEqual(result["status"], "rejected")
            self.assertEqual(source.read_bytes(), before)

    def test_optimization_preserves_instances_and_rejects_impossible_budget(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "source.glb"
            output = root / "same-complexity.glb"
            left = trimesh.creation.box()
            right = trimesh.creation.box()
            transform = trimesh.transformations.translation_matrix([3, 0, 0])
            self._save_scene(source, [(left, np.eye(4)), (right, transform)])
            original = source.read_bytes()

            result = optimize_geometry_copy(source, output, 24)

            self.assertEqual(result["status"], "available", result)
            self.assertEqual(result["components_before"], 2)
            self.assertEqual(result["components_after"], 2)
            self.assertTrue(result["components_preserved"])
            self.assertEqual(source.read_bytes(), original)
            loaded = trimesh.load(str(output), force="scene", process=False)
            self.assertEqual(len(loaded.graph.nodes_geometry), 2)
            np.testing.assert_allclose(loaded.bounds, [[-0.5, -0.5, -0.5],
                                                       [3.5, 0.5, 0.5]])

            impossible = optimize_geometry_copy(source, root / "impossible.glb", 4)
            self.assertEqual(impossible["status"], "rejected")
            self.assertFalse((root / "impossible.glb").exists())
            self.assertEqual(source.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
