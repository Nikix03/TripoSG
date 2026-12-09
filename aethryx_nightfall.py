"""Persistent, bounded experiment records for offline avatar candidate review."""
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


def fingerprint(path):
    digest = sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def experiment_key(strategy, sources, parameters):
    """Include role, source content and parameters in the resume key."""
    spec = {"strategy": strategy, "sources": {role: fingerprint(path) for role, path in sources.items()},
            "parameters": parameters}
    encoded = json.dumps(spec, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return sha256(encoded).hexdigest()


class ExperimentJournal:
    """Archive each attempt once, including failures and explicit visual decisions."""

    def __init__(self, directory, max_attempts=2):
        if type(max_attempts) is not int or max_attempts < 1:
            raise ValueError("max_attempts must be a positive integer.")
        self.directory = Path(directory)
        self.max_attempts = max_attempts
        self.directory.mkdir(parents=True, exist_ok=True)

    def _path(self, key, attempt):
        if len(key) != 64 or any(c not in "0123456789abcdef" for c in key):
            raise ValueError("Invalid experiment key.")
        if type(attempt) is not int or not 1 <= attempt <= self.max_attempts:
            raise ValueError("Attempt exceeds the experiment budget.")
        return self.directory / f"{key}-{attempt}.json"

    def decision(self, key, *, artifacts=None):
        """Find the first unfinished attempt or an existing terminal disposition."""
        for attempt in range(1, self.max_attempts + 1):
            report = self._path(key, attempt)
            if not report.exists():
                return {"action": "run", "attempt": attempt}
            entry = json.loads(report.read_text(encoding="utf-8"))
            outcome = entry["outcome"]
            if outcome in {"rejected", "candidate"}:
                if artifacts is not None:
                    expected = entry["artifacts"]
                    if set(expected) != set(artifacts) or any(
                        not Path(path).is_file() or fingerprint(path) != expected[name]
                        for name, path in artifacts.items()
                    ):
                        return {"action": "inspect_artifacts", "entry": entry}
                return {"action": "reuse_review", "entry": entry}
            if outcome != "interrupted":
                raise ValueError("Invalid stored experiment outcome.")
        return {"action": "budget_exhausted"}

    def record(self, key, attempt, *, outcome, reason, defects, artifacts, metrics):
        if outcome not in {"interrupted", "rejected", "candidate"} or not reason.strip():
            raise ValueError("Record an outcome and its evidence.")
        if outcome == "candidate" and not artifacts:
            raise ValueError("A candidate must have an artifact.")
        destination = self._path(key, attempt)
        current = self.decision(key)
        if current != {"action": "run", "attempt": attempt}:
            raise ValueError("This attempt is already settled or out of sequence.")
        entry = {
            "key": key, "attempt": attempt, "outcome": outcome, "reason": reason,
            "defects": sorted(set(defects)), "artifacts": {name: fingerprint(path) for name, path in artifacts.items()},
            "metrics": metrics,
            # A review candidate is never an anatomical acceptance or an AutoRig authorization.
            "autorig_allowed": False,
        }
        payload = json.dumps(entry, indent=2, ensure_ascii=False, allow_nan=False)
        stream = NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.directory, delete=False)
        temp = Path(stream.name)
        try:
            with stream:
                stream.write(payload + "\n")
            os.link(temp, destination)
        finally:
            temp.unlink()
        return entry
