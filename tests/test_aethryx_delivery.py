import json
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image, ImageDraw
import numpy as np
import trimesh

from aethryx_anatomy import fit_front_face_levels, front_face_widths, load_body_template
from aethryx_bridge import inspect_avatar_glb
from aethryx_delivery import DELIVERY_STAGES, DeliveryCancelled, build_reviewed_delivery, verify_delivery
from aethryx_jobs import ComponentJobs
from aethryx_modular import _remove_disconnected_vertex_fans
from aethryx_anime import sculpted_body, sculpted_face_parts
from aethryx_profiles import BUNDLED_BODY, POSE_VERTICES, resolve_pose_vertices
from aethryx_reference import analyze_view_alignment, build_auto_front_setup, select_body_profile
from studio_project import load_project, save_project, validate_glb


class PortableDeliveryTests(unittest.TestCase):
    def test_delivery_can_move_and_retains_hidden_components(self):
        with TemporaryDirectory() as destination:
            target = Path(destination)
            with TemporaryDirectory() as source:
                root = Path(source)
                image, model = root / "reference.png", root / "editable.glb"
                reference = Image.new("RGB", (64, 96), "#f3efe8")
                ImageDraw.Draw(reference).rectangle((18, 6, 46, 90), fill="#e4b391")
                ImageDraw.Draw(reference).rectangle((18, 48, 46, 90), fill="#5b6d9d")
                reference.save(image)
                body = load_body_template(BUNDLED_BODY)
                trimesh.Scene({"cuerpo-base": body, "borrador": trimesh.creation.box()}).export(model)
                project = root / "source.aeth"
                save_project(project, image=image, model=model, output=root / "output.glb",
                             steps=30, faces=-1, seed=42, guidance=7.,
                             hidden_components=("borrador",),
                             references=[{"id": "front", "path": str(image), "view": "front", "bbox": [0, 0, 1, 1]}],
                             anatomy_setup={"bundled_template": True, "views": {"front": {"image": str(image)}}})
                progress = []
                cancelled = Event()

                def cancel_midway(index, _label):
                    if index == 2:
                        cancelled.set()

                with self.assertRaises(DeliveryCancelled):
                    build_reviewed_delivery(project, root, on_stage=cancel_midway, cancelled=cancelled)
                cancelled.clear()

                def cancel_after_verification(folder):
                    verify_delivery(folder)
                    cancelled.set()

                with patch("aethryx_delivery.verify_delivery", side_effect=cancel_after_verification):
                    with self.assertRaises(DeliveryCancelled):
                        build_reviewed_delivery(project, root, cancelled=cancelled)

                output = build_reviewed_delivery(project, root / "new-delivery",
                                                 on_stage=lambda i, label: progress.append((i, label)))
                self.assertEqual(output.parent.name, "new-delivery")
                inputs = verify_delivery(output)["inputs"]
                image.write_bytes(b"edited reference")
                with self.assertRaisesRegex(ValueError, "Las entradas cambiaron"):
                    build_reviewed_delivery(project, root, expected_inputs=inputs)
                self.assertEqual(progress, list(enumerate(DELIVERY_STAGES)))
                copytree(output, target / "avatar")
            relocated = target / "avatar"
            verify_delivery(relocated)
            restored = load_project(relocated / "Avatar.aeth")
            self.assertEqual(restored["hidden_components"], ["borrador"])
            self.assertTrue(Path(restored["image"]).resolve().is_relative_to(relocated.resolve()))
            self.assertTrue(Path(restored["anatomy_setup"]["views"]["front"]["image"]).is_file())
            self.assertEqual(restored["references"][0]["path"], restored["image"])
            editable = trimesh.load(restored["model"], force="scene", process=False)
            self.assertIn("borrador", editable.graph.nodes_geometry)
            for name in ("avatar-articulado.glb", "avatar-pc.glb", "avatar-cadenas-capilares.glb"):
                audit = inspect_avatar_glb(relocated / name)
                self.assertTrue(audit["valid_native_glb"])
                self.assertEqual(audit["skinned_nodes"], 1)
                self.assertEqual(audit["skinned_material_slots"], 1)
                self.assertGreater(audit["base_color_materials"], 0)
                self.assertGreater(audit["images"], 0)
                self.assertGreater(audit["uv_primitives"], 0)
                self.assertTrue(all(audit["pc_geometry_targets"].values()))
            with ZipFile(relocated / "Unity-AETHRYX.zip") as archive:
                self.assertIsNone(archive.testzip())
                manifest = json.loads(archive.read("manifest.json"))
                self.assertIn(manifest["avatar"], archive.namelist())
                self.assertIn(manifest["hair_chain_variant"], archive.namelist())
                self.assertIn("unity_reference", manifest["dependencies"])
                self.assertEqual(manifest["recommended_pc_avatar"], manifest["hair_chain_variant"])
                self.assertTrue(all(manifest["hair_chain_audit"]["pc_geometry_targets"].values()))
                self.assertIn(manifest["recommended_pc_avatar"], archive.read("IMPORTAR.txt").decode("utf-8"))
                self.assertFalse(manifest["sdk_validated"])
                self.assertFalse(any(name.endswith(".png") for name in archive.namelist()))
            textures = list((relocated / "texturas").glob("*.png"))
            self.assertTrue(textures)
            doc = validate_glb(relocated / "avatar-articulado.glb")
            self.assertTrue(doc["images"])
            self.assertTrue(any("baseColorTexture" in material.get("pbrMetallicRoughness", {})
                                for material in doc["materials"]))

            (relocated / "procedencia.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "archivos faltantes o modificados"):
                verify_delivery(relocated)

    def test_delivery_cancelled_before_start_leaves_output_empty(self):
        with TemporaryDirectory() as directory:
            cancelled = Event()
            cancelled.set()
            with self.assertRaises(DeliveryCancelled):
                build_reviewed_delivery("unused.aeth", directory, cancelled=cancelled)
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_retry_retains_first_input_hashes(self):
        with TemporaryDirectory() as directory:
            jobs = ComponentJobs(Path(directory) / "queue.sqlite3")
            identifier = jobs.add("Entrega", {"engine": "delivery"})
            first = jobs.start(identifier)
            hashes = {"reference.png": "sha256"}
            jobs.record_delivery_inputs(identifier, first, hashes)
            jobs.transition(identifier, "cancelled", attempt=first)
            second = jobs.start(identifier)
            self.assertEqual(jobs.entries()[0]["parameters"]["input_hashes"], hashes)
            self.assertEqual(jobs.history(identifier)[second - 1]["parameters"]["input_hashes"], hashes)

    def test_alignment_uses_alpha_without_inventing_pose_points(self):
        image = Image.new("RGBA", (80, 100))
        ImageDraw.Draw(image).rectangle((20, 10, 60, 90), fill="white")
        with patch("aethryx_engines.suggest_anatomical_points", return_value={}):
            calibration, points, _ = analyze_view_alignment("unused.png", image, "front")
        self.assertEqual(calibration, ([40., 90.], 10.))
        self.assertEqual(points, {})

    def test_auto_front_setup_keeps_inferred_anchors_subject_to_review(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            image = Image.new("RGBA", (160, 240))
            ImageDraw.Draw(image).rectangle((42, 20, 118, 216), fill="white")
            source = folder / "source.png"
            image.save(source)
            detections = {joint: {"xy": xy, "visibility": .8} for joint, xy in
                          {0: [80, 45], 11: [104, 80], 12: [56, 80], 23: [98, 135], 24: [62, 135]}.items()}
            with patch("aethryx_engines.suggest_anatomical_points", return_value=detections), patch(
                    "aethryx_engines.suggest_facial_points", return_value={}):
                setup = build_auto_front_setup(source, work_dir=folder / "analysis", use_sculpted_body=False)
            front = setup["views"]["front"]
            self.assertGreaterEqual(len(setup["vertex_indices"]), 4)
            self.assertEqual(front["suggested"], setup["vertex_indices"])
            self.assertEqual(len(set(front["suggested"])), len(front["landmark_weights"]))
            self.assertEqual(set(front["landmark_sources"].values()), {"pose_detector", "silhouette_inference"})
            self.assertEqual(setup["profile_selection"], "explicit")
            self.assertTrue(setup["allow_inferred_depth"])
            self.assertTrue(Path(front["body_mask"]).is_file())

    def test_sculpted_profiles_have_unique_pose_anchors(self):
        for profile in ("Anime neutro", "Anime femenino", "Anime masculino"):
            with self.subTest(profile=profile):
                body = sculpted_body(profile, refined=True, facial_loops=True)
                anchors = resolve_pose_vertices(body)
                self.assertEqual(anchors.keys(), POSE_VERTICES.keys())
                self.assertEqual(len(set(anchors.values())), len(anchors))
                self.assertTrue(all(0 <= vertex < len(body.vertices) for vertex in anchors.values()))

    def test_profile_selection_uses_proportions_and_falls_back_without_confidence(self):
        confidence = dict.fromkeys((11, 12, 23, 24), .8)
        for widths, profile in (((44, 42), "Anime femenino"), ((58, 42), "Anime neutro"),
                                ((72, 42), "Anime masculino")):
            points = {11: [widths[0], 30], 12: [0, 30], 23: [widths[1], 70], 24: [0, 70]}
            self.assertEqual(select_body_profile(points, confidence), profile)
            self.assertEqual(select_body_profile(points, {**confidence, 24: .4}), "Anime neutro")

    def test_auto_profile_falls_back_on_strong_torso_tilt(self):
        points = {11: [0, 18], 12: [95, 50], 23: [26, 75], 24: [72, 77]}
        self.assertEqual(select_body_profile(points, dict.fromkeys(points, .95)), "Anime neutro")

    def test_face_level_fit_preserves_topology_and_rejects_inconsistent_order(self):
        body = sculpted_body(refined=True, facial_loops=True)
        faces = body.faces.copy()
        original = body.vertices.copy()
        uv = body.visual.uv.copy()
        levels = dict(body.metadata["aethryx_face_levels"])
        projection = [[500, 0, 0, 150], [0, -500, 0, 600]]
        def point(level, x):
            return [x, 600 - 500 * (levels[level] + .005)]
        observed = {"left_eye": point("eye", 130), "right_eye": point("eye", 170),
                    "nose_tip": point("nose", 150), "mouth_center": point("mouth", 150)}
        self.assertFalse(fit_front_face_levels(body, projection, {**observed, "mouth_center": [150, 0]}))
        protected = int(np.argmin(np.linalg.norm(original - [
            0, levels["mouth"], body.metadata["aethryx_eye_guide"][2]], axis=1)))
        self.assertTrue(fit_front_face_levels(body, projection, observed, [protected]))
        np.testing.assert_array_equal(body.vertices[protected], original[protected])
        self.assertTrue(body.is_volume)
        np.testing.assert_array_equal(body.faces, faces)
        np.testing.assert_array_equal(body.visual.uv, uv)
        np.testing.assert_array_equal(body.vertices[original[:, 1] <= levels["jaw"]],
                                      original[original[:, 1] <= levels["jaw"]])
        self.assertGreater(np.max(abs(body.vertices - original)), 0)

    def test_garment_shell_removes_point_only_face_connections(self):
        body = trimesh.creation.icosphere(subdivisions=1)
        neighbor = next(index for index, face in enumerate(body.faces)
                        if len(set(face) & set(body.faces[0])) == 1)
        selected = np.zeros(len(body.faces), dtype=bool)
        selected[[0, neighbor]] = True
        connected = _remove_disconnected_vertex_fans(body, selected)
        self.assertEqual(np.count_nonzero(connected), 1)
        self.assertEqual(np.count_nonzero(selected), 2)

    def test_frontal_width_measurements_keep_facial_topology(self):
        body = sculpted_body(refined=True, facial_loops=True)
        factor = 1000
        points = {"eye_a_outer": [12, 30], "eye_a_inner": [50, 30],
                  "eye_b_inner": [74, 30], "eye_b_outer": [113, 30],
                  "mouth_a": [40, 52], "mouth_b": [88, 52]}
        projection = [[factor, 0, 0, 0], [0, -factor, 0, 0]]
        widths = front_face_widths(body, projection, points)
        self.assertLess(widths["eye"], 1.)
        self.assertGreater(widths["mouth"], 1.)
        baseline = sculpted_face_parts(body)
        fitted = sculpted_face_parts(body, widths=widths)
        self.assertLess(fitted["ojo-izquierdo"].extents[0], baseline["ojo-izquierdo"].extents[0])
        for name in baseline:
            np.testing.assert_array_equal(baseline[name].faces, fitted[name].faces)
