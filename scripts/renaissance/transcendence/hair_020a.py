"""020A: experimental hair cross-section refinement."""

import bpy
import numpy as np
import sys
import json

from pathlib import Path
from mathutils import Vector
from math import sin, cos, radians

output = Path(sys.argv[-1]).resolve()
source = Path(bpy.data.filepath).resolve()

if output == source or output.exists():
    raise RuntimeError("Master protection")

scene = bpy.context.scene

ctrl = bpy.data.objects["00 | ANIME HD"]

ctrl["Variante"] = 3
ctrl["Facial018"] = 1
ctrl["Orbital018"] = 0
ctrl["Parpadeo"] = 0.0

ctrl.update_tag()
bpy.context.view_layer.update()

def read_coords(data):
    p = np.empty((len(data), 3), dtype="f")
    data.foreach_get("co", p.ravel())
    return p.astype(float)

def write_coords(data, p):
    if not np.isfinite(p).all():
        raise RuntimeError("Invalid coordinates")

    data.foreach_set(
        "co",
        np.ascontiguousarray(
            p, dtype="f"
        ).ravel()
    )

def is_hair(o):

    names = " ".join(
        [o.name] +
        [c.name for c in o.users_collection]
    ).lower()

    return any(
        word in names
        for word in (
            "hair", "cabello", "bang",
            "fringe", "silk", "strand",
            "ribbon", "mechon"
        )
    )

hair_objects = [
    o for o in scene.objects
    if o.type == "MESH" and is_hair(o)
]

if not hair_objects:
    raise RuntimeError("No hair meshes identified")

print("HAIR MESHES:", len(hair_objects))

ctrl["Hair020"] = 0

ctrl.id_properties_ui("Hair020").update(
    min=0,
    max=3,
    description="0 Original, 1 Silk, 2 Celestial, 3 Divine"
)

audit = []
skipped = []

styles = [
    ("Silk", .12),
    ("Celestial", .23),
    ("Divine", .34)
]

for o in hair_objects:

    if len(o.data.vertices) < 32:
        skipped.append(o.name)
        continue

    if o.data.users > 1:
        skipped.append(o.name + ": shared mesh")
        continue

    p = read_coords(o.data.vertices)

    if not np.isfinite(p).all():
        skipped.append(o.name + ": invalid coordinates")
        continue

    center = p.mean(axis=0)
    centered = p - center

    covariance = centered.T @ centered

    values, vectors = np.linalg.eigh(covariance)

    # Only process elongated mesh components.
    if values[-1] < 2.5 * max(values[-2], 1e-12):
        skipped.append(o.name + ": broad component")
        continue

    axis = vectors[:, -1]

    longitudinal = centered @ axis

    low = float(longitudinal.min())
    high = float(longitudinal.max())

    length = high - low

    if length < 1e-6:
        skipped.append(o.name)
        continue

    t = (longitudinal-low)/length

    # Estimate a curved centerline using local sections.
    sections = np.linspace(0, 1, 25)
    spine = []

    for position in sections:

        distance = np.abs(t-position)

        count = max(
            6,
            min(64, len(p)//20)
        )

        indices = np.argsort(distance)[:count]

        spine.append(
            p[indices].mean(axis=0)
        )

    spine = np.asarray(spine)

    local_center = np.column_stack([
        np.interp(t, sections, spine[:, i])
        for i in range(3)
    ])

    radial = p-local_center

    # Preserve longitudinal position.
    radial -= np.outer(radial @ axis, axis)

    # Protect both ends of each existing strand.
    envelope = np.sin(np.pi*t)**0.75

    if o.data.shape_keys is None:
        o.shape_key_add(name="Basis")

    basis = o.data.shape_keys.key_blocks[0]

    base = read_coords(basis.data)

    for index, (name, strength) in enumerate(
        styles, start=1
    ):

        delta = (
            -radial
            * envelope[:, None]
            * strength
        )

        # Limit deformation to avoid extreme collapse.
        world_delta = delta @ np.array(
            o.matrix_world.to_3x3()
        ).T

        maximum = float(
            np.linalg.norm(
                world_delta, axis=1
            ).max()
        )

        if maximum > .008:
            delta *= .008/maximum

        key = o.shape_key_add(
            name="020A Hair " + name,
            from_mix=False
        )

        key.relative_key = basis

        write_coords(
            key.data,
            base + delta
        )

        driver = key.driver_add("value").driver
        driver.type = "SCRIPTED"

        var = driver.variables.new()
        var.name = "choice"
        var.type = "SINGLE_PROP"

        var.targets[0].id = ctrl
        var.targets[0].data_path = '["Hair020"]'

        driver.expression = (
            f"1.0 if choice == {index} else 0.0"
        )

    audit.append({
        "object": o.name,
        "vertices": len(p),
        "variants": 3
    })

    print("REFINED:", o.name)

if not audit:
    raise RuntimeError(
        "No suitable individual strands found. "
        "Automatic geometry modification stopped."
    )

# Copy materials before making artistic changes.
hair_materials = set()

for o in scene.objects:
    if o.type in {"MESH", "CURVE"} and is_hair(o):
        for slot in o.material_slots:
            if slot.material:
                hair_materials.add(slot.material.name)

head = next(
    o for o in scene.objects
    if o.type == "MESH"
    and o.name.startswith("Head")
)

skin_materials = {
    slot.material.name
    for slot in head.material_slots
    if slot.material
}

copies = {}

for name in sorted(hair_materials | skin_materials):

    original = bpy.data.materials.get(name)

    if not original or not original.node_tree:
        continue

    original.use_fake_user = True

    material = original.copy()
    material.name = "020A_" + name

    copies[name] = material

    tree = material.node_tree

    for node in tree.nodes:

        if node.type == "BSDF_PRINCIPLED":

            adjustments = (
                {
                    "Roughness": .60,
                    "Specular IOR Level": .12,
                    "Coat Weight": .0,
                    "Metallic": .0
                }
                if name in hair_materials
                else {
                    "Roughness": .62,
                    "Specular IOR Level": .14
                }
            )

            for socket_name, value in adjustments.items():

                socket = node.inputs.get(socket_name)

                if socket is None:
                    continue

                if socket.is_linked:
                    continue

                try:
                    socket.driver_remove(
                        "default_value"
                    )
                except (RuntimeError, TypeError):
                    pass

                socket.default_value = value

        if (
            node.type == "VALTORGB"
            and node.label == "Anime shadow bands"
        ):

            node.color_ramp.interpolation = "EASE"

            for element in node.color_ramp.elements:

                color = element.color

                # Lift and neutralize harsh shadows.
                amount = (
                    .34 if name in hair_materials
                    else .48
                )

                element.color = (
                    color[0]*(1-amount)+amount,
                    color[1]*(1-amount)+amount,
                    color[2]*(1-amount)+amount,
                    1
                )

        if (
            node.type == "MIX_SHADER"
            and node.label == "Anime hybrid"
        ):

            node.inputs[0].default_value = (
                .90 if name in hair_materials
                else .72
            )

slots = []

for o in scene.objects:

    if o.type not in {"MESH", "CURVE"}:
        continue

    for index, slot in enumerate(o.material_slots):

        if slot.material and slot.material.name in copies:

            slots.append((
                o,
                index,
                slot.material,
                copies[slot.material.name]
            ))

def set_materials(refined):

    for o, index, original, modified in slots:

        o.material_slots[index].link = "OBJECT"

        o.material_slots[index].material = (
            modified if refined else original
        )

# Avoid the overly warm 019B illumination.
for o in scene.objects:

    if o.type != "LIGHT":
        continue

    if o.name.startswith("019B Key"):
        o.data.color = (1.0, .98, .96)
        o.data.energy = 32

    elif o.name.startswith("019B Fill"):
        o.data.color = (.94, .97, 1.0)
        o.data.energy = 18

    elif o.name.startswith("019B Rim"):
        o.data.color = (.88, .94, 1.0)
        o.data.energy = 20

scene.view_settings.view_transform = "AgX"
scene.view_settings.exposure = 0.0

camera = bpy.data.objects.get("018B Review")

if camera is None:
    raise RuntimeError("Review camera missing")

scene.camera = camera

p = read_coords(head.data.vertices)

matrix = np.array(head.matrix_world)

world = (
    p @ matrix[:3,:3].T
    + matrix[:3,3]
)

center = Vector(
    ((world.min(axis=0)+world.max(axis=0))/2).tolist()
)

def angle_camera(angle):

    a = radians(angle)

    camera.location = center + Vector(
        (sin(a), -cos(a), 0)
    )*2

    camera.rotation_euler = (
        center-camera.location
    ).to_track_quat("-Z", "Y").to_euler()

    camera.data.type = "ORTHO"
    camera.data.ortho_scale = .37

scene.render.resolution_x = 1000
scene.render.resolution_y = 1100
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"

def apply_style(choice, refined=True):

    ctrl["Hair020"] = choice

    set_materials(refined)

    ctrl.update_tag()
    bpy.context.view_layer.update()

def render(name, choice, angle=0, refined=True):

    apply_style(choice, refined)

    angle_camera(angle)

    path = output.parent / f"020A_{name}.png"

    scene.render.filepath = str(path)

    bpy.ops.render.render(write_still=True)

    if not path.exists():
        raise RuntimeError("Missing render")

    print("RENDER:", path, flush=True)

apply_style(2)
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

bpy.ops.wm.save_as_mainfile(
    filepath=str(output)
)

render("00_Original", 0, refined=False)
render("01_Silk", 1)
render("02_Celestial", 2)
render("03_Divine", 3)
render("04_Celestial_45", 2, 45)
render("05_Celestial_Profile", 2, 90)

report = {
    "source": str(source),
    "output": str(output),
    "refined_meshes": audit,
    "skipped_meshes": skipped,
    "material_copies": len(copies),
    "topology_preserved": True,
    "uv_preserved": True,
    "artistic_validation": "pending",
    "unity_validation": "pending"
}

(output.parent / "020A_Audit.json").write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print("REFINED MESHES:", len(audit))
print("SKIPPED MESHES:", len(skipped))
print("PASS: Reversible geometry variants")
print("PASS: Six comparison renders")
print("OUTPUT:", output)
