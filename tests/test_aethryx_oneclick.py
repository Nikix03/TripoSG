import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw
import numpy as np
import trimesh
from trimesh.visual.material import PBRMaterial
from trimesh.visual.texture import TextureVisuals

from aethryx_avatar import split_disconnected_components
from aethryx_neural_review import REVIEW_LABELS, require_neural_review
from aethryx_oneclick import create_mesh_project
from studio_project import load_project


class OneClickMeshProjectTests(unittest.TestCase):
    def test_neural_uv_seams_do_not_split_the_body_or_remove_uvs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "seams.glb"
            reference = root / "front.png"
            image = Image.new("RGB", (16, 24), "#e4a77d")
            image.save(reference)
            box = trimesh.creation.box()
            vertices = box.vertices[box.faces].reshape(-1, 3) + (2, 0, 0)
            mesh = trimesh.Trimesh(vertices=vertices, faces=np.arange(len(vertices)).reshape(-1, 3), process=False)
            uv = np.arange(len(vertices) * 2).reshape(-1, 2) / (len(vertices) * 2)
            mesh.visual = TextureVisuals(uv=uv, material=PBRMaterial(baseColorTexture=image))
            mesh.export(source)
            before = source.read_bytes()
            components = split_disconnected_components(source, weld_uv=True)["components"]
            self.assertEqual(len(components), 1)
            result = create_mesh_project(source, root / "delivery", components[0]["id"],
                                         {"front": reference}, "Studio Quality",
                                         geometry_source="charactergen", front_axis=-1)
            exported = trimesh.load(result["modular"], force="mesh", process=False)
            self.assertEqual(len(exported.faces), len(box.faces))
            np.testing.assert_allclose(exported.visual.uv, uv, atol=1e-6)
            np.testing.assert_allclose(exported.vertices, vertices * (-1, 1, -1), atol=1e-6)
            setup = load_project(result["project"])["anatomy_setup"]
            self.assertEqual(setup["source_front_axis"], "-Z")
            self.assertEqual(setup["neural_body_review"]["body_topology"]["boundary_edges"], 0)
            with self.assertRaisesRegex(ValueError, "requiere revisar"):
                require_neural_review(setup, result["modular"])
            setup["neural_body_review"]["checks"] = dict.fromkeys(REVIEW_LABELS, True)
            require_neural_review(setup, result["modular"])
            with Path(result["modular"]).open("ab") as stream:
                stream.write(b"changed")
            with self.assertRaisesRegex(ValueError, "requiere revisar"):
                require_neural_review(setup, result["modular"])
            self.assertEqual(source.read_bytes(), before)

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
