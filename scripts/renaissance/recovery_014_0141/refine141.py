"""Studio 014.1. Ejecutar sobre la copia privada del maestro Beauty 014."""
from pathlib import Path
import bpy,sys,math,json,numpy as np
from mathutils import Vector
out=Path(sys.argv[-3])
mode=sys.argv[-2]
sys.path.insert(0,sys.argv[-1])
from artistic_controls import positions,control,add_target,drive
assert Path(bpy.data.filepath).resolve()==(out/'Base/Niki_014_Beauty_Master.blend').resolve()
scene=bpy.context.scene
scene.render.image_settings.file_format='PNG'
scene.render.resolution_percentage=100
scene.render.use_file_extension=True
scene.render.use_persistent_data=True
scene.cycles.samples=16;scene.cycles.use_denoising=True
def render(label,cam='Portrait',size=(720,900),samples=16):
 scene.camera=bpy.data.objects[cam]
 scene.render.resolution_x,scene.render.resolution_y=size;scene.cycles.samples=samples
 scene.render.filepath=str(out/(label+'.png'))
 bpy.ops.render.render(write_still=True)
def camera(name,y,extent,yaw=0,pitch=0,roll=0,x=0):
 obj=bpy.data.objects['Portrait'].copy();obj.data=obj.data.copy();obj.name=name
 scene.collection.objects.link(obj)
 target=Vector((x*.002,0,(904-y)*.002))
 a,e=map(math.radians,(yaw,pitch))
 obj.location=target+Vector((math.sin(a)*math.cos(e),-math.cos(a)*math.cos(e),math.sin(e)))*5
 rot=(target-obj.location).to_track_quat('-Z','Y').to_euler()
 rot.rotate_axis('Z',math.radians(roll));obj.rotation_euler=rot
 obj.data.ortho_scale=extent*.002
 return obj
def project(obj):
 x,d,z=(positions(obj)*500).T
 return np.column_stack((x,904-z,d))
def local(p):
 x,y,d=p.T
 return np.column_stack((x,d,904-y))*.002
def group(prefix):return next(c for c in bpy.data.collections if c.name.startswith(prefix)).objects
def base(obj):return obj.name.split('.')[0]
def gauss(x,y,w,h):return np.exp(-(x/w)**2-(y/h)**2)
def sat(x):return np.clip(x,0,1)
def smooth(x):
 t=sat(x);return t*t*(3-2*t)
def rgb(code):return (np.array(list(bytes.fromhex(code)))/255.)**2.2
def blend(a,b,t):
 t=np.asarray(t)[...,None]
 return a*(1-t)+b*t
def vert(obj,name,colors):
 attr=obj.data.color_attributes.new(name=name,type='FLOAT_COLOR',domain='POINT')
 colors=np.broadcast_to(colors,(len(obj.data.vertices),3))
 attr.data.foreach_set('color',np.ascontiguousarray(np.c_[colors,np.ones(len(colors))],dtype='f').ravel())
 obj.data.color_attributes.active_color=attr
def handle():
 ctrl=bpy.data.objects.new('00 · BEAUTY | Controles',None)
 scene.collection.objects.link(ctrl);ctrl.empty_display_type='CIRCLE';ctrl.empty_display_size=.065
 ctrl.location=(0,0,1.875);ctrl.show_name=True
 for n,val,mx,hint in [('Estilo',2,3,'0 Base 014 / 1 Sweet / 2 Divine / 3 Glamour'),
    ('Contorno',1.,1.,'Pómulos, nariz, mandíbula y mentón'),
    ('Mirada',1.,1.,'Párpados, pestañas e inclinación de ojos y cejas'),
    ('Labios',1.,1.,'Volumen y arco de los labios'),
    ('Sonrisa',.72,1.,'Cero para expresión relajada'),
    ('Color',1.,1.,'Pigmentación y acabado del rostro'),
    ('Anatomia',1.,1.,'Corrección corporal y ajuste del conjunto'),
    ('Cabello',1.,1.,'Caída del cabello, curvatura y color')]:
  control(ctrl,n,val,mx,hint)
 return ctrl
def choose(n):
 ctrl['Estilo']=n;ctrl.update_tag();bpy.context.view_layer.update()
def save(name):
 choose(2);scene.camera=bpy.data.objects['Portrait'];scene.cycles.samples=24
 scene.render.resolution_x=960;scene.render.resolution_y=1200
 scene.render.filepath='//Review/Portrait.png';scene.render.use_persistent_data=False
 bpy.ops.object.select_all(action='DESELECT')
 ctrl.select_set(True);bpy.context.view_layer.objects.active=ctrl
 for screen in bpy.data.screens:
  for area in screen.areas:
   if area.type=='VIEW_3D':
    area.spaces.active.region_3d.view_perspective='CAMERA'
    area.spaces.active.overlay.show_overlays=False
   if area.type=='PROPERTIES':
    try:area.spaces.active.context='OBJECT'
    except TypeError:pass
 bpy.ops.wm.save_as_mainfile(filepath=str(out/name),copy=True)
 scene.render.use_persistent_data=True
def target(obj,p,label,channel,i=None):
 add_target(obj,label,local(p),ctrl,channel,selector='Estilo',variant=i)

materials={}
def finish(obj,colors,name,rough=.57,spec=.21,channel='Color',glow=0.,image=None):
 # Retain the original shader path, including its original Pigment attribute.
 vert(obj,'Beauty',colors)
 old=obj.data.materials[0]
 key=(old.name,name)
 if key in materials:
  obj.data.materials[0]=materials[key];return
 mat=old.copy();mat.name='014.1 | '+name;obj.data.materials[0]=mat;materials[key]=mat
 nodes=mat.node_tree.nodes;link=mat.node_tree.links.new
 output=next(n for n in nodes if n.type=='OUTPUT_MATERIAL')
 before=output.inputs[0].links[0].from_socket
 shader=nodes.new('ShaderNodeBsdfPrincipled');shader.location=(0,-500);shader.label=name
 shader.inputs['Roughness'].default_value=rough;shader.inputs['Specular IOR Level'].default_value=spec
 if image is None:
  attr=nodes.new('ShaderNodeVertexColor');attr.layer_name='Beauty';attr.location=(-350,-490)
 else:
  attr=nodes.new('ShaderNodeTexImage');attr.image=image;attr.location=(-380,-500);attr.extension='EXTEND'
 link(attr.outputs[0],shader.inputs['Base Color'])
 if glow:
  link(attr.outputs[0],shader.inputs['Emission Color']);shader.inputs['Emission Strength'].default_value=glow
 mixer=nodes.new('ShaderNodeMixShader');mixer.location=(405,0);output.location=(640,0)
 link(before,mixer.inputs[1]);link(shader.outputs[0],mixer.inputs[2]);link(mixer.outputs[0],output.inputs[0])
 drive(mixer.inputs[0],'default_value',ctrl,channel,selector='Estilo')
def iris_map(x,y,side):
 # Circular limbus on the flattened, almond-shaped 014 orbital patch.
 dx=side*(x-side*20.42);dy=y-86.56
 r=np.hypot(dx/7.94,dy/8.04);a=np.arctan2(dy,dx)
 upper=(y-80.3+.075*(abs(x)-21)) / 11.
 sclera=blend(rgb('fff6ed'),rgb('9b5a77'),.56*np.exp(-np.maximum(upper,0)*5))
 sclera=blend(sclera,rgb('ed7f83'),.35*gauss(abs(x)-9,y-89,4.2,3))
 night,mid,low,shine=('2c1036','ab0f64','ff309c','ffa9dc') if side<0 else ('100f3a','085b98','13ceff','a3f5ff')
 c=blend(rgb(night),rgb(mid),smooth((dy+5.6)/6.4))
 c=blend(c,rgb(low),smooth((dy+1.95)/5.5))
 rays=np.sin(49*a+4*r)*.09+np.sin(93*a-r)*.05+np.cos(23*a+2*r)*.07
 c*=1+(rays*smooth((r-.4)/.28))[...,None]
 c=blend(c,rgb(shine),.68*np.exp(-((r-.713)/.085)**2)*smooth((dy-1.35)/4.5))
 c=blend(c,rgb(night),.95*smooth((r-.81)/.16))
 c=blend(c,rgb('190a29'),smooth((.445-r)/.045))
 c=blend(c,rgb('372045'),.55*gauss(dx,dy-1.2,2,1.6))
 c=blend(sclera,c,smooth((1.012-r)/.025))
 for xx,yy,w,h,amount in [(-3.3,-2.1,1.42,1.48,1.8),(3.6,2.7,.68,.68,1.55),(2.1,3.64,.32,.28,1.2),(-4.9,1.75,.29,.22,1.15),(-.55,-2.9,.31,.27,1.3)]:
  dist=np.hypot((dx*side-xx)/w,(dy-yy)/h)
  c=blend(c,np.array([1.,.975,.97])*amount,smooth((1-dist)/.13))
  c+=.14*np.exp(-.62*dist**2)[...,None]
 return c
def eyes(obj,x,y,s):
 res=512
 uv=np.column_stack(((abs(x)-6)/31,(95-y)/19))
 v,u=np.mgrid[:res,:res]/(res-1)
 c=iris_map(s*(6+u*31),95-v*19,s)
 name='Rosa' if s<0 else 'Celeste'
 image=bpy.data.images.new('Iris '+name,width=res,height=res,alpha=True,float_buffer=False)
 image.colorspace_settings.name='sRGB'
 image.pixels.foreach_set(np.ascontiguousarray(np.dstack((np.clip(c,0,1)**(1/2.2),np.ones((res,res)))),dtype='f').ravel())
 image.update();image.pack()
 layer=obj.data.uv_layers.new(name='Iris')
 ids=np.empty(len(obj.data.loops),'i');obj.data.loops.foreach_get('vertex_index',ids)
 layer.uv.foreach_set('vector',np.ascontiguousarray(uv[ids],dtype='f').ravel())
 finish(obj,iris_map(x,y,s),name,.43,.13,glow=.16,image=image)

if mode=='first' and not (out/'01_Face_Before.png').exists():render('01_Face_Before')
ctrl=handle()
head=next(o for o in group('01') if o.name.startswith('Head'))
hp=project(head)
# Use the original head's indexed rings for local depth correction of facial features.
rings=hp.reshape(250,160,3)[:,:41]
def skin_at(x,y):
 idx=np.interp(y,rings[:,0,1],np.arange(len(rings)))
 def depth(i):
  radii=rings[i,-1,0]
  f=np.arcsin(sat(abs(x)/np.maximum(.1,radii)))*80/np.pi
  j=np.minimum(f.astype(int),39)
  return rings[i,j,2]+(rings[i,j+1,2]-rings[i,j,2])*(f-j)
 i=np.minimum(idx.astype(int),248)
 return depth(i)*(1-idx+i)+depth(i+1)*(idx-i)
styles=['Sweet','Divine','Glamour']
def sculpt(p,i):
 x,y,z=p.T;a=abs(x)
 jaw=[.62,1.,1.19][i]
 cheek=gauss(a-24,y-99,12,9)
 mask=smooth((22-z)/43)
 dx=x*mask*(-.049*jaw*gauss(a-25,y-113,24,10)-.027*gauss(a-14,y-124,20,5)+.011*cheek)
 dy=([.15,.94,1.72][i]*smooth((y-104)/27)+.4*gauss(x,y-100,4,4))*mask
 dz=(-.84*cheek+.75*gauss(x,y-100,4.7,3.9)-.5*gauss(x,y-98,2.25,2.2)
     -.75*gauss(x,y-112,10,6)-.8*gauss(x,y-124,9,5)+.6*gauss(a-17,y-86,12,6))*mask
 return np.column_stack((x+dx,y+dy,z+dz))
for obj in [head,*group('03')]:
 p=project(obj)
 for i,label in enumerate(styles):
  target(obj,sculpt(p,i),label+' · Face','Contorno',i+1)
x,y,z=hp.T;a=abs(x);fm=smooth((-z-10)/16)
cheek=gauss(a-25,y-97,13.6,7.7)
tone=blend(rgb('ffb9a1'),rgb('e15868'),fm*(cheek*.62+.50*gauss(x,y-100,6,4)+.12*gauss(x,y-98,28,7)))
tone=blend(tone,rgb('b54157'),fm*(.48*gauss(a-23,y-80,15,5.7)+.25*gauss(a-30,y-89,9,4)))
tone=blend(tone,rgb('f77485'),.27*fm*gauss(x,y-113,13,4))
tone=blend(tone,rgb('be6f6c'),fm*.17*smooth((a-28)/15))
tone+=((.20*gauss(x+1.15,y-99.35,.62,1.3)+.075*gauss(a-22,y-94,4,1.4))*fm)[:,None]
finish(head,tone,'Peach veil',.68,.13)
for obj in group('03'):
 x,y,z=project(obj).T
 if obj.name.startswith('Nostril'):
  finish(obj,rgb('c96664'),'Nose',.68)
  continue
 u,v=np.indices((69,39));t=(u.ravel()/68)*2-1;v=v.ravel()/38
 amp=np.maximum(0,1-t*t)**.74
 for i,label in enumerate(styles):
  nx=x*[.99,1.045,1.095][i]
  seam=112.65+.12*np.cos(t*5)-.42*t*t-.18*t
  ny=seam+amp*(v-.41)*([3.05,3.48,4.18][i]+.48*np.exp(-((abs(t)-.31)/.23)**2))
  nz=skin_at(nx,ny)-.21-amp*(.12+.38*gauss(v-.25,t,.16,.89)+.64*gauss(v-.68,t,.205,.84))
  target(obj,np.c_[nx,ny,nz],label+' · Lips','Labios',i+1)
 ny=y-2.19*t*t
 target(obj,np.c_[x,ny,z+skin_at(x,ny)-skin_at(x,y)],'Expression · Smile','Sonrisa')
 color=blend(rgb('ec7071'),rgb('ff9292'),smooth(v))
 color=blend(color,rgb('711630'),.97*np.exp(-((v-.42)/.093)**2))
 color=blend(color,rgb('fff0e9'),.8*smooth((.40-abs(t))/.20)*np.exp(-((v-.47)/.069)**2))
 color+=1.2*gauss(v-.73,t+.14,.046,.11)[:,None]
 finish(obj,color,'Rose satin',.38,.24)
for obj in group('02'):
 p=project(obj);x,y,z=p.T;s=np.sign(x.mean());a=abs(x)
 key=base(obj);t=(a-21.5)/13.6
 if key.startswith('Iris'):eyes(obj,x,y,s)
 elif key=='Brow':finish(obj,rgb('9a4741'),'Brows')
 elif key=='Lower lid':finish(obj,blend(rgb('b84960'),rgb('470e2a'),smooth((t+.6)/1.45)),'Waterline')
 elif key=='Fold':finish(obj,rgb('ad4954'),'Crease')
 else:finish(obj,rgb('230c1b'),'Lashes',.62,.1)
 for i,label in enumerate(styles):
  slope=[-.51,.11,.83][i]
  nx=x;ny=87+(y-87)*[1.016,.935,.838][i]-slope*t+.43*t*t+.045
  nz=z+skin_at(nx,ny)-skin_at(x,y)-.44*gauss(a-23,y-81,14,5)
  if key=='Brow':
   ny=y+1.55+[1.02,.32,-.48][i]*t+.9*t*t
   nz=skin_at(x,ny)-.66+(z-skin_at(x,y)+.52)
  if key=='Fold':
   ny-=.32
   nz=skin_at(x,ny)-.39+(z-skin_at(x,y)+.35)
  if key=='Lash':
   ny-=.19+.35*t;nz-=.42
  if key=='Outer lash':
   u=np.repeat(np.linspace(0,1,17),9)
   n=int(obj.name.split('.')[-1])%5 if '.' in obj.name else 0
   nx=x+s*u*(1.04+.30*n)
   ny-=u**1.6*(.15+.25*i)+.43
   nz=z-1.15-u*(1.2+i*.25)
  target(obj,np.c_[nx,ny,nz],label+' · Eyes','Mirada',i+1)
camera('Perfil facial',86,176,90);camera('Giro facial',85,180,37)
if mode in ('first','face'):
 save('Face_checkpoint.blend' if mode=='first' else 'Face_v2.blend')
 for i,label in [(2,'Divine'),(1,'Sweet'),(3,'Glamour')]:
  choose(i);render(mode+label)
 choose(2);render(mode+'Angle','Giro facial');render(mode+'Profile','Perfil facial')
else:
 exec((out/'finish141.py').read_text(encoding='utf-8-sig'))
