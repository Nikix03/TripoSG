import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import trimesh

from aethryx_focus import audit, character_root, export_surface
from aethryx_rig import _GlbBuffers


class FocusTests(unittest.TestCase):
    def test_local_surface_preserves_seams_and_source(self):
        mesh = trimesh.Trimesh([[0, 0, 0], [1e-8, 0, 0], [0, 1e-8, 0]],
                               [[0, 1, 2]], process=False)
        mesh.vertex_normals = [[np.nan, 0, 0], [0, 0, 0], [1, 0, 0]]
        result = export_surface(mesh, "small")
        self.assertTrue(np.isnan(mesh.vertex_normals[0, 0]))
        np.testing.assert_allclose(result.vertex_normals, [[0, 0, 1], [0, 0, 1], [1, 0, 0]])
        np.testing.assert_array_equal(mesh.faces, result.faces)

    def test_ambiguous_directions(self):
        mesh = trimesh.Trimesh(np.eye(3), [[0, 1, 2], [2, 1, 0]], process=False)
        mesh.vertex_normals = np.zeros((3, 3))
        with self.assertRaisesRegex(ValueError, "sin evidencia"):
            export_surface(mesh, "conflict")

    def test_all_binary_streams_and_bounds(self):
        g = _GlbBuffers(trimesh.creation.box().export(file_type="glb"))
        i = g.accessor(np.eye(4).reshape(1, 16), "MAT4")
        audit(g.encode())
        g.binary[-4:] = np.float32(np.nan).tobytes()
        with self.assertRaisesRegex(ValueError, rf"accessors\[{i}\]"):
            audit(g.encode())
        g.binary[-4:] = np.float32(1).tobytes()
        g.document["accessors"][1]["max"] = [5, 5, 5]
        with self.assertRaisesRegex(ValueError, "inconsistente"):
            audit(g.encode())

    def test_runtime_preference(self):
        import json
        with TemporaryDirectory() as tmp, patch.dict(os.environ, AETHRYX_CHARACTERGEN_ROOT="", AETHRYX_DATA_DIR=tmp):
            root = Path(tmp)
            (root / "Focus").mkdir()
            (root / "Focus/runtime.json").write_text(json.dumps({"charactergen_root": tmp}))
            self.assertNotEqual(character_root(), root)
            for relative in ("runtime/Scripts/python.exe", "source/first_life/first-life-2d.py",
                             "source/first_life/first-life-3d.py"):
                file = root / relative
                file.parent.mkdir(parents=True, exist_ok=True)
                file.touch()
            self.assertEqual(character_root(), root.resolve())
