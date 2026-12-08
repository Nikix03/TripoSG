"""Compare local ISNet masks and worker priorities sequentially."""

import argparse
import json
import os
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
from PIL import Image

from aethryx_adaptive import RESOURCE_PRESETS
from aethryx_inference_backend import default_openvino_python
from aethryx_reference import AnimeSilhouette
from aethryx_workers import run_worker_checked


def benchmark(image_path):
    with Image.open(image_path) as source:
        image = source.convert("RGB")
    segmenter = AnimeSilhouette()
    segmenter.backend.python = default_openvino_python()
    segmenter.backend.mode = "off"
    started = perf_counter()
    cpu_mask = np.asarray(segmenter.predict(image)) >= 128
    result = {"size": list(image.size), "cpu_seconds": perf_counter() - started, "profiles": []}
    segmenter.backend.mode = "prefer-npu"
    for name in ("gaming", "equilibrado", "máximo rendimiento", "gaming"):
        policy = RESOURCE_PRESETS[name]
        os.environ["AETHRYX_PERFORMANCE_MODE"] = name
        priority = run_worker_checked(
            [sys.executable, "-c", "import psutil; print(psutil.Process().nice())"],
            timeout=15, creationflags=policy.creation_flags, text=True,
        ).strip()
        started = perf_counter()
        mask = np.asarray(segmenter.predict(image)) >= 128
        elapsed = perf_counter() - started
        union = (cpu_mask | mask).sum()
        result["profiles"].append({
            "profile": name, "priority_class": priority, "seconds": elapsed,
            "threshold_iou": float((cpu_mask & mask).sum() / union) if union else None,
            **segmenter.backend.last_run,
        })
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(benchmark(args.image), stream, ensure_ascii=False, indent=2, allow_nan=False)
