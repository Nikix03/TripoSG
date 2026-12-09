import unittest

import trimesh

from scripts.review_depth_layers import compare_depth_layers


class DepthLayerTests(unittest.TestCase):
    def test_separation_requires_overlap_and_disjoint_depth(self):
        first = trimesh.creation.box()
        second = first.copy()
        second.apply_translation([0, 0, 2])
        evidence = compare_depth_layers([first, second], 2)
        self.assertEqual(evidence["depth_gap"], 1.)
        self.assertEqual(evidence["convex_footprint_iou"], 1.)
        self.assertTrue(evidence["overlapping_separate_volumes"])
        self.assertTrue(evidence["anatomical_review_required"])
        second.apply_translation([2, 0, 0])
        self.assertFalse(compare_depth_layers([first, second], 2)["overlapping_separate_volumes"])
        self.assertFalse(compare_depth_layers([first, first], 2)["overlapping_separate_volumes"])
