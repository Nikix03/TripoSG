import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from aethryx_vision import analyze, detail_grid, eye_samples, panels


class VisionTest(unittest.TestCase):
    def test_front_controls_are_bounded_and_sampled(self):
        from vision_candidate import parameters
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            Image.new("RGB",(40,100),"#654321").save(folder/"panel-1.png")
            Image.new("L",(40,100),255).save(folder/"hair.png")
            eye = dict(rgb=[10,20,30],box=[0,0,15,6],center=[8,10])
            panel = dict(box=[0,0,40,100],number=1,eyes=[eye,dict(eye,center=[32,10])],
                         measured_2d=dict(eye_distance_px=24))
            result = parameters(folder,panel)
            self.assertEqual(result["eye_width"],.8)
            self.assertEqual(result["tips"],["#654321"]*2)
            self.assertEqual(result["eyes"],["#0a141e"]*2)
            self.assertRaises(ValueError,parameters,folder,dict(panel,eyes=[]))

    def test_touching_and_grid(self):
        mask = np.zeros((100,100),bool)
        mask[:,5:35] = mask[:,65:95] = True
        mask[55,:] = True
        self.assertEqual(panels(mask),[(0,0,50,100),(50,0,100,100)])
        rgb = np.zeros((120,160,3),np.uint8)
        for y in (10,80):
            for x in (12,90):
                rgb[y:y+20,x:x+30] = 255
        self.assertEqual(len(detail_grid(rgb)),4)

    def test_eyes_need_evidence(self):
        rgb = np.zeros((30,50,3),np.uint8)
        rgb[5:10,10:20] = (180,30,75)
        self.assertIsNone(eye_samples(rgb,rgb.any(2))[1])
        rgb[5:10,30:40] = (15,180,220)
        self.assertTrue(eye_samples(rgb,rgb.any(2))[1])
        rgb[5:10,30:40] = (180,30,75)
        self.assertFalse(eye_samples(rgb,rgb.any(2))[1])

    def test_local_layers_and_cancel(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            rgba = np.zeros((100,40,4),np.uint8)
            rgba[:,5:35,3] = 255
            path = base/"image.png"
            Image.fromarray(rgba).save(path)
            raw = np.zeros((19,100,40),bool)
            raw[0,:10,10:30] = True
            np.save(base/"layers.npy",raw)
            result = analyze([path],base/"ok",layers={1:base/"layers.npy"})
            panel = result["images"][0]["panels"][0]
            self.assertEqual(panel["regions"]["hair"]["area"],200)
            self.assertIsNone(panel["depth"])
            self.assertTrue((base/"ok/1/overlay.png").exists())
            self.assertRaises(FileExistsError,analyze,[path],base/"ok")
            self.assertRaises(ValueError,analyze,[path]*5,base/"bad")
            self.assertIsNone(analyze([path],base/"stop",cancelled=lambda:True))
            self.assertFalse((base/"stop/manifest.json").exists())
