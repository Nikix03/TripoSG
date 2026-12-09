import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

from scripts.inference_triposg import run_triposg


class TripoSGResolutionTests(unittest.TestCase):
    @patch("scripts.inference_triposg.prepare_image", return_value="crop")
    def test_local_resolution_reaches_the_decoder(self, prepared):
        sample = (np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]]), np.array([[0, 1, 2]]))
        pipe = Mock(return_value=SimpleNamespace(samples=[sample]))
        pipe.device = "cpu"
        for requested, expected in ((128, (7, 7)), (256, (8, 8)), (512, (8, 9))):
            mesh = run_triposg(pipe, "source.png", None, 42, resolution=requested)
            kwargs = pipe.call_args.kwargs
            self.assertEqual((kwargs["dense_octree_depth"], kwargs["hierarchical_octree_depth"]), expected)
            self.assertEqual(kwargs["generator"].initial_seed(), 42)
            self.assertEqual(len(mesh.faces), 1)
        with self.assertRaises(ValueError):
            run_triposg(pipe, "source.png", None, 42, resolution=384)
        self.assertEqual(prepared.call_count, 3)
