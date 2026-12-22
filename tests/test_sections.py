import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image
import numpy as np
import trimesh

from aethryx_sections import fit_sections, reconstruct, surface


class AdaptiveSectionsTests(unittest.TestCase):
    def test_profile_translation_and_rejected_outlier(self):
        rows = [[10,0,0,10,10,1,1],[50,0,0,10,10,0,0]]
        views = {"side":[np.array([15,39])]*60, "front":[np.array([-40,40])]*60}
        fitted,observed = fit_sections(rows,views,60)
        self.assertEqual(len(observed),1)
        self.assertEqual(fitted[0,3],10)
        self.assertAlmostEqual(fitted[0,4],10.96)
        self.assertEqual(rows[0][4],10)
        self.assertRaises(ValueError,fit_sections,rows[::-1],views,60)
        self.assertRaises(ValueError,surface,[(fitted,4)],.0001)

    def test_replay_without_character_assets(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            spec = dict(version=1,axes=dict(front=10,side=10),height=80,step=1,meters_per_unit=.01,
                        parts=dict(core=dict(blend=2,anchors=[[5,0,0,1,1,0,0],
                                                             [40,0,0,9,10,1,1],[75,0,0,1,1,0,0]])))
            path = root/"sections.json"
            path.write_text(json.dumps(spec))
            for view in spec["axes"]:
                Image.new("RGBA",(20,80),"white").save(root/(view+".png"))
            self.assertIsNone(reconstruct(path,root/"cancel",lambda:True))
            self.assertFalse((root/"cancel").exists())
            result = reconstruct(path,root/"model")
            mesh = trimesh.load(result,force="mesh")
            self.assertTrue(mesh.is_volume)
            self.assertAlmostEqual(mesh.extents[1],.70,delta=.03)
            self.assertRaises(FileExistsError,reconstruct,path,root/"model")
