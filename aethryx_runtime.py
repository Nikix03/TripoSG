"""Installed-mode path, resource, and external worker runtime resolution for AETHRYX Studio."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import mkdtemp


def is_frozen():
    return bool(getattr(sys, "frozen", False))


_WINDOWS_GIT_CANDIDATES = (
    r"C:\Program Files\Git\cmd\git.exe",
    r"C:\Program Files (x86)\Git\cmd\git.exe",
    r"C:\Program Files\Microsoft Visual Studio\2022\Community\Common7\IDE\CommonExtensions\Microsoft\TeamFoundation\Team Explorer\Git\cmd\git.exe",
    r"C:\Program Files\Microsoft Visual Studio\2022\Professional\Common7\IDE\CommonExtensions\Microsoft\TeamFoundation\Team Explorer\Git\cmd\git.exe",
    r"C:\Program Files\Microsoft Visual Studio\2022\Enterprise\Common7\IDE\CommonExtensions\Microsoft\TeamFoundation\Team Explorer\Git\cmd\git.exe",
)


def find_git_executable():
    """Locate git.exe via PATH or standard Windows / Visual Studio installations."""
    found = shutil.which("git")
    if found:
        return found
    for candidate in _WINDOWS_GIT_CANDIDATES:
        if Path(candidate).is_file():
            return candidate
    return None


def bundle_root():
    """Return the unpacked application root (_internal in PyInstaller onedir, repo root in dev)."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass).resolve()
    return Path(__file__).resolve().parent


def install_root():
    """Return the installation root containing AETHRYXStudio.exe when frozen, or repo root in dev."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def user_data_root():
    """Return the writable per-user AETHRYXStudio data root outside the install directory."""
    override = os.environ.get("AETHRYX_DATA_DIR")
    if override:
        return Path(override).expanduser().resolve()
    local = os.environ.get("LOCALAPPDATA")
    base = Path(local) if local else (Path.home() / ".cache")
    return (base / "AETHRYXStudio").resolve()


def settings_file():
    return user_data_root() / "Generation" / "engines.json"


def load_studio_settings():
    path = settings_file()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_studio_settings(updates):
    from aethryx_generation import save_engine_settings

    current = load_studio_settings()
    current.update(updates)
    save_engine_settings(settings_file(), current)
    return current


def heavy_resources_root():
    """Return the directory chosen for heavy models, external runtimes, and caches."""
    env = os.environ.get("AETHRYX_RESOURCES_DIR")
    if env:
        return Path(env).expanduser().resolve()
    configured = load_studio_settings().get("heavy_resources_dir")
    if isinstance(configured, str) and configured.strip():
        return Path(configured).expanduser().resolve()
    return user_data_root()


def set_heavy_resources_root(path):
    target = Path(path).expanduser().resolve()
    target.mkdir(parents=True, exist_ok=True)
    for sub in ("Models", "Resources", "Cache", "External"):
        (target / sub).mkdir(parents=True, exist_ok=True)
    save_studio_settings({"heavy_resources_dir": str(target)})
    return target


def _search_roots():
    roots = [
        heavy_resources_root(),
        user_data_root(),
        install_root(),
        bundle_root(),
        Path(__file__).resolve().parent,
    ]
    seen = []
    for root in roots:
        resolved = root.resolve()
        if resolved not in seen:
            seen.append(resolved)
    return seen


def find_resource(relative_path):
    """Locate a bundled or user-installed file or directory without assuming dev CWD."""
    rel = Path(relative_path)
    if rel.is_absolute():
        return rel if rel.exists() else None
    for root in _search_roots():
        for base in (root, root / "Resources", root / "External"):
            candidate = base / rel
            if candidate.exists():
                return candidate.resolve()
    return None


def find_model(relative_path):
    """Locate a model file or directory across heavy-resource, user-data, and install roots."""
    rel = Path(relative_path)
    if rel.is_absolute():
        return rel if rel.exists() else None
    roots = list(_search_roots())
    if not is_frozen() and rel.parts[:1] in (("pretrained_weights",), ("models",)):
        roots.append(install_root().parent)
    for root in roots:
        for base in (root / "Models", root):
            candidate = base / rel
            if candidate.exists():
                return candidate.resolve()
    return None


def find_script(relative_path):
    rel = Path(relative_path)
    for root in (worker_source_root(), heavy_resources_root()):
        candidate = root / rel
        if candidate.is_file():
            return candidate.resolve()
    return None


def find_unity_package():
    return find_resource(Path("unity") / "com.nikix.aethryx")


def _is_valid_external_python(candidate):
    if not candidate:
        return False
    try:
        path = Path(candidate).expanduser().resolve()
    except OSError:
        return False
    if not path.is_file():
        return False
    if path.name.lower() in {"aethryxstudio.exe", "aethryxhub.exe"}:
        return False
    if is_frozen() and path == Path(sys.executable).resolve():
        return False
    config = path.parent.parent / "pyvenv.cfg"
    if path.parent.name.lower() == "scripts" and config.exists():
        try:
            home = next((value.strip() for line in config.read_text(encoding="utf-8").splitlines()
                         for key, _, value in [line.partition("=")] if key.strip() == "home"), "")
            return bool(home and Path(home).is_absolute() and (Path(home) / "python.exe").is_file())
        except (OSError, ValueError):
            return False
    return True


def set_runtime_python(setting_key, python_path):
    """Persist an external worker Python interpreter path after checking it is not the frozen UI EXE."""
    if setting_key not in ("runtime_python", "openvino_python"):
        raise ValueError("Clave de runtime desconocida.")
    if not _is_valid_external_python(python_path):
        raise ValueError("El intérprete seleccionado no es un Python externo válido.")
    resolved = str(Path(python_path).expanduser().resolve())
    save_studio_settings({setting_key: resolved})
    return resolved


def resolve_generation_python(configured=None):
    """Find an external Python interpreter for TripoSG / TripoSR / See-through workers."""
    settings = load_studio_settings()
    candidates = [
        configured,
        settings.get("runtime_python"),
        os.environ.get("AETHRYX_RUNTIME_PYTHON"),
        heavy_resources_root() / "Resources" / "generation-runtime" / "Scripts" / "python.exe",
        user_data_root() / "Resources" / "generation-runtime" / "Scripts" / "python.exe",
        install_root() / "Resources" / "generation-runtime" / "Scripts" / "python.exe",
        Path(__file__).resolve().parent / ".venv" / "Scripts" / "python.exe",
    ]
    if not is_frozen():
        candidates.append(sys.executable)
    for item in candidates:
        if _is_valid_external_python(item):
            return str(Path(item).expanduser().resolve())
    return None


def resolve_openvino_python(configured=None):
    """Find an isolated OpenVINO Python interpreter for Intel AI Boost NPU inference."""
    settings = load_studio_settings()
    candidates = [
        configured,
        settings.get("openvino_python"),
        os.environ.get("AETHRYX_OPENVINO_PYTHON"),
        heavy_resources_root() / "Resources" / "openvino-runtime" / "Scripts" / "python.exe",
        user_data_root() / "Resources" / "openvino-runtime" / "Scripts" / "python.exe",
        install_root() / "external" / "openvino-runtime" / "Scripts" / "python.exe",
        bundle_root() / "external" / "openvino-runtime" / "Scripts" / "python.exe",
        Path(__file__).resolve().parent / "external" / "openvino-runtime" / "Scripts" / "python.exe",
    ]
    for item in candidates:
        if _is_valid_external_python(item):
            return str(Path(item).expanduser().resolve())
    return None


def worker_environment(base=None, *, policy=None):
    """Build a safe subprocess environment so external workers find packaged code & local models."""
    env = dict(os.environ if base is None else base)
    if policy is not None:
        env = policy.worker_environment(env)
    source = str(worker_source_root())
    existing = [] if is_frozen() else env.get("PYTHONPATH", "").split(os.pathsep)
    merged = [path for path in (source, *existing) if path]
    env["PYTHONPATH"] = os.pathsep.join(dict.fromkeys(merged))
    if is_frozen():
        env.pop("PYTHONHOME", None)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["AETHRYX_DATA_DIR"] = str(user_data_root())
    env["AETHRYX_RESOURCES_DIR"] = str(heavy_resources_root())
    env.setdefault("PYTHONUNBUFFERED", "1")
    return env


def worker_source_root():
    root = bundle_root()
    return root / "worker-code" if is_frozen() else root


def worker_cwd():
    """Keep the frozen editor's native extensions off the external Python import path."""
    return str(worker_source_root())


def validate_python_runtime(python_path, required_modules=()):
    """Verify an external Python interpreter without using the packaged EXE as a Python interpreter."""
    if not _is_valid_external_python(python_path):
        return {"valid": False, "reason": "Intérprete Python externo inválido o ausente."}
    code = (
        "import importlib.util, json, sys; "
        f"mods = {list(required_modules)!r}; "
        "avail = {m: importlib.util.find_spec(m) is not None for m in mods}; "
        "print(json.dumps({'python': sys.version.split()[0], 'modules': avail}))"
    )
    try:
        proc = subprocess.run(
            [str(python_path), "-I", "-c", code],
            capture_output=True, text=True, timeout=20, check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        info = json.loads(proc.stdout.strip().splitlines()[-1])
        missing = [m for m, ok in info.get("modules", {}).items() if not ok]
        return {"valid": not missing, "python": info.get("python"), "modules": info.get("modules", {}),
                "missing": missing, "path": str(Path(python_path).resolve())}
    except (OSError, subprocess.SubprocessError, ValueError, IndexError) as exc:
        return {"valid": False, "reason": str(exc), "path": str(python_path)}


def discover_external_runtimes():
    from aethryx_blender import find_blender

    gen_py = resolve_generation_python()
    ov_py = resolve_openvino_python()
    blender = find_blender()
    return {
        "frozen": is_frozen(),
        "install_root": str(install_root()),
        "bundle_root": str(bundle_root()),
        "user_data_root": str(user_data_root()),
        "heavy_resources_root": str(heavy_resources_root()),
        "generation_python": gen_py,
        "openvino_python": ov_py,
        "blender": str(blender) if blender else None,
    }


def diagnose_installed_environment():
    """Return a structured diagnostic of runtimes, scripts, and models for dev and installed modes."""
    runtimes = discover_external_runtimes()
    models = {
        "isnet": find_model(Path("models") / "anime" / "isnetis.onnx"),
        "mediapipe_pose": find_model(Path("models") / "mediapipe" / "pose_landmarker_heavy.task"),
        "mediapipe_face": find_model(Path("models") / "mediapipe" / "face_landmarker.task"),
        "triposg_weights": find_model(Path("pretrained_weights") / "TripoSG" / "model_index.json"),
        "triposr_checkpoint": find_model(Path("pretrained_weights") / "TripoSR" / "model.ckpt"),
        "see_through_checkpoint": find_model(Path("pretrained_weights") / "See-through" / "checkpoint-18000.pt"),
    }
    scripts = {
        name: find_script(Path("scripts") / name)
        for name in (
            "inference_triposg.py", "inference_triposr.py", "segment_see_through.py",
            "openvino_isnet_worker.py", "blender_export.py",
        )
    }
    missing = [key for key, val in models.items() if val is None]
    if not runtimes["generation_python"]:
        missing.append("generation_python")
    if not runtimes["openvino_python"]:
        missing.append("openvino_python")
    missing.extend(f"script:{k}" for k, v in scripts.items() if v is None)
    return {
        "runtimes": runtimes,
        "models": {k: str(v) if v else None for k, v in models.items()},
        "scripts": {k: str(v) if v else None for k, v in scripts.items()},
        "unity_package": str(p) if (p := find_unity_package()) else None,
        "missing": missing,
    }


OPTIONAL_BACKENDS = {
    "openvino-npu": {
        "label": "OpenVINO NPU (Intel AI Boost)",
        "packages": ["openvino==2026.1.0", "numpy==2.2.6", "openvino-telemetry==2026.5.0"],
        "index_url": "https://pypi.org/simple",
        "subdir": Path("Resources") / "openvino-runtime",
        "setting_key": "openvino_python",
    },
    "generation-cuda": {
        "label": "Runtime de generación 3D (CUDA / PyTorch)",
        "packages": [
            "diffusers==0.32.2", "transformers==4.57.6", "huggingface-hub==0.36.2",
            "accelerate==1.15.0", "peft==0.14.0", "einops==0.7.0", "omegaconf==2.4.0",
            "jaxtyping==0.3.7", "typeguard==4.6.1", "numpy==2.2.6", "Pillow>=10.1,<13",
            "opencv-python-headless==4.11.0.86", "scikit-image==0.25.2", "scipy<2",
            "trimesh==4.7.4", "pymeshlab==2025.7.post1", "psutil==7.2.2",
            "rembg[cpu]", "imageio", "xatlas==0.0.11", "moderngl==5.13.0",
            "timm", "pycocotools==2.0.11", "psd-tools==1.14.2", "matplotlib", "PyYAML",
        ],
        "cuda_packages": ["torch==2.11.0+cu128", "torchvision==0.26.0+cu128"],
        "index_url": "https://pypi.org/simple",
        "subdir": Path("Resources") / "generation-runtime",
        "setting_key": "runtime_python",
    },
}


def find_system_python():
    """Find a real host Python 3.10+ interpreter (never the frozen EXE) for optional venv creation."""
    candidates = []
    if not is_frozen():
        candidates.append(sys.executable)
    for name in ("python", "python3.10", "python3"):
        found = shutil.which(name)
        if found:
            candidates.append(found)
    py_launcher = shutil.which("py")
    if py_launcher:
        try:
            out = subprocess.check_output(
                [py_launcher, "-3.10", "-c", "import sys; print(sys.executable)"],
                text=True, timeout=5, stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            ).strip()
            if out:
                candidates.append(out)
        except (OSError, subprocess.SubprocessError):
            pass
    for item in candidates:
        if _is_valid_external_python(item):
            return str(Path(item).resolve())
    return None


def bundled_worker_python():
    candidate = bundle_root() / "worker-python" / "python.exe"
    return str(candidate) if _is_valid_external_python(candidate) else None


def _persistent_worker_python(bundled):
    """Install a copy of the pinned worker base outside the replaceable editor."""
    root = user_data_root() / "Runtimes"
    target = root / "CPython-3.13.17"
    executable = target / "python.exe"
    if executable.is_file():
        return str(executable)
    root.mkdir(parents=True, exist_ok=True)
    stage = Path(mkdtemp(prefix=".cpython-", dir=root))
    try:
        shutil.copytree(Path(bundled).parent, stage, dirs_exist_ok=True)
        try:
            stage.rename(target)
        except OSError:
            if not executable.is_file():
                raise
    finally:
        if stage.exists():
            shutil.rmtree(stage)
    return str(executable)


def plan_optional_backend_install(kind, target_dir=None, base_python=None):
    if kind not in OPTIONAL_BACKENDS:
        raise ValueError(f"Backend opcional desconocido: {kind}")
    spec = OPTIONAL_BACKENDS[kind]
    dest = Path(target_dir).expanduser().resolve() if target_dir else (heavy_resources_root() / spec["subdir"])
    host_py = base_python if _is_valid_external_python(base_python) else (
        bundled_worker_python() or find_system_python()
    )
    return {
        "kind": kind,
        "label": spec["label"],
        "target_dir": str(dest),
        "base_python": host_py,
        "packages": list(spec["packages"]),
        "cuda_packages": list(spec.get("cuda_packages", ())),
        "index_url": spec["index_url"],
        "setting_key": spec["setting_key"],
    }


def install_optional_backend(kind, *, target_dir=None, base_python=None, on_line=None, cancelled=None,
                             requirements_lock=None, wheelhouse=None):
    """Create an isolated runtime venv and install an optional backend after explicit user consent."""
    plan = plan_optional_backend_install(kind, target_dir=target_dir, base_python=base_python)
    if not plan["base_python"]:
        raise ValueError("No se encontró el Python de workers incluido ni un intérprete externo.")
    if (requirements_lock is None) != (wheelhouse is None):
        raise ValueError("El bloqueo y el directorio de wheels deben indicarse juntos.")
    locked = []
    if requirements_lock is not None:
        wheelhouse = Path(wheelhouse).resolve(strict=True)
        if not wheelhouse.is_dir():
            raise ValueError("La ruta de wheels debe ser un directorio.")
        lines = Path(requirements_lock).read_text(encoding="utf-8").splitlines()
        for line in lines:
            match = re.fullmatch(r"([a-z0-9]+(?:-[a-z0-9]+)*==[A-Za-z0-9][A-Za-z0-9.!+_-]*) "
                                 r"--hash=sha256:[0-9a-f]{64}", line)
            if not match:
                raise ValueError("Se requiere un bloqueo de wheels con versiones y SHA-256.")
            locked.append(line)
        if not locked:
            raise ValueError("El bloqueo de wheels está vacío.")
    dest = Path(plan["target_dir"])
    if cancelled is not None and cancelled.is_set():
        return None
    if is_frozen() and plan["base_python"] == bundled_worker_python():
        plan["base_python"] = _persistent_worker_python(plan["base_python"])
    dest.mkdir(parents=True, exist_ok=True)
    environment = Path(mkdtemp(prefix="env-", dir=dest))
    target_py = environment / "Scripts" / "python.exe"
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    env = {key: value for key, value in os.environ.items() if not key.upper().startswith("PIP_")}
    env["PIP_CONFIG_FILE"] = os.devnull
    subprocess.run([plan["base_python"], "-I", "-m", "venv", str(environment)],
                   check=True, creationflags=flags, env=env)
    pip = [str(target_py), "-I", "-m", "pip", "--disable-pip-version-check"]
    install = [*pip, "install", "--no-input", "--only-binary=:all:"]
    commands = []
    if locked:
        staged_lock = environment / "requirements.lock"
        staged_lock.write_text("\n".join(locked) + "\n", encoding="utf-8")
        commands.append([*install, "--no-index", "--no-deps", "--find-links", str(wheelhouse),
                         "--require-hashes", "-r", str(staged_lock)])
    else:
        if plan["cuda_packages"]:
            commands.append([*install, "--no-deps", "--index-url", "https://download.pytorch.org/whl/cu128",
                             *plan["cuda_packages"]])
        commands.append([*install, "--index-url", plan["index_url"], *plan["packages"], *plan["cuda_packages"]])
    commands.append([*pip, "check"])
    if kind == "generation-cuda":
        commands.append([str(target_py), "-I", "-c",
                         "import trimesh; trimesh.creation.box().export(file_type='glb')"])
    for command in commands:
        if cancelled is not None and cancelled.is_set():
            return None
        with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                              encoding="utf-8", errors="replace", creationflags=flags, env=env) as proc:
            for line in proc.stdout:
                if on_line:
                    on_line(line.rstrip())
                if cancelled is not None and cancelled.is_set():
                    proc.kill()
                    proc.communicate()
                    return None
            if proc.wait() != 0:
                raise RuntimeError(f"La instalación de {plan['label']} falló con código {proc.returncode}.")
    if cancelled is not None and cancelled.is_set():
        return None
    plan["target_python"] = set_runtime_python(plan["setting_key"], target_py)
    return plan
