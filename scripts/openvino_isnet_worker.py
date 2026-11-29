"""Run a fixed-shape ISNet input on an explicitly selected OpenVINO NPU."""

import json
import os
import sys
from time import perf_counter

import numpy as np
os.environ["OPENVINO_TELEMETRY_OPTOUT"] = "1"
import openvino as ov


def execution_devices(compiled):
    reported = compiled.get_property("EXECUTION_DEVICES")
    return [reported] if isinstance(reported, str) else list(reported)


def main():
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
    if tensor.shape != (1, 3, 1024, 1024) or tensor.dtype != np.float32:
        raise ValueError("Invalid ISNet input")
    core = ov.Core()
    model = core.read_model(model_path)
    model.reshape({model.input(0): list(tensor.shape)})
    start = perf_counter()
    compiled = core.compile_model(model, "NPU")
    compile_seconds = perf_counter() - start
    devices = execution_devices(compiled)
    if not devices or any(not device.startswith("NPU") for device in devices):
        raise RuntimeError("OpenVINO did not attribute the inference to the NPU")
    start = perf_counter()
    scores = compiled([tensor])[compiled.output(0)]
    first_seconds = perf_counter() - start
    np.save(output_path, scores, allow_pickle=False)
    report = {"devices": devices, "compile_seconds": compile_seconds,
              "first_seconds": first_seconds}
    if benchmark:
        start = perf_counter()
        compiled([tensor])
        report["repeat_seconds"] = perf_counter() - start
    print(json.dumps(report))


if __name__ == "__main__":
    main()
