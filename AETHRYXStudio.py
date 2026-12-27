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

executable = "python.exe" if "--debug" in sys.argv else "pythonw.exe"
PYTHON = next((str(folder / ".venv" / "Scripts" / executable)
               for folder in (Path(ROOT), Path(ROOT).parent)
               if (folder / ".venv" / "Scripts" / executable).is_file()), "")
APP = os.path.join(ROOT, "app.py")


if not os.path.isfile(PYTHON):
    sys.exit("No se encontro el entorno Python de AETHRYX Studio.")

logs = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "AETHRYXStudio" / "Logs"
logs.mkdir(parents=True, exist_ok=True)
with (logs / "studio.log").open("ab") as journal:
    supervise_studio(
        [PYTHON, APP, *[arg for arg in sys.argv[1:] if arg!="--debug"]],
        cwd=ROOT,
        stdout=journal,
        stderr=subprocess.STDOUT,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
        | getattr(subprocess, "DETACHED_PROCESS", 0)
        | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
    )
