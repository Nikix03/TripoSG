"""Compare sequential warm ONNX CPU and OpenVINO NPU on the same ISNet tensor."""

import argparse
import json
import os
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aethryx_geometry_recovery import sha256_file
from aethryx_reference import AnimeSilhouette, isnet_input
from aethryx_workers import run_worker_checked


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("image", "model", "openvino_python", "output"):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    args.output.mkdir()
    with Image.open(args.image) as image:
        tensor, _ = isnet_input(image)
    input_file, npu_output = (args.output / name for name in ("tensor.npy", "npu.npy"))
    np.save(input_file, tensor, allow_pickle=False)
    start = perf_counter()
    cpu = AnimeSilhouette(path=args.model)
    setup = perf_counter() - start
    timings = []
    for _ in range(11):
        start = perf_counter()
        (cpu_scores,) = cpu.session.run(None, {cpu.input.name: tensor})
        timings.append(perf_counter() - start)
    worker = Path(__file__).with_name("openvino_isnet_worker.py")
    env = dict(os.environ)
    env.setdefault("AETHRYX_OPENVINO_CACHE", str(args.output.parent / "OpenVINO"))
    start = perf_counter()
    npu = json.loads(run_worker_checked(
        [str(args.openvino_python), "-I", str(worker), "--benchmark", str(args.model.resolve()),
         str(input_file.resolve()), str(npu_output.resolve())], timeout=180, text=True, env=env,
    ))
    npu["whole_worker_seconds"] = perf_counter() - start
    npu_scores = np.load(npu_output, allow_pickle=False)
    if cpu_scores.shape != npu_scores.shape:
        raise ValueError("CPU and NPU output shapes differ.")
    if not np.isfinite(cpu_scores).all() or not np.isfinite(npu_scores).all():
        raise ValueError("CPU and NPU scores must be finite.")
    a, b = cpu_scores >= .5, npu_scores >= .5
    union = np.count_nonzero(a | b)
    report = {
        "input_sha256": sha256_file(args.image), "tensor_shape": list(tensor.shape),
        "onnx_cpu": {"setup_seconds": setup, "first_seconds": timings[0], "warm_seconds": timings[1:],
                     "warm_median_seconds": float(np.median(timings[1:]))},
        "openvino_npu": {**npu, "warm_median_seconds": float(np.median(npu["warm_seconds"]))},
        "mask_iou": float(np.count_nonzero(a & b) / union) if union else None,
        "scores_mae": float(np.abs(cpu_scores - npu_scores).mean()),
    }
    with (args.output / "report.json").open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
    print(json.dumps(report))


if __name__ == "__main__":
    main()
