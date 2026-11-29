import hashlib
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from aethryx_phoenix import stage_release


class PhoenixTests(unittest.TestCase):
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
