import bpy
import numpy as np
import sys
import json

from pathlib import Path
from mathutils import Vector
from math import sin, cos, radians

output = Path(sys.argv[-1]).resolve()
source = Path(bpy.data.filepath).resolve()

assert output != source
assert not output.exists()

scene = bpy.context.scene

ctrl = bpy.data.objects["00 | ANIME HD"]

head = next(
    o for o in scene.objects
    if o.type == "MESH"
    and o.name.startswith("Head")
)

def coords(data):
    p = np.empty((len(data), 3), dtype=np.float32)
    data.foreach_get("co", p.ravel())
    return p.astype(float)

def write(data, p):
    if not np.isfinite(p).all():
        raise RuntimeError("Invalid geometry")

    data.foreach_set(
        "co",
        np.ascontiguousarray(
            p, dtype=np.float32
        ).ravel()
    )

def world_coords(o, data):

    matrix = np.array(o.matrix_world)

    return (
        coords(data) @ matrix[:3,:3].T
        + matrix[:3,3]
    )

def local_coords(o, p):

    matrix = np.array(
        o.matrix_world.inverted()
    )

    return (
        p @ matrix[:3,:3].T
        + matrix[:3,3]
    )

p = world_coords(
    head, head.data.vertices
)

lo = p.min(axis=0)
hi = p.max(axis=0)

center = (lo + hi)/2
size = hi-lo

if np.any(size < 1e-5):
    raise RuntimeError("Invalid head bounds")

print("HEAD:", head.name)
print("BOUNDS:", lo, hi)

def object_names(o):

    return " ".join(
        [o.name] +
        [c.name for c in o.users_collection]
    ).lower()

def face_component(o):

    if o == head:
        return True

    name = object_names(o)

    excluded = (
        "hair", "bang", "strand",
        "earring", "pendant", "jewel",
        "necklace", "body", "cabello"
    )

    if any(k in name for k in excluded):
        return False

    included = (
        "orbital", "eyelid", "eyelash",
        "iris", "sclera", "pupil",
        "brow", "eye", "lip", "mouth",
        "nose", "cornea", "facial",
        "tear", "lash"
    )

    return any(k in name for k in included)

targets = []

for o in scene.objects:

    if o.type != "MESH":
        continue

    if not face_component(o):
        continue

    if o.data.users > 1:
        continue

    w = world_coords(
        o, o.data.vertices
    )

    if not len(w):
        continue

    if (
        w[:,2].min() < lo[2]-.025
        or w[:,2].max() > hi[2]+.025
    ):
        continue

    targets.append(o)

print("FACIAL TARGETS:", len(targets))

# A continuous deformation field is applied
# to every selected facial component.
# This reduces gaps between separate meshes.

def gaussian(x, center, width):
    return np.exp(
        -((x-center)/width)**2
    )

def deform(w, strength):

    q = w.copy()

    x = (w[:,0]-center[0])/size[0]
    z = (w[:,2]-lo[2])/size[2]

    # Soften the lower jaw and chin.
    jaw = gaussian(z, .16, .13)
    cheeks = gaussian(z, .37, .16)

    q[:,0] += (
        x * size[0]
        * (.11*jaw + .025*cheeks)
        * strength
    )

    chin = (
        gaussian(z, .035, .09)
        * gaussian(x, 0, .25)
    )

    q[:,2] += (
        size[2] * .025
        * chin * strength
    )

    # Narrow the vertical orbital opening.
    eye_z = .59

    eye_region = (
        gaussian(z, eye_z, .115)
        * gaussian(np.abs(x), .24, .17)
    )

    q[:,2] -= (
        (z-eye_z)
        * size[2]
        * eye_region
        * .23
        * strength
    )

    # Subtle lift of outer orbital corners.
    outer = (
        gaussian(np.abs(x), .38, .12)
        * gaussian(z, eye_z, .10)
    )

    q[:,2] += (
        size[2] * .012
        * outer * strength
    )

    return q

# Preserve the original meshes and shape keys.
# Every existing shape key is transformed
# consistently within the new master.

original_geometry = {}

for o in targets:

    keys = o.data.shape_keys

    if keys:
        blocks = list(keys.key_blocks)

        original_geometry[o.name] = [
            (k.data, world_coords(o, k.data))
            for k in blocks
        ]
    else:
        original_geometry[o.name] = [
            (
                o.data.vertices,
                world_coords(o, o.data.vertices)
            )
        ]

def set_geometry(strength):

    for o in targets:

        for data, original in original_geometry[o.name]:

            result = deform(
                original, strength
            )

            write(
                data,
                local_coords(o, result)
            )

        o.data.update()
        o.update_tag()

    bpy.context.view_layer.update()

# Restore original jewelry materials when
# they were accidentally included in 020A.

restored = []

for o in scene.objects:

    if o.type not in {"MESH", "CURVE"}:
        continue

    name = object_names(o)

    jewelry = any(
        word in name
        for word in (
            "gold", "jewel", "hamsa",
            "earring", "pendant", "bracelet",
            "necklace", "metal", "amulet"
        )
    )

    for slot in o.material_slots:

        mat = slot.material

        if not mat:
            continue

        material_name = mat.name.lower()

        gold = any(
            word in material_name
            for word in (
                "gold", "jewel", "metal",
                "brass", "oro"
            )
        )

        if not (jewelry or gold):
            continue

        if mat.name.startswith("020A_"):

            old = bpy.data.materials.get(
                mat.name[5:]
            )

            if old:
                slot.link = "OBJECT"
                slot.material = old
                restored.append(o.name)

# Material refinement without replacing UV maps.
hair_names = set()

for o in scene.objects:

    if o.type not in {"MESH", "CURVE"}:
        continue

    name = object_names(o)

    if any(
        k in name
        for k in (
            "hair", "bang", "strand",
            "fringe", "cabello"
        )
    ):

        for slot in o.material_slots:

            if slot.material:
                hair_names.add(slot.material.name)

skin_names = {
    slot.material.name
    for slot in head.material_slots
    if slot.material
}

material_changes = []

for name in sorted(hair_names | skin_names):

    mat = bpy.data.materials.get(name)

    if not mat or not mat.node_tree:
        continue

    if any(
        k in name.lower()
        for k in (
            "gold", "metal", "jewel",
            "hamsa", "eye", "iris"
        )
    ):
        continue

    tree = mat.node_tree
    hair = name in hair_names

    for node in list(tree.nodes):

        if node.type != "BSDF_PRINCIPLED":
            continue

        base = node.inputs.get("Base Color")

        if base and base.is_linked:

            upstream = base.links[0].from_socket

            hue = tree.nodes.new(
                "ShaderNodeHueSaturation"
            )

            hue.label = "021A Anime palette"

            hue.inputs["Saturation"].default_value = (
                .82 if hair else .94
            )

            hue.inputs["Value"].default_value = (
                1.12 if hair else 1.04
            )

            hue.location = (
                node.location.x-230,
                node.location.y-120
            )

            tree.links.new(
                upstream, hue.inputs["Color"]
            )

            tree.links.new(
                hue.outputs["Color"], base
            )

        for key, value in {
            "Roughness": .66 if hair else .58,
            "Specular IOR Level": .09 if hair else .15,
            "Coat Weight": 0.0
        }.items():

            socket = node.inputs.get(key)

            if socket and not socket.is_linked:

                try:
                    socket.driver_remove(
                        "default_value"
                    )
                except (RuntimeError, TypeError):
                    pass

                socket.default_value = value

        material_changes.append(name)

# Neutral review studio.

for o in scene.objects:

    if o.type == "LIGHT":
        o.hide_render = True

collection = bpy.data.collections.new(
    "021A | Anime Soul Studio"
)

scene.collection.children.link(collection)

target = Vector(center.tolist())

def area_light(name, offset, energy, color, size):

    data = bpy.data.lights.new(
        name, "AREA"
    )

    data.energy = energy
    data.color = color
    data.shape = "DISK"
    data.size = size

    obj = bpy.data.objects.new(
        name, data
    )

    collection.objects.link(obj)

    obj.location = target + Vector(offset)

    obj.rotation_euler = (
        target-obj.location
    ).to_track_quat("-Z", "Y").to_euler()

    return obj

area_light(
    "021A Soft Key",
    (-.55,-.9,.65),
    65, (1,.97,.94), .8
)

area_light(
    "021A Soft Fill",
    (.6,-.8,.2),
    45, (.94,.97,1), 1.0
)

area_light(
    "021A Hair Rim",
    (.1,.65,.6),
    40, (1,.95,.98), .7
)

scene.view_settings.view_transform = "AgX"
scene.view_settings.exposure = 0

camera = bpy.data.objects.get(
    "018B Review"
)

if not camera:
    raise RuntimeError("Review camera missing")

scene.camera = camera

def camera_angle(angle):

    a = radians(angle)

    camera.location = target + Vector(
        (sin(a), -cos(a), 0)
    )*2

    camera.rotation_euler = (
        target-camera.location
    ).to_track_quat("-Z","Y").to_euler()

    camera.data.type = "ORTHO"
    camera.data.ortho_scale = .37

scene.render.resolution_x = 1000
scene.render.resolution_y = 1100
scene.render.resolution_percentage = 100

scene.render.image_settings.file_format = "PNG"

def render(name, strength, angle):

    set_geometry(strength)
    camera_angle(angle)

    path = output.parent / (
        "021A_" + name + ".png"
    )

    scene.render.filepath = str(path)

    bpy.ops.render.render(
        write_still=True
    )

    print("RENDER:", path, flush=True)

render("00_Control", 0, 0)
render("01_Soft", .7, 0)
render("02_AnimeSoul", 1.35, 0)
render("03_Divine", 1.9, 0)
render("04_AnimeSoul_45", 1.35, 45)
render("05_AnimeSoul_Profile", 1.35, 90)

set_geometry(1.35)
camera_angle(0)

for screen in bpy.data.screens:

    for area in screen.areas:

        if area.type != "VIEW_3D":
            continue

        space = area.spaces.active

        space.camera = camera
        space.region_3d.view_perspective = "CAMERA"
        space.region_3d.view_camera_zoom = 15

        space.overlay.show_overlays = False

        space.shading.type = "MATERIAL"

        space.shading.use_scene_lights = True

ctrl["AnimeSoul021"] = 1.35

bpy.ops.wm.save_as_mainfile(
    filepath=str(output)
)

report = {
    "source": str(source),
    "output": str(output),
    "facial_components": [
        o.name for o in targets
    ],
    "materials_refined": sorted(
        set(material_changes)
    ),
    "jewelry_restored": sorted(
        set(restored)
    ),
    "artistic_validation": "pending",
    "rig_validation": "pending"
}

(output.parent / "021A_Audit.json").write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print("FACIAL COMPONENTS:", len(targets))
print("RESTORED JEWELRY:", len(restored))
print("OUTPUT:", output)
