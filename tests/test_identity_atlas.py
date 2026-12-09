import unittest

import numpy as np
from PIL import Image

from scripts.repair_identity_atlas import tint_atlas


class IdentityAtlasTests(unittest.TestCase):
    def test_localized_tint_preserves_other_pixels_and_alpha(self):
        source = np.full((20, 20, 4), 111, dtype=np.uint8)
        mask = np.zeros((20, 20), dtype=np.uint8)
        mask[8, 11] = 255
        out, count = tint_atlas(Image.fromarray(source), [(Image.fromarray(mask), (222, 90, 160))])
        result = np.asarray(out)
        self.assertEqual(count, 1)
        self.assertGreater(result[8, 11, 0], result[8, 11, 1])
        np.testing.assert_array_equal(result[mask == 0], source[mask == 0])
        np.testing.assert_array_equal(result[..., 3], source[..., 3])

    def test_overlap_and_excess_coverage_are_rejected(self):
        source = Image.new("RGBA", (20, 20))
        mask = Image.new("L", source.size)
        mask.putpixel((0, 0), 255)
        with self.assertRaises(ValueError):
            tint_atlas(source, [(mask, (0, 0, 0))] * 2)
        with self.assertRaises(ValueError):
            tint_atlas(source, [(Image.new("L", source.size, 255), (0, 0, 0))])
