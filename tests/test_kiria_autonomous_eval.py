from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from aethryx_kiria_developer import diagnose_traceback, retrieve_project_context


class KiriaAutonomousRetrievalEvaluation(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        files = {
            "feature.py": (
                "from engine import compile_mesh\n"
                "class AvatarBuilder:\n"
                "    def build(self):\n"
                "        return compile_mesh()\n"
            ),
            "engine.py": "def compile_mesh():\n    return 'glb'\n",
            "README.md": "# KIRIA guide\n## Running isolated tests\nUse the allowlisted runner.\n",
        }
        for name, text in files.items():
            (self.root / name).write_text(text, encoding="utf-8")
        listing = "\0".join(files).encode("utf-8") + b"\0"
        tracked = patch("aethryx_kiria_developer.run_worker_checked", return_value=listing)
        tracked.start()
        self.addCleanup(tracked.stop)

    def test_task_1_finds_a_method_with_line_citation(self):
        result = retrieve_project_context("Find where the AvatarBuilder build method is defined", self.root)
        self.assertIn("feature.py:3", [item["citation"] for item in result["matches"]])

    def test_task_2_finds_a_function_with_line_citation(self):
        result = retrieve_project_context("Locate compile_mesh function", self.root)
        self.assertIn("engine.py:1", [item["citation"] for item in result["matches"]])

    def test_task_3_finds_documentation_without_prefix_commands(self):
        result = retrieve_project_context("How run isolated tests?", self.root)
        self.assertIn("README.md:2", [item["citation"] for item in result["matches"]])

    def test_task_4_resolves_a_local_module_dependency(self):
        result = retrieve_project_context("Which dependency does feature module import?", self.root)
        feature = next(item for item in result["matches"] if item["file"] == "feature.py")
        self.assertEqual(feature["dependencies"][0]["file"], "engine.py")

    def test_task_5_limits_traceback_analysis_to_tracked_project_frames(self):
        result = diagnose_traceback(
            'Traceback (most recent call last):\n  File "feature.py", line 4, in build\n'
            "RuntimeError: build failed",
            self.root,
        )
        self.assertEqual(result["frames"][0]["citation"], "feature.py:4")


if __name__ == "__main__":
    unittest.main()
