import bpy
import sys
import json
import math
from pathlib import Path
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
source = Path(args[0])
output = Path(args[1])
label = args[2]

output.mkdir(parents=True, exist_ok=True)

if source.suffix.lower() == ".blend":
    bpy.ops.wm.open_mainfile(filepath=str(source))
else:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(source))

scene = bpy.context.scene
bpy.context.view_layer.update()

meshes = [
    obj for obj in scene.objects
    if obj.type == "MESH"
    and not obj.hide_render
    and obj.visible_get()
]

if not meshes:
    raise RuntimeError("No visible meshes found")

# Geometry and rig inventory

report = {
    "candidate": label,
    "source": str(source),
    "blender": bpy.app.version_string,
    "meshes": [],
    "armatures": [],
    "images": [],
}

for obj in meshes:
    mesh = obj.data
    mesh.calc_loop_triangles()

    report["meshes"].append({
        "name": obj.name,
        "vertices": len(mesh.vertices),
        "triangles": len(mesh.loop_triangles),
        "materials": [
            mat.name for mat in mesh.materials if mat
        ],
        "shape_keys": [
            key.name
            for key in mesh.shape_keys.key_blocks
        ] if mesh.shape_keys else [],
        "vertex_groups": [
            group.name for group in obj.vertex_groups
        ],
        "modifiers": [
            mod.type for mod in obj.modifiers
        ],
    })

for obj in scene.objects:
    if obj.type == "ARMATURE":
        report["armatures"].append({
            "name": obj.name,
            "bones": [bone.name for bone in obj.data.bones],
        })

for img in bpy.data.images:
    report["images"].append({
        "name": img.name,
        "size": list(img.size),
        "packed": bool(img.packed_file),
        "path": bpy.path.abspath(img.filepath),
    })

# World-space bounds from evaluated geometry

depsgraph = bpy.context.evaluated_depsgraph_get()
points = []

for obj in meshes:
    evaluated = obj.evaluated_get(depsgraph)

    points.extend(
        evaluated.matrix_world @ Vector(corner)
        for corner in evaluated.bound_box
    )

minimum = Vector([
    min(p[i] for p in points) for i in range(3)
])

maximum = Vector([
    max(p[i] for p in points) for i in range(3)
])

center = (minimum + maximum) / 2
height = maximum.z - minimum.z
width = maximum.x - minimum.x
depth = maximum.y - minimum.y

if height <= 0.00001:
    raise RuntimeError("Invalid model bounds")

report["bounds"] = {
    "min": list(minimum),
    "max": list(maximum),
    "height": height,
    "width": width,
    "depth": depth,
}

report["total_triangles"] = sum(
    item["triangles"] for item in report["meshes"]
)

(output / "geometry.json").write_text(
    json.dumps(report, indent=2, ensure_ascii=False),
    encoding="utf-8"
)

# Save editable candidate without changing original

if label == "Apotheosis":
    bpy.ops.wm.save_as_mainfile(
        filepath=str(output / "Niki_Renaissance_Working.blend"),
        copy=True
    )

# Render setup

for obj in list(scene.objects):
    if obj.type in {"CAMERA", "LIGHT"}:
        bpy.data.objects.remove(obj, do_unlink=True)

scene.world = bpy.data.worlds.new("Renaissance Studio")
scene.world.use_nodes = True

background = scene.world.node_tree.nodes.get("Background")
background.inputs["Color"].default_value = (
    0.15, 0.15, 0.15, 1.0
)
background.inputs["Strength"].default_value = 0.45

try:
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.cycles.device = "CPU"

    # Enable GPU only if available in Blender

    prefs = bpy.context.preferences.addons["cycles"].preferences

    try:
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()

        gpu_found = False

        for device in prefs.devices:
            device.use = device.type == "OPTIX"
            gpu_found |= device.use

        if gpu_found:
            scene.cycles.device = "GPU"
    except Exception:
        pass

except Exception:
    try:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    except Exception:
        scene.render.engine = "BLENDER_EEVEE"

scene.render.resolution_x = 1000
scene.render.resolution_y = 1200
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.film_transparent = False
if hasattr(scene, "use_nodes"):
    scene.use_nodes = False

try:
    scene.view_settings.view_transform = "Standard"
except Exception:
    pass

def aim(obj, target):
    obj.rotation_euler = (
        target - obj.location
    ).to_track_quat("-Z", "Y").to_euler()

def light(name, offset, energy, size):
    data = bpy.data.lights.new(name, "AREA")
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)

    obj.location = center + Vector(offset) * height
    data.energy = energy * height ** 2
    data.shape = "DISK"
    data.size = size * height

    aim(obj, center)

light("Key", (1.5, -2, 2), 350, 1.2)
light("Fill", (-1.5, -1, 1), 180, 1.5)
light("Rim", (0, 1.5, 1.5), 300, 1.0)

camera_data = bpy.data.cameras.new("Review Camera")
camera = bpy.data.objects.new("Review Camera", camera_data)
scene.collection.objects.link(camera)
scene.camera = camera

camera_data.type = "ORTHO"
camera_data.clip_start = max(height * 0.001, 0.00001)
camera_data.clip_end = max(height * 100, 100)

def render(name, angle, target, scale):

    angle = math.radians(angle)

    direction = Vector((
        math.sin(angle),
        -math.cos(angle),
        0
    ))

    camera.location = target + direction * height * 3
    aim(camera, target)

    camera_data.ortho_scale = scale

    scene.render.filepath = str(output / (name + ".png"))

    print("RENDER:", label, name, flush=True)
    bpy.ops.render.render(write_still=True)

scale = max(height * 1.15, width * 1.4, depth * 1.4)

render("01_front", 0, center, scale)
render("02_three_quarters", 45, center, scale)
render("03_side", 90, center, scale)
render("04_back", 180, center, scale)

face = Vector((
    center.x,
    center.y,
    maximum.z - height * 0.14
))

render("05_face_front", 0, face, height * 0.36)
render("06_face_three_quarters", 45, face, height * 0.36)

print("RENAISSANCE_RENDER_COMPLETE", label, flush=True)
