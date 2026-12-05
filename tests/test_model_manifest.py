from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from aethryx_model_weights import verify_model_manifest


class ModelManifestTests(unittest.TestCase):
    def test_distinguishes_verified_missing_and_modified_files(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "verified").write_bytes(b"expected")
            (root / "modified").write_bytes(b"changed")
            digest = sha256(b"expected").hexdigest()
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({
                "files": {name: digest for name in ("verified", "modified", "missing")},
            }), encoding="utf-8")
            self.assertEqual(verify_model_manifest(root, manifest), {
                "verified": "verified", "modified": "hash_mismatch", "missing": "missing",
            })
            manifest.write_text(json.dumps({"files": {"../outside": digest}}), encoding="utf-8")
            with self.assertRaises(ValueError):
                verify_model_manifest(root, manifest)
