"""Review projected anatomical marks against their source captures in Studio."""

import json
from pathlib import Path
from tempfile import mkdtemp
from threading import Thread
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

from aethryx_geometry_recovery import sha256_file
from scripts.review_projected_landmarks import build_annotations


def open_anatomical_marks(studio, parent):
    filename = filedialog.askopenfilename(parent=parent, title="Marcas anatómicas",
                                         filetypes=[("Marcas JSON", "*.json")])
    if not filename:
        return
    path = Path(filename)
    try:
        spec = json.loads(path.read_text(encoding="utf-8-sig"))
        captures = {}
        for side in ("donor", "target"):
            capture = Path(spec[side]["capture"])
            if not capture.is_absolute():
                capture = path.parent / capture
            if sha256_file(capture) != spec[side]["capture_sha256"]:
                raise ValueError("Cambió una de las capturas anotadas.")
            spec[side]["capture"] = str(capture.resolve())
            with Image.open(capture) as image:
                captures[side] = image.convert("RGB")
        if not isinstance(spec["landmarks"], dict) or not spec["landmarks"]:
            raise ValueError("El JSON requiere marcas de ajuste y de control.")
        for mark in spec["landmarks"].values():
            if mark["role"] not in ("fit", "holdout"):
                raise ValueError("Cada marca necesita un rol de ajuste o control.")
            for side, image in captures.items():
                x, y = mark[side]
                if not (0 <= x < image.width and 0 <= y < image.height):
                    raise ValueError("Una marca está fuera de su captura.")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        messagebox.showerror("Marcas anatómicas", str(exc), parent=parent)
        return

    window = tk.Toplevel(parent)
    window.title("Correspondencias anatómicas")
    window.transient(parent)
    body = ttk.Frame(window, padding=8)
    body.pack()
    names = tuple(spec["landmarks"])
    selection = tk.StringVar(window, value=names[0])
    choice = ttk.Combobox(body, textvariable=selection, state="readonly", values=names, width=30)
    choice.grid(row=0, column=0, sticky="w")
    role = tk.StringVar(window)
    ttk.Label(body, textvariable=role).grid(row=0, column=1, sticky="w")
    panels = {}
    for column, (side, title) in enumerate((("donor", "Portadora"), ("target", "Destino neuronal"))):
        ttk.Label(body, text=title).grid(row=1, column=column)
        display = captures[side].copy()
        display.thumbnail((400, 460), Image.Resampling.LANCZOS)
        photo = ImageTk.PhotoImage(display, master=window)
        canvas = tk.Canvas(body, width=display.width, height=display.height, highlightthickness=0)
        canvas.grid(row=2, column=column, padx=4, sticky="n")
        canvas.create_image(0, 0, image=photo, anchor="nw")
        panels[side] = (canvas, photo, display.width / captures[side].width,
                        display.height / captures[side].height)

        def move(event, current_side=side):
            _, _, sx, sy = panels[current_side]
            spec["landmarks"][selection.get()][current_side] = [event.x / sx, event.y / sy]
            redraw()

        canvas.bind("<Button-1>", move)

    def redraw(_event=None):
        current = selection.get()
        role.set("Control independiente" if spec["landmarks"][current]["role"] == "holdout" else "Ajuste")
        for side, (canvas, _, sx, sy) in panels.items():
            canvas.delete("mark")
            for name, pair in spec["landmarks"].items():
                px, py = pair[side]
                x, y = px * sx, py * sy
                color = "#fff06b" if pair["role"] == "holdout" else "#35dce9"
                radius = 6 if name == current else 3
                canvas.create_oval(x-radius, y-radius, x+radius, y+radius,
                                   outline=color, width=2, tags="mark")

    def project():
        meshes = []
        for title in ("GLB de la portadora", "GLB neuronal de destino"):
            filename = filedialog.askopenfilename(parent=window, title=title, filetypes=[("GLB", "*.glb")])
            if not filename:
                return
            meshes.append(Path(filename))
        directory = filedialog.askdirectory(parent=window, title="Carpeta para la nueva revisión")
        if not directory:
            return
        snapshot = json.loads(json.dumps(spec))
        provenance = snapshot.get("annotation_provenance", "")
        snapshot["annotation_provenance"] = (str(provenance) + " · revisión en Studio").strip(" ·")
        action.state(["disabled"])

        def finish(message, failed):
            if window.winfo_exists():
                action.state(["!disabled"])
                dialog = messagebox.showerror if failed else messagebox.showinfo
                dialog("Marcas anatómicas", message, parent=window)

        def work():
            try:
                output = Path(mkdtemp(prefix="anatomia-", dir=directory))
                build_annotations(*meshes, snapshot, output)
                (output / "reviewed-pixels.json").write_text(json.dumps(snapshot, indent=2, ensure_ascii=False),
                                                             encoding="utf-8")
            except Exception as exc:
                studio.after(0, finish, str(exc), True)
            else:
                studio.after(0, finish, f"Anclas 3D y capturas guardadas en {output}", False)

        Thread(target=work, daemon=True).start()

    choice.bind("<<ComboboxSelected>>", redraw)
    action = ttk.Button(body, text="Proyectar y guardar anclas…", command=project)
    action.grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 0))
    redraw()
