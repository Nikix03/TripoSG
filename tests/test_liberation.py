import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from aethryx_liberation import anchor, split


class LiberationTests(unittest.TestCase):
    def test_anchor_replaces_all_influences(self):
        joints = np.arange(12).reshape(3, 4)
        weights = np.full((3, 4), .25)
        anchor(joints, weights, 4)
        self.assertTrue((joints == 4).all())
        np.testing.assert_array_equal(weights, [[1, 0, 0, 0]]*3)

    def test_unknown_input_cannot_overwrite(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"source.glb"
            path.write_bytes(b"other")
            with self.assertRaises(ValueError):
                split(path, path)
            self.assertEqual(path.read_bytes(), b"other")

    def test_controls_localized_distinct(self):
        from scripts.liberation_face import controls
        vertices = np.array([[0, .361, .12], [.011, .37, .13], [.033, .41, .11],
                             [0, .371, -.1], [.21, .371, .13]])
        shapes = controls(vertices)
        speech = [v for k, v in shapes.items() if k.startswith("vrc.v_")]
        self.assertEqual(len({v.tobytes() for v in speech}), 15)
        for delta in shapes.values():
            self.assertTrue(np.any(delta))
            self.assertFalse(np.any(delta[-2:]))

    def test_chain_identity_and_deterministic_pose_verdict(self):
        from scripts.liberation_seams import compare_poses
        from aethryx_tools import answer_local_question
        before = dict(output_sha256="a", arm={"intersections": 213})
        after = dict(source_sha256="b", output_sha256="c")
        with self.assertRaises(ValueError):
            compare_poses(before, after)
        after["source_sha256"] = "a"
        for k in ("LeftUpperArm", "RightUpperArm", "LeftIndexProximal", "RightLowerLeg"):
            after[k] = {"intersections": 12}
        review = compare_poses(before, after)
        answer = answer_local_question("Compara poses", {"last_liberation_review": review})
        self.assertTrue(answer["blocked"])
        self.assertIn("213 → 12", answer["recommendation"])
        self.assertFalse(answer["delivery_approved"])
