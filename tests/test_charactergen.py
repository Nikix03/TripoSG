from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch

from PIL import Image
import trimesh
from trimesh.visual import TextureVisuals
from trimesh.visual.material import PBRMaterial
import numpy as np

from aethryx_charactergen import _execute, fingerprint, run_character_gen


def textured_fixture(path):
    mesh = trimesh.creation.box()
    mesh.visual = TextureVisuals(uv=np.zeros((len(mesh.vertices), 2)),
                                 material=PBRMaterial(baseColorTexture=Image.new("RGB", (2, 2))))
    mesh.export(path)


class CharacterGenTests(unittest.TestCase):
    def test_progress_counts_only_denoising_units(self):
        with TemporaryDirectory() as directory:
            reported = []
            output = "Loading | 1/3 [\nInference start\n| 1/3 [\r| 1/3 [\r| 2/4 [\r| 3/3 [\n"
            command = [sys.executable, "-c", f"import sys; sys.stdout.write({output!r})"]
            _execute(command, Path(directory), Event(), steps=3,
                     on_progress=lambda *progress: reported.append(progress))
            self.assertEqual(reported, [(1, 3), (3, 3)])

    def test_existing_result_is_copied_and_reopened_offline(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            original = folder / "original.glb"
            textured_fixture(original)
            data = {"existing_mesh": str(original), "hashes": [fingerprint(original)]}
            callbacks = []
            with patch("aethryx_charactergen._execute") as execute:
                result = run_character_gen(folder / "job", data, Event(), lambda *stage: callbacks.append(stage))
                self.assertEqual(fingerprint(result), data["hashes"][0])
                self.assertEqual(result, run_character_gen(folder / "job", data, Event(), self.fail))
                execute.assert_not_called()
            self.assertEqual(len(callbacks), 1)

    def test_failed_3d_preserves_views_for_retry(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            tools = root / "source" / "first_life"
            tools.mkdir(parents=True)
            worker = root / "runtime" / "Scripts" / "python.exe"
            worker.parent.mkdir(parents=True)
            worker.touch()
            (tools / "first-life-3d.py").touch()
            image = root / "input.png"
            Image.new("RGB", (2, 2)).save(image)
            data = {"inputs": [str(image)] * 4, "hashes": [fingerprint(image)] * 4}
            attempts = []

            def stage(command, scratch, cancel):
                attempts.append(scratch)
                if len(attempts) == 1:
                    raise ValueError("3D failed")
                textured_fixture(scratch / "output.glb")

            with patch.dict("os.environ", AETHRYX_CHARACTERGEN_ROOT=str(root)), \
                    patch("aethryx_charactergen._admit"), patch("aethryx_charactergen._execute", stage):
                with self.assertRaisesRegex(ValueError, "3D failed"):
                    run_character_gen(root / "job", data, Event(), lambda *_: None)
                image.unlink()
                result = run_character_gen(root / "job", data, Event(), lambda *_: None)
                self.assertTrue(Path(result).is_file())
                self.assertTrue(attempts[0].is_dir())
