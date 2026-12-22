"""Blender -b master0141.blend -P divine015.py -- output_directory"""
import json
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from artistic_controls import positions, add_target, control, preset, apply_preset, drive

start = time.monotonic()
out = Path(sys.argv[-1]).resolve()
out.mkdir(exist_ok=True)
scene = bpy.context.scene
objects = bpy.data.objects
ctrl = next(o for o in scene.objects if 'Estilo' in o)
channels = list(ctrl.keys())
for key in ['Perfil', 'Ojos', 'Ondas', 'Figura', 'Joyas', 'Esmalte']:
    control(ctrl, key, 1.)
    channels.append(key)
graph = bpy.context.evaluated_depsgraph_get()


def project(o):
    return positions(o)[:, [0, 2, 1]] * [500, -500, 500] + [0, 904, 0]


def key_delta(o, channel, x, y, z):
    delta = np.stack(np.broadcast_arrays(x, z, -y), axis=1) * .002
    add_target(o, '015 ' + channel, positions(o) + delta, ctrl, channel)


def fade(x):
    t = np.clip(x, 0, 1)
    return t*t*(3-2*t)


def mix(a, b, f):
    return a + (np.array(b)-a)*f[:, None]


for o in list(scene.objects):
    if o.type != 'MESH':
        continue
    group = o.users_collection[0].name[:2]
    x, y, z = project(o).T
    a, s = abs(x), np.sign(x)
    def bell(cx, cy, w, h):
        return np.exp(-((a-cx)/w)**2-((y-cy)/h)**2)
    if group in ('01','02','03'):
        # Round the chin, taper the cheeks and bring the nose forward.
        front = fade((-z-6)/22)
        key_delta(o, 'Perfil', -s*front*(2.5*bell(31,105,17,17)+.9*bell(19,115,10,8)),
                  front*(-1.35*bell(0,130,8,9)+.7*bell(13,120,9,9)),
                  front*(-1.8*bell(0,99,3.2,5)+.6*bell(0,107,6,4)))
    if group == '02':
        t = (a-21)/14
        dy = -.85*t + .42
        if o.name.startswith('Brow'):
            dy = -1.4 + .7*t
        else:
            dy = dy + (y-87)*.095
        key_delta(o, 'Ojos', s*(.65*t-.32), dy, -.52-.66*bell(20,87,7,6))
    if group in ('04','05','08'):
        dx = s*(2.1*bell(71,376,23,56)-1.5*bell(49,277,13,25)
                +1.8*bell(60,441,23,54)-1.5*bell(66,551,13,27)
                +1.6*bell(70,646,16,48)-1.1*bell(66,793,9,20)
                +.08*(a-150)*bell(150,431,24,18)+.045*(a-48)*bell(48,894,29,12))
        dz = (-1.9*bell(32,215,24,26)-1.25*bell(45,553,12,16)
              +.8*bell(0,294,3,4)-.9*bell(31,167,19,3))*fade(-z/18)
        key_delta(o, 'Figura', dx, -.9*bell(68,163,19,15), dz)
    if group in ('06','07'):
        phase = x.mean()*.07+z.mean()*.023
        f = fade((y-114)/146) if group=='07' else np.zeros_like(y)
        key_delta(o, 'Ondas', np.sign(x.mean())*f*(5+6*np.sin(y*.077+phase))
                  -3*bell(9,57,17,18)*(x.mean()<0), 14*f, 6*f)
    attr = o.data.color_attributes.get('Beauty')
    if attr is None:
        continue
    c = np.empty((len(x),4),'f')
    attr.data.foreach_get('color', c.ravel())
    rgb = c[:,:3]
    if group in ('06','07'):
        rgb *= [1.07,.85,.81]
        pink = fade((y-112)/91)
        blue = fade((y-218-24*np.sin(phase))/65)
        if o.name.startswith(('Accent','Flyaway')):
            blue = fade((y-150)/94)
        streak = .83+.17*np.cos(np.arange(len(y))*np.pi/3)
        rgb[:] = mix(rgb, mix(np.array([1.,.013,.24]), [.012,.58,1.], blue)*streak[:,None], pink*.93)
    if o.name.startswith('Head'):
        rgb[:] = mix(rgb,[.95,.104,.19],front*.34*bell(25,96,13,5))
        rgb[:] += (front*(.28*bell(0,99,.68,.94)+.19*bell(21,93,3,.85)))[:,None]
    if o.name in ('Briefs','Bodice'):
        rgb[:] = mix(rgb,[1.,.9,.94],fade((rgb[:,1]-.08)/.46))
    attr.data.foreach_set('color', c.ravel())

details = bpy.data.collections.new('09 | Filigree and enamel')
scene.collection.children.link(details)
gold = bpy.data.materials['Amber gold']


def material(name, color, metal=0.):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    node = m.node_tree.nodes.get('Principled BSDF')
    node.inputs[0].default_value = (*color,1)
    node.inputs['Metallic'].default_value = metal
    node.inputs['Roughness'].default_value = .26
    m.diffuse_color = (*color,1)
    return m


def detail(name, mat, points, radii, channel='Joyas'):
    # Sweep elliptical rings or build a closed ellipsoid in the same local frame.
    if len(points)==3 and np.isscalar(points[0]):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=14)
        o = bpy.context.object
        for v in o.data.vertices:
            p = np.asarray(points)+np.asarray(v.co)*radii
            v.co = (p[0]*.002,p[2]*.002,(904-p[1])*.002)
    else:
        curve = bpy.data.curves.new(name,'CURVE')
        curve.dimensions='3D'
        curve.bevel_depth=radii*.002
        curve.bevel_resolution=3
        curve.use_fill_caps=True
        path=curve.splines.new('BEZIER')
        path.bezier_points.add(len(points)-1)
        for v,(x,y,z) in zip(path.bezier_points,points):
            v.co=(x*.002,z*.002,(904-y)*.002)
            v.handle_left_type=v.handle_right_type='AUTO'
        o=objects.new(name,curve)
        scene.collection.objects.link(o)
        bpy.context.view_layer.objects.active=o
        o.select_set(True)
        bpy.ops.object.convert(target='MESH')
    o.name=name
    for coll in list(o.users_collection):
        coll.objects.unlink(o)
    details.objects.link(o)
    o.data.materials.append(mat)
    for face in o.data.polygons:
        face.use_smooth=True
    o.select_set(False)
    if channel:
        for prop in ('hide_render',):
            drv=drive(o,prop,ctrl,channel).driver
            drv.expression='1.0 - amount'
    return o


bpy.ops.object.select_all(action='DESELECT')
pink=material('Tourmaline',(1,.022,.24),.18)
blue=material('Aquamarine',(.01,.52,1),.18)
ink=material('Kohl',(.025,.003,.013))
for s in (-1,1):
    gem=pink if s<0 else blue
    for j in (-4,0,4):
        detail('Bangle',gold,[(s*(134+j*.2+13*np.cos(t)),363+j-2.6*np.cos(t),
                                -20-j*.17+13*np.sin(t)) for t in np.linspace(0,2*np.pi,25)],1.85)
    detail('Hamsa',gold,[(s*(44+x),117+y,-29) for x,y in
           [(0,-6),(3,-4),(4,-1),(5,2),(3,1),(2.4,6),(1,4),(0,8),
            (-1,4),(-2.4,6),(-3,1),(-5,2),(-4,-1),(-3,-4),(0,-6)]],.52)
    detail('Hamsa stone',gem,(s*44,117,-29),(1.72,1.72,1.1))
    for j in range(3):
        detail('Leaf',gold,(s*(3+2*j),167-j,-37+j*.47),(1,.72,.8))
    for j in range(5):
        mat=blue if j in (0,1,4) else pink
        for name,xx,yy in [('Manicure',[129,140,149,157,166][j],[408,420,431,428,419][j]),
                           ('Pedicure',[30,40,49,58,67][j],892)]:
            body=next(o for o in scene.objects if o.name.startswith('Anatomy'))
            p=project(body.evaluated_get(graph))
            region=p[(abs(p[:,0]-s*xx)<2)&(abs(p[:,1]-yy)<2)]
            if len(region):
                hit=region[region[:,2].argmin()]
                detail(name,mat,hit,(1.88 if name=='Manicure' else 3,2.7,1),'Esmalte')
    lid=objects['Lower lid' if s<0 else 'Lower lid.001']
    for j in range(3):
        p=project(lid)
        hit=p[np.argmin(abs(abs(p[:,0])-26-2*j))]
        lash=detail('Lower lash',ink,[hit,hit+[s*.7,.85,-.35],hit+[s*(1+.23*j),1.25,-.5]],.17,None)
        idx=np.argmin(abs(abs(p[:,0])-26-2*j))
        for k in lid.data.shape_keys.key_blocks[1:]:
            delta=np.array(k.data[idx].co)-np.array(lid.data.vertices[idx].co)
            if 'Eyes' in k.name:
                add_target(lash,k.name,positions(lash)+delta,ctrl,'Mirada',selector='Estilo',variant=lid.data.shape_keys.key_blocks.keys().index(k.name))
            else:
                add_target(lash,k.name,positions(lash)+delta,ctrl,'Ojos')
detail('Oral cavity',material('Wine',(.13,.009,.033)),(0,112.5,-39),(8,4,4),None)
detail('Tongue',material('Coral',(.72,.087,.12)),(0,114,-40),(6,1.6,3),None)
detail('Incisors',material('Ivory',(1,.89,.8)),(0,111.5,-43),(5,1.4,1.1),None)


def choose(style, smile, eyes, light=0.):
    apply_preset(ctrl,dict(version=2,channels=dict(Estilo=style,Sonrisa=smile,Ojos=eyes,Retrato=light)),channels)
    bpy.context.view_layer.update()


def render(label, camera='Portrait', width=800):
    scene.camera=objects[camera]
    scene.render.resolution_x=width
    scene.render.resolution_y=width*5//4
    scene.cycles.samples=16
    scene.render.filepath=str(out/(label+'.png'))
    bpy.ops.render.render(write_still=True)


prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='OPTIX'
prefs.refresh_devices()
for device in prefs.devices:
    device.use=device.type=='OPTIX'
if any(device.use for device in prefs.devices):
    scene.cycles.device='GPU'
# Rebuild dependency relations before evaluating newly attached drivers.
choose(2,.94,1.)
scene.camera=objects['Portrait']
scene.render.filepath='//Portrait.png'
bpy.ops.wm.save_as_mainfile(filepath=str(out/'Niki_Master.blend'))
bpy.ops.wm.open_mainfile(filepath=str(out/'Niki_Master.blend'),use_scripts=False)
scene=bpy.context.scene
objects=bpy.data.objects
ctrl=next(o for o in scene.objects if 'Estilo' in o)
graph=bpy.context.evaluated_depsgraph_get()
body=next(o for o in scene.objects if o.name.startswith('Anatomy'))
assert not objects['Hamsa'].hide_render
assert body.data.shape_keys.key_blocks['015 Figura'].value==1.
for i,smile,eyes in [(2,.94,1.),(1,.48,.5),(3,.81,.85)]:
    choose(i,smile,eyes)
    (out/f'variant{i}.json').write_text(json.dumps(preset(ctrl,channels),indent=2))
    render(f'Face{i}')


choose(2,.94,1.)
scene.camera=objects['Portrait']
(out/'Niki_Artistic_Preset.json').write_text(json.dumps(preset(ctrl,channels),indent=2))
tree=BVHTree.FromObject(body,graph)
stats={'contacts':{},'device':scene.cycles.device,'blender':bpy.app.version_string}
for o in scene.objects:
    if o.name.split('.')[0] in ['Bodice','Briefs','Halter','Fine chain','Medallion','Bangle','Tree','Cheek frame']:
        distances=[(v.co-q).dot(n)*1000 for v in o.evaluated_get(graph).data.vertices
                   for q,n,_,_ in [tree.find_nearest(v.co)]]
        stats['contacts'][o.name]=dict(min_mm=min(distances),inside=sum(d<-.01 for d in distances))
print('CONTACT',stats,flush=True)
assert not any(c['inside'] for c in stats['contacts'].values())
for name,cam in [('Front','Full figure'),('Side','Side'),('Back','Back'),('Angle','Three quarter'),
                 ('Profile','Perfil facial'),('Close','Giro facial')]:
    render(name,cam,960)
choose(2,.94,1.,1.)
render('Studio','Beauty portrait',1080)
choose(2,.94,1.)
# Flatten evaluated meshes only in memory after saving the editable master.
bpy.ops.object.select_all(action='DESELECT')
counts={}
for o in list(scene.objects):
    if o.type!='MESH' or o.hide_render:
        continue
    mesh=bpy.data.meshes.new_from_object(o.evaluated_get(graph),depsgraph=graph)
    assert np.isfinite([v.co[:] for v in mesh.vertices]).all()
    counts[o.name]=len(mesh.vertices)
    clone=bpy.data.objects.new('Export '+o.name,mesh)
    scene.collection.objects.link(clone)
    clone.matrix_world=o.matrix_world.copy()
    clone.select_set(True)
    attr=mesh.color_attributes.get('Beauty')
    old=mesh.materials[0]
    if attr is not None:
        for layer in list(mesh.color_attributes):
            if layer.name!='Beauty':
                mesh.color_attributes.remove(layer)
        mesh.color_attributes.active_color=mesh.color_attributes['Beauty']
        mesh.color_attributes.render_color_index=0
        mat=material('VC '+old.name,(1,1,1))
        mesh.materials.clear()
        mesh.materials.append(mat)
        for face in mesh.polygons:
            face.material_index=0
    else:
        node=next(n for n in old.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        old.diffuse_color=node.inputs[0].default_value
    bpy.context.view_layer.objects.active=clone
bpy.ops.export_scene.fbx(filepath=str(out/'Niki_Final.fbx'),use_selection=True,bake_anim=False,colors_type='LINEAR')
bpy.ops.export_scene.gltf(filepath=str(out/'Niki_Final.glb'),use_selection=True,export_vertex_color='ACTIVE')
stats.update(meshes=len(counts),vertices=sum(counts.values()),seconds=time.monotonic()-start)
(out/'Validation_015.json').write_text(json.dumps(stats,indent=2))

