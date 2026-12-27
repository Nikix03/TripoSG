"""Offline orchestration for the separately installed CharacterGen research runtime."""

from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
from shutil import copyfile, disk_usage
import subprocess
from tempfile import mkdtemp
from time import perf_counter

from PIL import Image
import psutil

from aethryx_adaptive import TARGETS, _nvidia_adapters
from aethryx_runtime import find_script, heavy_resources_root, install_root
from aethryx_workers import terminate_worker
from studio_project import validate_glb


class CharacterGenCancelled(Exception):
    pass


class CharacterGenMemoryError(ValueError):
    """The stage can be retried after resource conditions change."""


class CharacterGenPressure(CharacterGenMemoryError):
    """A transient condition that can be rechecked without starting a worker."""


class CharacterGenWorkerMemoryError(CharacterGenMemoryError):
    """The isolated worker exited after failing a memory check or allocation."""


GiB = 1024**3
_PEAKS = ("peak_process_rss_bytes", "peak_cuda_reserved_bytes", "peak_cuda_allocated_bytes")


def _worker_measurements(folder):
    try:
        metrics = json.loads((folder / "metrics.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(metrics, dict):
        return {}
    return {key: metrics[key] for key in (*_PEAKS, "loading_seconds", "total_seconds")
            if type(metrics.get(key)) in (int, float) and 0 <= metrics[key] < math.inf}


def latest_resource_evidence(folder):
    """Return allowlisted evidence from a local job, without logs or filesystem paths."""
    paths = list(Path(folder).glob("*/resources.json"))
    try:
        path = max(paths, key=lambda entry: entry.stat().st_mtime_ns)
        with path.open(encoding="utf-8") as stream:
            data = json.loads(stream.read(16385))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    stage = data.get("stage")
    status = data.get("status")
    if stage not in ("first-life-2d.py", "first-life-3d.py"):
        return None
    if status not in ("validated", "failed", "memory", "cancelled"):
        return None
    evidence = {"stage": "2D" if stage == "first-life-2d.py" else "3D", "status": status}
    for key in ("ram_available_gib", "ram_required_gib", "vram_available_mib", "vram_required_mib",
                "cpu_percent", "gpu_percent", "waited_seconds", "elapsed_seconds"):
        value = data.get(key)
        if type(value) in (int, float) and 0 <= value < math.inf:
            evidence[key] = value
    return evidence


def fingerprint(path):
    with Path(path).open("rb") as stream:
        digest = sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _check_views(folder):
    for index in range(4):
        view = folder / f"view-{index:02}.png"
        if view.resolve() != view.absolute():
            raise ValueError("Las vistas del trabajo deben ser archivos locales del directorio de etapa.")
        with Image.open(view) as image:
            image.verify()


def _view_record(folder, data):
    return {"input_sha256": data["hashes"],
            "origin": "synthesized" if len(data["inputs"]) == 1 else "provided",
            "views": [fingerprint(folder / f"view-{index:02}.png") for index in range(4)]}


def _record_view_integrity(folder, data):
    (folder / "view-integrity.json").write_text(json.dumps(_view_record(folder, data)), encoding="utf-8")


def _verify_view_integrity(folder, data):
    try:
        with (folder / "view-integrity.json").open(encoding="utf-8") as source:
            record = json.loads(source.read(4097))
    except FileNotFoundError as exc:
        raise ValueError("Las vistas anteriores carecen de huellas registradas. Consérvalas para revisión manual.") from exc
    if record != _view_record(folder, data):
        raise ValueError("Las vistas guardadas cambiaron o pertenecen a otras entradas.")


def reviewable_mesh(path):
    document = validate_glb(path)
    materials = document.get("materials", [])
    textured = {index for index, material in enumerate(materials)
                if material.get("pbrMetallicRoughness", {}).get("baseColorTexture")}
    if document.get("skins") or not document.get("images") or not any(
        primitive.get("attributes", {}).get("TEXCOORD_0") is not None
        and primitive.get("material") in textured
        for mesh in document["meshes"] for primitive in mesh["primitives"]
    ):
        raise ValueError("Se esperaba un GLB CharacterGen sin rig, con UV y textura Base Color.")
    return str(path)


def native_review_mesh(folder):
    """Prefer a native mesh copy with the CharacterGen GLB axes, without smoothing."""
    folder = Path(folder)
    target = folder / "review-native.glb"
    if target.is_file():
        return reviewable_mesh(target)
    source = folder / "model-00.obj"
    if not source.is_file():
        return reviewable_mesh(folder / "output.glb")

    from math import pi
    import trimesh

    mesh = trimesh.load(source, force="mesh", process=False)
    rotation = trimesh.transformations.rotation_matrix
    mesh.apply_transform(rotation(pi, (0, 1, 0)) @ rotation(-pi / 2, (1, 0, 0)))
    scratch = Path(mkdtemp(prefix="revision-nativa-", dir=folder)) / target.name
    # CharacterGen writes map_Kd without Kd. Avoid the OBJ reader's grey default.
    material = getattr(mesh.visual, "material", None)
    if getattr(material, "image", None) is not None:
        from trimesh.visual.material import PBRMaterial
        mesh.visual.material = PBRMaterial(baseColorTexture=material.image,
                                           baseColorFactor=[255] * 4, metallicFactor=0., roughnessFactor=1.)
    mesh.export(scratch)
    reviewable_mesh(scratch)
    if sum(len(mesh_part.faces) for mesh_part in
           trimesh.load(scratch, force="scene", process=False).geometry.values()) != len(mesh.faces):
        raise ValueError("La conversión GLB nativa no conservó todas las caras.")
    scratch.rename(target)
    try:
        report = json.loads((folder / "resources.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        report = {}
    if isinstance(report, dict) and report.get("stage") == "first-life-3d.py" and report.get("status") == "validated":
        (folder / "native-orientation.json").write_text(json.dumps({
            "format": "charactergen-first-life-native-v1", "sha256": fingerprint(target), "front_axis": -1,
        }), encoding="utf-8")
    return str(target)


def verified_native_orientation(mesh):
    path = Path(mesh)
    if path.name != "review-native.glb" or path.resolve() != path.absolute():
        return None
    try:
        with path.with_name("native-orientation.json").open(encoding="utf-8") as source:
            data = json.loads(source.read(4097))
        if (isinstance(data, dict) and data.get("format") == "charactergen-first-life-native-v1"
                and type(data.get("front_axis")) is int and data["front_axis"] == -1
                and data.get("sha256") == fingerprint(path)):
            return -1
    except (OSError, ValueError):
        pass
    return None


def verified_front_snapshot(mesh, data):
    """Use copied input bytes only when they match the registered observation."""
    if data.get("existing_mesh"):
        return None
    inputs = data.get("inputs", data.get("images", ()))
    if len(inputs) not in (1, 4):
        return None
    folder = Path(mesh).parent.parent
    hashes = data.get("hashes")
    try:
        if data.get("engine") == "genesis_neural":
            with (folder / "entradas.json").open(encoding="utf-8") as source:
                hashes = json.loads(source.read(4097))
        if not isinstance(hashes, list) or len(hashes) != len(inputs):
            return None
        views = folder / "views"
        snapshots = list(views.glob("reference.*" if len(inputs) == 1 else "source-3.*"))
        if len(snapshots) != 1 or snapshots[0].resolve() != snapshots[0].absolute():
            return None
        if fingerprint(snapshots[0]) == hashes[-1]:
            return str(snapshots[0]), False
    except (OSError, ValueError):
        pass
    return None


def _admit(folder, policy, telemetry=None, *, history=None):
    history = history or {}
    free_ram = psutil.virtual_memory().available / GiB
    minimum_ram = max(8, policy.minimum_available_ram_gib if policy else 0)
    minimum_ram = max(minimum_ram, history.get("peak_process_rss_bytes", 0) / GiB)
    adapters = _nvidia_adapters()
    free_vram = adapters[0]["vram_free_mib"] if adapters else None
    gpu_percent = adapters[0].get("compute_utilization_percent") if adapters else None
    cpu_percent = psutil.cpu_percent(interval=.1) if policy else None
    engine_vram = max(4.5, history.get("peak_cuda_reserved_bytes", 0) / GiB)
    minimum_vram = max(5, engine_vram + (policy.reserve_gib if policy else 0)) * 1024
    if telemetry is not None:
        telemetry.update(ram_available_gib=free_ram, ram_required_gib=minimum_ram,
                         vram_available_mib=free_vram, vram_required_mib=minimum_vram,
                         nominal_profiles_gib=list(TARGETS), prior_worker_peaks_bytes=history,
                         configured_vram_budget_gib=policy.budget_gib if policy else None,
                         profile=policy.mode if policy else None, cpu_percent=cpu_percent, gpu_percent=gpu_percent)
    if policy and policy.budget_gib < engine_vram:
        raise CharacterGenMemoryError(f"Presupuesto VRAM insuficiente ({policy.budget_gib:g}/{engine_vram:.1f} GiB).")
    if free_vram is None:
        raise CharacterGenMemoryError("CharacterGen requiere una lectura de VRAM NVIDIA libre.")
    if disk_usage(folder).free < GiB:
        raise ValueError("La carpeta de trabajo necesita al menos 1 GiB libre.")
    shortages = []
    if free_ram < minimum_ram:
        shortages.append(f"memoria RAM disponible insuficiente ({free_ram:.1f}/{minimum_ram:.1f} GiB)")
    if free_vram < minimum_vram:
        shortages.append(f"VRAM NVIDIA libre insuficiente ({free_vram / 1024:.1f}/{minimum_vram / 1024:.1f} GiB)")
    limit = policy.utilization_limit if policy else None
    if limit is not None:
        for component, usage in (("CPU", cpu_percent), ("GPU", gpu_percent)):
            if usage is not None and usage >= limit:
                shortages.append(f"{component} ocupada ({usage:.0f} %, límite {limit} %)")
    if shortages:
        raise CharacterGenPressure("Trabajo aplazado por " + " · ".join(shortages) + ".")


def _await_admission(folder, policy, evidence, history, cancel, on_wait):
    started = perf_counter()
    deadline = started + (policy.wait_seconds if policy else 0)
    waiting = False
    consecutive = 0
    while not cancel.is_set():
        try:
            _admit(folder, policy, evidence, history=history)
        except CharacterGenPressure as exc:
            remaining = deadline - perf_counter()
            evidence["waited_seconds"] = perf_counter() - started
            if remaining <= 0:
                raise
            waiting = True
            consecutive = 0
            on_wait(str(exc))
        else:
            consecutive += 1
            if not waiting or consecutive >= 2:
                evidence["waited_seconds"] = perf_counter() - started
                return
            remaining = deadline - perf_counter()
            if remaining <= 0:
                raise CharacterGenPressure("La disponibilidad de recursos todavía no es estable. Reintenta desde la cola.")
        if cancel.wait(min(5, remaining)):
            break
    raise CharacterGenCancelled()


def _execute(command, folder, cancel, *, on_progress=None, steps=None, policy=None, allocator_floor_mib=None):
    environment = {**os.environ, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
                   "HF_HUB_DISABLE_TELEMETRY": "1"}
    if policy is not None:
        environment = policy.worker_environment(environment)
    if allocator_floor_mib is not None:
        environment["AETHRYX_CHARACTERGEN_ALLOCATOR_FLOOR_MIB"] = str(allocator_floor_mib)
    from aethryx_genesis import inference_slot
    with inference_slot(), (folder / "worker.log").open("wb") as log, subprocess.Popen(
        command, stdout=log, stderr=subprocess.STDOUT, env=environment,
        creationflags=policy.creation_flags if policy else getattr(subprocess, "CREATE_NO_WINDOW", 0),
    ) as process:
        if on_progress is None:
            while process.poll() is None:
                if cancel.wait(.2):
                    terminate_worker(process)
                    raise CharacterGenCancelled()
        else:
            with (folder / "worker.log").open("rb") as reader:
                pending = b""
                denoising = False
                last = -1
                while True:
                    pending += reader.read(65536)
                    *lines, pending = re.split(rb"[\r\n]", pending)
                    pending = pending[-8192:]
                    for line in lines:
                        if line.startswith(b"Inference start"):
                            denoising = True
                        match = re.search(rb"\|\s*(\d+)/(\d+)\s*\[", line) if denoising else None
                        if match:
                            done, total = map(int, match.groups())
                            if total == steps and last < done <= total:
                                on_progress(done, total)
                                last = done
                    if process.poll() is not None:
                        break
                    if cancel.wait(.2):
                        terminate_worker(process)
                        raise CharacterGenCancelled()
        if process.returncode:
            with (folder / "worker.log").open("rb") as stream:
                stream.seek(max(0, stream.seek(0, 2) - 2000))
                tail = stream.read().decode("utf-8", errors="replace")
            if any(marker in tail.casefold() for marker in ("cuda out of memory", "outofmemoryerror",
                                                           "cuda error: out of memory", "not enough memory", "memoryerror",
                                                           "memoria ram disponible insuficiente")):
                raise CharacterGenWorkerMemoryError(
                    f"CharacterGen informó memoria insuficiente. Se conservaron las etapas válidas. "
                    f"Reintenta cuando haya recursos. Registro: {folder}\n{tail}"
                )
            raise ValueError(f"CharacterGen salió con código {process.returncode}. Registro: {folder}\n{tail}")


def run_character_gen(folder, data, cancel, on_stage, policy=None, *, on_progress=None, review_views=None):
    from aethryx_focus import character_root
    root = character_root()
    python = root / "runtime" / "Scripts" / "python.exe"
    tools = root / "source" / "first_life"
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    views = folder / "views"
    result = folder / "mesh"

    def check_cancel():
        if cancel.is_set():
            raise CharacterGenCancelled()

    def attempt_stage(number, script, output, arguments, label):
        check_cancel()
        if not python.is_file() or not (tools / script).is_file():
            raise ValueError("Falta el runtime privado CharacterGen. Configura AETHRYX_CHARACTERGEN_ROOT.")
        on_stage(number, label)
        scratch = Path(mkdtemp(prefix=output.name + "-intento-", dir=folder))
        started = perf_counter()
        evidence = {"stage": script, "status": "failed"}
        previous = {}
        for attempt in folder.glob(output.name + "-intento-*"):
            for key, value in _worker_measurements(attempt).items():
                if key in _PEAKS:
                    previous[key] = max(previous.get(key, 0), value)
        try:
            _await_admission(folder, policy, evidence, previous, cancel,
                             lambda reason: on_stage(number, f"En espera de recursos · {reason}"))
            check_cancel()
            on_stage(number, label)
            options = {}
            launcher = []
            if policy is not None:
                wrapper = find_script("scripts/charactergen_worker.py")
                if wrapper is None:
                    raise FileNotFoundError("Falta el lanzador de presupuestos de CharacterGen.")
                launcher = [str(wrapper)]
                options.update(policy=policy, allocator_floor_mib=max(
                    4608, math.ceil(previous.get("peak_cuda_reserved_bytes", 0) / 1024**2),
                ))
            command = [str(python), "-u", *launcher, str(tools / script), *arguments(scratch)]
            if output == views and on_progress is not None:
                options.update(on_progress=on_progress, steps=data["settings"]["steps"])
            _execute(command, scratch, cancel, **options)
            check_cancel()
            if output == views:
                _check_views(scratch)
                _record_view_integrity(scratch, data)
            else:
                reviewable_mesh(scratch / "output.glb")
            evidence["status"] = "validated"
        except CharacterGenMemoryError:
            evidence["status"] = "memory"
            raise
        except CharacterGenCancelled:
            evidence["status"] = "cancelled"
            raise
        finally:
            evidence.update(elapsed_seconds=perf_counter() - started, worker=_worker_measurements(scratch))
            (scratch / "resources.json").write_text(json.dumps(evidence, indent=2, allow_nan=False), encoding="utf-8")
        scratch.rename(output)

    def run_stage(number, script, output, arguments, label):
        try:
            attempt_stage(number, script, output, arguments, label)
        except CharacterGenWorkerMemoryError:
            if policy is None or not policy.wait_seconds:
                raise
            on_stage(number, "Memoria insuficiente · volver a comprobar antes de reintentar una vez")
            attempt_stage(number, script, output, arguments, label)

    check_cancel()
    if result.is_dir():
        return native_review_mesh(result)
    if data.get("existing_mesh"):
        on_stage(0, "Verificar un GLB CharacterGen existente")
        scratch = Path(mkdtemp(prefix="malla-importada-", dir=folder))
        copyfile(data["existing_mesh"], scratch / "output.glb")
        check_cancel()
        if fingerprint(scratch / "output.glb") != data["hashes"][0]:
            raise ValueError("El GLB cambió desde que se registró el trabajo.")
        reviewable_mesh(scratch / "output.glb")
        scratch.rename(result)
        return str(result / "output.glb")
    if views.is_dir():
        on_stage(0, "Reutilizar vistas confirmadas del intento anterior")
        _check_views(views)
        _verify_view_integrity(views, data)
    else:
        inputs = data["inputs"]
        if len(inputs) not in (1, 4) or len(inputs) != len(data["hashes"]):
            raise ValueError("CharacterGen necesita una imagen o cuatro vistas ordenadas.")
        if [fingerprint(path) for path in inputs] != data["hashes"]:
            raise ValueError("Las referencias cambiaron. Registra un nuevo trabajo para utilizar esas imágenes.")
        if len(inputs) == 4:
            on_stage(0, "Preparar cuatro vistas confirmadas")
            scratch = Path(mkdtemp(prefix="vistas-importadas-", dir=folder))
            for index, path in enumerate(inputs):
                check_cancel()
                snapshot = scratch / f"source-{index}{Path(path).suffix}"
                copyfile(path, snapshot)
                if fingerprint(snapshot) != data["hashes"][index]:
                    raise ValueError("Una vista cambió mientras se preparaba el trabajo.")
            from aethryx_reference_028 import prepare_views
            prepare_views([scratch / f"source-{i}{Path(p).suffix}" for i, p in enumerate(inputs)],
                          scratch, check_cancel)
            _check_views(scratch)
            _record_view_integrity(scratch, data)
            scratch.rename(views)
        else:
            def staged_arguments(path):
                snapshot = path / ("reference" + Path(inputs[0]).suffix)
                copyfile(inputs[0], snapshot)
                if fingerprint(snapshot) != data["hashes"][0]:
                    raise ValueError("La entrada cambió mientras se preparaba el trabajo.")
                return [str(path), "--input", str(snapshot), "--steps", str(data["settings"]["steps"]),
                        "--seed", str(data["settings"]["seed"])]
            run_stage(0, "first-life-2d.py", views, staged_arguments, "Segmentación y síntesis multivista")

    reconstruction_views = views
    if review_views is not None and len(data["inputs"]) == 1:
        inputs = tuple(views / f"view-{index:02}.png" for index in range(4))
        expected = [fingerprint(path) for path in inputs]
        order = review_views(inputs)
        check_cancel()
        if order is None:
            raise CharacterGenCancelled()
        if (len(order) != 4 or any(type(index) is not int for index in order)
                or set(order) != {0, 1, 2, 3}):
            raise ValueError("Confirma un orden que use las cuatro vistas exactamente una vez.")
        reconstruction_views = Path(mkdtemp(prefix="vistas-revisadas-", dir=folder))
        for destination, index in enumerate(order):
            target = reconstruction_views / f"view-{destination:02}.png"
            copyfile(inputs[index], target)
            if fingerprint(target) != expected[index]:
                raise ValueError("Una vista cambió durante la revisión.")
        (reconstruction_views / "view-integrity.json").write_text(
            json.dumps({"origin": "synthesized_reviewed", "roles": ["right", "back", "left", "front"],
                        "input_sha256": data["hashes"], "original_indices": list(order),
                        "views": [expected[index] for index in order]}), encoding="utf-8")
    run_stage(1, "first-life-3d.py", result, lambda path: [str(reconstruction_views), str(path)],
              "Reconstrucción neural, UV y texturas")
    check_cancel()
    return native_review_mesh(result)
