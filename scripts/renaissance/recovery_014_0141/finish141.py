def oldcolors(obj):
 data=np.empty((len(obj.data.vertices),4),'f')
 obj.data.color_attributes['Pigment'].data.foreach_get('color',data.ravel())
 return data[:,:3].astype(float)
# Preserve the original locks, vary their arcs and redistribute the ends of the fringe.
for obj in [*group('06'),*group('07')]:
 key=base(obj);p=project(obj);x,y,z=p.T
 a=abs(x);s=1 if x.mean()>0 else -1
 fore=key in ['Forelock','Parting glint','Part','Curtain','Wisp','Cheek frame','Temple underlayer','Temple sweep','Filament','Temple curl']
 fall=smooth((y-89)/190)
 dx=np.zeros_like(x);dy=dx.copy();dz=dx.copy()
 if key in ('Curtain','Wisp'):
  dx+=s*(2.85*gauss(a-22,y-66,15,17)+1.6*gauss(a-34,y-72,7,14))
  dy-=5.7*gauss(a-31,y-74,14,11)
  dz-=1.25*gauss(a-30,y-73,18,12)
 if key in ('Forelock','Parting glint'):
  dx+=1.8*gauss(x+5,y-50,17,19)-1.9*gauss(x-8,y-82,13,12)
  dy-=1.2*smooth((y-55)/27)
  dz+=.7*gauss(x,y-76,14,13)
 if key=='Part':
  dx+=s*(1.9+1.5*s)*gauss(a-10,y-65,10,20)
  dy-=(4.5 if s<0 else 2.8)*gauss(a-14,y-72,12,13)
 if key in ('Temple sweep','Temple curl','Temple underlayer'):
  dx+=s*1.1*gauss(a-45,y-69,10,19)
  dy-=2.1*gauss(a-50,y-80,18,18)
 if key in ('Cheek frame','Filament'):
  dx+=s*(2.7*gauss(a-39,y-101,12,14)-1.9*gauss(a-40,y-139,12,15)+1.8*gauss(a-38,y-163,12,13))
  dy+=smooth((y-120)/65)*4.9
  dz-=3*smooth((y-105)/48)+3.5*smooth((y-150)/30)
 if obj.users_collection[0].name.startswith('07'):
  phase=x.mean()*.047+z.mean()*.061
  dx+=s*fall*(2.9+5.1*np.sin(y*.061+phase))
  dy+=fall*(4.4*np.sin(.053*x+phase)+1.5)
  dz+=fall*(3.1+3.8*np.cos(y*.057+phase))+.075*np.maximum(0,z-56)*gauss(x,y-164,96,90)
 if key!='Crown':
  target(obj,np.c_[x+dx,y+dy,z+dz],'Silk · bend','Cabello')
 raw=oldcolors(obj)
 # Cues follow the longitudinal vertex rings. No extra hair objects.
 if key=='Crown':
  color=raw*np.array([1.01,.91,.86])
 else:
  side=(np.arange(len(y))%24)/24*2*np.pi
  streak=.84+.115*np.abs(np.sin(side))+.055*np.sin(11*side+.011*y)
  tint=blend(np.array([1.,.89,.83]),np.array([1.,1.02,1.04]),smooth((y-105)/93))
  color=raw*tint*streak[:,None]
  band=np.exp(-((y-42-.009*(a-24)**2+3*np.sin(side)+1.2*np.sin(x*.7))/5.4)**2)
  band*=.26+.30*abs(np.sin(7*side+y*.09))
  color=blend(color,np.array([1.34,1.04,.79]),band*.68)
  color+=((.075*gauss(x,y-65,66,13)+.18*gauss(x,y-36,62,28))*np.maximum(0,np.cos(side*6))**6)[:,None]*[1,.71,.46]
  color*=1-(.13*gauss(a-49,y-109,15,27))[:,None]
 finish(obj,color,'Golden silk',.46,.26,'Cabello')
def body_adjust(p):
 x,y,z=p.T
 a=abs(x);s=np.sign(x)
 front=smooth((4-z)/32);rear=smooth((z-5)/42)
 # Preserve shoulder and elbow positions. No global change of volume.
 ridge=gauss(a-33,y-167-.14*(a-30),21,3.4)
 notch=gauss(x,y-164,8,6)
 dz=front*(1.45*notch-1.16*ridge+.77*gauss(a-36,y-172-.14*(a-30),19,4.9))
 dz+=front*(.62*gauss(x,y-275,4.4,28)+1.36*gauss(x,y-295,2.3,3)-.88*gauss(a-16,y-293,14,24))
 dz+=front*(.75*gauss(a-32,y-228,22,23)-.84*gauss(a-30,y-201,21,17))
 dz+=rear*(1.15*gauss(a-44,y-393,26,31)-1.27*gauss(x,y-357,13,43)-.87*gauss(x,y-233,5,65))
 dx=s*(-1.25*gauss(a-20,y-138,10,16)-.84*gauss(a-49,y-272,16,28)
      +1.33*gauss(a-62,y-301,16,23)-1.24*gauss(a-87,y-357,16,18)
      +.8*gauss(a-92,y-379,14,21)-1.17*gauss(a-84,y-461,24,38))
 dx+=s*(-.87*gauss(a-79,y-636,19,31)+.46*gauss(a-71,y-676,15,31)-.64*gauss(a-66,y-787,7,14))
 dx+=s*(.7*gauss(a-16,y-634,11,39)+.43*gauss(a-34,y-788,8,19))
 dy=.87*gauss(a-40,y-156,21,12)-1.16*gauss(a-27,y-212,23,27)*front
 # Small local separations only below the webbing.
 dx+=s*(a-146)*.058*smooth((y-400)/18)*gauss(a-147,y-421,27,23)
 dz-=.68*gauss(a-148,y-429,21,12)
 dx+=s*(a-50)*.025*smooth((y-882)/14)
 dz+=.94*rear*gauss(a-50,y-818,19,15)-.94*gauss(a-50,y-869,21,18)
 return p+np.c_[dx,dy,dz]
from artistic_controls import fit_tube
from mathutils.bvhtree import BVHTree
for obj in [*group('04'),*group('05'),*group('08')]:
 p=project(obj);x,y,z=p.T
 if y.max()<125:continue
 dest=body_adjust(p)
 if base(obj) in ('Halter','Fine chain'):
  adjusted=fit_tube(local(dest),10,contact,.00034,passes=4)
  dest=adjusted[:,[0,2,1]]*[500,-500,500]+[0,904,0]
 if obj.name=='Bodice':
  dest[:,2]-=.65*gauss(x,y-219,6,12)*smooth((-z-30)/18)
 if obj.name in ('Bodice','Briefs'):
  # Interpolate the seam across the same boundary vertices instead of stepping per triangle.
  a=abs(x)
  if obj.name=='Bodice':
   y1=np.where(z<0,205-15*np.exp(-((a-37)/22)**2)+14*np.exp(-(a/16)**2),214)
   y2=248-11*(a/70)**2
  else:
   y1=354-33*(a/85)**1.55
   y2=404-67*(a/84)**.72+np.where(z>0,9,0)
  band=smooth((3.65-np.minimum(y-y1,y2-y))/1.85)
  silk=blend(rgb('ffd5e9'),rgb('ec448b'),band)
  finish(obj,silk,'Silk trim',.43,.24)
  seam=obj.data.materials[1].copy()
  obj.data.materials[1]=seam
  tree=seam.node_tree
  output=next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL')
  orig=output.inputs[0].links[0].from_socket
  alt=tree.nodes.new('ShaderNodeBsdfPrincipled')
  alt.inputs['Roughness'].default_value=.43;alt.inputs['Specular IOR Level'].default_value=.24
  at=tree.nodes.new('ShaderNodeVertexColor');at.layer_name='Beauty'
  tree.links.new(at.outputs[0],alt.inputs[0])
  switch=tree.nodes.new('ShaderNodeMixShader')
  tree.links.new(orig,switch.inputs[1]);tree.links.new(alt.outputs[0],switch.inputs[2])
  tree.links.new(switch.outputs[0],output.inputs[0])
  drive(switch.inputs[0],'default_value',ctrl,'Color',selector='Estilo')
 target(obj,dest,'Anatomy · balance','Anatomia')
 if base(obj).startswith('Anatomy'):
  tone=oldcolors(obj)*np.array([1.,1.045,1.06])
  a=abs(x)
  shade=gauss(x,y-148,28,17)*.16+gauss(a-34,y-172,20,6)*.12+gauss(x,y-295,3,3)*.38
  tone=blend(tone,rgb('c0635e'),shade*smooth((10-z)/24))
  tone=blend(tone,rgb('f37b76'),.14*gauss(a-37,y-555,24,24)+.19*gauss(a-149,y-419,21,20)+.18*gauss(a-51,y-895,28,14))
  finish(obj,tone,'Warm skin',.67,.16)
  choose(2)
  contact=BVHTree.FromObject(obj,bpy.context.evaluated_depsgraph_get())
camera('Beauty portrait',119,276,16,4,-4)
camera('Beauty bust',151,336,-21,3,2)
choose(2)
if mode=='preview':
 save('Beauty_checkpoint.blend')
 for cam in ['Portrait','Giro facial','Perfil facial','Full figure','Beauty portrait','Back']:
  render('review_'+cam,cam,(640,800),10)
else:
 exec((out/'deliver141.py').read_text(encoding='utf-8-sig'))
