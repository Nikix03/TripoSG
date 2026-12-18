"""Run an optional Blender installation as an isolated export worker."""

import json
import hashlib
import os
from pathlib import Path
import re
import shutil
import time
import subprocess
from tempfile import TemporaryDirectory

from studio_project import validate_glb
from aethryx_adaptive import build_adaptive_plan


FORMATS = {".blend", ".fbx", ".glb"}


def find_blender(configured=None):
    if configured:
        path = Path(configured)
        return path.resolve() if path.is_file() else None
    steam = Path("F:/SteamLibrary/steamapps/common/Blender/blender.exe")
    if steam.is_file():
        return steam
    executable = shutil.which("blender")
    if executable:
        return Path(executable).resolve()
    for root in (Path(os.environ.get("ProgramFiles", "C:/Program Files")), Path("C:/Program Files")):
        candidates = sorted((root / "Blender Foundation").glob("Blender */blender.exe"), reverse=True)
        if candidates:
            return candidates[0].resolve()
    return None


def blender_version(executable):
    result = subprocess.run([str(executable), "--version"], capture_output=True, text=True,
                            timeout=15, check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    version = re.search(r"Blender (\d+)\.(\d+)\.(\d+)", result.stdout)
    if version is None or not 4 <= int(version[1]) <= 5:
        raise ValueError("El backend requiere Blender 4.x o 5.x.")
    return version[0]


def glb_features(data):
    primitives = [p for m in data["meshes"] for p in m["primitives"]]
    return {
        "bones": max((len(s["joints"]) for s in data.get("skins", [])), default=0),
        "shape_targets": max(len(p.get("targets", [])) for p in primitives),
        "uv_sets": max(sum(a.startswith("TEXCOORD_") for a in p["attributes"]) for p in primitives),
        "weighted": any("WEIGHTS_0" in p["attributes"] for p in primitives),
        "transparent": any(m.get("alphaMode", "OPAQUE") != "OPAQUE" for m in data.get("materials", [])),
        **{k: len(data.get(k, [])) for k in ("animations", "skins", "images", "materials")},
    }


def export_with_blender(executable, source, output, cancelled, *, on_process=lambda process: None, repair=False, timeout=600, progress=lambda text: None):
    source, output = Path(source).resolve(), Path(output).resolve()
    if cancelled.is_set():
        return None
    if source == output or output.suffix.lower() not in FORMATS or output.exists():
        raise ValueError("Elige una salida nueva BLEND, FBX o GLB.")
    scene = validate_glb(source)
    if any("uri" in item and not item["uri"].startswith("data:")
           for kind in ("buffers", "images") for item in scene.get(kind, [])):
        raise ValueError("Usa un GLB con recursos incrustados para la revisión local.")
    original = glb_features(scene)
    progress("Validando Blender")
    version = blender_version(executable)
    plan = build_adaptive_plan(engine_id="blender")
    if cancelled.is_set():
        return None
    from aethryx_runtime import find_script
    output.parent.mkdir(parents=True, exist_ok=True)
    worker = find_script("scripts/blender_export.py")
    sidecar = output.with_name(output.name + ".quality.json")
    if sidecar.exists():
        raise ValueError("El informe ya existe. Elige otra salida.")
    started = time.monotonic()
    progress("Importación y diagnóstico de geometría")
    with TemporaryDirectory(prefix=".aethryx-blender-", dir=output.parent) as directory:
        folder = Path(directory)
        staged = folder / output.name
        request = folder / "request.json"
        response = folder / "response.json"
        request.write_text(json.dumps({"input": str(source), "output": str(staged),
                                       "response": str(response), "repair": repair is True}), encoding="utf-8")
        command = [str(executable), "--background", "--factory-startup", "--disable-autoexec",
                   "--python-exit-code", "1", "--python", str(worker), "--", str(request)]
        with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, encoding="utf-8", errors="replace",
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as process:
            try:
                on_process(process)
                while True:
                    if time.monotonic() - started >= timeout:
                        process.kill()
                        process.communicate()
                        raise TimeoutError("Blender excedió el tiempo permitido.")
                    if cancelled.is_set():
                        if process.poll() is None:
                            process.kill()
                        process.communicate()
                        return None
                    try:
                        log, _ = process.communicate(timeout=.2)
                        break
                    except subprocess.TimeoutExpired:
                        pass
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()
                on_process(None)
            if process.returncode or not response.is_file() or not staged.is_file():
                raise ValueError("Blender no completó la exportación.\n" + log[-3000:])
        progress("Comprobando exportación")
        report = json.loads(response.read_text(encoding="utf-8"))
        if report.get("status") != "complete" or not report.get("meshes"):
            raise ValueError("El informe de Blender carece de mallas verificables.")
        if output.suffix.lower() == ".glb":
            exported = glb_features(validate_glb(staged))
            report["glb_features"] = {"before": original, "after": exported}
            lost = [k for k in original if exported[k] < original[k]]
            if lost:
                raise ValueError("Se detuvo la copia GLB por posible pérdida de datos: " + ", ".join(lost))
        else:
            with staged.open("rb") as stream:
                magic = b"BLENDER" if output.suffix.lower() == ".blend" else b"Kaydara FBX Binary"
                if stream.read(len(magic)) != magic:
                    raise ValueError("La salida no tiene la cabecera esperada.")
        if cancelled.is_set():
            return None
        # Hard linking within the staging volume publishes the validated output without replacing a file.
        digest = hashlib.sha256()
        with staged.open("rb") as stream:
            for block in iter(lambda: stream.read(1024*1024), b""):
                digest.update(block)
        report.update(sha256=digest.hexdigest(), blender=version, bytes=staged.stat().st_size, adaptive=plan.reason,
                      seconds=round(time.monotonic()-started, 3), log=log[-3000:])
        response.write_text(json.dumps(report, indent=2), encoding="utf8")
        os.link(staged, output)
        os.link(response, sidecar)
        return report
