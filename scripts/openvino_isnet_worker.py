"""Run a fixed-shape ISNet input on an explicitly selected OpenVINO NPU."""

import json
import sys

import numpy as np
import openvino as ov


def main():
    if sys.argv[1:] == ["--probe"]:
        core = ov.Core()
        x = ov.opset8.parameter([1, 8], np.float32)
        model = ov.Model([ov.opset8.relu(x)], [x])
        compiled = core.compile_model(model, "NPU")
        sample = np.arange(-4, 4, dtype=np.float32).reshape(1, 8)
        if not np.array_equal(compiled([sample])[compiled.output(0)], np.maximum(sample, 0)):
            raise ValueError("NPU result differs from CPU reference")
        print(json.dumps({"devices": list(compiled.get_property("EXECUTION_DEVICES")),
                          "available_devices": list(core.available_devices)}))
        return
    model_path, tensor_path, output_path = sys.argv[1:]
    tensor = np.load(tensor_path, allow_pickle=False)
    if tensor.shape != (1, 3, 1024, 1024) or tensor.dtype != np.float32:
        raise ValueError("Invalid ISNet input")
    core = ov.Core()
    model = core.read_model(model_path)
    model.reshape({model.input(0): list(tensor.shape)})
    compiled = core.compile_model(model, "NPU")
    devices = list(compiled.get_property("EXECUTION_DEVICES"))
    if not devices or any(not device.startswith("NPU") for device in devices):
        raise RuntimeError("OpenVINO did not attribute the inference to the NPU")
    scores = compiled([tensor])[compiled.output(0)]
    np.save(output_path, scores, allow_pickle=False)
    print(json.dumps({"devices": devices}))


if __name__ == "__main__":
    main()
