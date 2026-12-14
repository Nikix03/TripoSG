"""Local engine admission and commands for Studio's persistent queue."""

import json
import os
from pathlib import Path
import shutil
import subprocess
from time import monotonic

from PIL import Image

from aethryx_geometry_recovery import _gltf_document, sha256_file
from aethryx_runtime import find_resource, find_script
from aethryx_workers import terminate_worker


STAGES = {
    "instantmesh_views": ("InstantMesh · seis vistas", 10, 6.5, 2, 205),
    "instantmesh_mesh": ("InstantMesh · reconstrucción", 8, 4, 2, 45),
    "hunyuan_shape": ("Hunyuan3D-2mini · forma", 12, 5, 2, 150),
}
MODES = ("Automático", "Máxima fidelidad", "Generación rápida",
         "Reconstrucción multivista", "Reconstrucción localizada")
REGIONS = {
    "face": "Rostro", "eyes": "Ojos y párpados", "head": "Cabeza",
    "hair": "Cabello y trenzas", "torso": "Torso", "arms": "Brazos",
    "hands": "Manos y dedos", "legs": "Piernas", "feet": "Pies",
    "clothes": "Ropa", "accessories": "Accesorios",
}

# Historical execution evidence from AETHRYX_STATUS.md.
PHYSICAL_CAPABILITIES = {
    "triposg": "Malla monovista de cuerpo y recorte facial",
    "triposr": "Malla monovista de cuerpo y cabeza",
    "charactergen": "Cuatro vistas y reconstrucción texturizada en el fixture",
    "instantmesh_views": "Seis vistas a partir de una referencia con alfa",
    "instantmesh_mesh": "Malla de lámina revisada con opción de atlas UV",
    "hunyuan_shape": "Geometría de cuerpo y cabeza sin textura",
}


def select_engine(mode, availability, *, reviewed_views=False):
    """Experimental routing based on local readiness and explicit input type."""
    if reviewed_views:
        candidates = ("instantmesh_mesh",)
    else:
        candidates = {
            MODES[0]: ("triposg", "triposr", "hunyuan_shape"),
            MODES[1]: ("instantmesh_views", "triposg"),
            MODES[2]: ("triposr", "triposg"),
            MODES[3]: ("instantmesh_views", "charactergen"),
            MODES[4]: ("hunyuan_shape", "triposr"),
        }[mode]
    return next((choice for choice in candidates
                 if choice in PHYSICAL_CAPABILITIES and availability.get(choice, False)), None)


def inspect_stage(stage, generation_python):
    instant = stage.startswith("instantmesh")
    base_name = "instantmesh" if instant else "hunyuan3d"
    base = find_resource(Path("external") / base_name) or find_resource(base_name)
    if base is None:
        return None, [f"Falta external/{base_name} en los recursos locales."]
    source, weights = base / "source", base / "weights"
    python = os.environ.get(f"AETHRYX_{stage.upper()}_PYTHON")
    if not python:
        local_python = base / "runtime" / "Scripts" / "python.exe"
        if local_python.is_file():
            python = local_python
    if not python and stage == "instantmesh_mesh":
        relative = Path("external/charactergen-experiment/runtime/Scripts/python.exe")
        python = find_resource(relative)
        if not python and generation_python:
            worker = Path(generation_python).resolve()
            if worker.parent.name.casefold() == "scripts" and len(worker.parents) >= 3:
                candidate = worker.parents[2] / relative
                if candidate.is_file():
                    python = candidate
    if stage != "instantmesh_mesh":
        python = python or generation_python
    runner = find_script("scripts/inference_instantmesh.py" if instant else "scripts/inference_hunyuan_shape.py")
    if stage == "instantmesh_views":
        required = (source / "zero123plus/pipeline.py", weights / "zero123/model_index.json",
                    weights / "zero123/text_encoder/model.safetensors",
                    weights / "zero123/vision_encoder/model.safetensors",
                    weights / "zero123/vae/diffusion_pytorch_model.safetensors",
                    weights / "zero123/unet/diffusion_pytorch_model.safetensors",
                    weights / "instantmesh/diffusion_pytorch_model.bin")
        modules = ("torch", "diffusers", "transformers", "accelerate")
    elif stage == "instantmesh_mesh":
        required = (source / "configs/instant-nerf-base.yaml", weights / "dino/config.json",
                    weights / "dino/pytorch_model.bin", weights / "dino/preprocessor_config.json",
                    weights / "instantmesh/instant_nerf_base.ckpt")
        modules = ("torch", "mcubes", "trimesh", "nvdiffrast", "xatlas")
    else:
        mini = weights / "hunyuan3d-dit-v2-mini-turbo"
        required = (source / "hy3dgen/shapegen/pipelines.py", mini / "config.yaml",
                    mini / "model.fp16.safetensors")
        modules = ("torch", "diffusers", "transformers", "safetensors", "trimesh")
    missing = [str(path.relative_to(base)) for path in required
               if not path.is_file() or not path.stat().st_size]
    if not python or not Path(python).is_file():
        missing.append("Intérprete local")
    if not runner or not Path(runner).is_file():
        missing.append("Adaptador de Studio")
    if missing:
        return None, missing
    overlay = base / "overlay"
    return {"python": str(python), "runner": str(runner), "source": str(source),
            "weights": str(weights), "overlay": str(overlay) if overlay.is_dir() else "",
            "modules": modules, "native_probe": stage == "instantmesh_mesh"}, []


def missing_dependencies(runtime):
    env = {**os.environ, "PYTHONPATH": runtime["overlay"], "PYTHONUTF8": "1"}
    code = ("import importlib.util as u, json, sys;"
            "print(json.dumps([m for m in sys.argv[1:] if u.find_spec(m) is None]))")
    probe = subprocess.run([runtime["python"], "-c", code, *runtime["modules"]],
                           env=env, capture_output=True, text=True, timeout=15, check=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    missing = json.loads(probe.stdout)
    if not missing and runtime.get("native_probe"):
        native = subprocess.run(
            [runtime["python"], "-c", "import torch; import nvdiffrast.torch; import xatlas"],
            env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if native.returncode:
            missing.append("carga nativa de nvdiffrast/xatlas en el runtime configurado")
    return missing


def admission(stage, policy, hardware, available_disk):
    _, minimum_ram, minimum_vram, minimum_disk, _ = STAGES[stage]
    adapter = hardware.nvidia_adapters[0] if len(hardware.nvidia_adapters) == 1 else {}
    free = adapter.get("vram_free_mib")
    total = adapter.get("vram_total_mib")
    usage = adapter.get("compute_utilization_percent")
    capacity = min(policy.budget_gib, total / 1024, free / 1024 - policy.reserve_gib) if (
        total is not None and free is not None
    ) else 0
    ram = max(minimum_ram, policy.minimum_available_ram_gib)
    blockers = []
    if capacity < minimum_vram:
        blockers.append(f"VRAM utilizable {capacity:.2f} GiB de {minimum_vram:g} GiB requeridos")
    if (hardware.ram_available_gib or 0) < ram:
        blockers.append(f"RAM libre inferior a {ram:g} GiB")
    if available_disk < minimum_disk:
        blockers.append(f"Espacio libre inferior a {minimum_disk:g} GiB")
    if policy.utilization_limit is not None and (usage is None or usage >= policy.utilization_limit):
        blockers.append("Uso de GPU fuera del límite del perfil")
    return blockers


def job_parameters(stage, source, *, resolution=128, steps=None, seed=2333, atlas=True,
                   accepted_views=None, region=None):
    if region is not None and (stage != "hunyuan_shape" or region not in REGIONS):
        raise ValueError("Selecciona una región válida para la reconstrucción con Hunyuan.")
    source = Path(source).resolve(strict=True)
    digest = sha256_file(source)
    with Image.open(source) as image:
        if stage == "instantmesh_mesh":
            if (image.size != (640, 960) or accepted_views != digest):
                raise ValueError("La lámina debe coincidir con las seis vistas revisadas.")
        elif image.convert("RGBA").getchannel("A").getextrema() != (0, 255):
            raise ValueError("Selecciona una imagen con máscara alfa revisada.")
    parameters = {"engine": stage, "image": str(source), "input_sha256": digest,
                  "accepted_views_sha256": accepted_views,
                  "settings": {"seed": seed, "resolution": resolution,
                               "steps": steps or (8 if stage == "hunyuan_shape" else 30), "atlas": atlas}}
    if region is not None:
        parameters["region"] = region
    return parameters


def review_regional_candidate(output, region):
    """Record the engine's native placement and diagnostics for a reviewed alpha crop."""
    document = _gltf_document(output)
    accessors = document["accessors"]
    primitives = [primitive for mesh in document["meshes"] for primitive in mesh["primitives"]]
    vertices = [accessors[primitive["attributes"]["POSITION"]]["count"] for primitive in primitives]
    triangles = sum((accessors[primitive["indices"]]["count"] if "indices" in primitive else count) // 3
                    for primitive, count in zip(primitives, vertices) if primitive.get("mode", 4) == 4)
    report = {
        "region": region, "acceptance": "pending_review",
        "reference_kind": "reviewed_alpha_crop", "orientation": "native_unverified",
        "node_transforms": [
            {key: node[key] for key in ("name", "matrix", "translation", "rotation", "scale") if key in node}
            for node in document.get("nodes", [])
        ],
        "mesh_count": len(document["meshes"]), "primitive_vertex_count": sum(vertices),
        "triangle_list_face_count": triangles,
    }
    if region in ("face", "head"):
        from face_quality import screen_head
        try:
            report["facial_topology"] = screen_head(output)
        except (OSError, ValueError, MemoryError) as exc:
            report["facial_diagnostic_error"] = str(exc)
    return report


def run_stage(data, runtime, folder, policy, cancelled):
    stage, source = data["engine"], Path(data["image"])
    folder.mkdir(parents=True, exist_ok=False)
    snapshot = folder / ("input" + source.suffix.lower())
    shutil.copyfile(source, snapshot)
    digest = sha256_file(snapshot)
    if digest != data["input_sha256"] or (stage == "instantmesh_mesh"
                                         and data["accepted_views_sha256"] != digest):
        raise ValueError("Cambió la referencia o la lámina aceptada.")
    output = folder / ("views.png" if stage == "instantmesh_views" else "candidate.glb")
    settings = data["settings"]
    command = [runtime["python"], "-u", runtime["runner"]]
    if stage.startswith("instantmesh"):
        command.append("views" if stage == "instantmesh_views" else "mesh")
    command.extend([str(snapshot), str(output), "--source", runtime["source"], "--weights",
                    runtime["weights"], "--steps", str(settings["steps"]), "--seed",
                    str(settings["seed"]), "--resolution", str(settings["resolution"])])
    if stage == "instantmesh_mesh" and settings["atlas"]:
        command.append("--atlas")
    if cancelled.is_set():
        return None
    started = monotonic()
    log_path = folder / "worker.log"
    from aethryx_genesis import inference_slot
    with inference_slot(), log_path.open("xb") as log, subprocess.Popen(
        command, env=policy.worker_environment({**os.environ, "PYTHONPATH": runtime["overlay"], "PYTHONUTF8": "1"}),
        stdout=log, stderr=subprocess.STDOUT, creationflags=policy.creation_flags,
    ) as process:
        while process.poll() is None:
            if cancelled.wait(.2):
                terminate_worker(process)
                return None
            if monotonic() - started > 1800:
                terminate_worker(process)
                raise ValueError("El worker alcanzó el límite de 30 minutos.")
        if process.returncode:
            with log_path.open("rb") as error_log:
                error_log.seek(max(0, log_path.stat().st_size - 3000))
                raise ValueError(error_log.read().decode("utf-8", errors="replace"))
    if stage == "instantmesh_views":
        with Image.open(output) as image:
            if image.size != (640, 960):
                raise ValueError("El worker no produjo una lámina de seis vistas válida.")
            image.verify()
    else:
        from studio_project import validate_glb
        validate_glb(output)
    provenance = {**data, "runtime": runtime, "output_sha256": sha256_file(output),
                  "elapsed_seconds": monotonic() - started, "policy": vars(policy)}
    if data.get("region") is not None:
        provenance["regional_review"] = review_regional_candidate(output, data["region"])
    if cancelled.is_set():
        return None
    with (folder / "provenance.json").open("x", encoding="utf-8") as stream:
        json.dump(provenance, stream, indent=2, allow_nan=False)
    return output
