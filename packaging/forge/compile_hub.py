"""Build the independent Forge Hub without Torch or the Studio rendering stack."""

import argparse
import os
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-dir", required=True, type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    build = args.build_dir.resolve()
    build.mkdir(parents=True)
    env = dict(os.environ, PYTHONPATH=str(root / ".venv" / "Lib" / "site-packages"))
    command = [
        sys.executable, "-m", "PyInstaller", "--onedir", "--windowed",
        "--name", "AETHRYXHub", "--paths", str(root), "--specpath", str(build),
        "--workpath", str(build / "work"), "--distpath", str(build / "dist"),
        "--add-data", f"{root / 'LICENSE'}:.", "--add-data", f"{root / 'NOTICE'}:.",
    ]
    for module in ("torch", "torchvision", "numpy", "scipy", "vtk", "pyvista",
                   "diffusers", "transformers", "openvino", "cv2", "matplotlib", "trimesh",
                   "aethryx_anatomy", "aethryx_reference", "aethryx_modular"):
        command.extend(("--exclude-module", module))
    command.append(str(root / "aethryx_hub.py"))
    subprocess.run(command, cwd=root, env=env, check=True)


if __name__ == "__main__":
    main()
