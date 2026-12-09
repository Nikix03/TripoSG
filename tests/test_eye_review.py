from io import BytesIO
import unittest

import numpy as np
import trimesh

from aethryx_modular import EYES
from scripts.build_eye_review import build_eye_review, pose_auxiliary_eyes


class EyeReviewTests(unittest.TestCase):
    def test_glb_round_trip_preserves_independent_eye_pivots_and_textures(self):
        placements = {
            name: {"center": [side * .03, .05, .02], "radii": [.018, .014, .015], "iris": color}
            for name, side, color in zip(EYES, (1, -1), ("#ee82b4", "#81d4f0"))
        }
        scene = build_eye_review(placements)
        reopened = trimesh.load(BytesIO(scene.export(file_type="glb")), file_type="glb",
                                force="scene", process=False)
        textures = []
        for name in EYES:
            transform, geometry = reopened.graph[name]
            eye = reopened.geometry[geometry]
            self.assertTrue(np.allclose(transform[:3, 3], placements[name]["center"]))
            self.assertTrue(np.allclose(eye.bounds.mean(axis=0), 0))
            self.assertEqual(len(eye.visual.uv), len(eye.vertices))
            self.assertLessEqual(np.ptp(eye.visual.uv[eye.faces, 0], axis=1).max(), .5)
            self.assertEqual(eye.visual.material.name, name)
            textures.append(np.asarray(eye.visual.material.baseColorTexture))
        self.assertFalse(np.array_equal(*textures))

        posed = pose_auxiliary_eyes(scene, 12, 7, 5)
        for name in EYES:
            neutral, _ = scene.graph[name]
            rotated, _ = posed.graph[name]
            np.testing.assert_array_equal(neutral[:3, 3], rotated[:3, 3])
            np.testing.assert_allclose(rotated[:3, :3].T @ rotated[:3, :3], np.eye(3), atol=1e-12)
            self.assertFalse(np.allclose(rotated[:3, 2], neutral[:3, 2]))
        self.assertFalse(np.allclose(posed.graph[EYES[0]][0][:3, 2], posed.graph[EYES[1]][0][:3, 2]))

        placements[EYES[0]]["center"] = placements[EYES[1]]["center"]
        with self.assertRaises(ValueError):
            build_eye_review(placements)
