import unittest
from pathlib import Path
from threading import Event
from tempfile import TemporaryDirectory

from aethryx_blender import export_with_blender, find_blender


@unittest.skipUnless(find_blender(), "Requiere Blender local")
class Bridge(unittest.TestCase):
    def test_roundtrip(self):
        import trimesh
        with TemporaryDirectory() as tmp:
            src = Path(tmp)/"box.glb"
            out = Path(tmp)/"copy.glb"
            mesh = trimesh.creation.box()
            mesh.faces = mesh.faces[:-1]
            mesh.export(src)
            original = src.read_bytes()
            cancel = Event()
            exe = find_blender()
            self.assertIsNone(export_with_blender(exe, src, out, cancel,
                on_process=lambda p: cancel.set() if p else None))
            self.assertFalse(out.exists())
            cancel.clear()
            with self.assertRaises(TimeoutError):
                export_with_blender(exe, src, out, cancel, timeout=0)
            self.assertFalse(out.exists())
            result = export_with_blender(exe, src, out, cancel, repair=True)
            self.assertEqual(result["geometry"][0]["before"]["open_edges"], 3)
            self.assertEqual(result["glb_features"]["before"]["uv_sets"], result["glb_features"]["after"]["uv_sets"])
            self.assertTrue(out.with_name("copy.glb.quality.json").exists())
            self.assertEqual(original, src.read_bytes())
            with self.assertRaises(ValueError):
                export_with_blender(exe, src, out, cancel)
