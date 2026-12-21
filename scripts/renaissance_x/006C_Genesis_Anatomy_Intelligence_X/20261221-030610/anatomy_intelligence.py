import bpy
import sys
import json
import math

from pathlib import Path
from mathutils import Vector

out = Path(sys.argv[sys.argv.index("--")+1])

body = bpy.data.objects["Niki_Main_Surface"]
scene = bpy.context.scene
camera = scene.camera

print("=== GENESIS ANATOMY INTELLIGENCE X ===", flush=True)

# Preserve the original model.
original_materials = list(body.data.materials)

palette = {
    "Body": (0.65, 0.65, 0.65, 1),
    "Head": (0.95, 0.75, 0.48, 1),
    "Hair": (0.80, 0.12, 0.48, 1),
    "Arm_L": (0.12, 0.65, 0.95, 1),
    "Arm_R": (0.12, 0.40, 0.85, 1),
    "Hand_L": (0.12, 0.85, 0.70, 1),
    "Hand_R": (0.12, 0.65, 0.45, 1),
    "Leg_L": (0.65, 0.30, 0.95, 1),
    "Leg_R": (0.45, 0.20, 0.80, 1),
    "Feet": (0.95, 0.45, 0.12, 1),
    "Uncertain": (0.95, 0.05, 0.05, 1)
}

materials = {}

for name, color in palette.items():

    mat = bpy.data.materials.new(
        "Genesis_" + name
    )

    mat.diffuse_color = color
    mat.use_nodes = True

    bsdf = mat.node_tree.nodes.get(
        "Principled BSDF"
    )

    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = 0.65

    materials[name] = mat

# Create a separate diagnostic mesh.

diagnostic = body.copy()
diagnostic.data = body.data.copy()
diagnostic.name = "Niki_Anatomy_Classification"

scene.collection.objects.link(diagnostic)

diagnostic.data.materials.clear()

indices = {}

for name, mat in materials.items():

    diagnostic.data.materials.append(mat)

    indices[name] = len(
        diagnostic.data.materials
    ) - 1

counts = {name: 0 for name in palette}

# Preliminary spatial segmentation.
# Front: +Y. Back: -Y.
# These labels require visual confirmation.

for polygon in diagnostic.data.polygons:

    x, y, z = diagnostic.matrix_world @ polygon.center

    ax = abs(x)
    side = "L" if x >= 0 else "R"

    region = "Body"

    if z < 0.16:

        region = "Feet"

    elif z < 0.91:

        region = "Leg_" + side

    elif z > 1.43:

        region = "Head"

        if y < -0.025 or z > 1.59:
            region = "Hair"

    elif z > 1.12 and y < -0.065:

        region = "Hair"

    elif 0.87 < z < 1.05 and ax > 0.23:

        region = "Hand_" + side

    elif 0.98 < z < 1.40 and ax > 0.17:

        region = "Arm_" + side

        if y < -0.025:
            region = "Uncertain"

    polygon.material_index = indices[region]

    counts[region] += 1

# Identify detached reconstruction fragments.

fragments = []

for obj in scene.objects:

    if not obj.name.startswith("Niki_Component_"):
        continue

    if obj.type != "MESH":
        continue

    fragments.append({
        "name": obj.name,
        "vertices": len(obj.data.vertices),
        "previously_hidden": obj.hide_render
    })

    obj.hide_render = True
    obj.hide_set(True)

# Review settings.

scene.render.resolution_x = 1200
scene.render.resolution_y = 1600
scene.render.resolution_percentage = 100

scene.cycles.samples = 24

def render(name, angle, height=0.85, scale=2.0):

    theta = math.radians(angle)

    camera.location = (
        math.sin(theta)*5,
        math.cos(theta)*5,
        height
    )

    camera.rotation_euler = (
        Vector((0,0,height))-camera.location
    ).to_track_quat("-Z","Y").to_euler()

    camera.data.ortho_scale = scale

    scene.render.filepath = str(
        out / (name+".png")
    )

    print("RENDER:", name, flush=True)

    bpy.ops.render.render(write_still=True)

# Clean visual candidate.
# No detached fragments rendered.

diagnostic.hide_render = True
diagnostic.hide_set(True)

body.hide_render = False
body.hide_set(False)

render("01_Clean_Front", 0)
render("02_Clean_Back", 180)
render("03_Clean_Side", 90)
render("04_Clean_Head", 0, 1.53, 0.45)
render("05_Clean_Head_Side", 90, 1.53, 0.45)

bpy.ops.file.pack_all()

bpy.ops.wm.save_as_mainfile(
    filepath=str(out/"Niki_Clean_Candidate.blend")
)

# Render semantic classification.

body.hide_render = True
body.hide_set(True)

diagnostic.hide_render = False
diagnostic.hide_set(False)

render("06_Semantic_Front", 0)
render("07_Semantic_Back", 180)
render("08_Semantic_Side", 90)
render("09_Semantic_Head", 0, 1.53, 0.45)

for screen in bpy.data.screens:

    for area in screen.areas:

        if area.type == "VIEW_3D":

            space = area.spaces.active

            space.shading.type = "SOLID"
            space.shading.color_type = "MATERIAL"

            space.region_3d.view_location = (
                0,0,0.85
            )

            space.region_3d.view_distance = 2.8

bpy.ops.wm.save_as_mainfile(
    filepath=str(out/"Niki_Semantic_Classification.blend")
)

report = {
    "stage": "006C",
    "status": "CLASSIFICATION_CANDIDATE",
    "region_faces": counts,
    "fragments_hidden": fragments,
    "original_preserved": True,
    "geometry_deleted": False,
    "semantic_certified": False,
    "rigged": False
}

(out/"ANATOMY_INTELLIGENCE_REPORT.json").write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print(json.dumps(report, indent=2), flush=True)
print("ANATOMY_INTELLIGENCE_COMPLETE", flush=True)
