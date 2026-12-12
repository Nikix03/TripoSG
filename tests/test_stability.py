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
