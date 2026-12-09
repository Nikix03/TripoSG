from pathlib import Path
import tempfile
import unittest

from PIL import Image

from scripts.compare_identity_candidates import PANEL_SIZE, compose_comparison, projection_deltas


class IdentityComparisonTests(unittest.TestCase):
    def test_panel_order_alpha_and_output_collision(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            source, ref, output = (folder / f"{name}.png" for name in ("render", "reference", "comparison"))
            board = Image.new("RGB", (860, 1080))
            board.paste((255, 0, 0), (0, 0, 430, 540))
            board.paste((0, 255, 0), (430, 0, 860, 540))
            board.paste((0, 0, 255), (0, 540, 430, 1080))
            board.save(source)
            Image.new("RGBA", (100, 100), (255, 255, 255, 0)).save(ref)
            rows = [("mesh", source, ref)]
            compose_comparison(rows, output)
            with Image.open(output) as image:
                x, y = PANEL_SIZE
                self.assertEqual(image.size, (x * 4, y + 24))
                self.assertEqual([image.getpixel((x * c + x // 2, y // 2 + 24)) for c in range(4)],
                                 [(18, 22, 33), (255, 0, 0), (0, 255, 0), (0, 0, 255)])
            with self.assertRaises(FileExistsError):
                compose_comparison(rows, output)

    def test_deltas_measure_only_the_common_foreground_for_color(self):
        with tempfile.TemporaryDirectory() as directory:
            paths = [Path(directory) / f"{index}.png" for index in range(2)]
            for path, color in zip(paths, ((101, 101, 101), (111, 111, 111)), strict=True):
                image = Image.new("RGB", (860, 1080), (18, 22, 33))
                image.paste(color, (25, 70, 55, 150))
                image.save(path)
            result = projection_deltas(*paths)
            self.assertEqual(result["front"], {"silhouette_iou": 1., "rgb_mae_overlap": 10.})
            self.assertIsNone(result["side"]["silhouette_iou"])
