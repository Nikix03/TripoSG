from pathlib import Path
import json
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from aethryx_kiria_patch import (
    apply_reviewed_patch, inspect_patch, record_action, rollback_reviewed_patch,
)


_PATCH = """diff --git a/module.py b/module.py
--- a/module.py
+++ b/module.py
@@ -1 +1 @@
-value = 1
+value = 2
"""


class KiriaPatchTests(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        subprocess.run(["git", "checkout", "-q", "-b", "copilot/kiria-autonomous"],
                       cwd=self.root, check=True)
        subprocess.run(["git", "config", "user.name", "KIRIA tests"], cwd=self.root, check=True)
        subprocess.run(["git", "config", "user.email", "kiria-tests@example.invalid"],
                       cwd=self.root, check=True)
        (self.root / "module.py").write_text("value = 1\n", encoding="utf-8")
        subprocess.run(["git", "add", "module.py"], cwd=self.root, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "fixture"], cwd=self.root, check=True)

    def test_patch_preview_is_read_only_and_shows_scope(self):
        preview = inspect_patch(_PATCH, self.root)
        self.assertEqual(preview["files"], ["module.py"])
        self.assertTrue(preview["write_required"])
        self.assertEqual((self.root / "module.py").read_text(encoding="utf-8"), "value = 1\n")

    def test_write_and_git_permissions_are_distinct_and_rollback_recovers(self):
        with self.assertRaises(PermissionError):
            apply_reviewed_patch(_PATCH, self.root, write_approved=True)
        with self.assertRaises(PermissionError):
            apply_reviewed_patch(_PATCH, self.root, git_approved=True)
        applied = apply_reviewed_patch(
            _PATCH, self.root, write_approved=True, git_approved=True,
        )
        self.assertEqual(applied["state"], "applied")
        self.assertEqual((self.root / "module.py").read_text(encoding="utf-8"), "value = 2\n")
        with self.assertRaises(PermissionError):
            rollback_reviewed_patch(applied["backup_id"], self.root)
        rollback = rollback_reviewed_patch(applied["backup_id"], self.root, rollback_approved=True)
        self.assertEqual(rollback["state"], "rolled_back")
        self.assertEqual((self.root / "module.py").read_text(encoding="utf-8"), "value = 1\n")

    def test_patch_cannot_overwrite_a_dirty_user_file(self):
        (self.root / "module.py").write_text("user = True\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "cambios del usuario"):
            apply_reviewed_patch(_PATCH, self.root, write_approved=True, git_approved=True)

    def test_patch_rejects_external_and_non_source_paths(self):
        outside = _PATCH.replace("module.py", "../outside.py")
        with self.assertRaises(ValueError):
            inspect_patch(outside, self.root)
        binary = _PATCH.replace("module.py", "image.png")
        with self.assertRaises(ValueError):
            inspect_patch(binary, self.root)

    def test_git_parsed_destinations_must_match_preview(self):
        from aethryx_kiria_patch import _git

        def query(root, args, **options):
            if args[:2] == ["apply", "--numstat"]:
                return "1\t1\tother.py\0"
            return _git(root, args, **options)

        with patch("aethryx_kiria_patch._git", side_effect=query):
            with self.assertRaisesRegex(ValueError, "no coinciden"):
                apply_reviewed_patch(_PATCH, self.root, write_approved=True, git_approved=True)
        self.assertEqual((self.root / "module.py").read_text(encoding="utf-8"), "value = 1\n")

    def test_rollback_refuses_to_overwrite_later_user_edits(self):
        applied = apply_reviewed_patch(
            _PATCH, self.root, write_approved=True, git_approved=True,
        )
        (self.root / "module.py").write_text("later_user_edit = True\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "no se sobrescribirá"):
            rollback_reviewed_patch(applied["backup_id"], self.root, rollback_approved=True)

    def test_action_log_keeps_only_bounded_metadata_in_worktree_git_dir(self):
        record_action(
            self.root / "state" / "autonomous-actions.jsonl", "task_started",
            task_hash="a" * 64, files=["module.py"], outcome="started",
        )
        log = self.root / "state" / "autonomous-actions.jsonl"
        event = json.loads(log.read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual(event["task_sha256"], "a" * 64)
        self.assertEqual(event["files"], ["module.py"])
        self.assertNotIn("task_text", event)
        with self.assertRaises(ValueError):
            record_action(self.root / "state" / "autonomous-actions.jsonl",
                          "task_started", files=["../outside.py"])


if __name__ == "__main__":
    unittest.main()
