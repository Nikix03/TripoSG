"""Consent-gated local records of abnormal Studio process exits."""

import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import NamedTemporaryFile

from studio_metadata import VERSION_LABEL


def sentinel_directory():
    return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "AETHRYXStudio" / "Sentinel"


def capture_enabled():
    return (sentinel_directory() / "enabled").is_file()


def set_capture_enabled(enabled):
    marker = sentinel_directory() / "enabled"
    if enabled:
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.touch()
    else:
        marker.unlink(missing_ok=True)


def supervise_studio(command, **kwargs):
    child = subprocess.Popen(command, **kwargs)
    status = child.wait()
    if status and capture_enabled():
        value = os.environ.get("AETHRYX_BUILD_COMMIT", "")
        notice = {"version": VERSION_LABEL, "commit": value if re.fullmatch("[0-9a-f]{7,40}", value) else None,
                  "stage": "studio", "exit_code": status}
        folder = sentinel_directory()
        with NamedTemporaryFile("w", encoding="utf-8", dir=folder, delete=False) as stream:
            path = Path(stream.name)
            json.dump(notice, stream, indent=2)
        try:
            path.replace(folder / "last-exit.json")
        finally:
            path.unlink(missing_ok=True)
    return status
