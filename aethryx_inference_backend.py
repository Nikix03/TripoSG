"""Optional process-isolated inference backend for ISNet."""

import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from aethryx_workers import run_worker_checked


def default_openvino_python():
    from aethryx_runtime import resolve_openvino_python

    found = resolve_openvino_python()
    return Path(found) if found else None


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
                if self.mode == "auto":
                    self.last_run = {**report, "npu_status": "cpu_lower_end_to_end_latency"}
                    return cpu_fallback(tensor)
                try:
                    result, worker_report = self._isolated_run(tensor)
                except (OSError, ValueError, subprocess.SubprocessError) as exc:
                    report.update(npu_status="failed", error_type=type(exc).__name__)
                else:
                    self.last_run = {"device": worker_report["devices"], "npu_status": "verified",
                                     "compile_seconds": worker_report["compile_seconds"],
                                     "first_seconds": worker_report["first_seconds"],
                                     "loaded_from_cache": worker_report.get("loaded_from_cache")}
                    if len(tensor) > 1 and "sample_seconds" in worker_report:
                        self.last_run["sample_seconds"] = worker_report.get("sample_seconds")
                    return result
        self.last_run = report
        return cpu_fallback(tensor)

    def _isolated_run(self, tensor):
        from aethryx_runtime import find_script, user_data_root
        from aethryx_adaptive import worker_creation_flags

        worker = find_script(Path("scripts") / "openvino_isnet_worker.py") or (
            Path(__file__).resolve().parent / "scripts" / "openvino_isnet_worker.py"
        )
        with TemporaryDirectory(prefix="aethryx-inference-") as folder:
            input_path, output_path = (Path(folder) / name for name in ("input.npy", "output.npy"))
            np.save(input_path, tensor, allow_pickle=False)
            cache = user_data_root() / "Cache" / "OpenVINO"
            env = dict(os.environ, AETHRYX_OPENVINO_CACHE=str(cache))
            output = run_worker_checked([str(self.python), "-I", str(worker), str(self.model),
                                         str(input_path), str(output_path)],
                                     timeout=180, text=True, env=env,
                                        creationflags=worker_creation_flags(os.environ.get("AETHRYX_PERFORMANCE_MODE")))
            report = json.loads(output)
            if not isinstance(report, dict):
                raise ValueError("ISNet worker report is invalid.")
            devices = report.get("devices")
            result = np.load(output_path, allow_pickle=False)
            if (not isinstance(devices, list) or not devices
                    or any(not isinstance(d, str) or not d.startswith("NPU") for d in devices)
                    or result.shape != (len(tensor), 1, 1024, 1024) or not np.isfinite(result).all()):
                raise ValueError("La ejecución NPU no produjo una salida atribuible y válida.")
            for key in ("compile_seconds", "first_seconds"):
                value = report.get(key)
                if not isinstance(value, (int, float)) or not np.isfinite(value) or value < 0:
                    raise ValueError("ISNet worker timing is invalid.")
            return result, report
