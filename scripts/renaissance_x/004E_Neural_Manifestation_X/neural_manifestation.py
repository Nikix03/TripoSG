import bpy
import sys
import json
import math
from pathlib import Path
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
source = Path(args[0])
out = Path(args[1])

print("=== NEURAL MANIFESTATION X ===", flush=True)

bpy.ops.wm.read_factory_settings(use_empty=True)

bpy.ops.import_scene.gltf(filepath=str(source))

scene = bpy.context.scene

meshes = [
    obj for obj in scene.objects
    if obj.type == "MESH"
]

if not meshes:
    raise RuntimeError("No mesh imported")

inventory = []
points = []

for obj in meshes:

    obj.data.calc_loop_triangles()

    inventory.append({
        "name": obj.name,
        "vertices": len(obj.data.vertices),
        "triangles": len(obj.data.loop_triangles),
        "uv_layers": len(obj.data.uv_layers),
        "materials": [
            m.name for m in obj.data.materials if m
        ],
        "dimensions": list(obj.dimensions)
    })

    points.extend([
        obj.matrix_world @ Vector(corner)
        for corner in obj.bound_box
    ])

minimum = Vector([
    min(p[i] for p in points)
    for i in range(3)
])

maximum = Vector([
    max(p[i] for p in points)
    for i in range(3)
])

center = (minimum + maximum) / 2
size = maximum - minimum
height = size.z

if height <= 0:
    raise RuntimeError("Invalid model height")

report = {
    "source": str(source),
    "objects": inventory,
    "total_triangles": sum(
        item["triangles"] for item in inventory
    ),
    "total_vertices": sum(
        item["vertices"] for item in inventory
    ),
    "materials": len(bpy.data.materials),
    "images": [
        {
            "name": img.name,
            "size": list(img.size),
            "packed": bool(img.packed_file)
        }
        for img in bpy.data.images
    ],
    "bounds": {
        "minimum": list(minimum),
        "maximum": list(maximum),
        "dimensions": list(size)
    }
}

(out / "NEURAL_GEOMETRY.json").write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print(json.dumps(report, indent=2), flush=True)

# Studio lighting

scene.world = bpy.data.worlds.new("Neural Studio")
scene.world.use_nodes = True

background = scene.world.node_tree.nodes.get(
    "Background"
)

background.inputs[0].default_value = (
    0.12, 0.12, 0.12, 1
)

background.inputs[1].default_value = 0.5

def aim(obj, target):
    obj.rotation_euler = (
        target - obj.location
    ).to_track_quat("-Z", "Y").to_euler()

def light(name, offset, energy, radius):

    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy * height ** 2
    data.shape = "DISK"
    data.size = radius * height

    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)

    obj.location = center + Vector(offset) * height

    aim(obj, center)

light("Key", (1.4, -2, 1.5), 350, 1.4)
light("Fill", (-1.4, -1, 0.5), 180, 1.4)
light("Rim", (0, 1.5, 1.2), 300, 1.0)

# Camera

camera_data = bpy.data.cameras.new("Review Camera")

camera = bpy.data.objects.new(
    "Review Camera",
    camera_data
)

scene.collection.objects.link(camera)

scene.camera = camera
camera_data.type = "ORTHO"

camera_data.ortho_scale = max(
    height * 1.12,
    size.x * 1.4,
    size.y * 1.4
)

scene.render.engine = "CYCLES"
scene.cycles.samples = 24
scene.cycles.use_denoising = True

try:
    prefs = bpy.context.preferences.addons[
        "cycles"
    ].preferences

    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()

    gpu = False

    for device in prefs.devices:
        device.use = device.type == "OPTIX"
        gpu = gpu or device.use

    if gpu:
        scene.cycles.device = "GPU"
        print("OPTIX ENABLED", flush=True)

except Exception as exc:
    print("CPU fallback:", exc, flush=True)

scene.render.resolution_x = 1000
scene.render.resolution_y = 1250
scene.render.resolution_percentage = 100

scene.render.image_settings.file_format = "PNG"

def position_camera(angle, elevation=0):

    rad = math.radians(angle)

    camera.location = center + Vector((
        math.sin(rad) * height * 2.5,
        -math.cos(rad) * height * 2.5,
        elevation * height
    ))

    aim(camera, center)

def render(name, angle):

    position_camera(angle)

    scene.render.filepath = str(out / name)

    print("RENDER:", name, flush=True)

    bpy.ops.render.render(write_still=True)

# Save the editable original before clay override

position_camera(0)

bpy.ops.file.pack_all()

bpy.ops.wm.save_as_mainfile(
    filepath=str(out / "Niki_Neural_Master.blend")
)

# Original neural textures

render("01_FRONT.png", 0)
render("02_ANGLE.png", 45)
render("03_SIDE.png", 90)
render("04_BACK.png", 180)
render("05_OTHER_SIDE.png", 270)
render("06_OTHER_ANGLE.png", 315)

# Clay inspection

clay = bpy.data.materials.new("Neural Clay")
clay.use_nodes = True

bsdf = clay.node_tree.nodes.get(
    "Principled BSDF"
)

bsdf.inputs["Base Color"].default_value = (
    0.65, 0.53, 0.46, 1
)

bsdf.inputs["Roughness"].default_value = 0.8

bpy.context.view_layer.material_override = clay

render("07_CLAY_FRONT.png", 0)
render("08_CLAY_SIDE.png", 90)

bpy.context.view_layer.material_override = None

print("NEURAL_MANIFESTATION_COMPLETE", flush=True)
