import json,sys,re
from pathlib import Path
from PIL import Image,ImageDraw
import numpy as np
d=Path(sys.argv[1])
def read(f):return json.loads((d/f).read_text(encoding='utf-8-sig'))
fit=read('Studio/fit.json');v=[x for p in fit.values() for x in p]
stats={k:float(np.mean([abs(x[k]-x['observed']) for x in v])) for k in ['prior','fit']}
report=dict(status="artistic study, review required",engine="reviewed anatomical sections plus original hand-authored Blender surfaces",neural_selected=False,character_gen=read('Inputs/NEURAL_RESULT.json'),resources=read('Inputs/CharacterGen/mesh/resources.json'),gpu="RTX 5070",inputs=dict(size=1024,content_height=920,views=['right','back','mirrored right','front'],independent=3,three_quarter='visual control only'),fit=dict(prior_and_fit_absolute_radius_error=stats,units='normalized image pixels',samples=len(v),training_data=True,per_section={k:len(x) for k,x in fit.items()}),limitations=['uncalibrated illustrations','manual landmarks','unrigged','no VRChat validation','clipping and retopology pending','no distribution approval'])
mesh=np.load(d/'Studio/anatomy.npz')
points=mesh['vertices']
report['body']={'vertices':len(points),'triangles':len(mesh['faces']),'identical_before_blender':bool(all(np.array_equal(mesh[k],np.load(d/'anatomy.npz')[k]) for k in ['vertices','faces']))}
for name,axis,origin in [('front',0,151),('back',0,159),('side',2,88)]:
 im=Image.open(d/'Inputs'/(name+'.png')).convert('RGBA')
 canvas=Image.new('RGB',im.size,'#33313b');canvas.paste(im,mask=im.getchannel('A'))
 draw=ImageDraw.Draw(canvas)
 for y in range(130,903):
  row=points[np.abs(points[:,1]-y)<1,axis]
  if row.size:
   for x in (row.min(),row.max()):
    col=origin+(-x if name=='back' else x)*im.height/895
    draw.ellipse((col-1,y-10,col+1,y-8),fill='#21f6c1')
 canvas.save(d/('projection-'+name+'.png'))
report['tests']=(d/'tests.log').read_text(encoding='utf-16',errors='replace').splitlines()[-4:]
(d/'014_Report.json').write_text(json.dumps(report,indent=2),encoding='utf8')
page="""<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>AETHRYX · 014</title>
<style>body{font:17px/1.55 system-ui;color:#f3ecf1;background:#15141b;margin:auto;max-width:1450px;padding:3vw}h1{font:normal clamp(40px,7vw,90px) Georgia;margin:.15em 0}h2{font:normal 34px Georgia;margin:1.5em 0 .4em}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(240px,100%),1fr));gap:12px}figure{margin:0;background:#252431;border-radius:12px;overflow:hidden}img{display:block;width:100%;aspect-ratio:4/5;object-fit:contain;background:#292930}figcaption{padding:11px;font-size:14px}a{color:#87efe0}small{color:#ff97bc;letter-spacing:.14em}p{max-width:92ch}button{font:inherit;background:#f9b4ca;padding:.55em 1em;border:0;border-radius:4px;cursor:pointer}.atlas img{aspect-ratio:1.5}</style>
<small>AETHRYX STUDIO　/　014　·　REVISIÓN LOCAL</small><h1>Divine Rebirth X</h1>
<p>Estudio anatómico y facial original. El cuerpo se ajustó a tres siluetas con secciones revisadas. Cabeza, pelo, conjunto básico y adornos se construyeron específicamente para esta referencia. No tiene rig. Pulsa cualquier imagen para verla completa.</p>
<a href="Niki_014_Beauty_Master.blend">Maestro artístico</a>　<a href="Niki_014_Anatomy_Master.blend">Anatomía</a>　<a href="014_Report.json">Mediciones</a>　<a href="CONTINUATION.md">Continuidad</a>
<h2>Identidad y proporciones</h2><button onclick="for(let a of document.querySelectorAll('a[data-color]')){let src=a.getAttribute('href')===a.dataset.color?'Clay'+a.dataset.color:a.dataset.color;a.href=src;a.firstChild.src=src}">Alternar material y arcilla</button><br><br>"""
def grid(title,files,swap=False,wide=False):
 global page
 if title:page+='<h2>'+title+'</h2>'
 page+='<section'+(' class="atlas"' if wide else '')+'>'
 for f,label in files:
  assert (d/f).is_file(),f
  tag=' data-color="'+f+'"' if swap else ''
  page+=f'<figure><a href="{f}"{tag}><img src="{f}" alt="{label}"></a><figcaption>{label}</figcaption></figure>'
 page+='</section>'
grid('',[('01_Front.png','Frente'),('02_Side.png','Perfil'),('03_Back.png','Espalda'),('04_ThreeQuarter.png','Tres cuartos')],True)
grid('',[('05_Face.png','Rostro'),('07_Eyes.png','Ojos'),('06_Hair.png','Ondas y color')],True)
grid('Referencia anatómica y atlas facial',[('../../nikifinal2.png','Anatomía objetivo'),('../008A_Facial_Intelligence_X/20261221-112338/008A_Facial_Atlas.png','Detalles 008A')],wide=True)
grid('Forma sin peinado',[('BareFace.png','Sin cabello'),('BareClay.png','Arcilla'),('BareProfile.png','Perfil sin cabello'),('Portrait34.png','Giro'),('Portrait90.png','Perfil')])
grid('Comparación facial',[('Inputs/face.png','Objetivo'),('History/Apotheosis-face.png','Apotheosis · histórico'),('History/Sio-commercial-face.png','Banco comercial · derivado 012B'),('History/Genesis013-face.png','Genesis013 · rechazado'),('05_Face.png','014 · original')])
grid('Comparación corporal',[('Inputs/front.png','Referencia'),('History/Apotheosis-front.png','Apotheosis'),('History/Sio-commercial-front.png','Banco comercial · 012B'),('History/Genesis013-front.png','Genesis013'),('01_Front.png','014 · original')])
grid('Alternativas descartadas',[('History/Perfection-front.png','Perfection'),('History/Native-front.png','Base neuronal histórica'),('History/CharacterGen014-opposite-front.png','CharacterGen 014 · frontal'),('History/CharacterGen014-opposite-face.png','Fusión de rasgos'),('History/CharacterGen014-front.png','CharacterGen 014 · reverso')])
grid('Contorno exterior del cuerpo',[('projection-'+k+'.png',k) for k in ['front','side','back']])
page+='<p>En verde, extremos horizontales de la superficie corporal sin pelo ni ropa. Las vistas se normalizaron por altura y eje central. Las diferencias de pose, manos superpuestas y perspectiva limitan la lectura. Los paneles históricos se reencuadraron por altura y conservan sus poses. El ajuste todavía es simétrico. Revisar raíces, uniones del traje, caderas, dedos y talones antes del rig.</p></html>'
(d/'Comparacion_014.html').write_text(page,encoding='utf8')
