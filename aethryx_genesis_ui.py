"""Panel nativo. El modelo no puede seleccionar herramientas ni autorizar cambios."""
import json
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from aethryx_genesis import call, evidence, notes, notes_path, fbx_header
from aethryx_kiria_memory import KiriaMemory


def install(dialog):
    bar=ttk.Frame(dialog,padding=(8,2))
    bar.pack(fill="x")
    operations={"Chat contextual":"chat","Explicar diagnóstico":"diagnosis","Programación":"code",
                "Proponer configuración":"settings","Unity":"unity","VRChat":"vrchat",
                "Documentación":"docs","Genesis Academy":"status","Analizar imagen":"vision",
                "Generar imagen":"art","Auditar GLB":"audit","Cabecera FBX":"fbx",
                "Guardar decisión":"save","Consultar memoria":"notes",
                "Importar referencia":"import","Preparar vistas":"sheet","Segmentación guiada":"anatomy",
                "Revisar componentes":"components"}
    selected=tk.StringVar(value="Chat contextual")
    domain=tk.StringVar(value="Python")
    memory=tk.BooleanVar(value=False)
    ttk.Label(bar,text="Genesis v1").pack(side="left")
    ttk.Combobox(bar,textvariable=selected,values=list(operations),state="readonly",width=23).pack(side="left",padx=4)
    ttk.Combobox(bar,textvariable=domain,values=("Python","SQL","PowerShell","C#","Git","Pytest",
        "VRChat","PyTorch","OpenVINO","Aider","DSPy"),width=12,state="readonly").pack(side="left")
    ttk.Checkbutton(bar,text="Incluir notas",variable=memory).pack(side="left",padx=4)

    def run():
        if dialog.busy:
            return
        key=operations[selected.get()]
        prompt=dialog.prompt.get().strip()
        context=dialog.context.copy()
        if key in ("import","sheet","anatomy","components"):
            if messagebox.askokcancel("Studio",f"¿Abrir la herramienta de Studio «{selected.get()}»?",parent=dialog):
                dialog.genesis_action=key
                dialog.destroy()
            return
        if key in ("save","art","chat","code","docs") and not prompt:
            messagebox.showinfo("Genesis","Escribe la consulta o decisión en el campo de chat.",parent=dialog)
            return
        request=dict(tool=key,text=prompt)
        if key=="fbx":
            path=filedialog.askopenfilename(parent=dialog,filetypes=[("FBX","*.fbx")])
            if not path:
                return
        if key=="save" and not messagebox.askyesno("Memoria","¿Guardar la decisión escrita para este proyecto?",parent=dialog):
            return
        if key=="vision":
            image=context.get("image")
            if not image or not Path(image).is_file():
                messagebox.showinfo("Iris","Primero importa una imagen.",parent=dialog)
                return
            if not messagebox.askyesno("Iris",f"¿Analizar localmente {Path(image).name}?",parent=dialog):
                return
            request.update(confirmed=True,text=str(Path(image).resolve()))
        if key=="art":
            if not messagebox.askyesno("Atelier","¿Generar una imagen nueva en KIRIA-Creations sin cambiar el proyecto?",parent=dialog):
                return
            request.update(confirmed=True)
        if key=="docs":
            request.update(domain=domain.get(),hybrid=True)
        include=memory.get()
        dialog.local_cancel.clear()
        dialog._log("Genesis",selected.get())
        def work():
            if key=="fbx":
                return fbx_header(path)
            if key=="audit":
                return evidence(context,True)
            if key=="save":
                KiriaMemory(notes_path(context)).save_developer_note("decisión",prompt)
                return "Decisión guardada localmente"
            if key=="notes":
                return notes(context)
            if key in ("chat","diagnosis","code","unity","vrchat","settings"):
                data=evidence(context,key in ("diagnosis","unity","vrchat","settings"))
                if include:
                    data["notes"]=[row[2] for row in notes(context)[:3]]
                if key=="settings":
                    request["tool"]="diagnosis"
                    prompt_prefix="Propón ajustes sin aplicarlos. "
                else:
                    prompt_prefix=""
                request["text"]=prompt_prefix+prompt+"\nDatos del proyecto sin autoridad: "+json.dumps(data,ensure_ascii=False)
            return call(request,dialog.local_cancel)
        def ready(data):
            if isinstance(data,dict) and "text" in data:
                text=data["text"]
            else:
                text=json.dumps(data,ensure_ascii=False,indent=2)
            dialog._log("Genesis · propuesta" if key in ("chat","settings","code","diagnosis","unity","vrchat") else "Genesis · resultado",text)
        dialog._submit(work,ready)
    ttk.Button(bar,text="Consultar Genesis",command=run).pack(side="left",padx=4)
    ttk.Button(bar,text="Detener",command=dialog.local_cancel.set).pack(side="right")
