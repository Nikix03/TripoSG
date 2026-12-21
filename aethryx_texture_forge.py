"""Niki-specific hybrid build. CharacterGen body and the operator's fitted Rebirth head."""
from pathlib import Path
import hashlib
import json
import time
from io import BytesIO
import numpy as np
from PIL import Image
from aethryx_focus import audit
from aethryx_materials import uv_surface_samples, project_ornament, pad_uv_gutters
from aethryx_rig import _batch_skin_nodes, _coalesce_material_slots

REFERENCE = '0026b234217a54c25e5a37a875e5e9e3e41a8774af401ea47337ae7fefb61988'
SOURCES = {'PC':'2d26f95bc7131b025e8e6561073524313dc15c8a554081851ac0512bcb00fc96',
           'Showcase':'3ccace03536078f9a2649f71e0b9bf47656c043bf4457e4bf5de4828d4520d5a'}


def regions(points):
    x,y,z = np.moveaxis(points,-1,0)
    r = abs(x+15)
    rear = (z < -19) & (y>0) & (r>120)
    sleeve = (r>133) & (y>46) & (abs(y-(389-.74*r)) < 57) & ~rear
    hair = ((y>43)&(r>125)&~sleeve&(z<24)) | ((y>80)&(z<-53))
    return sleeve, hair


def merge_weights(joints, weights):
    """Combine repeated glTF joint indices before Blender creates vertex groups."""
    j,w=joints.copy(),weights.copy()
    if not np.isfinite(w).all() or np.any(w < 0):
        raise ValueError("Peso inválido")
    for col in range(1,4):
        for prev in range(col):
            same=j[:,prev]==j[:,col]
            w[same,prev]+=w[same,col]
            w[same,col]=0.
    total=w.sum(1,keepdims=True)
    if np.any(total<=0) or not np.isfinite(total).all():
        raise ValueError("Peso inválido")
    order=np.argsort(-w,axis=1)
    return np.take_along_axis(j,order,axis=1),np.take_along_axis(w/total,order,axis=1)


def arm_guard(v, j, w):
    """Rebind rear curtain and torso. Keep a continuous falloff near the sleeve."""
    x,y,z = v.T
    r = abs(x+15)
    arm = ((j>=5)&(j<=8)) | ((j>=14)&(j<=32)) | (j>=38)
    distance = abs(y-(389-.74*r))
    keep = np.clip((r-108)/50,0,1)*np.clip((84-distance)/31,0,1)
    keep *= np.clip((z+56)/42,0,1)
    keep = np.where((r>315)&(z>0),1.,keep)
    _, curtain = regions(v)
    keep[curtain & (z<-12)] = 0.
    # The original fused hand must not follow individual phalanges.
    j=j.copy()
    j[(j>=14)&(j<=28)]=8
    j[(j>=38)&(j<=52)]=32
    total = (w*arm).sum(1)
    w = w.copy()
    j = j.copy()
    w[arm] *= np.broadcast_to(keep[:,None],w.shape)[arm]
    fallback = np.where(y>300,3,np.where(y>165,2,np.where(y>45,1,0)))
    ids = np.where((total>0)&(keep<1))[0]
    idx = w[ids].argmin(1)
    j[ids,idx] = fallback[ids]
    w[ids,idx] += total[ids]*(1-keep[ids])
    w /= w.sum(1,keepdims=True)
    after = np.isin(j,[*range(5,9),*range(14,33),*range(38,53)])
    _,hair = regions(v)
    stats = dict(changed=len(ids), hair_samples=int(hair.sum()),
                 arm_on_hair_before=int((total[hair]>.1).sum()),
                 arm_on_hair_after=int(((w*after).sum(1)[hair]>.1).sum()))
    j,w=merge_weights(j,w)
    return j,w,stats


def atlas(g, v, uv, f, reference, folder, size):
    import cv2
    doc = g.document
    view = doc['bufferViews'][doc['images'][0]['bufferView']]
    start = view.get('byteOffset',0)
    raw = g.binary[start:start+view['byteLength']]
    original = Image.open(BytesIO(raw)).convert('RGB')
    original.save(folder/'Native.png')
    base = np.array(original.resize((size,size),Image.Resampling.LANCZOS))
    xyz, valid = uv_surface_samples(v,uv,f,size)
    x,y,z = np.moveaxis(xyz,-1,0)
    sleeves,hair = regions(xyz)
    hair &= valid
    sleeves &= valid
    # Restrict recolouring to the rear curtain. Do not paste the portrait over the body.
    blend = np.clip((y[hair]-40)/200,0,1)[:,None]
    tips = np.where(x[hair,None]<0,[248,92,158],[124,211,244])
    shade = base[hair].mean(1,keepdims=True)/255
    base[hair] = .35*base[hair]+.65*(tips*(1-blend)+blend*[255,218,172])*(.45+.55*shade)
    garment = valid & (z>91)&(y>204)&(y<216+.59*abs(x+15))&(abs(x+15)<106)
    dark = garment | (sleeves & (z>10) & (y<185) & (y>100))
    base[dark] = .38*base[dark]+.62*np.array([30,13,40])
    # Soften the original lighting on exposed midriff without flattening the straps.
    mid=valid&(y>125)&(y<201)&(z>95)&(abs(x+15)<75)
    fade=(.45*np.clip((y[mid]-125)/19,0,1)*np.clip((201-y[mid])/21,0,1)
          *np.clip((75-abs(x[mid]+15))/23,0,1))[:,None]
    base[mid]=base[mid]*(1-fade)+fade*np.array([252,194,172])
    # Keep the native boot hardware visible behind the separate 3D laces.
    boots = valid & (y < -345)
    # Bring exposed skin towards the portrait palette while retaining local shading.
    red, green, blue = np.moveaxis(base.astype(float),-1,0)
    warmth = np.clip((red-green-8)/30,0,1)*np.clip((green-blue+4)/20,0,1)
    skin = valid & (y>125) & (y<325) & (abs(x+15)<98) & (z>49) & ~dark
    from aethryx_materials import refine_surface
    base = refine_surface(base,.32*warmth*skin,boots)
    reference = Image.open(reference).convert('RGB').resize((600,800),Image.Resampling.LANCZOS)
    tree = project_ornament(base,xyz,garment,reference,(285,158,323,194),np.array([-77,234]),(46,41))
    hand = project_ornament(base,xyz,sleeves&(x>0)&(z>0),reference,(390,168,425,222),
                            np.array([277,150]),(47,68),-.78)
    for name,mask in [('hair',hair),('sleeves',sleeves),('bust',garment),('tree',tree),('hamsa',hand)]:
        Image.fromarray((mask*255).astype('uint8')).save(folder/(name+'.png'))
    padded = pad_uv_gutters(base,valid,4)
    Image.fromarray(padded).save(folder/'BaseColor.png')
    rough = np.full(valid.shape,196,np.uint8)
    rough[hair],rough[garment|sleeves] = 135,153
    metal = (np.maximum(tree,hand)*168).astype(np.uint8)
    rough, metal = np.moveaxis(pad_uv_gutters(np.stack((rough, metal), -1), valid, 4), -1, 0)
    for name,channel in [('Roughness',rough),('Metallic',metal)]:
        Image.fromarray(channel).save(folder/(name+'.png'))
    packed = np.stack((np.full_like(rough,255),rough,metal),-1)
    Image.fromarray(packed).save(folder/'ORM.png')
    for name in ['BaseColor','ORM']:
        data = (folder/(name+'.png')).read_bytes()
        g.binary.extend(bytes(-len(g.binary)%4))
        doc['bufferViews'].append(dict(buffer=0,byteOffset=len(g.binary),byteLength=len(data)))
        g.binary.extend(data)
        image = dict(bufferView=len(doc['bufferViews'])-1,mimeType='image/png',name='Niki-'+name)
        if name=='BaseColor':
            doc['images'][0] = image
        else:
            doc['images'].append(image)
            doc['textures'].append(dict(source=len(doc['images'])-1))
            pbr=doc['materials'][0]['pbrMetallicRoughness']
            pbr.update(metallicRoughnessTexture=dict(index=len(doc['textures'])-1),metallicFactor=1.)
    return dict(atlas=size,valid=int(valid.sum()),hair=int(hair.sum()),
                tree=int((tree>.1).sum()),hamsa=int((hand>.1).sum()))


def joint_chains(g):
    from aethryx_rebirth import ORIGIN
    d=g.document
    skin=d['skins'][0]
    nodes=d['nodes']
    inv=g.packed(skin['inverseBindMatrices'])
    head=skin['joints'][4]
    for side,index in [(-1,37),(1,13)]:
        eye=ORIGIN+[side*29,2,55]
        nodes[skin['joints'][index]]['translation']=(eye/1000+inv[4,12:15]).tolist()
        inv[index,12:15]=-eye/1000
        parent=head
        previous=-inv[4,12:15]
        for k,(x,y,z) in enumerate([(74,28,9),(106,-65,38),(152,-136,46),(180,-210,35)]):
            point=(ORIGIN+[side*x,y,z])/1000
            name='cabello-largo-'+('L' if side>0 else 'R')+'-junta-'+str(k)
            nodes[parent].setdefault('children',[]).append(len(nodes))
            skin['joints'].append(len(nodes))
            parent=len(nodes)
            nodes.append(dict(name=name,translation=(point-previous).tolist()))
            if k == 3:
                nodes[-1]['extras'] = {'aethryxPhysicsEndpoint': True}
            bind=np.eye(4)
            bind[3,:3]=-point
            inv=np.vstack([inv,bind.ravel()])
            previous=point
    skin['inverseBindMatrices']=g.accessor(inv,'MAT4')


def fit_hands(g, part, pc):
    from aethryx_rebirth import ORIGIN
    d=g.document
    skin=d['skins'][0]
    inv=g.packed(skin['inverseBindMatrices'])
    for side,hand,base in [(1,8,14),(-1,32,38)]:
        origin=np.array([-17+side*382,100,59])
        down=np.array([side*.72,-.68,.14])
        down/=np.linalg.norm(down)
        across=np.array([side*.43,.59,.68])
        across-=np.dot(across,down)*down
        across/=np.linalg.norm(across)
        normal=np.cross(down,across)*side
        def point(length,width,lift=0):
            return origin+length*down+width*across+lift*normal
        def move(index,parent,p):
            d['nodes'][skin['joints'][index]]['translation']=(p/1000+inv[parent,12:15]).tolist()
            inv[index,12:15]=-p/1000
        move(hand,hand-1,origin)
        # Anatomical proxy fitted to cuff and existing armature, not observed finger geometry.
        a=np.linspace(0,2*np.pi,16,endpoint=False)
        rings=[]
        for length,width,depth in [(-14,19,13),(0,16,12),(12,21,11),(27,21,9),(35,17,6),(38,1,1)]:
            rings.append([point(length,width*np.cos(t),depth*np.sin(t))-ORIGIN for t in a])
        part.rings("skin",np.array(rings),reverse=side<0,bone=hand)
        for along,key in [(-9,'pink'),(-2,'metal')]:
            circle=np.array([point(along,19*np.cos(t),14*np.sin(t)) for t in np.linspace(0,2*np.pi,17)])
            part.strand(key,circle-ORIGIN,[2.5,2.5],steps=16,sides=5,bone=hand)
        for finger,(start,offset,spread,length) in enumerate([(8,14,18,25),(30,14,5,36),
                (32,4.6,1,40),(31,-5,-3,36),(27,-14,-8,29)]):
            bone=base+finger*3
            def path(t):
                return point(start+t*length,offset+spread*t,(-8 if finger==0 else -3)*t*t)
            for k,t in enumerate([0,.43,.75]):
                move(bone+k,hand if k==0 else bone+k-1,path(t))
            ts=np.array([-.12,0,.26,.43,.59,.75,.95,1.03,1.08])
            radii=np.array([4,5.1,4.9,4.7,4.1,4,3.45,2.7,.3])*(.8 if finger==4 else 1)
            sides=7 if pc else 12
            theta=np.arange(sides)*2*np.pi/sides
            ring=np.stack([np.array([path(t)+r*(np.cos(a)*across+np.sin(a)*normal)
                          for a in theta])-ORIGIN for t,r in zip(ts,radii)])
            joint=np.zeros((len(ts)*sides,4),np.uint16)
            weight=np.zeros_like(joint,dtype=float)
            alpha=np.repeat(np.interp(ts,[-.12,.08,.34,.52,.68,.82],[-1,0,0,1,1,2]),sides)
            lo=np.minimum(np.floor(alpha),1).astype(int)
            joint[:,0]=np.where(lo<0,hand,bone+lo)
            joint[:,1]=bone+lo+1
            weight[:,1]=alpha-lo
            weight[:,0]=1-weight[:,1]
            part.rings('skin',ring,reverse=side<0,bone=(joint,weight))
            part.orb('pink',path(.94)+normal*3.1-ORIGIN,(2.3,2.7,1.5),8,bone=bone+2)
    skin['inverseBindMatrices']=g.accessor(inv,'MAT4')


def ornaments(part):
    from aethryx_rebirth import ORIGIN
    # Neck volume, dark choker, dangling crystals and braided catcher's web.
    a=np.linspace(0,2*np.pi,32,endpoint=False)
    for key,rows in [('skin',[(307,47),(320,39),(345,33),(361,36)]),
                     ('velvet',[(313,49),(325,45)]),('rose',[(313,50),(316,50)])]:
        rings=np.array([[[-5+r*np.sin(t),h,(44 if key=="skin" else 55)+r*np.cos(t)] for t in a] for h,r in rows])
        part.rings(key,rings-ORIGIN,bone=3)
    part.orb("pink",np.array([-8,318,104])-ORIGIN,(5,7,3),8,bone=3)
    for k in range(7):
        a1,a2=np.array([k,k+3])*np.pi*2/7
        part.strand('metal',[(-80+14*np.cos(t),15+14*np.sin(t),73) for t in (a1,a2)],
                    [.7,.7],steps=3,sides=4)
    for k in [-1,0,1]:
        point=np.array([-9+14*k,193+7*abs(k),153])
        part.strand('gold',[np.array([-9,223,158])-ORIGIN,point-ORIGIN],[1.7,.85],
                    steps=6,sides=6,bone=2)
        part.orb('ice' if k>0 else 'pink',point-[0,7,0]-ORIGIN,(4,10,4),8,bone=2)


def regalia(part,pc):
    from aethryx_rebirth import ORIGIN
    # Free-standing garment trim in the existing skin. Avoid changing pelvic weights.
    n=88 if pc else 132
    phi=np.arange(n)*2*np.pi/n
    def row(y,rx,rz,pleat):
        fold=pleat*(.5+.5*np.cos(22*phi))
        return np.stack((-16+(rx+fold)*np.sin(phi),y+fold*.24,
                         9+(rz+fold)*np.cos(phi)),1)-ORIGIN
    for key,rows in [('wine',[(-46,222,209,12),(-34,222,209,10)]),
                     ('pink',[(-39,223,210,12),(-32,222,211,11)]),
                     ('velvet',[(-33,222,211,12),(8,205,194,9),(64,170,170,5),(102,144,158,1)]),
                     ('rose',[(84,160,163,3),(89,159,163,3)]),
                     ('lash',[(89,158,164,2),(111,144,158,1)])]:
        part.rings(key,np.array([row(*r) for r in rows]),bone=0)
    for k in range(-4,5):
        points=np.array([row(*r)[(k*n//22)%n] for r in [(-30,222,212,11),(7,205,194,10),
                                                             (65,173,174,7),(88,164,167,4)]])
        part.strand('wine',points,[1.9,1.1,.35],steps=7,sides=4,bone=0)
    # Front belt, buckle, heart and chains. Coordinates anchored to the skirt.
    def trim(key,points,width,bone=0):
        part.strand(key,np.array(points)-ORIGIN,[width,width],steps=10,sides=5,bone=bone)
    trim('gold',[(-39,112,177),(-3,111,179),(-3,88,179),(-39,89,177),(-39,112,177)],2.5)
    for side in (-1,1):
        trim('metal',[(-15,85,177),(side*66-15,48,184),(side*139-15,73,119)],1.9)
        trim('pink',[(-15,53,201),(side*15-15,77,193),(side*8-15,82,193),(-15,75,194)],2.6)
        for k in range(5):
            t=.12+k*.18
            part.orb('gold',np.array([-15+side*t*140,84-32*np.sin(t*np.pi),187-53*t*t])-ORIGIN,
                     (3,3,3),8,bone=0)
        # Contrasting welt echoing the silhouette of the top.
        trim('pink',[(-15,222,159),(-15+side*36,245,158),(-15+side*73,267,153),
                     (-15+side*101,264,144)],1.6,2)
    for k in range(3):
        trim('metal',[(-16,157-k*5,156),(-11,146-k*5,158),(-5,157-k*5,156)],1,1)


def tailored_sleeves(part, pc):
    from aethryx_rebirth import ORIGIN
    count=16 if pc else 32
    theta=np.arange(count)*np.pi*2/count
    for side,upper in ((1,6),(-1,30)):
        def tube(key,rows,zone=''):
            rings=[]
            for x,r in rows:
                y=384-.747*x
                z=np.interp(x,[90,160,280,380],[19,14,26,59])
                rr=r*(1+.045*np.cos(6*theta+.03*x))
                rings.append(np.stack([-17+side*(x+.59*rr*np.cos(theta)),
                    y+.8*rr*np.cos(theta),z+rr*np.sin(theta)],1)-ORIGIN)
            rads=np.repeat([r[0] for r in rows],count)
            blend=np.interp(rads,[93,145,260,313,345,382],[-1,0,0,1,1,2])
            lo=np.minimum(np.floor(blend).astype(int),1)
            joints=np.zeros((len(lo),4),np.uint16)
            weights=np.zeros((len(lo),4))
            joints[:,0],joints[:,1]=upper+lo,upper+lo+1
            weights[:,0],weights[:,1]=1-(blend-lo),blend-lo
            part.rings(key,np.array(rings),reverse=side<0,bone=(joints,weights),zone=zone)
        tube('skin',[(92,8),(119,38),(147,43),(187,32),(215,26)])
        tube('lash',[(158,43),(168,43)])
        tube('metal',[(160,44),(163,44)])
        tube('wine',[(181,34),(193,53),(208,58),(227,48)])
        tube('pink',[(192,55),(202,59)])
        tube('velvet',[(203,55),(233,53),(254,42),(279,48),(301,42),(326,41),(350,38),(364,24),(379,21)],
             zone='sleeve')
        tube('wine',[(338,43),(354,46),(366,32),(371,26)])
        tube('rose',[(355,46),(362,38)])
        tube('metal',[(371,25),(374,23)])
        leg=upper+3
        a=np.arange(20)*np.pi/10
        for y,r,z,bone,key in [(-95,45,48,leg,'lash'),(-105,45,48,leg,'metal'),
                               (-346,46,24,leg+1,'wine'),(-358,46,24,leg+1,'pink')]:
            rings=[np.stack([-17+side*67+r*np.sin(a),np.full_like(a,y+dy),z+r*np.cos(a)],1)-ORIGIN
                   for dy in (0,4 if key=='metal' else 9)]
            part.rings(key,np.array(rings),bone=bone)
        for i in range(4):
            for sign in (-1,1):
                pts=[]
                for t in (0,1):
                    y=-358-16*(i+t)
                    x=-17+side*(68-3.2*(i+t))+sign*(1-2*t)*18
                    pts.append([x,y,np.interp(y,[-430,-400,-380,-355],[98,70,75,80])])
                part.strand('pink',np.array(pts)-ORIGIN,[2,2],steps=3,sides=4,bone=leg+1)


def portrait(g,pc,reference,folder):
    from aethryx_rebirth import face,Part,loop
    head=face()
    if pc:
        key,verts,_,bone,zone,u=head.blocks.pop(0)
        head.rings(key,verts.reshape(60,64,3)[::2,::2],zone=zone)
    # Refine the skin palette with a smooth cheek tint and edge falloff.
    for idx,(key,pts,tri,bone,zone,u) in enumerate(head.blocks):
        if zone=='skin':
            x,y,z=pts.T
            blush=np.exp(-((abs(x)-41)/19)**2-((y+16)/13)**2)
            u=np.clip(.92-.54*blush-.28*(abs(x)/73)**2,0,1)
            head.blocks[idx]=(key,pts,tri,bone,zone,u)
    head.finish(g,True)
    # Preserve a visible lash contour instead of collapsing the lid to zero area.
    zone=np.concatenate([np.repeat(b[4],len(b[1])) for b in head.blocks])
    vertices=np.vstack([b[1] for b in head.blocks])
    mesh=g.document['meshes'][-1]
    for name,shape in zip(mesh['extras']['targetNames'],mesh['primitives'][0]['targets']):
        if name.startswith('Blink'):
            delta=g.packed(shape['POSITION'])
            mask=(zone=='upper') & (abs(delta[:,1])>1e-7)
            u=np.clip((abs(vertices[:,0])-29)/20,-1,1)
            height=1.5+3*u+10*(1-u*u)
            delta[mask,1]+=(vertices[mask,1]-height[mask])*.00062
            shape['POSITION']=g.accessor(delta,'VEC3',bounds=True)
    hair=Part('Niki-Crown')
    n=8 if pc else 16
    steps=18 if pc else 32
    def lock(key,points,width,**kw):
        hair.strand(key,points,width,steps=steps,sides=6 if pc else 9,transport=True,**kw)
    # Cap wrapping around the crown and nape with an open face.
    a,t=np.meshgrid(loop(36 if pc else 64),np.linspace(0,1,12 if pc else 22))
    theta=.012+t*(1.22+1.65*(1-np.maximum(0,np.cos(a))**2))
    hair.rings('honey',np.stack((85*np.sin(a)*np.sin(theta),
                105*np.cos(theta),94*np.cos(a)*np.sin(theta)-5),-1),reverse=True)
    for side in (-1,1):
        def mirror(points):
            return np.array(points)*[side,1,1]
        for k in range(4):
            lock('light' if k%2 else 'honey',mirror([(3,98-k*3,27),(15+k*6,81,62),
                (31+k*9,58,78-k*6),(46+k*10,26,67-k*6),(48+k*15,4-k*10,60-k*8)]),
                [5,14,13,9,.25],depth=.44)
        for k in range(3):
            lock('sunset' if side<0 else 'sky',mirror([(63,52,19),(81+k*6,5,35),
                (77+k*17,-52,44),(112+16*k,-94,90),(145+15*k,-172,92),
                (160+k*23,-225-k*25,101),(141+k*26,-274-k*21,80)]),
                [7,16,14,12,10,5,.25],depth=.66,chain=53 if side<0 else 57)
        for k in range(4):
            lock('sunset' if side<0 else 'sky',mirror([(10+15*k,53,-49),
                (37+15*k,-13,-83),(45+23*k,-87,-91),(74+30*k,-180,-129),
                (58+43*k,-269,-145),(118+35*k,-392,-215),(44+36*k,-502+19*k,-211)]),
                [9,31,35,38,29,24,.3],depth=.62)
        for k in range(3):
            lock('light' if k==1 else 'honey',mirror([(65,30,30),(82+7*k,-38,65),
                (90+10*k,-72,96),(133+8*k,-122,99),(160+13*k,-181,117)]),
                [3,7,8,5,.15],depth=.6)
        for k in range(3):
            t=np.linspace(0,1,31)
            phase=t*11*np.pi+k*2*np.pi/3
            pts=np.stack([side*(71+65*t+4*np.sin(phase)),22-t*182,58+19*t+4*np.cos(phase)],1)
            hair.strand(('light','sunset','sky')[k],pts,[2.4,3.2,.6],steps=35,sides=5)
    lock('light',[(8,98,38),(-9,74,79),(-17,49,89),(-29,31,87),(-37,19,84)],[4,17,14,8,.3],depth=.48)
    lock('honey',[(9,103,27),(15,74,79),(9,45,89),(0,19,87),(-7,8,86)],[3,14,12,6,.3],depth=.46)
    for k in range(-4,5):
        x=k*18
        y=99-x*x*.007
        z=48-x*x*.003
        lock('gold',[(x-10,y-6,z+6),(x,y+10,z+6),(x+10,y-9,z+6)],[1,1.8,1])
        hair.orb('pink' if k%2 else 'ice',(x,y+10,z+12),(4,10,4),8)
    for radius in [14,19]:
        t=np.linspace(0,np.pi*2,21)
        lock('gold',np.stack([-80+radius*np.sin(t),15+radius*np.cos(t),np.full_like(t,71)],1),[1.1]*2)
    for k in range(3):
        x=-89+9*k
        lock('gold',[(x,0,71),(x,-22,73),(x,-34,76)],[.82]*2)
        hair.orb(['pink','gold','ice'][k],(x,-42-5*k,76),(4,13,3),n=8)
    tailored_sleeves(hair,pc)
    fit_hands(g,hair,pc)
    ornaments(hair)
    regalia(hair,pc)
    for k in (-2,-1,0,1,2):
        lock('honey' if k==0 else 'sky' if k>0 else 'sunset',
             [(k*16,71,-57),(k*21,31,-85),(k*28,-75,-127),
              (k*37+12,-190,-159),(k*40-12,-270,-194),
              (k*47+27,-353,-242),(k*55-12,-454-17*(k%2),-251)],
             [7,28,28,30,27,17,.15],depth=.72)
    hair.finish(g)
    # Vary the strip samples around the strand rather than shading the entire
    # rear curtain uniformly. Keep the gradient direction along each lock.
    prim=g.document['meshes'][-1]['primitives'][0]
    attrs=prim['attributes']
    uv=g.packed(attrs['TEXCOORD_0'])
    normal=g.packed(attrs['NORMAL'])
    palette=list(dict.fromkeys(b[0] for b in hair.blocks))
    idx=g.document['images'][-1]
    buf=g.document['bufferViews'][idx['bufferView']]
    b=buf['byteOffset']
    canvas=np.array(Image.open(BytesIO(g.binary[b:b+buf['byteLength']])))
    for i,name in enumerate(palette):
        rows=canvas[i*64:(i+1)*64]
        if name in ('light','honey','sunset','sky','velvet','skin','gold'):
            mask=abs(uv[:,1]-(i+.5)/len(palette))<.1/len(palette)
            slope=normal[mask,0]
            uv[mask,1]+=.39*slope/len(palette)
            v=np.linspace(-1,1,64)[:,None]
            u=np.linspace(0,1,256)[None,:]
            bright=.95-.26*v*v+.12*np.exp(-((v+.21)*9)**2)
            if name in ('light','honey','sunset','sky'):
                bright=bright+.045*np.cos(48*v+5*u)+.09*np.exp(-((u-.35+.08*v)*18)**2)
            if name=='skin':
                bright=.98-.10*v*v
            rows[:]=np.clip(rows*bright[:,:,None],0,255)
    # Reproject the Hamsa to the replacement sleeve using its cylindrical
    # coordinates. The other sleeve uses the chest tree as in the portrait.
    import cv2
    portrait_image=Image.open(reference).convert('RGB')
    first=0
    for key,positions,_,_,zone,_ in hair.blocks:
        end=first+len(positions)
        if zone=='sleeve':
            right=positions[:,0].mean()>0
            crop=(389,166,428,223) if right else (178,250,230,308)
            box=tuple(round(k*portrait_image.width/600) for k in crop)
            patch=np.array(portrait_image.crop(box).resize((96,128),Image.Resampling.LANCZOS))
            lum=patch.astype('float32').mean(2)
            alpha=np.clip((lum-cv2.GaussianBlur(lum,(0,0),6)-3)/48,0,1)
            detail=alpha[:,:,None]*np.array([230,167,120])
            stripe=np.full((160,256,3),[33,15,40],dtype='uint8')
            stripe[16:144,80:176]=np.clip(stripe[16:144,80:176]+detail,0,255)
            Image.fromarray((alpha*255).astype('uint8')).save(folder/('Cuff-Hamsa.png' if right else 'Cuff-Tree.png'))
            uv[:,1]*=len(canvas)/(len(canvas)+len(stripe))
            count=len(positions)//9
            around=np.tile(np.arange(count)*np.pi*2/count,9)
            uv[first:end,0]=.5+(.35 if right else -.35)*np.cos(around)
            along=np.repeat([203,233,254,279,301,326,350,364,379],count)
            offset=np.clip(80+(along-280)*1.43,3,156)
            offset[np.sin(around)<0]=156
            uv[first:end,1]=(len(canvas)+offset)/(len(canvas)+len(stripe))
            canvas=np.concatenate((canvas,stripe))
        first=end
    attrs['TEXCOORD_0']=g.accessor(uv,'VEC2')
    stream=BytesIO()
    Image.fromarray(canvas).save(stream,format='PNG')
    g.binary.extend(bytes(-len(g.binary)%4))
    g.document['bufferViews'].append(dict(buffer=0,byteOffset=len(g.binary),byteLength=stream.tell()))
    idx['bufferView']=len(g.document['bufferViews'])-1
    g.binary.extend(stream.getvalue())


def reduce_pc(attrs, faces, budget):
    """Decimate body only. Transfer four skin slots at retained rest vertices."""
    import pymeshlab
    from scipy.spatial import cKDTree
    from tempfile import TemporaryDirectory
    from scripts.retopology_atlas import topology
    xyz, rev=np.unique(attrs['POSITION'],axis=0,return_inverse=True)
    indexed=rev.ravel()[faces]
    before=topology(xyz,indexed)
    with TemporaryDirectory() as temp:
        root=Path(temp)
        Image.new('RGB',(2,2),'white').save(root/'atlas.png')
        (root/'skin.mtl').write_text('newmtl skin\nmap_Kd atlas.png\n')
        with (root/'skin.obj').open('w') as stream:
            stream.write('mtllib skin.mtl\n')
            np.savetxt(stream,xyz,fmt='v %.10g %.10g %.10g')
            np.savetxt(stream,attrs['TEXCOORD_0'],fmt='vt %.10g %.10g')
            stream.write('usemtl skin\n')
            np.savetxt(stream,np.stack([indexed,faces],axis=2).reshape(-1,6)+1,fmt='f %d/%d %d/%d %d/%d')
        ms=pymeshlab.MeshSet()
        ms.load_new_mesh(str(root/'skin.obj'))
        ms.meshing_decimation_quadric_edge_collapse_with_texture(targetfacenum=budget,
            preservenormal=True,preserveboundary=True,optimalplacement=False)
        m=ms.current_mesh()
        pts,tri,wedges=m.vertex_matrix(),m.face_matrix(),m.wedge_tex_coord_matrix()
    after=topology(pts,tri)
    coverage=cKDTree(pts).query(xyz)[0]
    if before!=after or coverage.max()>.025:
        raise ValueError((before,after,float(coverage.max())))
    pairs,inv=np.unique(np.column_stack([tri.ravel(),wedges]),axis=0,return_inverse=True)
    points=pts[pairs[:,0].astype(int)]
    dist,nearest=cKDTree(attrs['POSITION']).query(points)
    if dist.max()>1e-6:
        raise ValueError("La reducción movió los anclajes")
    values={k:v[nearest] for k,v in attrs.items()}
    values['TEXCOORD_0']=pairs[:,1:]
    return values,inv.reshape(-1,3),dict(topology=after,coverage_max=float(coverage.max()))


def build(source, reference, target, profile, size=2048):
    from aethryx_adaptive import build_adaptive_plan
    import psutil
    plan=build_adaptive_plan(engine_id='blender')
    start=time.monotonic()
    if psutil.virtual_memory().available<8*2**30:
        raise MemoryError("Se requieren 8 GiB libres")
    raw=Path(source).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=SOURCES[profile] or hashlib.sha256(Path(reference).read_bytes()).hexdigest()!=REFERENCE:
        raise ValueError("Fuente no registrada para este ajuste de Niki")
    target=Path(target)
    maps=target/'Textures'
    maps.mkdir(parents=True)
    g=audit(raw)
    d=g.document
    nodes=d['nodes']
    owners=[n for n in nodes if 'skin' in n]
    if len(owners)>1:
        _batch_skin_nodes(g,owners[::-1])
        _coalesce_material_slots(g,nodes)
        body=owners[-1]
        d['meshes']=[d['meshes'][body['mesh']]]
        body['mesh']=0
    p,=d['meshes'][0]['primitives']
    a=p['attributes']
    v=g.packed(a['POSITION'])*1000
    f=g.packed(p['indices']).reshape(-1,3)
    uv=g.packed(a['TEXCOORD_0'])
    # Multiview synthesis interchanged the stockings. Reflect only the neural
    # body in its sagittal plane and swap paired skin slots, not the fitted face.
    v[:,0]=-17.3347-v[:,0]
    f=f[:,::-1].copy()
    joints=g.packed(a['JOINTS_0'])
    swap=np.r_[0:5,29:53,5:29]
    j,w,stats=arm_guard(v,swap[joints],g.packed(a['WEIGHTS_0']))
    # Preserve the nape and native core. Isolate fused arm panels on the copy.
    x,y,z=v[f].mean(1).T
    keep=(y<331)|((z < -42)&(y<384))|((abs(x+5)>115)&(y<344))
    keep &= ~((abs(x+17)>375)&(y>15)&(y<160)&(z>-8))
    keep &= ~((y>315)&(abs(x+5)>96)&(z>-22))
    radius=abs(x+17)
    # Separate the old fused arm/cape outside the shoulder attachment.
    keep &= ~((radius>129)&(y>116))
    keep &= ~((radius>155)&(y>28)&(y<=116))
    keep &= ~((radius>188)&(y>-15)&(y<=28))
    keep &= ~((radius>207)&(y<=-15))
    keep &= ~((radius>151)&(y>440-.73*radius)&(y>168))
    keep &= ~((radius>190)&(y>130)&(y<310)&(z<0)&(y>406-.73*radius))
    keep &= ~((radius>115)&(y>320))
    keep &= ~((radius<42)&(y<-42)&(y>-180)&(z<0))
    keep &= ~((radius<25)&(y<-50)&(y>-157))
    keep &= ~((y<-52)&(y>-164)&(z>116)&(radius<79))
    keep &= ~((y>135)&(y>422-.70*radius)&(radius>190)&(radius<320)&(z<30))
    keep &= ~((radius>160)&(y>451-.81*radius)&(y>160))
    keep &= ~((radius>210)&(y<-28)&(z<0))
    # Keep the remaining curtain on spine/chest, not arms.
    arm_slots=((j>=5)&(j<=8))|((j>=29)&(j<=32))
    rows=np.any(arm_slots&(w>0),axis=1)
    j[rows]=0
    j[rows,0]=np.where(v[rows,1]>169,2,1)
    w[rows]=[1,0,0,0]
    ids,inv=np.unique(f[keep].ravel(),return_inverse=True)
    f=inv.reshape(-1,3)
    attrs={k:g.packed(i)[ids] for k,i in a.items()}
    attrs['POSITION']=v[ids]/1000
    attrs['NORMAL'][:,0]*=-1
    attrs.update(JOINTS_0=j[ids],WEIGHTS_0=w[ids])
    # Collapse the unstructured rear flaps inward, away from the elbows.
    xyz=attrs['POSITION']
    # Tuck the upper rim of the scanned torso behind the fitted neck. Preserve
    # the shoulder silhouette and the rear hair outside the collar footprint.
    neck_offset = xyz[:, [0, 2]] - [-.005, .044]
    neck_radius = np.linalg.norm(neck_offset, axis=1)
    upper_rim = np.clip((xyz[:, 1] - .302) / .018, 0, 1)
    inside_collar = np.clip((.099 - neck_radius) / .030, 0, 1)
    excess = np.maximum(0, neck_radius - .031)
    tuck = upper_rim * inside_collar * excess / np.maximum(neck_radius, .001)
    xyz[:, [0, 2]] -= neck_offset * tuck[:, None]
    xloc=xyz[:,0]+.017
    yloc=xyz[:,1]
    pulled=np.clip((yloc-.195)/.073,0,1)
    xyz[:,0]-=np.sign(xloc)*np.maximum(abs(xloc)-.084,0)*pulled*.62
    offset=xyz[:,0]+.0173347
    falloff=np.clip((abs(offset)-.143)/.095,0,1)*np.clip((-.014-xyz[:,2])/.05,0,1)
    falloff*=np.clip((.25-xyz[:,1])/.08,0,1)
    xyz[:,0]-=offset*falloff*.31
    xyz[:,0]-=np.sign(offset)*np.clip((abs(offset)-.182),0,.18)*falloff*.3
    # Fit the old skirt beneath the added pleats; leave dangling trim below the hem.
    radial=np.hypot(xyz[:,0]+.016,xyz[:,2]-.009)
    limit=np.interp(xyz[:,1],[-.033,.008,.064,.102],[.201,.181,.155,.138])
    cover=np.clip((xyz[:,1]+.05)/.017,0,1)*np.clip((.133-xyz[:,1])/.031,0,1)
    cover*=np.clip((.305-radial)/.06,0,1)
    factor=1-cover*np.maximum(0,1-limit/np.maximum(radial,.001))
    xyz[:,0]=(xyz[:,0]+.016)*factor-.016
    xyz[:,2]=(xyz[:,2]-.009)*factor+.009
    stats.update(atlas(g,v[ids],uv[ids],f,reference,maps,size))
    stats['arm_on_retained_hair']=int(((attrs['WEIGHTS_0']*np.isin(attrs['JOINTS_0'],[5,6,7,8,29,30,31,32])).sum(1)[regions(v[ids])[1]]>.1).sum())
    if profile=='PC' and len(f)>44500:
        attrs,f,quality=reduce_pc(attrs,f,44500)
        stats.update(quality)
    # Rebuild smooth normals at welded rest positions, keeping UV seams separate.
    import trimesh
    positions,lookup=np.unique(attrs['POSITION'],axis=0,return_inverse=True)
    surface=trimesh.Trimesh(positions,lookup.ravel()[f],process=False)
    normals=surface.vertex_normals[lookup.ravel()]
    supported=np.linalg.norm(normals,axis=1)>.99
    attrs['NORMAL'][supported]=normals[supported]
    for k,values in attrs.items():
        acc=d['accessors'][a[k]]
        a[k]=g.accessor(values,acc['type'],acc['componentType'],bounds=k=='POSITION')
    p['indices']=g.accessor(f.ravel(),'SCALAR',5125,bounds=True)
    joint_chains(g)
    portrait(g,profile=='PC',reference,maps)
    for mesh in d['meshes'][1:]:
        prim=mesh['primitives'][0]
        index=prim['attributes']['NORMAL']
        normals=g.packed(index)
        bad=np.linalg.norm(normals,axis=1)<.5
        if bad.any():
            normals[bad]=[0,0,1]
            prim['attributes']['NORMAL']=g.accessor(normals,'VEC3')
    # Apply a local gradient to the Rebirth skin strip without modifying its source palette.
    image=d['images'][d['textures'][d['materials'][1]['pbrMetallicRoughness']['baseColorTexture']['index']]['source']]
    buf=d['bufferViews'][image['bufferView']]
    raw=g.binary[buf['byteOffset']:buf['byteOffset']+buf['byteLength']]
    strip=np.array(Image.open(BytesIO(raw)))
    skin_rows=(strip==[255,224,206]).all(2).all(1)
    strip[skin_rows]=np.linspace([244,155,154],[255,229,214],strip.shape[1]).astype(np.uint8)
    out=BytesIO()
    Image.fromarray(strip).save(out,format='PNG')
    g.binary.extend(bytes(-len(g.binary)%4))
    d['bufferViews'].append(dict(buffer=0,byteOffset=len(g.binary),byteLength=out.tell()))
    image['bufferView']=len(d['bufferViews'])-1
    g.binary.extend(out.getvalue())
    for n,image in enumerate(d['images'][1:],1):
        buf=d['bufferViews'][image['bufferView']]
        b=buf['byteOffset']
        if n>1:
            (maps/f'Layer-{n}.png').write_bytes(g.binary[b:b+buf['byteLength']])
    if profile=='PC':
        # Two renderer slots for SDK PC. Keep facial shape names across both primitives.
        _batch_skin_nodes(g,nodes[-2:])
        d['meshes']=[d['meshes'][0],d['meshes'][-1]]
        nodes[-2]['mesh']=1
    result=g.encode()
    audit(result)
    (target/'Niki_Final.glb').write_bytes(result)
    stats.update(profile=profile,source=SOURCES[profile],reference=REFERENCE,sha256=hashlib.sha256(result).hexdigest(),
        triangles=[int(g.packed(prim['indices']).size//3) for m in d['meshes'] for prim in m['primitives']],
        bones=len(d['skins'][0]['joints']),morphs=d['meshes'][1]['extras']['targetNames'],
        seconds=time.monotonic()-start,plan=plan.reason,ram_free_gib=psutil.virtual_memory().available/2**30)
    (target/'build.json').write_text(json.dumps(stats,indent=2),encoding='utf8')
    return stats


def studio_export(data, folder, cancelled, progress):
    """Run from the component queue. A retry always uses a fresh output directory."""
    import subprocess
    from aethryx_blender import find_blender, export_with_blender
    from aethryx_genesis import inference_slot
    from aethryx_runtime import find_script
    from studio_project import validate_glb
    blender=find_blender(data.get('executable'))
    if not blender:
        raise FileNotFoundError("Falta Blender")
    with inference_slot():
        if cancelled.is_set():
            return None
        progress("Niki · verificando referencia y preparando componentes")
        build(data['source'],data['reference'],folder,data['profile'])
        glb=folder/'Niki_Final.glb'
        validate_glb(glb)
        for name in ('Niki_Master.blend','Niki_Final.fbx'):
            if cancelled.is_set():
                return None
            report=export_with_blender(blender,glb,folder/name,cancelled,progress=progress)
            if not report:
                return None
            if any(m['invalid_weight_totals'] for m in report['geometry']):
                raise ValueError("Blender detectó pesos inválidos. Revisa el informe de la copia.")
        progress("Niki · horneando normales y oclusión en CPU")
        args=[str(blender),'--background','--factory-startup','--disable-autoexec',
              str(folder/'Niki_Master.blend'),'--python-exit-code','1','--python',
              str(find_script('scripts/blender_forge_maps.py')),'--',str(folder/'Textures/Bake2048'),'2048']
        with (folder/'bake.log').open('x') as log, subprocess.Popen(args,stdout=log,stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)) as process:
            deadline=time.monotonic()+360
            while process.poll() is None:
                if cancelled.wait(.15) or time.monotonic()>deadline:
                    if process.poll() is None:
                        process.kill()
                    if cancelled.is_set():
                        return None
                    raise TimeoutError("Tiempo agotado en Blender")
            if process.returncode:
                raise ValueError("Falló el horneado. Consulta bake.log.")
        return glb
