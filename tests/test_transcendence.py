import unittest
import numpy as np

from scripts.renaissance.transcendence.model import Eye, look_at, ribbon, envelope, span_error


class OrbitalSurface(unittest.TestCase):
    def setUp(self):
        self.eye = Eye(.42,.23,.26,0,.02,.055)
        self.grid = self.eye.patch(1,lambda x,y:x**2)

    def test_gaze_moves_in_depth(self):
        new = look_at(self.grid,.9,-.61)
        self.assertGreater(np.linalg.norm(new[52,28]-self.grid[52,28]),.02)
        self.assertGreater(abs(new[52,28,2]-self.grid[52,28,2]),.01)
        np.testing.assert_allclose(new[[0,-1]],self.grid[[0,-1]])
        np.testing.assert_allclose(look_at(self.grid,0,0),self.grid,atol=1e-10)

    def test_no_axis_inversion(self):
        for x in (-1,1):
            for y in (-1,1):
                p = look_at(self.grid,x,y)
                self.assertTrue((np.diff(p[:,:,0],axis=0)>0).all())
                self.assertTrue((np.diff(p[1:-1,:,1],axis=1)>0).all())

    def test_invalid_input(self):
        for x in (1.1,np.nan):
            with self.assertRaises(ValueError):
                look_at(self.grid,x,0)
        with self.assertRaises(ValueError):
            Eye(1,2,3,4,5,6)

    def test_mirror(self):
        other = self.eye.patch(-1,lambda x,y:x**2)
        np.testing.assert_allclose(self.grid*[-1,1,1],other)

    def test_ribbon_frame(self):
        path = [[0,0,0,1,.2],[0,1,0,.4,.11],[1,2,0,.05,.03]]
        p = ribbon(path,17,12,[0,0,1]).reshape(17,12,3)
        self.assertGreater(np.ptp(p[0,:,0]),np.ptp(p[-1,:,0]))
        with self.assertRaises(ValueError):
            ribbon([[0,0,0,1,1],[0,0,1,1,1]],8,12,[0,0,1])

    def test_silhouette(self):
        image = np.zeros((40,100,3))
        image[11:21,10:80] = 120
        rows = [0,.4,1]
        spans = envelope(image,rows)
        self.assertEqual(spans,[None,[.1,.8],None])
        self.assertEqual(span_error(spans,envelope(np.repeat(image,2,axis=1),rows)),0)
        self.assertIsNone(span_error([None],[None]))
