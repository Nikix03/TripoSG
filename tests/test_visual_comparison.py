import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from app import AethryxStudio


class VisualComparisonTests(unittest.TestCase):
    def test_comparison_loads_two_local_images_and_validates_pair(self):
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.addCleanup(root.destroy)
        root.withdraw()
        with self.assertRaises(ValueError):
            AethryxStudio.open_visual_comparison(root, ())
        with patch("app.filedialog.askopenfilename", return_value=""):
            self.assertIsNone(AethryxStudio.open_visual_comparison(root))
        with tempfile.TemporaryDirectory() as folder:
            paths = [Path(folder) / name for name in ("reference.png", "candidate.png")]
            for path, color in zip(paths, ("red", "cyan"), strict=True):
                Image.new("RGB", (40, 30), color).save(path)
            dialog = AethryxStudio.open_visual_comparison(root, paths)
            self.assertEqual(len(dialog.preview_images), 2)
            self.assertEqual(dialog.preview_images[1].width(), 40)
            dialog.destroy()
