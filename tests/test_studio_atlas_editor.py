import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
from PIL import Image
import trimesh

from app import AethryxStudio


class StudioAtlasEditorTests(unittest.TestCase):
    def test_manual_color_menu_creates_a_verified_copy(self):
        editor = MagicMock()
        editor.after.side_effect = lambda delay, callback: callback()
        mesh = trimesh.creation.box()
        atlas = Image.new("RGBA", (20, 20), (105, 105, 105, 255))
        mesh.visual = trimesh.visual.TextureVisuals(
            uv=(mesh.vertices[:, :2] + .5), material=trimesh.visual.material.PBRMaterial(baseColorTexture=atlas),
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, output, mask_path = (root / name for name in ("native.glb", "variant.glb", "mask.png"))
            mesh.export(source)
            original = source.read_bytes()
            mask = Image.new("L", atlas.size)
            mask.putpixel((8, 7), 255)
            mask.save(mask_path)

            def inline_thread(*, target, daemon):
                thread = MagicMock()
                thread.start.side_effect = target
                return thread

            with (patch("app.filedialog.askopenfilename", side_effect=list(map(str, (source, mask_path)))),
                  patch("app.filedialog.asksaveasfilename", return_value=str(output)),
                  patch("app.colorchooser.askcolor", return_value=((206, 74, 142), "#ce4a8e")),
                  patch("app.threading.Thread", side_effect=inline_thread),
                  patch("app.messagebox.showerror") as error):
                AethryxStudio.edit_atlas_color(editor)

            error.assert_not_called()
            self.assertEqual(source.read_bytes(), original)
            edited = trimesh.load(output, force="mesh", process=False)
            pixels = np.asarray(edited.visual.material.baseColorTexture)
            self.assertGreater(pixels[7, 8, 0], pixels[7, 8, 1])
            self.assertIn("1 texeles", editor.status.set.call_args.args[0])
