import bpy
import sys
import json
import math
from pathlib import Path
from mathutils import Vector

args = sys.argv[sys.argv.index("--")+1:]

source = Path(args[0])
out = Path(args[1])

print("=" * 65)
print("AETHRYX GENESIS 007C.1")
print("ANATOMY RECONSTRUCTION X")
print("=" * 65)

bpy.ops.wm.open_mainfile(filepath=str(source))

scene = bpy.context.scene

# --------------------------------------------------
# PHASE 1 - Locate anatomical source
# --------------------------------------------------

meshes = [
    o for o in scene.objects
    if o.type == "MESH"
    and not o.hide_render
    and o.visible_get()
]

if not meshes:
    raise RuntimeError("No visible anatomical meshes")

obj = next(
    (
        o for o in meshes
        if o.name == "Niki_Anatomy_Classification"
    ),
    None
)

if obj is None:
    matches = [
        o for o in meshes
        if "Niki_Main_Surface" in o.name
        or "Niki_Main_Surface" in o.data.name
    ]

    if len(matches) != 1:
        raise RuntimeError(
            "Cannot identify anatomical source safely"
        )

    obj = matches[0]

print("[OK] ANATOMICAL SOURCE:", obj.name)

# Preserve original file and isolate mesh data.

obj.data = obj.data.copy()
mesh = obj.data

count = len(mesh.vertices)

if count == 0:
    raise RuntimeError("Empty anatomical mesh")

# --------------------------------------------------
# PHASE 2 - Shape Key compatibility
# --------------------------------------------------

existing_keys = []
key_snapshots = {}

if mesh.shape_keys:

    if not mesh.shape_keys.use_relative:
        raise RuntimeError(
            "Absolute Shape Keys require separate handling"
        )

    basis = mesh.shape_keys.reference_key

    for block in mesh.shape_keys.key_blocks:

        existing_keys.append(block.name)

        key_snapshots[block.name] = {
            "coordinates": [
                p.co.copy() for p in block.data
            ],
            "value": float(block.value),
            "mute": bool(block.mute),
            "relative": (
                block.relative_key.name
                if block.relative_key else None
            )
        }

    print("[OK] EXISTING SHAPE KEYS:", len(existing_keys))

    for name in existing_keys:
        print("  PRESERVED:", name)

else:

    basis = obj.shape_key_add(
        name="Basis",
        from_mix=False
    )

    print("[OK] BASIS CREATED")

original = [
    p.co.copy() for p in basis.data
]

if len(original) != count:
    raise RuntimeError("Basis vertex count mismatch")

# --------------------------------------------------
# PHASE 3 - Build topology information
# --------------------------------------------------

adjacency = [set() for _ in range(count)]
edge_faces = {}
vertex_materials = [set() for _ in range(count)]

for edge in mesh.edges:

    a, b = edge.vertices

    adjacency[a].add(b)
    adjacency[b].add(a)

for poly in mesh.polygons:

    for i in poly.vertices:
        vertex_materials[i].add(
            poly.material_index
        )

    for edge_key in poly.edge_keys:

        edge_key = tuple(sorted(edge_key))

        edge_faces[edge_key] = (
            edge_faces.get(edge_key, 0) + 1
        )

protected = set()

# Preserve open borders and non-manifold edges.

for edge, faces in edge_faces.items():

    if faces != 2:
        protected.update(edge)

# Preserve material boundaries.

for i, materials in enumerate(vertex_materials):

    if len(materials) > 1:
        protected.add(i)

# Protect vertices used by existing facial
# and anatomical Shape Keys.

shape_protected = set()

for block in mesh.shape_keys.key_blocks:

    if block == basis:
        continue

    relative = block.relative_key or basis

    for i in range(count):

        delta = (
            block.data[i].co -
            relative.data[i].co
        )

        if delta.length > 0.00001:
            shape_protected.add(i)

protected.update(shape_protected)

# --------------------------------------------------
# PHASE 4 - Anatomical protection
# --------------------------------------------------

# Use world coordinates to identify height regions.

world_original = [
    obj.matrix_world @ v
    for v in original
]

zmin = min(v.z for v in world_original)
zmax = max(v.z for v in world_original)

height = max(zmax-zmin, 0.00001)

local_height = max(
    max(v.z for v in original) -
    min(v.z for v in original),
    0.00001
)

for i, v in enumerate(world_original):

    h = (v.z-zmin)/height

    # Head and feet protection.

    if h > 0.82 or h < 0.10:
        protected.add(i)

    # Conservative middle-body protection.

    if 0.49 < h < 0.67:
        protected.add(i)

print("[OK] TOTAL VERTICES:", count)
print("[OK] PROTECTED VERTICES:", len(protected))
print("[OK] SHAPE KEY PROTECTION:", len(shape_protected))

# --------------------------------------------------
# PHASE 5 - Reversible Taubin refinement
# --------------------------------------------------

coords = [
    v.copy() for v in original
]

limit = local_height * 0.0025

for iteration in range(5):

    for factor in (0.32, -0.33):

        result = [
            v.copy() for v in coords
        ]

        for i, neighbors in enumerate(adjacency):

            if i in protected or not neighbors:
                continue

            mean = sum(
                (coords[j] for j in neighbors),
                Vector((0,0,0))
            ) / len(neighbors)

            candidate = coords[i] + (
                mean-coords[i]
            ) * factor

            delta = candidate-original[i]

            if delta.length > limit:
                delta = delta.normalized()*limit

            result[i] = original[i]+delta

        coords = result

    print(
        "[OK] REFINEMENT ITERATION",
        iteration+1,
        "/ 5"
    )

# Validate coordinates.

for co in coords:

    if not all(math.isfinite(v) for v in co):
        raise RuntimeError("Invalid vertex coordinate")

# --------------------------------------------------
# PHASE 6 - Add independent Shape Key
# --------------------------------------------------

key_name = "007C1_Anatomy_Refinement"

if mesh.shape_keys.key_blocks.get(key_name):
    raise RuntimeError(
        "Refinement Shape Key already exists"
    )

key = obj.shape_key_add(
    name=key_name,
    from_mix=False
)

key.relative_key = basis

key.slider_min = 0.0
key.slider_max = 1.0

for i, co in enumerate(coords):
    key.data[i].co = co

key.value = 1.0

# --------------------------------------------------
# PHASE 7 - Validate existing Shape Keys
# --------------------------------------------------

for name, snapshot in key_snapshots.items():

    block = mesh.shape_keys.key_blocks.get(name)

    if block is None:
        raise RuntimeError(
            "Lost Shape Key: " + name
        )

    if len(block.data) != count:
        raise RuntimeError(
            "Shape Key topology mismatch: " + name
        )

    for i, previous in enumerate(
        snapshot["coordinates"]
    ):

        if (
            block.data[i].co-previous
        ).length > 0.0000001:

            raise RuntimeError(
                "Existing Shape Key modified: " + name
            )

    if abs(block.value-snapshot["value"]) > 0.000001:
        raise RuntimeError(
            "Shape Key value changed: " + name
        )

    if bool(block.mute) != snapshot["mute"]:
        raise RuntimeError(
            "Shape Key mute state changed: " + name
        )

    current_relative = (
        block.relative_key.name
        if block.relative_key else None
    )

    if current_relative != snapshot["relative"]:
        raise RuntimeError(
            "Shape Key relationship changed: " + name
        )

print("[OK] ORIGINAL SHAPE KEYS VERIFIED")

# Preserve existing topology and shading settings.

mesh.update()

# --------------------------------------------------
# PHASE 8 - Clean Blender viewport
# --------------------------------------------------

bpy.ops.object.select_all(
    action="DESELECT"
)

obj.hide_set(False)
obj.select_set(True)

bpy.context.view_layer.objects.active = obj

center = (
    Vector((
        min(p.x for p in world_original),
        min(p.y for p in world_original),
        min(p.z for p in world_original)
    )) +
    Vector((
        max(p.x for p in world_original),
        max(p.y for p in world_original),
        max(p.z for p in world_original)
    ))
) / 2

for screen in bpy.data.screens:

    for area in screen.areas:

        if area.type == "VIEW_3D":

            space = area.spaces.active

            space.overlay.show_overlays = False

            space.shading.type = "SOLID"
            space.shading.color_type = "MATERIAL"

            if space.region_3d:

                space.region_3d.view_location = center

                space.region_3d.view_distance = (
                    max(obj.dimensions)*1.8
                )

# --------------------------------------------------
# PHASE 9 - Calculate results
# --------------------------------------------------

moved = sum(
    (a-b).length > local_height*0.000001
    for a,b in zip(original,coords)
)

maximum = max(
    (a-b).length
    for a,b in zip(original,coords)
)

if len(mesh.vertices) != count:
    raise RuntimeError("Unexpected topology change")

scene["AETHRYX_STAGE"] = (
    "007C1 Anatomy Refinement"
)

scene["SOURCE_PRESERVED"] = True

scene["SHAPE_KEYS_PRESERVED"] = len(
    existing_keys
)

scene["MULTIVIEW_FITTING"] = False

target = out / "Niki_007C1_Anatomy_Refined.blend"

# --------------------------------------------------
# PHASE 10 - Save independent Blender project
# --------------------------------------------------

bpy.ops.wm.save_as_mainfile(
    filepath=str(target)
)

report = {
    "stage": "007C1",
    "source": str(source),
    "output": str(target),
    "object": obj.name,
    "vertices": count,
    "protected_vertices": len(protected),
    "shape_protected_vertices": len(shape_protected),
    "modified_vertices": moved,
    "max_displacement_local": maximum,
    "topology_changed": False,
    "reversible_shape_key": True,
    "refinement_key": key_name,
    "preserved_shape_keys": existing_keys,
    "existing_shape_keys_verified": True,
    "multiview_fitting": False,
    "visual_validation": "pending",
    "status": (
        "REFINEMENT_CREATED"
        if moved > 0
        else "NO_EFFECTIVE_REFINEMENT"
    )
}

(out / "007C1_Report.json").write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print(json.dumps(report, indent=2))

print("=" * 65)
print("007C.1 ANATOMY REFINEMENT COMPLETE")
print("=" * 65)
