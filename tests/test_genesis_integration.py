from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase, skipUnless
from unittest.mock import patch
import os
import sys
import json
import trimesh

import aethryx_genesis as genesis


class Integration(TestCase):
    def test_without_service(self):
        with patch.dict(os.environ,AETHRYX_GENESIS_ROOT=""):
            self.assertIsNone(genesis.configured())
            with self.assertRaises(RuntimeError):
                genesis.call({"tool":"chat"},Event())

    def test_private_context(self):
        ctx=dict(project_id="secret.aeth",image="private.png",model="private.glb",references=[{"path":"secret"}],
                 component_job_counts={"failed":2,"private":17},mesh_stats={"vertices":3,"faces":1})
        data=genesis.evidence(ctx)
        self.assertEqual(data["jobs"],{"failed":2})
        self.assertEqual(data["reference_count"],1)
        self.assertNotIn("private",json.dumps(data))
        self.assertNotIn("secret",json.dumps(data))
        self.assertNotEqual(genesis.project_key(ctx),genesis.project_key(dict(project_id="other.aeth")))
        with self.assertRaises(ValueError):
            genesis.project_key(dict(project_id="unsaved-project"))

    def test_mesh_read_only(self):
        with TemporaryDirectory() as folder:
            path=Path(folder)/"mesh.glb"
            scene=trimesh.Scene()
            scene.add_geometry(trimesh.creation.box())
            scene.export(str(path))
            src=path.read_bytes()
            data=genesis.evidence({"model":str(path)},True)
            self.assertEqual(data["mesh_nodes"],1)
            self.assertEqual(data["boundary_edges"],0)
            self.assertFalse(data["glb"].get("valid_native_glb",False))
            self.assertEqual(src,path.read_bytes())
            self.assertFalse(genesis.fbx_header(path)["binary_header"])

    @skipUnless(os.name=="nt","Mutex Windows")
    def test_lock(self):
        with genesis.inference_slot(),self.assertRaises(RuntimeError),genesis.inference_slot():
            self.fail()
        with genesis.inference_slot():
            pass

    def test_protocol(self):
        with TemporaryDirectory() as folder:
            root=Path(folder)
            (root/"genesis").mkdir()
            script=root/"genesis/service.py"
            script.write_text("import json,sys\nr=json.load(sys.stdin)\nprint(json.dumps(dict(version=r['version'],ok=True,result=r['text'])))\n")
            with patch.dict(os.environ,AETHRYX_GENESIS_ROOT=folder,AETHRYX_GENESIS_PYTHON=sys.executable):
                question='á " \\ ; $()'
                self.assertEqual(genesis.call({"text":question},Event()),question)
                script.write_text("print('{\"version\":2,\"ok\":true}')")
                with self.assertRaises(RuntimeError):
                    genesis.call({},Event())
                stop=Event()
                stop.set()
                with self.assertRaises(InterruptedError):
                    genesis.call({},stop)
                script.write_text("import time;time.sleep(30)")
                with self.assertRaises(TimeoutError):
                    genesis.call({},Event(),.1)

    def test_reference_summary(self):
        context=dict(anatomy_setup=dict(views=dict(front=dict(image="private.png",
            projection=[1],landmark_sources={"eye":"user_marked"}))))
        data=genesis.evidence(context)
        self.assertEqual(data["reference_review"]["front"]["marked"],1)
        self.assertNotIn("private",json.dumps(data))

    def test_memory_scoped(self):
        from aethryx_kiria_memory import KiriaMemory
        with TemporaryDirectory() as temp,patch("aethryx_runtime.user_data_root",return_value=Path(temp)):
            a,b=dict(project_id="A.aeth"),dict(project_id="B.aeth")
            KiriaMemory(genesis.notes_path(a)).save_developer_note("decisión","Revisar visemas")
            self.assertEqual(genesis.notes(a)[0][-1],"Revisar visemas")
            self.assertEqual(genesis.notes(b),[])
