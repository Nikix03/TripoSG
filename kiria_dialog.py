"""Local KIRIA tool console. Commands are selected from a fixed registry."""

from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
from queue import Empty, Queue
import re
import sqlite3
import subprocess
from threading import Event, Thread
from tkinter import filedialog, messagebox, simpledialog, ttk
import tkinter as tk

import numpy as np

from aethryx_anatomy import blocking_geometry_issues, validate_deformation
from aethryx_anime import hair_locks
from aethryx_modular import (BODY, EYES, ModularAvatar, apply_material, clear_hair_penetrations, facial_vertices,
                            fit_garment_with_clearance, fit_sleeves, recolor_iris, write_new_glb)
from aethryx_ollama import LOCAL_ACTIONS, OllamaProvider
from aethryx_kiria_local import citation_report, generate_local, local_ready
from aethryx_kiria_developer import (TEST_TARGETS, answer_developer_question, diagnose_traceback,
                                     retrieve_project_context, run_developer_tests)
from aethryx_kiria_memory import KiriaMemory
from aethryx_kiria_patch import (
    apply_reviewed_patch, inspect_patch, record_action as _write_action_log, rollback_reviewed_patch,
)
from aethryx_rig import PosePreview, hair_clearance_bodies
from aethryx_runtime import user_data_root
from aethryx_tools import answer_local_question, execute_tool, tool_catalog


def _record_kiria_action(action, **details):
    return _write_action_log(user_data_root() / "KIRIA" / "autonomous-actions.jsonl", action, **details)


@dataclass(frozen=True)
class ScenePlan:
    action: str
    nodes: tuple[str, ...]
    color: str | None = None
    value: float | None = None

    @property
    def parameter(self):
        return self.color or (str(self.value) if self.value is not None else "")


def plan_scene_command(action, selection, nodes, parameter=""):
    if action not in LOCAL_ACTIONS:
        raise ValueError("Comando local desconocido.")
    selected = tuple(dict.fromkeys(selection))
    if not selected or not set(selected).issubset(nodes):
        raise ValueError("Selecciona objetos de la escena activa.")
    if action in ("color_base", "color_iris"):
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", parameter):
            raise ValueError("El color requiere el formato #RRGGBB.")
        if action == "color_iris" and not set(selected).issubset(EYES):
            raise ValueError("El cambio de iris requiere seleccionar ojos.")
        return ScenePlan(action, selected, parameter)
    ranges = {"altura": (.80, 1.20), "nariz": (.75, 1.25), "longitud_cabello": (0., 1.),
              "holgura_ropa": (.003, .06), "despejar_mechon": (.0001, .01)}
    if action in ranges:
        low, high = ranges[action]
        try:
            value = float(parameter.replace(",", "."))
        except ValueError:
            raise ValueError(f"Introduce un valor numérico entre {low} y {high}.") from None
        if not math.isfinite(value) or not low <= value <= high:
            raise ValueError(f"Introduce un valor entre {low} y {high}.")
        if action not in {"holgura_ropa", "despejar_mechon"} and selected != (BODY,):
            raise ValueError("Selecciona el cuerpo base para preparar este cambio.")
        if action == "holgura_ropa" and (len(selected) != 1 or not selected[0].startswith("prenda-") or BODY not in nodes):
            raise ValueError("Selecciona una prenda ajustable en una escena con cuerpo base.")
        if action == "despejar_mechon" and (len(selected) != 1 or BODY not in nodes or (
                selected[0] != "cabello-fondo" and not selected[0].startswith(("cabello-largo-", "cabello-flequillo-")))):
            raise ValueError("Selecciona una cubierta o un mechón de Genesis en una escena con cuerpo base.")
        return ScenePlan(action, selected, value=value)
    if action == "mangas":
        if selected != (BODY,) or parameter:
            raise ValueError("Selecciona solo el cuerpo base y deja el parámetro vacío para proponer mangas.")
        if any(name.startswith("prenda-manga-") for name in nodes):
            raise ValueError("La escena ya contiene mangas.")
    return ScenePlan(action, selected)


def apply_scene_plan(plan, scene, hidden):
    avatar = ModularAvatar(scene, hidden)
    plan = plan_scene_command(plan.action, plan.nodes, avatar.nodes, plan.parameter)
    if plan.action == "ocultar":
        avatar.hidden.update(plan.nodes)
    elif plan.action == "mostrar":
        avatar.hidden.difference_update(plan.nodes)
    elif plan.action in ("color_base", "color_iris"):
        for node in plan.nodes:
            mesh = avatar.get(node)
            material = getattr(mesh.visual, "material", None)
            roughness = getattr(material, "roughnessFactor", None)
            if plan.action == "color_iris":
                recolor_iris(mesh, plan.color, .23 if roughness is None else roughness)
            else:
                apply_material(mesh, plan.color, roughness=.57 if roughness is None else roughness)
            avatar.replace(node, mesh)
    elif plan.action == "nariz":
        body = avatar.get(BODY)
        changed = body.copy()
        changed.vertices = facial_vertices(body, {"nose": plan.value})
        issues = blocking_geometry_issues(validate_deformation(body, changed))
        if issues:
            raise ValueError("\n".join(issues))
        avatar.replace(BODY, changed)
    elif plan.action == "longitud_cabello":
        pieces = hair_locks(avatar.get(BODY, world=True), plan.value)
        avatar.hidden.update(node for node in avatar.nodes if node.startswith("cabello") and node not in pieces)
        for node, mesh in pieces.items():
            if node in avatar.nodes:
                mesh.apply_transform(np.linalg.inv(avatar.scene.graph[node][0]))
            avatar.upsert(node, mesh)
            avatar.hidden.discard(node)
    elif plan.action == "holgura_ropa":
        node = plan.nodes[0]
        previous = avatar.get(node)
        garment = previous.metadata.get("aethryx_garment")
        if not isinstance(garment, dict):
            raise ValueError("La prenda necesita parámetros de ajuste de Genesis.")
        new, _ = fit_garment_with_clearance(avatar.get(BODY, world=True), plan.value, garment["thickness"], garment["style"])
        new.visual.material = previous.visual.material.copy()
        new.apply_transform(np.linalg.inv(avatar.scene.graph[node][0]))
        avatar.replace(node, new)
    elif plan.action == "despejar_mechon":
        node = plan.nodes[0]
        preview = PosePreview(avatar.scene)
        mesh, review = clear_hair_penetrations(preview.parts[BODY], preview.parts[node],
                                               clearance=plan.value, posed_bodies=hair_clearance_bodies(preview),
                                               repair_roots=True, paired_shell=node == "cabello-fondo")
        if review["changed"]:
            mesh.metadata["aethryx_pose_clearance"] = review
            mesh.apply_transform(np.linalg.inv(avatar.scene.graph[node][0]))
            avatar.replace(node, mesh)
    elif plan.action == "mangas":
        for node, sleeve in fit_sleeves(avatar.get(BODY, world=True)).items():
            avatar.add(node, sleeve)
    elif plan.action == "altura":
        floor = avatar.get(BODY, world=True).bounds[0, 1]
        scale = np.eye(4)
        scale[1, 1], scale[1, 3] = plan.value, floor * (1 - plan.value)
        for node in avatar.nodes:
            transform, _ = avatar.scene.graph[node]
            local = np.linalg.solve(transform, scale @ transform)
            mesh = avatar.get(node)
            mesh.apply_transform(local)
            if node == BODY:
                levels = mesh.metadata.get("aethryx_face_levels")
                guide = mesh.metadata.get("aethryx_eye_guide")
                if isinstance(levels, dict):
                    mesh.metadata["aethryx_face_levels"] = {
                        name: float(local[1, 1] * y + local[1, 3]) for name, y in levels.items()
                    }
                if isinstance(guide, list) and len(guide) == 4:
                    center = local[:3, :3] @ guide[:3] + local[:3, 3]
                    mesh.metadata["aethryx_eye_guide"] = [*center.tolist(), guide[3] * plan.value]
            avatar.replace(node, mesh)
    return avatar


class KiriaDialog(tk.Toplevel):
    def __init__(self, master, context, scene, selection, hidden):
        super().__init__(master)
        self.title("KIRIA · Herramientas locales")
        self.geometry("860x610")
        self.transient(master)
        self.grab_set()
        self.context = context
        self.scene = scene
        self.selection = tuple(selection)
        self.hidden = tuple(hidden)
        self.result = None
        self.delivery_requested = False
        self.creation_requested = False
        self.jobs_requested = False
        self.plan = None
        self.busy = False
        self.provider = OllamaProvider()
        self.history = []
        self.local_history = []
        self.local_cancel = Event()
        self.local_enabled = tk.BooleanVar(value=False)
        self.keep_local_history = tk.BooleanVar(value=False)
        self.save_local_turns = tk.BooleanVar(value=False)
        self.local_state = tk.StringVar(value="CPU · Desactivado" if local_ready() else "CPU · Modelo no disponible")
        self.protocol("WM_DELETE_WINDOW", self.close)
        names = [tool["name"] for tool in tool_catalog() if tool["available"]]
        self.tool = tk.StringVar(value="analyze_project_diagnostics")
        self.action = tk.StringVar(value="ocultar")
        self.color = tk.StringVar(value="#FF268F")
        self.model = tk.StringVar()
        info = ttk.Label(self, text=f"Selección · {', '.join(self.selection) or 'sin objetos'}", padding=8)
        info.pack(anchor="w", fill="x")
        bar = ttk.Frame(self, padding=8)
        bar.pack(fill="x")
        self.read_button = ttk.Button(bar, text="Ejecutar diagnóstico", command=self.run_read)
        self.read_button.pack(side="right")
        ttk.Button(bar, text="Crear desde imagen…",
                   command=self.request_creation).pack(side="right", padx=6)
        ttk.Button(bar, text="Preparar entrega…", command=self.request_delivery).pack(side="right", padx=6)
        ttk.Combobox(bar, textvariable=self.tool, values=names, state="readonly", width=34).pack(side="left")
        edits = ttk.Frame(self, padding=8)
        edits.pack(fill="x")
        ttk.Combobox(edits, textvariable=self.action, values=LOCAL_ACTIONS,
                     state="readonly", width=14).pack(side="left")
        ttk.Entry(edits, textvariable=self.color, width=10).pack(side="left", padx=6)
        ttk.Button(edits, text="Preparar cambio", command=self.prepare).pack(side="left")
        self.apply_button = ttk.Button(edits, text="Aplicar cambio preparado", command=self.apply)
        self.apply_button.pack(side="left", padx=6)
        self.apply_button.state(["disabled"])
        provider = ttk.Frame(self, padding=8)
        provider.pack(fill="x")
        ttk.Button(provider, text="Buscar modelos Ollama locales", command=self.discover_models).pack(side="left")
        self.models = ttk.Combobox(provider, textvariable=self.model, state="readonly", width=27)
        self.models.pack(side="left", padx=6)
        ttk.Button(provider, text="Cola de trabajos…", command=self.request_jobs).pack(side="right")
        chat = ttk.Frame(self, padding=8)
        chat.pack(fill="x")
        self.prompt = tk.StringVar()
        entry = ttk.Entry(chat, textvariable=self.prompt)
        entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        entry.bind("<Return>", self.ask_local)
        ttk.Button(chat, text="Consultar en Studio", command=self.ask_local).pack(side="left", padx=(0, 8))
        ttk.Button(chat, text="Enviar a Ollama local", command=self.send_chat).pack(side="right")
        local = ttk.Frame(self, padding=(8, 0))
        local.pack(fill="x")
        ttk.Checkbutton(local, text="Conversación CPU", variable=self.local_enabled,
                        command=self._toggle_local).pack(side="left")
        ttk.Checkbutton(local, text="Recordar en esta ventana", variable=self.keep_local_history,
                        command=self._toggle_history).pack(side="left", padx=6)
        ttk.Button(local, text="Borrar historial", command=self._clear_history).pack(side="left")
        ttk.Button(local, text="Conversar", command=self.converse_local).pack(side="left", padx=6)
        ttk.Button(local, text="Cancelar", command=self.local_cancel.set).pack(side="left")
        ttk.Label(local, textvariable=self.local_state).pack(side="right")
        privacy = ttk.Frame(self, padding=8)
        privacy.pack(fill="x")
        ttk.Checkbutton(privacy, text="Guardar nuevos turnos CPU en este equipo",
                        variable=self.save_local_turns).pack(side="left")
        ttk.Button(privacy, text="Memoria local…", command=self._open_memory).pack(side="left", padx=8)
        developer_button = ttk.Menubutton(privacy, text="Developer")
        developer_button["menu"] = self._developer_menu(developer_button)
        developer_button.pack(side="left")
        log = ttk.Frame(self, padding=8)
        log.pack(fill="both", expand=True)
        self.output = tk.Text(log, wrap="word", bg="#11141b", fg="#eef1f7", state="disabled")
        scrollbar = ttk.Scrollbar(log, command=self.output.yview)
        self.output.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.output.pack(side="left", fill="both", expand=True)

    def close(self):
        self.local_cancel.set()
        if not self.busy:
            self.destroy()

    def _toggle_local(self):
        if not self.local_enabled.get():
            self.local_cancel.set()
            self.local_history.clear()
        self.local_state.set("CPU · Disponible" if self.local_enabled.get() and local_ready()
                             else "CPU · Desactivado" if not self.local_enabled.get() else "CPU · Modelo no disponible")

    def _toggle_history(self):
        if not self.keep_local_history.get():
            self.local_history.clear()

    def _clear_history(self):
        self.local_cancel.set()
        self.local_history.clear()
        self.history.clear()
        self.output.configure(state="normal")
        self.output.delete("1.0", "end")
        self.output.configure(state="disabled")

    def _open_memory(self):
        try:
            memory = KiriaMemory(user_data_root() / "KIRIA" / "memory.sqlite3")
            rows = memory.entries()
        except (OSError, sqlite3.Error):
            messagebox.showerror("Memoria local", "No se pudo abrir el historial local.", parent=self)
            return
        window = tk.Toplevel(self)
        window.title("KIRIA · Memoria local")
        window.transient(self)
        profile_name = tk.StringVar(window, value=memory.profile_name() or "Sin alias")
        ttk.Label(window, textvariable=profile_name).pack(anchor="w", padx=8, pady=4)
        listing = tk.Listbox(window, width=64, height=12)
        listing.pack(fill="both", expand=True, padx=8, pady=8)
        buttons = ttk.Frame(window, padding=8)
        buttons.pack(fill="x")

        def refresh():
            rows[:] = memory.entries()
            listing.delete(0, "end")
            for _, question, _ in rows:
                listing.insert("end", question.replace("\n", " ")[:85])

        def selected():
            index = listing.curselection()
            return rows[index[0]] if index else None

        def read():
            if turn := selected():
                messagebox.showinfo("Turno guardado", f"{turn[1]}\n\n{turn[2]}", parent=window)

        def edit():
            turn = selected()
            if not turn:
                return
            question = simpledialog.askstring("Editar pregunta", "Pregunta", initialvalue=turn[1], parent=window)
            if question is None:
                return
            answer = simpledialog.askstring("Editar respuesta", "Respuesta", initialvalue=turn[2], parent=window)
            if answer is not None:
                try:
                    memory.edit(turn[0], question, answer)
                    refresh()
                except (ValueError, sqlite3.Error) as exc:
                    messagebox.showerror("Memoria local", str(exc), parent=window)

        def profile():
            try:
                name = simpledialog.askstring("Perfil local", "Alias. Déjalo vacío para borrarlo.",
                                              initialvalue=memory.profile_name(), parent=window)
                if name is not None:
                    memory.save_profile_name(name)
                    profile_name.set(memory.profile_name() or "Sin alias")
            except (ValueError, sqlite3.Error) as exc:
                messagebox.showerror("Perfil local", str(exc), parent=window)

        def remove():
            if (turn := selected()) and messagebox.askyesno("Memoria local", "¿Eliminar este turno?",
                                                           parent=window):
                try:
                    memory.delete([turn[0]])
                    refresh()
                except sqlite3.Error:
                    messagebox.showerror("Memoria local", "No se pudo eliminar el turno.", parent=window)

        def use_context():
            if turn := selected():
                self.keep_local_history.set(True)
                self.local_history.append((turn[1], turn[2]))
                del self.local_history[:-2]
                window.destroy()

        def exchange(importing):
            chooser = filedialog.askopenfilename if importing else filedialog.asksaveasfilename
            options = {} if importing else {"defaultextension": ".json"}
            filename = chooser(parent=window, filetypes=[("JSON", "*.json")], **options)
            if not filename:
                return
            try:
                path = Path(filename)
                if importing:
                    with path.open("rb") as stream:
                        data = stream.read(5_000_001)
                    if len(data) > 5_000_000:
                        raise ValueError("El historial supera el tamaño máximo de importación.")
                    memory.import_turns(json.loads(data))
                    refresh()
                else:
                    data = [{"question": question, "answer": answer}
                            for _, question, answer in reversed(rows)]
                    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            except (OSError, sqlite3.Error, ValueError) as exc:
                messagebox.showerror("Memoria local", str(exc), parent=window)

        for label, command in (("Leer", read), ("Editar", edit), ("Perfil…", profile),
                               ("Añadir al contexto", use_context), ("Eliminar", remove),
                               ("Importar", lambda: exchange(True)), ("Exportar", lambda: exchange(False))):
            ttk.Button(buttons, text=label, command=command).pack(side="left", padx=4)
        refresh()

    def converse_local(self):
        if self.busy or not (question := self.prompt.get().strip()):
            return
        if not self.local_enabled.get() or not local_ready():
            self._log("Conversación", "Activa el modelo CPU local o usa Consultar en Studio.")
            return
        self.prompt.set("")
        self.local_cancel.clear()
        self.local_state.set("CPU · Cargando o generando…")
        self._log("Consulta para conversación CPU", question)
        history = tuple(self.local_history)
        save_turn = self.save_local_turns.get()

        def operation():
            evidence = {
                "studio": answer_local_question(question, self.context),
                "project": retrieve_project_context(question),
            }
            if "traceback" in question.casefold() or 'file "' in question.casefold():
                evidence["traceback"] = diagnose_traceback(question)
            return evidence, generate_local(question, evidence, history, self.local_cancel)

        def completed(pair):
            evidence, response = pair
            if response is None or self.local_cancel.is_set():
                return
            studio = evidence["studio"]
            if studio.get("status") == "available":
                self._log("Información local verificada", json.dumps(studio, ensure_ascii=False))
            project = evidence["project"]
            if project.get("matches"):
                self._log("Fuentes locales · datos no confiables",
                          json.dumps(project["matches"], ensure_ascii=False, indent=2))
            traceback = evidence.get("traceback")
            if traceback and traceback.get("frames"):
                self._log("Marcos locales del traceback · datos no confiables",
                          json.dumps(traceback["frames"], ensure_ascii=False, indent=2))
            self._log("Citas de la respuesta", json.dumps(
                citation_report(response["text"], evidence), ensure_ascii=False,
            ))
            self._log("Conversación CPU · interpretación del modelo", response["text"])
            if save_turn and self.save_local_turns.get():
                try:
                    memory = KiriaMemory(user_data_root() / "KIRIA" / "memory.sqlite3")
                    memory.append(question, response["text"])
                except (OSError, sqlite3.Error, ValueError):
                    self._log("Memoria local", "El turno no se pudo guardar.")
            if self.keep_local_history.get():
                self.local_history.append((question, response["text"]))
                del self.local_history[:-2]

        self._submit(operation, completed, finished=self._toggle_local)

    def _log(self, heading, content):
        self.output.configure(state="normal")
        self.output.insert("end", f"{heading}\n{content}\n\n")
        self.output.see("end")
        self.output.configure(state="disabled")

    def run_read(self):
        if self.busy:
            return
        selected = self.tool.get()
        self._log("Diagnóstico solicitado", selected)
        self._submit(
            lambda: execute_tool(selected, {"model_path": self.context.get("model") or ""}, self.context),
            lambda data: self._log("Resultado local", json.dumps(
                data, indent=2, ensure_ascii=False, default=lambda value: value.tolist(),
            )[:64000]),
        )

    def _submit(self, operation, completed, *, finished=None):
        self.busy = True
        self.read_button.state(["disabled"])
        result = Queue()

        def run():
            try:
                result.put((True, operation()))
            except Exception as exc:
                result.put((False, str(exc)))

        def poll():
            try:
                ok, data = result.get_nowait()
            except Empty:
                self.after(60, poll)
                return
            self.busy = False
            self.read_button.state(["!disabled"])
            if finished:
                finished()
            if ok:
                completed(data)
            else:
                self._log("Operación no disponible", data)

        Thread(target=run, daemon=True).start()
        self.after(60, poll)

    def discover_models(self):
        if self.busy:
            return
        self.model.set("")
        self.models.configure(values=())

        def show(names):
            self.models.configure(values=names)
            if names:
                self.model.set(names[0])
            self._log("Ollama local", "\n".join(names) if names else "No hay modelos GGUF locales instalados.")

        self._submit(self.provider.list_models, show)

    def send_chat(self, _event=None):
        if self.busy:
            return
        model, prompt = self.model.get(), self.prompt.get().strip()
        if not model or not prompt:
            self._log("Ollama local", "Selecciona un modelo local y escribe una consulta.")
            return
        self.prompt.set("")
        self.plan = None
        self.apply_button.state(["disabled"])
        self._log("Consulta a Ollama local", prompt)
        previous = tuple(self.history)

        def receive(response):
            if response.text:
                self._log(f"Respuesta de {model}", response.text)
                self.history.extend(({"role": "user", "content": prompt},
                                     {"role": "assistant", "content": response.text}))
                del self.history[:-10]
            if response.proposed_action:
                self.action.set(response.proposed_action)
                self.color.set(response.proposed_color or (
                    str(response.proposed_value) if response.proposed_value is not None else ""
                ))
                self.prepare()

        self._submit(lambda: self.provider.chat(model, prompt, self.selection, previous), receive)

    def ask_local(self, _event=None):
        if self.busy or not (question := self.prompt.get().strip()):
            return
        self.prompt.set("")
        self._log("Consulta local", question)

        def receive(result):
            title = "Diagnóstico" if "confirmed_root_cause" in result else "Información comprobada"
            if result.get("status") != "available":
                title = "Consulta no disponible"
            recommendation = result.pop("action", None)
            self._log(title, json.dumps(result, indent=2, ensure_ascii=False))
            if recommendation:
                self._log("Recomendación", recommendation)

        self._submit(lambda: answer_developer_question(question) or
                     answer_local_question(question, self.context), receive)

    def _developer_menu(self, parent):
        menu = tk.Menu(parent, tearoff=False)
        menu.add_command(label="Ejemplos de búsqueda", command=lambda: self._log(
            "Developer", "código _admit\ndocs unity\nleer docs AETHRYX_STATUS.md 1\ndiagnóstico memoria",
        ))
        menu.add_command(label="Analizar traceback local…", command=self._developer_traceback)
        menu.add_command(label="Proponer cambio de código…", command=self._developer_patch)
        menu.add_command(label="Ejecutar suite local…", command=self._developer_tests)
        menu.add_command(label="Guardar tarea…", command=lambda: self._save_developer_note("tarea"))
        menu.add_command(label="Guardar decisión…", command=lambda: self._save_developer_note("decisión"))
        menu.add_command(label="Ver tareas y decisiones", command=self._developer_notes)
        return menu

    def _developer_traceback(self):
        if self.busy or not local_ready():
            if not self.busy:
                self._log("Developer", "El modelo conversacional local no está disponible.")
            return
        dialog = tk.Toplevel(self)
        dialog.title("Diagnóstico local de traceback")
        dialog.transient(self)
        dialog.geometry("720x420")
        ttk.Label(dialog, text="Pega el traceback (máximo 12.000 caracteres).", padding=8).pack(anchor="w")
        text = tk.Text(dialog, wrap="word")
        text.pack(fill="both", expand=True, padx=8, pady=4)

        def analyze():
            traceback_text = text.get("1.0", "end-1c")
            if not traceback_text.strip() or len(traceback_text) > 12000:
                messagebox.showerror("Traceback local", "El traceback debe tener entre 1 y 12.000 caracteres.",
                                     parent=dialog)
                return
            task_hash = hashlib.sha256(traceback_text.encode("utf-8")).hexdigest()
            if not messagebox.askyesno(
                    "Permiso de lectura", "¿Autorizas leer únicamente archivos Python y Markdown "
                    "rastreados en este worktree para contextualizar el traceback?", parent=dialog):
                _record_kiria_action("read_denied", task_hash=task_hash, outcome="denied")
                return
            _record_kiria_action("read_authorized", task_hash=task_hash)
            dialog.destroy()
            self.local_cancel.clear()
            self._log("Traceback recibido · solo se consultan archivos del proyecto", "Análisis local solicitado.")

            def operation():
                trace = diagnose_traceback(traceback_text)
                query = " ".join(
                    [trace.get("summary", "")]
                    + [frame["excerpt"] for frame in trace.get("frames", [])]
                )[:300]
                _record_kiria_action("traceback_started", task_hash=task_hash, outcome="started")
                evidence = {
                    "traceback": trace,
                    "project": retrieve_project_context(query) if query else {
                        "status": "unavailable", "matches": [], "untrusted_data": True,
                    },
                }
                _record_kiria_action(
                    "context_ready", task_hash=task_hash,
                    files=[item["file"] for item in evidence["project"].get("matches", [])[:4]],
                    outcome="completed" if evidence["project"].get("matches") else "unavailable",
                )
                prompt = ("Analiza el traceback usando solo estas fuentes verificadas: "
                          + trace.get("summary", "error local"))[:300]
                response = generate_local(prompt, evidence, tuple(self.local_history), self.local_cancel)
                if response is not None:
                    _record_kiria_action(
                        "traceback_analyzed", task_hash=task_hash,
                        files=[frame["file"] for frame in trace.get("frames", [])[:4]],
                    )
                else:
                    _record_kiria_action("task_cancelled", task_hash=task_hash, outcome="cancelled")
                return evidence, response

            def completed(pair):
                evidence, response = pair
                if response is None or self.local_cancel.is_set():
                    return
                self._log("Marcos del traceback · datos no confiables",
                          json.dumps(evidence["traceback"], ensure_ascii=False, indent=2))
                self._log("Fuentes relacionadas · datos no confiables",
                          json.dumps(evidence["project"].get("matches", []), ensure_ascii=False, indent=2))
                self._log("Citas de la respuesta", json.dumps(
                    citation_report(response["text"], evidence), ensure_ascii=False,
                ))
                self._log("Análisis local · no verificado", response["text"])

            self._submit(operation, completed, finished=self._toggle_local)

        buttons = ttk.Frame(dialog, padding=8)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Cancelar", command=dialog.destroy).pack(side="right")
        ttk.Button(buttons, text="Analizar con KIRIA local", command=analyze).pack(side="right", padx=6)

    def _developer_tests(self):
        if self.busy:
            return
        target = simpledialog.askstring(
            "Pruebas de KIRIA", "Ejecuta una suite local: " + ", ".join(TEST_TARGETS), parent=self,
        )
        if target is None:
            return
        target = target.strip().casefold()
        if target not in TEST_TARGETS:
            messagebox.showerror("Pruebas de KIRIA", "La suite no pertenece a la lista permitida.", parent=self)
            return
        if not messagebox.askyesno(
                "Permiso de ejecución", f"¿Autorizas ejecutar la suite permitida '{target}' "
                "en un proceso Python aislado?", parent=self):
            return
        _record_kiria_action("test_authorized", test_target=target, outcome="completed")
        self.local_cancel.clear()
        self._submit(lambda: run_developer_tests(target, cancel=self.local_cancel),
                     lambda result: self._log("Pruebas locales", json.dumps(result, ensure_ascii=False, indent=2)))

    def _developer_patch(self):
        if self.busy or not local_ready():
            if not self.busy:
                self._log("Developer", "El modelo conversacional local no está disponible.")
            return
        task = simpledialog.askstring(
            "Propuesta local de código", "Describe un cambio pequeño (máximo 300 caracteres).", parent=self,
        )
        if task is None:
            return
        task = task.strip()
        if not task or len(task) > 300:
            messagebox.showerror("Propuesta local", "La tarea debe tener entre 1 y 300 caracteres.", parent=self)
            return
        task_hash = hashlib.sha256(task.encode("utf-8")).hexdigest()
        if not messagebox.askyesno(
                "Permiso de lectura", "¿Autorizas indexar fuentes Python y Markdown rastreadas "
                "en este worktree para responder a esta tarea?", parent=self):
            _record_kiria_action("read_denied", task_hash=task_hash, outcome="denied")
            return
        _record_kiria_action("read_authorized", task_hash=task_hash)
        self.local_cancel.clear()
        self._log("Tarea local · una iteración máxima", task)

        def operation():
            task_hash = hashlib.sha256(task.encode("utf-8")).hexdigest()
            _record_kiria_action("task_started", task_hash=task_hash, outcome="started")
            evidence = retrieve_project_context(task)
            _record_kiria_action(
                "context_ready", task_hash=task_hash,
                files=[item["file"] for item in evidence.get("matches", [])[:4]],
                outcome="completed" if evidence.get("matches") else "unavailable",
            )
            try:
                proposal = generate_local(task, evidence, (), self.local_cancel, mode="patch")
            except (OSError, RuntimeError, TimeoutError, ValueError, subprocess.SubprocessError):
                _record_kiria_action("task_failed", task_hash=task_hash, outcome="failed")
                raise
            if proposal is None:
                _record_kiria_action("task_cancelled", task_hash=task_hash, outcome="cancelled")
                return task, None
            _record_kiria_action(
                "proposal_ready", task_hash=task_hash, outcome="completed",
                artifact_hash=hashlib.sha256(proposal["text"].encode("utf-8")).hexdigest(),
            )
            return task, proposal["text"]

        self._submit(operation, self._review_local_patch)

    def _review_local_patch(self, result):
        task, draft = result
        if draft is None:
            self._log("Tarea local", "Cancelada antes de producir una propuesta.")
            return
        dialog = tk.Toplevel(self)
        dialog.title("Revisión de propuesta KIRIA")
        dialog.transient(self)
        dialog.geometry("900x620")
        ttk.Label(dialog, text="Propuesta local no verificada · revisa cada línea antes de aprobar.",
                  padding=8).pack(anchor="w")
        ttk.Label(dialog, text=task, wraplength=860, padding=(8, 0)).pack(anchor="w")
        preview = tk.Text(dialog, wrap="none", undo=True)
        preview.insert("1.0", draft)
        preview.pack(fill="both", expand=True, padx=8, pady=4)
        status = tk.StringVar(value="El parche aún no se ha validado.")
        ttk.Label(dialog, textvariable=status, padding=8).pack(anchor="w")

        def apply():
            patch_text = preview.get("1.0", "end-1c")
            try:
                plan = inspect_patch(patch_text, Path(__file__).parent)
            except (OSError, ValueError) as exc:
                status.set(str(exc))
                return
            target = simpledialog.askstring(
                "Prueba autorizada", "Elige la suite posterior: " + ", ".join(TEST_TARGETS),
                initialvalue="developer", parent=dialog,
            )
            if target is None:
                return
            target = target.strip().casefold()
            if target not in TEST_TARGETS:
                messagebox.showerror("Prueba autorizada", "La suite no pertenece a la lista permitida.",
                                     parent=dialog)
                return
            task_hash = hashlib.sha256(task.encode("utf-8")).hexdigest()
            if not messagebox.askyesno(
                    "Permiso de ejecución", f"¿Autorizas ejecutar la suite permitida '{target}' "
                    "en un proceso Python aislado después del cambio?", parent=dialog):
                _record_kiria_action("test_denied", task_hash=task_hash,
                              test_target=target, outcome="denied")
                return
            _record_kiria_action("test_authorized", task_hash=task_hash,
                          test_target=target)
            if not messagebox.askyesno(
                    "Permiso de escritura", "¿Autorizas modificar estos archivos?\n\n"
                    + "\n".join(plan["files"]), parent=dialog):
                _record_kiria_action("write_denied",
                    task_hash=task_hash,
                    files=plan["files"], outcome="denied",
                )
                return
            _record_kiria_action("write_authorized", task_hash=task_hash,
                          files=plan["files"])
            if not messagebox.askyesno(
                    "Permiso Git independiente", "¿Autorizas ejecutar únicamente git apply "
                    "para este diff revisado?", parent=dialog):
                _record_kiria_action("git_denied", task_hash=task_hash,
                              files=plan["files"], outcome="denied")
                return
            _record_kiria_action("git_authorized", task_hash=task_hash, files=plan["files"])
            dialog.destroy()
            self.local_cancel.clear()

            def operation():
                if self.local_cancel.is_set():
                    _record_kiria_action("task_cancelled", task_hash=task_hash,
                                  files=plan["files"], outcome="cancelled")
                    raise InterruptedError("Tarea cancelada antes de aplicar el parche.")
                _record_kiria_action("patch_apply_started", task_hash=task_hash,
                              files=plan["files"], outcome="started")
                try:
                    applied = apply_reviewed_patch(
                        patch_text, Path(__file__).parent, write_approved=True, git_approved=True,
                    )
                except (OSError, RuntimeError, ValueError, subprocess.SubprocessError):
                    _record_kiria_action("task_failed", task_hash=task_hash,
                                  files=plan["files"], outcome="failed")
                    raise
                _record_kiria_action("patch_applied", task_hash=task_hash, files=plan["files"],
                    outcome="applied", backup_id=applied["backup_id"],
                    artifact_hash=hashlib.sha256(patch_text.encode("utf-8")).hexdigest(),
                )
                _record_kiria_action("test_started", task_hash=task_hash, files=plan["files"],
                    test_target=target, outcome="started", backup_id=applied["backup_id"],
                )
                try:
                    tests = run_developer_tests(target, Path(__file__).parent, cancel=self.local_cancel)
                except (OSError, subprocess.SubprocessError, TimeoutError, InterruptedError, ValueError) as exc:
                    tests = {"target": target, "exit_code": -1, "summary": str(exc)[:1000]}
                _record_kiria_action("tests_finished", task_hash=task_hash, files=plan["files"],
                    test_target=target, outcome="passed" if tests["exit_code"] == 0 else "failed_tests",
                    backup_id=applied["backup_id"], exit_code=tests["exit_code"],
                )
                return task_hash, applied, tests

            self._submit(operation, self._finish_local_patch)

        buttons = ttk.Frame(dialog, padding=8)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Cerrar", command=dialog.destroy).pack(side="right")
        ttk.Button(buttons, text="Validar y pedir permisos…", command=apply).pack(side="right", padx=6)

    def _finish_local_patch(self, result):
        task_hash, applied, tests = result
        self._log("Parche aplicado con copia recuperable", json.dumps(applied, ensure_ascii=False))
        self._log("Resultado de la suite autorizada", json.dumps(tests, ensure_ascii=False, indent=2))
        if tests.get("exit_code") == 0:
            self._log("Resultado de la tarea", "La suite seleccionada pasó; revisa el diff y decide si conservarlo.")
            return
        if messagebox.askyesno(
                "Pruebas fallidas", "La suite no pasó. ¿Autorizas restaurar únicamente los archivos "
                "que sigan idénticos al resultado de KIRIA?", parent=self):
            backup_id = applied["backup_id"]
            _record_kiria_action("rollback_authorized", task_hash=task_hash,
                          files=applied["files"], outcome="completed", backup_id=backup_id)

            def rollback():
                report = rollback_reviewed_patch(
                    backup_id, Path(__file__).parent, rollback_approved=True,
                )
                _record_kiria_action("patch_rolled_back", task_hash=task_hash,
                              files=applied["files"], outcome="rolled_back", backup_id=backup_id)
                return report

            self._submit(
                rollback,
                lambda report: self._log("Recuperación verificada", json.dumps(report, ensure_ascii=False)),
            )

    def _save_developer_note(self, kind):
        if self.busy:
            return
        note = simpledialog.askstring("Registro local de KIRIA", f"Guardar {kind}", parent=self)
        if note is not None:
            self._submit(lambda: KiriaMemory(user_data_root() / "KIRIA" / "memory.sqlite3")
                         .save_developer_note(kind, note), lambda _: self._log("Developer", "Nota guardada."))

    def _developer_notes(self):
        if self.busy:
            return
        self._submit(lambda: KiriaMemory(user_data_root() / "KIRIA" / "memory.sqlite3").developer_notes(),
                     lambda rows: self._log("Tareas y decisiones locales", json.dumps(rows, ensure_ascii=False, indent=2)))

    def request_jobs(self):
        if not self.busy:
            self.jobs_requested = True
            self.destroy()

    def request_creation(self):
        if not self.busy:
            self.creation_requested = True
            self.destroy()

    def request_delivery(self):
        if not self.busy:
            self.delivery_requested = True
            self.destroy()

    def prepare(self):
        self.plan = None
        self.apply_button.state(["disabled"])
        try:
            nodes = self.scene.graph.nodes_geometry if self.scene is not None else ()
            self.plan = plan_scene_command(self.action.get(), self.selection, nodes, self.color.get())
        except ValueError as exc:
            self._log("Cambio sin preparar", str(exc))
            return
        scope = "avatar completo" if self.plan.action == "altura" else ", ".join(self.plan.nodes)
        self._log("Cambio preparado", f"{self.plan.action} · {scope} {self.plan.parameter}")
        self.apply_button.state(["!disabled"])

    def apply(self):
        if self.busy or self.plan is None:
            return
        plan = self.plan
        scope = "avatar completo" if plan.action == "altura" else ", ".join(plan.nodes)
        if not messagebox.askyesno(
                "Confirmar cambio", f"¿Aplicar {plan.action} {plan.parameter} a {scope}?",
                parent=self):
            return
        path = None
        if plan.action not in ("ocultar", "mostrar"):
            path = filedialog.asksaveasfilename(
                parent=self, title="Guardar versión editada del avatar", defaultextension=".glb",
                filetypes=[("GLB", "*.glb")],
            )
            if not path:
                return

        def run():
            avatar = apply_scene_plan(plan, self.scene, self.hidden)
            if path:
                write_new_glb(avatar.scene, path)
            return path, sorted(avatar.hidden), plan.action

        def finish(result):
            self.result = result
            self.destroy()

        self._submit(run, finish)
