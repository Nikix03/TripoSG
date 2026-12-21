import bpy
import sys
import json
from pathlib import Path

args = sys.argv[sys.argv.index("--")+1:]
source = Path(args[0])
out = Path(args[1])

bpy.ops.wm.open_mainfile(filepath=str(source))

body = bpy.data.objects.get("cuerpo-base")
face = bpy.data.objects.get("Niki-Face")
rig = bpy.data.objects.get("Genesis Humanoid")

if not all((body,face,rig)):
    raise RuntimeError("Required objects missing")

scene = bpy.context.scene

collection = bpy.data.collections.new("RENAISSANCE_MODULES")
scene.collection.children.link(collection)

def triangles(obj):
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)

original_triangles = triangles(body)
original_keys = len(face.data.shape_keys.key_blocks)
original_bones = len(rig.data.bones)

# Separate connected components while preserving UV and weights.

before = set(bpy.data.objects)

bpy.ops.object.select_all(action="DESELECT")
body.select_set(True)
bpy.context.view_layer.objects.active = body

bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.separate(type="LOOSE")
bpy.ops.object.mode_set(mode="OBJECT")

parts = [body] + [
    obj for obj in bpy.data.objects
    if obj not in before and obj.type == "MESH"
]

parts.sort(key=triangles,reverse=True)

report = []

for index,obj in enumerate(parts,1):

    obj.name = f"Niki_Module_{index:03d}"

    for col in list(obj.users_collection):
        col.objects.unlink(obj)

    collection.objects.link(obj)

    coords = [
        obj.matrix_world @ v.co
        for v in obj.data.vertices
    ]

    if not coords:
        continue

    lo = [min(p[i] for p in coords) for i in range(3)]
    hi = [max(p[i] for p in coords) for i in range(3)]

    weights = {}

    for v in obj.data.vertices:
        for g in v.groups:
            name = obj.vertex_groups[g.group].name
            weights[name] = weights.get(name,0)+g.weight

    dominant = sorted(
        weights.items(),
        key=lambda x:x[1],
        reverse=True
    )[:5]

    report.append({
        "object":obj.name,
        "vertices":len(obj.data.vertices),
        "triangles":triangles(obj),
        "min":lo,
        "max":hi,
        "dominant_weights":dominant,
        "materials":[m.name for m in obj.data.materials if m],
        "armature":any(
            m.type=="ARMATURE" and m.object==rig
            for m in obj.modifiers
        )
    })

total = sum(triangles(o) for o in parts)

assert total == original_triangles, "Triangle count changed"
assert len(face.data.shape_keys.key_blocks)==original_keys
assert len(rig.data.bones)==original_bones

# Save modular master.

bpy.ops.object.select_all(action="DESELECT")
bpy.ops.file.pack_all()

bpy.ops.wm.save_as_mainfile(
    filepath=str(out/"Niki_Modular_Master.blend")
)

# Generate colored component identification preview.
# The saved master retains original materials.

import colorsys

for index,obj in enumerate(parts):

    hue = (index*0.61803398875)%1.0
    rgb = colorsys.hsv_to_rgb(hue,0.65,0.8)

    mat = bpy.data.materials.new(
        f"Diagnostic_{index+1:03d}"
    )

    mat.diffuse_color = (*rgb,1.0)
    mat.use_nodes = True

    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*rgb,1.0)
    shader.inputs["Roughness"].default_value = 0.65

    obj.data.materials.clear()
    obj.data.materials.append(mat)

    for poly in obj.data.polygons:
        poly.material_index = 0

scene.render.filepath = str(out/"01_Modular_Front.png")
bpy.ops.render.render(write_still=True)

summary = {
    "modules":len(parts),
    "original_body_triangles":original_triangles,
    "final_body_triangles":total,
    "facial_shape_keys":original_keys,
    "bones":original_bones,
    "parts":report
}

(out/"MODULAR_REPORT.json").write_text(
    json.dumps(summary,indent=2),
    encoding="utf-8"
)

print("MODULES:",len(parts))
print("TRIANGLES:",total)
print("SHAPE_KEYS:",original_keys)
print("BONES:",original_bones)
print("MODULAR_REBIRTH_COMPLETE",flush=True)
