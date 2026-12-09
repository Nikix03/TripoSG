from io import BytesIO
import unittest

import numpy as np
import trimesh

from scripts.inference_instantmesh import _texture_visual


class InstantMeshAtlasTests(unittest.TestCase):
    def test_corner_uv_seam_preserves_triangle_positions_and_image(self):
        vertices = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]])
        faces = np.array([[0, 1, 2], [0, 2, 3]])
        uv = np.array([[0, 0], [.5, 0], [.5, 1], [.75, 0], [1, 1], [.75, 1]])
        uv_faces = np.arange(6).reshape(2, 3)
        texture = np.array([[[1, 0, 0]], [[0, 0, 1]]])
        points, triangles, visual = _texture_visual(vertices, faces, uv, uv_faces, texture)
        result = trimesh.Trimesh(vertices=points, faces=triangles, visual=visual, process=False)
        reopened = trimesh.load(BytesIO(result.export(file_type="glb")), file_type="glb",
                                force="mesh", process=False)
        self.assertEqual(len(reopened.vertices), 6)
        np.testing.assert_allclose(reopened.vertices[reopened.faces], vertices[faces])
        np.testing.assert_allclose(reopened.visual.uv[reopened.faces], uv[uv_faces])
        np.testing.assert_array_equal(np.asarray(reopened.visual.material.baseColorTexture),
                                      texture[::-1] * 255)
