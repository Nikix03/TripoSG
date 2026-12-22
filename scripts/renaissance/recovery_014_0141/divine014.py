import sys,math,bpy,bmesh,numpy as np,json
from math import sin,cos,pi,sqrt,exp
from pathlib import Path
from mathutils import Vector
out=Path(sys.argv[-2]);mode=sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.render.engine='CYCLES';scene.cycles.samples=8;scene.cycles.use_denoising=True
scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Medium High Contrast';scene.view_settings.exposure=-.32
scene.world=bpy.data.worlds.new('Studio');scene.world.color=(.34,.315,.37)
scene.render.resolution_percentage=100;scene.render.resolution_x=720;scene.render.resolution_y=900
scene.render.image_settings.file_format='PNG'
def xyz(p):return Vector((.002*p[0],.002*p[2],.002*(904-p[1])))
def group(name):
 global collection
 collection=bpy.data.collections.new(name);scene.collection.children.link(collection)
def col(s):return (np.array(list(bytes.fromhex(s)))/255.)**2.2 if isinstance(s,str) else np.array(s)
def mix(a,b,t):return col(a)*(1-t)+col(b)*t
def mat(name,c,rough=.55):
 m=bpy.data.materials.new(name);m.use_nodes=True
 nt=m.node_tree;bs=nt.nodes.get('Principled BSDF');bs.inputs['Roughness'].default_value=rough
 bs.inputs['Specular IOR Level'].default_value=.22
 if c is None:
  at=nt.nodes.new('ShaderNodeVertexColor');at.layer_name='Pigment';nt.links.new(at.outputs[0],bs.inputs[0])
 else:bs.inputs[0].default_value=(*col(c),1)
 return m
pig=mat('Pigment',None);clay=mat('Porcelain','c5b9b1');skin=mat('Skin','ffa990')
ink=mat('Espresso','301321');brow=mat('Brows','955053');white=mat('Catchlight','ffffff')
def mesh(name,pts,faces,m=pig,colors=None):
 data=bpy.data.meshes.new(name);data.from_pydata([xyz(p) for p in pts],[],faces);data.update()
 obj=bpy.data.objects.new(name,data);collection.objects.link(obj)
 bm=bmesh.new();bm.from_mesh(data);bmesh.ops.recalc_face_normals(bm,faces=bm.faces[:]);bm.to_mesh(data);bm.free()
 data.materials.append(m)
 if colors is None and m!=pig:colors=np.tile(m.node_tree.nodes['Principled BSDF'].inputs[0].default_value[:3],(len(pts),1))
 if colors is not None:
  attr=data.color_attributes.new(name='Pigment',type='FLOAT_COLOR',domain='POINT')
  attr.data.foreach_set('color',np.c_[colors,np.ones(len(colors))].astype('f').ravel())
 data.polygons.foreach_set('use_smooth',np.ones(len(data.polygons),bool))
 return obj
def grid(name,fn,n,k,m=pig,loop=False,paint=None,caps=False):
 vs=[];cs=[];fs=[]
 for i in range(n+1):
  for j in range(k if loop else k+1):
   u=i/n;v=j/k
   p=fn(u,v);vs.append(p)
   if paint:cs.append(paint(u,v,p))
   if i and (j or loop):
    w=k if loop else k+1;a=i*w+j;b=i*w+(j-1)%w
    fs.append((b-w,a-w,a,b))
 if caps:fs.extend([list(range(k)),list(range(n*k,(n+1)*k))])
 return mesh(name,vs,fs,m,cs if paint else None)
def ball(name,c,r,m):
 return grid(name,lambda u,v:np.array(c)+np.array(r)*[sin(pi*u)*cos(2*pi*v),cos(pi*u),sin(pi*u)*sin(2*pi*v)],20,28,m,True)
def stroke(name,fn,width,m,n=40):
 def p(u,v):
  x,y,z=fn(u);r=width(u) if callable(width) else width
  return x,y+r*cos(2*pi*v),z+r*.6*sin(2*pi*v)
 return grid(name,p,n,9,m,True,caps=True)
def smooth(rows,t):
 i=min(int(t),len(rows)-2);f=t-i
 a,b,c,d=[np.array(rows[max(0,min(j,len(rows)-1))]) for j in (i-1,i,i+1,i+2)]
 return b+.5*f*(c-a+f*(2*a-5*b+4*c-d+f*(3*(b-c)+d-a)))
def gauss(x,y,w,h):return exp(-(x/w)**2-(y/h)**2)
group('01 Â· Facial structure')
# y, width radius, front, back
rows=[[15,.1,4,5],[20,24,-22,32],[35,40,-38,47],[55,47,-44,55],[73,46,-45,53],[88,43,-43,48],[100,40,-44,39],[110,35,-43,26],[119,25,-41,7],[126,13,-39,-16],[131,3,-36,-30],[131.5,.1,-34,-33.9]]
arr=np.array([smooth(rows,t) for t in np.linspace(0,len(rows)-1,250)])
def shape(x,y,z):
 a=abs(x)
 return z-4.1*gauss(x,y-100,3.7,4.1)-2.7*gauss(x,y-95,3.8,9)-1.75*gauss(x,y-112,10,3.4)-.85*gauss(x,y-114.3,6,1.2)-1.5*gauss(a-23,y-99,12,8)+2.25*gauss(a-21,y-87,14,7)-1.2*gauss(x,y-123,9,5)
def front(x,y):
 r,z,b=[np.interp(y,arr[:,0],arr[:,i]) for i in (1,2,3)]
 return shape(x,y,z+(b-z)*.5*(1-sqrt(max(0,1-(x/r)**2)))**1.29)
def head(u,v):
 y,r,z,b=arr[round(u*249)];a=2*pi*v;x=r*sin(a)
 return x,y,front(x,y) if cos(a)>0 else z+(b-z)*.5*(1-cos(a))
def tone(u,v,p):
 x,y,z=p;f=gauss(abs(x)-25,y-98,15,8)*.68+gauss(x,y-101,6,4)*.4+gauss(abs(x)-22,y-80,13,5)*.35
 return mix('ffb99e','ee5070',min(f,.82) if z<0 else 0)
grid('Head Â· malar and jaw',head,249,160,loop=True,paint=tone,caps=True)
for s in [-1,1]:
 ball('Ear',(s*42,94,-1),(5,10,6),skin)
group('02 Â· Orbital anatomy')
for s in (-1,1):
 def lid(t,upper):
  return 87-1.1*t+(-7.15 if upper else 5.5)*max(0,1-t*t)**.68
 def eye(u,v):
  t=2*u-1;x=s*(21.5+t*13.6);y=(1-v)*lid(t,True)+v*lid(t,False)
  return x,y,front(x,y)-.65-3.6*(1-t*t)*sin(v*pi)
 def iris(u,v,p):
  x,y,z=p;dx=abs(x)-20.6;dy=y-86.8;r=sqrt((dx/7.45)**2+(dy/7.8)**2)
  if r>1:return mix('fffafa','a36683',.45*exp(-v*6))
  base=mix('380831' if s<0 else '101339','ff2893' if s<0 else '1edfff',max(0,min(1,(dy+3)/9)))
  base*=.95+.12*cos(math.atan2(dy,dx)*32)
  if r>.85:base=mix(base,'220d26',min(1,(r-.85)*8))
  if r<.415:base=col('230c28')
  if r>.62 and r<.75 and dy>2:base=mix(base,'ffffff',.17)
  if (x-(s*20.6-3.4))**2+(dy+2.4)**2<2.65 or (x-(s*20.6+3.1))**2+(dy-3)**2<.65:return col('ffffff')*2
  return base
 grid('Iris Â· L' if s>0 else 'Iris Â· R',eye,104,56,paint=iris)
 for up in [True,False]:
  def lidpath(u):
   t=2*u-1;x=s*(21.5+t*13.6);y=lid(t,up);return x,y,front(x,y)-1.12
  stroke('Lash' if up else 'Lower lid',lidpath,lambda u:(.14+(1.55 if up else .15)*sin(pi*u*.82)**.7),ink)
  if up:
   for i in range(5):
    x,y,z=lidpath(.67+i*.078)
    stroke('Outer lash',lambda t:(x+s*t*(1.2+i*.9),y-(4.4+i*.18)*t**1.3,z+t*1.3),lambda t:.95*(1-t)**1.75,ink,16)
   def fold(t):
    x,y,z=lidpath(t*.8+.1);return x,y-3.5,front(x,y-3.5)-.35
   stroke('Fold',fold,lambda t:.33*sin(pi*t),brow)
 def eyebrow(t):
  x=s*(9+25*t);y=72-2.2*sin(t*pi*.91)+t*1.3;return x,y,front(x,y)-.52
 stroke('Brow',eyebrow,lambda u:.13+1.15*sin(pi*u)**.75,brow)
group('03 Â· Expression')
def lip(t):
 x=(t-.5)*21;y=112.8-1.22*(x/10)**2+.26*cos(x*.46);return x,y,front(x,y)-.1
def petal(u,v):
 x,y,_=lip(u);a=sin(pi*u)**.66
 y+=(v-.44)*3.5*a
 return x,y,front(x,y)+.08-(.1+.66*sin(pi*v)**.7)*a
def lip_tone(u,v,p):
 c=mix('f99390','d55366',.72*(1-v))
 c=mix(c,'8e2f43',.84*exp(-((v-.405)/.094)**2))
 return mix(c,'fff8ee',.85*gauss(u-.5,v-.78,.095,.055))
grid('Lips · attached',petal,68,38,paint=lip_tone)
for s in [-1,1]:ball('Nostril',(s*1.25,101.1,front(1.65,101.1)-.35),(.3,.18,.23),brow)
group('Studio')
def camera(name,y,size,angle=0):
 a=math.radians(angle);target=xyz((0,y,0))
 bpy.ops.object.camera_add();cam=bpy.context.object;cam.name=name;cam.data.type='ORTHO';cam.data.ortho_scale=size*.002
 cam.location=target+Vector((sin(a),-cos(a),0))*5;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
 return cam
facecam=camera('Portrait',82,179);bodycam=camera('Full figure',450,985)
for pos,powr in [((-1,-1.6,2.4),88),((1,-1.2,1.4),42),((.2,.8,2.2),102)]:
 bpy.ops.object.light_add(type='AREA',location=pos);l=bpy.context.object;l.data.energy=powr;l.data.size=2.2;l.rotation_euler=(Vector((0,0,1.3))-l.location).to_track_quat('-Z','Y').to_euler()
def render(name,cam):
 scene.camera=cam;scene.render.filepath=str(out/(name+'.png'));bpy.ops.render.render(write_still=True)
if mode=='face':
 render('FaceStudy',facecam);render('FaceStudy34',camera('Angle',85,180,40));render('FaceProfile',camera('Profile',85,180,90))
 scene.camera=facecam;bpy.ops.wm.save_as_mainfile(filepath=str(out/'Head.blend'))
else:
 exec((out/'figure.py').read_text(encoding='utf-8-sig'))
