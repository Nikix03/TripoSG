"""AETHRYX Adaptive Engine: hardware-aware generation plans."""
from dataclasses import asdict, dataclass
import csv
import gc
import math
import os
import platform
import re
from pathlib import Path
import shutil
import subprocess


@dataclass(frozen=True)
class HardwareSnapshot:
    ram_gib: float
    vram_gib: float | None
    cpu_count: int
    gpu_name: str | None
    storage_free_gib: float
    cpu_name: str = ""
    ram_available_gib: float | None = None
    cpu_utilization_percent: float | None = None
    process_rss_mib: float | None = None
    displays: tuple = ()
    accelerators: tuple = ()
    nvidia_adapters: tuple = ()


@dataclass(frozen=True)
class EngineProfile:
    target_vram_gib: int
    dtype: str
    quantization: str
    cpu_offload: bool
    sequential_loading: bool
    shared_memory: bool
    generation_enabled: bool
    basic_edit_mode: bool
    quality_priority: bool


@dataclass(frozen=True)
class AdaptivePlan:
    profile: EngineProfile
    hardware: HardwareSnapshot
    reason: str
    oom_recovery: tuple


@dataclass(frozen=True)
class AdaptiveBenchmark:
    engine_id: str
    profile_vram_gib: int
    precision: str
    seconds: float
    peak_vram_mib: float
    faces: int
    vertices: int
    status: str


def _query(command):
    try:
        return subprocess.check_output(command, stderr=subprocess.DEVNULL, text=True,
                                       errors="replace", timeout=6,
                                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (subprocess.SubprocessError, OSError):
        return ""


def _windows_devices(device_class):
    result = []
    for block in re.split(r"\n\s*\n", _query(["pnputil", "/enum-devices", "/connected", "/class", device_class])):
        values = {}
        for line in block.splitlines():
            label, sep, value = line.partition(":")
            if sep:
                key = label.strip().casefold()
                if key.startswith(("device description", "descripci")):
                    values["name"] = value.strip()
                elif key in {"manufacturer name", "nombre del fabricante", "manufacturer", "fabricante"}:
                    values["vendor"] = value.strip()
                elif key in {"driver name", "nombre del controlador"}:
                    values["driver_inf"] = value.strip()
        if values.get("name"):
            result.append(values)
    return tuple(result)


def _cpu_name():
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
                return winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
        except OSError:
            pass
    return platform.processor()


def _nvidia_adapters():
    executable = shutil.which("nvidia-smi")
    if not executable:
        return ()
    columns = ("name", "memory.total", "memory.free", "driver_version", "temperature.gpu", "utilization.gpu")
    output = _query([executable, "--query-gpu=" + ",".join(columns), "--format=csv,noheader,nounits"])

    def number(value):
        try:
            result = float(value)
            return result if math.isfinite(result) else None
        except ValueError:
            return None

    return tuple({"name": row[0].strip(), "vram_total_mib": number(row[1]), "vram_free_mib": number(row[2]),
                  "driver_version": row[3].strip(), "temperature_c": number(row[4]),
                  "compute_utilization_percent": number(row[5])}
                 for row in csv.reader(output.splitlines(), skipinitialspace=True) if len(row) == len(columns))


def detect_hardware():
    ram_gib = 0.
    available = cpu_utilization = process_rss = None
    try:
        import psutil
        memory = psutil.virtual_memory()
        ram_gib = memory.total / 1024**3
        available = round(memory.available / 1024**3, 2)
        cpu_utilization = psutil.cpu_percent(interval=.1)
        process_rss = round(psutil.Process().memory_info().rss / 1024**2, 2)
    except (ImportError, OSError):
        pass
    try:
        storage_free_gib = shutil.disk_usage(Path.cwd()).free / 1024**3
    except OSError:
        storage_free_gib = 0.
    nvidia = _nvidia_adapters()
    active = nvidia[0] if nvidia else {}
    total = active.get("vram_total_mib")
    return HardwareSnapshot(
        round(ram_gib, 2), round(total / 1024, 2) if total is not None else None,
        os.cpu_count() or 1, active.get("name"), round(storage_free_gib, 2),
        _cpu_name(), available, cpu_utilization, process_rss,
        _windows_devices("Display") if os.name == "nt" else (),
        _windows_devices("ComputeAccelerator") if os.name == "nt" else (), nvidia,
    )


def sample_generation_resources(pid):
    """Return observed global GPU figures and worker-tree VRAM when reported."""
    cpu = ram = worker_vram = None
    pids = {pid}
    try:
        import psutil
        cpu = psutil.cpu_percent(interval=.1)
        ram = psutil.virtual_memory().available / 1024**3
        try:
            pids.update(child.pid for child in psutil.Process(pid).children(recursive=True))
        except psutil.Error:
            pass
    except (ImportError, OSError):
        pass
    adapters = _nvidia_adapters()
    executable = shutil.which("nvidia-smi")
    if executable:
        output = _query([executable, "--query-compute-apps=pid,used_gpu_memory", "--format=csv,noheader,nounits"])
        worker_vram = _worker_memory(output, pids)
    return cpu, ram, adapters, worker_vram


def _worker_memory(output, pids):
    readings = []
    for row in csv.reader(output.splitlines(), skipinitialspace=True):
        if len(row) == 2 and row[0].strip().isdigit() and int(row[0]) in pids:
            try:
                value = float(row[1])
            except ValueError:
                return None
            if value < 0 or value != value or value == float("inf"):
                return None
            readings.append(value)
    return sum(readings) if readings else None


TARGETS = (4, 6, 8, 12, 16, 24)


def closest_profile_target(vram_gib):
    if vram_gib is None:
        return 4
    for target in TARGETS:
        if vram_gib <= target + 0.25:
            return target
    return 24


def build_adaptive_plan(hardware=None, engine_id="triposg"):
    hardware = hardware or detect_hardware()
    target = closest_profile_target(hardware.vram_gib)
    basic_edit = hardware.ram_gib > 0 and hardware.ram_gib < 8

    if engine_id == "blender":
        return AdaptivePlan(
            profile=EngineProfile(target, "fp32", "none", False, False, False, True, basic_edit, True),
            hardware=hardware,
            reason="La conversión Blender usa un proceso de CPU con cancelación independiente.",
            oom_recovery=("terminate-worker",),
        )

    if engine_id == "triposr":
        enabled = hardware.vram_gib is not None and not basic_edit
        return AdaptivePlan(
            profile=EngineProfile(target, "fp32", "none", False, False, False,
                                  enabled, basic_edit, True),
            hardware=hardware,
            reason=("TripoSR ejecuta el modelo en CUDA y extrae la superficie en CPU."
                    if enabled else "TripoSR requiere CUDA y un perfil fuera de edición básica."),
            oom_recovery=("terminate-worker", "lower-marching-cubes-resolution"),
        )

    quantization = "none"
    if engine_id != "triposg":
        quantization = "engine-dependent"

    profile = EngineProfile(
        target_vram_gib=target,
        dtype="fp16" if hardware.vram_gib is not None else "fp32",
        quantization=quantization,
        cpu_offload=False if engine_id == "triposg" else target <= 12,
        sequential_loading=False if engine_id == "triposg" else target <= 8,
        shared_memory=True,
        generation_enabled=not basic_edit,
        basic_edit_mode=basic_edit,
        quality_priority=True,
    )

    if hardware.vram_gib is None:
        reason = "Sin GPU NVIDIA detectada; se conserva CPU o modo edición básica."
    elif basic_edit:
        reason = "RAM inferior a 8 GiB: perfil básico de edición."
    else:
        reason = f"Perfil más cercano al VRAM detectado: {target} GiB."

    return AdaptivePlan(
        profile=profile,
        hardware=hardware,
        reason=reason,
        oom_recovery=(
            "clear-cuda-cache",
            "enable-sequential-cpu-offload",
            "retry-once",
        ),
    )


def adaptive_plan_dict(plan):
    return {
        "profile": asdict(plan.profile),
        "hardware": asdict(plan.hardware),
        "reason": plan.reason,
        "oom_recovery": list(plan.oom_recovery),
    }


def benchmark_dict(result):
    return asdict(result)


@dataclass(frozen=True)
class ResourcePolicy:
    budget_gib: float
    reserve_gib: float
    cpu_threads: int
    minimum_available_ram_gib: float
    mode: str = "personalizado"
    wait_seconds: int = 120

    def __post_init__(self):
        if (not 0 < self.budget_gib <= 256 or not 0 <= self.reserve_gib < 256
                or not 1 <= self.cpu_threads <= 256 or not 0 <= self.minimum_available_ram_gib <= 256
                or self.mode not in ("personalizado", "gaming", "equilibrado", "máximo rendimiento")
                or not 0 <= self.wait_seconds <= 3600):
            raise ValueError("Perfil de recursos fuera de rango.")

    def worker_environment(self, base):
        return {**base, "AETHRYX_PERFORMANCE_MODE": self.mode, "AETHRYX_CUDA_BUDGET_GIB": str(self.budget_gib),
                "AETHRYX_CUDA_RESERVE_GIB": str(self.reserve_gib),
                "AETHRYX_MIN_FREE_RAM_GIB": str(self.minimum_available_ram_gib),
                "OMP_NUM_THREADS": str(self.cpu_threads), "MKL_NUM_THREADS": str(self.cpu_threads),
                "AETHRYX_CPU_THREADS": str(self.cpu_threads)}

    @property
    def utilization_limit(self):
        return {"gaming": 65, "equilibrado": 90}.get(self.mode)

    @property
    def creation_flags(self):
        return worker_creation_flags(self.mode)


def worker_creation_flags(mode):
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    if mode == "gaming":
        flags |= getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
    return flags


RESOURCE_PRESETS = {
    "eco": ResourcePolicy(4, 1.5, 2, 3),
    "gaming": ResourcePolicy(6, 1.5, 2, 10, mode="gaming"),
    "equilibrado": ResourcePolicy(12, 1, 4, 8, mode="equilibrado"),
    "máximo rendimiento": ResourcePolicy(256, .5, min(256, os.cpu_count() or 4), 8, mode="máximo rendimiento"),
    "rendimiento": ResourcePolicy(12, 1, 8, 4),
    "6 gib": ResourcePolicy(6, 1, 4, 4),
    "16 gib": ResourcePolicy(16, 1, 8, 4),
    "24 gib": ResourcePolicy(24, 1, 8, 4),
}


def configure_worker_cpu(torch):
    minimum = float(os.environ.get("AETHRYX_MIN_FREE_RAM_GIB", "0"))
    if minimum:
        import psutil
        if psutil.virtual_memory().available < minimum * 1024**3:
            raise ValueError("Trabajo aplazado por memoria RAM disponible insuficiente. Reintenta cuando se libere memoria.")
    threads = os.environ.get("AETHRYX_CPU_THREADS")
    if threads:
        torch.set_num_threads(int(threads))


def configure_cuda_worker(torch, device, *, budget_gib=None, reserve_gib=None):
    """Limit only PyTorch's caching allocator in the current worker."""
    if budget_gib is None:
        configured = os.environ.get("AETHRYX_CUDA_BUDGET_GIB")
        if configured is None:
            return None
        budget_gib = float(configured)
    if reserve_gib is None:
        reserve_gib = float(os.environ.get("AETHRYX_CUDA_RESERVE_GIB", "1"))
    if not 0 < budget_gib <= 256 or not 0 <= reserve_gib < 256:
        raise ValueError("Presupuesto CUDA o reserva fuera de rango.")
    if str(device) == "cuda":
        device = torch.cuda.current_device()
    free, total = torch.cuda.mem_get_info(device)
    requested = int(budget_gib * 1024**3)
    ceiling = min(requested, free - int(reserve_gib * 1024**3), total)
    if ceiling < 256 * 1024**2:
        raise ValueError("No queda memoria CUDA suficiente después de la reserva configurada.")
    torch.cuda.set_per_process_memory_fraction(ceiling / total, device)
    return {"requested_mib": requested // 1024**2, "allocator_ceiling_mib": ceiling // 1024**2,
            "free_at_start_mib": free // 1024**2, "reserve_mib": round(reserve_gib * 1024)}


def clear_cuda_memory():
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            torch.cuda.ipc_collect()
    except ImportError:
        pass


def unload_models():
    """Collect unreachable objects and clear idle CUDA cache after owners release models."""
    gc.collect()
    clear_cuda_memory()
