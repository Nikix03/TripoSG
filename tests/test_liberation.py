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
