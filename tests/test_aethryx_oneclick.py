import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw
import trimesh

from aethryx_avatar import split_disconnected_components
from aethryx_oneclick import create_mesh_project
from studio_project import load_project


class OneClickMeshProjectTests(unittest.TestCase):
    def test_selects_body_and_preserves_every_other_component(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.glb"
            reference = root / "front.png"
            scene = trimesh.Scene([
                trimesh.creation.icosphere(subdivisions=2, radius=.6),
                trimesh.creation.box(extents=(.1, .2, .1)).apply_translation((1, 0, 0)),
            ])
            scene.export(source)
            image = Image.new("RGB", (64, 96), "#f5f0e8")
            ImageDraw.Draw(image).rectangle((18, 8, 46, 88), fill="#e4a77d")
            image.save(reference)

            components = split_disconnected_components(source)["components"]
            body = max(components, key=lambda item: item["faces"])
            result = create_mesh_project(
                source, root / "delivery", body["id"], {"front": reference}, "Studio Quality",
                reference_records=[{
                    "id": "sheet-front", "path": str(reference), "view": "front",
                    "bbox": [0, 0, 1, 1], "primary": False, "confirmed": True,
                }],
            )
            project = load_project(result["project"])
            modular = trimesh.load(result["modular"], force="scene", process=False)

            self.assertEqual(result["components_preserved"], 2)
            self.assertEqual(len(modular.graph.nodes_geometry), 2)
            self.assertEqual(project["anatomy_setup"]["source_geometry_classification"], "topological-only")
            self.assertFalse(project["anatomy_setup"].get("multiview_reconstruction", False))
            self.assertEqual(project["anatomy_setup"]["profile_selection"], "Studio Quality")
            self.assertEqual(project["references"][0]["id"], "sheet-front")
            self.assertTrue(Path(project["references"][0]["path"]).is_file())


if __name__ == "__main__":
    unittest.main()
