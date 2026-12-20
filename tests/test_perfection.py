from io import BytesIO
import unittest

import numpy as np
from PIL import Image
import trimesh

from aethryx_anime import strand_frame
from aethryx_focus import audit
from aethryx_materials import refine_surface
from aethryx_mobile import mobile_copy
from aethryx_rig import _GlbBuffers


def other_avatar():
    """A different skeleton, UV layout, material and animated expression."""
    g=_GlbBuffers(trimesh.creation.icosphere(subdivisions=2).export(file_type='glb'))
    d=g.document
    p=d['meshes'][0]['primitives'][0]
    a=p['attributes']
    v=g.packed(a['POSITION'])
    a['NORMAL']=g.accessor(v/np.linalg.norm(v,axis=1)[:,None],'VEC3')
    a['TEXCOORD_0']=g.accessor((v[:,:2]+1)*.5,'VEC2')
    joints=np.zeros((len(v),4),np.uint16)
    joints[:,0]=v[:,1]>0
    weights=np.zeros_like(joints,dtype=float)
    weights[:,0]=1
    a['JOINTS_0']=g.accessor(joints,'VEC4',5123)
    a['WEIGHTS_0']=g.accessor(weights,'VEC4')
    p['targets']=[{'POSITION':g.accessor(v*.01,'VEC3',bounds=True)}]
    d['meshes'][0]['extras']={'targetNames':['Expression']}
    node=next(n for n in d['nodes'] if 'mesh' in n)
    node['skin']=0
    n=len(d['nodes'])
    d['nodes'][0]['children'].append(n)
    d['nodes'].extend([dict(name='Racine',children=[n+1]),dict(name='Pointe',extras={'aethryxPhysicsEndpoint':True})])
    d['skins']=[dict(joints=[n,n+1])]
    im=BytesIO()
    Image.new('RGB',(3,3),'orange').save(im,format='PNG')
    d['bufferViews'].append(dict(buffer=0,byteOffset=len(g.binary),byteLength=im.tell()))
    g.binary.extend(im.getvalue())
    d['images']=[dict(bufferView=len(d['bufferViews'])-1,mimeType='image/png')]
    d['textures']=[dict(source=0)]
    d['materials']=[dict(pbrMetallicRoughness=dict(baseColorTexture=dict(index=0)))]
    p['material']=0
    return g


class Perfection(unittest.TestCase):
    def test_secondary_avatar_retains_expression_and_endpoint_transform(self):
        g=other_avatar()
        source=g.encode()
        data,atlas,stats=mobile_copy(source)
        self.assertEqual(source,g.encode())
        out=audit(data)
        self.assertEqual(stats['bones'],1)
        self.assertEqual(out.document['nodes'][-1]['name'],'Pointe')
        old=g.document['meshes'][0]['primitives'][0]['targets'][0]['POSITION']
        new=out.document['meshes'][0]['primitives'][0]['targets'][0]['POSITION']
        np.testing.assert_array_equal(g.packed(old),out.packed(new))
        self.assertEqual(atlas.getpixel((512,512)),(255,165,0))
        with self.assertRaisesRegex(ValueError,'expresiones'):
            mobile_copy(source,budget=15)

    def test_frame_stays_continuous_as_tangent_crosses_z(self):
        t=np.linspace(-.5,.5,29)
        tangents=np.column_stack((np.sin(t),0*t,np.cos(t)))
        wide,thin=strand_frame(tangents)
        np.testing.assert_allclose(np.linalg.norm(wide,axis=1),1)
        np.testing.assert_allclose((wide*thin).sum(1),0,atol=1e-10)
        self.assertGreater((wide[1:]*wide[:-1]).sum(1).min(),.99)

    def test_surface_respects_masks_and_transparency(self):
        original=np.full((7,7,4),128,np.uint8)
        original[4,4,:3]=200
        skin=np.zeros((7,7))
        detail=np.zeros((7,7),bool)
        skin[2,2]=.5
        detail[4,4]=True
        output=refine_surface(original,skin,detail)
        self.assertGreater(output[4,4,0],200)
        self.assertGreater(output[2,2,0],128)
        np.testing.assert_array_equal(output[:,:,3],original[:,:,3])
        outside=~(detail|(skin>0))
        np.testing.assert_array_equal(original[outside],output[outside])
