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

    def test_export_description_is_opt_in_and_filters_sensitive_lines(self):
        with TemporaryDirectory() as folder:
            store = LocalFeedback(Path(folder) / "feedback.db")
            text = "Visible description\nBearer hidden-value\nC:\\Users\\Local\\project.aeth"
            first = store.record("sugerencia", "general", "unclassified", text, consent=True)
            second = store.record("sugerencia", "general", "unclassified", "Different request", consent=True)
            self.assertNotEqual(first, second)
            self.assertNotIn("description", store.export_summary(first))
            summary = store.export_summary(first, include_description=True)["description"]
            self.assertIn("Visible description", summary)
            self.assertNotIn("hidden-value", summary)
            self.assertNotIn("project.aeth", summary)

    def test_expired_reports_are_removed_when_consulted(self):
        from unittest.mock import patch
        with TemporaryDirectory() as folder:
            store = LocalFeedback(Path(folder) / "feedback.db")
            with patch("aethryx_feedback.time", return_value=1):
                store.record("sugerencia", "general", "unclassified", "Expired", consent=True)
            with patch("aethryx_feedback.time", return_value=31 * 86400):
                self.assertEqual(store.entries(), [])
