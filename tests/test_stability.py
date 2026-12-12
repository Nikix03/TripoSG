import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from scripts.stability import ramp, stabilize


class StabilityTests(unittest.TestCase):
    def test_bounded_monotone_transition(self):
        x = np.linspace(-1, 2, 301)
        y = ramp(x)
        self.assertTrue(np.all(np.diff(y) >= 0))
        np.testing.assert_allclose(ramp(np.array([-1., 0., .5, 1., 2.])), [0, 0, .5, 1, 1])

    def test_unknown_source_rejected(self):
        with TemporaryDirectory() as root:
            path = Path(root)/"source.glb"
            path.write_bytes(b"other")
            with self.assertRaises(ValueError):
                stabilize(path, path)
            self.assertEqual(path.read_bytes(), b"other")

    def test_shared_boundaries_and_motion_on_local_candidate(self):
        from aethryx_rig import _GlbBuffers
        from scripts.stability import evaluate
        from scripts.stability_seams import gaps
        candidate = Path(__file__).resolve().parents[1]/"user_images"/"stable.glb"
        if not candidate.is_file():
            self.skipTest("Se requiere la copia privada de Stability")
        g = _GlbBuffers(candidate.read_bytes())
        pose = {"LeftUpperArm": (0, 0, 30), "RightUpperArm": (0, 0, -30),
                "Head": (0, 10, 0), "cabello-largo-617-junta-1": (8, 0, 0),
                "RightLowerLeg": (25, 0, 0)}
        self.assertEqual(max(gaps(g, pose).values()), 0.)
        stats = evaluate(g, pose)
        self.assertEqual(stats["faces"], 70000)
        self.assertEqual(stats["intersections"], 0)
        self.assertGreater(stats["right_boot"], .08)
        self.assertGreater(min(stats["right_sleeve"], stats["left_sleeve"]), .12)
        self.assertLess(stats["left_boot"], .001)
        mesh = g.document["meshes"][0]
        targets = mesh["primitives"][0]["targets"]
        speech = [g.packed(t["POSITION"]) for name, t in zip(mesh["extras"]["targetNames"], targets)
                  if name.startswith("vrc.v_")]
        self.assertEqual(len({a.tobytes() for a in speech if a.any()}), 15)
