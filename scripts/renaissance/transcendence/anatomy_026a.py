import bpy
import math
import sys
import json
import re

from pathlib import Path
from collections import defaultdict
from mathutils import Vector

output = Path(sys.argv[-1]).resolve()
source = Path(bpy.data.filepath).resolve()

assert source != output
assert not output.exists()

scene = bpy.context.scene

report = {
    "source": str(source),
    "output": str(output),
    "anatomy": [],
    "hands": [],
    "feet": [],
    "accessories": [],
    "materials": [],
    "warnings": []
}

def log(*args):
    print(*args, flush=True)

def visible(obj):
    return not obj.hide_render and not obj.hide_get()

def bounds(obj):

    points = [
        obj.matrix_world @ Vector(p)
        for p in obj.bound_box
    ]

    lo = Vector(tuple(
        min(p[i] for p in points)
        for i in range(3)
    ))

    hi = Vector(tuple(
        max(p[i] for p in points)
        for i in range(3)
    ))

    return lo, hi

def center(obj):
    lo, hi = bounds(obj)
    return (lo + hi) / 2

def describe(obj):

    lo, hi = bounds(obj)

    return {
        "name": obj.name,
        "type": obj.type,
        "minimum": list(lo),
        "maximum": list(hi),
        "center": list((lo + hi)/2),
        "determinant": obj.matrix_world.to_3x3().determinant(),
        "vertices": len(obj.data.vertices)
        if obj.type == "MESH" else None
    }

meshes = [
    o for o in scene.objects
    if o.type == "MESH" and visible(o)
]

protected = re.compile(
    r"hair|crown|curtain|wave|fringe|bang|"
    r"iris|pupil|sclera|lash|brow|eyelid|"
    r"lip|mouth|teeth|head|face|"
    r"earring|hamsa|pendant|necklace|"
    r"bracelet|jewel|gold|nail|"
    r"bikini|cloth|trim|strap|garment|"
    r"025b rear|025b side",
    re.I
)

# ==========================================
# 1. IDENTIFY ACTUAL ANATOMY
# ==========================================

def is_skin(obj):

    if protected.search(obj.name):
        return False

    mats = " ".join(
        s.material.name
        for s in obj.material_slots
        if s.material
    ).lower()

    return any(
        k in mats
        for k in (
            "skin", "peach", "porcelain",
            "anatomy", "flesh"
        )
    )

body = [o for o in meshes if is_skin(o)]

if not body:
    raise RuntimeError(
        "No se detectaron superficies anatomicas seguras."
    )

for obj in body:
    log("ANATOMY:", obj.name)

lo = Vector(tuple(
    min(bounds(o)[0][i] for o in body)
    for i in range(3)
))

hi = Vector(tuple(
    max(bounds(o)[1][i] for o in body)
    for i in range(3)
))

height = hi.z - lo.z
mid_x = (lo.x + hi.x)/2

if height <= 0:
    raise RuntimeError("Altura corporal invalida")

log("BODY HEIGHT:", height)

# ==========================================
# 2. SKIN COLOR CONTINUITY
# ==========================================

def srgb(c):
    return (
        c/12.92 if c <= .04045
        else ((c+.055)/1.055)**2.4
    )

def rgba(h):

    h = h.lstrip("#")

    return tuple(
        srgb(int(h[i:i+2],16)/255)
        for i in (0,2,4)
    ) + (1,)

skin_color = rgba("F4CFC1")

skin = bpy.data.materials.new(
    "026A | Unified Anime Skin"
)

skin.use_nodes = True

bsdf = skin.node_tree.nodes.get(
    "Principled BSDF"
)

bsdf.inputs["Base Color"].default_value = skin_color
bsdf.inputs["Roughness"].default_value = .58
bsdf.inputs["Specular IOR Level"].default_value = .20
bsdf.inputs["Subsurface Weight"].default_value = .035

for obj in body:

    for slot in obj.material_slots:

        if not slot.material:
            continue

        name = slot.material.name.lower()

        if any(k in name for k in (
            "skin", "peach", "porcelain",
            "anatomy", "flesh"
        )):

            report["materials"].append({
                "object": obj.name,
                "previous": slot.material.name,
                "new": skin.name
            })

            slot.link = "OBJECT"
            slot.material = skin

# Preserve facial texture and makeup.
# Do not replace facial material wholesale.

# ==========================================
# 3. LOCAL ANATOMICAL SURFACE REPAIR
# ==========================================

def smoothstep(a,b,x):

    if a == b:
        return 0

    t = max(0,min(1,(x-a)/(b-a)))

    return t*t*(3-2*t)

def window(x,a,b,c,d):

    return (
        smoothstep(a,b,x)
        * (1-smoothstep(c,d,x))
    )

def repair_surface(obj):

    mesh = obj.data

    if mesh.users > 1:
        obj.data = mesh.copy()
        mesh = obj.data

    n = len(mesh.vertices)

    if n < 100:
        return

    # Keep shape keys and vertex order.
    keys = mesh.shape_keys

    if keys:
        base = keys.key_blocks[0]
        original = [v.co.copy() for v in base.data]
    else:
        original = [v.co.copy() for v in mesh.vertices]

    adjacency = [set() for _ in range(n)]
    edge_use = defaultdict(int)

    for edge in mesh.edges:

        a,b = edge.vertices

        adjacency[a].add(b)
        adjacency[b].add(a)

    for poly in mesh.polygons:

        ids = list(poly.vertices)

        for i,a in enumerate(ids):

            b = ids[(i+1)%len(ids)]

            edge_use[tuple(sorted((a,b)))] += 1

    # Protect seams and non-manifold boundaries.
    boundary = set()

    for edge,count in edge_use.items():

        if count != 2:
            boundary.update(edge)

    protected_vertices = set(boundary)

    for i in boundary:
        protected_vertices.update(adjacency[i])

    world = [
        obj.matrix_world @ p
        for p in original
    ]

    weights = []

    for i,p in enumerate(world):

        z = (p.z-lo.z)/height
        x = abs(p.x-mid_x)

        # Conservative smoothing of pelvic junction.
        pelvis = window(
            z,.43,.48,.61,.67
        )

        pelvis *= 1-smoothstep(
            height*.15,
            height*.25,
            x
        )

        # Ankles and feet: limited smoothing.
        ankle = window(
            z,0,.025,.105,.16
        )*.50

        weight = max(pelvis,ankle)

        if i in protected_vertices:
            weight = 0

        weights.append(weight)

    current = [p.copy() for p in original]

    # Taubin smoothing limits volume shrinkage.
    for iteration in range(5):

        for factor in (.35,-.36):

            updated = [
                p.copy() for p in current
            ]

            for i,p in enumerate(current):

                if weights[i] <= 0:
                    continue

                neighbors = adjacency[i]

                if len(neighbors) < 3:
                    continue

                avg = sum(
                    (current[j] for j in neighbors),
                    Vector((0,0,0))
                ) / len(neighbors)

                updated[i] = (
                    p + (avg-p)*factor*weights[i]
                )

            current = updated

    moved = 0
    max_delta = 0

    for i,p in enumerate(original):

        delta = current[i]-p

        # Maximum world-space displacement: 2 mm.
        world_delta = (
            obj.matrix_world.to_3x3() @ delta
        )

        if world_delta.length > .002:

            delta *= .002/world_delta.length

        if delta.length < 0.000001:
            continue

        moved += 1

        max_delta = max(
            max_delta,
            (obj.matrix_world.to_3x3() @ delta).length
        )

        if keys:

            for key in keys.key_blocks:
                key.data[i].co += delta

        else:
            mesh.vertices[i].co += delta

    for poly in mesh.polygons:
        poly.use_smooth = True

    mesh.update()

    report["anatomy"].append({
        "object": obj.name,
        "vertices": n,
        "vertices_adjusted": moved,
        "boundary_vertices_protected": len(
            protected_vertices
        ),
        "maximum_displacement_mm": max_delta*1000,
        "shape_keys_preserved": len(keys.key_blocks)
        if keys else 0
    })

    log("REPAIRED:",obj.name,moved)

for obj in body:
    repair_surface(obj)

# ==========================================
# 4. HAND AND FOOT AUDIT
# ==========================================

for obj in meshes:

    name = obj.name.lower()

    if any(k in name for k in (
        "hand","finger","thumb",
        "palm","knuckle"
    )):

        info = describe(obj)

        info["side_by_position"] = (
            "positive_X"
            if center(obj).x > mid_x
            else "negative_X"
        )

        info["mirrored_transform"] = (
            info["determinant"] < 0
        )

        report["hands"].append(info)

    if any(k in name for k in (
        "foot","feet","toe","ankle","heel"
    )):

        report["feet"].append(describe(obj))

report["warnings"].append(
    "Hand chirality requires visual landmark validation. "
    "No automatic mirroring performed."
)

# ==========================================
# 5. GOLD ACCESSORY MATERIAL
# ==========================================

gold = bpy.data.materials.new(
    "026A | Refined Champagne Gold"
)

gold.use_nodes = True

g = gold.node_tree.nodes.get(
    "Principled BSDF"
)

g.inputs["Base Color"].default_value = rgba("E7BB67")
g.inputs["Metallic"].default_value = .82
g.inputs["Roughness"].default_value = .32

for obj in scene.objects:

    if obj.type not in {"MESH","CURVE"}:
        continue

    if not visible(obj):
        continue

    name = obj.name.lower()

    if not any(k in name for k in (
        "hamsa","earring","pendant",
        "necklace","bracelet","gold"
    )):
        continue

    report["accessories"].append(
        describe(obj)
    )

    for slot in obj.material_slots:

        if not slot.material:
            continue

        m = slot.material.name.lower()

        # Preserve colored stones and decorations.
        if any(k in m for k in (
            "pink","cyan","gem","stone",
            "iris","rose","blue"
        )):
            continue

        if any(k in m for k in (
            "gold","metal","brass"
        )):

            slot.link = "OBJECT"
            slot.material = gold

# ==========================================
# 6. ANATOMICAL REVIEW STUDIO
# ==========================================

scene.render.engine = "BLENDER_EEVEE"

for obj in scene.objects:

    if obj.type == "LIGHT":
        obj.hide_render = True

focus = Vector((
    mid_x,
    (lo.y+hi.y)/2,
    lo.z+height*.55
))

def light(name,offset,power,size):

    data = bpy.data.lights.new(name,"AREA")

    data.energy = power
    data.shape = "DISK"
    data.size = size

    obj = bpy.data.objects.new(name,data)

    scene.collection.objects.link(obj)

    obj.location = focus+Vector(offset)

    obj.rotation_euler = (
        focus-obj.location
    ).to_track_quat("-Z","Y").to_euler()

light("026A Key",(-1.2,-2,1.4),160,1.5)
light("026A Fill",(1.2,-1,.4),90,1.3)
light("026A Rim",(.3,1.5,1.3),110,1.0)

world = bpy.data.worlds.new("026A Neutral World")
world.use_nodes = True

world.node_tree.nodes["Background"].inputs[
    "Color"
].default_value = (.22,.22,.22,1)

world.node_tree.nodes["Background"].inputs[
    "Strength"
].default_value = .35

scene.world = world

scene.view_settings.view_transform = "AgX"
scene.view_settings.exposure = 0

cam_data = bpy.data.cameras.new("026A Review")
cam = bpy.data.objects.new("026A Review",cam_data)

scene.collection.objects.link(cam)

scene.camera = cam
cam_data.type = "ORTHO"

scene.render.resolution_x = 1100
scene.render.resolution_y = 1400
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"

def view(name,point,angle,scale):

    a = math.radians(angle)

    cam.location = point+Vector((
        math.sin(a)*3,
        -math.cos(a)*3,
        .03
    ))

    cam.rotation_euler = (
        point-cam.location
    ).to_track_quat("-Z","Y").to_euler()

    cam_data.ortho_scale = scale

    scene.render.filepath = str(
        output.parent / ("026A_"+name+".png")
    )

def render(name,point,angle,scale):

    view(name,point,angle,scale)

    bpy.ops.render.render(write_still=True)

    log("RENDER:",name)

all_visible = [
    o for o in scene.objects
    if o.type in {"MESH","CURVE"}
    and visible(o)
]

top = max(bounds(o)[1].z for o in all_visible)
bottom = min(bounds(o)[0].z for o in all_visible)

full = Vector((
    mid_x,0,(top+bottom)/2
))

full_scale = (top-bottom)*1.12

pelvis = Vector((
    mid_x,0,lo.z+height*.55
))

feet = Vector((
    mid_x,0,lo.z+height*.055
))

face = Vector((
    mid_x,0,top-.16
))

# Find separate hands when available.
hand_objects = [
    o for o in meshes
    if "hand" in o.name.lower()
    and "nail" not in o.name.lower()
]

view("FullFront",full,0,full_scale)

for screen in bpy.data.screens:

    for area in screen.areas:

        if area.type != "VIEW_3D":
            continue

        space = area.spaces.active

        space.camera = cam
        space.region_3d.view_location = full
        space.region_3d.view_distance = full_scale*1.4

        space.region_3d.view_rotation = (
            cam.rotation_euler.to_quaternion()
        )

        space.region_3d.view_perspective = "ORTHO"
        space.overlay.show_overlays = False
        space.shading.type = "MATERIAL"

bpy.ops.wm.save_as_mainfile(
    filepath=str(output)
)

for name,point,angle,scale in (

    ("FullFront",full,0,full_scale),
    ("Full45",full,45,full_scale),
    ("FullSide",full,90,full_scale),
    ("FullBack",full,180,full_scale),

    ("PelvisFront",pelvis,0,height*.42),
    ("PelvisBack",pelvis,180,height*.42),
    ("PelvisSide",pelvis,90,height*.42),

    ("FeetFront",feet,0,height*.28),
    ("FeetSide",feet,90,height*.28),

    ("FaceFront",face,0,.45),
    ("Face45",face,45,.45)

):

    render(name,point,angle,scale)

for side in (-1,1):

    candidates = [
        o for o in hand_objects
        if (center(o).x-mid_x)*side > 0
    ]

    if not candidates:

        report["warnings"].append(
            "No separate hand mesh on side "+str(side)
        )

        continue

    hand = max(
        candidates,
        key=lambda o:len(o.data.vertices)
    )

    a,b = bounds(hand)

    point = (a+b)/2

    scale = max(b-a)*1.8

    label = "PositiveX" if side>0 else "NegativeX"

    render("Hand_"+label+"_Front",point,0,scale)
    render("Hand_"+label+"_Back",point,180,scale)

report["artistic_validation"] = "pending"
report["rig_validation"] = "pending"
report["hand_chirality_corrected"] = False
report["full_anatomical_retopology"] = False

(output.parent/"026A_Report.json").write_text(
    json.dumps(report,indent=2,ensure_ascii=False),
    encoding="utf-8"
)

log("026A COMPLETE")
