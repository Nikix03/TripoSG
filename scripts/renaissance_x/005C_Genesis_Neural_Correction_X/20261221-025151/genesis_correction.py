import sys
import json
import shutil
import inspect
import traceback
import threading
from pathlib import Path
from time import perf_counter

from aethryx_charactergen import (
    run_character_gen,
    fingerprint
)
from aethryx_focus import character_root

source = Path(sys.argv[1])
out = Path(sys.argv[2])

print("=== GENESIS NEURAL CORRECTION X ===", flush=True)

runtime = Path(character_root())
tools = runtime / "source" / "first_life"

print("RUNTIME:", runtime, flush=True)

# Preserve the real engine implementation for inspection.
engine_audit = out / "ENGINE_SOURCE"
engine_audit.mkdir(exist_ok=True)

for name in ("first-life-2d.py", "first-life-3d.py"):
    path = tools / name
    if path.is_file():
        shutil.copy2(path, engine_audit / name)

# Find camera and texture projection configuration.
keywords = (
    "back_projection",
    "azimuth",
    "elevation",
    "camera_pose",
    "camera_poses",
    "view_order",
    "extrinsic",
    "projection"
)

matches = []

for path in (runtime / "source").rglob("*.py"):
    try:
        lines = path.read_text(
            encoding="utf-8",
            errors="replace"
        ).splitlines()

        for index, line in enumerate(lines, 1):
            if any(k in line.lower() for k in keywords):
                matches.append(
                    f"{path}:{index}: {line.strip()}"
                )
    except OSError:
        continue

(out / "CAMERA_PROJECTION_REPORT.txt").write_text(
    "\n".join(matches),
    encoding="utf-8"
)

views = {
    "right": source / "00_RIGHT.png",
    "back": source / "01_BACK.png",
    "left": source / "02_LEFT.png",
    "front": source / "03_FRONT.png"
}

for name, path in views.items():
    if not path.is_file():
        raise FileNotFoundError(path)

variants = {
    "A_Original": [
        "right", "back", "left", "front"
    ],
    "B_Side_Correction": [
        "left", "back", "right", "front"
    ],
    "C_Front_Correction": [
        "right", "front", "left", "back"
    ]
}

results = []

for name, order in variants.items():

    print("\n=== " + name + " ===", flush=True)
    print("ORDER:", order, flush=True)

    started = perf_counter()

    target = out / name
    target.mkdir(exist_ok=True)

    inputs = [str(views[role]) for role in order]

    data = {
        "inputs": inputs,
        "hashes": [fingerprint(p) for p in inputs],
        "settings": {
            "steps": 50,
            "seed": 42
        }
    }

    try:
        mesh = run_character_gen(
            target / "CharacterGen",
            data,
            threading.Event(),
            lambda stage, label: print(
                f"[{stage}] {label}",
                flush=True
            )
        )

        result = {
            "name": name,
            "status": "completed",
            "order": order,
            "mesh": str(mesh),
            "seconds": round(
                perf_counter() - started, 2
            )
        }

    except Exception as exc:
        traceback.print_exc()

        result = {
            "name": name,
            "status": "failed",
            "order": order,
            "error": str(exc)
        }

    results.append(result)

    (out / "NEURAL_COMPARISON.json").write_text(
        json.dumps(results, indent=2),
        encoding="utf-8"
    )

    print(json.dumps(result, indent=2), flush=True)

if not any(r["status"] == "completed" for r in results):
    raise RuntimeError("All variants failed")

print("GENESIS_NEURAL_COMPARISON_FINISHED", flush=True)
