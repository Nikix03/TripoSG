import bpy
import math
import sys
import bmesh
import json
from pathlib import Path
from mathutils import Vector

out = Path(sys.argv[sys.argv.index("--")+1])
scene = bpy.context.scene
rig = bpy.data.objects["Genesis Humanoid"]

def joint(name):
    return rig.matrix_world @ rig.data.bones[name].head_local

for obj in scene.objects:
    if obj.type == "MESH":
        obj.hide_render = True
        obj.hide_set(True)

parts = []

def ellipsoid(name, center, scale, direction=None):
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=48,
        ring_count=32,
        location=center
    )
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale

    if direction is not None:
        obj.rotation_euler = direction.to_track_quat(
            "Z", "Y"
        ).to_euler()

    bpy.ops.object.transform_apply(
        location=False,
        rotation=True,
        scale=True
    )

    parts.append(obj)
    return obj

def segment(name, a, b, rx, ry, overlap=1.15):
    direction = b-a
    return ellipsoid(
        name,
        (a+b)/2,
        (rx, ry, direction.length*0.5*overlap),
        direction
    )

hips = joint("Hips")
spine = joint("Spine")
chest = joint("Chest")
neck = joint("Neck")
head = joint("Head")

# Pelvis and torso.
ellipsoid(
    "Pelvis",
    hips + Vector((0,0,0.015)),
    (0.145,0.085,0.115)
)

ellipsoid(
    "Abdomen",
    spine + Vector((0,0,0.025)),
    (0.108,0.073,0.125)
)

ellipsoid(
    "Ribcage",
    chest + Vector((0,0,0.015)),
    (0.143,0.088,0.135)
)

segment("Neck", neck, head, 0.044, 0.044, 1.6)

# Anatomical limbs.
for side in ("Left", "Right"):

    shoulder = joint(side+"UpperArm")
    elbow = joint(side+"LowerArm")
    wrist = joint(side+"Hand")

    hip = joint(side+"UpperLeg")
    knee = joint(side+"LowerLeg")
    ankle = joint(side+"Foot")
    toes = joint(side+"Toes")

    segment(
        side+"_UpperArm",
        shoulder, elbow,
        0.049,0.047,1.35
    )

    segment(
        side+"_Forearm",
        elbow,wrist,
        0.034,0.036,1.3
    )

    ellipsoid(
        side+"_Shoulder",
        shoulder,
        (0.054,0.052,0.055)
    )

    segment(
        side+"_Thigh",
        hip,knee,
        0.077,0.072,1.35
    )

    ellipsoid(
        side+"_Knee",
        knee,
        (0.043,0.045,0.052)
    )

    segment(
        side+"_Calf",
        knee,ankle,
        0.048,0.049,1.35
    )

    ellipsoid(
        side+"_Ankle",
        ankle,
        (0.031,0.035,0.045)
    )

    segment(
        side+"_Foot",
        ankle,toes,
        0.043,0.035,1.45
    )

# Join only newly generated anatomy.
bpy.ops.object.select_all(action="DESELECT")

for obj in parts:
    obj.select_set(True)

bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()

body = bpy.context.object
body.name = "Niki_Anatomy_Prototype"

# Voxel union of CLOSED primitives only.
body.data.remesh_voxel_size = 0.0035
bpy.ops.object.voxel_remesh()

smooth = body.modifiers.new(
    "Anatomical Surface Relax",
    "SMOOTH"
)

smooth.factor = 0.65
smooth.iterations = 12

bpy.ops.object.modifier_apply(
    modifier=smooth.name
)

bm = bmesh.new()
bm.from_mesh(body.data)

bmesh.ops.recalc_face_normals(
    bm,
    faces=list(bm.faces)
)

boundary = sum(e.is_boundary for e in bm.edges)
non_manifold = sum(not e.is_manifold for e in bm.edges)

bm.to_mesh(body.data)
bm.free()

for poly in body.data.polygons:
    poly.use_smooth = True

mat = bpy.data.materials.new("Anatomy_Clay")
mat.use_nodes = True
mat.diffuse_color = (0.65,0.48,0.40,1)

bsdf = mat.node_tree.nodes.get("Principled BSDF")
bsdf.inputs["Base Color"].default_value = (
    0.65,0.48,0.40,1
)
bsdf.inputs["Roughness"].default_value = 0.75

body.data.materials.clear()
body.data.materials.append(mat)

body.data.calc_loop_triangles()

report = {
    "stage": "004C",
    "status": "EXPERIMENTAL",
    "vertices": len(body.data.vertices),
    "triangles": len(body.data.loop_triangles),
    "boundary_edges": boundary,
    "non_manifold_edges": non_manifold,
    "rigged": False,
    "source_preserved": True
}

(out/"ANATOMY_REPORT.json").write_text(
    json.dumps(report,indent=2),
    encoding="utf-8"
)

# Save independent project.
bpy.ops.wm.save_as_mainfile(
    filepath=str(out/"Niki_Anatomy_Prototype.blend")
)

scene.render.image_settings.file_format = "PNG"
scene.render.resolution_percentage = 100

if scene.render.engine == "CYCLES":
    scene.cycles.samples = 24

camera = scene.camera

if camera is None:
    raise RuntimeError("Review camera missing")

camera_location = camera.location.copy()
camera_rotation = camera.rotation_euler.copy()

scene.render.filepath = str(out/"01_ANATOMY_FRONT.png")
bpy.ops.render.render(write_still=True)

# Side view.
center = Vector((hips.x, hips.y, 0.05))
offset = camera_location-center
angle = math.radians(90)

camera.location = center + Vector((
    offset.x*math.cos(angle)-offset.y*math.sin(angle),
    offset.x*math.sin(angle)+offset.y*math.cos(angle),
    offset.z
))

camera.rotation_euler = (
    center-camera.location
).to_track_quat("-Z","Y").to_euler()

scene.render.filepath = str(out/"02_ANATOMY_SIDE.png")
bpy.ops.render.render(write_still=True)

camera.location = camera_location
camera.rotation_euler = camera_rotation

print(json.dumps(report,indent=2),flush=True)
print("ANATOMY_FORGE_COMPLETE",flush=True)
