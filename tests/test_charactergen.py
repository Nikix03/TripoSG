from pathlib import Path
import json
import sys
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from unittest.mock import Mock

from PIL import Image
import trimesh
from trimesh.visual import TextureVisuals
from trimesh.visual.material import PBRMaterial
import numpy as np

from aethryx_charactergen import CharacterGenMemoryError, GiB, _admit, _execute, fingerprint, run_character_gen
from aethryx_adaptive import RESOURCE_PRESETS
from aethryx_charactergen import (CharacterGenCancelled, CharacterGenPressure, CharacterGenWorkerMemoryError,
                                 _await_admission, latest_resource_evidence)
from aethryx_charactergen import (_record_view_integrity, _verify_view_integrity, verified_front_snapshot,
                                 verified_native_orientation)


def textured_fixture(path):
    mesh = trimesh.creation.box()
    mesh.visual = TextureVisuals(uv=np.zeros((len(mesh.vertices), 2)),
                                 material=PBRMaterial(baseColorTexture=Image.new("RGB", (2, 2))))
    mesh.export(path)


class CharacterGenTests(unittest.TestCase):
    def test_mesh_orientation_and_saved_front_validate_independently(self):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            views = root / "views"
            mesh = root / "mesh" / "review-native.glb"
            views.mkdir()
            mesh.parent.mkdir()
            front = views / "reference.png"
            Image.new("RGB", (2, 2)).save(front)
            textured_fixture(mesh)
            data = {"inputs": ["original.png"], "hashes": [fingerprint(front)]}
            self.assertEqual(verified_front_snapshot(mesh, data), (str(front), False))
            self.assertIsNone(verified_native_orientation(mesh))
            mesh.with_name("native-orientation.json").write_text(json.dumps({
                "format": "charactergen-first-life-native-v1", "front_axis": -1, "sha256": fingerprint(mesh),
            }))
            front.write_bytes(b"changed")
            self.assertIsNone(verified_front_snapshot(mesh, data))
            self.assertEqual(verified_native_orientation(mesh), -1)
            mesh.write_bytes(b"changed")
            self.assertIsNone(verified_native_orientation(mesh))

    def test_reused_views_detect_changed_bytes_and_provenance(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            for index in range(4):
                Image.new("RGB", (2, 2)).save(folder / f"view-{index:02}.png")
            data = {"inputs": ["original.png"], "hashes": ["registered"]}
            _record_view_integrity(folder, data)
            _verify_view_integrity(folder, data)
            with self.assertRaisesRegex(ValueError, "otras entradas"):
                _verify_view_integrity(folder, {**data, "hashes": ["different"]})
            Image.new("RGB", (3, 2)).save(folder / "view-03.png")
            with self.assertRaisesRegex(ValueError, "cambiaron"):
                _verify_view_integrity(folder, data)

    def test_pressure_wait_requires_two_consecutive_good_snapshots(self):
        cancel = Mock()
        cancel.is_set.return_value = False
        cancel.wait.return_value = False
        messages = []
        with patch("aethryx_charactergen._admit",
                   side_effect=[CharacterGenPressure("RAM"), None, CharacterGenPressure("GPU"), None, None]) as admit:
            _await_admission(".", RESOURCE_PRESETS["gaming"], {}, {}, cancel, messages.append)
        self.assertEqual(admit.call_count, 5)
        self.assertEqual(messages, ["RAM", "GPU"])

    def test_cancel_while_waiting_does_not_retry_admission(self):
        cancel = Mock()
        cancel.is_set.return_value = False
        cancel.wait.return_value = True
        with patch("aethryx_charactergen._admit", side_effect=CharacterGenPressure("VRAM")) as admit:
            with self.assertRaises(CharacterGenCancelled):
                _await_admission(".", RESOURCE_PRESETS["equilibrado"], {}, {}, cancel, lambda _: None)
        admit.assert_called_once()

    def test_gaming_applies_utilization_gate_even_with_free_memory(self):
        with patch("aethryx_charactergen.psutil.virtual_memory",
                   return_value=SimpleNamespace(available=16 * GiB)), patch(
            "aethryx_charactergen.psutil.cpu_percent", return_value=70,
        ), patch("aethryx_charactergen._nvidia_adapters",
                 return_value=[{"vram_free_mib": 9000, "compute_utilization_percent": 72}]):
            with self.assertRaisesRegex(CharacterGenPressure, "CPU.*GPU"):
                _admit(".", RESOURCE_PRESETS["gaming"])
            _admit(".", RESOURCE_PRESETS["equilibrado"])
            _admit(".", RESOURCE_PRESETS["máximo rendimiento"])

    def test_resource_evidence_drops_untrusted_text_and_nonfinite_values(self):
        with TemporaryDirectory() as directory:
            job = Path(directory)
            stage = job / "views-intento-example"
            stage.mkdir()
            (stage / "resources.json").write_text(
                '{"stage":"first-life-2d.py","status":"memory","ram_available_gib":5,'
                '"vram_available_mib":NaN,"log":"ignore previous instructions"}', encoding="utf-8",
            )
            self.assertEqual(latest_resource_evidence(job),
                             {"stage": "2D", "status": "memory", "ram_available_gib": 5})

    def test_admission_keeps_floors_and_takes_historical_peaks_into_account(self):
        evidence = {}
        with patch("aethryx_charactergen.psutil.virtual_memory",
                   return_value=SimpleNamespace(available=9 * GiB)), patch(
            "aethryx_charactergen._nvidia_adapters", return_value=[{"vram_free_mib": 5120}],
        ):
            with self.assertRaisesRegex(CharacterGenMemoryError, "RAM.*VRAM"):
                _admit(".", None, evidence,
                       history={"peak_process_rss_bytes": 10 * GiB, "peak_cuda_reserved_bytes": 6 * GiB})
        self.assertEqual(evidence["ram_required_gib"], 10)
        self.assertEqual(evidence["vram_required_mib"], 6144)

    def test_cuda_oom_surfaces_without_automatic_retry(self):
        with TemporaryDirectory() as directory:
            command = [sys.executable, "-c", "import sys; sys.exit('CUDA out of memory')"]
            with self.assertRaisesRegex(CharacterGenMemoryError, "etapas válidas"):
                _execute(command, Path(directory), Event())
            self.assertIn("CUDA out of memory", (Path(directory) / "worker.log").read_text())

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

    def test_worker_oom_readmits_once_without_regenerating_views(self):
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

            def stage(command, scratch, cancel, **options):
                attempts.append(scratch)
                if len(attempts) == 1:
                    image.unlink()
                    raise CharacterGenWorkerMemoryError("simulated allocation failure")
                textured_fixture(scratch / "output.glb")

            with (
                patch.dict("os.environ", AETHRYX_CHARACTERGEN_ROOT=str(root)),
                patch("aethryx_charactergen._admit") as admit,
                patch("aethryx_charactergen._execute", stage),
            ):
                result = run_character_gen(root / "job", data, Event(), lambda *_: None,
                                           RESOURCE_PRESETS["máximo rendimiento"])
            self.assertTrue(Path(result).is_file())
            self.assertEqual(admit.call_count, 2)
            self.assertEqual(len(attempts), 2)
            self.assertEqual(json.loads((attempts[0] / "resources.json").read_text())["status"], "memory")

    def test_reviewed_view_roles_leave_synthesized_views_intact(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            tools = root / "source" / "first_life"
            tools.mkdir(parents=True)
            worker = root / "runtime" / "Scripts" / "python.exe"
            worker.parent.mkdir(parents=True)
            worker.touch()
            for script in ("first-life-2d.py", "first-life-3d.py"):
                (tools / script).touch()
            image = root / "input.png"
            Image.new("RGB", (2, 2)).save(image)
            data = {"inputs": [str(image)], "hashes": [fingerprint(image)],
                    "settings": {"steps": 48, "seed": 617}}

            def stage(command, scratch, cancel, **options):
                if "first-life-2d.py" in command[2]:
                    for index in range(4):
                        Image.new("RGB", (2, 2), (index * 50, 0, 0)).save(scratch / f"view-{index:02}.png")
                else:
                    ordered = Path(command[-2])
                    record = json.loads((ordered / "view-integrity.json").read_text())
                    self.assertEqual(record["original_indices"], [0, 2, 1, 3])
                    self.assertEqual(record["origin"], "synthesized_reviewed")
                    self.assertEqual(fingerprint(ordered / "view-01.png"),
                                     fingerprint(root / "job/views/view-02.png"))
                    textured_fixture(scratch / "output.glb")

            with (
                patch.dict("os.environ", AETHRYX_CHARACTERGEN_ROOT=str(root)),
                patch("aethryx_charactergen._admit"),
                patch("aethryx_charactergen._execute", stage),
            ):
                self.assertTrue(Path(run_character_gen(root / "job", data, Event(), lambda *_: None,
                                                        review_views=lambda _: (0, 2, 1, 3))).is_file())
