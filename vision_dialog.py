"""Private reference jobs. Only the Tk thread touches widgets."""
import json
from pathlib import Path
from queue import Queue
from threading import Event, Thread
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from uuid import uuid4

from PIL import Image, ImageTk
from aethryx_vision import analyze, parser_for


def open_sections(parent):
    profile = filedialog.askopenfilename(parent=parent,title="Secciones revisadas y vistas PNG recortadas",
                                         filetypes=[("Perfil Adaptive Anatomy","*.json")])
    if not profile:
        return
    folder = filedialog.askdirectory(parent=parent,title="Guardar volumen anatómico sin cabeza ni materiales")
    if not folder:
        return
    window = tk.Toplevel(parent)
    window.title("Adaptive Anatomy")
    status = ttk.Label(window,text="Ajustando las secciones de las siluetas…",wraplength=520)
    status.pack(padx=20,pady=12)
    cancel = Event()
    events = Queue()
    button = ttk.Button(window,text="Cancelar",command=cancel.set)
    button.pack(pady=8)
    window.protocol("WM_DELETE_WINDOW",lambda:(cancel.set(),window.destroy()))

    def run():
        try:
            from aethryx_sections import reconstruct
            dest = Path(folder)/("Anatomy-"+uuid4().hex[:10])
            path = reconstruct(profile,dest,cancel.is_set)
            events.put(str(path) if path else "Cancelado")
        except Exception as exc:
            events.put(f"No se pudo ajustar el perfil. {exc}")

    def poll():
        if events.empty():
            window.after(150,poll)
            return
        status.configure(text=events.get())
        button.configure(text="Cerrar",command=window.destroy)

    Thread(target=run,daemon=True).start()
    poll()


def open_vision(parent):
    paths = filedialog.askopenfilenames(parent=parent,title="Una a cuatro referencias",
                                       filetypes=[("Imágenes","*.png *.jpg *.jpeg *.webp *.bmp")])
    if not paths:
        return
    if len(paths)>4:
        return messagebox.showerror("Reference Vision","Selecciona hasta cuatro imágenes.",parent=parent)
    base = filedialog.askdirectory(parent=parent,title="Guardar análisis local en…")
    if not base:
        return
    root = Path(base)/("Vision-"+uuid4().hex[:10])
    window = tk.Toplevel(parent)
    window.title("Reference Vision")
    cancel = Event()
    events = Queue()
    status = ttk.Label(window,text="Preparando siluetas…")
    status.pack()
    ttk.Label(window,text=str(root)).pack()
    preview = ttk.Label(window)
    preview.pack()
    details = tk.Text(window,height=9,width=86,wrap="word")
    details.pack()
    bar = ttk.Frame(window)
    bar.pack()
    button = ttk.Button(bar,text="Cancelar",command=cancel.set)
    button.pack(side="left")
    selected = {}
    window.protocol("WM_DELETE_WINDOW",lambda:(cancel.set(),window.destroy()))
    parser = parser_for(cancel)
    if parser and not messagebox.askyesno("Reference Vision","¿Usar See-through local con CUDA? "
                                          "Elige No para obtener solo siluetas.",parent=window):
        parser = None

    def worker():
        try:
            result = analyze(paths,root,semantic=parser,cancelled=cancel.is_set,
                             progress=lambda i,n:events.put(("progress",f"Analizando {i} de {n}")))
            events.put(("done",result))
        except Exception as exc:
            events.put(("error",str(exc)))

    def show(index,record):
        selected.update(index=index,record=record)
        with Image.open(root/str(index)/"overlay.png") as image:
            image.thumbnail((720,430))
            preview.photo = ImageTk.PhotoImage(image,master=window)
            preview.configure(image=preview.photo)
        details.configure(state="normal")
        details.delete("1.0","end")
        details.insert("end",json.dumps(record,ensure_ascii=False,indent=2))
        details.configure(state="disabled")
        status.configure(text=record["warning"] or ("Máscaras semánticas" if record["semantic"] else "Solo silueta o paneles"))

    def generate():
        number = simpledialog.askinteger("Estudio Genesis","Número del panel frontal de cuerpo completo",
                                         minvalue=1,maxvalue=len(selected["record"]["panels"]),parent=window)
        if number is None:
            return
        source = root/str(selected["index"])
        wardrobe = None
        if len(paths)>1 and messagebox.askyesno("Estudio Genesis","¿Tomar ropa y largo de pelo de otra imagen de un solo personaje?",parent=window):
            choice = simpledialog.askinteger("Estudio Genesis","Número de la imagen en el orden de los botones",
                                             minvalue=1,maxvalue=len(paths),parent=window)
            if choice is None:
                return
            wardrobe = root/str(choice)
        dest = root/("Genesis-"+uuid4().hex[:8])
        status.configure(text="Generando estudio articulado con cuerpo anime neutro…")
        generate_button.configure(state="disabled")
        button.configure(text="Cancelar",command=cancel.set)

        def run():
            try:
                from vision_candidate import build
                path = build(source,number,dest,cancelled=cancel.is_set,wardrobe=wardrobe)
                events.put(("study",str(path) if path else "Estudio cancelado"))
            except Exception as exc:
                events.put(("study",str(exc)))
        Thread(target=run,daemon=True).start()
        poll()

    generate_button = ttk.Button(bar,text="Procedural Preview · GLB",command=generate,state="disabled")
    generate_button.pack(side="left")

    def poll():
        while not events.empty():
            kind,value = events.get()
            if kind=="progress":
                status.configure(text=value)
                continue
            button.configure(text="Cerrar",command=window.destroy)
            if kind=="study":
                cancel.clear()
                generate_button.configure(state="normal")
                status.configure(text=value)
                return
            if kind=="error" or not value:
                status.configure(text=value or "Cancelado. Se conservaron los paneles procesados.")
                return
            for i,record in enumerate(value["images"],1):
                ttk.Button(bar,text=record["source"],command=lambda i=i,r=record:show(i,r)).pack(side="left")
            show(1,value["images"][0])
            if any(r["semantic"] for r in value["images"]):
                generate_button.configure(state="normal")
            return
        window.after(120,poll)

    Thread(target=worker,daemon=True).start()
    poll()
