import json
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest
from unittest.mock import patch

from aethryx_sentinel import set_capture_enabled, supervise_studio


class SentinelTests(unittest.TestCase):
    def test_abnormal_exit_draft_requires_local_consent(self):
        with TemporaryDirectory() as directory, patch.dict("os.environ", {"LOCALAPPDATA": directory}):
            path = Path(directory) / "AETHRYXStudio" / "Sentinel" / "last-exit.json"
            cmd = [sys.executable, "-c", "raise SystemExit(7)"]
            self.assertEqual(supervise_studio(cmd), 7)
            self.assertFalse(path.exists())
            set_capture_enabled(True)
            with patch.dict("os.environ", {"AETHRYX_BUILD_COMMIT": "abcdef1"}):
                self.assertEqual(supervise_studio(cmd), 7)
            report = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(report["exit_code"], 7)
            self.assertEqual(report["commit"], "abcdef1")
            self.assertFalse(any(key in report for key in ("path", "traceback", "user")))
