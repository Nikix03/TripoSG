group('04 · Adaptive anatomy')
data=np.load(out/'anatomy.npz');p=data['vertices'];f=data['faces']
flush=np.zeros(len(p))
for x0,y0,w,h,amount in [(37,554,26,20,.26),(50,805,20,25,.17),(144,404,26,30,.28),(50,891,31,18,.25),(97,270,20,25,.16),(0,292,4,6,.22)]:
 flush+=amount*np.exp(-((np.abs(p[:,0])-x0)/w)**2-((p[:,1]-y0)/h)**2)
body=mesh('Anatomy · continuous',p,f,pig,mix('ffb29f','ef5064',flush[:,None]))
mod=body.modifiers.new('Surface relaxation','SMOOTH');mod.factor=.66;mod.iterations=4
# Fit a basic two-piece study suit to the exterior.
group('05 · Fitted study suit')
center=p[f].mean(1);x=np.abs(center[:,0]);y=center[:,1];z=center[:,2]
top=np.where(z<0,205-15*np.exp(-((x-37)/22)**2)+14*np.exp(-(x/16)**2),214)
bottom=248-11*(x/70)**2
waist=354-33*(x/85)**1.55
leg=404-67*(x/84)**.72
cloth=mat('Pearl pink','ffe1fa',.4)
edge=mat('Orchid','db4488')
for name,first,last,select in [('Bodice',top,bottom,(x<61)&((z< -24)|(z>20)|(x<59))),('Briefs',waist,leg+np.where(z>0,9,0),x<90)]:
 use=(y>=first)&(y<=last)&select
 ids,inv=np.unique(f[use].ravel(),return_inverse=True)
 normal=np.zeros(len(p)*3,'f');body.data.vertices.foreach_get('normal',normal)
 garment=mesh(name,p[ids]+normal.reshape(-1,3)[ids][:,[0,2,1]]*[.97,-.97,.97],inv.reshape(-1,3),cloth)
 garment.data.materials.append(edge);garment.data.polygons.foreach_set('material_index',((y-first<3)|(last-y<2.3))[use].astype('i'))
 sm=garment.modifiers.new('Bias','SMOOTH');sm.factor=.55;sm.iterations=4
 shell=garment.modifiers.new('Lining','SOLIDIFY');shell.thickness=.001
def tube(name,points,width,m):
 def fn(u,v):
  t=u*(len(points)-1);pos=smooth(points,t)
  tangent=Vector(smooth(points,min(len(points)-1,t+.005))-smooth(points,max(0,t-.005))).normalized()
  side=tangent.cross(Vector((0,0,1))).normalized()
  second=tangent.cross(side)
  return pos+np.array(side)*width*cos(v*2*pi)+np.array(second)*width*sin(v*2*pi)
 return grid(name,fn,52,10,m,True,caps=True)
for s in [-1,1]:
 tube('Halter',[(s*x,y,z) for x,y,z in [(43,198,-65),(39,188,-57),(35,177,-41),(27,162,-27),(22,150,-13),(21,144,4),(20,150,24),(26,161,38),(38,189,44),(38,220,43)]],1.55,edge)
if mode!='anatomy':exec((out/'ornament.py').read_text(encoding='utf8'))
if mode!='anatomy':exec((out/'locks.py').read_text(encoding='utf8'))
def prepare():
 scene.camera=bodycam
 for screen in bpy.data.screens:
  for a in screen.areas:
   if a.type=='VIEW_3D':
    a.spaces.active.region_3d.view_perspective='CAMERA'
    a.spaces.active.overlay.show_overlays=False
    a.spaces.active.shading.color_type='VERTEX';a.spaces.active.shading.light='STUDIO'
 bpy.ops.object.select_all(action='DESELECT')
 bpy.ops.file.pack_all()
prepare()
if mode=='anatomy':
 camera('Profile closeup',85,180,90)
 bpy.ops.wm.save_as_mainfile(filepath=str(out/'Niki_014_Anatomy_Master.blend'))
 for label,cam in [('Front',bodycam),('Angle',camera('Turn',450,985,40)),('Side',camera('Side',450,985,90)),('Back',camera('Back',450,985,180)),('Detail',camera('Torso',250,440))]:render('Anatomy'+label,cam)
 render('BareFace',facecam)
 scene.view_layers[0].material_override=clay
 render('BareClay',facecam)
 render('BareProfile',camera('Side portrait',85,180,90))
else:
 exec((out/'beauty.py').read_text(encoding='utf8'))
