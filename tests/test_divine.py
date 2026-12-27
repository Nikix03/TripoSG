import json
import struct
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import Mock

import numpy as np
from PIL import Image
import trimesh

from aethryx_divine.finish import measure
from aethryx_divine.pipeline import Pipeline, Request, check_glb
from aethryx_divine.references import clean_foreground, panels, reviewed_panels
from aethryx_divine.rig import DIGITS, fit, skeleton, weights
from aethryx_divine.unity_bridge import install_tools


class GenesisTests(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.req=Request("Test",["test.png"],"blank.blend","blender.exe","Unity","Unity.exe")

    def test_partition_only_at_gutters(self):
        image=np.zeros((90,300,3),"uint8")
        for i in (3,103,203):
            image[10:80,i:i+93]=200
        boxes=panels(Image.fromarray(image))
        self.assertEqual(boxes,[(i,0,i+93,90) for i in (3,103,203)])
        self.assertEqual(panels(Image.new("RGB",(90,200))),[(0,0,90,200)])

    def test_alpha_retains_main_subject(self):
        im=np.zeros((200,100,4),"uint8")
        im[5:185,20:90]=255
        im[1:4,1:4]=255
        fg=clean_foreground(Image.fromarray(im),None)
        self.assertEqual(fg.size,(70,180))
        with self.assertRaises(ValueError):
            clean_foreground(Image.new("RGBA",(10,20)),None)

    def test_unknown_atlas_no_private_crops(self):
        path=self.root/"nikifinal2.png"
        im=Image.new("RGB",(1536,1024))
        im.save(path)
        (self.root/"MultiView_Analysis.json").write_text(json.dumps(
            {"sources":{path.name:{"sha256":"0000","pixels":list(im.size)}}}))
        self.assertFalse(reviewed_panels(path,im,self.root/"cage.blend"))

    def test_anatomical_weights(self):
        points=np.random.default_rng(27).uniform([-.34,-.16,.01],[.34,.14,1.61],(5000,3))
        for group in ("hair","body","head","garment","earring"):
            fields=weights(points,group)
            np.testing.assert_allclose(sum(fields.values()),1)
            self.assertTrue(all((w>=0).all() for w in fields.values()))
        for sign,name in ((-1,"Right"),(1,"Left")):
            for digit,(_,end) in DIGITS.items():
                point=np.array([end])*[sign,1,1]/1000
                self.assertAlmostEqual(weights(point,"body")[name+digit+"Distal"][0],1)

    def test_rest_alignment_and_non_destructive_fit(self):
        profile=dict(waist=.08,hips=-.05,depth=.04)
        original=np.array([[.07,.01,1.26],[.14,.1,1.08],[.1,-.08,.01]])
        before=original.copy()
        result=fit(original,profile)
        np.testing.assert_array_equal(before,original)
        self.assertGreater(result[0,0],original[0,0])
        self.assertGreater(result[-1,2],0)
        rig=skeleton(profile)
        self.assertEqual(len(rig),59)
        for name,(parent,a,b) in rig.items():
            self.assertTrue(parent in rig or name=="Hips")
            self.assertGreater(np.linalg.norm(a-b),.001)

    def test_guide_requires_upright_surface(self):
        guide=self.root/"guide.glb"
        trimesh.creation.box((.6,1,.5)).export(guide)
        with self.assertRaises(ValueError):
            measure(guide,self.root)

    def test_verified_recovery_and_new_attempt(self):
        def stage(job,action):
            job.restart=6
            job.stage(0,["a"],action)
        def build(folder):
            (folder/"file").write_text("a")
            return [folder/"file"]
        run=Pipeline(self.root,self.req,Event(),Mock())
        stage(run,build)
        previous=run.paths["Referencias"]
        second=Pipeline(self.root,self.req,Event(),Mock())
        stage(second,lambda _:self.fail("Repeated a verified stage"))
        self.assertEqual(second.paths["Referencias"],previous)
        (previous/"file").write_text("edited")
        stage(second,build)
        self.assertNotEqual(previous,second.paths["Referencias"])
        self.assertEqual((previous/"file").read_text(),"edited")

    def test_cancel_and_invalid_destination(self):
        cancelled=Event()
        cancelled.set()
        job=Pipeline(self.root,self.req,cancelled,Mock())
        with self.assertRaises(InterruptedError):
            job.stage(0,[],Mock())
        self.req.name="../bad"
        with self.assertRaises(ValueError):
            job.run()

    def test_reject_active_visemes_on_open(self):
        path=self.root/"exchange.glb"
        for field in ("meshes","nodes"):
            for value in (0,1):
                data=json.dumps({"skins":[{}],"images":[{}],field:[{"weights":[0,value]}]}).encode()
                path.write_bytes(struct.pack("<4sIII4s",b"glTF",2,len(data)+20,len(data),b"JSON")+data)
                if value:
                    with self.assertRaisesRegex(ValueError,"neutra"):
                        check_glb(path)
                else:
                    check_glb(path)

    def test_existing_unity_tools_stay_intact(self):
        version=install_tools(self.root)
        self.assertEqual(install_tools(self.root),version)
        script=next(self.root.rglob("GenesisReview.cs"))
        script.write_text("custom")
        with self.assertRaises(ValueError):
            install_tools(self.root)
        self.assertEqual(script.read_text(),"custom")
