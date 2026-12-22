import sys,cv2,numpy as np,json
from PIL import Image,ImageOps
from pathlib import Path
t,d,out=map(Path,sys.argv[1:])
out.mkdir(exist_ok=True)
im=Image.open(t/'nikifinal2.png').convert('RGB')
fg=np.array(Image.open(d/'Profiles/2/silhouette.png').convert('L'))
regions={
'front':[(208,0),(490,0),(497,343),(529,449),(490,904),(199,904),(196,390),(208,340)],
'side':[(491,0),(715,0),(721,243),(716,309),(673,373),(672,904),(528,904),(526,391),(493,298)],
'back':[(729,0),(974,0),(972,297),(997,438),(949,442),(955,901),(686,901),(680,433),(709,334),(728,298)],
'three':[(976,0),(1218,0),(1218,910),(1003,910),(1003,432),(977,345)]}
for name,poly in regions.items():
 region=cv2.fillPoly(np.zeros_like(fg),[np.array(poly)],255)
 alpha=fg&region
 if name=='front':alpha[400:450,:196]=0
 n,l,stats,_=cv2.connectedComponentsWithStats(alpha)
 alpha=np.uint8(l==1+stats[1:,4].argmax())*255
 obj=im.copy();obj.putalpha(Image.fromarray(alpha));obj=obj.crop(obj.getbbox());obj.save(out/(name+'.png'))
 if name=='front':
  hair=im.copy();hair.putalpha(Image.fromarray(alpha&np.array(Image.open(d/'Profiles/2/hair.png').convert('L'))));hair.crop((215,0,480,330)).save(out/'hair.png')
 for file,obj2 in {'front':[('03_FRONT',obj)],'side':[('00_RIGHT',obj),('02_LEFT',ImageOps.mirror(obj))],'back':[('01_BACK',obj)],'three':[]}[name]:
  w=round(obj2.width*920/obj2.height)
  canvas=Image.new('RGBA',(1024,1024))
  canvas.paste(obj2.resize((w,920),Image.Resampling.LANCZOS),((1024-w)//2,52));canvas.save(out/(file+'.png'))
for name,i in [('face',2),('profile',3)]:
 img=Image.open(d/f'Profiles/3/panel-{i}.png')
 img.save(out/(name+'.png'))
json.dump(regions,open(out/'regions.json','w'))
