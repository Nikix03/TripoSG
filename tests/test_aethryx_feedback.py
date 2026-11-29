import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from aethryx_feedback import LocalFeedback, classify_worker_error


class LocalFeedbackTests(unittest.TestCase):
    def test_declining_consent_does_not_create_a_report(self):
        with TemporaryDirectory() as folder:
            store = LocalFeedback(Path(folder) / "feedback.db")
            with self.assertRaises(PermissionError):
                store.record("error", "generacion", "cuda_memory")
            self.assertEqual(store.entries(), [])

    def test_duplicates_private_text_and_allowlisted_export(self):
        with TemporaryDirectory() as folder:
            store = LocalFeedback(Path(folder) / "feedback.db")
            message = "CUDA out of memory. token=private-value"
            data = ("error", "generacion", classify_worker_error(message), message)
            first = store.record(*data, consent=True)
            self.assertEqual(first, store.record(*data, consent=True))
            self.assertEqual(first, store.record(*data[:3], "Different details", consent=True))
            result = store.export_summary(first)
            self.assertEqual(result["occurrences"], 3)
            self.assertEqual(result["finding"], "cuda_memory")
            self.assertNotIn("private-value", json.dumps(result))
            self.assertTrue(store.forget(first))
            self.assertEqual(store.entries(), [])
