"""Run in Blender on the reopened 015 master, without saving."""
import json
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from artistic_controls import apply_preset, positions, preset

out = Path(bpy.data.filepath).parent
ctrl = next(o for o in bpy.context.scene.objects if "Estilo" in o)
channels = list(ctrl.keys())
selected = json.loads((out / "Niki_Artistic_Preset.json").read_text())
assert selected == preset(ctrl, channels)
graph = bpy.context.evaluated_depsgraph_get()
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]


def snapshot():
    bpy.context.view_layer.update()
    return np.concatenate([positions(o.evaluated_get(graph)) for o in meshes])


original = snapshot()
results = {}
for channel in ("Perfil", "Ojos", "Ondas", "Figura", "Sonrisa", "Esmalte", "Joyas", "Color"):
    apply_preset(ctrl, {"version": 2, "channels": {channel: 0.0}}, channels)
    changed = snapshot()
    if channel in ("Joyas", "Esmalte"):
        name = "Bangle" if channel == "Joyas" else "Manicure"
        assert bpy.data.objects[name].hide_render
        results[channel] = "hidden"
    elif channel == "Color":
        mat = next(o for o in meshes if o.name.startswith("Head")).data.materials[0]
        mixer = next(n for n in mat.node_tree.nodes if n.type == "MIX_SHADER")
        assert mixer.inputs[0].default_value == 0
        results[channel] = "shader"
    else:
        results[channel] = float(np.linalg.norm(changed-original, axis=1).max()*1000)
        assert results[channel] > 0
    apply_preset(ctrl, selected, channels)
    np.testing.assert_allclose(snapshot(), original, atol=1e-6)
path = out / "Validation_015.json"
report = json.loads(path.read_text())
report["preset_reset_max_displacement_mm_or_effect"] = results
path.write_text(json.dumps(report, indent=2))

