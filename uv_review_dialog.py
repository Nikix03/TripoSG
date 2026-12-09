"""Inspect a selected component's UV coordinates and base-color atlas in Studio."""

import tkinter as tk
from tkinter import messagebox, ttk

import numpy as np
from PIL import Image, ImageDraw, ImageTk


def uv_review(mesh, *, width=580, preview_faces=8000):
    uv = getattr(mesh.visual, "uv", None)
    material = getattr(mesh.visual, "material", None)
    atlas = getattr(material, "baseColorTexture", None)
    if atlas is None:
        atlas = getattr(material, "image", None)
    if uv is None or len(uv) != len(mesh.vertices) or not np.isfinite(uv).all() or not len(mesh.faces):
        raise ValueError("El componente necesita una malla con UV finitas.")
    corners = np.asarray(uv)[mesh.faces]
    sides = corners[:, 1:] - corners[:, :1]
    areas = np.abs(sides[:, 0, 0] * sides[:, 1, 1] - sides[:, 0, 1] * sides[:, 1, 0]) * .5
    full_size = atlas.size if atlas is not None else None
    if atlas is None:
        preview = Image.new("RGB", (width, width), "#252b38")
    else:
        preview = atlas.convert("RGB")
        preview.thumbnail((width, width))
    draw = ImageDraw.Draw(preview, "RGBA")
    selected = corners[np.linspace(0, len(corners) - 1, min(len(corners), preview_faces), dtype=int)]
    normalized = np.clip(selected, 0, 1)
    points = normalized * [preview.width - 1, 1 - preview.height] + [0, preview.height - 1]
    for corner in points:
        triangle = [tuple(point) for point in corner]
        draw.line([*triangle, triangle[0]], fill=(34, 216, 198, 105), width=1)
    return preview, {"faces": len(corners), "drawn": len(selected), "degenerate_uv": int((areas < 1e-12).sum()),
                     "outside_unit_tile": int(((uv < 0) | (uv > 1)).any(axis=1).sum()), "atlas": full_size}


def open_uv_review(studio):
    if studio.loaded_scene is None:
        messagebox.showinfo("Inspector de UV", "Abre una malla primero.", parent=studio)
        return
    scene = studio.loaded_scene
    nodes = tuple(sorted(scene.graph.nodes_geometry))
    if not nodes:
        return
    dialog = tk.Toplevel(studio)
    dialog.title("Inspector de UV")
    dialog.transient(studio)
    selection = tk.StringVar(master=dialog, value=nodes[0])
    choose = ttk.Combobox(dialog, values=nodes, textvariable=selection, state="readonly", width=55)
    choose.pack(padx=8, pady=8, fill="x")
    label = ttk.Label(dialog)
    label.pack(padx=8, pady=(0, 6))
    details = ttk.Label(dialog, padding=8)
    details.pack()

    def refresh(_event=None):
        _, key = scene.graph[selection.get()]
        try:
            image, stats = uv_review(scene.geometry[key])
        except ValueError as exc:
            label.configure(image="")
            details.configure(text=str(exc))
            return
        label.photo = ImageTk.PhotoImage(image, master=dialog)
        label.configure(image=label.photo)
        atlas = " × ".join(map(str, stats["atlas"])) if stats["atlas"] else "sin textura cargada"
        details.configure(text=f"Atlas {atlas} · Dibujo {stats['drawn']:,} de {stats['faces']:,} caras\n"
                               f"{stats['degenerate_uv']:,} caras con UV degenerada · "
                               f"{stats['outside_unit_tile']:,} vértices fuera de [0, 1]")

    choose.bind("<<ComboboxSelected>>", refresh)
    refresh()
