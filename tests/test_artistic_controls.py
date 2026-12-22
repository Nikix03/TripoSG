"""Small Blender smoke test. Only factory data is used in the child process."""
from pathlib import Path
import subprocess
import sys
import unittest


def check_controls():
    import bpy
    import numpy as np
    from mathutils.bvhtree import BVHTree

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
    from artistic_controls import add_target, control, fit_tube, positions

    bpy.ops.mesh.primitive_plane_add()
    surface = bpy.context.object
    tree = BVHTree.FromObject(surface, bpy.context.evaluated_depsgraph_get())
    rings = np.array([[x, y, z] for x in (-.5, 0, .5)
                      for y, z in ((0, -.1), (.1, 0), (0, .1), (-.1, 0))])
    fitted = fit_tube(rings, 4, tree, .01)
    assert np.isclose(fitted[:, 2].min(), .01)
    np.testing.assert_allclose(np.diff(rings, axis=0), np.diff(fitted, axis=0), atol=1e-6)

    bpy.ops.mesh.primitive_cube_add()
    obj = bpy.context.object
    original = positions(obj)
    control(surface, "Preset", 1, 2)
    control(surface, "Strength", .5)
    for i in (1, 2):
        add_target(obj, f"Option {i}", original + i, surface, "Strength",
                   selector="Preset", variant=i)
    for i in (2, 0, 1):
        surface["Preset"] = i
        surface.update_tag()
        bpy.context.view_layer.update()
        current = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
        np.testing.assert_allclose(positions(current), original + i*.5, atol=2e-7)
        np.testing.assert_array_equal(positions(obj), original)
    print("ARTISTIC_CONTROLS_OK")


class ArtisticControlsTests(unittest.TestCase):
    def test_blender_preset_and_tube(self):
        from aethryx_blender import find_blender

        blender = find_blender()
        if not blender:
            self.skipTest("Blender opcional no disponible")
        result = subprocess.run(
            [str(blender), "--background", "--factory-startup", "--disable-autoexec",
             "--python-exit-code", "1", "--python", str(Path(__file__).resolve()),
             "--", "--check-controls"],
            capture_output=True, text=True, errors="replace", timeout=90,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("ARTISTIC_CONTROLS_OK", result.stdout)


if __name__ == "__main__":
    if "--check-controls" in sys.argv:
        check_controls()
    else:
        unittest.main()
