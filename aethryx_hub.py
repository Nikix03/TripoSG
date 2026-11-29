"""Independent desktop launcher and local registry for AETHRYX Studio."""

import json
from pathlib import Path
from queue import Empty, SimpleQueue
import subprocess
from threading import Thread
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from aethryx_adaptive import detect_hardware
from aethryx_generation import save_engine_settings
from aethryx_runtime import user_data_root
from studio_project import load_project, save_project


def project_path(path):
    path = Path(path).resolve(strict=True)
    if path.suffix.lower() != ".aeth":
        raise ValueError("Selecciona un proyecto .aeth.")
    load_project(path)
    return path


def studio_path(path):
    path = Path(path).resolve(strict=True)
    if not path.is_file() or path.name.lower() != "aethryxstudio.exe":
        raise ValueError("Selecciona AETHRYXStudio.exe.")
    return path


def studio_command(executable, project=None):
    command = [str(studio_path(executable))]
    if project is not None:
        command.extend(["--project", str(project_path(project))])
    return command


class Hub(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("AETHRYX HUB")
        self.geometry("880x540")
        self.minsize(680, 420)
        self.configure(bg="#101019")
        self.registry = user_data_root() / "Hub" / "registry.json"
        try:
            saved = json.loads(self.registry.read_text(encoding="utf-8"))
            self.projects = [value for value in saved.get("projects", []) if isinstance(value, str)]
            self.executable = saved.get("studio") if isinstance(saved.get("studio"), str) else ""
        except FileNotFoundError:
            self.projects, self.executable = [], ""
        except (OSError, ValueError, AttributeError, TypeError):
            self.projects, self.executable = [], ""
            messagebox.showwarning("Registro del Hub", "El registro local no pudo abrirse.", parent=self)

        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background="#101019")
        style.configure("TLabel", background="#101019", foreground="#FFFFFF")
        style.configure("Status.TLabel", foreground="#EAC977")
        style.configure("TButton", background="#282538", foreground="#FFFFFF", padding=8)
        style.map("TButton", background=[("active", "#50304B")])
        style.configure("TNotebook", background="#101019", borderwidth=0)
        style.configure("TNotebook.Tab", background="#22212E", foreground="#FFFFFF", padding=(8, 7))
        style.map("TNotebook.Tab", foreground=[("selected", "#101019"), ("disabled", "#9995A7")],
                  background=[("selected", "#00D9FF")])
        tk.Label(self, text="AETHRYX HUB", bg="#101019", fg="#FF268F",
                 font=("Segoe UI", 24, "bold")).pack(anchor="w", padx=22, pady=14)
        tabs = ttk.Notebook(self)
        tabs.pack(fill="both", expand=True, padx=22, pady=(0, 18))
        home = ttk.Frame(tabs, padding=12)
        projects = ttk.Frame(tabs, padding=12)
        installs = ttk.Frame(tabs, padding=12)
        hardware = ttk.Frame(tabs, padding=12)
        tabs.add(home, text="Inicio")
        tabs.add(projects, text="Proyectos")
        tabs.add(installs, text="Instalaciones")
        tabs.add(hardware, text="Hardware")
        for name in ("Versiones", "Modelos", "Motores", "Actualizaciones", "Soporte",
                     "Configuración"):
            tabs.add(ttk.Frame(tabs), text=name, state="disabled")
        self.summary = tk.StringVar()
        ttk.Label(home, textvariable=self.summary, style="Status.TLabel").pack(anchor="w")
        self.hardware_summary = tk.StringVar(value="Ejecuta la detección para consultar este equipo.")
        self.hardware_button = ttk.Button(hardware, text="Detectar hardware", command=self.inspect_hardware)
        self.hardware_button.pack(anchor="w", pady=(0, 12))
        ttk.Label(hardware, textvariable=self.hardware_summary, wraplength=660).pack(anchor="w")
        self.project_list = tk.Listbox(projects, bg="#191826", fg="#FFFFFF",
                                       selectbackground="#633453", font=("Segoe UI", 11))
        self.project_list.pack(fill="both", expand=True, pady=(0, 8))
        toolbar = ttk.Frame(projects)
        toolbar.pack(fill="x")
        for label, action in (("Nuevo", self.create), ("Localizar o importar", self.add),
                              ("Abrir", self.open_selected), ("Quitar del registro", self.remove)):
            ttk.Button(toolbar, text=label, command=lambda callback=action: self.run(callback)).pack(
                side="left", padx=(0, 8))
        self.studio_label = tk.StringVar()
        ttk.Label(installs, textvariable=self.studio_label, wraplength=660).pack(anchor="w", pady=10)
        ttk.Button(installs, text="Registrar Studio", command=lambda: self.run(self.register)).pack(anchor="w")
        ttk.Button(installs, text="Abrir Studio", command=lambda: self.run(self.launch)).pack(anchor="w", pady=8)
        self.refresh()

    def run(self, action):
        try:
            action()
        except (OSError, ValueError) as exc:
            messagebox.showerror("AETHRYX HUB", str(exc), parent=self)

    def refresh(self):
        self.project_list.delete(0, tk.END)
        for path in self.projects:
            self.project_list.insert(tk.END, path)
        try:
            installation = str(studio_path(self.executable)) if self.executable else ""
        except (OSError, ValueError):
            installation = ""
        self.studio_label.set(installation or "Registra una instalación local de Studio.")
        self.summary.set(f"Studio {'disponible' if installation else 'pendiente de registrar'}\n"
                         f"Proyectos registrados: {len(self.projects)}")

    def inspect_hardware(self):
        self.hardware_button.state(["disabled"])
        self.hardware_summary.set("Consultando el equipo…")
        result = SimpleQueue()

        def read():
            try:
                result.put(detect_hardware())
            except (OSError, ValueError) as exc:
                result.put(exc)

        def display():
            try:
                data = result.get_nowait()
            except Empty:
                self.after(100, display)
                return
            self.hardware_button.state(["!disabled"])
            if isinstance(data, Exception):
                self.hardware_summary.set(str(data))
                return
            vram = f"{data.vram_gib:.2f} GiB" if data.vram_gib is not None else "Sin lectura"
            ram = f"{data.ram_gib:.2f} GiB" if data.ram_gib else "Sin lectura"
            accelerators = ", ".join(device["name"] for device in data.accelerators)
            self.hardware_summary.set(
                f"CPU  {data.cpu_name or 'Sin nombre'} · {data.cpu_count} hilos\n"
                f"GPU  {data.gpu_name or 'Sin lectura'} · VRAM  {vram}\n"
                f"RAM  {ram}\nAlmacenamiento libre en el volumen actual  {data.storage_free_gib:.2f} GiB\n"
                f"Aceleradores enumerados por Windows  {accelerators or 'Sin lectura'}"
            )

        Thread(target=read, daemon=True).start()
        self.after(100, display)

    def save(self):
        save_engine_settings(self.registry, {"projects": self.projects, "studio": self.executable})
        self.refresh()

    def add_path(self, path):
        value = str(project_path(path))
        if value not in self.projects:
            self.projects.append(value)
            self.save()

    def add(self):
        path = filedialog.askopenfilename(parent=self, filetypes=[("AETHRYX", "*.aeth")])
        if path:
            self.add_path(path)

    def create(self):
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".aeth",
                                            filetypes=[("AETHRYX", "*.aeth")])
        if path:
            save_project(path, image="", model=None, output="", steps=20, faces=-1, seed=42, guidance=7,
                         overwrite=False)
            self.add_path(path)

    def remove(self):
        if selected := self.project_list.curselection():
            self.projects.pop(selected[0])
            self.save()

    def open_selected(self):
        if selected := self.project_list.curselection():
            self.launch(self.projects[selected[0]])

    def register(self):
        path = filedialog.askopenfilename(parent=self, filetypes=[("AETHRYX Studio", "AETHRYXStudio.exe")])
        if path:
            self.executable = str(studio_path(path))
            self.save()

    def launch(self, project=None):
        if not self.executable:
            raise ValueError("Registra una instalación de Studio primero.")
        command = studio_command(self.executable, project)
        subprocess.Popen(command, cwd=Path(command[0]).parent)


if __name__ == "__main__":
    Hub().mainloop()
