import bpy
import sys
import json
from pathlib import Path
from mathutils import Vector

args = sys.argv[sys.argv.index("--")+1:]
source = Path(args[0])
out = Path(args[1])

bpy.ops.wm.open_mainfile(filepath=str(source))

scene = bpy.context.scene

meshes = [
    o for o in scene.objects
    if o.type == "MESH"
    and not o.hide_render
    and o.visible_get()
]

if not meshes:
    raise RuntimeError("No visible anatomical meshes")

matches = [
    o for o in meshes
    if "Niki_Main_Surface" in o.name
    or "Niki_Main_Surface" in o.data.name
]

obj = max(
    matches or meshes,
    key=lambda o: len(o.data.vertices)
)

print("ANATOMICAL SOURCE:", obj.name)

# Preserve original geometry.

obj.data = obj.data.copy()
mesh = obj.data

if mesh.shape_keys:
    raise RuntimeError(
        "Existing shape keys require a dedicated transfer"
    )

count = len(mesh.vertices)

original = [v.co.copy() for v in mesh.vertices]

adjacency = [set() for _ in range(count)]
edge_faces = {}
vertex_materials = [set() for _ in range(count)]

for edge in mesh.edges:
    a, b = edge.vertices
    adjacency[a].add(b)
    adjacency[b].add(a)

for poly in mesh.polygons:
    for i in poly.vertices:
        vertex_materials[i].add(poly.material_index)

    for key in poly.edge_keys:
        key = tuple(sorted(key))
        edge_faces[key] = edge_faces.get(key, 0) + 1

protected = set()

# Preserve open borders and semantic boundaries.

for edge, faces in edge_faces.items():
    if faces != 2:
        protected.update(edge)

for i, materials in enumerate(vertex_materials):
    if len(materials) > 1:
        protected.add(i)

zmin = min(v.z for v in original)
zmax = max(v.z for v in original)
height = max(zmax-zmin, 0.00001)

# Protect head, feet and lower arm/hand region.
# Conservative first pass.

for i, v in enumerate(original):
    h = (v.z-zmin)/height

    if h > 0.82 or h < 0.10:
        protected.add(i)

    if 0.49 < h < 0.67:
        protected.add(i)

# Taubin smoothing reduces shrinkage.

coords = [v.copy() for v in original]

for iteration in range(5):
    for factor in (0.32, -0.33):

        result = [v.copy() for v in coords]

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
            limit = height*0.0025

            if delta.length > limit:
                delta = delta.normalized()*limit

            result[i] = original[i]+delta

        coords = result

# Store reversible geometry changes.

obj.shape_key_add(name="Basis")

key = obj.shape_key_add(
    name="007C_Anatomy_Refinement"
)

for i, co in enumerate(coords):
    key.data[i].co = co

key.value = 1.0

for poly in mesh.polygons:
    poly.use_smooth = True

mesh.update()

# Clean viewport without deleting objects.

bpy.ops.object.select_all(action="DESELECT")

obj.hide_set(False)
obj.select_set(True)
bpy.context.view_layer.objects.active = obj

points = [
    obj.matrix_world @ v.co
    for v in mesh.vertices
]

center = (
    Vector((
        min(p.x for p in points),
        min(p.y for p in points),
        min(p.z for p in points)
    )) +
    Vector((
        max(p.x for p in points),
        max(p.y for p in points),
        max(p.z for p in points)
    ))
) / 2

for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            space.overlay.show_overlays = False
            space.shading.type = "SOLID"
            space.shading.color_type = "MATERIAL"
            space.region_3d.view_location = center
            space.region_3d.view_distance = max(obj.dimensions)*1.8

moved = sum(
    (a-b).length > height*0.000001
    for a,b in zip(original,coords)
)

maximum = max(
    (a-b).length
    for a,b in zip(original,coords)
)

scene["AETHRYX_STAGE"] = "007C Anatomy Refinement"
scene["SOURCE_PRESERVED"] = True

target = out / "Niki_007C_Anatomy_Refined.blend"

bpy.ops.wm.save_as_mainfile(filepath=str(target))

report = {
    "source": str(source),
    "output": str(target),
    "object": obj.name,
    "vertices": count,
    "protected_vertices": len(protected),
    "modified_vertices": moved,
    "max_displacement_local": maximum,
    "topology_changed": False,
    "reversible_shape_key": True,
    "multiview_fitting": False,
    "visual_validation": "pending"
}

(out / "007C_Report.json").write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print(json.dumps(report, indent=2))
print("007C REFINEMENT COMPLETE")
