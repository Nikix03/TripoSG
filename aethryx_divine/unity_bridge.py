"""Isolated Unity batch imports. Keep existing project assets and historical scenes intact."""
from pathlib import Path
import hashlib
import os
import re
import shutil
import subprocess
import uuid

TOOLS = Path(__file__).with_name("unity")


def install_tools(root):
    files = sorted(p for p in TOOLS.rglob("*") if p.suffix in (".cs",".shader"))
    version = hashlib.sha256(b"".join(p.read_bytes() for p in files)).hexdigest()[:12]
    namespace = "AethryxGenesis_"+version
    for source in files:
        target = root / ("Integration_"+version) / source.relative_to(TOOLS)
        data = source.read_text("utf8").replace("AethryxGenesis",namespace)
        data = data.replace("AETHRYX/Genesis027","AETHRYX/Genesis027_"+version)
        if target.exists():
            if target.read_text("utf8") != data:
                raise ValueError("Se modificó la integración local. Se conserva el archivo.")
            continue
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open("x",encoding="utf8") as f:
            f.write(data)
    return namespace


def unity(project, editor, name, model, out, execute=None):
    project, editor, model, out = map(lambda p: Path(p).resolve(), (project,editor,model,out))
    if not re.fullmatch("[A-Za-z][A-Za-z0-9_]{0,39}",name):
        raise ValueError("Nombre inválido")
    if not (project/"ProjectSettings/ProjectVersion.txt").is_file() or not (project/"Assets").is_dir():
        raise ValueError("Elige un proyecto de Unity existente.")
    if not editor.is_file() or editor.name.lower()!="unity.exe":
        raise ValueError("Selecciona Unity.exe del Editor compatible.")
    lock = project/"Temp/UnityLockfile"
    if lock.exists():
        try:
            with lock.open("r+b"):
                pass  # Unity can reclaim an unlocked file after an interrupted session.
        except OSError as exc:
            raise ValueError("Cierra este proyecto en Unity y reanuda la etapa.") from exc
    root = project/"Assets/AETHRYX/Genesis027"
    out.mkdir(parents=True,exist_ok=True)
    namespace = install_tools(root)
    asset = root / (name+"_"+uuid.uuid4().hex[:10])
    asset.mkdir()
    shutil.copy2(model/(name+"_Final_027.fbx"),asset)
    dest = asset/"Textures"
    dest.mkdir()
    for path in (model/"Textures").glob("*.png"):
        shutil.copy2(path,dest)
    (out/"assets.txt").write_text(str(asset),encoding="utf8")
    env = dict(os.environ, DG_ASSETS=asset.relative_to(project).as_posix(), DG_NAME=name,
               DG_OUTPUT=str(out))
    for method in ("Build","Play"):
        log = out / (method+".log")
        args = [str(editor),"-batchmode","-projectPath",str(project),"-logFile",str(log),
                "-executeMethod",namespace+".GenesisImport."+method]
        if method=="Build":
            args.append("-quit")
        if execute is None:
            subprocess.run(args,env=env,check=True,timeout=600)
        else:
            execute(args,env,log)
        proof = out/("Unity.txt" if method=="Build" else "Play.txt")
        if not proof.is_file():
            raise RuntimeError("Falta validación de Unity. Consulta "+str(log))
    return asset
