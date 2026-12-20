"""Blender-side worker for importing an articulated GLB and exporting a professional copy."""

import json
from pathlib import Path
import sys

import math
import bpy
import bmesh


def inspect_geometry(objects, repair):
    evidence = []
    for obj in objects:
        mesh = obj.data
        topology = bmesh.new()
        try:
            topology.from_mesh(mesh)
            def counts():
                remaining = set(topology.verts)
                components = 0
                while remaining:
                    components += 1
                    stack = [remaining.pop()]
                    while stack:
                        v = stack.pop()
                        for edge in v.link_edges:
                            other = edge.other_vert(v)
                            if other in remaining:
                                remaining.remove(other)
                                stack.append(other)
                coords = {tuple(v.co) for v in topology.verts}
                # Exact local X reflection is a diagnostic only, poses can be asymmetric.
                asymmetry = sum((-x,y,z) not in coords for x,y,z in coords)
                return {"vertices": len(topology.verts), "faces": len(topology.faces),
                        "components": components, "uv_layers": len(mesh.uv_layers),
                        "coincident_vertices": len(topology.verts)-len(coords),
                        "unmatched_local_x": asymmetry,
                        "degenerate_faces": sum(f.calc_area() <= 1e-14 for f in topology.faces),
                        "loose_vertices": sum(not v.link_edges for v in topology.verts),
                        "non_manifold": sum(not e.is_manifold for e in topology.edges),
                        "inconsistent_winding": sum(e.is_manifold and not e.is_contiguous for e in topology.edges),
                        "open_edges": sum(edge.is_boundary for edge in topology.edges),
                        "overloaded_edges": sum(len(edge.link_faces) > 2 for edge in topology.edges)}
            before = counts()
            rig = obj.find_armature()
            bones = {b.name for b in rig.data.bones if b.use_deform} if rig else set()
            groups = {g.index:g.name for g in obj.vertex_groups if g.name in bones}
            used = set()
            invalid = 0
            if rig:
                for vertex in mesh.vertices:
                    weights = [g for g in vertex.groups if g.group in groups]
                    used.update(groups[g.group] for g in weights if g.weight > 0)
                    if not math.isclose(sum(g.weight for g in weights), 1, abs_tol=.001):
                        invalid += 1
            editable = not (mesh.shape_keys or obj.vertex_groups or rig or mesh.users > 1 or
                            mesh.has_custom_normals or mesh.uv_layers or mesh.materials)
            if repair and editable:
                bmesh.ops.dissolve_degenerate(topology, dist=1e-8, edges=list(topology.edges))
                if before["inconsistent_winding"]:
                    bmesh.ops.recalc_face_normals(topology, faces=list(topology.faces))
                topology.to_mesh(mesh)
                mesh.update()
            evidence.append({"mesh": obj.name, "before": before, "after": counts(),
                             "invalid_weight_totals": invalid, "unused_bones_on_mesh": sorted(bones-used),
                             "protected": not editable,
                             "repair_applied": bool(repair and editable)})
        finally:
            topology.free()
    return evidence


def main():
    manifest = json.loads(Path(sys.argv[sys.argv.index("--") + 1]).read_text(encoding="utf-8"))
    source, output = Path(manifest["input"]), Path(manifest["output"])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if "FINISHED" not in bpy.ops.import_scene.gltf(filepath=str(source)):
        raise RuntimeError("glTF import did not complete")
    objects = list(bpy.context.scene.objects)
    # Blender creates a hidden bone display mesh in glTF_not_exported.
    objects = [obj for obj in objects if not obj.users_collection or
               any(c.name != "glTF_not_exported" for c in obj.users_collection)]
    meshes = [obj for obj in objects if obj.type == "MESH"]
    if not meshes:
        raise RuntimeError("The source scene has no meshes")
    geometry = inspect_geometry(meshes, manifest.get("repair") is True)
    if output.suffix == ".blend":
        bpy.ops.file.pack_all()
        result = bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=False)
    elif output.suffix == ".fbx":
        # Unity cannot import packed glTF images extracted without a suffix.
        for image in bpy.data.images:
            if image.packed_file and not Path(image.filepath).suffix:
                suffix = {"PNG": ".png", "JPEG": ".jpg"}.get(image.file_format)
                if suffix:
                    image.filepath_raw = "//" + bpy.path.clean_name(image.name) + suffix
        bpy.ops.object.select_all(action='DESELECT')
        for obj in objects:
            obj.select_set(True)
        result = bpy.ops.export_scene.fbx(filepath=str(output), add_leaf_bones=False, use_selection=True,
                                          use_mesh_modifiers=False, path_mode="COPY", embed_textures=True)
    elif output.suffix == ".glb":
        result = bpy.ops.export_scene.gltf(filepath=str(output), export_format="GLB")
    else:
        raise ValueError("Unsupported output format")
    if "FINISHED" not in result:
        raise RuntimeError("Export did not complete")
    report = {
        "status": "complete", "format": output.suffix,
        "meshes": len(meshes), "bones": sum(len(obj.data.bones) for obj in objects if obj.type == "ARMATURE"),
        "shape_keys": sum(len(obj.data.shape_keys.key_blocks) - 1 for obj in meshes if obj.data.shape_keys),
        "materials": len(bpy.data.materials),
        "geometry": geometry,
    }
    Path(manifest["response"]).write_text(json.dumps(report), encoding="utf-8")


if __name__ == "__main__":
    main()
