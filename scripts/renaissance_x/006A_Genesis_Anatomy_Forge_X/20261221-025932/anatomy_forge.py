import bpy
import bmesh
import sys
import json
import math
import shutil

from pathlib import Path
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]

source = Path(args[0])
out = Path(args[1])

print("=== GENESIS ANATOMY FORGE X ===", flush=True)

shutil.copy2(source, out / "Niki_Original.glb")

bpy.ops.wm.read_factory_settings(use_empty=True)

bpy.ops.import_scene.gltf(filepath=str(source))

meshes = [
    o for o in bpy.context.scene.objects
    if o.type == "MESH"
]

if len(meshes) != 1:
    raise RuntimeError("Expected one source mesh")

body = meshes[0]
body.name = "Niki_Anatomy_Master"

bpy.ops.object.select_all(action="DESELECT")

body.select_set(True)
bpy.context.view_layer.objects.active = body

# Preserve world-space geometry before normalization.

matrix = body.matrix_world.copy()

body.data.transform(matrix)
body.parent = None

from mathutils import Matrix

body.matrix_world = Matrix.Identity(4)

coords = [v.co.copy() for v in body.data.vertices]

lo = Vector(tuple(min(v[i] for v in coords) for i in range(3)))
hi = Vector(tuple(max(v[i] for v in coords) for i in range(3)))

height = hi.z - lo.z

if height <= 0:
    raise RuntimeError("Invalid model height")

scale = 1.7 / height

center = Vector((
    (lo.x + hi.x) / 2,
    (lo.y + hi.y) / 2,
    lo.z
))

for vertex in body.data.vertices:
    vertex.co = (vertex.co - center) * scale

body.data.update()

def stats(obj):

    mesh = obj.data
    mesh.calc_loop_triangles()

    bm = bmesh.new()
    bm.from_mesh(mesh)

    result = {
        "vertices": len(mesh.vertices),
        "edges": len(mesh.edges),
        "faces": len(mesh.polygons),
        "triangles": len(mesh.loop_triangles),
        "uv_layers": len(mesh.uv_layers),
        "materials": len(mesh.materials),
        "boundary_edges": sum(e.is_boundary for e in bm.edges),
        "non_manifold_edges": sum(not e.is_manifold for e in bm.edges)
    }

    bm.free()

    return result

before = stats(body)

print("BEFORE:", before, flush=True)

# Keep the original geometry inside the Blender file.

original = body.copy()
original.data = body.data.copy()
original.name = "Niki_Original_Reference"

bpy.context.scene.collection.objects.link(original)

original.hide_render = True
original.hide_set(True)

# Recover mesh connectivity.

bm = bmesh.new()
bm.from_mesh(body.data)

bmesh.ops.remove_doubles(
    bm,
    verts=list(bm.verts),
    dist=0.00001
)

bmesh.ops.dissolve_degenerate(
    bm,
    dist=0.000001,
    edges=list(bm.edges)
)

bmesh.ops.recalc_face_normals(
    bm,
    faces=list(bm.faces)
)

bm.to_mesh(body.data)
bm.free()

body.data.update()

after_weld = stats(body)

print("AFTER WELD:", after_weld, flush=True)

# Identify connected components.

bm = bmesh.new()
bm.from_mesh(body.data)

bm.verts.ensure_lookup_table()

visited = set()
components = []

for vertex in bm.verts:

    if vertex in visited:
        continue

    stack = [vertex]
    visited.add(vertex)
    component = []

    while stack:

        current = stack.pop()
        component.append(current)

        for edge in current.link_edges:

            other = edge.other_vert(current)

            if other not in visited:
                visited.add(other)
                stack.append(other)

    components.append(component)

components.sort(key=len, reverse=True)

component_report = []

for index, component in enumerate(components):

    points = [v.co for v in component]

    low = [
        min(v[i] for v in points)
        for i in range(3)
    ]

    high = [
        max(v[i] for v in points)
        for i in range(3)
    ]

    diagonal = math.sqrt(sum(
        (high[i] - low[i]) ** 2
        for i in range(3)
    ))

    component_report.append({
        "index": index,
        "vertices": len(component),
        "min": low,
        "max": high,
        "diagonal_m": diagonal
    })

bm.free()

print(
    "CONNECTED COMPONENTS:",
    len(components),
    flush=True
)

# Separate disconnected pieces.
# Keep every piece, including small fragments.

bpy.ops.object.select_all(action="DESELECT")

body.select_set(True)
bpy.context.view_layer.objects.active = body

bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.separate(type="LOOSE")
bpy.ops.object.mode_set(mode="OBJECT")

pieces = [
    o for o in bpy.context.scene.objects
    if o.type == "MESH" and o != original
]

pieces.sort(
    key=lambda o: len(o.data.vertices),
    reverse=True
)

body = pieces[0]
body.name = "Niki_Main_Surface"

quarantine = bpy.data.collections.new(
    "Fragments_For_Review"
)

bpy.context.scene.collection.children.link(quarantine)

fragment_report = []
retained = [body]

for index, obj in enumerate(pieces[1:], 1):

    obj.name = f"Niki_Component_{index:03d}"

    points = [
        obj.matrix_world @ v.co
        for v in obj.data.vertices
    ]

    low = Vector(tuple(
        min(v[i] for v in points)
        for i in range(3)
    ))

    high = Vector(tuple(
        max(v[i] for v in points)
        for i in range(3)
    ))

    diagonal = (high - low).length

    # Only quarantine very small disconnected pieces.
    # Larger hair and accessory pieces are preserved.

    tiny = (
        len(obj.data.vertices) < 100
        and diagonal < 0.025
    )

    if tiny:

        for collection in list(obj.users_collection):
            collection.objects.unlink(obj)

        quarantine.objects.link(obj)

        obj.hide_render = True
        obj.hide_set(True)

    else:

        retained.append(obj)

    fragment_report.append({
        "name": obj.name,
        "vertices": len(obj.data.vertices),
        "diagonal_m": diagonal,
        "quarantined": tiny
    })

# Conservative, reversible surface smoothing.

for obj in retained:

    for polygon in obj.data.polygons:
        polygon.use_smooth = True

smooth = body.modifiers.new(
    "Genesis_Micro_Surface",
    "SMOOTH"
)

smooth.factor = 0.12
smooth.iterations = 2

# Preserve original materials and textures.

bpy.ops.file.pack_all()

scene = bpy.context.scene

scene.render.engine = "CYCLES"
scene.cycles.samples = 24
scene.cycles.use_denoising = True

scene.render.resolution_x = 1200
scene.render.resolution_y = 1600
scene.render.resolution_percentage = 100

scene.render.image_settings.file_format = "PNG"

scene.world = bpy.data.worlds.new("Genesis Studio")
scene.world.use_nodes = True

background = scene.world.node_tree.nodes.get("Background")
background.inputs[0].default_value = (0.18, 0.18, 0.18, 1)
background.inputs[1].default_value = 0.7

def aim(obj, target):

    obj.rotation_euler = (
        Vector(target) - obj.location
    ).to_track_quat("-Z", "Y").to_euler()

def light(name, location, power):

    data = bpy.data.lights.new(name, "AREA")
    data.energy = power
    data.shape = "DISK"
    data.size = 3

    obj = bpy.data.objects.new(name, data)

    scene.collection.objects.link(obj)

    obj.location = location

    aim(obj, (0, 0, 0.85))

light("Studio_A", (3, -4, 4), 450)
light("Studio_B", (-3, 4, 3), 450)
light("Studio_C", (-3, -2, 2), 200)
light("Studio_D", (3, 2, 2), 200)

camera_data = bpy.data.cameras.new("Genesis Camera")
camera_data.type = "ORTHO"

camera = bpy.data.objects.new(
    "Genesis Camera",
    camera_data
)

scene.collection.objects.link(camera)

scene.camera = camera

def render(name, angle, z=0.85, size=2.0):

    angle = math.radians(angle)

    camera.location = (
        math.sin(angle) * 5,
        -math.cos(angle) * 5,
        z
    )

    aim(camera, (0, 0, z))

    camera_data.ortho_scale = size

    scene.render.filepath = str(
        out / (name + ".png")
    )

    print("RENDER:", name, flush=True)

    bpy.ops.render.render(write_still=True)

# Save matching before and after renders.

for obj in retained:
    obj.hide_render = True

original.hide_render = False

render("01_Before_Negative_Y", 0)
render("02_Before_Positive_Y", 180)

original.hide_render = True

for obj in retained:
    obj.hide_render = False

render("03_After_Negative_Y", 0)
render("04_After_Positive_Y", 180)
render("05_After_Right", 90)
render("06_After_Left", 270)

render("07_Head_Negative_Y", 0, 1.52, 0.5)
render("08_Head_Positive_Y", 180, 1.52, 0.5)

# Neutral geometry review.

clay = bpy.data.materials.new("Anatomy Clay")
clay.diffuse_color = (0.65, 0.65, 0.65, 1)

bpy.context.view_layer.material_override = clay

render("09_Clay_Negative_Y", 0)
render("10_Clay_Positive_Y", 180)

bpy.context.view_layer.material_override = None

# Select only the repaired visible geometry.

bpy.ops.object.select_all(action="DESELECT")

for obj in retained:
    obj.hide_set(False)
    obj.select_set(True)

bpy.context.view_layer.objects.active = body

# Export editable reconstruction candidates.

bpy.ops.export_scene.gltf(
    filepath=str(out / "Niki_Genesis_Anatomy.glb"),
    export_format="GLB",
    use_selection=True,
    export_apply=True
)

bpy.ops.export_scene.fbx(
    filepath=str(out / "Niki_Genesis_Anatomy.fbx"),
    use_selection=True,
    object_types={"MESH"},
    add_leaf_bones=False,
    path_mode="COPY",
    embed_textures=True
)

# Prepare a clean viewport.

for obj in scene.objects:

    if obj.type in {"LIGHT", "CAMERA", "EMPTY"}:
        obj.hide_set(True)

camera.location = (0, -5, 0.85)
aim(camera, (0, 0, 0.85))
camera_data.ortho_scale = 2.0

for screen in bpy.data.screens:

    for area in screen.areas:

        if area.type == "VIEW_3D":

            space = area.spaces.active

            space.overlay.show_overlays = False

            space.shading.type = "SOLID"
            space.shading.color_type = "TEXTURE"

            space.region_3d.view_location = (
                0, 0, 0.85
            )

            space.region_3d.view_distance = 2.8

            space.region_3d.view_rotation = (
                camera.rotation_euler.to_quaternion()
            )

            space.region_3d.view_perspective = "ORTHO"

bpy.ops.wm.save_as_mainfile(
    filepath=str(out / "Niki_Genesis_Anatomy.blend")
)

final_stats = [stats(o) for o in retained]

report = {
    "source": str(source),
    "before": before,
    "after_weld": after_weld,
    "components": component_report,
    "fragments": fragment_report,
    "retained_objects": len(retained),
    "quarantined_objects": sum(
        f["quarantined"] for f in fragment_report
    ),
    "final_vertices": sum(
        s["vertices"] for s in final_stats
    ),
    "final_triangles": sum(
        s["triangles"] for s in final_stats
    ),
    "final_boundary_edges": sum(
        s["boundary_edges"] for s in final_stats
    ),
    "rigged": False,
    "anatomy_certified": False,
    "status": "GEOMETRY_RECOVERY_COMPLETED"
}

(out / "ANATOMY_REPORT.json").write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print(json.dumps(report, indent=2), flush=True)

print(
    "GENESIS_ANATOMY_FORGE_COMPLETE",
    flush=True
)
