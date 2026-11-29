import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from aethryx_generation import generation_command
from aethryx_model_weights import (
    ModelWeightsError,
    ensure_model_weights,
    missing_model_weights,
    resolve_model_weights,
)


class ModelWeightsTests(unittest.TestCase):
    def test_existing_model_is_reused_without_downloading(self):
        with TemporaryDirectory() as tmp:
            model_dir = Path(tmp) / "TripoSG"
            model_dir.mkdir()
            (model_dir / "model_index.json").write_text("{}", encoding="utf-8")
            with patch.dict(os.environ, {"AETHRYX_TRIPOSG_WEIGHTS": str(model_dir)}):
                resolved, available = resolve_model_weights("triposg")
                self.assertEqual(resolved, model_dir.resolve())
                self.assertTrue(available)
                result = ensure_model_weights(
                    skip_background_removal=True,
                    downloader=lambda **kwargs: self.fail("Existing weights must not download."),
                )
                self.assertEqual(result["triposg"], model_dir.resolve())

    def test_custom_path_must_exist_and_be_a_directory(self):
        with TemporaryDirectory() as tmp:
            missing_dir = Path(tmp) / "missing"
            file_path = Path(tmp) / "weights.bin"
            file_path.write_bytes(b"not a model directory")
            for custom_path in (missing_dir, file_path):
                with self.subTest(custom_path=custom_path), patch.dict(
                    os.environ, {"AETHRYX_TRIPOSG_WEIGHTS": str(custom_path)}
                ):
                    with self.assertRaisesRegex(ModelWeightsError, "ruta configurada"):
                        resolve_model_weights("triposg")

    def test_missing_model_is_not_downloaded_without_authorization(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / "heavy"
            downloader = unittest.mock.Mock()
            with patch.dict(os.environ, {
                "AETHRYX_DATA_DIR": str(Path(tmp) / "data"),
                "AETHRYX_RESOURCES_DIR": str(target),
            }), patch("aethryx_model_weights.find_model", return_value=None):
                self.assertEqual(missing_model_weights(skip_background_removal=True), ["TripoSG"])
                with self.assertRaisesRegex(ModelWeightsError, "No se inició ninguna descarga"):
                    ensure_model_weights(
                        skip_background_removal=True,
                        downloader=downloader,
                    )
            downloader.assert_not_called()
            self.assertFalse(target.exists())

    def test_authorized_download_uses_configured_user_resource_path(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / "heavy"
            with patch.dict(os.environ, {
                "AETHRYX_DATA_DIR": str(Path(tmp) / "data"),
                "AETHRYX_RESOURCES_DIR": str(target),
            }), patch("aethryx_model_weights.find_model", return_value=None):
                def download(*, repo_id, local_dir):
                    self.assertEqual(repo_id, "VAST-AI/TripoSG")
                    destination = Path(local_dir)
                    destination.mkdir(parents=True)
                    (destination / "model_index.json").write_text("{}", encoding="utf-8")

                result = ensure_model_weights(
                    allow_download=True,
                    skip_background_removal=True,
                    downloader=download,
                )
            expected = target / "Models" / "pretrained_weights" / "TripoSG"
            self.assertEqual(result["triposg"], expected.resolve())
            self.assertTrue((expected / "model_index.json").is_file())

    def test_offline_download_error_is_recoverable(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / "heavy"
            with patch.dict(os.environ, {
                "AETHRYX_DATA_DIR": str(Path(tmp) / "data"),
                "AETHRYX_RESOURCES_DIR": str(target),
            }), patch("aethryx_model_weights.find_model", return_value=None):
                with self.assertRaisesRegex(ModelWeightsError, "Comprueba la conexión") as raised:
                    ensure_model_weights(
                        allow_download=True,
                        skip_background_removal=True,
                        downloader=lambda **kwargs: (_ for _ in ()).throw(OSError("offline")),
                    )
            self.assertIn("offline", str(raised.exception))

    def test_generation_command_only_authorizes_download_when_requested(self):
        args = ("python", "triposg", "input.png", "out.glb", 50, -1, 42, 7.0)
        denied = generation_command(*args)
        authorized = generation_command(*args, allow_model_download=True)
        self.assertNotIn("--allow-model-download", denied)
        self.assertEqual(authorized[-1], "--allow-model-download")


if __name__ == "__main__":
    unittest.main()
