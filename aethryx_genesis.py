"""Cliente optativo de Genesis v1. Solo se inicia con una instalación elegida por el operador."""
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic

from aethryx_workers import terminate_worker


@contextmanager
def inference_slot():
    """El mismo mutex de kiria_resources.slot, incluso en instalaciones separadas."""
    if os.name!="nt":
        yield
        return
    import ctypes
    from ctypes import wintypes
    kernel=ctypes.WinDLL("kernel32",use_last_error=True)
    kernel.CreateMutexW.argtypes=[ctypes.c_void_p,wintypes.BOOL,wintypes.LPCWSTR]
    kernel.CreateMutexW.restype=wintypes.HANDLE
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    ctypes.set_last_error(0)
    handle=kernel.CreateMutexW(None,False,r"Local\AETHRYX-KIRIA-Inference-v1")
    code=ctypes.get_last_error()
    if not handle:
        raise ctypes.WinError(code)
    try:
        if code==183:
            raise RuntimeError("Inferencia ocupada por KIRIA u otro worker de Studio")
        yield
    finally:
        kernel.CloseHandle(handle)


def configured():
    raw=os.getenv("AETHRYX_GENESIS_ROOT","")
    if not raw:
        return None
    root=Path(raw)
    if not root.is_absolute() or str(root).startswith("\\\\") or not (root/"genesis/service.py").is_file():
        raise ValueError("Revisa AETHRYX_GENESIS_ROOT. Selecciona una instalación local de confianza.")
    return root.resolve()


def call(request,cancel,timeout=360):
    root=configured()
    if not root:
        raise RuntimeError("Genesis desactivado. Configura AETHRYX_GENESIS_ROOT y reinicia Studio.")
    if cancel.is_set():
        raise InterruptedError("Cancelado")
    python=Path(os.getenv("AETHRYX_GENESIS_PYTHON",sys.executable))
    if not python.is_absolute() or not python.is_file() or str(python).startswith("\\\\"):
        raise ValueError("Configura el intérprete de KIRIA")
    payload=(json.dumps(dict(request,version=1))+"\n").encode()
    if len(payload)>65536:
        raise ValueError("Solicitud demasiado larga")
    env={k:v for k,v in os.environ.items() if k.upper() in {
        "PATH","SYSTEMROOT","WINDIR","LOCALAPPDATA","APPDATA","USERPROFILE","TEMP","TMP","CUDA_PATH",
        "KIRIA_TECH_ROOT","KIRIA_MANGA_ROOT","KIRIA_ASSETS","KIRIA_COMFY_ROOT","KIRIA_CREATIONS",
        "KIRIA_LLAMA_SERVER","KIRIA_GGUF_8B","KIRIA_SHA256_8B","AETHRYX_KIRIA_RUNTIME","PROGRAMFILES"}}
    env.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",KIRIA_VISION_TIMEOUT="240")
    bootstrap="import sys,runpy;sys.path.insert(0,sys.argv[1]);runpy.run_module('genesis.service',run_name='__main__')"
    with subprocess.Popen([str(python),"-I","-B","-X","utf8","-c",bootstrap,str(root)],
            cwd=root,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
            creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)) as child:
        deadline=monotonic()+timeout
        try:
            while True:
                if cancel.is_set():
                    raise InterruptedError("Solicitud cancelada")
                if monotonic()>=deadline:
                    raise TimeoutError("Tiempo de Genesis agotado")
                try:
                    raw,_=child.communicate(payload,timeout=.25)
                    break
                except subprocess.TimeoutExpired:
                    payload=None
        finally:
            if child.poll() is None:
                terminate_worker(child)
                child.communicate()
    if child.returncode or len(raw)>512*1024:
        raise RuntimeError("Revisa el runtime y las dependencias de KIRIA")
    data=json.loads(raw)
    if data.get("version")!=1 or data.get("ok") is not True:
        raise RuntimeError(data.get("error","Respuesta Genesis incompatible"))
    return data["result"]


def project_key(context):
    path=context.get("project_id")
    if not path or path=="unsaved-project":
        raise ValueError("Primero guarda el proyecto .aeth")
    return sha256(os.path.normcase(os.path.abspath(path)).encode()).hexdigest()


def notes_path(context):
    from aethryx_runtime import user_data_root
    return user_data_root()/"KIRIA"/"projects"/(project_key(context)+".sqlite")


def notes(context):
    from aethryx_kiria_memory import KiriaMemory
    path=notes_path(context)
    return KiriaMemory(path).developer_notes() if path.exists() else []


def evidence(context,geometry=False):
    """No entregar nombres de archivo, rutas, texturas, notas ni imágenes por defecto."""
    from aethryx_tools import execute_tool
    counts=context.get("component_job_counts") or {}
    summary={"reference_count":len(context.get("references") or []),
             "jobs":{k:v for k,v in counts.items() if type(v) is int and k in
                     ("queued","running","failed","complete","cancelled","pending","error")},
             "model_loaded":bool(context.get("model"))}
    diagnostics=execute_tool("analyze_project_diagnostics",{},context)
    if diagnostics.get("status")=="available":
        summary["missing_views"]=diagnostics["missing_full_views"]
    reference=execute_tool("get_reference_evidence",{},context)
    if reference.get("status")=="available":
        summary["reference_review"]=reference["views"]
    failure=execute_tool("get_last_worker_diagnostic",{},context)
    summary["worker"]={k:v for k,v in failure.items() if k in ("stage","code","finding","action","confirmed_root_cause")}
    if not geometry:
        return summary
    path=Path(context.get("model") or "")
    if not path.is_file() or path.suffix.lower()!=".glb":
        return dict(summary,geometry="Se requiere un GLB cargado")
    args={"model_path":str(path)}
    audit=execute_tool("audit_articulated_glb",args,context)
    summary["glb"]={k:audit[k] for k in ("status","valid_native_glb","research_only","triangles","joints",
        "skinned_nodes","materials","material_map_counts","images","uv_primitives","visemes",
        "pc_geometry_targets","external_import") if k in audit}
    summary["glb"]["morph_count"]=len(audit.get("morphs",[]))
    result=execute_tool("inspect_component_geometry",args,context)
    if result.get("status")=="available":
        pieces=result["components"]
        summary["mesh_nodes"]=len(pieces)
        for name in ("boundary_edges","nonmanifold_edges","degenerate_or_duplicate_faces"):
            summary[name]=sum(p[name] for p in pieces.values())
    else:
        summary["geometry"]="Diagnóstico topológico no disponible"
    adapter=Path(__file__).parent/"unity/com.nikix.aethryx/Editor/AethryxPoiyomi.cs"
    summary["poiyomi"]={"adapter_source":adapter.is_file(),"shader_compiled":"unverified",
        "maps_to_review":[k for k in ("base_color","normal","emission")
                          if not audit.get("material_map_counts",{}).get(k)],
        "unity_menu":"Tools/AETHRYX/Crear copia con materiales Poiyomi"}
    summary["limitations"]="Los nodos no confirman anatomía. Poiyomi, Humanoid y SDK requieren revisión en Unity."
    return summary


def fbx_header(path):
    with Path(path).open("rb") as file:
        magic=file.read(23)
    return dict(binary_header=magic==b"Kaydara FBX Binary  \x00\x1a\x00",
                validation="Solo cabecera binaria. Falta importar y validar el rig en Unity.")
