"""Build the internal editor using PyInstaller in the dedicated Forge runtime."""
import os
from pathlib import Path
import subprocess
import sys


def main():
    root = Path(__file__).resolve().parents[2]
    build = root / "external" / "forge-build" / "editor"
    build.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PYTHONPATH=str(root / ".venv" / "Lib" / "site-packages"))
    command = [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--onedir", "--windowed",
        "--additional-hooks-dir", str(root / "packaging" / "forge" / "hooks"),
        "--name", "AETHRYXStudio", "--paths", str(root), "--specpath", str(build),
        "--workpath", str(build / "work"), "--distpath", str(build / "dist"),
        "--add-data", f"{root / 'assets' / 'genesis' / 'humanoid-base.ply'}:assets/genesis",
        "--add-data", f"{root / 'README.md'}:.",
    ]
    for module in ("torch", "torchvision", "diffusers", "transformers", "mediapipe",
                   "openvino", "pymeshlab", "IPython", "PyQt5", "PySide6", "numba", "llvmlite"):
        command.extend(("--exclude-module", module))
    command.append(str(root / "packaging" / "forge" / "editor.py"))
    return subprocess.call(command, cwd=root, env=env)


if __name__ == "__main__":
    raise SystemExit(main())
