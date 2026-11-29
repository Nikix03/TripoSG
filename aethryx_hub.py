"""Independent desktop launcher and local registry for AETHRYX Studio."""

import json
from pathlib import Path
import platform
from queue import Empty, SimpleQueue
import subprocess
import sys
from threading import Thread
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from aethryx_adaptive import detect_hardware
from aethryx_generation import save_engine_settings
from aethryx_phoenix import (_studio_smoke, activate_archive, active_installation, github_releases,
                             rollback_activation, stage_release)
from aethryx_runtime import diagnose_installed_environment, user_data_root
from studio_metadata import PRODUCT_VERSION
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
        self.version_store = user_data_root() / "Phoenix" / "Versions"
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
        updates = ttk.Frame(tabs, padding=12)
        tabs.add(updates, text="Actualizaciones")
        self.update_text = tk.StringVar(value="Consulta manual. Las descargas requieren un manifiesto y una clave de confianza local.")
        self.update_textbox = ttk.Label(updates, textvariable=self.update_text, wraplength=640)
        self.update_textbox.pack(anchor="w")
        self.update_button = ttk.Button(updates, text="Consultar releases", command=self.list_releases)
        self.update_button.pack(anchor="w", pady=8)
        self.activate_button = ttk.Button(updates, text="Descargar y activar versión firmada",
                                          command=lambda: self.run(self.update_version))
        self.activate_button.pack(anchor="w", pady=4)
        self.rollback_button = ttk.Button(updates, text="Volver a la versión anterior",
                                          command=lambda: self.run(self.rollback_version))
        self.rollback_button.pack(anchor="w", pady=4)
        catalogue = ttk.Frame(tabs, padding=12)
        tabs.add(catalogue, text="Motores y modelos")
        self.engine_text = tk.StringVar(value="Consulta recursos y runtimes locales.")
        self.engine_button = ttk.Button(catalogue, text="Detectar motores y modelos", command=self.inspect_engines)
        self.engine_button.pack(anchor="w")
        ttk.Label(catalogue, textvariable=self.engine_text, wraplength=660).pack(anchor="w", pady=8)
        for name in ("Soporte", "Configuración"):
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
        bundled_studio = Path(sys.executable).parent.parent / "AETHRYXStudio.exe"
        if not self.executable and getattr(sys, "frozen", False) and bundled_studio.is_file():
            self.executable = str(bundled_studio)
        self.refresh()

    def run(self, action):
        try:
            action()
        except (OSError, ValueError, KeyError, TypeError) as exc:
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
        try:
            active = active_installation(self.version_store)
            version = active[0] if active else "Sin versión administrada"
        except (OSError, ValueError, KeyError, TypeError):
            version = "Revisar el registro de Phoenix"
        self.summary.set(f"Studio {'disponible' if installation else 'pendiente de registrar'}\n"
                         f"Phoenix  {version}\n"
                         f"Proyectos registrados: {len(self.projects)}")

    def perform_update_task(self, action, display, *, controls=None, status=None):
        controls = controls or (self.update_button, self.activate_button, self.rollback_button)
        status = status or self.update_text
        for control in controls:
            control.state(["disabled"])
        result = SimpleQueue()

        def run():
            try:
                result.put((True, action()))
            except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as exc:
                result.put((False, str(exc)))

        def poll():
            try:
                ok, value = result.get_nowait()
            except Empty:
                self.after(100, poll)
                return
            for control in controls:
                control.state(["!disabled"])
            if ok:
                display(value)
            else:
                status.set(value)

        status.set("Procesando…")
        Thread(target=run, daemon=True).start()
        self.after(100, poll)

    def list_releases(self):
        def format_releases(releases):
            lines = [f"{r['tag_name']} · {(r.get('body') or '').strip()[:120]}" for r in releases[:5]]
            self.update_text.set("\n".join(lines) or "El repositorio no tiene releases disponibles.")
        self.perform_update_task(github_releases, format_releases)

    def trusted_key(self):
        path = filedialog.askopenfilename(parent=self, title="Clave pública de confianza provisionada por separado")
        if not path:
            return None
        with Path(path).open("rb") as file:
            return json.loads(file.read(8192))

    def update_version(self):
        if sys.platform != "win32" or platform.machine().lower() not in {"amd64", "x86_64"}:
            raise ValueError("Esta distribución requiere Windows x64.")
        manifest = filedialog.askopenfilename(parent=self, title="Manifiesto firmado")
        if not manifest:
            return
        signature = filedialog.askopenfilename(parent=self, title="Firma binaria")
        key = self.trusted_key() if signature else None
        if key is None or not messagebox.askyesno("Phoenix", "¿Descargar y activar esta versión firmada?",
                                                  parent=self):
            return

        def install():
            self.version_store.mkdir(parents=True, exist_ok=True)
            with Path(manifest).open("rb") as data, Path(signature).open("rb") as sig:
                document, proof = data.read(1024 * 1024 + 1), sig.read(1025)
            existing = active_installation(self.version_store)
            policy = dict(installed=existing[0] if existing else PRODUCT_VERSION,
                          channel="prealpha", windows_build=sys.getwindowsversion().build)
            archive = stage_release(document, proof, key, self.version_store, **policy)
            try:
                return activate_archive(archive, document, proof, key, self.version_store,
                                        smoke=_studio_smoke, **policy)
            finally:
                archive.unlink(missing_ok=True)
        self.perform_update_task(install, self.show_active)

    def rollback_version(self):
        key = self.trusted_key()
        if key is not None and messagebox.askyesno("Phoenix", "¿Activar la versión anterior verificada?",
                                                  parent=self):
            self.perform_update_task(lambda: rollback_activation(self.version_store, smoke=_studio_smoke,
                                                                 public_key=key), self.show_active)

    def show_active(self, executable):
        self.update_text.set(f"Studio activo · {executable.parent.name}")
        self.refresh()

    def inspect_engines(self):
        def display(report):
            self.engine_text.set("\n".join(
                f"{key} · {'Disponible' if path else 'Ausente'}" for key, path in report["models"].items()
            ) + "\n" + "\n".join(
                f"{key} · {'Configurado' if report['runtimes'][key] else 'Ausente'}"
                for key in ("generation_python", "openvino_python", "blender")
            ))
        self.perform_update_task(diagnose_installed_environment, display,
                                 controls=(self.engine_button,), status=self.engine_text)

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
        active = active_installation(self.version_store)
        executable = active[1] if active else self.executable
        if not executable:
            raise ValueError("Registra una instalación de Studio primero.")
        command = studio_command(executable, project)
        subprocess.Popen(command, cwd=Path(command[0]).parent)


if __name__ == "__main__":
    hub = Hub()
    if sys.argv[1:] == ["--smoke-test"]:
        hub.withdraw()
        hub.update_idletasks()
        hub.destroy()
        if "torch" in sys.modules:
            raise RuntimeError("Hub imported PyTorch during startup.")
    else:
        hub.mainloop()
