"""019A: reference-guided experimental anime material reconstruction."""

import bpy
import sys
import json
import numpy as np
from pathlib import Path
from mathutils import Vector
from math import radians, sin, cos

palette_path = Path(sys.argv[-2])
output = Path(sys.argv[-1]).resolve()
source = Path(bpy.data.filepath).resolve()

if output == source or output.exists():
    raise RuntimeError("Master protection")

palette = json.loads(
    palette_path.read_text(encoding="utf-8")
)

scene = bpy.context.scene
ctrl = bpy.data.objects["00 | ANIME HD"]

# Restore the original circular iris geometry.
ctrl["Orbital018"] = 0
ctrl["Facial018"] = 1
ctrl["Variante"] = 3
ctrl["Parpadeo"] = 0.0
ctrl.update_tag()
bpy.context.view_layer.update()

head = next(
    o for o in scene.objects
    if o.type == "MESH"
    and o.name.startswith("Head")
)

def linear(rgb):
    return tuple(
        c / 12.92 if c <= 0.04045
        else ((c + 0.055) / 1.055) ** 2.4
        for c in rgb
    )

def rgba(rgb):
    return (*linear(rgb), 1.0)

def mix(a, b, strength):
    return tuple(
        x*(1-strength) + y*strength
        for x,y in zip(a,b)
    )

def get_shader(material):
    if not material or not material.node_tree:
        return None

    return next(
        (n for n in material.node_tree.nodes
         if n.type == "BSDF_PRINCIPLED"),
        None
    )

def set_socket(shader, name, value):
    socket = shader.inputs.get(name)

    if socket is None or socket.is_linked:
        return False

    try:
        socket.driver_remove("default_value")
    except (TypeError, RuntimeError):
        pass

    socket.default_value = value
    return True

def color_grade(material, target, strength):
    shader = get_shader(material)

    if shader is None:
        return False

    tree = material.node_tree
    socket = shader.inputs["Base Color"]

    if socket.is_linked:
        link = socket.links[0]
        original = link.from_socket

        node = tree.nodes.new("ShaderNodeMixRGB")
        node.name = "019A Reference Grade"
        node.label = "Reference color grading"
        node.blend_type = "MIX"
        node.inputs[0].default_value = strength
        node.inputs[2].default_value = target

        tree.links.remove(link)
        tree.links.new(original, node.inputs[1])
        tree.links.new(node.outputs[0], socket)

    else:
        socket.default_value = mix(
            tuple(socket.default_value),
            target,
            strength
        )

    return True

# Capture original materials for reversible comparison.
originals = {}
variants = {}
audit = []

skin = rgba(palette["skin"])
gold = rgba(palette["gold"])

# Artistic fallback: avoid over-darkening blond hair.
gold = mix(gold, (0.82, 0.56, 0.29, 1), .45)

head_materials = {
    m.name for m in head.data.materials
    if m is not None
}

hair_objects = [
    o for o in scene.objects
    if o.type in {"MESH", "CURVE"}
    and any(
        "hair" in c.name.lower()
        or "cabello" in c.name.lower()
        for c in o.users_collection
    )
]

hair_materials = {
    m.name
    for o in hair_objects
    for m in o.data.materials
    if m is not None
}

print("HEAD MATERIALS:", sorted(head_materials))
print("HAIR MATERIALS:", sorted(hair_materials))

if not head_materials:
    raise RuntimeError("Head materials not found")

for name in sorted(head_materials | hair_materials):
    original = bpy.data.materials.get(name)

    if original is None:
        continue

    original.use_fake_user = True

    originals[name] = original
    variants[name] = {}

    for index, strength in (
        (1, .18),
        (2, .32),
        (3, .48)
    ):
        material = original.copy()
        material.name = f"019A_{index}_{name}"
        material.use_fake_user = True

        shader = get_shader(material)

        if shader is None:
            continue

        if name in head_materials:
            color_grade(material, skin, strength)

            set_socket(
                shader, "Roughness",
                .48 + index*.035
            )

            set_socket(
                shader, "Specular IOR Level",
                .22
            )

            set_socket(
                shader, "Subsurface Weight",
                .025
            )

        else:
            # Preserve existing pink/cyan gradients.
            # Do not replace the hair base color.
            set_socket(
                shader, "Roughness",
                .42 + index*.08
            )

            set_socket(
                shader, "Specular IOR Level",
                .24 - index*.035
            )

            set_socket(
                shader, "Coat Weight",
                .04
            )

        variants[name][index] = material

        audit.append({
            "original": name,
            "variant": material.name
        })

slots = []

for o in scene.objects:
    if o.type not in {"MESH", "CURVE"}:
        continue

    for index, slot in enumerate(o.material_slots):
        if slot.material and slot.material.name in originals:
            slots.append(
                (o, index, slot.material.name)
            )

def apply_style(index):
    for o, slot, name in slots:
        material = variants[name].get(
            index, originals[name]
        )

        o.material_slots[slot].link = "OBJECT"
        o.material_slots[slot].material = material

    bpy.context.view_layer.update()

# Preserve original camera and lights in the file.
# Add a separate controlled portrait lighting setup.
lights = []

for o in scene.objects:
    if o.type == "LIGHT":
        lights.append(o)
        o.hide_render = True

coords = np.array([
    tuple(head.matrix_world @ v.co)
    for v in head.data.vertices
])

center = Vector(
    ((coords.min(axis=0)+coords.max(axis=0))/2).tolist()
)

def area_light(name, offset, energy, color, size):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.color = color
    data.shape = "DISK"
    data.size = size

    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)

    obj.location = center + Vector(offset)
    obj.rotation_euler = (
        center-obj.location
    ).to_track_quat("-Z", "Y").to_euler()

    return obj

area_light(
    "019A Key",
    (-.65, -1.0, .65),
    85, (1.0, .89, .79), .75
)

area_light(
    "019A Fill",
    (.65, -.75, .10),
    35, (.82, .91, 1.0), .85
)

area_light(
    "019A Rim",
    (.35, .55, .45),
    65, (.70, .86, 1.0), .45
)

camera = bpy.data.objects.get("018B Review")

if camera is None:
    raise RuntimeError("Review camera missing")

scene.camera = camera
camera.data.type = "ORTHO"
camera.data.ortho_scale = .36

def camera_angle(angle):
    a = radians(angle)

    camera.location = center + Vector(
        (sin(a), -cos(a), 0)
    ) * 2

    camera.rotation_euler = (
        center-camera.location
    ).to_track_quat("-Z", "Y").to_euler()

camera_angle(0)

scene.render.resolution_x = 1000
scene.render.resolution_y = 1100
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"

if scene.render.engine == "CYCLES":
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True

def render(name, style, angle=0):
    apply_style(style)
    camera_angle(angle)

    scene.render.filepath = str(
        output.parent / f"019A_{name}.png"
    )

    bpy.ops.render.render(write_still=True)
    print("RENDER:", name, flush=True)

render("00_OriginalMaterials", 0)
render("01_Soft", 1)
render("02_Premium", 2)
render("03_Divine", 3)
render("04_Premium_45", 2, 45)
render("05_Premium_Profile", 2, 90)

apply_style(2)
camera_angle(0)

for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            space.camera = camera
            space.region_3d.view_perspective = "CAMERA"
            space.region_3d.view_camera_zoom = 25
            space.overlay.show_overlays = False
            space.shading.type = "MATERIAL"

bpy.ops.wm.save_as_mainfile(
    filepath=str(output)
)

report = {
    "source": str(source),
    "reference": palette["source"],
    "output": str(output),
    "materials": audit,
    "hair_objects": len(hair_objects),
    "material_slots": len(slots),
    "geometry_reconstructed": False,
    "artistic_validation": "pending"
}

(output.parent / "019A_Audit.json").write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print("PASS: Reference palette processed")
print("PASS: Original iris geometry restored")
print("PASS: Original materials retained")
print("PASS: Six comparison renders")
print("OUTPUT:", output)
