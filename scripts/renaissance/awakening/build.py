"""blender -b Niki_Master.blend --python-exit-code 1 -P build.py -- output_dir"""
import sys
import json
import time
from pathlib import Path

import bpy
import numpy as np

folder = Path(__file__).resolve().parent
sys.path[:0] = [str(folder), str(folder.parents[1])]
from artistic_controls import control, preset
from anime import PROFILES, FIELDS, gauss, ramp
from materials import Library
from finish import accents, background
from sculpt import mixed, offset, shape, surface, facial_targets, figure, strands, soften_border

start = time.monotonic()
out = Path(sys.argv[-1]).resolve()
scene = bpy.context.scene
source = Path(bpy.data.filepath)
target = out/"Niki_Master_HD.blend"
assert target != source and not target.exists()
base = next(o for o in scene.objects if "Estilo" in o)
assert base["Estilo"]==2 and abs(base["Sonrisa"]-.94)<1.e-5
ctrl = bpy.data.objects.new("00 | ANIME HD",None)
scene.collection.objects.link(ctrl)
ctrl.empty_display_size = .05
ctrl.location = (0,0,1.96)
for name,value,hi,help_text in [
    ("Variante",3,3,"1 Soft · 2 Premium · 3 Divine"),
    ("Rostro",1.,1.,"Intensidad facial de 016"),
    ("Material",2,4,"1 Soft · 2 Premium · 3 Cinematic · 4 Performance"),
    ("Reflejo",1.,1.,"Intensidad de los destellos del iris"),
    ("VistaX",1.,2.,"Mirada horizontal. Centro 1"),
    ("VistaY",1.,2.,"Mirada vertical. Centro 1"),
    ("Parpadeo",0.,1.,"Cierre de los párpados. Usar Rostro 1"),
    ("Armonia",1.,1.,"Silueta, esmalte y traje"),
    ("Caida",1.,1.,"Flequillo y ondas posteriores"),
]:
    control(ctrl,name,value,hi,help_text)
for name in ("Variante","Material"):
    ctrl.id_properties_ui(name).update(min=1,soft_min=1)
scene.render.use_persistent_data = False
scene.render.image_settings.file_format = 'PNG'
scene.camera = bpy.data.objects["Full figure"]
scene.render.resolution_x,scene.render.resolution_y = 1440,1800
scene.render.filepath = "//Review.png"
scene.cycles.samples = 24
scene.cycles.use_denoising = True
scene.cycles.device = "GPU"
scene.render.film_transparent = False
meshes = [o for o in scene.objects if o.type=="MESH"]
assert len(meshes)==151
points = {o.name:mixed(o) for o in meshes}
head = next(p for name,p in points.items() if name.startswith("Head"))
surfaces = [surface(shape(head,i)) for i in range(3)]
library = Library(out/"Textures_HD"/"2048",ctrl)
audit = {}
for o in meshes:
    mesh = o.data
    p = points[o.name]
    group = o.users_collection[0].name[:2]
    name = o.name.split(".")[0]
    counts = np.empty(len(mesh.polygons), "i")
    mesh.polygons.foreach_get("loop_total",counts)
    used = np.zeros(len(mesh.edges), "i")
    edge_ids = np.empty(len(mesh.loops),"i")
    mesh.loops.foreach_get("edge_index",edge_ids)
    np.add.at(used,edge_ids,1)
    audit[o.name] = dict(group=group,vertices=len(p),quads=int((counts==4).sum()),
                         polygons=len(counts),boundary_edges=int((used==1).sum()),
                         nonmanifold_over_two=int((used>2).sum()),
                         original_keys=len(mesh.shape_keys.key_blocks) if mesh.shape_keys else 0,
                         materials=[m.name for m in mesh.materials])
    if group in ("01","02","03") or name=="Lower lash":
        facial_targets(o,p,ctrl,surfaces)
    elif group in ("04","05","08") or name in ("Manicure","Pedicure","Bangle","Leaf"):
        delta = figure(p)
        if name in ("Bodice","Briefs"):
            delta += soften_border(mesh,used==1,p)
        offset(o,delta,ctrl,"Armonia")
    elif group in ("06","07") and name!="Crown":
        offset(o,strands(p,name,group=="07"),ctrl,"Caida")
        o["HairGroup"] = ("Back" if group=="07" else "Fringe" if name in
                          ("Curtain","Forelock","Wisp","Part","Parting glint") else "Side")
        o["HairGroup"] += ".L" if p[:,0].mean()>0 else ".R"
        weights = o.vertex_groups.new(name="Root")
        for ring in range(min(len(p)//24,12)):
            weights.add(list(range(ring*24,(ring+1)*24)),float(1-ramp(ring/11)),"REPLACE")
    library.assign(o,p)
    audit[o.name]["hd_materials"] = [m.name for m in mesh.materials]
    audit[o.name]["hd_keys"] = len(mesh.shape_keys.key_blocks) if mesh.shape_keys else 0

accents(scene,library.materials["Silk"])
background(scene.world,base)

# Geometry anchors for future weight painting. No armature or automatic retopology.
for o in meshes:
    p = points[o.name]
    x,y,z = p.T
    a = abs(x)
    zones = {}
    if o.name.startswith("Head"):
        zones = {"Jaw":ramp((y-104)/20), "Mouth":gauss(x,y-112,14,6),
                 "Lid.L":gauss(x-21,y-86,15,9), "Lid.R":gauss(x+21,y-86,15,9)}
    if o.name.startswith("Anatomy"):
        zones = {"Neck":gauss(x,y-147,24,14), "Elbows":gauss(a-113,y-270,24,23),
                 "Knees":gauss(a-45,y-557,28,26), "Ankles":gauss(a-49,y-803,22,22)}
    for key,weight in zones.items():
        vg = o.vertex_groups.new(name="Guide."+key)
        for level in range(1,33):
            ids = np.flatnonzero(np.rint(weight*32)==level).tolist()
            if ids:
                vg.add(ids,level/32.,"REPLACE")

for cam in ("Portrait","Full figure","Side","Back","Three quarter","Eyes","Perfil facial","Giro facial"):
    bpy.data.objects[cam].data.show_passepartout = True
    bpy.data.objects[cam].data.passepartout_alpha = .93
bpy.data.objects["Eyes"].data.ortho_scale = .214
bpy.ops.object.select_all(action="DESELECT")
ctrl.select_set(True)
bpy.context.view_layer.objects.active = ctrl
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=="VIEW_3D":
            space = area.spaces.active
            space.camera = scene.camera
            space.region_3d.view_perspective = "CAMERA"
            space.region_3d.view_camera_zoom = -3
            space.region_3d.view_camera_offset = (0,0)
            space.overlay.show_overlays = False
            space.shading.type = "MATERIAL"
            space.shading.use_scene_lights = True
            space.shading.use_scene_world = True
            space.show_region_ui = False
note = bpy.data.texts.new("00 LEER | Anime HD")
note.write("""NIKI · 016
00 | ANIME HD → Propiedades del objeto → Propiedades personalizadas.
Variante 1 Soft, 2 Premium, 3 Divine. Material 1 Soft, 2 Premium, 3 Cinematic, 4 Performance.
VistaX y VistaY centradas en 1. Reflejo y Parpadeo de 0 a 1. Usar Rostro 1 para cerrar.
Para cambiar de cámara, seleccionarla en el esquema y pulsar Ctrl + 0 numérico.
F12 para Cycles. Vista previa de materiales aproximada. Mantener los controles de 015 en su preset.
Las ranuras 015_slot_* identifican los materiales originales conservados como datos protegidos.
Los grupos Guide y Root son guías de edición. Este maestro aún no contiene esqueleto.""")
(out/"Mesh_Audit.json").write_text(json.dumps(audit,indent=2))
config = dict(preset(ctrl,list(ctrl.keys())),base=preset(base,list(base.keys())),
              styles=["Soft Anime","Premium Anime","Divine Anime"],
              profiles=[dict(name=name,**dict(zip(FIELDS,params))) for name,params in PROFILES.items()])
(out/"Niki_Anime_Preset.json").write_text(json.dumps(config,indent=2))
bpy.ops.wm.save_as_mainfile(filepath=str(target))
print("BUILD",time.monotonic()-start)
