import unittest

import numpy as np
from scripts.renaissance.awakening.anime import PROFILES, FIELDS, eye, skin, ramp, maps


class AnimeFields(unittest.TestCase):
    palette = {"pink": [250, 82, 191], "blue": [84, 220, 255],
               "skin": [252, 184, 166], "lip": [248, 124, 140]}

    def test_eye_identity_and_reflection(self):
        u = np.array([.5, .5, .5-1.67/40])
        v = np.array([.5, .5-5/28, .5+2.45/28])
        for side, name, channel in [(-1, "Rose", 0), (1, "Azure", 2)]:
            data = eye(u, v, side, self.palette, .52)
            iris = data[name]
            self.assertLess(iris[0].max(), 40)
            self.assertGreater(iris[1, channel], 200)
            self.assertGreater(iris[2].min(), data[name+"Base"][2].max())

    def test_skin_is_symmetric_except_key_light(self):
        c = skin(np.array([.25, .75, .5]), np.full(3, 1-96/140), self.palette)
        self.assertLess(c["SilkRough"][0], c["SilkRough"][2])
        np.testing.assert_allclose(c["Peach"][0], c["Peach"][1])

    def test_bad_calibration(self):
        for side, ratio in ((0, .5), (1, .9), (-1, np.nan)):
            with self.assertRaises(ValueError):
                eye(.5, .5, side, self.palette, ratio)
        with self.assertRaises(ValueError):
            next(maps({}, 320))

    def test_profiles(self):
        self.assertEqual(len(PROFILES), 4)
        for values in PROFILES.values():
            self.assertEqual(len(values), len(FIELDS))
            self.assertTrue(np.isfinite(values).all())
        self.assertEqual(PROFILES["Performance Anime"][FIELDS.index("scatter")], 0.)
        np.testing.assert_allclose(ramp(np.array([-1., .5, 2.])), [0., .5, 1.])

    def test_chunk_broadcasting(self):
        profile = {"ratios": {"iris_to_aperture": .52},
                   "samples": {k: {"srgb": v} for k, v in self.palette.items()}}
        row, data = next(maps(profile, 1024))
        self.assertEqual(row, 0)
        self.assertEqual(len(data), 6)
        for name, block in data.items():
            self.assertEqual(block.shape[:2], (128, 1024))
            self.assertEqual(block.dtype, np.uint8)
