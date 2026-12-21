import bpy
import bmesh
import json
import sys
from pathlib import Path

out = Path(sys.argv[sys.argv.index("--") + 1])

print("=== GENESIS TOPOLOGY RECOVERY X ===", flush=True)

meshes = [
    obj for obj in bpy.context.scene.objects
    if obj.type == "MESH"
]

if not meshes:
    raise RuntimeError("No meshes found")

report = []

def inspect(bm):
    return {
        "vertices": len(bm.verts),
        "edges": len(bm.edges),
        "faces": len(bm.faces),
        "boundary_edges": sum(e.is_boundary for e in bm.edges),
        "non_manifold_edges": sum(
            not e.is_manifold for e in bm.edges
        ),
        "loose_vertices": sum(
            not v.link_edges for v in bm.verts
        )
    }

for obj in meshes:

    print("PROCESSING:", obj.name, flush=True)

    obj.data = obj.data.copy()

    bm = bmesh.new()
    bm.from_mesh(obj.data)

    before = inspect(bm)

    height = max(obj.dimensions)
    tolerance = max(height * 0.00001, 0.0000001)

    bmesh.ops.remove_doubles(
        bm,
        verts=list(bm.verts),
        dist=tolerance
    )

    bmesh.ops.dissolve_degenerate(
        bm,
        edges=list(bm.edges),
        dist=tolerance
    )

    loose = [
        v for v in bm.verts
        if not v.link_edges
    ]

    if loose:
        bmesh.ops.delete(
            bm,
            geom=loose,
            context="VERTS"
        )

    bmesh.ops.recalc_face_normals(
        bm,
        faces=list(bm.faces)
    )

    after = inspect(bm)

    bm.to_mesh(obj.data)
    bm.free()

    obj.data.update()

    for polygon in obj.data.polygons:
        polygon.use_smooth = True

    smooth = obj.modifiers.new(
        "Genesis Surface Recovery",
        "SMOOTH"
    )

    smooth.factor = 0.35
    smooth.iterations = 3

    report.append({
        "object": obj.name,
        "before": before,
        "after": after,
        "merged_vertices": (
            before["vertices"] - after["vertices"]
        ),
        "uv_layers": len(obj.data.uv_layers),
        "materials": [
            m.name for m in obj.data.materials if m
        ]
    })

bpy.ops.object.select_all(action="DESELECT")

for obj in meshes:
    obj.select_set(True)

bpy.context.view_layer.objects.active = meshes[0]

for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            area.spaces.active.shading.type = "MATERIAL"
            area.spaces.active.overlay.show_extras = False

bpy.ops.file.pack_all()

bpy.ops.wm.save_as_mainfile(
    filepath=str(out / "Niki_Genesis_Recovery.blend")
)

bpy.ops.export_scene.gltf(
    filepath=str(out / "Niki_Genesis_Recovery.glb"),
    export_format="GLB",
    use_selection=True,
    export_apply=True
)

(out / "TOPOLOGY_REPORT.json").write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print(json.dumps(report, indent=2), flush=True)
print("GENESIS_TOPOLOGY_COMPLETE", flush=True)
