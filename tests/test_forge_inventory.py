import ast
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.forge_inventory import payload_inventory, runtime_inventory


class ForgeInventoryTests(unittest.TestCase):
    def test_triposg_worker_local_imports_are_included_as_source(self):
        root = Path(__file__).resolve().parents[1]
        build = run_path(str(root / "packaging" / "forge" / "compile_editor.py"))
        pending = [root / "scripts" / "inference_triposg.py"]
        scanned = set()
        while pending:
            source = pending.pop()
            if source in scanned:
                continue
            scanned.add(source)
            for statement in ast.parse(source.read_text(encoding="utf-8")).body:
                if isinstance(statement, ast.ImportFrom) and statement.module:
                    dependency = root / f"{statement.module}.py"
                    if dependency.is_file():
                        self.assertIn(dependency.name, build["WORKER_SOURCE"])
                        pending.append(dependency)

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

    def test_inventory_accepts_triposg_model_source_and_worker_ca_bundle(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "AETHRYXStudio.exe").touch()
            paths = (
                "_internal/worker-code/triposg/models/autoencoders/model.py",
                "_internal/worker-python/Lib/site-packages/pip/_vendor/certifi/cacert.pem",
            )
            for name in paths:
                file = root / name
                file.parent.mkdir(parents=True)
                file.touch()
            self.assertEqual(len(payload_inventory(root)), 3)
            (root / "_internal/worker-code/triposg/models/checkpoint.safetensors").touch()
            with self.assertRaises(ValueError):
                payload_inventory(root)
