"""Collect only the ONNX Runtime libraries needed by the CPU editor."""
from pathlib import Path

from PyInstaller.utils.hooks import collect_dynamic_libs

binaries = [
    (source, destination)
    for source, destination in collect_dynamic_libs("onnxruntime")
    if Path(source).name.lower() not in {
        "onnxruntime_providers_cuda.dll", "onnxruntime_providers_tensorrt.dll",
    }
]
