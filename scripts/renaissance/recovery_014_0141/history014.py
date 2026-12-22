from pathlib import Path
import bpy,sys,math,json
from mathutils import Vector
out=Path(sys.argv[-1])
hist=out/'History';hist.mkdir(exist_ok=True)
records={}
for key,file in [('Perfection','user_images/perfection-x/final/Niki-b28d1ecf8a87/Niki_Master.blend'),('Apotheosis','user_images/AETHRYX_Apotheosis_Final_Manifestation/Niki_Master.blend'),('Native','user_images/manifestation-neural/mesh/review-native.glb'),('Neural','user_images/manifestation-neural/mesh/output.glb'),('Genesis013',out.parent/'013_Reference_Driven_Genesis_X/Study2/review.blend'),('Sio-commercial',out.parent/'013_Reference_Driven_Genesis_X/technical.blend'),('CharacterGen014',out/'Inputs/CharacterGen/mesh/output.glb')]:
 file=Path(file).resolve()
 if not file.exists():continue
 if file.suffix=='.blend':bpy.ops.wm.open_mainfile(filepath=str(file),use_scripts=False)
 else:
  bpy.ops.wm.read_factory_settings(use_empty=True)
  bpy.ops.import_scene.gltf(filepath=str(file))
 sc=bpy.context.scene; bpy.context.view_layer.update()
 objs=[o for o in sc.objects if o.type=='MESH' and not o.hide_render and not o.name.startswith('Icosphere')]
 records[key]=[dict(name=o.name,vertices=len(o.data.vertices),uv=len(o.data.uv_layers),keys=len(o.data.shape_keys.key_blocks) if o.data.shape_keys else 0,groups=len(o.vertex_groups)) for o in objs]
 (hist/'audit.json').write_text(json.dumps(records,indent=2))
 for ob in sc.objects:
  if ob.type=='LIGHT' or ob.name.startswith('Icosphere'):ob.hide_render=True
 pts=[o.matrix_world@v.co for o in objs for v in o.data.vertices]
 lo,hi=[Vector([fn(p[j] for p in pts) for j in range(3)]) for fn in (min,max)]
 h=hi.z-lo.z;center=(lo+hi)/2
 sc.render.engine='CYCLES';sc.cycles.samples=4;sc.cycles.use_denoising=True
 sc.render.resolution_percentage=100;sc.render.resolution_x=384;sc.render.resolution_y=480
 sc.view_settings.view_transform='AgX';sc.view_settings.exposure=0
 sc.world=bpy.data.worlds.new('studio');sc.world.color=(.44,.44,.44)
 sc.render.film_transparent=False;sc.render.image_settings.file_format='PNG'
 bpy.ops.object.camera_add();cam=sc.camera=bpy.context.object;cam.data.type='ORTHO'
 for pos,power in [((-.8,-1,1),45),((.8,-.6,.6),20),((.4,.8,.9),42)]:
  bpy.ops.object.light_add(type='AREA',location=center+Vector(pos)*h)
  l=bpy.context.object;l.data.energy=power*h*h;l.data.size=h;l.rotation_euler=(center-l.location).to_track_quat('-Z','Y').to_euler()
 for name,face in [('front',False),('face',True)]:
  target=center.copy()
  if face:target.z+=.394*h
  cam.location=target+Vector((0,-3*h,0));cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=.315*h if face else max(1.16*h,(hi.x-lo.x)*1.3)
  sc.render.filepath=str(hist/(key+'-'+name+'.png'));bpy.ops.render.render(write_still=True)
