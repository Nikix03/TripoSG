"""Build the internal editor using PyInstaller in the dedicated Forge runtime."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile


WORKER_SOURCE = (
    "aethryx_adaptive.py",
    "aethryx_model_weights.py",
    "aethryx_runtime.py",
    "aethryx_workers.py",
    "aethryx_kiria_local.py",
    "aethryx_reference.py",
    "aethryx_engines.py",
    "studio_metadata.py",
)
PYTHON_PACKAGE_SHA256 = "dce409744b088f94c6e37ba41f8100c384c27e029e843237364c602d30d475e5"


def main():
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-dir", required=True, type=Path)
    parser.add_argument("--python-package", required=True, type=Path,
                        help="Official Windows x64 CPython 3.13.17 NuGet package")
    args = parser.parse_args()
    if sha256(args.python_package.read_bytes()).hexdigest() != PYTHON_PACKAGE_SHA256:
        parser.error("The CPython NuGet package does not match the reviewed SHA-256.")
    build = args.build_dir.resolve()
    build.mkdir(parents=True)
    env = dict(os.environ, PYTHONPATH=str(root / ".venv" / "Lib" / "site-packages"))
    command = [
        sys.executable, "-m", "PyInstaller", "--onedir", "--windowed",
        "--additional-hooks-dir", str(root / "packaging" / "forge" / "hooks"),
        "--name", "AETHRYXStudio", "--paths", str(root), "--specpath", str(build),
        "--workpath", str(build / "work"), "--distpath", str(build / "dist"),
        "--add-data", f"{root / 'assets' / 'genesis' / 'humanoid-base.ply'}:assets/genesis",
        "--add-data", f"{root / 'README.md'}:.",
        "--add-data", f"{root / 'unity' / 'com.nikix.aethryx'}:unity/com.nikix.aethryx",
    ]
    for filename in ("LICENSE", "NOTICE"):
        command.extend(("--add-data", f"{root / filename}:."))
    for filename in WORKER_SOURCE:
        command.extend(("--add-data", f"{root / filename}:worker-code"))
    for source_dir in ("scripts", "triposg"):
        for source in sorted((root / source_dir).rglob("*.py")):
            destination = Path("worker-code") / source.parent.relative_to(root)
            command.extend(("--add-data", f"{source}:{destination}"))
    for filename in ("AethryxProduction.cs","NikiFbxValidation.cs"):
        command.extend(("--add-data", f"{root / 'scripts' / filename}:worker-code/scripts"))
    for module in ("torch", "torchvision", "diffusers", "transformers", "mediapipe",
                   "openvino", "pymeshlab", "IPython", "PyQt5", "PySide6", "numba", "llvmlite"):
        command.extend(("--exclude-module", module))
    command.append(str(root / "packaging" / "forge" / "editor.py"))
    subprocess.run(command, cwd=root, env=env, check=True)
    runtime = build / "dist" / "AETHRYXStudio" / "_internal" / "worker-python"
    runtime.mkdir()
    with ZipFile(args.python_package) as package:
        for entry in package.infolist():
            if (entry.filename.startswith("tools/") and not entry.is_dir()
                    and not entry.filename.startswith("tools/Lib/site-packages/")):
                target = runtime / entry.filename.removeprefix("tools/")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(package.read(entry))


if __name__ == "__main__":
    raise SystemExit(main())
