import unittest

import numpy as np

from pathlib import Path
from tempfile import TemporaryDirectory
import trimesh

from aethryx_geometry_recovery import sha256_file
from aethryx_modular_alignment import review_donor_alignment, review_mesh_registration


class ModularAlignmentTests(unittest.TestCase):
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
