"""Restartable local build for Studio. A changed stage always writes to a fresh directory."""
from dataclasses import dataclass, asdict
from html import escape
import json
import os
from pathlib import Path
import re
import subprocess
import struct
import sys
import time
from uuid import uuid4

from .finish import measure, texture_maps
from .references import digest, prepare, multiview
from .unity_bridge import unity

HERE = Path(__file__).resolve().parent
LABELS = ("Referencias", "TripoSG", "CharacterGen", "Blender", "Unity", "Comparación")


def check_glb(path):
    with path.open("rb") as f:
        magic, version, size, length, kind = struct.unpack("<4sIII4s",f.read(20))
        if (magic,version,kind) != (b"glTF",2,b"JSON") or size!=path.stat().st_size or length>size-20:
            raise ValueError("Cabecera GLB inválida")
        model=json.loads(f.read(length))
    if not model.get("skins") or not model.get("images"):
        raise ValueError("El intercambio perdió texturas o esqueleto.")
    if any(any(item.get("weights",[])) for field in ("meshes","nodes") for item in model.get(field,[])):
        raise ValueError("El GLB no está en expresión neutra.")


@dataclass
class Request:
    name: str
    images: list
    template: str
    blender: str
    project: str
    editor: str
    steps: int = 50
    seed: int = 42
    guidance: float = 7.
    use_character: bool = False


def write(path, value):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding="utf8")
    temp.replace(path)


def verified(directory, entry, key):
    if entry.get("status")!="ok" or entry.get("key") != key or not entry.get("outputs"):
        return False
    try:
        for name, expected in entry["outputs"].items():
            f = directory / name
            if not f.is_file() or digest(f)!=expected:
                return False
        return True
    except OSError:
        return False


def compare(root, views, model, engine, name):
    proof = (engine/"Unity.txt").read_text("utf-8-sig")
    stats = json.loads((model/"audit.json").read_text())
    def image(path, title):
        rel = escape(path.relative_to(root).as_posix())
        return f'<figure><img loading="lazy" src="{rel}" alt="{title}"><figcaption>{title}</figcaption></figure>'
    pairs = []
    for role,label,unity_label in [("front","Front","Front"),("face0","Face","Face"),
                                   ("side","Side","Side"),("back","Back","Back"),
                                   ("turn45","ThreeQuarter",None),("face0","Blink","Blink"),
                                   ("face0","Smile","Wave"),("face0","Speech","Speech")]:
        ref = views/(role+".png")
        row = image(ref,"Referencia · "+role) if ref.is_file() else ""
        row += image(model/(label+".png"),"Blender · "+label)
        if unity_label:
            row += image(engine/("Unity_"+unity_label+".png"),"Unity · "+unity_label)
        pairs.append("<section>"+row+"</section>")
    motion = "".join(image(engine/("Unity_"+key+".png"),title) for key,title in
                     [("Walk","Caminata"),("Knees","Flexión"),("Play","Dedos y mirada"),("Locks","Cabello")])
    screens = "".join(image(p,p.stem) for p in sorted((root/"Capturas").glob("*.png")))
    html = f"""<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{name} · AETHRYX 027</title>
<style>body{{background:#110e1d;color:#efebff;font:16px system-ui;margin:4vw}}
header{{color:#7de4ff;letter-spacing:.18em}} h1{{font-size:3rem;margin:.2em 0}}
section{{display:flex;gap:1vw;flex-wrap:wrap;margin:2rem 0}}figure{{margin:0;flex:1;min-width:220px}}
img{{background:#211831;width:100%;height:64vh;object-fit:contain;border-radius:16px}}
figcaption{{padding:10px;color:#ff96ce}}button{{color:white;border:0;background:#7043c4;padding:1em;cursor:pointer}}
.hide figure:first-child:has(img[alt^=Referencia]){{display:none}}</style>
<header>AETHRYX STUDIO / GENESIS 027</header><h1>{name}</h1>
<p>{stats['bones']} huesos · {stats['triangles']:,} triángulos · {escape(proof)}</p>
<p>Plantilla adaptada. Las poses y el encuadre pueden diferir. Revisión artística y de rendimiento pendiente.</p>
<button onclick="document.body.classList.toggle('hide')">Mostrar u ocultar referencias</button>
{''.join(pairs)}<h2>Unity · Play</h2><section>{motion}</section>
<div class="captures">{screens}</div></html>"""
    target = root/"Comparacion_027.html"
    target.write_text(html,encoding="utf8")
    return target


class Pipeline:
    def __init__(self, root, request, cancelled, progress, *, python=sys.executable, policy=None, env=None):
        self.root = Path(root).resolve()
        self.request = request
        self.cancelled = cancelled
        self.progress = progress
        self.python = python
        self.policy = policy
        self.env = env or {}
        self.file = self.root/"continuidad.json"
        self.state = json.loads(self.file.read_text("utf8")) if self.file.exists() else {"history":[],"stages":{}}
        self.paths = {}

    def check(self):
        if self.cancelled.is_set():
            raise InterruptedError("Generación cancelada. Se conservan las etapas terminadas.")

    def execute(self, args, env, log):
        self.check()
        # Unity writes its own -logFile.
        with (log.parent/(log.stem+"-stdout.log") if "-logFile" in args else log).open("wb") as stream:
            with subprocess.Popen(args, cwd=HERE.parent, env=env, stdout=stream, stderr=subprocess.STDOUT,
                                  creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)) as worker:
                start = time.monotonic()
                while worker.poll() is None:
                    if self.cancelled.wait(.3) or time.monotonic()-start > 3600:
                        worker.terminate()
                        self.check()
                        raise TimeoutError("Tiempo agotado en "+log.name)
                if worker.returncode:
                    raise RuntimeError(f"Falló {Path(args[0]).name} ({worker.returncode}). Consulta {log}")

    def stage(self, i, inputs, action):
        self.check()
        label = LABELS[i]
        stages = self.state["stages"]
        key = json.loads(json.dumps(inputs))
        cached = stages.get(label,{})
        folder = self.root / cached.get("dir","")
        if (i < self.restart and folder.parent==self.root and verified(folder,cached,key)):
            self.paths[label] = folder
            self.progress(i,label+" · verificado")
            return
        self.restart = i
        for downstream in LABELS[i+1:]:
            stages.pop(downstream,None)
        self.progress(i,label)
        folder = self.root / f"{i+1}-{label}-{uuid4().hex[:6]}"
        folder.mkdir()
        entry = dict(dir=folder.name,key=key,status="running")
        stages[label] = entry
        self.state["history"].append(dict(stage=label,dir=folder.name,started=time.time()))
        write(self.file,self.state)
        start=time.monotonic()
        try:
            outputs=action(folder)
            self.check()
            if not outputs or any(not f.is_file() or not f.stat().st_size for f in outputs):
                raise ValueError("Salida incompleta en "+label)
            entry.update(status="ok",outputs={
                str(f.relative_to(folder) if f.is_relative_to(folder) else f.resolve()): digest(f)
                for f in outputs})
            self.paths[label]=folder
        except Exception as exc:
            entry.update(status="failed",error=str(exc))
            raise
        finally:
            entry["seconds"]=round(time.monotonic()-start,3)
            write(self.file,self.state)

    def run(self, restart=len(LABELS), until=5):
        r = self.request
        if not re.fullmatch("[A-Za-z][A-Za-z0-9_]{0,39}",r.name):
            raise ValueError("Usa un nombre que empiece con letra y solo letras ASCII, números y guion bajo.")
        self.restart=restart
        self.root.mkdir(parents=True,exist_ok=True)
        self.state["request"]=asdict(r)
        write(self.file,self.state)
        calibration=Path(r.template).parent/"MultiView_Analysis.json"
        def references(folder):
            prepare(r.images,r.template,folder)
            return list(folder.glob("*.png"))+[folder/"views.json"]
        self.stage(0,[[digest(p) for p in r.images],digest(calibration) if calibration.exists() else None,
                      digest(HERE/"references.py")],references)
        views=self.paths[LABELS[0]]
        if until==0:
            return self.paths

        def reconstruct(folder):
            args=[str(self.python),str(HERE.parent/"scripts/inference_triposg.py"),
                  "--image-input",str(views/"front_mask.png"),"--output-path",str(folder/"guide.glb"),
                  "--resolution","256","--num-inference-steps",str(r.steps),"--seed",str(r.seed),
                  "--guidance-scale",str(r.guidance),"--load-target-dtype","--skip-background-removal"]
            self.execute(args,{**os.environ,**self.env,"HF_HUB_OFFLINE":"1"},folder/"TripoSG.log")
            return [folder/"guide.glb"]
        self.stage(1,[r.steps,r.seed,r.guidance,digest(views/"front_mask.png")],reconstruct)
        guide=self.paths["TripoSG"]/"guide.glb"
        if until==1:
            return self.paths
        aux=None
        if r.use_character:
            def character(folder):
                path=multiview(views,folder,self.cancelled,lambda _,text:self.progress(2,text),self.policy)
                return [Path(path),folder/"mesh/resources.json"]
            self.stage(2,[views.name],character)
            aux=self.paths["CharacterGen"]/"mesh/review-native.glb"
            if not aux.exists():
                aux=aux.with_name("output.glb")
        else:
            self.state["stages"].pop("CharacterGen",None)
            self.progress(2,"CharacterGen · omitido")
        if until==2:
            return self.paths

        def generate(folder):
            profile=measure(guide,views)
            if aux:
                second=measure(aux,views)
                profile["charactergen"]=second
                profile["depth"]=(profile["depth"]+second["depth"])*.5
            write(folder/"profile.json",profile)
            texture_maps(views,folder/"Textures")
            self.execute([r.blender,"--background","--factory-startup","--disable-autoexec",r.template,
                          "--python-exit-code","1","--python",str(HERE/"blender.py"),"--",str(folder),r.name],
                         os.environ.copy(),folder/"Blender.log")
            check_glb(folder/(r.name+"_Final_027.glb"))
            return [folder/(r.name+suffix) for suffix in ("_Master_027.blend","_Final_027.glb","_Final_027.fbx")]+[
                folder/"audit.json",folder/"profile.json",*folder.glob("Textures/*.png"),
                *(folder/(label+".png") for label in ("Front","Face","Side","Back","ThreeQuarter","Speech","Smile","Blink"))]
        self.stage(3,[digest(r.template),digest(guide),digest(aux) if aux else None,r.name,r.blender,
                      *[digest(HERE/f) for f in ("rig.py","blender.py","finish.py")]],generate)
        model=self.paths["Blender"]
        if until==3:
            return self.paths
        def integrate(folder):
            asset=unity(r.project,r.editor,r.name,model,folder,self.execute)
            return [asset/(r.name+"_027.prefab"),asset/(r.name+"_Review_027.unity"),
                    folder/"Unity.txt",folder/"Play.txt",folder/"assets.txt",*folder.glob("Unity_*.png")]
        self.stage(4,[r.project,r.editor,model.name,*[digest(f) for f in sorted((HERE/"unity").rglob("*")) if f.is_file()]],integrate)
        engine=self.paths["Unity"]
        if until==4:
            return self.paths
        shots=[(p.name,digest(p)) for p in sorted((self.root/"Capturas").glob("*.png"))]
        self.stage(5,[views.name,model.name,engine.name,shots],lambda folder:[compare(self.root,views,model,engine,r.name)])
        self.progress(6,"Revisión disponible")
        return self.paths
