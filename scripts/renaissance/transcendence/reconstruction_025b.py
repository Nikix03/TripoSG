import bpy
import math
import sys
import json
import random

from pathlib import Path
from mathutils import Vector
from math import sin, cos, pi

output = Path(sys.argv[-1]).resolve()
source = Path(bpy.data.filepath).resolve()

assert output != source
assert not output.exists()

scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"

random.seed(2502)

# Verified source geometry:
# Head: 40000 vertices.
# Hair crown: HD_Silk.
# Front direction: negative Y.
# Head top: Z 1.778.
# Hair roots: approximately Z 1.78.

head = next(
    o for o in scene.objects
    if o.type == "MESH"
    and o.name.startswith("Head")
)

hair = [
    o for o in scene.objects
    if o.type in {"MESH", "CURVE", "SURFACE", "CURVES"}
    and (
        any(
            s.material
            and s.material.name.startswith("HD_Silk")
            for s in o.material_slots
        )
        or o.name.startswith((
            "Crown", "Curtain", "Wave ",
            "Accent", "Side cascade",
            "Rear wave", "Flyaway", "Back veil"
        ))
    )
]

print("HAIR OBJECTS:", len(hair), flush=True)

for o in hair:
    print("HAIR:", o.name, o.type, flush=True)


if not hair:
    raise RuntimeError("HD_Silk hair not found")

def linear(c):
    return (
        c / 12.92 if c <= .04045
        else ((c + .055) / 1.055)**2.4
    )

def color(hexcode):
    h = hexcode.lstrip("#")
    return tuple(
        linear(int(h[i:i+2], 16)/255)
        for i in (0, 2, 4)
    ) + (1.0,)

def material(name, base, roughness=.58):

    mat = bpy.data.materials.new(name)
    mat.use_nodes = True

    shader = mat.node_tree.nodes.get(
        "Principled BSDF"
    )

    shader.inputs["Base Color"].default_value = (
        color(base)
    )

    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = 0

    shader.inputs["Specular IOR Level"].default_value = .18

    return mat

# -------------------------------------------------
# 1. NEW SKIN MATERIAL
# -------------------------------------------------

skin = material(
    "025B | Porcelain Anime Skin",
    "F8D8CA",
    .64
)

shader = skin.node_tree.nodes.get(
    "Principled BSDF"
)

shader.inputs["Subsurface Weight"].default_value = .035

skin_targets = [
    o for o in scene.objects
    if o.type == "MESH"
    and (
        o.name.startswith("Head")
        or o.name.startswith("Anatomy")
        or o.name == "Ear"
        or o.name.startswith("Ear.")
    )
]

for o in skin_targets:
    for slot in o.material_slots:
        if slot.material and slot.material.name in {
            "HD_Peach", "HD_Skin", "Skin"
        }:
            slot.link = "OBJECT"
            slot.material = skin

# -------------------------------------------------
# 2. HAIR GRADIENT MATERIALS
# -------------------------------------------------

def hair_material(name, tip, blond):

    mat = material(name, blond, .58)

    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links

    shader = nodes.get("Principled BSDF")

    geometry = nodes.new("ShaderNodeNewGeometry")
    separate = nodes.new("ShaderNodeSeparateXYZ")

    links.new(
        geometry.outputs["Position"],
        separate.inputs[0]
    )

    remap = nodes.new("ShaderNodeMapRange")

    remap.inputs["From Min"].default_value = 1.08
    remap.inputs["From Max"].default_value = 1.60
    remap.clamp = True

    links.new(
        separate.outputs["Z"],
        remap.inputs["Value"]
    )

    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "EASE"

    ramp.color_ramp.elements[0].color = color(tip)
    ramp.color_ramp.elements[1].color = color(blond)

    ramp.color_ramp.elements.new(.32).color = color(tip)

    ramp.color_ramp.elements.new(.73).color = color(
        "F7D6AE"
    )

    links.new(
        remap.outputs[0],
        ramp.inputs[0]
    )

    links.new(
        ramp.outputs["Color"],
        shader.inputs["Base Color"]
    )

    shader.inputs["Specular IOR Level"].default_value = .14

    return mat

pink = hair_material(
    "025B | Blonde Rose",
    "F46BAA",
    "F4D995"
)

cyan = hair_material(
    "025B | Blonde Cyan",
    "65D9ED",
    "F6DEA2"
)

gold = hair_material(
    "025B | Champagne",
    "E9B5AC",
    "F7DDA1"
)

front = material(
    "025B | Golden Fringe",
    "F5D99B",
    .60
)

# -------------------------------------------------
# 3. PRESERVE OLD HAIR BUT HIDE REPLACED LAYERS
# -------------------------------------------------

hidden = []

replace_prefixes = (
    "Wave ",
    "Accent",
    "Side cascade",
    "Flyaway",
    "Back veil",
    "Rear wave"
)

for o in hair:

    if o.name.startswith(replace_prefixes):
        o.hide_render = True
        o.hide_set(True)
        hidden.append(o.name)

    else:
        for slot in o.material_slots:
            slot.link = "OBJECT"
            slot.material = front

# -------------------------------------------------
# 4. NEW CLOSED, TAPERED HAIR RIBBONS
# -------------------------------------------------

collection = bpy.data.collections.new(
    "025B | Reconstructed Hair"
)

scene.collection.children.link(collection)

def ribbon(name, path, width, thickness, mat):

    vertices = []
    faces = []

    segments = 100
    sides = 12

    for i in range(segments + 1):

        t = i / segments
        p = Vector(path(t))

        a = Vector(path(max(0, t-.003)))
        b = Vector(path(min(1, t+.003)))

        tangent = (b-a).normalized()

        # Frame aligned to the strand, not global PCA.
        across = tangent.cross(Vector((0, 1, 0)))

        if across.length < .001:
            across = tangent.cross(Vector((1, 0, 0)))

        across.normalize()

        normal = tangent.cross(across).normalized()

        # Narrow roots and pointed ends.
        envelope = (
            .18 + .82 * sin(pi*t)**.65
        ) * max(.008, (1-t)**.55)

        if i == segments:
            envelope = .001

        w = width * envelope
        d = thickness * envelope

        for j in range(sides):

            angle = 2*pi*j/sides

            v = (
                p
                + across * (cos(angle)*w)
                + normal * (sin(angle)*d)
            )

            vertices.append(tuple(v))

    for i in range(segments):
        for j in range(sides):

            k = (j+1) % sides

            faces.append((
                i*sides+j,
                i*sides+k,
                (i+1)*sides+k,
                (i+1)*sides+j
            ))

    faces.append(tuple(reversed(range(sides))))

    faces.append(tuple(
        segments*sides+j
        for j in range(sides)
    ))

    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)

    mesh.materials.append(mat)

    for poly in mesh.polygons:
        poly.use_smooth = True

    # Longitudinal UVs for future texture painting.
    uv = mesh.uv_layers.new(name="HairUV")

    for poly in mesh.polygons:
        for loop_index in poly.loop_indices:

            vertex = mesh.loops[loop_index].vertex_index

            uv.data[loop_index].uv = (
                (vertex % sides) / sides,
                (vertex // sides) / segments
            )

    return obj

# Main rear hair.
# New layered silhouette with varying lengths.

created = []

for side in (-1, 1):

    for layer in range(3):

        for i in range(10):

            f = i / 9
            phase = random.uniform(-.5, .5)
            length = random.uniform(.56, .69)

            root_x = side * (.012 + f*.075)
            end_x = side * (.025 + f*.195)

            def path(
                t,
                side=side,
                layer=layer,
                f=f,
                phase=phase,
                length=length,
                root_x=root_x,
                end_x=end_x
            ):

                spread = t**.65

                x = (
                    root_x*(1-spread)
                    + end_x*spread
                    + side*.021*sin(
                        3.1*pi*t+phase
                    )*t
                )

                y = (
                    .065
                    + .035*layer
                    + .085*sin(pi*t*.85)
                    + .018*cos(3*pi*t+phase)*t
                )

                z = (
                    1.766
                    - length*t
                    - .012*layer
                )

                return x, y, z

            mat = (
                cyan if i in (2, 6)
                else pink if i % 3 != 0
                else gold
            )

            obj = ribbon(
                f"025B Rear {side} {layer} {i}",
                path,
                .018 + random.uniform(0,.009),
                .0045,
                mat
            )

            created.append(obj.name)

# Side hair, framing the shoulders.
# Kept behind the front surface of the body.

for side in (-1, 1):

    for i in range(8):

        phase = i*.22

        def path(t, side=side, i=i, phase=phase):

            x = side * (
                .075
                + .145*sin(t*pi*.58)
                + .022*sin(3*pi*t+phase)*t
                + .004*i
            )

            y = (
                .025
                + .015*i
                + .028*sin(2*pi*t+phase)
            )

            z = (
                1.745
                - (.54+.012*i)*t
            )

            return x, y, z

        obj = ribbon(
            f"025B Side {side} {i}",
            path,
            .019,
            .0035,
            cyan if i in (2, 5) else pink
        )

        created.append(obj.name)

# -------------------------------------------------
# 5. CLEAN PORTRAIT STUDIO
# -------------------------------------------------

for o in scene.objects:
    if o.type == "LIGHT":
        o.hide_render = True

target = Vector((0, 0, 1.56))

def area(name, offset, energy, size):

    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.shape = "DISK"
    data.size = size
    data.color = (1.0, 1.0, 1.0)

    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)

    obj.location = target + Vector(offset)

    obj.rotation_euler = (
        target-obj.location
    ).to_track_quat("-Z","Y").to_euler()

area("025B Key", (-.7,-1.1,.8), 65, 1.0)
area("025B Fill", (.7,-.8,.2), 40, 1.0)
area("025B Rim", (.3,.7,.6), 45, .8)

world = bpy.data.worlds.new("025B Studio World")
world.use_nodes = True

world.node_tree.nodes["Background"].inputs[
    "Color"
].default_value = (.25,.25,.25,1)

world.node_tree.nodes["Background"].inputs[
    "Strength"
].default_value = .35

scene.world = world

scene.view_settings.view_transform = "AgX"
scene.view_settings.exposure = .15

camera_data = bpy.data.cameras.new("025B Review")
camera = bpy.data.objects.new(
    "025B Review", camera_data
)

scene.collection.objects.link(camera)
scene.camera = camera

camera_data.type = "ORTHO"

def camera_view(angle, full=False):

    a = math.radians(angle)

    focus = (
        Vector((0,0,.9))
        if full else Vector((0,0,1.49))
    )

    camera.location = focus + Vector((
        sin(a)*3,
        -cos(a)*3,
        .04
    ))

    camera.rotation_euler = (
        focus-camera.location
    ).to_track_quat("-Z","Y").to_euler()

    camera_data.ortho_scale = (
        1.95 if full else .76
    )

scene.render.resolution_x = 1100
scene.render.resolution_y = 1400
scene.render.resolution_percentage = 100

scene.render.image_settings.file_format = "PNG"

camera_view(0)

for screen in bpy.data.screens:
    for area in screen.areas:

        if area.type == "VIEW_3D":

            space = area.spaces.active
            space.camera = camera
            space.region_3d.view_perspective = "CAMERA"
            space.overlay.show_overlays = False
            space.shading.type = "MATERIAL"

bpy.ops.wm.save_as_mainfile(
    filepath=str(output)
)

for name, angle, full in (
    ("Front", 0, False),
    ("ThreeQuarter", 45, False),
    ("Back", 180, False),
    ("FullBody", 0, True)
):

    camera_view(angle, full)

    scene.render.filepath = str(
        output.parent / f"025B_{name}.png"
    )

    bpy.ops.render.render(write_still=True)

    print("RENDER:", name, flush=True)

report = {
    "source": str(source),
    "output": str(output),
    "original_hair_detected": len(hair),
    "original_layers_hidden": hidden,
    "new_hair_meshes": created,
    "new_hair_count": len(created),
    "face_geometry_modified": False,
    "skin_material_rebuilt": True,
    "artistic_validation": "pending",
    "rig_validation": "pending"
}

(output.parent / "025B_Report.json").write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print("NEW HAIR MESHES:", len(created))
print("OLD LAYERS HIDDEN:", len(hidden))
print("025B COMPLETE")
