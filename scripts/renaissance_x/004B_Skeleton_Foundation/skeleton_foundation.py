import bpy
import sys
import json
from pathlib import Path
from mathutils import Vector

out = Path(sys.argv[sys.argv.index("--")+1])

scene = bpy.context.scene

original = bpy.data.objects.get("cuerpo-base")
broken = bpy.data.objects.get("Niki_Reconstructed_Body")
face = bpy.data.objects.get("Niki-Face")

if not all((original, broken, face)):
    raise RuntimeError("Required Niki objects missing")

print("RESTORING ORIGINAL BODY", flush=True)

broken.hide_render = True
broken.hide_set(True)

original.hide_render = False
original.hide_viewport = False
original.hide_set(False)

face.hide_render = False
face.hide_viewport = False
face.hide_set(False)

rigs = [
    o for o in scene.objects
    if o.type == "ARMATURE"
]

if not rigs:
    raise RuntimeError("Armature missing")

report = {
    "armatures": [],
    "meshes": []
}

for rig in rigs:

    bones = []

    for bone in rig.data.bones:

        head = rig.matrix_world @ bone.head_local
        tail = rig.matrix_world @ bone.tail_local

        bones.append({
            "name": bone.name,
            "parent": bone.parent.name if bone.parent else None,
            "head": list(head),
            "tail": list(tail),
            "length": (tail-head).length,
            "deform": bone.use_deform
        })

    report["armatures"].append({
        "name": rig.name,
        "bone_count": len(bones),
        "bones": bones
    })

    print(
        "RIG:", rig.name,
        "BONES:", len(bones),
        flush=True
    )

for obj in (original, face, broken):

    obj.data.calc_loop_triangles()

    points = [
        obj.matrix_world @ Vector(p)
        for p in obj.bound_box
    ]

    report["meshes"].append({
        "name": obj.name,
        "triangles": len(obj.data.loop_triangles),
        "min": [
            min(p[i] for p in points)
            for i in range(3)
        ],
        "max": [
            max(p[i] for p in points)
            for i in range(3)
        ],
        "vertex_groups": [
            g.name for g in obj.vertex_groups
        ],
        "shape_keys": [
            k.name
            for k in obj.data.shape_keys.key_blocks
        ] if obj.data.shape_keys else [],
        "materials": [
            m.name if m else None
            for m in obj.data.materials
        ],
        "modifiers": [
            {
                "name": m.name,
                "type": m.type
            }
            for m in obj.modifiers
        ]
    })

(out / "SKELETON_FOUNDATION.json").write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

# Preserve external textures where possible.
bpy.ops.file.pack_all()

bpy.ops.wm.save_as_mainfile(
    filepath=str(out / "Niki_Foundation.blend")
)

print("FOUNDATION SAVED", flush=True)

# Export only the recovered avatar and rig.
bpy.ops.object.select_all(action="DESELECT")

export_objects = [original, face]

for obj in (original, face):
    for mod in obj.modifiers:
        if mod.type == "ARMATURE" and mod.object:
            if mod.object not in export_objects:
                export_objects.append(mod.object)

for obj in export_objects:
    obj.hide_set(False)
    obj.select_set(True)

bpy.context.view_layer.objects.active = original

bpy.ops.export_scene.fbx(
    filepath=str(out / "Niki_Foundation.fbx"),
    use_selection=True,
    add_leaf_bones=False,
    bake_anim=False,
    path_mode="COPY",
    embed_textures=True
)

print("FBX EXPORTED", flush=True)

scene.render.image_settings.file_format = "PNG"
scene.render.resolution_percentage = 100

if scene.render.engine == "CYCLES":
    scene.cycles.samples = 24

scene.render.filepath = str(
    out / "01_RECOVERED_NIKI.png"
)

bpy.ops.render.render(write_still=True)

print("SKELETON_FOUNDATION_COMPLETE", flush=True)
