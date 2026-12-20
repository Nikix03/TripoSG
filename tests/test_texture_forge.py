from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from io import BytesIO
from types import SimpleNamespace
import unittest
import numpy as np
from PIL import Image

from aethryx_materials import uv_surface_samples, pad_uv_gutters, project_ornament
from aethryx_texture_forge import merge_weights, arm_guard, atlas, build


class TextureForge(unittest.TestCase):
    def test_weight_slots(self):
        j,w=merge_weights(np.array([[5,2,5,5]]),np.array([[.2,.1,.2,.5]]))
        np.testing.assert_array_equal(j[0,:2],[5,2])
        np.testing.assert_allclose(w[0],[.9,.1,0,0])
        with self.assertRaises(ValueError):
            merge_weights(j,np.zeros_like(w))
        with self.assertRaises(ValueError):
            merge_weights(np.array([[2,2,0,0]]),np.array([[1.2,-.2,0.,0.]]))

    def test_rear_not_sleeve(self):
        v=np.array([[235,195,-65],[235,195,53]],float)
        j=np.array([[6,7,0,0]]*2)
        w=np.array([[.6,.4,0,0]]*2)
        a,b,report=arm_guard(v,j,w)
        self.assertEqual(report['arm_on_hair_after'],0)
        self.assertEqual(a[0,0],2)
        self.assertEqual(a[1,0],6)
        np.testing.assert_allclose(b.sum(1),1)
        self.assertEqual(j[0,0],6)

    def test_gutter_does_not_overwrite(self):
        image=np.zeros((7,7,3),np.uint8)
        image[3,3]=[50,66,120]
        out=pad_uv_gutters(image,image.any(2),2)
        np.testing.assert_array_equal(out[3,4],image[3,3])
        self.assertFalse(out[0,0].any())
        self.assertFalse(image[3,4].any())

    def test_uv_order(self):
        uv=np.array([[0,0],[1,0],[0,1]],float)
        v=np.column_stack([uv,np.ones(3)])
        xyz,mask=uv_surface_samples(v,uv,np.array([[0,1,2]]),512)
        np.testing.assert_allclose(xyz[12,34],[(34+.5)/512,(12+.5)/512,1])
        self.assertFalse(mask[510,510])
        self.assertTrue(mask[1,1])

    def test_packed_roughness_extends_past_hair_island(self):
        raw = BytesIO()
        Image.new('RGB', (8, 8), 'white').save(raw, 'PNG')
        binary = bytearray(raw.getvalue())
        glb = SimpleNamespace(binary=binary, document={
            'bufferViews': [{'byteLength': len(binary)}], 'images': [{'bufferView': 0}],
            'textures': [{'source': 0}], 'materials': [{'pbrMetallicRoughness': {}}]})
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            reference = folder / 'ref.png'
            reference.write_bytes(raw.getvalue())
            atlas(glb, np.array([[200,200,-80],[220,200,-80],[200,220,-80]]),
                  np.array([[.25,.25],[.75,.25],[.25,.75]]), np.array([[0,1,2]]),
                  reference, folder, 512)
            with Image.open(folder / 'ORM.png') as packed:
                self.assertEqual(packed.getpixel((126,140))[1], 135)
                self.assertEqual(packed.getpixel((120,140))[1], 196)

    def test_uniform_reference_does_not_paint(self):
        base=np.full((5,5,3),122,np.uint8)
        alpha=project_ornament(base,np.zeros_like(base),np.ones((5,5),bool),
            Image.new('RGB',(9,9),'black'),(0,0,9,9),np.zeros(2),(2,2))
        self.assertFalse(alpha.any())
        self.assertTrue((base==122).all())

    def test_unknown_source_rejected(self):
        with TemporaryDirectory() as folder:
            p=Path(folder)/'original.glb'
            p.write_bytes(b'other')
            with self.assertRaises(ValueError):
                build(p,p,p.parent/'result','PC')
            self.assertFalse((p.parent/'result').exists())
