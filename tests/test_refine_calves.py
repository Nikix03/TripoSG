import unittest
from pathlib import Path

import numpy as np
import trimesh

from scripts.refine_calves import _GlbBuffers, read, skeleton, pose_matrices, deform_pose, strain


class CalfTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[1]/"user_images"
        if not (root/"refined.glb").exists():
            self.skipTest("Copia privada ausente")
        self.old, self.new = [_GlbBuffers((root/name).read_bytes()) for name in ("stable.glb", "refined.glb")]

    def test_preservation(self):
        self.assertEqual(len(skeleton(self.new)[0]), 57)
        for key in ("materials", "skins", "textures", "images", "nodes"):
            self.assertEqual(self.old.document[key], self.new.document[key])
        for (a, f), (b, h) in zip(read(self.old), read(self.new)):
            self.assertEqual(f.shape, h.shape)
            np.testing.assert_array_equal(a["TEXCOORD_0"], b["TEXCOORD_0"][:len(a["POSITION"])])
            np.testing.assert_allclose(b["WEIGHTS_0"].sum(1), 1, atol=2e-7)
        mesh = self.new.document["meshes"][0]
        self.assertEqual(sum(k.startswith("vrc.v_") for k in mesh["extras"]["targetNames"]), 15)
        for old, new in zip(self.old.document["meshes"][0]["primitives"][0]["targets"],
                            mesh["primitives"][0]["targets"]):
            before = self.old.packed(old["POSITION"])
            np.testing.assert_array_equal(before, self.new.packed(new["POSITION"])[:len(before)])

    def test_motion(self):
        for angle in (25, 60):
            self.assertLess(strain(self.new, angle)["peak"], strain(self.old, angle)["peak"])
        a, f = next(read(self.new))
        v = a["POSITION"]
        self.assertFalse(np.any((v[f, 1].max(1) < -.2) & (v[f, 0].min(1) < 0) & (v[f, 0].max(1) > 0)))

    def test_trunk_same_faces(self):
        import pymeshlab
        def hits(g):
            pose = {"Hips": (2, 5, 0), "Chest": (0, 0, 5), "Head": (0, -10, 0),
                    "RightLowerLeg": (60, 0, 0)}
            m = pose_matrices(skeleton(g), pose)
            parts = list(read(g))
            v, f = trimesh.util.append_faces(
                [deform_pose(a["POSITION"], a["JOINTS_0"], a["WEIGHTS_0"], m) for a, _ in parts],
                [f for _, f in parts])
            v, inv = np.unique(v, axis=0, return_inverse=True)
            ms = pymeshlab.MeshSet()
            ms.add_mesh(pymeshlab.Mesh(v, inv.ravel()[f]))
            ms.compute_selection_by_self_intersections_per_face()
            return np.flatnonzero(ms.current_mesh().face_selection_array())
        np.testing.assert_array_equal(hits(self.old), hits(self.new))
