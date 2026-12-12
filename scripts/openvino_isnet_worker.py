"""Run a fixed-shape ISNet input on an explicitly selected OpenVINO NPU."""

from hashlib import sha256
import json
import os
import sys
from pathlib import Path
from time import perf_counter

import numpy as np


def execution_devices(compiled):
    reported = compiled.get_property("EXECUTION_DEVICES")
    return [reported] if isinstance(reported, str) else list(reported)


def cache_key(model_path, runtime_version, driver_version, architecture):
    digest = sha256(json.dumps([1, runtime_version, driver_version, architecture,
                                [1, 3, 1024, 1024]], separators=(",", ":")).encode())
    with Path(model_path).open("rb") as model:
        for block in iter(lambda: model.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    os.environ["OPENVINO_TELEMETRY_OPTOUT"] = "1"
    import openvino as ov
    if sys.argv[1:] == ["--probe"]:
        core = ov.Core()
        x = ov.opset8.parameter([1, 8], np.float32)
        model = ov.Model([ov.opset8.relu(x)], [x])
        compiled = core.compile_model(model, "NPU")
        sample = np.arange(-4, 4, dtype=np.float32).reshape(1, 8)
        if not np.array_equal(compiled([sample])[compiled.output(0)], np.maximum(sample, 0)):
            raise ValueError("NPU result differs from CPU reference")
        print(json.dumps({"devices": execution_devices(compiled),
                          "available_devices": list(core.available_devices)}))
        return
    arguments = sys.argv[1:]
    benchmark = arguments[:1] == ["--benchmark"]
    model_path, tensor_path, output_path = arguments[1:] if benchmark else arguments
    tensor = np.load(tensor_path, allow_pickle=False)
    if (tensor.ndim != 4 or tensor.shape[1:] != (3, 1024, 1024) or not 1 <= len(tensor) <= 4
            or tensor.dtype != np.float32 or (benchmark and len(tensor) != 1)):
        raise ValueError("Invalid ISNet input")
    core = ov.Core()
    model = core.read_model(model_path)
    model.reshape({model.input(0): [1, 3, 1024, 1024]})
    config = {}
    if cache_root := os.environ.get("AETHRYX_OPENVINO_CACHE"):
        try:
            key = cache_key(model_path, ov.__version__,
                            core.get_property("NPU", "NPU_DRIVER_VERSION"),
                            core.get_property("NPU", "DEVICE_ARCHITECTURE"))
            directory = Path(cache_root) / key
            directory.mkdir(parents=True, exist_ok=True)
            config["CACHE_DIR"] = str(directory)
        except (OSError, RuntimeError, TypeError):
            pass
    start = perf_counter()
    compiled = core.compile_model(model, "NPU", config)
    compile_seconds = perf_counter() - start
    devices = execution_devices(compiled)
    if not devices or any(not device.startswith("NPU") for device in devices):
        raise RuntimeError("OpenVINO did not attribute the inference to the NPU")
    samples, timings = [], []
    for sample in tensor:
        start = perf_counter()
        samples.append(compiled([sample[None]])[compiled.output(0)].copy())
        timings.append(perf_counter() - start)
    scores = np.concatenate(samples)
    first_seconds = timings[0]
    np.save(output_path, scores, allow_pickle=False)
    report = {"devices": devices, "compile_seconds": compile_seconds,
              "first_seconds": first_seconds, "sample_seconds": timings}
    try:
        report["loaded_from_cache"] = bool(compiled.get_property("LOADED_FROM_CACHE"))
    except RuntimeError:
        report["loaded_from_cache"] = None
    if benchmark:
        timings = []
        for _ in range(10):
            start = perf_counter()
            warm_scores = compiled([tensor])[compiled.output(0)]
            timings.append(perf_counter() - start)
        if not np.allclose(scores, warm_scores, rtol=0, atol=1e-6):
            raise ValueError("NPU repeat output differs from the first result")
        report["repeat_seconds"] = timings[0]
        report["warm_seconds"] = timings
    print(json.dumps(report))


if __name__ == "__main__":
    main()
