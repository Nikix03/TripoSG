import unittest

import numpy as np

from scripts.extract_identity_patches import (
    consensus, expand_supported_patches, register_mask, summarize_patch_evidence,
)


class IdentityPatchTests(unittest.TestCase):
    def test_votes_require_multiple_visible_views_and_reject_conflicts(self):
        ids = np.array([[0, 0, 1, 1, 2, 2, -1]])
        first = np.array([[1, 1, 2, 2, 3, 3, 4]])
        second = np.array([[1, 1, 0, 0, 3, 3, 4]])
        third = np.array([[0, 0, 0, 0, 4, 4, 4]])
        np.testing.assert_array_equal(consensus([ids] * 3, [first, second, third], 4), [1, 0, 0, 0])

    def test_ambiguous_pixels_and_invalid_face_ids(self):
        ids = np.array([[0, 0, 0, 0]])
        labels = np.array([[1, 1, 2, 2]])
        np.testing.assert_array_equal(consensus([ids] * 2, [labels] * 2, 1), [0])
        with self.assertRaises(ValueError):
            consensus([ids + 1], [labels], 1)

    def test_registration_improves_overlap_and_preserves_discrete_labels(self):
        labels = np.zeros((100, 100), dtype=np.uint8)
        labels[25:75, 25:75] = 4
        visible = np.zeros_like(labels, dtype=bool)
        visible[27:77, 32:82] = True
        registered, before, after, _ = register_mask(labels, visible)
        self.assertLess(before, after)
        self.assertEqual(after, 1.)
        self.assertEqual(set(np.unique(registered)), {0, 4})

    def test_patch_growth_uses_only_matching_evidence_and_smooth_adjacency(self):
        seeds = np.array([4, 0, 0, 0, 0])
        support = np.array([4, 4, 5, 0, 4])
        adjacency = np.array([[0, 1], [1, 2], [1, 3], [3, 4]])
        np.testing.assert_array_equal(expand_supported_patches(seeds, support, adjacency), [4, 4, 0, 0, 0])

    def test_evidence_reports_conflicts_and_growth_as_distinct_counts(self):
        votes = np.zeros((3, 8), dtype=np.uint8)
        votes[:, 4] = [2, 1, 1]
        votes[2, 5] = 1
        report = summarize_patch_evidence(votes, np.array([4, 0, 0]), np.array([4, 4, 0]))
        self.assertEqual(report["hair"]["faces_with_conflicting_vote"], 1)
        self.assertEqual(report["hair"]["consensus_faces"], 1)
        self.assertEqual(report["hair"]["adjacency_added_faces"], 1)
        self.assertAlmostEqual(report["hair"]["selected_fraction_of_supported"], 2 / 3)
        self.assertIsNone(report["hands"]["selected_fraction_of_supported"])
