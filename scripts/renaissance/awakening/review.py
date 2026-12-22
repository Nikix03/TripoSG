"""Render neutral comparisons and lighting study from an actual reopened HD master."""
from pathlib import Path
import sys
import time
import json

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

out = Path(bpy.data.filepath).parent
objects = bpy.data.objects
scene = bpy.context.scene
studio = objects["00 | ANIME HD"]
base = next(o for o in scene.objects if "Estilo" in o)
mode = sys.argv[-1]
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "OPTIX"
prefs.refresh_devices()
for device in prefs.devices:
    device.use = device.type=="OPTIX"
scene.cycles.device = "GPU" if any(d.use for d in prefs.devices) else "CPU"
scene.render.use_persistent_data = True
metrics = {"device":scene.cycles.device,"renders":{}}


def update(**kwargs):
    for channel,value in kwargs.items():
        studio[channel] = value
    studio.update_tag()
    bpy.context.view_layer.update()


def draw(label, camera="Portrait", width=1280, samples=24, ratio=1.25):
    start = time.monotonic()
    scene.camera = objects[camera]
    scene.render.resolution_x = width
    scene.render.resolution_y = int(width*ratio)
    scene.cycles.samples = samples
    scene.render.filepath = str(out/(label+".png"))
    bpy.ops.render.render(write_still=True)
    metrics["renders"][label] = dict(camera=camera, width=width, height=scene.render.resolution_y,
        samples=samples,seconds=round(time.monotonic()-start,2),variant=studio["Variante"],
        material=studio["Material"],accent=base["Retrato"])


def contacts():
    graph = bpy.context.evaluated_depsgraph_get()
    body = next(o for o in scene.objects if o.name.startswith("Anatomy"))
    tree = BVHTree.FromObject(body,graph)
    result = {}
    for o in scene.objects:
        if o.name.split(".")[0] in ("Bodice","Briefs","Halter","Fine chain","Medallion","Tree",
                                     "Cheek frame","Bangle","Wave 00","Side cascade","Filament HD"):
            points = o.evaluated_get(graph).data.vertices
            d = np.array([(v.co-q).dot(n)*1000 for v in points
                          for q,n,_,_ in [tree.find_nearest(v.co)]])
            result[o.name] = dict(min_mm=round(float(d.min()),4),inside=int((d<-.01).sum()),
                                  sampled=len(d))
    metrics["contacts"] = result
    print("CONTACT",[(k,v) for k,v in result.items() if v["inside"]],flush=True)


update()
assert studio["Variante"]==3 and studio["Material"]==2
contacts()
if mode=="test":
    for i in (1,2):
        update(Variante=i)
        draw("Option"+str(i),"Portrait",640,10)
    update(Variante=3)
    for label,cam in [("Study","Portrait"),("AngleTest","Giro facial"),("ProfileTest","Perfil facial"),
                      ("FrontTest","Full figure"),("BackTest","Back")]:
        draw(label,cam,640,10)
    base["Retrato"] = 1.
    base.update_tag()
    update(Material=3)
    draw("ArtTest","Beauty portrait",720,10)
    base["Retrato"] = 0.
    base.update_tag()
    update(Material=2,Parpadeo=1.)
    draw("BlinkTest","Portrait",640,10)
    update(Parpadeo=0.,VistaX=2.,VistaY=.6)
    draw("LookTest","Eyes",768,10,.55)
elif mode=="final":
    assert not any(item["inside"] for item in metrics["contacts"].values())
    for i,name in enumerate(("A_Soft","B_Premium","C_Divine"),1):
        update(Variante=i)
        draw(name)
    update(Variante=3)
    for label,cam in [("Profile","Perfil facial"),("Close","Giro facial"),("Front","Full figure"),
                      ("Side","Side"),("Back","Back"),("Angle","Three quarter"),("Hair","Waves")]:
        draw(label,cam,1440,20)
    draw("Eyes","Eyes",2048,32,.52)
    update(VistaX=1.84,VistaY=.62)
    draw("Tracking","Eyes",1280,16,.52)
    update(Parpadeo=1.,VistaX=1.,VistaY=1.)
    draw("Blink","Eyes",1280,16,.52)
    update(Parpadeo=0.)
    for index in (1,2,3,4):
        update(Material=index)
        draw("Shader"+str(index),"Portrait",800,16)
    base["Retrato"] = 1.
    base.update_tag()
    update(Material=3)
    draw("Presentation","Beauty portrait",1600,40)
    draw("Buste","Beauty bust",1280,32)
(out/(mode+"_review.json")).write_text(json.dumps(metrics,indent=2))
