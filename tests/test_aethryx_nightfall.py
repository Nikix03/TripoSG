import tempfile
import unittest
from pathlib import Path

from aethryx_nightfall import ExperimentJournal, experiment_key


class ExperimentJournalTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "source"
        self.source.write_bytes(b"reference")
        self.key = experiment_key("local-head", {"reference": self.source}, {"steps": 50})
        self.journal = ExperimentJournal(self.root / "journal")

    def record(self, attempt, outcome):
        return self.journal.record(self.key, attempt, outcome=outcome, reason="review",
                                   artifacts={"local": self.source}, defects=["hands"], metrics={})

    def test_resume_budget(self):
        self.assertEqual(self.journal.decision(self.key), {"action": "run", "attempt": 1})
        with self.assertRaises(ValueError):
            self.record(2, "candidate")
        self.record(1, "interrupted")
        self.assertEqual(self.journal.decision(self.key), {"action": "run", "attempt": 2})
        self.record(2, "interrupted")
        self.assertEqual(self.journal.decision(self.key), {"action": "budget_exhausted"})

    def test_rejected_strategy_is_not_repeated(self):
        saved = self.record(1, "rejected")
        self.assertFalse(saved["autorig_allowed"])
        self.assertEqual(self.journal.decision(self.key), {"action": "reuse_review", "entry": saved})
        self.assertNotIn(str(self.root), str(saved))
        with self.assertRaises(ValueError):
            self.record(2, "candidate")

    def test_changed_input_or_parameters_change_the_key(self):
        self.assertNotEqual(self.key, experiment_key("local-head", {"reference": self.source}, {"steps": 60}))
        self.source.write_bytes(b"changed")
        self.assertNotEqual(self.key, experiment_key("local-head", {"reference": self.source}, {"steps": 50}))

    def test_recovery_checks_the_artifact_before_reusing_review(self):
        self.record(1, "candidate")
        artifacts = {"local": self.source}
        self.assertEqual(self.journal.decision(self.key, artifacts=artifacts)["action"], "reuse_review")
        self.assertEqual(self.journal.decision(self.key, artifacts={})["action"], "inspect_artifacts")
        self.source.write_bytes(b"modified")
        self.assertEqual(self.journal.decision(self.key, artifacts=artifacts)["action"], "inspect_artifacts")
