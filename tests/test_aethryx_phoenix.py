import base64
import hashlib
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from aethryx_phoenix import (_archive_files, _transaction_lock, activate_archive, recover_activation,
                            rollback_activation, stage_release)


class PhoenixTests(unittest.TestCase):
    def test_recovery_respects_live_kernel_lock_and_preserves_projects(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            project = root / "keep.aeth"
            project.write_bytes(b"keep")
            staging = root / ("0.1.0-prealpha.4-" + "a" * 32)
            staging.mkdir()
            (staging / "partial.bin").touch()
            (root / ".pending.json").write_text(json.dumps({"directory": staging.name}), encoding="utf-8")
            with _transaction_lock(root), self.assertRaises(OSError):
                recover_activation(root)
            self.assertTrue(staging.is_dir())
            recover_activation(root)
            self.assertFalse(staging.exists())
            self.assertEqual(project.read_bytes(), b"keep")

    def test_windows_archive_validation_rejects_collisions_and_unsafe_paths(self):
        with TemporaryDirectory() as folder:
            for names in (("Dir/a", "dir/b"), ("A.exe", "a.exe"), ("NUL.txt",),
                          ("a", "a/b"), ("a" * 240,), ("../x",)):
                data = BytesIO()
                with ZipFile(data, "w") as archive:
                    for name in names:
                        archive.writestr(name, b"x")
                with ZipFile(data) as archive, self.assertRaises(ValueError):
                    _archive_files(archive, Path(folder))

    def setUp(self):
        self.payload = b"test payload"
        self.manifest = {
            "schema": 1, "version": "0.1.0-prealpha.3", "channel": "prealpha",
            "expires": "2099-01-01T00:00:00+00:00", "platform": "windows-x64",
            "min_windows_build": 22621, "size": len(self.payload),
            "sha256": hashlib.sha256(self.payload).hexdigest(),
            "url": "https://github.com/Nikix03/TripoSG/releases/download/v0.1.0-prealpha.3/Studio.exe",
        }

    def stage(self, folder, *, payload=None, authentic=True, installed="0.1.0-prealpha.2"):
        return stage_release(
            json.dumps(self.manifest).encode(), b"signature", {}, folder,
            installed=installed, channel="prealpha", windows_build=26300,
            verify=lambda *_: authentic, opener=lambda _: BytesIO(self.payload if payload is None else payload),
        )

    def test_stages_verified_payload(self):
        with TemporaryDirectory() as folder:
            self.assertEqual(self.stage(folder).read_bytes(), self.payload)

    def test_rejects_invalid_signature_corruption_truncation_and_downgrade(self):
        with TemporaryDirectory() as folder:
            for options in ({"authentic": False}, {"payload": b"x" * len(self.payload)},
                            {"payload": b"short"}, {"installed": "0.1.0-prealpha.4"}):
                with self.assertRaises(ValueError):
                    self.stage(folder, **options)
                self.assertEqual(list(Path(folder).iterdir()), [])

    def test_rejects_incompatible_build_and_low_disk(self):
        with TemporaryDirectory() as folder:
            self.manifest["min_windows_build"] = 99999
            with self.assertRaises(ValueError):
                self.stage(folder)
            self.manifest["min_windows_build"] = 22621
            with patch("aethryx_phoenix.shutil.disk_usage") as usage:
                usage.return_value.free = 0
                with self.assertRaises(OSError):
                    self.stage(folder)
            self.assertEqual(list(Path(folder).iterdir()), [])

    def test_interrupted_transfer_cleans_only_its_own_staging_file(self):
        class Interrupted(BytesIO):
            def read(self, _):
                raise ConnectionError("lost connection")

        with TemporaryDirectory() as folder:
            project = Path(folder) / "preserve.aeth"
            project.write_bytes(b"keep")
            with self.assertRaises(ConnectionError):
                stage_release(json.dumps(self.manifest).encode(), b"signature", {}, folder,
                              installed="0.1.0-prealpha.2", channel="prealpha", windows_build=26300,
                              verify=lambda *_: True, opener=lambda _: Interrupted())
            self.assertEqual(list(Path(folder).iterdir()), [project])
            self.assertEqual(project.read_bytes(), b"keep")

    def test_failed_activation_preserves_active_version_and_projects_then_rolls_back(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            archive = root / "trial.zip"
            project = root / "keep.aeth"
            project.write_bytes(b"keep")

            def verify(raw, proof, _key):
                return hashlib.sha256(raw).digest() == proof

            def activate(version, *, health=True, name="AETHRYXStudio.exe"):
                with ZipFile(archive, "w") as bundle:
                    bundle.writestr(name, self.payload)
                data = archive.read_bytes()
                manifest = {**self.manifest, "version": version,
                            "url": f"https://github.com/Nikix03/TripoSG/releases/download/{version}/Studio.zip",
                            "sha256": hashlib.sha256(data).hexdigest(), "size": len(data),
                            "unpacked_size": len(self.payload),
                            "files": {name: hashlib.sha256(self.payload).hexdigest()}}
                raw = json.dumps(manifest).encode()
                return activate_archive(archive, raw, hashlib.sha256(raw).digest(), {}, root,
                                        installed="0.1.0-prealpha.2", channel="prealpha",
                                        windows_build=26300, smoke=lambda _: health, verify=verify)

            first = activate("0.1.0-prealpha.3")
            state = root / "versions.json"
            before = state.read_bytes()
            with self.assertRaises(RuntimeError):
                activate("0.1.0-prealpha.4", health=False)
            with self.assertRaises(ValueError):
                activate("0.1.0-prealpha.4", name="../keep.aeth")
            self.assertEqual(state.read_bytes(), before)
            self.assertEqual(project.read_bytes(), b"keep")
            activate("0.1.0-prealpha.4")
            intact = state.read_bytes()
            altered = json.loads(intact)
            altered["evidence"]["0.1.0-prealpha.3"]["manifest"] = base64.b64encode(b"{}").decode()
            state.write_text(json.dumps(altered), encoding="utf-8")
            with self.assertRaises(ValueError):
                rollback_activation(root, smoke=lambda _: self.fail("must not run"), public_key={}, verify=verify)
            state.write_bytes(intact)
            self.assertEqual(rollback_activation(root, smoke=lambda _: True, public_key={},
                                                 verify=verify), first)
            with self.assertRaises(ValueError):
                activate("0.1.0-prealpha.4")
