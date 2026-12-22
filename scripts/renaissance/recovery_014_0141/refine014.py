from pathlib import Path
def update(name,changes):
 p=Path(name)
 src=p.read_text(encoding='utf8')
 for a,b in changes:
  assert a in src,a
  src=src.replace(a,b)
 p.write_text(src,encoding='utf8')
update('locks.py',[
 ("(6,20,-30),(7,38,-48),(9 if s<0 else 5,56,-54),(6 if s<0 else 2,70,-53),(8 if s<0 else -4,76 if s<0 else 84,-48)],7.5,4","(6,19,-28),(9 if s<0 else 2,38,-46),(11 if s<0 else 2,56,-52),(12 if s<0 else 6,69,-51),(15 if s<0 else 10,72 if s<0 else 76,-47)],7.1,3.6"),
 ("group('07 · Cascades')","""lock('Forelock',[(1,12,-2),(-5,18,-28),(-7,33,-46),(-5,50,-55),(-3,66,-54),(2,78,-50),(9,85,-47)],8.9,3.5,(0,0,-1),index=2)
lock('Parting glint',[(2,17,-29),(-9,33,-49),(-9,50,-57),(-4,73,-53),(3,85,-48)],1.05,.75,(0,0,-1),index=1)
group('07 · Cascades')"""),
 ("(58,83,-19),(67,77,-14)],9","(56,79,-19),(68,79,-14)],8"),
 ("(8,6","(8,6") if False else ("(43,92,-27),(36,114,-22),(34,139,-28),(45,164,-45),(40,182,-55)","(44,92,-27),(36,114,-22),(33,137,-24),(40,156,-36),(40,172,-44),(34,181,-49)"),
 ("11.5+4*sin(a),6.5","11+4*sin(a),6.3"),
 ("strand('Wave %02d'%i,pts,11+4*sin(a),6.3,(sa,0,ca),tip,i)","""strand('Wave %02d'%i,pts,11+4*sin(a),6.3,(sa,0,ca),tip,i)
  if i%2==0:
   strand('Accent',[(x+sa*(5+4*sin(j)),y,z+ca*(7+3*sin(j))) for j,(x,y,z) in enumerate(pts)],1.6,1.15,(sa,0,ca),tip,i+3)"""),
 ("'ff007d' if s<0 else '00bafc'","'ff007d' if i<6 or s<0 else '00bafc'"),
 ("'ff5c9b' if s<0 else '74e4fd'","'ff5c9b' if i<6 or s<0 else '74e4fd'")])
update('divine014.py',[
 ("if colors is not None:","if colors is None and m!=pig:colors=np.tile(m.node_tree.nodes['Principled BSDF'].inputs[0].default_value[:3],(len(pts),1))\n if colors is not None:"),
 ("r<.44","r<.415"),("1.9 or (x-","2.65 or (x-"),
 ("if (x-(s*20.6-3.4))","if r>.62 and r<.75 and dy>2:base=mix(base,'ffffff',.17)\n  if (x-(s*20.6-3.4))"),
 ("t:1.15","t:1.15") if False else ("y-(3.3+i*.12)*t**1.45","y-(4.4+i*.18)*t**1.3"),
 ("(s*1.25,101.1","(s*1.25,101.1"),
 ("('Drop'","('Drop'") if False else ("(-1,-1.6,2.4),80","(-1,-1.6,2.4),88")])
update('figure.py',[
 ("body=mesh('Anatomy · continuous',p,f,skin)","""flush=np.zeros(len(p))
for x0,y0,w,h,amount in [(37,554,26,20,.26),(50,805,20,25,.17),(144,404,26,30,.28),(50,891,31,18,.25),(97,270,20,25,.16),(0,292,4,6,.22)]:
 flush+=amount*np.exp(-((np.abs(p[:,0])-x0)/w)**2-((p[:,1]-y0)/h)**2)
body=mesh('Anatomy · continuous',p,f,pig,mix('ffb29f','ef5064',flush[:,None]))"""),
 ("a.spaces.active.shading.color_type='VERTEX'","a.spaces.active.shading.color_type='VERTEX';a.spaces.active.shading.light='STUDIO'"),
 ("if mode=='anatomy':\n bpy","if mode=='anatomy':\n camera('Profile closeup',85,180,90)\n bpy"),
 ("render('Anatomy'+label,cam)","render('Anatomy'+label,cam)\n render('BareFace',facecam)\n scene.view_layers[0].material_override=clay\n render('BareClay',facecam)\n render('BareProfile',camera('Side portrait',85,180,90))")])
update('beauty.py',[("scene.camera=bodycam","scene.camera=bodycam\nscene.cycles.samples=14"),("scene.view_layers[0].material_override=clay","render('Portrait34',camera('Face angle',85,180,37))\nrender('Portrait90',camera('Side close',85,185,90))\nscene.view_layers[0].material_override=clay")])
