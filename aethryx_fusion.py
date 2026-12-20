"""Store reviewed global and regional geometry choices independently of model files."""
from pathlib import Path
import json

from aethryx_nightfall import fingerprint


REGIONS = ("Global", "Cabeza", "Cuerpo", "Cabello", "Manos", "Pies", "Accesorios")


def selection_plan(candidates, choices, reference, kind):
    if kind not in ("observada", "sintetizada", "ilustración original"):
        raise ValueError("Indica el origen de la referencia.")
    if not candidates or set(choices)-set(REGIONS):
        raise ValueError("Revisión de candidatos o regiones inválida.")
    inventory = {}
    for label, path in candidates.items():
        path=Path(path)
        if path.suffix.lower()!='.glb' or not path.is_file():
            raise ValueError(f"Falta la malla de {label}.")
        inventory[label]={'path':str(path.resolve()),'sha256':fingerprint(path)}
    regions={}
    for region,(label,reason) in choices.items():
        if label not in inventory or not reason.strip():
            raise ValueError(f"Selecciona candidato y justifica la decisión para {region}.")
        regions[region]={'candidate':label,'reason':reason.strip()}
    if not regions:
        raise ValueError("Revisa al menos una región o el candidato global.")
    return {'version':1,'reference':{'sha256':fingerprint(reference),'kind':kind},
            'candidates':inventory,'geometry':'inferida','decisions':regions,
            'pending':[r for r in REGIONS if r not in regions]}


def open_selection(studio):
    import tkinter as tk
    from tkinter import filedialog,messagebox,ttk
    paths=filedialog.askopenfilenames(parent=studio,title="Candidatos para comparar",filetypes=[("GLB","*.glb")])
    if not paths:
        return
    if len(paths)<2:
        messagebox.showerror("Selección regional","Elige al menos dos candidatos.",parent=studio)
        return
    reference=filedialog.askopenfilename(parent=studio,title="Referencia común",filetypes=[("Imagen","*.png *.jpg *.jpeg")])
    if not reference:
        return
    candidates={f"{i+1}. {Path(path).stem}":path for i,path in enumerate(paths)}
    window=tk.Toplevel(studio)
    window.title("Revisión de geometría por región")
    kind=tk.StringVar(window,value="ilustración original")
    ttk.Label(window,text="Origen de la referencia").grid(row=0,column=0)
    ttk.Combobox(window,textvariable=kind,values=("observada","sintetizada","ilustración original"),
                 state="readonly").grid(row=0,column=1)
    ttk.Label(window,text="Motivo visual o funcional").grid(row=0,column=2)
    fields={}
    for i,region in enumerate(REGIONS,1):
        label=tk.StringVar(window)
        reason=tk.StringVar(window)
        fields[region]=(label,reason)
        ttk.Label(window,text=region).grid(row=i,column=0,sticky="w")
        ttk.Combobox(window,textvariable=label,values=["",*candidates],state="readonly").grid(row=i,column=1)
        ttk.Entry(window,textvariable=reason,width=48).grid(row=i,column=2)
        def preview(value=label):
            if value.get() in candidates and studio._workspace_available():
                studio.load_model(candidates[value.get()])
        ttk.Button(window,text="Ver malla",command=preview).grid(row=i,column=3)
    def save():
        try:
            plan=selection_plan(candidates,{r:(v.get(),s.get()) for r,(v,s) in fields.items() if v.get()},
                                reference,kind.get())
            dest=filedialog.asksaveasfilename(parent=window,title="Guardar revisión nueva",defaultextension=".json")
            if dest:
                with open(dest,'x',encoding='utf8') as stream:
                    json.dump(plan,stream,ensure_ascii=False,indent=2)
                window.destroy()
        except (ValueError,OSError) as exc:
            messagebox.showerror("Revisión regional",str(exc),parent=window)
    ttk.Button(window,text="Guardar selección",command=save).grid(row=len(REGIONS)+1,column=2)
