import unittest

import json

import numpy as np

from pathlib import Path
from tempfile import TemporaryDirectory
import trimesh

from aethryx_geometry_recovery import sha256_file
from aethryx_modular_alignment import (review_donor_alignment, review_mesh_registration, save_hybrid_review,
                                       save_icp_review, summarize_icp_review)
from scripts.review_projected_landmarks import lift_front_pixels


class ModularAlignmentTests(unittest.TestCase):
    def test_pixel_rays_distinguish_visible_and_hidden_layers_from_each_side(self):
        mesh = trimesh.creation.box()
        for front_z in (1, -1):
            visible, outside = lift_front_pixels(mesh, mesh.bounds, [[49.5, 49.5], [0, 0]],
                                                 (100, 100), front_z)
            np.testing.assert_allclose(visible["position"], [0, 0, .5 * front_z])
            self.assertEqual(visible["depth_layers"], 2)
            self.assertAlmostEqual(visible["depth_span"], 1)
            np.testing.assert_allclose(visible["visible_normal"], [0, 0, front_z])
            self.assertIsNone(outside)

    def test_icp_holdout_changes_scores_without_changing_the_fit(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            surface = root / "surface.glb"
            mesh = trimesh.creation.icosphere(subdivisions=2)
            mesh.visual = trimesh.visual.TextureVisuals(uv=mesh.vertices[:, :2] * .5 + .5)
            mesh.export(surface)
            digest = sha256_file(surface)
            anchors = root / "anchors.json"
            landmarks = {
                str(index): {"role": "fit" if index in (0, 1, 4, 8) else "holdout",
                             "donor": mesh.vertices[index].tolist(), "target": mesh.vertices[index].tolist()}
                for index in (0, 1, 4, 8, 9, 10)
            }
            spec = {"donor_sha256": digest, "target_sha256": digest, "landmarks": landmarks}
            anchors.write_text(json.dumps(spec), encoding="utf-8")
            baseline = save_icp_review(surface, surface, anchors, root / "first.json")
            landmarks["9"]["target"] = mesh.vertices[11].tolist()
            anchors.write_text(json.dumps(spec), encoding="utf-8")
            report = save_icp_review(surface, surface, anchors, root / "second.json")
            self.assertTrue(report["surface_iterations"])
            np.testing.assert_allclose(report["refined_transform"], baseline["refined_transform"])
            self.assertGreater(report["refined_holdout_error"], baseline["refined_holdout_error"])
            self.assertTrue(summarize_icp_review(report)["blocked"])

    def test_bounded_nonrigid_fit_preserves_faces_uv_and_node_transform(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            donor, target = root / "donor.glb", root / "target.glb"
            mesh = trimesh.creation.icosphere(subdivisions=2)
            uv = mesh.vertices[:, :2] * .5 + .5
            mesh.visual = trimesh.visual.TextureVisuals(uv=uv)
            transform = trimesh.transformations.translation_matrix([2., 1., -1.])
            scene = trimesh.Scene()
            scene.add_geometry(mesh, transform=transform)
            scene.export(donor)
            displaced = mesh.copy()
            displaced.vertices[:, 2] += .14 * np.square(displaced.vertices[:, 0])
            target_scene = trimesh.Scene()
            target_scene.add_geometry(displaced, transform=transform)
            target_scene.export(target)
            points = np.arange(0, len(mesh.vertices), 7)
            annotations = {"donor_sha256": sha256_file(donor), "target_sha256": sha256_file(target),
                           "landmarks": {
                               str(i): {"role": "holdout" if i % 4 == 0 else "fit",
                                        "donor": (mesh.vertices[i] + transform[:3, 3]).tolist(),
                                        "target": (displaced.vertices[i] + transform[:3, 3]).tolist()}
                               for i in points}}
            manifest = root / "landmarks.json"
            manifest.write_text(json.dumps(annotations), encoding="utf-8")
            output = root / "hybrid.glb"
            result = save_hybrid_review(donor, target, manifest, root / "fit.json", output)
            self.assertEqual(result["status"], "visual_review_required")
            self.assertLess(result["holdout_error"], result["alignment"]["holdout_error"])
            self.assertEqual(result["flipped_or_degenerate_faces"], 0)
            recovered = trimesh.load(output, force="scene", process=False)
            matrix, name = recovered.graph[recovered.graph.nodes_geometry[0]]
            np.testing.assert_allclose(matrix, transform)
            np.testing.assert_array_equal(recovered.geometry[name].faces, mesh.faces)
            np.testing.assert_allclose(recovered.geometry[name].visual.uv, uv, atol=1e-6)
            self.assertEqual(sha256_file(donor), annotations["donor_sha256"])
            localized = save_hybrid_review(donor, target, manifest, root / "localized.json",
                                           root / "localized.glb", localized=True)
            self.assertEqual(localized["status"], "visual_review_required")
            self.assertEqual(localized["deformation"], "localized")
            for landmark in annotations["landmarks"].values():
                if landmark["role"] == "holdout":
                    landmark["target"] = [0, 0, 0]
                    break
            manifest.write_text(json.dumps(annotations), encoding="utf-8")
            blocked = root / "blocked.glb"
            bad = save_hybrid_review(donor, target, manifest, root / "blocked.json", blocked)
            self.assertIn("landmark_off_surface", bad["blockers"])
            self.assertFalse(blocked.exists())

    def test_hashed_mesh_registration_rejects_off_surface_control(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "box.glb"
            trimesh.creation.box().export(path)
            digest = sha256_file(path)
            points = [[.5, .5, .5], [-.5, .5, .5], [.5, -.5, .5],
                      [.5, .5, -.5], [-.5, -.5, -.5], [0, 0, 0]]
            landmarks = {
                str(index): {"role": "fit" if index < 4 else "holdout",
                             "donor": point, "target": point}
                for index, point in enumerate(points)
            }
            manifest = {"donor_sha256": digest, "target_sha256": digest, "landmarks": landmarks}
            report = review_mesh_registration(path, path, manifest)
            self.assertEqual(report["blockers"], ["missing_donor_uv", "landmark_off_surface"])
            self.assertLess(report["holdout_error"], 1e-10)
            manifest["target_sha256"] = "0" * 64
            with self.assertRaisesRegex(ValueError, "GLB exactos"):
                review_mesh_registration(path, path, manifest)

    def test_independent_holdout_and_uv_are_required(self):
        fit = np.array([[0., 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]])
        holdout = np.array([[.5, .1, .7], [.8, .3, .4]])
        rotation = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]])
        target = fit @ rotation.T * 2 + 3
        check = holdout @ rotation.T * 2 + 3
        result = review_donor_alignment(fit, target, holdout, check, donor_has_uv=True)
        self.assertEqual(result["blockers"], [])
        self.assertLess(result["holdout_error"], 1e-10)
        bad = review_donor_alignment(fit, target, holdout, check + .4, donor_has_uv=False)
        self.assertEqual(bad["blockers"], ["spatial_mismatch", "missing_donor_uv"])
        with self.assertRaises(ValueError):
            review_donor_alignment(fit, target, fit[:2], target[:2], donor_has_uv=True)
        with self.assertRaises(ValueError):
            review_donor_alignment(fit, target, holdout[[0, 0]], check, donor_has_uv=True)
