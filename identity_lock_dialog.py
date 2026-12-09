"""Studio editor for local, source-bound identity evidence."""

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from zipfile import BadZipFile

from PIL import Image, ImageTk

from aethryx_identity_lock import (
    REGIONS, compare_regions, load_annotations, reference_image, save_annotations,
)
from mask_dialog import MaskDialog


ANNOTATION_FILES = [("Anotaciones de identidad", "*.aethidentity")]
IMAGE_FILES = [("Imágenes", "*.png *.jpg *.jpeg *.webp *.bmp")]
FILE_ERRORS = (OSError, ValueError, KeyError, TypeError, BadZipFile)
PALETTE = {"background": (0, 0, 0), "Región": (255, 255, 255)}


class IdentityLockDialog(tk.Toplevel):
    def __init__(self, parent, image, digest, *, kind="Original", comparison_path=None):
        super().__init__(parent)
        self.title("Identidad de referencia")
        self.image, self.digest = image, digest
        self.points, self.masks = {}, {}
        self.kind = tk.StringVar(value=kind)
        self.comparison_path = comparison_path
        self.region = tk.StringVar(value=REGIONS[0])
        self.point = tk.StringVar()
        self.history = []
        self.redo_history = []
        files = ttk.Frame(self, padding=5)
        files.pack(fill="x")
        kind_selector = ttk.Combobox(files, values=("Original", "Sintetizada"), textvariable=self.kind,
                                     state="readonly", width=14)
        kind_selector.pack(side="left")
        kind_selector.bind("<<ComboboxSelected>>", self._change_kind)
        self.previous_kind = self.kind.get()
        for label, command in (
            ("Abrir anotaciones…", self._load), ("Guardar…", self._save),
            ("Comparar con vista…", self._compare), ("Deshacer", self._undo),
            ("Rehacer", self._redo),
        ):
            ttk.Button(files, text=label, command=command).pack(side="left")
        tools = ttk.Frame(self, padding=5)
        tools.pack(fill="x")
        ttk.Combobox(tools, values=REGIONS, textvariable=self.region,
                     state="readonly", width=17).pack(side="left")
        ttk.Button(tools, text="Editar máscara…", command=self._mask).pack(side="left")
        ttk.Label(tools, text="Nombre del punto y clic sobre la imagen").pack(side="left", padx=6)
        self.point_entry = ttk.Combobox(tools, textvariable=self.point, width=19)
        self.point_entry.pack(side="left")
        ttk.Button(tools, text="Quitar punto", command=self._remove_point).pack(side="left")
        preview = image.copy()
        preview.thumbnail((820, 650))
        self.photo = ImageTk.PhotoImage(preview)
        self.canvas = tk.Canvas(self, width=preview.width, height=preview.height,
                                highlightthickness=0)
        self.canvas.pack()
        self.canvas.create_image(0, 0, anchor="nw", image=self.photo)
        self.canvas.bind("<Button-1>", self._mark)

    def _snapshot(self):
        return self.kind.get(), self.points.copy(), self.masks.copy()

    def _record(self):
        self.history.append(self._snapshot())
        del self.history[:-20]
        self.redo_history.clear()

    def _restore(self, snapshot):
        kind, self.points, self.masks = snapshot
        self.kind.set(kind)
        self.previous_kind = kind
        self._draw()

    def _change_kind(self, _event):
        kind = self.kind.get()
        self.kind.set(self.previous_kind)
        self._record()
        self.kind.set(kind)
        self.previous_kind = kind

    def _undo(self):
        if self.history:
            self.redo_history.append(self._snapshot())
            self._restore(self.history.pop())

    def _redo(self):
        if self.redo_history:
            self.history.append(self._snapshot())
            self._restore(self.redo_history.pop())

    def _draw(self):
        self.point_entry.configure(values=sorted(self.points))
        self.canvas.delete("point")
        for name, (x, y) in self.points.items():
            x = (x + .5) * self.photo.width() / self.image.width
            y = (y + .5) * self.photo.height() / self.image.height
            self.canvas.create_oval(x - 3, y - 3, x + 3, y + 3, fill="#ffdc70", tags="point")
            self.canvas.create_text(x + 5, y, anchor="w", fill="#ffdc70", text=name, tags="point")

    def _mark(self, event):
        name = self.point.get().strip()
        if name:
            self._record()
            self.points[name] = (
                min(event.x * self.image.width // self.photo.width(), self.image.width - 1),
                min(event.y * self.image.height // self.photo.height(), self.image.height - 1),
            )
            self._draw()

    def _remove_point(self):
        name = self.point.get().strip()
        if name in self.points:
            self._record()
            del self.points[name]
            self._draw()

    def _mask(self):
        region = self.region.get()
        mask = self.masks.get(region, Image.new("1", self.image.size))
        editor = MaskDialog(self, self.image, mask, PALETTE)
        self.wait_window(editor)
        if editor.result is not None:
            self._record()
            self.masks[region] = editor.result.convert("1", dither=Image.Dither.NONE)

    def _save(self):
        path = filedialog.asksaveasfilename(parent=self, filetypes=ANNOTATION_FILES,
                                            defaultextension=".aethidentity")
        if path:
            try:
                if Path(path).suffix.lower() != ".aethidentity":
                    raise ValueError("Usa la extensión .aethidentity.")
                save_annotations(path, self.digest, self.image.size, *self._snapshot())
            except FILE_ERRORS as exc:
                messagebox.showerror(self.title(), str(exc), parent=self)

    def _load(self):
        path = filedialog.askopenfilename(parent=self, filetypes=ANNOTATION_FILES)
        if path:
            try:
                snapshot = load_annotations(path, self.digest, self.image.size)
                self._record()
                self._restore(snapshot)
            except FILE_ERRORS as exc:
                messagebox.showerror(self.title(), str(exc), parent=self)

    def _compare(self):
        if self.kind.get() != "Original":
            messagebox.showinfo(self.title(), "Abre el original como base de comparación.", parent=self)
            return
        path = self.comparison_path or filedialog.askopenfilename(
            parent=self, title="Imagen de la vista", filetypes=IMAGE_FILES)
        if not path:
            return
        annotations = filedialog.askopenfilename(parent=self, title="Anotaciones de la vista",
                                                  filetypes=ANNOTATION_FILES)
        if not annotations:
            return
        try:
            image, digest = reference_image(path)
            kind, points, masks = load_annotations(annotations, digest, image.size)
            results = compare_regions(self.image, self.masks, image, masks)
        except FILE_ERRORS as exc:
            messagebox.showerror(self.title(), str(exc), parent=self)
            return
        lines = [f"Original → {kind.lower()}",
                 "Puntos homólogos anotados: " + (", ".join(sorted(self.points.keys() & points)) or "ninguno"),
                 "Color RGB mediano y distancia (0–442):"]
        lines.extend(f"{name}  {a} → {b}  ({distance:.1f})"
                     for name, (a, b, distance) in results.items())
        if not results:
            lines.append("Faltan máscaras compartidas con píxeles anotados.")
        lines.append("Revisa iluminación, oclusiones y apariencia antes de usar la vista.")
        messagebox.showinfo(self.title(), "\n".join(lines), parent=self)


def open_identity_lock(parent, path=None):
    path = path or filedialog.askopenfilename(parent=parent, filetypes=IMAGE_FILES)
    if path:
        try:
            image, digest = reference_image(path)
        except FILE_ERRORS as exc:
            messagebox.showerror("Identidad de referencia", str(exc), parent=parent)
            return
        IdentityLockDialog(parent, image, digest)
