import bpy
import json
import sys
from pathlib import Path
from mathutils import Vector

result = []

for o in bpy.context.scene.objects:

    if o.type not in {"MESH", "CURVE"}:
        continue

    points = [
        o.matrix_world @ Vector(p)
        for p in o.bound_box
    ]

    lo = [
        min(p[i] for p in points)
        for i in range(3)
    ]

    hi = [
        max(p[i] for p in points)
        for i in range(3)
    ]

    materials = []

    for slot in o.material_slots:

        m = slot.material

        if not m:
            continue

        nodes = []

        if m.node_tree:
            for n in m.node_tree.nodes:
                nodes.append({
                    "name": n.name,
                    "type": n.type,
                    "image": (
                        n.image.name
                        if getattr(n, "image", None)
                        else None
                    )
                })

        materials.append({
            "name": m.name,
            "nodes": nodes
        })

    keys = []

    if getattr(o.data, "shape_keys", None):
        keys = [
            k.name
            for k in o.data.shape_keys.key_blocks
        ]

    result.append({
        "name": o.name,
        "type": o.type,
        "collections": [
            c.name for c in o.users_collection
        ],
        "parent": o.parent.name if o.parent else None,
        "min": lo,
        "max": hi,
        "center": [
            (lo[i]+hi[i])/2 for i in range(3)
        ],
        "dimensions": [
            hi[i]-lo[i] for i in range(3)
        ],
        "vertices": (
            len(o.data.vertices)
            if o.type == "MESH"
            else 0
        ),
        "shape_keys": keys,
        "materials": materials
    })

path = Path(sys.argv[-1])

path.write_text(
    json.dumps({
        "source": bpy.data.filepath,
        "objects": result
    }, indent=2),
    encoding="utf-8"
)

print("OBJECTS:", len(result))
print("REPORT:", path)
