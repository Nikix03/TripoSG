from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch

from aethryx_kiria_developer import (
    answer_developer_question, diagnose_traceback, retrieve_project_context, run_developer_tests,
)
from aethryx_kiria_memory import KiriaMemory


class KiriaDeveloperTests(unittest.TestCase):
    def test_locates_symbols_without_import_and_hides_untracked_sources(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "code.py").write_text("raise RuntimeError()\nclass Example:\n    def find(self): pass\n")
            (root / "private.py").write_text("def find(): pass\n")
            with patch("aethryx_kiria_developer.run_worker_checked", return_value=b"code.py\0"):
                matches = answer_developer_question("codigo find", root)["matches"]
            self.assertEqual(matches, [{"file": "code.py", "line": 3, "symbol": "Example.find", "kind": "function"}])

    def test_docs_search_excludes_fenced_code(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "notes.md"
            path.write_text("# Visible\n~~~python\n# Hidden\n~~~\n", encoding="utf-8")
            with patch("aethryx_kiria_developer.run_worker_checked", return_value=b"notes.md\0"):
                self.assertFalse(answer_developer_question("docs hidden", path.parent)["matches"])
                excerpt = answer_developer_question("leer docs notes.md 1", path.parent)["matches"][0]
                self.assertEqual(excerpt["source"], "local_document")

    def test_test_targets_are_not_commands(self):
        with self.assertRaisesRegex(ValueError, "lista permitida"):
            run_developer_tests("oneclick -c echo")
        cancelled = Event()
        cancelled.set()
        with self.assertRaisesRegex(InterruptedError, "antes de iniciarse"):
            run_developer_tests("developer", cancel=cancelled)

    def test_natural_language_retrieval_cites_symbols_and_local_dependencies(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "widget.py").write_text(
                "class Avatar:\n    def build(self):\n        return True\n", encoding="utf-8",
            )
            (root / "consumer.py").write_text("from widget import Avatar\n", encoding="utf-8")
            (root / "guide.md").write_text(
                "## Avatar build process\nUse the builder for generation.\n", encoding="utf-8",
            )
            tracked = b"widget.py\0consumer.py\0guide.md\0"
            with patch("aethryx_kiria_developer.run_worker_checked", return_value=tracked):
                result = retrieve_project_context("Where is the Avatar build process defined?", root)
                dependency = retrieve_project_context("consumer widget dependency", root)
            self.assertEqual(result["status"], "available")
            self.assertLessEqual(result["context_chars"], 1800)
            self.assertTrue(any(hit["citation"] == "widget.py:2" for hit in result["matches"]))
            consumer = next(hit for hit in dependency["matches"] if hit["file"] == "consumer.py")
            self.assertEqual(consumer["dependencies"][0]["file"], "widget.py")

    def test_traceback_retrieval_is_limited_to_tracked_project_files(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "module.py").write_text("def run():\n    return 1 / 0\n", encoding="utf-8")
            with patch("aethryx_kiria_developer.run_worker_checked", return_value=b"module.py\0"):
                result = diagnose_traceback(
                    'Traceback (most recent call last):\n  File "module.py", line 2, in run\n'
                    '  File "C:/private/secret.py", line 7, in run\nZeroDivisionError: division by zero',
                    root,
                )
            self.assertEqual(result["summary"], "ZeroDivisionError: division by zero")
            self.assertEqual([frame["citation"] for frame in result["frames"]], ["module.py:2"])

    def test_retrieval_redacts_secrets_and_ignores_sensitive_paths(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "source.py").write_text(
                'API_TOKEN = "' + 'github_pat_' + ('A' * 24) + '"\n', encoding="utf-8",
            )
            (root / "secrets.py").write_text("def hidden(): pass\n", encoding="utf-8")
            with patch("aethryx_kiria_developer.run_worker_checked",
                       return_value=b"source.py\0secrets.py\0"):
                result = retrieve_project_context("API token", root)
            serialized = str(result)
            self.assertNotIn("github_pat_", serialized)
            self.assertNotIn("secrets.py", serialized)

    def test_keeps_developer_notes_separate_from_conversation(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "memory.sqlite3"
            KiriaMemory(path).save_developer_note("tarea", "Revisar la próxima malla.")
            memory = KiriaMemory(path)
            self.assertEqual(memory.entries(), [])
            self.assertEqual(memory.developer_notes()[0][1:], ("tarea", "Revisar la próxima malla."))
