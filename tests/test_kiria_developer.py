from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from aethryx_kiria_developer import answer_developer_question, run_developer_tests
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

    def test_keeps_developer_notes_separate_from_conversation(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "memory.sqlite3"
            KiriaMemory(path).save_developer_note("tarea", "Revisar la próxima malla.")
            memory = KiriaMemory(path)
            self.assertEqual(memory.entries(), [])
            self.assertEqual(memory.developer_notes()[0][1:], ("tarea", "Revisar la próxima malla."))
