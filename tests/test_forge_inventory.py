from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.forge_inventory import payload_inventory, runtime_inventory


class ForgeInventoryTests(unittest.TestCase):
    def test_inventory_keeps_personal_data_outside_installation(self):
        with patch("scripts.forge_inventory.distributions", return_value=[]):
            result = runtime_inventory("0.1.0-prealpha.1")
        layout = result["layout"]
        for category in ("models", "projects", "cache", "settings", "logs"):
            self.assertNotIn("{install}", layout[category])
        self.assertEqual(result["redistribution_review"], "pending")

    def test_inventory_requires_version(self):
        with self.assertRaises(ValueError):
            runtime_inventory("develop")

    def test_payload_inventory_hashes_files_and_rejects_projects(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "_internal").mkdir()
            executable = root / "AETHRYXStudio.exe"
            executable.write_bytes(b"abc")
            self.assertEqual(payload_inventory(root), [{
                "path": "AETHRYXStudio.exe", "bytes": 3,
                "sha256": "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
            }])
            (root / "_internal" / "personal.aeth").touch()
            with self.assertRaises(ValueError):
                payload_inventory(root)

    def test_only_expected_public_pem_is_allowed(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            ca_dir = root / "_internal" / "certifi"
            ca_dir.mkdir(parents=True)
            (root / "AETHRYXStudio.exe").touch()
            (ca_dir / "cacert.pem").touch()
            self.assertEqual(len(payload_inventory(root)), 2)
            (ca_dir / "private.pem").touch()
            with self.assertRaises(ValueError):
                payload_inventory(root)
