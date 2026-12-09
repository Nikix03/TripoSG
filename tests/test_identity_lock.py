import tempfile
import unittest
from pathlib import Path

from PIL import Image

from aethryx_identity_lock import compare_regions, load_annotations, reference_image, save_annotations


class IdentityLockTests(unittest.TestCase):
    def test_annotations_keep_independent_masks_and_bind_to_source_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source.png"
            annotations = Path(directory) / "source.aethidentity"
            Image.new("RGB", (2, 2), "pink").save(source)
            image, digest = reference_image(source)
            mask = Image.new("1", image.size, 1)
            save_annotations(annotations, digest, image.size, "Original",
                             {"nariz": (1, 0)}, {"Rostro": mask, "Iris izquierdo": mask})
            kind, points, masks = load_annotations(annotations, digest, image.size)
            self.assertEqual((kind, points), ("Original", {"nariz": [1, 0]}))
            self.assertEqual(set(masks), {"Rostro", "Iris izquierdo"})
            self.assertEqual(masks["Rostro"].tobytes(), mask.tobytes())
            Image.new("RGB", image.size, "cyan").save(source)
            _, edited_digest = reference_image(source)
            with self.assertRaises(ValueError):
                load_annotations(annotations, edited_digest, image.size)

    def test_color_comparison_preserves_eye_sides_at_different_resolutions(self):
        original = Image.new("RGB", (2, 1), (240, 60, 140))
        original.putpixel((1, 0), (40, 200, 240))
        candidate = Image.new("RGB", (4, 2), (240, 60, 140))
        masks = {}
        for region, x in (("Iris izquierdo", 0), ("Iris derecho", 1)):
            masks[region] = Image.new("1", original.size)
            masks[region].putpixel((x, 0), 1)
        results = compare_regions(original, masks, candidate, {
            region: Image.new("1", candidate.size, 1) for region in masks
        })
        self.assertEqual(results["Iris izquierdo"][2], 0)
        self.assertEqual(results["Iris derecho"][:2], ([40, 200, 240], [240, 60, 140]))
        self.assertGreater(results["Iris derecho"][2], 250)
