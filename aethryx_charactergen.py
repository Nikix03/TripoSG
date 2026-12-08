"""Offline orchestration for the separately installed CharacterGen research runtime."""

from hashlib import sha256
import os
from pathlib import Path
import re
from shutil import copyfile, disk_usage
import subprocess
from tempfile import mkdtemp

from PIL import Image
import psutil

from aethryx_adaptive import _nvidia_adapters
from aethryx_runtime import heavy_resources_root, install_root
from aethryx_workers import terminate_worker
from studio_project import validate_glb


class CharacterGenCancelled(Exception):
    pass


def fingerprint(path):
    with Path(path).open("rb") as stream:
        digest = sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _check_views(folder):
    for index in range(4):
        with Image.open(folder / f"view-{index:02}.png") as image:
            image.verify()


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
    mesh.export(scratch)
    reviewable_mesh(scratch)
    if sum(len(mesh_part.faces) for mesh_part in
           trimesh.load(scratch, force="scene", process=False).geometry.values()) != len(mesh.faces):
        raise ValueError("La conversión GLB nativa no conservó todas las caras.")
    scratch.rename(target)
    return str(target)


def _admit(folder, policy):
    free_ram = psutil.virtual_memory().available / 1024**3
    minimum_ram = max(8, policy.minimum_available_ram_gib if policy else 0)
    if free_ram < minimum_ram:
        raise ValueError(f"Trabajo aplazado por memoria RAM disponible insuficiente ({free_ram:.1f} GiB).")
    adapters = _nvidia_adapters()
    free_vram = adapters[0]["vram_free_mib"] if adapters else None
    minimum_vram = 5 * 1024
    if free_vram is None or free_vram < minimum_vram:
        raise ValueError("CharacterGen requiere al menos 5 GiB de VRAM NVIDIA libre para iniciar esta etapa.")
    if policy and (policy.budget_gib < 4.5 or free_vram < (4.5 + policy.reserve_gib) * 1024):
        raise ValueError("El perfil VRAM elegido no deja suficiente memoria para CharacterGen.")
    if disk_usage(folder).free < 1024**3:
        raise ValueError("La carpeta de trabajo necesita al menos 1 GiB libre.")


def _execute(command, folder, cancel, *, on_progress=None, steps=None):
    environment = {**os.environ, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
                   "HF_HUB_DISABLE_TELEMETRY": "1"}
    with (folder / "worker.log").open("wb") as log, subprocess.Popen(
        command, stdout=log, stderr=subprocess.STDOUT, env=environment,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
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
            raise ValueError(f"CharacterGen salió con código {process.returncode}. Registro: {folder}\n{tail}")


def run_character_gen(folder, data, cancel, on_stage, policy=None, *, on_progress=None):
    local = heavy_resources_root() / "External" / "charactergen-experiment"
    fallback = local if local.is_dir() else install_root() / "external" / "charactergen-experiment"
    root = Path(os.environ.get("AETHRYX_CHARACTERGEN_ROOT") or fallback).resolve()
    python = root / "runtime" / "Scripts" / "python.exe"
    tools = root / "source" / "first_life"
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    views = folder / "views"
    result = folder / "mesh"

    def check_cancel():
        if cancel.is_set():
            raise CharacterGenCancelled()

    def run_stage(number, script, output, arguments, label):
        check_cancel()
        if not python.is_file() or not (tools / script).is_file():
            raise ValueError("Falta el runtime privado CharacterGen. Configura AETHRYX_CHARACTERGEN_ROOT.")
        on_stage(number, label)
        _admit(folder, policy)
        scratch = Path(mkdtemp(prefix=output.name + "-intento-", dir=folder))
        command = [str(python), "-u", str(tools / script), *arguments(scratch)]
        if output == views and on_progress is not None:
            _execute(command, scratch, cancel, on_progress=on_progress, steps=data["settings"]["steps"])
        else:
            _execute(command, scratch, cancel)
        check_cancel()
        if output == views:
            _check_views(scratch)
        else:
            reviewable_mesh(scratch / "output.glb")
        scratch.rename(output)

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
                with Image.open(snapshot) as image:
                    image.convert("RGBA").save(scratch / f"view-{index:02}.png")
            _check_views(scratch)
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

    run_stage(1, "first-life-3d.py", result, lambda path: [str(views), str(path)],
              "Reconstrucción neural, UV y texturas")
    check_cancel()
    return native_review_mesh(result)
