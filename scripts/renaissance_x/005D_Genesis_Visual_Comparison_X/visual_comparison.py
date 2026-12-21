import bpy
import sys
import math
import json
from pathlib import Path
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
source = Path(args[0])
out = Path(args[1])

bpy.ops.wm.read_factory_settings(use_empty=True)

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 16
scene.cycles.use_denoising = True

scene.render.resolution_x = 1800
scene.render.resolution_y = 1400
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"

scene.world = bpy.data.worlds.new("Studio")
scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs[0].default_value = (
    0.22, 0.22, 0.22, 1
)
scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.6

variants = [
    ("A_Original", -0.95),
    ("B_Side_Correction", 0),
    ("C_Front_Correction", 0.95)
]

report = []
models = []

def bounds(objects):
    points = [
        obj.matrix_world @ Vector(corner)
        for obj in objects
        for corner in obj.bound_box
    ]
    lo = Vector(tuple(min(p[i] for p in points) for i in range(3)))
    hi = Vector(tuple(max(p[i] for p in points) for i in range(3)))
    return lo, hi

for name, x in variants:

    path = source / name / "CharacterGen" / "mesh" / "review-native.glb"

    if not path.is_file():
        raise FileNotFoundError(path)

    existing = set(bpy.data.objects)

    bpy.ops.import_scene.gltf(filepath=str(path))

    imported = [
        o for o in bpy.data.objects
        if o not in existing
    ]

    meshes = [o for o in imported if o.type == "MESH"]

    if not meshes:
        raise RuntimeError("No mesh: " + name)

    bpy.context.view_layer.update()

    lo, hi = bounds(meshes)
    center = (lo + hi) / 2
    height = hi.z - lo.z

    if height <= 0:
        raise RuntimeError("Invalid height")

    parent = bpy.data.objects.new(name, None)
    scene.collection.objects.link(parent)

    imported_set = set(imported)

    for obj in imported:
        if obj.parent not in imported_set:
            matrix = obj.matrix_world.copy()
            obj.parent = parent
            obj.matrix_world = matrix

    scale = 1.7 / height
    parent.scale = (scale,) * 3
    parent.location = (
        x - center.x * scale,
        -center.y * scale,
        -lo.z * scale
    )

    bpy.context.view_layer.update()

    for obj in meshes:
        obj.name = name + "_" + obj.name

        for poly in obj.data.polygons:
            poly.use_smooth = True

        obj.data.calc_loop_triangles()

    models.extend(meshes)

    report.append({
        "candidate": name,
        "vertices": sum(len(o.data.vertices) for o in meshes),
        "triangles": sum(len(o.data.loop_triangles) for o in meshes),
        "original_height": height,
        "normalized_height": 1.7,
        "mesh_objects": len(meshes)
    })

    print("IMPORTED:", name, flush=True)

def aim(obj, target):
    obj.rotation_euler = (
        Vector(target) - obj.location
    ).to_track_quat("-Z", "Y").to_euler()

def light(name, location, energy, size):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.shape = "DISK"
    data.size = size

    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = location
    aim(obj, (0, 0, 0.85))

light("Front", (0, -4, 4), 450, 5)
light("Back", (0, 4, 4), 450, 5)
light("Left", (-4, 0, 2), 250, 4)
light("Right", (4, 0, 2), 250, 4)

camera_data = bpy.data.cameras.new("Comparison Camera")
camera_data.type = "ORTHO"

camera = bpy.data.objects.new(
    "Comparison Camera",
    camera_data
)

scene.collection.objects.link(camera)
scene.camera = camera

def render(name, location, target, scale):
    camera.location = location
    aim(camera, target)
    camera_data.ortho_scale = scale

    scene.render.filepath = str(out / (name + ".png"))

    print("RENDER:", name, flush=True)

    bpy.ops.render.render(write_still=True)

# Comparison from both Y directions.
# Do not assume which direction is anatomically front.

render("01_All_Negative_Y", (0, -6, 0.85), (0, 0, 0.85), 3.1)
render("02_All_Positive_Y", (0, 6, 0.85), (0, 0, 0.85), 3.1)

# Close-up of heads and shoulders.

render("03_Faces_Negative_Y", (0, -6, 1.48), (0, 0, 1.48), 2.7)
render("04_Faces_Positive_Y", (0, 6, 1.48), (0, 0, 1.48), 2.7)

# Save the textured comparison before clay rendering.

bpy.ops.file.pack_all()

bpy.ops.wm.save_as_mainfile(
    filepath=str(out / "Niki_Three_Candidates.blend")
)

# Individual side views.
# Hide the other candidates to prevent overlap.

for name, x in variants:

    for obj in models:
        obj.hide_render = not obj.name.startswith(name + "_")

    render(
        name + "_Side",
        (x + 5, 0, 0.85),
        (x, 0, 0.85),
        2.2
    )

for obj in models:
    obj.hide_render = False

# Neutral clay comparison, without painted texture.

clay = bpy.data.materials.new("Neutral Geometry")
clay.diffuse_color = (0.65, 0.65, 0.65, 1)
clay.use_nodes = True

bsdf = clay.node_tree.nodes.get("Principled BSDF")
bsdf.inputs["Base Color"].default_value = (
    0.65, 0.65, 0.65, 1
)
bsdf.inputs["Roughness"].default_value = 0.85

bpy.context.view_layer.material_override = clay

render("05_Clay_Negative_Y", (0, -6, 0.85), (0, 0, 0.85), 3.1)
render("06_Clay_Positive_Y", (0, 6, 0.85), (0, 0, 0.85), 3.1)

bpy.context.view_layer.material_override = None

(out / "COMPARISON_REPORT.json").write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print("GENESIS_VISUAL_COMPARISON_COMPLETE", flush=True)
