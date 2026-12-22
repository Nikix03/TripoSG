"""Headless Cycles lab for the unmodified reference master and the derived study."""
import json
import math
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

start = time.monotonic()
out = Path(sys.argv[-2]).resolve()
mode = sys.argv[-1]
scene = bpy.context.scene
objects = bpy.data.objects
ctrl = objects["00 | ANIME HD"]
base = next(o for o in scene.objects if "Estilo" in o)
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "OPTIX"
prefs.refresh_devices()
for dev in prefs.devices:
    dev.use = dev.type == "OPTIX"
scene.cycles.device = "GPU" if any(d.use for d in prefs.devices) else "CPU"
scene.cycles.use_denoising = True
scene.render.use_persistent_data = True
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.film_transparent = False
record = {"device":scene.cycles.device, "renders":{}}
selection = ctrl["Variante"]


def update(**values):
    for key, value in values.items():
        ctrl[key] = value
    ctrl.update_tag()
    base.update_tag()
    bpy.context.view_layer.update()


def camera(name, y, height, yaw, x=0, depth=0, pitch=0):
    cam = objects.get(name)
    if not cam:
        cam = objects["Portrait"].copy()
        cam.data = cam.data.copy()
        cam.name = name
        scene.collection.objects.link(cam)
    target = Vector((x,depth,904-y))*.002
    a,e = map(math.radians,(yaw,pitch))
    cam.location = target+Vector((math.sin(a)*math.cos(e),-math.cos(a)*math.cos(e),math.sin(e)))*5
    cam.rotation_euler = (target-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.ortho_scale = .002*height
    return cam


def draw(label, cam, width=1200, height=1500, samples=20):
    begin = time.monotonic()
    scene.camera = cam
    scene.render.resolution_x,scene.render.resolution_y = width,height
    scene.cycles.samples = samples
    scene.render.filepath = str(out/(label+".png"))
    bpy.ops.render.render(write_still=True)
    record["renders"][label] = dict(width=width,height=height,samples=samples,camera=cam.name,
        seconds=round(time.monotonic()-begin,3),style=ctrl["Variante"],yaw=round(math.degrees(cam.rotation_euler.z),3),
        ortho_m=cam.data.ortho_scale,accent=base["Retrato"])


def comparison(prefix, scale):
    for angle in range(0,181,45):
        cam = camera("Turn %03d"%angle,176,374,angle)
        draw(prefix+str(angle),cam,502*scale,1220*scale,12 if scale==1 else 20)


def wire():
    mat = bpy.data.materials.new("Edge inspection")
    if not mat.use_nodes:
        mat.use_nodes = True
    tree = mat.node_tree
    line = tree.nodes.new("ShaderNodeWireframe")
    line.use_pixel_size = True
    line.inputs[0].default_value = .69
    c = tree.nodes.new("ShaderNodeMixRGB")
    c.inputs[1].default_value = (.34,.51,.59,1)
    c.inputs[2].default_value = (.006,.017,.042,1)
    tree.links.new(line.outputs[0],c.inputs[0])
    tree.links.new(c.outputs[0],tree.nodes["Principled BSDF"].inputs[0])
    scene.view_layers[0].material_override = mat


if mode=="hands":
    for side in (1,-1):
        draw("Hand"+str(side),camera("Hand study",401,116,side*12,x=side*146,depth=-26),720,900,12)
elif mode=="baseline":
    comparison("Base16_",1)
    draw("Base16_Face",objects["Portrait"],960,1200,16)
elif mode in ("test","candidates"):
    for style in (3,1,2):
        update(Variante=style)
        label = "ABC"[style-1]
        if mode=="test":
            draw("Study"+label,objects["Portrait"],640,800,10)
            if style!=3:
                continue
        else:
            draw(label,objects["Portrait"],1280,1600,24)
        for yaw in (45,90):
            cam = camera("Face "+str(yaw),82,179,yaw,depth=-13 if yaw==90 else -8)
            draw(("Test" if mode=="test" else "")+label+str(yaw),cam,720,900,14)
        if mode=="test":
            for yaw in (0,180):
                draw("Shape"+str(yaw),camera("Check",176,374,yaw),502,1220,10)
            update(VistaX=2.,VistaY=.4)
            draw("TryGaze",objects["Eyes"],900,460,12)
            update(Parpadeo=1.,VistaX=1.,VistaY=1.)
            draw("TryBlink",objects["Eyes"],900,460,10)
            update(Parpadeo=0.)
elif mode=="selected":
    comparison("Turn_",2)
    draw("Full",objects["Full figure"],1440,1800)
    draw("Side",objects["Side"],1200,1500)
    draw("Back",objects["Back"],1200,1500)
    draw("Eyes",objects["Eyes"],1920,900,28)
    draw("Hair",objects["Waves"])
    draw("Hands",camera("Hand study",401,116,12,x=146,depth=-26),960,1200)
    draw("Feet",camera("Foot study",856,167,24,depth=-25,pitch=16),1120,1120)
    draw("Profile",camera("Profile HD",86,146,90,depth=-15),1280,1600,26)
    for name,x,y,blink in [("Left",0.,1.32,0.),("Right",2.,.61,0.),("Half",1.,1.,.5),("Closed",1.,1.,1.)]:
        update(VistaX=x,VistaY=y,Parpadeo=blink)
        draw(name,objects["Eyes"],1080,531,16)
        if name=="Right":
            draw("Gaze45",camera("Diagonal",82,164,45,depth=-8),960,1200,18)
            draw("Gaze90",camera("Profile HD",86,146,90,depth=-15),800,1000,18)
    update(VistaX=1.,VistaY=1.,Parpadeo=0.)
    lights = [objects[key].data for key in ("Area","Area.001","Area.002")]
    original = [l.energy for l in lights]
    for key,accent,powers in [("Rim",1.,(1.,.93,1.)),("Shade",0.,(.42,.56,.8)),("Bright",0.,(1.2,1.32,.9))]:
        base["Retrato"] = accent
        update()
        for lamp,power,factor in zip(lights,original,powers):
            lamp.energy = power*factor
        draw(key,objects["Portrait"],960,1200,20)
    for lamp,power in zip(lights,original):
        lamp.energy = power
    base["Retrato"] = 1.
    update(Material=3)
    draw("Presentation",objects["Beauty portrait"],1600,2000,36)
    base["Retrato"] = 0.
    update(Material=2)
    wire()
    draw("Topology",camera("Cage",91,118,23,depth=-30),1600,1600,12)
record["seconds"] = round(time.monotonic()-start,3)
(out/(mode+".json")).write_text(json.dumps(record,indent=2))
