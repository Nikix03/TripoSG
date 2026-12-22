import os
import subprocess
import sys
from pathlib import Path

from aethryx_sentinel import supervise_studio


EXE_DIR = os.path.dirname(os.path.abspath(sys.argv[0]))
ROOT = EXE_DIR

candidate = EXE_DIR
for _ in range(3):
    if os.path.isfile(os.path.join(candidate, "app.py")):
        ROOT = candidate
        break
    candidate = os.path.dirname(candidate)

PYTHON = os.path.join(ROOT, ".venv", "Scripts", "pythonw.exe")

if not os.path.isfile(PYTHON):
    PYTHON = os.path.join(
        os.path.dirname(ROOT),
        ".venv", "Scripts", "pythonw.exe"
    )
APP = os.path.join(ROOT, "app.py")


if not os.path.isfile(PYTHON):
    sys.exit("No se encontro el entorno Python de AETHRYX Studio.")

logs = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "AETHRYXStudio" / "Logs"
logs.mkdir(parents=True, exist_ok=True)
with (logs / "studio.log").open("ab") as journal:
    supervise_studio(
        [PYTHON, APP],
        cwd=ROOT,
        stdout=journal,
        stderr=subprocess.STDOUT,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
        | getattr(subprocess, "DETACHED_PROCESS", 0)
        | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
    )
