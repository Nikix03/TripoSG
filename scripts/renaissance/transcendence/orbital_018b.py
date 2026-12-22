"""018B: coordinated orbital styling and automatic visual review."""

import bpy
import numpy as np
import sys
import json
from pathlib import Path
from mathutils import Vector

output = Path(sys.argv[-1]).resolve()
source = Path(bpy.data.filepath).resolve()

if output.exists() or output == source:
    raise RuntimeError("Master protection")

scene = bpy.context.scene
ctrl = bpy.data.objects["00 | ANIME HD"]

ctrl["Variante"] = 3
ctrl["Rostro"] = 1.0
ctrl["Facial018"] = 0
ctrl["Parpadeo"] = 0.0
ctrl["VistaX"] = 1.0
ctrl["VistaY"] = 1.0
ctrl.update_tag()
bpy.context.view_layer.update()

def read_coords(data):
    p = np.empty((len(data), 3), dtype="f")
    data.foreach_get("co", p.ravel())
    return p.astype(float)

def write_coords(data, p):
    if not np.isfinite(p).all():
        raise RuntimeError("Non-finite coordinates")
    data.foreach_set(
        "co",
        np.ascontiguousarray(p, dtype="f").ravel()
    )

def world_matrix(o):
    return np.array(o.matrix_world, dtype=float)

def world_points(o, p):
    m = world_matrix(o)
    return p @ m[:3, :3].T + m[:3, 3]

def evaluated_points(o):
    graph = bpy.context.evaluated_depsgraph_get()
    evaluated = o.evaluated_get(graph)
    mesh = evaluated.to_mesh()
    try:
        if len(mesh.vertices) != len(o.data.vertices):
            raise RuntimeError(
                "Topology mismatch: " + o.name
            )
        return world_points(
            o, read_coords(mesh.vertices)
        )
    finally:
        evaluated.to_mesh_clear()

def update():
    ctrl.update_tag()
    bpy.context.view_layer.update()

orbital = [
    o for o in scene.objects
    if o.type == "MESH"
    and (
        any(c.name.startswith("02")
            for c in o.users_collection)
        or o.name.startswith("Lower lash")
    )
]

irises = [
    o for o in orbital
    if o.name.startswith("Iris")
]

if len(irises) != 2:
    raise RuntimeError(
        f"Expected two irises, found {len(irises)}"
    )

head = next(
    o for o in scene.objects
    if o.type == "MESH"
    and o.name.startswith("Head")
)

centers = {}

for o in irises:
    p = evaluated_points(o)
    center = (p.min(axis=0) + p.max(axis=0)) / 2
    side = 1 if center[0] > 0 else -1
    centers[side] = center

if len(centers) != 2:
    raise RuntimeError("Invalid bilateral eye centers")

print("ORBITAL OBJECTS:", len(orbital))

for o in orbital:
    print("  ", o.name, len(o.data.vertices))

for side, center in centers.items():
    print("EYE CENTER:", side, center.tolist())

# These are artistic experimental parameters,
# not measured values from the reference images.
styles = [
    ("Soft", 1.035, 0.94, 0.025),
    ("Premium", 1.075, 0.86, 0.055),
    ("Divine", 1.115, 0.78, 0.085),
]

# Each candidate receives a reversible additive key.
# Existing UVs, gaze keys and blink keys are retained.
def add_variant(o, name, index, delta):
    keys = o.data.shape_keys

    if keys is None:
        o.shape_key_add(name="Basis")
        keys = o.data.shape_keys

    basis = keys.key_blocks[0]
    original = read_coords(basis.data)

    inverse = np.linalg.inv(world_matrix(o))
    local = delta @ inverse[:3, :3].T

    key = o.shape_key_add(
        name=name,
        from_mix=False
    )
    key.relative_key = basis

    write_coords(key.data, original + local)

    driver = key.driver_add("value").driver
    driver.type = "SCRIPTED"

    choice = driver.variables.new()
    choice.name = "choice"
    choice.type = "SINGLE_PROP"
    choice.targets[0].id = ctrl
    choice.targets[0].data_path = '["Orbital018"]'

    blink = driver.variables.new()
    blink.name = "blink"
    blink.type = "SINGLE_PROP"
    blink.targets[0].id = ctrl
    blink.targets[0].data_path = '["Parpadeo"]'

    driver.expression = (
        f"(choice == {index}) * (1-blink)"
    )

    return float(
        np.linalg.norm(delta, axis=1).max()
    )

ctrl["Orbital018"] = 0
ctrl.id_properties_ui("Orbital018").update(
    min=0,
    max=3,
    description="0 Original, 1 Soft, 2 Premium, 3 Divine"
)

audit = []
targets = orbital + [head]

# Capture all neutral geometry before adding new keys.
neutral = {
    o.name: evaluated_points(o)
    for o in targets
}

for o in targets:
    p = neutral[o.name]

    for index, (name, sx, sz, tilt) in enumerate(
        styles, start=1
    ):
        delta = np.zeros_like(p)

        for side, center in centers.items():
            dx = p[:, 0] - center[0]
            dz = p[:, 2] - center[2]

            if o == head:
                # Smooth local influence on surrounding skin.
                dy = p[:, 1] - center[1]

                weight = np.exp(
                    -(dx / 0.038)**4
                    -(dz / 0.027)**4
                    -(dy / 0.045)**4
                )
            else:
                weight = (
                    p[:, 0] * side > 0
                ).astype(float)

            delta[:, 0] += (
                dx * (sx - 1.0) * weight
            )

            delta[:, 2] += (
                dz * (sz - 1.0)
                + side * dx * tilt
            ) * weight

        displacement = add_variant(
            o,
            "018B Orbital " + name,
            index,
            delta
        )

        audit.append({
            "object": o.name,
            "variant": name,
            "max_mm": round(
                displacement * 1000, 3
            )
        })

print("PASS: Coordinated orbital keys created")

# Reduce the hard hair highlight experimentally.
# Existing material drivers are preserved.
hair = bpy.data.materials.get("HD_Silk")

if hair and hair.node_tree:
    shader = hair.node_tree.nodes.get(
        "Principled BSDF"
    )

    if shader:
        for name, factor in (
            ("Specular IOR Level", 0.65),
            ("Roughness", 1.18)
        ):
            socket = shader.inputs.get(name)

            if socket is None:
                continue

            if socket.is_linked:
                continue

            animation = hair.node_tree.animation_data
            curve = None

            if animation:
                curve = next(
                    (
                        f for f in animation.drivers
                        if f.data_path ==
                        socket.path_from_id(
                            "default_value"
                        )
                    ),
                    None
                )

            if curve:
                expression = curve.driver.expression
                curve.driver.expression = (
                    f"min(1.0, ({expression})*{factor})"
                )
            else:
                socket.default_value = min(
                    1.0,
                    socket.default_value * factor
                )

# Automatic portrait camera.
p = neutral[head.name]
center = Vector(
    ((p.min(axis=0) + p.max(axis=0)) / 2).tolist()
)

camera_data = bpy.data.cameras.new("018B Review")
camera = bpy.data.objects.new(
    "018B Review", camera_data
)

scene.collection.objects.link(camera)

camera.data.type = "ORTHO"
camera.data.ortho_scale = 0.36

scene.camera = camera

from math import sin, cos, radians

def angle_camera(angle):
    a = radians(angle)

    camera.location = center + Vector(
        (sin(a), -cos(a), 0)
    ) * 2.0

    camera.rotation_euler = (
        center - camera.location
    ).to_track_quat("-Z", "Y").to_euler()

angle_camera(0)

scene.render.resolution_x = 900
scene.render.resolution_y = 1000
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"

if scene.render.engine == "CYCLES":
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True

def render(name, face, eyes, angle=0):
    ctrl["Facial018"] = face
    ctrl["Orbital018"] = eyes

    angle_camera(angle)
    update()

    scene.render.filepath = str(
        output.parent / ("018B_" + name + ".png")
    )

    bpy.ops.render.render(write_still=True)
    print("RENDER:", name, flush=True)

# Save the editable candidate before rendering.
ctrl["Facial018"] = 2
ctrl["Orbital018"] = 2
update()

for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            space.camera = camera
            space.region_3d.view_perspective = "CAMERA"
            space.region_3d.view_camera_zoom = 15
            space.region_3d.view_camera_offset = (0, 0)
            space.overlay.show_overlays = False
            space.shading.type = "MATERIAL"

bpy.ops.wm.save_as_mainfile(
    filepath=str(output)
)

render("00_Baseline", 0, 0)
render("01_Soft", 1, 1)
render("02_Premium", 2, 2)
render("03_Divine", 3, 3)
render("04_Premium_45", 2, 2, 45)
render("05_Premium_Profile", 2, 2, 90)

report = output.parent / "018B_Audit.json"

report.write_text(
    json.dumps({
        "source": str(source),
        "output": str(output),
        "orbital_objects": len(orbital),
        "variants": audit,
        "reference_fitting": False,
        "artistic_validation": "pending"
    }, indent=2),
    encoding="utf-8"
)

print("PASS: 018B master generated")
print("PASS: Six comparison renders generated")
print("PASS: Original UV and shape keys retained")
print("OUTPUT:", output)
