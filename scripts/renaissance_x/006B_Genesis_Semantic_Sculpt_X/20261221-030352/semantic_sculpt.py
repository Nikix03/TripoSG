import bpy
import sys
import json
import math

from pathlib import Path
from mathutils import Vector

out = Path(sys.argv[sys.argv.index("--") + 1])

body = bpy.data.objects.get("Niki_Main_Surface")

if body is None:
    raise RuntimeError("Main surface not found")

mesh = body.data

print("=== GENESIS SEMANTIC SCULPT X ===", flush=True)

original = [v.co.copy() for v in mesh.vertices]

adjacency = [[] for _ in mesh.vertices]

for edge in mesh.edges:
    a, b = edge.vertices
    adjacency[a].append(b)
    adjacency[b].append(a)

def ramp(x, a, b):
    t = max(0.0, min(1.0, (x-a)/(b-a)))
    return t*t*(3.0-2.0*t)

def band(x, a, b, fade):
    return ramp(x, a, a+fade) * (
        1.0-ramp(x, b-fade, b)
    )

names = [
    "Head_Candidate",
    "Torso_Candidate",
    "Arm_L_Candidate",
    "Arm_R_Candidate",
    "Hand_L_Candidate",
    "Hand_R_Candidate",
    "Leg_L_Candidate",
    "Leg_R_Candidate",
    "Foot_L_Candidate",
    "Foot_R_Candidate",
    "Hair_Candidate",
    "Sculpt_Safe"
]

groups = {}

for name in names:
    old = body.vertex_groups.get(name)
    if old:
        body.vertex_groups.remove(old)
    groups[name] = body.vertex_groups.new(name=name)

weights = []
counts = {name: 0 for name in names}

for v in mesh.vertices:

    x, y, z = body.matrix_world @ v.co
    ax = abs(x)

    side = "L" if x >= 0 else "R"

    regions = {}

    if z >= 1.43:
        regions["Head_Candidate"] = 1.0

    if 0.91 < z < 1.43 and ax < 0.16:
        regions["Torso_Candidate"] = 1.0

    if 0.98 < z < 1.39 and ax > 0.17:
        regions["Arm_" + side + "_Candidate"] = 1.0

    if 0.87 < z < 1.05 and ax > 0.23:
        regions["Hand_" + side + "_Candidate"] = 1.0

    if 0.15 < z < 0.91:
        regions["Leg_" + side + "_Candidate"] = 1.0

    if z <= 0.15:
        regions["Foot_" + side + "_Candidate"] = 1.0

    if z > 1.05 and y < -0.065:
        regions["Hair_Candidate"] = 1.0

    # Conservative leg mask.
    # Protect feet, pelvis and upper body.
    leg = band(z, 0.17, 0.84, 0.08)

    # Experimental arm mask.
    # Protect possible hair fragments.
    arm = (
        band(z, 1.02, 1.30, 0.07)
        * ramp(ax, 0.17, 0.24)
        * ramp(y, -0.04, 0.04)
    )

    weight = max(leg, arm * 0.5)

    weights.append(weight)

    if weight > 0:
        regions["Sculpt_Safe"] = weight

    for name, value in regions.items():
        groups[name].add([v.index], value, "REPLACE")
        counts[name] += 1

# Taubin smoothing:
# alternate positive and negative passes
# to reduce surface shrinkage.

coords = [v.copy() for v in original]

for iteration in range(6):

    for factor in (0.32, -0.33):

        updated = []

        for i, co in enumerate(coords):

            neighbors = adjacency[i]

            if not neighbors or weights[i] == 0:
                updated.append(co.copy())
                continue

            avg = sum(
                (coords[j] for j in neighbors),
                Vector((0, 0, 0))
            ) / len(neighbors)

            candidate = co + (
                avg-co
            ) * factor * weights[i]

            delta = candidate-original[i]

            # Maximum displacement: 4 mm.
            if delta.length > 0.004:
                delta = delta.normalized() * 0.004

            updated.append(original[i]+delta)

        coords = updated

# Keep original mesh editable.
# Store the correction as a shape key.

if mesh.shape_keys is None:
    body.shape_key_add(name="Basis")

key = body.shape_key_add(
    name="Genesis_Semantic_Sculpt"
)

for i, co in enumerate(coords):
    key.data[i].co = co

key.value = 1.0

mesh.update()

distances = [
    (coords[i]-original[i]).length
    for i in range(len(coords))
]

scene = bpy.context.scene

scene.render.resolution_x = 1000
scene.render.resolution_y = 1400
scene.render.resolution_percentage = 100
scene.cycles.samples = 16

camera = scene.camera

if camera is None:
    raise RuntimeError("Review camera missing")

def render(name, angle, strength):

    key.value = strength

    theta = math.radians(angle)

    camera.location = (
        math.sin(theta)*5,
        math.cos(theta)*5,
        0.85
    )

    camera.rotation_euler = (
        Vector((0,0,0.85))-camera.location
    ).to_track_quat("-Z","Y").to_euler()

    camera.data.ortho_scale = 2.0

    scene.render.filepath = str(
        out / (name+".png")
    )

    print("RENDER:", name, flush=True)

    bpy.ops.render.render(write_still=True)

# Save editable model before rendering.

key.value = 1.0

bpy.ops.file.pack_all()

bpy.ops.wm.save_as_mainfile(
    filepath=str(out/"Niki_Semantic_Sculpt.blend")
)

render("01_Before_Front", 0, 0.0)
render("02_After_Front", 0, 1.0)
render("03_Before_Back", 180, 0.0)
render("04_After_Back", 180, 1.0)
render("05_After_Side", 90, 1.0)

key.value = 1.0

report = {
    "stage": "006B",
    "status": "LOCAL_SCULPT_CANDIDATE",
    "vertices": len(mesh.vertices),
    "modified_vertices": sum(
        d > 0.000001 for d in distances
    ),
    "max_displacement_mm": max(distances)*1000,
    "mean_displacement_mm": (
        sum(distances)/len(distances)*1000
    ),
    "candidate_regions": counts,
    "semantic_certified": False,
    "rigged": False,
    "original_preserved": True,
    "reversible_shape_key": True
}

(out/"SEMANTIC_REPORT.json").write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print(json.dumps(report, indent=2), flush=True)
print("SEMANTIC_SCULPT_COMPLETE", flush=True)
