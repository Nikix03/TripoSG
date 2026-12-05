"""Diagnose the existing AETHRYX environment without installing packages."""

from dataclasses import asdict
import argparse
from importlib.util import find_spec
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def probe_inference():
    from time import perf_counter

    def run(operation):
        start = perf_counter()
        try:
            device = operation()
            return {"status": "verified", "device": device, "seconds": perf_counter() - start}
        except ImportError:
            return {"status": "runtime_missing"}
        except Exception as exc:
            return {"status": "failed", "error_type": type(exc).__name__}

    def cuda():
        import torch
        value = torch.tensor([1., 2., 3.], device="cuda").square().sum().item()
        if value != 14.:
            raise ValueError("Resultado CUDA incorrecto.")
        return torch.cuda.get_device_name()

    def ort():
        import numpy as np
        import onnxruntime as runtime
        from aethryx_reference import ISNET_MODEL
        options = runtime.SessionOptions()
        options.intra_op_num_threads = 2
        session = runtime.InferenceSession(str(ISNET_MODEL), options, providers=["CPUExecutionProvider"])
        entry = session.get_inputs()[0]
        result, *_ = session.run(None, {entry.name: np.zeros(entry.shape, dtype=np.float32)})
        if not result.size or not np.isfinite(result).all():
            raise ValueError("Salida ONNX incorrecta.")
        return session.get_providers()[0]

    def openvino_npu():
        from aethryx_inference_backend import default_openvino_python
        interpreter = os.environ.get("AETHRYX_OPENVINO_PYTHON") or default_openvino_python()
        if interpreter:
            from aethryx_runtime import find_script, worker_cwd, worker_environment
            worker = find_script("scripts/openvino_isnet_worker.py")
            from aethryx_workers import run_worker_checked
            output = run_worker_checked([interpreter, "-I", str(worker), "--probe"],
                                        cwd=worker_cwd(), env=worker_environment(),
                                        text=True, timeout=90)
            result = json.loads(output)
            devices = result["devices"]
            if not devices or any(not device.startswith("NPU") for device in devices):
                raise ValueError("La ejecución no fue atribuida a NPU.")
            return result
        import numpy as np
        import openvino as ov
        core = ov.Core()
        x = ov.opset8.parameter([1, 8], np.float32)
        model = ov.Model([ov.opset8.relu(x)], [x])
        compiled = core.compile_model(model, "NPU")
        sample = np.arange(-4, 4, dtype=np.float32).reshape(1, 8)
        result = compiled([sample])[compiled.output(0)]
        if not np.array_equal(result, np.maximum(sample, 0)):
            raise ValueError("Salida OpenVINO incorrecta.")
        devices = compiled.get_property("EXECUTION_DEVICES")
        if isinstance(devices, str):
            devices = [devices]
        if not devices or any(not device.startswith("NPU") for device in devices):
            raise ValueError("La ejecución no fue atribuida a NPU.")
        return list(devices)

    return {"torch_cuda": run(cuda), "onnx_cpu_isnet": run(ort), "openvino_npu": run(openvino_npu)}


def studio_environment():
    required = ("tkinter", "numpy", "scipy", "PIL", "matplotlib", "trimesh", "cv2", "vtk")
    optional = ("openvino", "pyvista", "pymeshlab", "fast_simplification", "onnxruntime", "mediapipe", "torch")
    result = {
        "python": sys.version.split()[0],
        "required_missing": [name for name in required if find_spec(name) is None],
        "optional": {name: find_spec(name) is not None for name in optional},
        "gpu": None,
    }
    nvidia_smi = shutil.which("nvidia-smi")
    if nvidia_smi:
        try:
            process = subprocess.run(
                [nvidia_smi, "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
                capture_output=True, text=True, timeout=5, check=True,
            )
            result["gpu"] = [row.strip() for row in process.stdout.splitlines() if row.strip()]
        except (OSError, subprocess.SubprocessError):
            pass
    from aethryx_runtime import diagnose_installed_environment, find_model, find_resource
    program_files = Path(os.environ.get("ProgramFiles", "C:/Program Files"))
    def _has(path):
        return bool(path and path.is_file())

    result["local_assets"] = {
        "isnet": _has(find_model("models/anime/isnetis.onnx")),
        "pose": _has(find_model("models/mediapipe/pose_landmarker_heavy.task")),
        "face": _has(find_model("models/mediapipe/face_landmarker.task")),
        "see_through_checkpoint": _has(find_model("pretrained_weights/See-through/checkpoint-18000.pt")),
    }
    result["unity_installations"] = sorted(path.parent.parent.name for path in
                                           (program_files / "Unity/Hub/Editor").glob("*/Editor/Unity.exe"))
    result["unity_license"] = "unverified"
    result["blender_detected"] = bool(shutil.which("blender") or
                                      any((program_files / "Blender Foundation").glob("Blender */blender.exe")))
    result["bundled_body"] = _has(find_resource("assets/genesis/humanoid-base.ply"))
    result["installed_runtime"] = diagnose_installed_environment()
    from aethryx_adaptive import detect_hardware
    result["hardware"] = asdict(detect_hardware())
    result["launchable"] = not result["required_missing"] and result["bundled_body"]
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probe-inference", action="store_true")
    parser.add_argument("--verify-assets", nargs=2, metavar=("ROOT", "MANIFEST"))
    arguments = parser.parse_args()
    state = studio_environment()
    if arguments.probe_inference:
        state["inference"] = probe_inference()
    assets_ok = True
    if arguments.verify_assets:
        from aethryx_model_weights import verify_model_manifest
        try:
            state["asset_integrity"] = verify_model_manifest(*arguments.verify_assets)
            assets_ok = all(result == "verified" for result in state["asset_integrity"].values())
        except (OSError, ValueError, RuntimeError) as exc:
            state["asset_integrity"] = {"error": str(exc)}
            assets_ok = False
    print(json.dumps(state, ensure_ascii=False, indent=2))
    raise SystemExit(0 if state["launchable"] and assets_ok else 1)
