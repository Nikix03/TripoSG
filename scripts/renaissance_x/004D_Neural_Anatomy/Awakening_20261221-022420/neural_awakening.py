import sys
import json
import time
import traceback
from pathlib import Path
from threading import Event

root = Path.cwd()
sys.path.insert(0, str(root))

import numpy as np
import cv2
from PIL import Image

from aethryx_engines import prepare_character_alpha
from aethryx_charactergen import (
    run_character_gen,
    fingerprint
)
from aethryx_focus import character_root

base = Path(sys.argv[1])
out = Path(sys.argv[2])

source = base / "01_FRONT.png"
alpha = out / "Niki_Alpha.png"
reference = out / "Niki_Neural_Input.png"

started = time.perf_counter()

try:
    print("=== AETHRYX NEURAL AWAKENING ===")
    print("CharacterGen:", character_root())

    if not source.is_file():
        raise FileNotFoundError(source)

    print("STAGE 0: Character segmentation")

    from shutil import copyfile
    copyfile(out / "Recovered_Alpha.png", alpha)
    result = {"status": "available", "provider": "rembg-isnet"}

    print("Segmentation:", result)

    if not alpha.is_file():
        raise RuntimeError(
            "Segmentation unavailable. "
            "Inspect segmentation result."
        )

    image = Image.open(alpha).convert("RGBA")
    rgba = np.array(image)

    mask = (rgba[:, :, 3] > 127).astype(np.uint8)

    count, labels, stats, centers = (
        cv2.connectedComponentsWithStats(
            mask, connectivity=8
        )
    )

    if count < 2:
        raise RuntimeError("Empty character mask")

    main = 1 + np.argmax(
        stats[1:, cv2.CC_STAT_AREA]
    )

    clean = labels == main
    retained = clean.sum() / max(mask.sum(), 1)

    print("Foreground components:", count - 1)
    print("Retained foreground:", round(retained, 4))

    if retained < 0.75:
        raise RuntimeError(
            "Mask too fragmented. Manual review required."
        )

    rgba[:, :, 3] = np.where(
        clean,
        rgba[:, :, 3],
        0
    )

    rgba[~clean, :3] = 0

    image = Image.fromarray(rgba, "RGBA")
    bbox = image.getbbox()

    if bbox is None:
        raise RuntimeError("Invalid character bounds")

    image = image.crop(bbox)

    canvas = Image.new(
        "RGBA",
        (1024, 1024),
        (0, 0, 0, 0)
    )

    image.thumbnail(
        (944, 944),
        Image.Resampling.LANCZOS
    )

    canvas.paste(
        image,
        (
            (1024 - image.width) // 2,
            (1024 - image.height) // 2
        )
    )

    canvas.save(reference)

    print("REFERENCE_READY:", reference)

    data = {
        "inputs": [str(reference)],
        "hashes": [fingerprint(reference)],
        "settings": {
            "steps": 30,
            "seed": 42
        }
    }

    def stage(number, label):
        print(
            f"STAGE {number}: {label}",
            flush=True
        )

    print("STARTING_CHARACTERGEN", flush=True)

    mesh = run_character_gen(
        out / "CharacterGen",
        data,
        Event(),
        stage
    )

    report = {
        "status": "completed",
        "mesh": str(mesh),
        "reference": str(reference),
        "elapsed_seconds": round(
            time.perf_counter() - started, 2
        ),
        "retained_foreground": float(retained),
        "settings": data["settings"]
    }

    (out / "NEURAL_RESULT.json").write_text(
        json.dumps(report, indent=2),
        encoding="utf-8"
    )

    print(json.dumps(report, indent=2))
    print("NEURAL_AWAKENING_COMPLETE")

except Exception:
    traceback.print_exc()
    sys.exit(1)
