import bpy
import sys
import math
import json
from pathlib import Path
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
folder = Path(args[0])
source = Path(bpy.data.filepath)

variants = {
    "A_Sweet": {
        "width": 1.035,
        "height": 0.91,
        "tilt": 3.0,
        "brow_drop": 0.0015,
    },
    "B_Premium": {
        "width": 1.065,
        "height": 0.82,
        "tilt": 6.0,
        "brow_drop": 0.0025,
    },
    "C_Divine": {
        "width": 1.085,
        "height": 0.75,
        "tilt": 9.0,
        "brow_drop": 0.0030,
    },
}

def center(obj):
    points = [
        obj.matrix_world @ Vector(p)
        for p in obj.bound_box
    ]
    return Vector([
        (min(p[i] for p in points) +
         max(p[i] for p in points)) / 2
        for i in range(3)
    ])

def orbital_objects():
    return [
        o for o in bpy.context.scene.objects
        if o.type == "MESH"
        and any(
            "Orbital anatomy" in c.name
            for c in o.users_collection
        )
    ]

def transform_point(p, pivot, side, cfg):
    q = p - pivot

    x = q.x * cfg["width"]
    z = q.z * cfg["height"]

    angle = math.radians(cfg["tilt"]) * side

    return Vector((
        pivot.x + x * math.cos(angle)
        - z * math.sin(angle),
        p.y,
        pivot.z + x * math.sin(angle)
        + z * math.cos(angle),
    ))

def transform_mesh(obj, operation):
    matrix = obj.matrix_world.copy()
    inverse = matrix.inverted()

    if obj.data.users > 1:
        obj.data = obj.data.copy()

    keys = obj.data.shape_keys

    if keys:
        for key in keys.key_blocks:
            for v in key.data:
                v.co = inverse @ operation(matrix @ v.co)
    else:
        for v in obj.data.vertices:
            v.co = inverse @ operation(matrix @ v.co)

    obj.data.update()

report = {}

for name, cfg in variants.items():

    bpy.ops.wm.open_mainfile(filepath=str(source))
    bpy.context.view_layer.update()

    objects = orbital_objects()

    if len(objects) != 20:
        raise RuntimeError(
            f"Expected 20 orbital objects, got {len(objects)}"
        )

    irises = [
        o for o in objects
        if o.name.startswith("Iris")
    ]

    if len(irises) != 2:
        raise RuntimeError("Two irises required")

    pivots = {
        -1: center(min(irises, key=lambda o: center(o).x)),
         1: center(max(irises, key=lambda o: center(o).x)),
    }

    modified = []

    for obj in objects:

        side = -1 if center(obj).x < 0 else 1
        pivot = pivots[side]

        if obj.name.startswith("Brow"):

            def operation(p):
                return p + Vector((
                    0, 0, -cfg["brow_drop"]
                ))

        else:

            def operation(p):
                return transform_point(
                    p, pivot, side, cfg
                )

        transform_mesh(obj, operation)
        modified.append(obj.name)

    bpy.context.view_layer.update()

    scene = bpy.context.scene
    scene["AETHRYX_Order"] = "022B"
    scene["AETHRYX_Variant"] = name

    target = folder / f"Niki_Master_022B_{name}.blend"

    bpy.ops.wm.save_as_mainfile(
        filepath=str(target)
    )

    if scene.camera:
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.render.filepath = str(
            folder / f"022B_{name}.png"
        )
        bpy.ops.render.render(write_still=True)

    report[name] = {
        "model": str(target),
        "modified": modified,
        "parameters": cfg,
        "shape_keys_preserved": True,
    }

    print("COMPLETED:", name, flush=True)

(folder / "022B_Report.json").write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print("022B COMPLETE", flush=True)
