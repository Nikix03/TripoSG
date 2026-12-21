import bpy
import math
import sys
import json
from pathlib import Path
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
source = Path(args[0])
out = Path(args[1])

bpy.ops.wm.open_mainfile(filepath=str(source))

body = bpy.data.objects.get("cuerpo-base")
face = bpy.data.objects.get("Niki-Face")
rig = bpy.data.objects.get("Genesis Humanoid")

if not all((body, face, rig)):
    raise RuntimeError("Required objects missing")

meshes = [body, face]

if any(b.constraints for b in rig.pose.bones):
    raise RuntimeError("Rig constraints require manual review")

rig.data.pose_position = "REST"
bpy.context.view_layer.update()

points = [
    obj.matrix_world @ v.co
    for obj in meshes
    for v in obj.data.vertices
]

bottom = min(p.z for p in points)
top = max(p.z for p in points)
height = top - bottom

if height <= 0:
    raise RuntimeError("Invalid height")

bones = rig.data.bones

required = [
    "Hips", "Spine", "Chest", "Neck",
    "Head", "LeftUpperLeg", "LeftLowerLeg"
]

for name in required:
    if name not in bones:
        raise RuntimeError("Missing bone: " + name)

def bone_world(name):
    return rig.matrix_world @ bones[name].head_local

hip = bone_world("Hips")
neck = bone_world("Neck")
knee = bone_world("LeftLowerLeg")

cx = hip.x

# Conservative vertical proportion correction.
# Longer legs and a slightly elongated torso.

def smooth(t):
    t = max(0.0, min(1.0, t))
    return t*t*(3.0-2.0*t)

def transform(p):
    p = p.copy()

    leg = smooth(
        (p.z-bottom) / max(hip.z-bottom, 0.001)
    )

    torso = smooth(
        (p.z-hip.z) / max(neck.z-hip.z, 0.001)
    )

    p.z += height * (0.075*leg + 0.018*torso)

    return p

# Transform all facial shape keys, not only Basis.

for obj in meshes:
    world = obj.matrix_world.copy()
    inverse = world.inverted()

    if obj.data.shape_keys:
        for key in obj.data.shape_keys.key_blocks:
            for vertex in key.data:
                vertex.co = inverse @ transform(
                    world @ vertex.co
                )
    else:
        for vertex in obj.data.vertices:
            vertex.co = inverse @ transform(
                world @ vertex.co
            )

    obj.data.update()

# Transform skeleton using the same spatial mapping.

bpy.ops.object.select_all(action="DESELECT")
rig.select_set(True)
bpy.context.view_layer.objects.active = rig

world = rig.matrix_world.copy()
inverse = world.inverted()

bpy.ops.object.mode_set(mode="EDIT")

edit = rig.data.edit_bones

original = {
    b.name: (b.head.copy(), b.tail.copy(), b.use_connect)
    for b in edit
}

for b in edit:
    b.use_connect = False

for b in edit:
    head, tail, connected = original[b.name]

    b.head = inverse @ transform(world @ head)
    b.tail = inverse @ transform(world @ tail)

for b in edit:
    if original[b.name][2] and b.parent:
        if (b.head-b.parent.tail).length < 0.00001:
            b.use_connect = True

bpy.ops.object.mode_set(mode="OBJECT")

rig.data.pose_position = "POSE"

for bone in rig.pose.bones:
    bone.matrix_basis.identity()

bpy.context.view_layer.update()

# Improve presentation without replacing textures.

scene = bpy.context.scene

try:
    scene.view_settings.view_transform = "AgX"
except Exception:
    pass

scene.view_settings.exposure = -0.65
scene.view_settings.gamma = 1.0

# Preserve original textures and save independently.

bpy.ops.file.pack_all()

target = out / "Niki_Renaissance_Anatomy.blend"

bpy.ops.wm.save_as_mainfile(filepath=str(target))

report = {
    "source": str(source),
    "output": str(target),
    "stage": "002A experimental",
    "bones": len(rig.data.bones),
    "shape_keys": [
        k.name for k in face.data.shape_keys.key_blocks
    ] if face.data.shape_keys else [],
    "original_height": height,
    "leg_extension_relative": 0.075,
    "torso_extension_relative": 0.018,
    "status": "GEOMETRY_TRANSFORM_COMPLETE"
}

(out / "anatomy_report.json").write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print("ANATOMY_REBIRTH_COMPLETE", flush=True)
