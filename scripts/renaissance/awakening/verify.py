"""Independent exchange-format checks. Empty scenes, no search for missing files."""
from pathlib import Path
import json
import sys
import time

import bpy
import numpy as np

out = Path(sys.argv[-1]).resolve()
report = json.loads((out/"export.json").read_text())
for ext, importer in (("glb",bpy.ops.import_scene.gltf),("fbx",bpy.ops.import_scene.fbx)):
    start = time.monotonic()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    opts = {"use_image_search":False,"colors_type":"LINEAR"} if ext=="fbx" else {}
    assert "FINISHED" in importer(filepath=str(out/("Niki_Anime_Final."+ext)),**opts)
    bpy.context.view_layer.update()
    meshes = [o for o in bpy.context.scene.objects if o.type=="MESH"]
    materials = {}
    corners = []
    triangles = colors = 0
    for o in meshes:
        m = o.data
        positions = np.empty(len(m.vertices)*3,"f")
        m.vertices.foreach_get("co",positions)
        assert np.isfinite(positions).all() and len(m.polygons) and m.materials
        assert not m.validate(verbose=True), o.name
        mat = m.materials[0]
        maps = [n.image for n in mat.node_tree.nodes if n.type=="TEX_IMAGE" and n.image]
        materials[mat.name] = [im.name for im in maps]
        for im in maps:
            assert im.size[:]==(2048,2048) and im.packed_file, im.name
        if mat.name in ("N16_HD_Azure","N16_HD_Rose","N16_HD_Peach"):
            assert len(maps)>0 and m.uv_layers.active
        if mat.name in ("N16_HD_Skin","N16_HD_Silk","N16_HD_Smile","N16_HD_Pearl"):
            assert m.color_attributes.active_color
            colors += 1
        corners.extend(np.array(o.bound_box)@np.array(o.matrix_world)[:3,:3].T+np.array(o.matrix_world)[:3,3])
        triangles += len(m.loop_triangles)
    height = np.ptp(corners,axis=0)[2]
    stats = dict(meshes=len(meshes),triangles=triangles,height_m=height,vc=colors,
                 materials=materials,seconds=round(time.monotonic()-start,2))
    print(ext,stats,flush=True)
    assert len(meshes)==report["meshes"] and len(materials)==report["material_count"]
    assert 1.78<height<1.81 and colors>=74 and triangles==report["triangles"]
    report[ext] = stats
(out/"verified.json").write_text(json.dumps(report,indent=2))
