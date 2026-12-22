"""Build 017 on an intact 016 C cage. Run in Blender with -- stage variant."""
import json
import sys
import time
from pathlib import Path

import bpy
import numpy as np

start = time.monotonic()
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here),str(here.parent/"awakening"),str(here.parents[1])]
from anime import mix, ramp, gauss
from artistic_controls import control, positions, add_target, preset
from materials import set_uv
from sculpt import mixed, offset
from identity import outline, EYES, depth_surface, expression, lids, figure_delta
from locks import design, pigment
from model import look_at
from detail import separate_digits, underlayers, piping, earring_details

out = Path(sys.argv[-2]).resolve()
selected = int(sys.argv[-1])
master = out/"Niki_Master_Anime.blend"
assert not master.exists() and selected in (1,2,3)
scene = bpy.context.scene
objects = bpy.data.objects
ctrl = objects["00 | ANIME HD"]
base = next(o for o in scene.objects if "Estilo" in o)
assert ctrl["Variante"]==3 and ctrl["Parpadeo"]==0 and ctrl["Rostro"]==1
config = json.loads((Path(bpy.data.filepath).parent/"Niki_Anime_Preset.json").read_text())
meshes = [o for o in scene.objects if o.type=="MESH"]
assert len(meshes)==162
audit = {o.name:dict(materials=[m.name for m in o.data.materials],
                     count=len(o.data.vertices)) for o in meshes}
points = {o.name:mixed(o) for o in meshes}
head = next(p for n,p in points.items() if n.startswith("Head"))
faces = [outline(head,i) for i in range(3)]
surfaces = [depth_surface(f) for f in faces]
control(ctrl,"Capas",1.,1.,"Flequillo y capas posteriores 017")
control(ctrl,"Figura17",1.,1.,"Ajuste coordinado del cuerpo y del conjunto")
ctrl.id_properties_ui("Variante").update(description="1 Fidelity, 2 Premium, 3 Transcendence")
ctrl.id_properties_ui("VistaX").update(description="Giro horizontal sobre la superficie 3D. Centro 1")
ctrl.id_properties_ui("VistaY").update(description="Giro vertical sobre la superficie 3D. Centro 1")

# Change copies only. Keep 016 images packed as recoverable sources.
for path in (out/"Textures_HD"/"2048").glob("*.png"):
    old = bpy.data.images[path.stem]
    old.name = "016 "+old.name
    old.use_fake_user = True
    new = bpy.data.images.load(str(path))
    new.name = path.stem
    new.colorspace_settings.name = old.colorspace_settings.name
    new.pack()
    for m in bpy.data.materials:
        if m.name.startswith("HD_"):
            for n in m.node_tree.nodes:
                if n.type=="TEX_IMAGE" and n.image==old:
                    n.image=new
for role in ("HD_Rose","HD_Azure"):
    tree = bpy.data.materials[role].node_tree
    uv = next(n for n in tree.nodes if n.type=="TEX_COORD")
    for n in tree.nodes:
        if n.type=="TEX_IMAGE":
            tree.links.new(uv.outputs["UV"],n.inputs["Vector"])
    for n in list(tree.nodes):
        if n.type in ("COMBXYZ","VECT_MATH"):
            if n.type=="COMBXYZ":
                for socket in list(n.inputs)[:2]:
                    socket.driver_remove("default_value")
            tree.nodes.remove(n)
for role,rgb in [("HD_Brow",(.28,.071,.033)),("HD_Ink",(.013,.001,.007)),
                 ("HD_Lowerlid",(.325,.048,.073)),("HD_Fold",(.55,.183,.135))]:
    bpy.data.materials[role].node_tree.nodes["Principled BSDF"].inputs[0].default_value = (*rgb,1.)
for role in ("HD_Peach","HD_Skin"):
    shader = bpy.data.materials[role].node_tree.nodes["Principled BSDF"]
    shader.inputs["Subsurface Scale"].default_value = .0011
silk = bpy.data.materials["HD_Silk"].node_tree.nodes["Principled BSDF"]
for name,factor in [("Specular IOR Level",.49),("Roughness",1.33)]:
    socket = silk.inputs[name]
    curve = next(f for f in silk.id_data.animation_data.drivers if f.data_path==socket.path_from_id("default_value"))
    curve.driver.expression = f"({curve.driver.expression})*{factor}"


def local(delta):
    return delta[:,[0,2,1]]*[.002,.002,-.002]


def set_key(key,coords):
    assert np.isfinite(coords).all()
    key.data.foreach_set("co",np.ascontiguousarray(coords,"f").ravel())


def paint(o,c):
    layer = o.data.color_attributes["HD"]
    layer.data.foreach_set("color",np.ascontiguousarray(np.c_[c,np.ones(len(c))],"f").ravel())


def orbital_motion(o,patch,i,side):
    for axis,dx,dy in (("X",side,0),("Y",0,-1)):
        for sign in (-1,1):
            dest = look_at(patch,dx*sign,dy*sign)
            delta = local((dest-patch).reshape(-1,3))
            name = f"Arc {i+1} {axis} {sign}"
            target = add_target(o,name,positions(o)+delta,ctrl,"Vista"+axis,
                                selector="Variante",variant=i+1)
            driver = next(f.driver for f in o.data.shape_keys.animation_data.drivers
                          if f.data_path==target.path_from_id("value"))
            close = driver.variables.new()
            close.type = "SINGLE_PROP"
            close.name = "blink"
            close.targets[0].id = ctrl
            close.targets[0].data_path = '["Parpadeo"]'
            driver.expression = f"max(0,{sign}*(amount-1))*(choice=={i+1})*(1-blink)"


def facial(o,p,orbital):
    keys = o.data.shape_keys.key_blocks
    prior = np.empty((len(p),3),"f")
    keys["HD Rostro C"].data.foreach_get("co",prior.ravel())
    for i,letter in enumerate("ABC"):
        if orbital:
            dest = lids(o.name,p,i,surfaces[i],False)
            if "HD Parpadeo "+letter in keys:
                closed = lids(o.name,p,i,surfaces[i],True)
                set_key(keys["HD Parpadeo "+letter],positions(o)+local(closed-dest))
            if o.name.startswith("Iris"):
                orbital_motion(o,dest.reshape(105,57,3),i,np.sign(p[:,0].mean()))
        elif o.name.startswith("Head"):
            dest = faces[i]
        elif o.name.startswith("Ear"):
            dest = p
        else:
            dest = expression(o.name,p,i,surfaces[i])
        set_key(keys["HD Rostro "+letter],prior+local(dest-p))
    if o.name.startswith("Iris"):
        t,v = np.indices((105,57)).reshape(2,-1)/np.array([[52.],[56.]])
        t -= 1
        side = np.sign(p[:,0].mean())
        # Static aperture UVs. All gaze displacement is geometric.
        set_uv(o.data,np.c_[.5+side*(t*11.47+.14)/40,.5-((v-.54)*12.2-.98*t)/28])
    if o.name.startswith("Lips"):
        t,v = np.indices((69,39)).reshape(2,-1)/np.array([[34.],[38.]])
        t -= 1
        c = mix([.92,.261,.274],[1.,.457,.363],v)
        c = mix(c,[.044,.001,.002],np.exp(-((v-.417)/.135)**2)*(.97+.03*abs(t)))
        c = mix(c,[1.,.49,.43],.21*gauss(t,v-.47,.56,.079))
        c += (1.1*gauss(t-.04,v-.73,.21,.075))[:,None]
        paint(o,c)


for o in meshes:
    p = points[o.name]
    key = o.name.split(".")[0]
    group = o.users_collection[0].name[:2]
    if group in ("01","02","03") or key=="Lower lash":
        facial(o,p,group=="02" or key=="Lower lash")
    elif group in ("06","07"):
        dest = design(key,p) if key!="Crown" else p
        if key!="Crown":
            offset(o,dest-p,ctrl,"Capas")
        paint(o,pigment(key,dest))
    elif group in ("04","05","08") or key in ("Manicure","Pedicure","Bangle","Leaf"):
        delta = figure_delta(p)
        if key=="Halter":
            delta[:,2] -= .14*gauss(abs(p[:,0])-32,p[:,1]-171,8,10)
        if key in ("Bodice","Briefs"):
            normals = np.empty((len(p),3),"f")
            o.data.vertices.foreach_get("normal",normals.ravel())
            delta -= (.054 if key=="Bodice" else -.025)*normals[:,[0,2,1]]*[1,-1,1]
        offset(o,delta,ctrl,"Figura17")
        if key.startswith("Anatomy"):
            c = np.empty((len(p),4),"f")
            o.data.color_attributes["HD"].data.foreach_get("color",c.ravel())
            x,y,z = p.T
            separate_digits(o)
            shadow = gauss(x,y-147,28,24)*.23+gauss(x,y-296,2.9,3.3)*.29
            paint(o,mix(c[:,:3]*[1.025,.979,.951],[.65,.144,.096],shadow))
ctrl["Variante"] = selected
ctrl.update_tag()
bpy.context.view_layer.update()
underlayers(scene)
piping(scene)
earring_details(scene)
# Keep all five comparison cameras accessible in the saved project.
from math import radians,cos,sin
from mathutils import Vector
for angle in (0,45,90,135,180):
    camera = objects["Portrait"].copy()
    camera.data = camera.data.copy()
    camera.name = "Turn %03d"%angle
    scene.collection.objects.link(camera)
    center = Vector((0,0,1.456))
    camera.location = center+Vector((sin(radians(angle)),-cos(radians(angle)),0))*5
    camera.rotation_euler = (center-camera.location).to_track_quat("-Z","Y").to_euler()
    camera.data.ortho_scale = .748
scene.camera = objects["Full figure"]
scene.render.filepath = "//Review017.png"
scene.cycles.samples = 24
scene.render.resolution_x,scene.render.resolution_y = 1440,1800
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=="VIEW_3D":
            space = area.spaces.active
            space.camera = scene.camera
            space.region_3d.view_perspective="CAMERA"
            space.region_3d.view_camera_zoom=-3
            space.region_3d.view_camera_offset=(0,0)
            space.overlay.show_overlays=False
            space.shading.type="MATERIAL"
bpy.ops.object.select_all(action="DESELECT")
ctrl.select_set(True)
bpy.context.view_layer.objects.active = ctrl
note = bpy.data.texts.new("00 LEER | Identidad 017")
note.write("""Niki · 017
00 | ANIME HD → Propiedades del objeto → Propiedades personalizadas.
Variante 1 Fidelity, 2 Premium, 3 Transcendence. Mantener Rostro en 1.
VistaX y VistaY 0 a 2, centradas en 1. Reflejo y Parpadeo 0 a 1.
Capas y Figura17 modifican el cabello y la silueta. Dejar los ajustes heredados en el preset.
F12 para Cycles. Revisión en reposo, sin rig.""")
config.update(preset(ctrl,list(ctrl.keys())),styles=["Anime Fidelity","Anime Premium","Anime Transcendence"],
              surface_gaze=True,geometry_grid=[105,57],order=17,mesh_count=sum(o.type=="MESH" for o in scene.objects))
(out/"Mesh_Audit.json").write_text(json.dumps(audit,indent=2))
(out/"Niki_Anime_Preset.json").write_text(json.dumps(config,indent=2))
bpy.ops.wm.save_as_mainfile(filepath=str(master))
print("BUILD",time.monotonic()-start)
