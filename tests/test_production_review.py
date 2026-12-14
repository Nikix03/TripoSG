import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import trimesh

from aethryx_production import require_closed
from aethryx_pc_review import _combine_static_siblings
from aethryx_rig import _GlbBuffers


class ProductionReviewTests(unittest.TestCase):
    def make_pair(self):
        g = _GlbBuffers(trimesh.creation.box().export(file_type="glb"))
        doc = g.document
        first = doc["meshes"][0]
        primitive = first["primitives"][0]
        doc["meshes"].append({"primitives": [primitive.copy()]})
        doc["nodes"] = [{"children": [1, 2]},
                        {"mesh": 0, "skin": 0, "name": "cuerpo-base"},
                        {"mesh": 1, "skin": 0, "name": "part"}]
        return g, primitive

    def test_consolidation_offsets_and_sources(self):
        g, body = self.make_pair()
        old = g.packed(body["indices"]).ravel()
        _combine_static_siblings(g, body)
        self.assertEqual(g.document["meshes"][0]["extras"]["aethryxSources"], ["cuerpo-base", "part"])
        np.testing.assert_array_equal(g.packed(body["indices"]).ravel(), np.r_[old, old + 8])
        self.assertNotIn("mesh", g.document["nodes"][2])

    def test_preserve_transformed_or_animated_nodes(self):
        for mode in ("transform", "animate", "material"):
            g, body = self.make_pair()
            if mode == "transform":
                g.document["nodes"][2]["translation"] = [1, 2, 0]
            elif mode == "animate":
                g.document["animations"] = [{"channels": [{"target": {"node": 2}}]}]
            else:
                g.document["meshes"][1]["primitives"][0]["material"] = 2
            with self.assertRaises(ValueError):
                _combine_static_siblings(g, body)

    def test_open_project_guard(self):
        with TemporaryDirectory() as tmp, patch("psutil.process_iter", return_value=[]) as processes:
            p = Path(tmp).resolve()
            require_closed(p)
            (p / "Temp").mkdir()
            (p / "Temp/UnityLockfile").touch()
            with self.assertRaises(RuntimeError):
                require_closed(p)
            processes.assert_called_once()
