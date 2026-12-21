import bpy
import sys
import math
import json
from pathlib import Path
from mathutils import Vector

args = sys.argv[sys.argv.index("--")+1:]

out = Path(args[0])
master = Path(args[1])

print("[007B] Opening Niki Master", flush=True)

bpy.ops.wm.open_mainfile(filepath=str(master))

scene = bpy.context.scene

meshes = [
    o for o in scene.objects
    if o.type == "MESH"
    and not o.hide_render
]

if not meshes:
    raise RuntimeError("Master has no visible meshes")

bpy.context.view_layer.update()

points = [
    o.matrix_world @ Vector(c)
    for o in meshes
    for c in o.bound_box
]

zmin = min(p.z for p in points)
zmax = max(p.z for p in points)

height = max(zmax-zmin, 0.1)

cx = (
    min(p.x for p in points) +
    max(p.x for p in points)
) / 2

cy = (
    min(p.y for p in points) +
    max(p.y for p in points)
) / 2

cz = zmin + height/2

collection = bpy.data.collections.new(
    "007B_REFERENCE_STUDIO"
)

scene.collection.children.link(collection)

references = []

def reference(name, location, rotation):

    path = out / "Clean_Views" / f"{name}.png"

    if not path.exists():
        raise RuntimeError(f"Missing reference: {path}")

    image = bpy.data.images.load(
        str(path),
        check_existing=True
    )

    image.pack()

    obj = bpy.data.objects.new(
        f"REF_{name.upper()}",
        None
    )

    collection.objects.link(obj)

    obj.empty_display_type = "IMAGE"
    obj.data = image

    obj.empty_display_size = height * 1.06

    obj.location = location
    obj.rotation_euler = rotation

    obj.color = (1,1,1,0.45)
    obj.use_empty_image_alpha = True
    obj.empty_image_depth = "BACK"

    obj.hide_render = True
    obj.hide_select = True

    references.append(obj.name)

    print(f"[OK] Reference {name}", flush=True)

    return obj

distance = height * 0.75

reference(
    "front",
    (cx,cy+distance,cz),
    (math.pi/2,0,0)
)

reference(
    "side",
    (cx+distance,cy,cz),
    (math.pi/2,0,math.pi/2)
)

reference(
    "back",
    (cx,cy-distance,cz),
    (math.pi/2,0,math.pi)
)

reference(
    "three_quarter",
    (cx+distance*1.5,cy+distance,cz),
    (math.pi/2,0,0)
)

for screen in bpy.data.screens:
    for area in screen.areas:

        if area.type != "VIEW_3D":
            continue

        space = area.spaces.active
        region = space.region_3d

        if region is not None:

            region.view_location = (cx,cy,cz)
            region.view_distance = height*2.5

scene["AETHRYX_STAGE"] = "007B Anatomy Studio"
scene["REFERENCE_ALIGNMENT"] = "Approximate"
scene["GEOMETRY_MODIFIED"] = False

target = out / "Niki_007B_Anatomy_Studio.blend"

bpy.ops.wm.save_as_mainfile(
    filepath=str(target)
)

report = {
    "stage": "007B.1 Blender Recovery",
    "blender_version": bpy.app.version_string,
    "master": str(master),
    "output": str(target),
    "mesh_objects": len(meshes),
    "model_height": height,
    "references": references,
    "geometry_modified": False,
    "alignment_verified": False,
    "status": "STUDIO_CREATED"
}

(out / "007B_Studio_Report.json").write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print("="*55, flush=True)
print("MASTER MESHES:", len(meshes), flush=True)
print("REFERENCES:", len(references), flush=True)
print("STUDIO:", target, flush=True)
print("REFERENCE STUDIO COMPLETE", flush=True)
print("="*55, flush=True)
