"""Optional process-isolated inference backend for ISNet."""

import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from aethryx_workers import run_worker_checked


class SegmentationBackend:
    def __init__(self, model, *, mode=None, python=None):
        self.model = Path(model).resolve()
        self.mode = mode or os.environ.get("AETHRYX_NPU_MODE", "off")
        self.python = python or os.environ.get("AETHRYX_OPENVINO_PYTHON")
        self.last_run = {}

    def run(self, tensor, cpu_fallback):
        report = {"device": "CPUExecutionProvider", "npu_status": "disabled"}
        if self.mode in {"auto", "prefer-npu"}:
            report["npu_status"] = "runtime_missing"
            if self.python and Path(self.python).is_file():
                try:
                    result, devices = self._isolated_run(tensor)
                except (OSError, ValueError, subprocess.SubprocessError) as exc:
                    report.update(npu_status="failed", error_type=type(exc).__name__)
                else:
                    self.last_run = {"device": devices, "npu_status": "verified"}
                    return result
        self.last_run = report
        return cpu_fallback(tensor)

    def _isolated_run(self, tensor):
        worker = Path(__file__).resolve().parent / "scripts" / "openvino_isnet_worker.py"
        with TemporaryDirectory(prefix="aethryx-inference-") as folder:
            input_path, output_path = (Path(folder) / name for name in ("input.npy", "output.npy"))
            np.save(input_path, tensor, allow_pickle=False)
            output = run_worker_checked([str(self.python), "-I", str(worker), str(self.model),
                                         str(input_path), str(output_path)],
                                     timeout=180, text=True,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            report = json.loads(output)
            devices = report.get("devices")
            result = np.load(output_path, allow_pickle=False)
            if (not isinstance(devices, list) or not devices
                    or any(not isinstance(d, str) or not d.startswith("NPU") for d in devices)
                    or result.shape != (1, 1, 1024, 1024) or not np.isfinite(result).all()):
                raise ValueError("La ejecución NPU no produjo una salida atribuible y válida.")
            return result, devices
