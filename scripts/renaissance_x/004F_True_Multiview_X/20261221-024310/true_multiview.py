import sys
import json
import time
from pathlib import Path
from threading import Event

sys.path.insert(0, str(Path.cwd()))

from aethryx_charactergen import (
    run_character_gen,
    fingerprint
)

out = Path(sys.argv[1])

inputs = [
    out / "00_RIGHT.png",
    out / "01_BACK.png",
    out / "02_LEFT.png",
    out / "03_FRONT.png"
]

for path in inputs:
    if not path.is_file():
        raise FileNotFoundError(path)

data = {
    "inputs": [str(p) for p in inputs],
    "hashes": [fingerprint(p) for p in inputs],
    "settings": {
        "steps": 30,
        "seed": 42
    }
}

started = time.perf_counter()

def stage(number, label):
    print(
        f"STAGE {number}: {label}",
        flush=True
    )

print("=== TRUE MULTIVIEW X ===")
print("Using four supplied views")
print("Skipping synthesized views")

mesh = run_character_gen(
    out / "CharacterGen",
    data,
    Event(),
    stage
)

report = {
    "status": "completed",
    "mesh": str(mesh),
    "elapsed_seconds": round(
        time.perf_counter() - started, 2
    ),
    "inputs": data["inputs"],
    "synthetic_side": "mirrored",
    "quality": "pending visual review"
}

(out / "NEURAL_RESULT.json").write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print(json.dumps(report, indent=2))
print("TRUE_MULTIVIEW_COMPLETE")
