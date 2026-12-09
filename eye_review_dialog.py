"""Preview an auxiliary eye pair from reviewed placements in Studio."""

import json
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from uuid import uuid4

from aethryx_modular import write_new_glb
from scripts.build_eye_review import build_eye_review, pose_auxiliary_eyes
from studio_project import generation_recovery_directory


def open_eye_review(studio):
    if not studio._workspace_available():
        return
    path = filedialog.askopenfilename(parent=studio, title="Centros, radios e iris revisados",
                                      filetypes=[("Colocación ocular JSON", "*.json")])
    if not path:
        return
    try:
        scene = build_eye_review(json.loads(Path(path).read_text(encoding="utf-8")))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        messagebox.showerror("Ojos auxiliares", str(exc), parent=studio)
        return
    dialog = tk.Toplevel(studio)
    dialog.title("Mirada · geometría auxiliar")
    dialog.transient(studio)
    values = []
    for label, lower, upper in (("Horizontal", -30, 30), ("Vertical", -25, 25), ("Convergencia", 0, 12)):
        row = ttk.Frame(dialog, padding=5)
        row.pack(fill="x")
        ttk.Label(row, text=label, width=14).pack(side="left")
        value = tk.IntVar(master=dialog)
        values.append(value)
        tk.Scale(row, from_=lower, to=upper, orient="horizontal", variable=value).pack(side="left")

    def preview():
        if not studio._workspace_available():
            return
        root = generation_recovery_directory() / "Eyes"
        try:
            root.mkdir(parents=True, exist_ok=True)
            result = root / f"auxiliary-{uuid4().hex}.glb"
            write_new_glb(pose_auxiliary_eyes(scene, *(value.get() for value in values)), result)
            studio.load_model(str(result))
        except (OSError, ValueError) as exc:
            messagebox.showerror(dialog.title(), str(exc), parent=dialog)

    ttk.Button(dialog, text="Abrir pose auxiliar en visor", command=preview).pack(padx=8, pady=8)
