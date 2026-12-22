from pathlib import Path
import bpy,sys,json,numpy as np,hashlib
from mathutils.bvhtree import BVHTree
out=Path(sys.argv[-1])
def points(m):
 a=np.empty((len(m.vertices),3),'f');m.vertices.foreach_get('co',a.ravel());return a
def topology():
 hashes={}
 for o in bpy.context.scene.objects:
  if o.type!='MESH':continue
  m=o.data
  inds=np.empty(len(m.loops),'i');m.loops.foreach_get('vertex_index',inds)
  starts=np.empty(len(m.polygons),'i');m.polygons.foreach_get('loop_start',starts)
  hashes[o.name]=hashlib.sha256(points(m).tobytes()+inds.tobytes()+starts.tobytes()+np.asarray(o.matrix_world).tobytes()).hexdigest()
 return hashes
def update(n):
 ctrl['Estilo']=n;ctrl.update_tag();bpy.context.view_layer.update()
def ev(o):return o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
def collision():
 tree=BVHTree.FromObject(body,bpy.context.evaluated_depsgraph_get())
 result={}
 for name in ['Bodice','Briefs','Halter','Halter.001','Fine chain','Fine chain.001','Tree','Medallion','Cheek frame','Cheek frame.001']:
  sel=ev(bpy.data.objects[name])
  dist=np.array([(v.co-k).dot(no)*1000 for v in sel.vertices for k,no,_,_ in [tree.find_nearest(v.co)]])
  result[name]=dict(vertices=len(dist),inside=int((dist<-.01).sum()),minimum_mm=round(float(dist.min()),4))
 return result
def open_asset(path):
 bpy.ops.wm.open_mainfile(filepath=str(path),use_scripts=False)
 bpy.context.view_layer.update()
open_asset(out/'Base/Niki_014_Beauty_Master.blend')
baseline=topology()
reference={o.name:points(ev(o)) for o in bpy.context.scene.objects if o.type=='MESH'}
open_asset(out/'Niki_014_1_Divine_Beauty.blend')
assert baseline==topology()
ctrl=next(o for o in bpy.data.objects if o.name.startswith('00 · BEAUTY'))
body=next(o for o in bpy.data.objects if o.name.startswith('Anatomy'))
head=next(o for o in bpy.data.objects if o.name.startswith('Head'))
assert ctrl['Estilo']==2
images=[i for i in bpy.data.images if i.name.startswith('Iris')]
assert len(images)==2 and all(i.packed_file and i.size[:]==(512,512) for i in images)
report={'unchanged_basis_topology_transform':len(baseline),'shapes':len(bpy.data.shape_keys),'packed_iris_maps':len(images),'presets':{}}
update(0)
report['baseline_max_m']=max(float(np.max(abs(points(ev(bpy.data.objects[name]))-p))) for name,p in reference.items())
assert report['baseline_max_m']<1e-6
report['before']=collision()
for i,label in enumerate(('Sweet','Divine','Glamour'),1):
 update(i)
 assert abs(head.data.shape_keys.key_blocks[i].value-1)<1e-5
 assert np.isclose(sum(k.value for k in head.data.shape_keys.key_blocks[1:]),1)
 report['presets'][label]=hashlib.sha256(points(ev(head)).tobytes()).hexdigest()
assert len(set(report['presets'].values()))==3
update(2)
report['after']=collision()
delta=np.linalg.norm(points(ev(body))-reference[body.name],axis=1)*1000
report['body_mm']=dict(max=float(delta.max()),mean=float(delta.mean()))
lips=next(o for o in bpy.data.objects if o.name.startswith('Lips'))
smile=points(ev(lips))
ctrl['Sonrisa']=0.;ctrl.update_tag();bpy.context.view_layer.update()
report['smile_max_mm']=float(np.linalg.norm(smile-points(ev(lips)),axis=1).max()*1000)
assert report['smile_max_mm']>0
drivers=[f for k in [*bpy.data.shape_keys,*[m.node_tree for m in bpy.data.materials if m.node_tree],*bpy.data.lights] if k.animation_data for f in k.animation_data.drivers]
report['drivers']=len(drivers)
report['invalid']=[f.data_path for f in drivers if not f.driver.is_valid]
assert not report['invalid']
print(json.dumps(report,indent=2))
(out/'validation.json').write_text(json.dumps(report,indent=2),encoding='utf8')
