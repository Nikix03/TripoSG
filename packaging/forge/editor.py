"""Entry point for the packaged editor."""
import subprocess
import sys

from aethryx_runtime import bundled_worker_python, worker_cwd, worker_environment
from app import main


if __name__ == "__main__":
    if sys.argv[1:] == ["--smoke-test"]:
        python = bundled_worker_python()
        if not python:
            raise RuntimeError("Forge worker Python is missing from the installed payload.")
        subprocess.run(
            [python, "-B", "-c", "import ctypes; import aethryx_model_weights"],
            cwd=worker_cwd(), env=worker_environment(), check=True, timeout=30,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    main()
