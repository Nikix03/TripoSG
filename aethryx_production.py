"""Additive Unity reviews. Never import over a pre-existing delivery."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import uuid

from aethryx_runtime import find_script, load_studio_settings
from aethryx_unity import inspect_creator_companion_project, unity_editors


def preferred_project():
    return Path(os.environ.get("AETHRYX_UNITY_PROJECT") or
                load_studio_settings().get("unity_project") or r"G:\unity\AETHRYXUnityValidation")


def require_closed(project):
    import psutil
    if (project / "Temp/UnityLockfile").exists():
        raise RuntimeError("Unity tiene el proyecto bloqueado. Cierra el Editor y vuelve a intentar.")
    for p in psutil.process_iter(["name"]):
        if (p.info["name"] or "").lower() not in ("unity.exe", "unity"):
            continue
        try:
            args = p.cmdline()
        except psutil.NoSuchProcess:
            continue
        paths = [Path(value).resolve() for flag, value in zip(args, args[1:]) if flag.lower() == "-projectpath"]
        if not paths or project in paths:
            raise RuntimeError("Cierra la sesión de Unity de este proyecto antes de importar.")


def open_review(project, folder, method, editor):
    require_closed(project)
    subprocess.Popen([str(editor), "-projectPath", str(project), "-executeMethod", method + ".Show"],
                     env={**os.environ, "AETHRYX_REVIEW_FOLDER": folder})


def produce(source, expected, project, *, show=True, rebirth=None):
    from aethryx_focus import audit
    from aethryx_genesis import inference_slot

    project = Path(project).resolve(strict=True)
    info = inspect_creator_companion_project(project)
    if info["warnings"]:
        raise ValueError(" ".join(info["warnings"]))
    editor = unity_editors()[info["unity"]]
    manifest = json.loads((project / "Packages/manifest.json").read_text("utf-8-sig"))
    if "com.nikix.aethryx" not in manifest["dependencies"]:
        raise ValueError("Instala el puente Unity AETHRYX en el proyecto configurado.")
    content = Path(source).read_bytes()
    if hashlib.sha256(content).hexdigest() != expected.lower():
        raise ValueError("La entrega cambió antes de la importación.")
    audit(content)
    script = Path(find_script("scripts/AethryxProduction.cs")).read_text("utf-8")
    method = "AethryxProduction_" + hashlib.sha256(script.encode()).hexdigest()[:12]
    script = script.replace("class AethryxProduction", "class " + method)
    if rebirth is not None:
        if rebirth not in ("PC", "Showcase", "Mobile") or project != Path(r"G:\unity\AETHRYXUnityValidation").resolve():
            raise ValueError("Perfil o destino de Niki inválido")
        # Scope the existing importer's temporary asset folder to the new version namespace.
        package = manifest["dependencies"]["com.nikix.aethryx"]
        importer = Path(package.removeprefix("file:")) / "Editor/AethryxImporter.cs"
        local = importer.read_text("utf-8-sig")
        local = "\n".join(line for line in local.splitlines() if "[MenuItem(" not in line)
        local = local.replace('"Assets/AETHRYX', '"Assets/AETHRYX/Production/NikiRebirth')
        local = local.replace('if (!AssetDatabase.IsValidFolder("Assets/AETHRYX/Production/NikiRebirth")) AssetDatabase.CreateFolder("Assets", "AETHRYX");',
                              'if (!AssetDatabase.IsValidFolder("Assets/AETHRYX/Production/NikiRebirth")) throw new IOException();')
        tag = hashlib.sha256(local.encode()).hexdigest()[:10]
        method += "_" + tag
        script = script.replace("class "+method.rsplit("_",1)[0], "class "+method)
        helper = "NikiImport_" + tag
        script = script.replace("AethryxImporter.Import", helper+".Import")
        local = local.replace("class AethryxImporter", "class "+helper)
    token = uuid.uuid4().hex[:12]
    folder = "Assets/AETHRYX/Production/NikiOriginal/v-" + token
    if rebirth:
        folder = f"Assets/AETHRYX/Production/NikiRebirth/{rebirth}-{token}"
    target = project / folder
    backup = project / "Library/AethryxReviews" / token
    bridge = project / "Assets/AETHRYX/Production/Editor" / (method + ".cs")
    if rebirth:
        bridge = target.parent / "Editor" / bridge.name
    for path in (target, backup, bridge):
        if not path.resolve().is_relative_to(project) or path.resolve() != path:
            raise ValueError("La ruta de producción contiene enlaces externos.")
    with inference_slot():
        require_closed(project)
        if rebirth:
            from aethryx_adaptive import sample_generation_resources
            _, ram, adapters, _ = sample_generation_resources(os.getpid())
            if ram is None or ram < 8 or not adapters or (adapters[0].get("vram_free_mib") or 0) < 9728:
                raise MemoryError("Niki requiere 8 GiB de RAM y 9,5 GiB de VRAM libres para iniciar Unity.")
        backup.mkdir(parents=True)
        for base in ("Packages", "ProjectSettings"):
            for item in (project / base).glob("*"):
                if item.is_file():
                    shutil.copy2(item, backup / item.name)
        fixture = backup / "review.glb"
        fixture.write_bytes(content)
        target.parent.mkdir(parents=True, exist_ok=True)
        bridge.parent.mkdir(parents=True, exist_ok=True)
        if rebirth:
            path = bridge.with_name(helper+".cs")
            if not path.exists():
                with path.open("x", encoding="utf8") as f:
                    f.write(local)
            elif path.read_text("utf8") != local:
                raise ValueError("Importador local modificado")
        if not bridge.exists():
            with bridge.open("x", encoding="utf-8") as f:
                f.write(script)
        elif bridge.read_text("utf-8") != script:
            raise ValueError("El editor de producción fue modificado.")
        log = backup / "Editor.log"
        require_closed(project)
        result = subprocess.run([str(editor), "-batchmode", "-quit", "-projectPath", str(project),
                                 "-executeMethod", method + ".Build", "-logFile", str(log)],
                                env={**os.environ, "AETHRYX_REVIEW_FOLDER": folder,
                                     "AETHRYX_UNITY_FIXTURE": str(fixture)}, timeout=1200)
        files = ("Review.prefab", "Review.unity", "Front.png", "Side.png", "Back.png", "Face.png")
        if (result.returncode or not all((target / file).is_file() for file in files)
                or "AETHRYX_REVIEW_OK" not in log.read_text("utf8", errors="replace")):
            raise RuntimeError(f"Unity no validó la revisión. Consulta {log}")
    if show:
        open_review(project, folder, method, editor)
    return project, target / "Review.prefab"
