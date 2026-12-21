import bpy
import sys
import json
import bmesh
from pathlib import Path

args = sys.argv[sys.argv.index("--")+1:]
out = Path(args[0])

scene = bpy.context.scene
body = bpy.data.objects.get("Niki_Reconstructed_Body")

if body is None:
    raise RuntimeError("Reconstructed body missing")

inventory = []

for obj in scene.objects:
    if obj.type == "MESH":
        obj.data.calc_loop_triangles()
        inventory.append({
            "name": obj.name,
            "triangles": len(obj.data.loop_triangles),
            "hidden_render": obj.hide_render,
            "materials": [
                m.name if m else None
                for m in obj.data.materials
            ],
            "dimensions": list(obj.dimensions),
            "location": list(obj.matrix_world.translation)
        })

        obj.hide_render = obj != body

(out / "OBJECT_INVENTORY.json").write_text(
    json.dumps(inventory, indent=2),
    encoding="utf-8"
)

body.hide_render = False
body.hide_set(False)

mat = bpy.data.materials.new("Rebirth_Clay")
mat.diffuse_color = (0.65, 0.48, 0.39, 1)
mat.use_nodes = True

bsdf = mat.node_tree.nodes.get("Principled BSDF")
bsdf.inputs["Base Color"].default_value = (
    0.65, 0.48, 0.39, 1
)
bsdf.inputs["Roughness"].default_value = 0.8

body.data.materials.clear()
body.data.materials.append(mat)

for poly in body.data.polygons:
    poly.material_index = 0

scene.render.image_settings.file_format = "PNG"
scene.render.resolution_percentage = 75

if scene.render.engine == "CYCLES":
    scene.cycles.samples = 16

scene.render.filepath = str(
    out / "01_ISOLATED_BODY.png"
)

bpy.ops.render.render(write_still=True)

for mod in body.modifiers:
    mod.show_render = False

scene.render.filepath = str(
    out / "02_WITHOUT_MODIFIERS.png"
)

bpy.ops.render.render(write_still=True)

print("REBIRTH_ISOLATION_COMPLETE", flush=True)
