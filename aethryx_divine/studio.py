"""Genesis workspace integrated into the existing Tk editor and project lifecycle."""
import json
import os
from pathlib import Path
from queue import Queue, Empty
import subprocess
import threading
from time import monotonic
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from PIL import Image, ImageTk, ImageOps

from aethryx_runtime import install_root, is_frozen, user_data_root, worker_environment
from .pipeline import Request, Pipeline, LABELS

PANEL = "#1b1a2b"
MUTED = "#acaac8"
CYAN = "#85def6"


class Studio:
    def __init__(self, app):
        self.app = app
        self.orbit = None
        self.queued = False
        self.compare = False
        self.root = None
        self.paths = {}
        self.params = {k:tk.StringVar() for k in ("template","blender","project","editor","name")}
        self.params["name"].set("Avatar")
        self.multiview = tk.BooleanVar()
        self.base = (user_data_root() if is_frozen() else install_root()/"user_images")/"Genesis027"
        self.history = {}
        self.metrics = tk.StringVar(value="Aún no hay una entrega seleccionada")
        self.restart = tk.StringVar(value="Continuar")
        self.state = tk.StringVar(value="Listo para importar")

    def layout(self):
        panes=self.app.main_panes
        panes.sash_place(0,258,0)
        panes.sash_place(1,max(670,panes.winfo_width()-323),0)

    def console(self):
        a=self.app
        if a.console_frame.winfo_manager():
            a.console_frame.pack_forget()
        else:
            a.console_frame.pack(side="bottom",fill="x",padx=10,pady=5,before=a.main_panes)

    def mode(self):
        self.tabs.select(0 if self.app.oneclick_mode.get()=="Genesis 027" else 2)

    def toolbar(self, row):
        for label,fn in (("Comparar",self.toggle),("Rostro",lambda:self.frame(True)),
                         ("Frontal",lambda:self.frame(False)),("Órbita",self.switch)):
            ttk.Button(row,text=label,command=fn).pack(side="right",padx=2)

    def viewport(self, panel):
        self.hint=ttk.Label(panel,text="Arrastra para girar    ·    Rueda para acercar",
                            style="Muted.TLabel",anchor="center")
        self.hint.pack(fill="x",pady=(5,0))
        self.canvas=tk.Canvas(panel,background="#11101d",highlightthickness=0)
        self.canvas.bind("<Configure>",lambda _:self.refresh())
        self.canvas.bind("<Button-1>",self.press)
        self.canvas.bind("<B1-Motion>",self.rotate)
        self.canvas.bind("<MouseWheel>",self.zoom)
        self.picture=self.canvas.create_image(0,0,anchor="nw")

    def press(self,e):
        self.origin=(e.x,e.y)

    def rotate(self,e):
        if self.orbit:
            self.orbit.yaw+=(e.x-self.origin[0])*.44
            self.orbit.pitch=max(-83,min(83,self.orbit.pitch+(e.y-self.origin[1])*.38))
            self.press(e)
            self.refresh()

    def zoom(self,e):
        if self.orbit:
            self.orbit.zoom=max(.35,min(13,self.orbit.zoom*1.12**(e.delta/120)))
            self.refresh()

    def frame(self, portrait):
        if not self.orbit:
            self.app.set_camera("front")
            return
        self.orbit.focus=.902 if portrait else .5
        self.orbit.zoom=4 if portrait else 1
        self.orbit.yaw=self.orbit.pitch=0
        self.refresh()

    def toggle(self):
        if not self.orbit:
            self.switch()
        if self.orbit:
            self.compare=not self.compare
            self.refresh()

    def switch(self):
        if self.orbit:
            self.close_view()
        elif self.app.loaded_scene is not None:
            self.show_scene(self.app.loaded_scene)
        else:
            self.app.choose_model()

    def close_view(self):
        if self.orbit:
            self.orbit.clear()
            self.orbit=None
        self.canvas.pack_forget()
        self.app.model_canvas.get_tk_widget().pack(fill="both",expand=True,before=self.hint)
        self.hint.configure(text="Vista de edición    ·    Órbita para activar el sombreado")

    def show_scene(self,scene):
        try:
            from .viewport import Orbit
            self.orbit=self.orbit or Orbit()
            self.orbit.load(scene)
            self.app.model_canvas.get_tk_widget().pack_forget()
            self.canvas.pack(fill="both",expand=True,before=self.hint)
            self.hint.configure(text="Arrastra para girar    ·    Rueda para acercar    ·    Órbita para editar")
            self.refresh()
        except Exception as exc:
            self.close_view()
            self.app.append_log("Visor de edición activo. "+str(exc),level="WARNING")

    def refresh(self):
        if not self.queued:
            self.queued=True
            self.app.after_idle(self.draw)

    def draw(self):
        self.queued=False
        w,h=self.canvas.winfo_width(),self.canvas.winfo_height()
        if not self.orbit or min(w,h)<10:
            return
        try:
            width=w//2 if self.compare else w
            image=self.orbit.draw(width,h,self.app._hidden_component_nodes())
            if self.compare:
                ref=Path(self.app.image_path.get())
                if "Referencias" in self.paths:
                    folder=self.paths["Referencias"]
                    ref=folder/("face0.png" if self.orbit.focus>.8 and (folder/"face0.png").exists() else "front.png")
                with Image.open(ref) as source:
                    pair=ImageOps.pad(source.convert("RGB"),(width,h),color="#11101d")
                final=Image.new("RGB",(w,h),"#724f91")
                final.paste(pair,(0,0))
                final.paste(image,(width+1,0))
                image=final
            self.photo=ImageTk.PhotoImage(image)
            self.canvas.itemconfigure(self.picture,image=self.photo)
        except (OSError,ValueError) as exc:
            self.compare=False
            self.app.status.set(str(exc))

    def inspector(self, parent, profiles):
        a=self.app
        style=ttk.Style(a)
        style.configure("TNotebook",background=PANEL,borderwidth=0)
        style.configure("TNotebook.Tab",background="#2c2943",foreground=MUTED,padding=(9,7))
        style.map("TNotebook.Tab",background=[("selected","#583a86")],foreground=[("selected","white")])
        self.tabs=ttk.Notebook(parent)
        self.tabs.pack(fill="both",expand=True)
        main,mesh,legacy=[ttk.Frame(self.tabs,style="Panel.TFrame",padding=(8,10)) for _ in range(3)]
        for page,name in ((main,"Personaje"),(mesh,"Malla"),(legacy,"OneClick")):
            self.tabs.add(page,text=name)
        def label(text):
            ttk.Label(main,text=text,style="Muted.TLabel").pack(anchor="w",pady=(6,2))
        label("Nombre del personaje")
        ttk.Entry(main,textvariable=self.params["name"]).pack(fill="x")
        for field,title in (("template","Plantilla Renaissance 025B+"),("blender","Blender"),
                            ("editor","Unity Editor"),("project","Proyecto Unity")):
            label(title)
            row=ttk.Frame(main,style="Panel.TFrame")
            row.pack(fill="x")
            ttk.Button(row,text="…",width=2,command=lambda k=field:self.choose(k)).pack(side="right",padx=(4,0))
            entry=ttk.Entry(row,textvariable=self.params[field],width=20)
            entry.pack(fill="x",expand=True)
            self.params[field].trace_add("write",lambda *_args,e=entry:a.after_idle(lambda:e.xview_moveto(1)))
        ttk.Checkbutton(main,text="Añadir guía CharacterGen",variable=self.multiview).pack(anchor="w",pady=(10,4))
        ttk.Separator(main).pack(fill="x",pady=(5,7))
        ttk.Label(main,text="PROCESO",style="Section.TLabel").pack(anchor="w")
        ttk.Label(main,textvariable=self.state,style="Muted.TLabel",wraplength=265).pack(anchor="w",pady=(5,3))
        ttk.Combobox(main,state="readonly",textvariable=self.restart,
                     values=("Continuar",)+tuple("Repetir desde "+s for s in LABELS)).pack(fill="x")
        label("Historial local")
        self.listing=ttk.Combobox(main,state="readonly")
        self.listing.pack(fill="x")
        self.listing.bind("<<ComboboxSelected>>",lambda _:self.restore(self.listing.get()))
        ttk.Label(main,textvariable=self.metrics,foreground=CYAN,background=PANEL,
                  wraplength=265).pack(anchor="w",pady=8)
        self.buttons={}
        for pair in (("Blender","Unity"),("Comparación","Carpeta")):
            row=ttk.Frame(main,style="Panel.TFrame")
            row.pack(fill="x",pady=2)
            for i,key in enumerate(pair):
                row.columnconfigure(i,weight=1,uniform="tools")
                b=ttk.Button(row,text=key,command=lambda k=key:self.open(k),state="disabled")
                b.grid(row=0,column=i,padx=2,sticky="ew")
                self.buttons[key]=b
        self.stop=ttk.Button(main,text="Cancelar proceso",command=a.cancel_generation)
        ttk.Label(legacy,text="Perfil de salida",style="Muted.TLabel").pack(anchor="w",pady=5)
        ttk.Combobox(legacy,textvariable=a.oneclick_profile,values=tuple(profiles),
                     state="readonly").pack(fill="x")
        for attr,text,fn in (("oneclick_folder_button","Resultados",a._open_oneclick_result),
                             ("oneclick_save_button","Guardar avatar",a._save_oneclick_result),
                             ("oneclick_unity_button","Importar en Unity",a._open_oneclick_unity)):
            button=ttk.Button(legacy,text=text,command=fn,state="disabled")
            button.pack(fill="x",pady=4)
            setattr(a,attr,button)
        ttk.Button(legacy,text="Cola de trabajos",command=a.open_component_jobs).pack(fill="x",pady=4)
        ttk.Button(legacy,text="Exportar GLB",command=a.export_model).pack(fill="x",pady=4)
        ttk.Button(legacy,text="Carpeta de salida",command=a.open_output_folder).pack(fill="x",pady=4)
        return mesh

    def choose(self,key):
        if key=="project":
            path=filedialog.askdirectory(parent=self.app,title="Proyecto de Unity")
        else:
            ext="*.blend" if key=="template" else key+".exe"
            path=filedialog.askopenfilename(parent=self.app,filetypes=[("Seleccionar",ext)])
        if path:
            self.params[key].set(path)

    def index(self):
        files=sorted(self.base.glob("*/continuidad.json"),key=lambda f:f.stat().st_mtime,reverse=True)
        self.history={p.parent.name:p for p in files}
        self.listing.configure(values=list(self.history))

    def restore(self,name=None):
        a=self.app
        self.index()
        if not self.history or not a._workspace_available():
            return
        if name is None:
            if a.project_path or a.current_model_path:
                return
            name=next(iter(self.history))
        self.listing.set(name)
        path=self.history[name]
        try:
            data=json.loads(path.read_text("utf8"))
            config=Request(**data["request"])
            self.root=path.parent
            for k,v in self.params.items():
                v.set(getattr(config,k))
            self.multiview.set(config.use_character)
            a.steps.set(config.steps)
            a.seed.set(config.seed)
            a.guidance.set(config.guidance)
            a._set_oneclick_images(config.images)
            self.paths={k:self.root/row["dir"] for k,row in data["stages"].items()
                        if row.get("status")=="ok"}
            self.result(config.name)
        except (KeyError,TypeError,OSError,ValueError) as exc:
            a.append_log(str(exc),level="WARNING")

    def result(self,name):
        self.model=self.paths.get("Blender")
        self.engine=self.paths.get("Unity")
        self.buttons["Carpeta"].state(["!disabled"])
        for key,ready in (("Blender",self.model),("Unity",self.engine),
                          ("Comparación",(self.root/"Comparacion_027.html").exists())):
            self.buttons[key].state(["!disabled" if ready else "disabled"])
        self.state.set("Revisión disponible" if self.engine else "Trabajo recuperable")
        self.app.oneclick_progress.configure(maximum=6,value=max(
            (LABELS.index(k)+1 for k in self.paths if k in LABELS),default=0))
        if self.model:
            info=json.loads((self.model/"audit.json").read_text())
            self.metrics.set(f"{info['bones']} huesos  ·  {info['meshes']} mallas  ·  {info['triangles']:,} triángulos")
            self.saved_name=name
            self.app.load_model(str(self.model/(name+"_Final_027.glb")))
        else:
            self.metrics.set("Pulsa Generar para continuar")

    def open(self,key):
        try:
            if key=="Blender":
                subprocess.Popen([self.params["blender"].get(),str(self.model/(self.saved_name+"_Master_027.blend"))])
            elif key=="Unity":
                scene=Path((self.engine/"assets.txt").read_text("utf8"))/(self.saved_name+"_Review_027.unity")
                subprocess.Popen([self.params["editor"].get(),"-projectPath",self.params["project"].get(),
                                  "-openfile",str(scene)])
            else:
                os.startfile(self.root if key=="Carpeta" else self.root/"Comparacion_027.html")
        except OSError as exc:
            messagebox.showerror("Abrir",str(exc),parent=self.app)

    def generate(self):
        a=self.app
        images=list(a.oneclick_images)
        if not images or images[0]!=a.image_path.get():
            images=[a.image_path.get()]
        if not images[0] or not Path(images[0]).is_file():
            a._choose_oneclick_images()
            images=list(a.oneclick_images)
            if not images:
                return
        for field in ("template","blender","editor","project"):
            if not self.params[field].get():
                self.choose(field)
                if not self.params[field].get():
                    return
        try:
            req=Request(**{k:v.get().strip() for k,v in self.params.items()},images=images,
                        steps=a.steps.get(),seed=a.seed.get(),guidance=a.guidance.get(),
                        use_character=self.multiview.get())
            python=a._resolve_worker_python()
            if not python:
                raise ValueError("Falta el entorno Python para la generación.")
            if (not req.name.isascii() or not req.name.replace("_","").isalnum()
                    or not req.name[0].isalpha() or len(req.name)>40):
                raise ValueError("Nombre de personaje inválido")
            folder=self.base/(req.name+"027")
            restart=6 if self.restart.get()=="Continuar" else LABELS.index(self.restart.get()[14:])
            cancel=threading.Event()
            events=Queue()
            job=Pipeline(folder,req,cancel,lambda i,label:events.put((i,label)),python=python,
                         policy=a.resource_policy,env=worker_environment(policy=a.resource_policy))
        except (OSError,ValueError,tk.TclError) as exc:
            messagebox.showerror("Genesis",str(exc),parent=a)
            return
        self.root=folder
        self.tabs.select(0)
        a.cancel_event=cancel
        a.generation_active=True
        self.stop.pack(fill="x",pady=4,before=self.listing)
        a.oneclick_button.state(["disabled"])
        a.generate_button.state(["disabled"])
        a.cancel_button.state(["!disabled"])
        a.oneclick_progress.configure(maximum=6,value=0)
        started=monotonic()
        self.state.set("Iniciando")
        self.restart.set("Continuar")
        def worker():
            try:
                events.put(("success",job.run(restart)))
            except Exception as exc:
                events.put(("failure",str(exc)))
        def poll():
            while True:
                try:
                    index,value=events.get_nowait()
                except Empty:
                    elapsed=int(monotonic()-started)
                    a.status.set(f"{self.state.get()}   ·   {elapsed//60:02}:{elapsed%60:02}")
                    if elapsed//10!=getattr(self,"tick",-1):
                        self.tick=elapsed//10
                        a._refresh_system_status()
                    a.after(200,poll)
                    return
                if isinstance(index,int):
                    a.oneclick_progress.configure(value=index)
                    self.state.set(value)
                    a.append_log(value)
                    continue
                a.cancel_event=None
                a.generation_active=False
                a.oneclick_button.state(["!disabled"])
                a.generate_button.state(["!disabled"])
                a.cancel_button.state(["disabled"])
                self.stop.pack_forget()
                self.index()
                if folder.name in self.history:
                    self.listing.set(folder.name)
                self.paths=job.paths
                self.result(req.name)
                if index=="failure":
                    self.state.set("Pausado · reanuda con Generar")
                    a.append_log(value,level="ERROR")
                    if not cancel.is_set():
                        messagebox.showerror("Genesis",value,parent=a)
                return
        threading.Thread(target=worker,daemon=True).start()
        a.after(100,poll)
