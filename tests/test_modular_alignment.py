import unittest

import numpy as np

from aethryx_modular_alignment import review_donor_alignment


class ModularAlignmentTests(unittest.TestCase):
    def test_independent_holdout_and_uv_are_required(self):
        fit = np.array([[0., 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]])
        holdout = np.array([[.5, .1, .7], [.8, .3, .4]])
        rotation = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]])
        target = fit @ rotation.T * 2 + 3
        check = holdout @ rotation.T * 2 + 3
        result = review_donor_alignment(fit, target, holdout, check, donor_has_uv=True)
        self.assertEqual(result["blockers"], [])
        self.assertLess(result["holdout_error"], 1e-10)
        bad = review_donor_alignment(fit, target, holdout, check + .4, donor_has_uv=False)
        self.assertEqual(bad["blockers"], ["spatial_mismatch", "missing_donor_uv"])
        with self.assertRaises(ValueError):
            review_donor_alignment(fit, target, fit[:2], target[:2], donor_has_uv=True)
        with self.assertRaises(ValueError):
            review_donor_alignment(fit, target, holdout[[0, 0]], check, donor_has_uv=True)
