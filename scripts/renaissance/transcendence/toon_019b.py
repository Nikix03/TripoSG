"""019B: reversible anime toon material pipeline."""

import bpy
import sys
import json
import numpy as np

from pathlib import Path
from mathutils import Vector
from math import radians, sin, cos

output = Path(sys.argv[-1]).resolve()
source = Path(bpy.data.filepath).resolve()

if output == source or output.exists():
    raise RuntimeError("Master protection")

scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"

ctrl = bpy.data.objects["00 | ANIME HD"]

ctrl["Variante"] = 3
ctrl["Facial018"] = 1
ctrl["Orbital018"] = 0
ctrl["Parpadeo"] = 0.0

ctrl.update_tag()
bpy.context.view_layer.update()

head = next(
    o for o in scene.objects
    if o.type == "MESH"
    and o.name.startswith("Head")
)

def shader_of(material):
    if not material or not material.node_tree:
        return None

    return next(
        (
            n for n in material.node_tree.nodes
            if n.type == "BSDF_PRINCIPLED"
        ),
        None
    )

def get_output(tree):
    return next(
        (
            n for n in tree.nodes
            if n.type == "OUTPUT_MATERIAL"
            and n.is_active_output
        ),
        None
    )

def is_hair(o):
    names = " ".join(
        [o.name] +
        [c.name for c in o.users_collection]
    ).lower()

    return any(
        term in names
        for term in (
            "hair", "cabello", "bang",
            "fringe", "silk", "strand",
            "ribbon", "mechon"
        )
    )

hair_objects = [
    o for o in scene.objects
    if o.type in {"MESH", "CURVE"}
    and is_hair(o)
]

skin_materials = {
    m.name
    for m in head.data.materials
    if m
}

hair_materials = {
    m.name
    for o in hair_objects
    for m in o.data.materials
    if m
}

print("SKIN:", sorted(skin_materials))
print("HAIR:", sorted(hair_materials))

if not skin_materials:
    raise RuntimeError("Skin materials missing")

if not hair_materials:
    raise RuntimeError("Hair materials missing")

def make_toon(original, style, hair=False):

    material = original.copy()
    material.name = (
        f"019B_{style}_{original.name}"
    )

    material.use_fake_user = True

    tree = material.node_tree
    nodes = tree.nodes
    links = tree.links

    shader = shader_of(material)
    out = get_output(tree)

    if shader is None or out is None:
        return None

    base = shader.inputs["Base Color"]

    base_source = (
        base.links[0].from_socket
        if base.is_linked else None
    )

    base_color = tuple(base.default_value)

    # Independent lighting signal.
    diffuse = nodes.new("ShaderNodeBsdfDiffuse")
    diffuse.label = "019B Anime light signal"
    diffuse.inputs["Color"].default_value = (
        1, 1, 1, 1
    )

    diffuse.inputs["Roughness"].default_value = .65

    diffuse.location = (-600, -300)

    light = nodes.new("ShaderNodeShaderToRGB")
    light.location = (-400, -300)

    links.new(
        diffuse.outputs[0],
        light.inputs[0]
    )

    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.label = "Anime shadow bands"
    ramp.location = (-200, -300)

    links.new(
        light.outputs["Color"],
        ramp.inputs["Fac"]
    )

    colors = ramp.color_ramp

    colors.interpolation = "EASE"

    if style == "Soft":
        bands = [
            (.00, (.58, .43, .48, 1)),
            (.30, (.78, .65, .69, 1)),
            (.57, (.96, .92, .91, 1)),
            (.85, (1, 1, 1, 1))
        ]

    elif style == "Premium":
        bands = [
            (.00, (.42, .30, .40, 1)),
            (.30, (.66, .49, .58, 1)),
            (.48, (.93, .85, .86, 1)),
            (.72, (1, .98, .96, 1))
        ]

    else:
        bands = [
            (.00, (.32, .24, .37, 1)),
            (.32, (.55, .39, .51, 1)),
            (.43, (.90, .81, .85, 1)),
            (.65, (1, .97, .95, 1))
        ]

    colors.elements[0].position = bands[0][0]
    colors.elements[0].color = bands[0][1]

    colors.elements[1].position = bands[-1][0]
    colors.elements[1].color = bands[-1][1]

    for position, color in bands[1:-1]:
        colors.elements.new(position).color = color

    multiply = nodes.new("ShaderNodeMixRGB")
    multiply.blend_type = "MULTIPLY"
    multiply.inputs[0].default_value = 1.0
    multiply.location = (80, -200)

    if base_source:
        links.new(
            base_source,
            multiply.inputs[1]
        )
    else:
        multiply.inputs[1].default_value = base_color

    links.new(
        ramp.outputs["Color"],
        multiply.inputs[2]
    )

    final_color = multiply.outputs[0]

    if hair:
        # Subtle view-dependent hair highlight.
        facing = nodes.new("ShaderNodeLayerWeight")
        facing.inputs["Blend"].default_value = .25
        facing.location = (-400, -650)

        edge = nodes.new("ShaderNodeValToRGB")
        edge.location = (-200, -650)

        edge.color_ramp.elements[0].position = .10
        edge.color_ramp.elements[0].color = (
            .15, .12, .10, 1
        )

        edge.color_ramp.elements[1].position = .55
        edge.color_ramp.elements[1].color = (
            0, 0, 0, 1
        )

        links.new(
            facing.outputs["Facing"],
            edge.inputs[0]
        )

        add = nodes.new("ShaderNodeMixRGB")
        add.blend_type = "ADD"
        add.inputs[0].default_value = .14

        links.new(
            final_color,
            add.inputs[1]
        )

        links.new(
            edge.outputs[0],
            add.inputs[2]
        )

        final_color = add.outputs[0]

    emission = nodes.new("ShaderNodeEmission")
    emission.label = "019B Toon output"
    emission.location = (400, -200)

    emission.inputs["Strength"].default_value = 1.0

    links.new(
        final_color,
        emission.inputs["Color"]
    )

    # Preserve original shader for comparison.
    old_surface = out.inputs["Surface"]

    old_shader = (
        old_surface.links[0].from_socket
        if old_surface.is_linked
        else shader.outputs[0]
    )

    blend = nodes.new("ShaderNodeMixShader")
    blend.label = "Anime hybrid"

    blend.inputs[0].default_value = {
        "Soft": .55,
        "Premium": .82,
        "Divine": 1.0
    }[style]

    links.new(old_shader, blend.inputs[1])
    links.new(emission.outputs[0], blend.inputs[2])

    links.new(
        blend.outputs[0],
        out.inputs["Surface"]
    )

    return material

originals = {}
variants = {}
slots = []

for name in sorted(skin_materials | hair_materials):

    original = bpy.data.materials.get(name)

    if not original or not original.node_tree:
        continue

    original.use_fake_user = True
    originals[name] = original
    variants[name] = {}

    for style in ("Soft", "Premium", "Divine"):

        material = make_toon(
            original,
            style,
            hair=name in hair_materials
        )

        if material:
            variants[name][style] = material

for o in scene.objects:

    if o.type not in {"MESH", "CURVE"}:
        continue

    for index, slot in enumerate(o.material_slots):

        if slot.material and slot.material.name in originals:

            slots.append(
                (o, index, slot.material.name)
            )

if not slots:
    raise RuntimeError("No material slots matched")

def apply_style(style):

    for o, index, name in slots:

        material = variants[name].get(
            style,
            originals[name]
        )

        o.material_slots[index].link = "OBJECT"
        o.material_slots[index].material = material

    bpy.context.view_layer.update()

# Controlled anime lighting.
for o in scene.objects:
    if o.type == "LIGHT":
        o.hide_render = True

coords = np.array([
    tuple(head.matrix_world @ v.co)
    for v in head.data.vertices
])

center = Vector(
    ((coords.min(axis=0) + coords.max(axis=0))/2).tolist()
)

def area(name, offset, energy, color, size):

    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.color = color
    data.shape = "DISK"
    data.size = size

    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)

    obj.location = center + Vector(offset)

    obj.rotation_euler = (
        center - obj.location
    ).to_track_quat("-Z", "Y").to_euler()

    return obj

area(
    "019B Key",
    (-.65, -.9, .65),
    42,
    (1, .94, .89),
    .65
)

area(
    "019B Fill",
    (.7, -.8, .15),
    12,
    (.84, .91, 1),
    .9
)

area(
    "019B Rim",
    (.4, .6, .5),
    24,
    (.78, .88, 1),
    .5
)

scene.view_settings.view_transform = "Standard"
scene.view_settings.exposure = -.15
scene.view_settings.gamma = 1.0

camera = bpy.data.objects.get("018B Review")

if camera is None:
    raise RuntimeError("Review camera missing")

scene.camera = camera

camera.data.type = "ORTHO"
camera.data.ortho_scale = .37

def angle_camera(angle):

    a = radians(angle)

    camera.location = center + Vector(
        (sin(a), -cos(a), 0)
    ) * 2

    camera.rotation_euler = (
        center-camera.location
    ).to_track_quat("-Z", "Y").to_euler()

scene.render.resolution_x = 1000
scene.render.resolution_y = 1100
scene.render.resolution_percentage = 100

scene.render.image_settings.file_format = "PNG"

def render(name, style, angle=0):

    apply_style(style)
    angle_camera(angle)

    path = output.parent / f"019B_{name}.png"

    scene.render.filepath = str(path)

    bpy.ops.render.render(write_still=True)

    if not path.exists():
        raise RuntimeError("Render missing")

    print("RENDER:", path, flush=True)

render("00_Original", "Original")
render("01_Soft", "Soft")
render("02_Premium", "Premium")
render("03_Divine", "Divine")
render("04_Premium_45", "Premium", 45)
render("05_Premium_Profile", "Premium", 90)

apply_style("Premium")
angle_camera(0)

for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":

            space = area.spaces.active

            space.camera = camera
            space.region_3d.view_perspective = "CAMERA"
            space.region_3d.view_camera_zoom = 25

            space.overlay.show_overlays = False

            space.shading.type = "RENDERED"

note = bpy.data.texts.new("019B | Anime Shader")

note.write(
    "019B Anime Toon material experiment.\n"
    "Original materials retained with fake users.\n"
    "Geometry and UVs preserved.\n"
    "Shader to RGB requires Eevee.\n"
    "Unity shader translation is pending.\n"
)

bpy.ops.wm.save_as_mainfile(
    filepath=str(output)
)

report = {
    "source": str(source),
    "output": str(output),
    "hair_objects": len(hair_objects),
    "skin_materials": sorted(skin_materials),
    "hair_materials": sorted(hair_materials),
    "material_slots": len(slots),
    "shader": "Eevee Shader to RGB hybrid",
    "geometry_changed": False,
    "unity_validated": False
}

(output.parent / "019B_Audit.json").write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print("PASS: Anime shaders created")
print("PASS: Six comparison renders")
print("PASS: Original materials retained")
print("OUTPUT:", output)
