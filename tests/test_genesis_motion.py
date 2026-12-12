from pathlib import Path
import unittest

import numpy as np

from aethryx_rig import _GlbBuffers
from scripts.genesis_motion import TRUNK, evaluate, mobility, read, skeleton
from scripts.motion_blink import check


class GenesisMotionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]/"user_images"
        if not (root/"motion-final.glb").exists():
            raise unittest.SkipTest("Se requiere la copia privada de Motion")
        cls.old, cls.new = [_GlbBuffers((root/name).read_bytes())
                            for name in ("refined.glb", "motion-final.glb")]

    def test_trunk(self):
        self.assertEqual(evaluate(self.old, TRUNK)["intersections"], 16)
        report = evaluate(self.new, TRUNK)
        self.assertEqual(report["intersections"], 0)
        self.assertEqual(report["faces"], 70000)
        before, after = mobility(self.old), mobility(self.new)
        for key in before:
            self.assertGreater(after[key], before[key]*.95)

    def test_blink(self):
        result = check(self.new, 320)
        self.assertFalse(any(r["intersections"] for r in result.values()))
        for key, coverage in (("Blink_0.0", [0, 0]), ("Blink_1.0", [1, 1]),
                              ("BlinkLeft_1.0", [1, 0]), ("BlinkRight_1.0", [0, 1])):
            self.assertEqual(result[key]["coverage"], coverage)
        for mesh in self.new.document["meshes"][4:]:
            self.assertNotIn("targets", mesh["primitives"][0])

    def test_assets_and_visemes(self):
        self.assertEqual(len(skeleton(self.new)[0]), 57)
        for key in ("materials", "images", "textures", "nodes", "skins"):
            self.assertEqual(self.old.document[key], self.new.document[key])
        for a, _ in read(self.new):
            np.testing.assert_allclose(a["WEIGHTS_0"].sum(1), 1, atol=2e-7)
        def speech(g):
            body = g.document["meshes"][0]
            return {name: g.packed(target["POSITION"]) for name, target in
                    zip(body["extras"]["targetNames"], body["primitives"][0]["targets"])
                    if name.startswith("vrc.v_")}
        old, new = speech(self.old), speech(self.new)
        self.assertEqual(len(new), 15)
        for name, delta in old.items():
            np.testing.assert_array_equal(new[name][:len(delta)], delta)
            self.assertFalse(new[name][len(delta):].any())
