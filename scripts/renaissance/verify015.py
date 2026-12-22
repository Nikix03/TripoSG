"""Reimport both baked exports in empty Blender scenes."""
import json
from pathlib import Path
import sys
import bpy
import numpy as np

out = Path(sys.argv[-1]).resolve()
path = out / "Validation_015.json"
report = json.loads(path.read_text())
for ext, importer in [('glb', bpy.ops.import_scene.gltf), ('fbx', bpy.ops.import_scene.fbx)]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    assert 'FINISHED' in importer(filepath=str(out / ('Niki_Final.' + ext)))
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    assert len(meshes) == report['meshes']
    bounds = []
    painted = 0
    for o in meshes:
        mesh = o.data
        assert mesh.materials and mesh.polygons
        coords = np.empty(len(mesh.vertices)*3, 'f')
        mesh.vertices.foreach_get('co', coords)
        assert np.isfinite(coords).all()
        bounds.extend((o.matrix_world @ v.co).z for v in mesh.vertices)
        painted += bool(mesh.color_attributes)
    height = max(bounds)-min(bounds)
    assert 1.7 < height < 1.9 and painted > 60
    report[ext] = dict(meshes=len(meshes), height_m=height, vertex_colors=painted)
path.write_text(json.dumps(report, indent=2))

