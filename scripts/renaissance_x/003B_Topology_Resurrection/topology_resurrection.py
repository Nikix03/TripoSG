import bpy
import sys
import json
import bmesh
from pathlib import Path
from mathutils import Vector

args = sys.argv[sys.argv.index("--")+1:]
source = Path(args[0])
out = Path(args[1])

def activate(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

def triangles(obj):
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)

def apply(obj,mod):
    activate(obj)
    bpy.ops.object.modifier_apply(modifier=mod.name)

def topology(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)

    result = {
        "vertices":len(bm.verts),
        "faces":len(bm.faces),
        "boundary_edges":sum(e.is_boundary for e in bm.edges),
        "non_manifold_edges":sum(not e.is_manifold for e in bm.edges)
    }

    bm.free()
    return result

def material(name,color):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color,1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color,1)
    shader.inputs["Roughness"].default_value = 0.65
    return mat

reports = []

for label,resolution in [
    ("A_Precision",450),
    ("B_Balanced",300),
    ("C_Continuous",200)
]:

    bpy.ops.wm.open_mainfile(filepath=str(source))

    scene = bpy.context.scene
    original = bpy.data.objects.get("cuerpo-base")
    rig = bpy.data.objects.get("Genesis Humanoid")
    face = bpy.data.objects.get("Niki-Face")

    if not all((original,rig,face)):
        raise RuntimeError("Required objects missing")

    keys = len(face.data.shape_keys.key_blocks)
    bones = len(rig.data.bones)

    original_topology = topology(original)

    candidate = original.copy()
    candidate.data = original.data.copy()
    candidate.name = "Niki_Reconstructed_Body"

    scene.collection.objects.link(candidate)

    for mod in list(candidate.modifiers):
        candidate.modifiers.remove(mod)

    activate(candidate)

    bpy.ops.object.transform_apply(
        location=False,
        rotation=False,
        scale=True
    )

    height = candidate.dimensions.z
    voxel = height/resolution

    candidate.data.remesh_voxel_size = voxel
    candidate.data.remesh_voxel_adaptivity = 0

    bpy.ops.object.voxel_remesh()

    smooth = candidate.modifiers.new(
        "Surface Relaxation","SMOOTH"
    )

    smooth.factor = 0.65
    smooth.iterations = 5
    apply(candidate,smooth)

    for poly in candidate.data.polygons:
        poly.use_smooth = True

    # Transfer skinning from the original surface.

    transfer = candidate.modifiers.new(
        "Recover Skin Weights","DATA_TRANSFER"
    )

    transfer.object = original
    transfer.use_vert_data = True
    transfer.data_types_verts = {"VGROUP_WEIGHTS"}
    transfer.vert_mapping = "POLYINTERP_NEAREST"

    apply(candidate,transfer)

    # Transfer UV coordinates.

    if original.data.uv_layers:
        if not candidate.data.uv_layers:
            candidate.data.uv_layers.new(
                name=original.data.uv_layers.active.name
            )

        uv = candidate.modifiers.new(
            "Recover UV","DATA_TRANSFER"
        )

        uv.object = original
        uv.use_loop_data = True
        uv.data_types_loops = {"UV"}
        uv.loop_mapping = "POLYINTERP_NEAREST"

        apply(candidate,uv)

    # Normalize valid bone influences.

    bone_names = set(rig.data.bones.keys())
    unweighted = 0

    for v in candidate.data.vertices:
        influences = [
            (g.group,g.weight)
            for g in v.groups
            if candidate.vertex_groups[g.group].name
            in bone_names and g.weight > 0
        ]

        influences.sort(
            key=lambda x:x[1],reverse=True
        )

        selected = influences[:4]
        total = sum(w for _,w in selected)

        for g in list(v.groups):
            candidate.vertex_groups[g.group].remove(
                [v.index]
            )

        if total <= 0:
            unweighted += 1
            continue

        for index,weight in selected:
            candidate.vertex_groups[index].add(
                [v.index],weight/total,"REPLACE"
            )

    armature = candidate.modifiers.new(
        "Genesis Skinning","ARMATURE"
    )

    armature.object = rig

    original.hide_render = True
    original.hide_set(True)

    # Restore original material.

    candidate.data.materials.clear()

    for mat in original.data.materials:
        candidate.data.materials.append(mat)

    assert len(face.data.shape_keys.key_blocks)==keys
    assert len(rig.data.bones)==bones

    destination = out/label
    destination.mkdir(exist_ok=True)

    report = {
        "candidate":label,
        "voxel_size":voxel,
        "original_triangles":triangles(original),
        "reconstructed_triangles":triangles(candidate),
        "original_topology":original_topology,
        "reconstructed_topology":topology(candidate),
        "unweighted_vertices":unweighted,
        "shape_keys":keys,
        "bones":bones,
        "uv_layers":len(candidate.data.uv_layers)
    }

    bpy.ops.file.pack_all()

    bpy.ops.wm.save_as_mainfile(
        filepath=str(destination/"Niki_Topology.blend")
    )

    scene.render.filepath = str(
        destination/"01_Textured.png"
    )

    bpy.ops.render.render(write_still=True)

    # Diagnostic material, not saved into master.

    candidate.data.materials.clear()

    candidate.data.materials.append(
        material("Topology Clay",(0.55,0.38,0.30))
    )

    for poly in candidate.data.polygons:
        poly.material_index = 0

    scene.render.filepath = str(
        destination/"02_Clay_Front.png"
    )

    bpy.ops.render.render(write_still=True)

    camera = scene.camera
    target = camera.location + (
        camera.rotation_euler.to_quaternion()
        @ Vector((0,0,-1))
    ) * 3

    center = Vector((0,0,0))

    camera.location = Vector((3,-3,0.3))
    camera.rotation_euler = (
        center-camera.location
    ).to_track_quat("-Z","Y").to_euler()

    scene.render.filepath = str(
        destination/"03_Clay_Angle.png"
    )

    bpy.ops.render.render(write_still=True)

    (destination/"topology.json").write_text(
        json.dumps(report,indent=2),
        encoding="utf-8"
    )

    reports.append(report)

    print(
        label,
        "TRIANGLES:",report["reconstructed_triangles"],
        "UNWEIGHTED:",unweighted,
        flush=True
    )

(out/"RESURRECTION_REPORT.json").write_text(
    json.dumps(reports,indent=2),
    encoding="utf-8"
)

print("TOPOLOGY_RESURRECTION_COMPLETE",flush=True)
