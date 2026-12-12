"""Studio entry points for planning neural jobs and reviewing synthesized views."""

import os
import sqlite3
import tkinter as tk
from pathlib import Path
from threading import Thread
from time import perf_counter
from tkinter import filedialog, messagebox, simpledialog, ttk

from PIL import Image, ImageTk

from aethryx_identity_lock import reference_image
from aethryx_adaptive import detect_hardware
from aethryx_orchestra import (
    MODES, PHYSICAL_CAPABILITIES, REGIONS, STAGES, admission, inspect_stage, job_parameters, select_engine,
)
from aethryx_runtime import find_model, find_resource
from identity_lock_dialog import IdentityLockDialog
from studio_project import validate_settings


def open_orchestra(studio):
    from anatomical_marks_dialog import open_anatomical_marks

    dialog = tk.Toplevel(studio)
    dialog.title("Neural Orchestra")
    dialog.transient(studio)
    canvas = tk.Canvas(dialog, highlightthickness=0)
    scrollbar = ttk.Scrollbar(dialog, command=canvas.yview)
    scrollbar.pack(side="right", fill="y")
    canvas.configure(yscrollcommand=scrollbar.set)
    canvas.pack(side="left", fill="both", expand=True)
    frame = ttk.Frame(canvas, padding=12)
    canvas.create_window(0, 0, window=frame, anchor="nw")

    def fit(event):
        canvas.configure(scrollregion=canvas.bbox("all"), width=event.width,
                         height=min(event.height, int(dialog.winfo_screenheight()*.8)))

    frame.bind("<Configure>", fit)
    dialog.bind("<MouseWheel>", lambda event: canvas.yview_scroll(-int(event.delta/120), "units"))
    runtime = studio._resolve_worker_python()
    installed = {}
    for stage, (label, ram, vram, disk, seconds) in STAGES.items():
        config, missing = inspect_stage(stage, runtime)
        installed[stage] = bool(config)
        detail = (f"~{seconds} s · RAM {ram} GiB · VRAM utilizable {vram:g} GiB · disco libre {disk} GiB"
                  if config else "Falta " + ", ".join(missing))
        ttk.Label(frame, text=f"{label} · {detail}", wraplength=675).pack(anchor="w", pady=4)
    ttk.Label(frame, text=f"Perfil activo · {studio.resource_policy.mode.title()}").pack(anchor="w")
    stages_by_label = {profile[0]: stage for stage, profile in STAGES.items()}
    stages_by_label.update({"TripoSG": "triposg", "TripoSR": "triposr", "CharacterGen": "charactergen"})
    ttk.Label(frame, text="Pruebas físicas registradas · candidatos experimentales", padding=(0, 8, 0, 0)
              ).pack(anchor="w")
    for label, stage in stages_by_label.items():
        ttk.Label(frame, text=f"{label} · {PHYSICAL_CAPABILITIES[stage]}", wraplength=675).pack(anchor="w")
    selection = tk.StringVar(value=MODES[0])
    ttk.Combobox(frame, values=MODES + tuple(stages_by_label), textvariable=selection, state="readonly",
                 width=33).pack(anchor="w", pady=8)
    explanation = tk.StringVar(master=dialog)
    ttk.Label(frame, textvariable=explanation, wraplength=675).pack(anchor="w", pady=(0, 6))

    def register(region=None):
        choice = "hunyuan_shape" if region else stages_by_label.get(selection.get(), selection.get())
        if choice in MODES:
            requested = choice
            availability = {
                **installed, "triposg": bool(runtime and find_model("pretrained_weights/TripoSG/model_index.json")),
                "triposr": bool(runtime and all(Path(studio.triposr_options.get(key) or "_").exists()
                                                for key in ("source", "checkpoint", "config", "dino-config"))),
                "charactergen": bool(os.environ.get("AETHRYX_CHARACTERGEN_ROOT") or
                                     find_resource("external/charactergen-experiment")),
            }
            hardware = detect_hardware()
            policy = studio.resource_policy
            for stage in STAGES:
                availability[stage] = availability[stage] and not admission(
                    stage, policy, hardware, hardware.storage_free_gib,
                )
            # The historical full TripoSG path exceeded the Gaming allocator.
            if policy.budget_gib < 7:
                availability["triposg"] = False
            choice = select_engine(choice, availability)
            reasons = {
                MODES[0]: "Prioridad según runtime y perfil de recursos.",
                MODES[1]: "Prioriza las seis vistas revisables y el atlas de InstantMesh.",
                MODES[2]: "Prioriza TripoSR por la latencia observada en los controles.",
                MODES[3]: "Prioriza una etapa de síntesis con revisión antes del 3D.",
                MODES[4]: "Prioriza forma localizada con un recorte alfa revisado.",
            }
            engine_label = STAGES[choice][0] if choice in STAGES else choice or "sin candidato disponible"
            explanation.set(f"{requested} · {engine_label}. {reasons[requested]} Regla experimental.")
            if choice is None:
                messagebox.showinfo(dialog.title(), "Ningún candidato cumple los recursos locales y el perfil activo.",
                                    parent=dialog)
                return
        if choice == "charactergen":
            dialog.destroy()
            studio._queue_character_gen(queue_only=True)
            return
        if choice in ("triposg", "triposr"):
            register_legacy(studio, dialog, choice)
            return
        if not choice or not installed.get(choice):
            messagebox.showerror(dialog.title(), "Faltan los recursos locales de este motor.", parent=dialog)
            return
        if choice == "instantmesh_mesh":
            sheet = filedialog.askopenfilename(parent=dialog, title="Lámina InstantMesh", filetypes=[("PNG", "*.png")])
            if sheet:
                review_views(studio, sheet)
            return
        source = filedialog.askopenfilename(parent=dialog, title="Referencia o recorte con alfa revisado",
                                            filetypes=[("PNG", "*.png")])
        if source:
            queue_stage(studio, dialog, choice, source, region=region)

    ttk.Button(frame, text="Preparar trabajo…", command=register).pack(anchor="w")
    region_by_label = {label: region for region, label in REGIONS.items()}
    region_selection = tk.StringVar(master=dialog, value=REGIONS["face"])
    regional = ttk.Frame(frame)
    regional.pack(anchor="w", pady=4)
    ttk.Combobox(regional, values=tuple(region_by_label), textvariable=region_selection, state="readonly",
                 width=21).pack(side="left")
    ttk.Button(regional, text="Regenerar región con Hunyuan…",
               command=lambda: register(region_by_label[region_selection.get()])).pack(side="left", padx=(6, 0))
    ttk.Button(frame, text="Cola de componentes…", command=studio.open_component_jobs).pack(anchor="w", pady=4)
    ttk.Button(frame, text="CharacterGen…",
               command=lambda: studio._queue_character_gen(queue_only=True)).pack(anchor="w", pady=4)
    ttk.Button(frame, text="Inspeccionar bordes geométricos…",
               command=lambda: inspect_geometry(dialog)).pack(anchor="w", pady=4)
    ttk.Button(frame, text="Revisar topología de cabeza aislada…",
               command=lambda: inspect_geometry(dialog, head=True)).pack(anchor="w", pady=4)
    ttk.Button(frame, text="Reparar piso conservando el atlas…",
               command=lambda: repair_floor(studio, dialog)).pack(anchor="w", pady=4)
    neural_floor = ttk.Button(frame, text="Cerrar corte de una malla neuronal…",
                              command=lambda: repair_neural_cut(studio, dialog, neural_floor))
    neural_floor.pack(anchor="w", pady=4)
    liberation = ttk.Button(frame, text="Separar rig 617 y reducir a 100k (experimental)…",
                             command=lambda: review_liberation(studio, dialog, liberation))
    liberation.pack(anchor="w", pady=4)
    face617 = ttk.Button(frame, text="Añadir mirada y visemas a 617 de 100k…",
                         command=lambda: review_face617(studio, dialog, face617))
    face617.pack(anchor="w", pady=4)
    motion617 = ttk.Button(frame, text="Probar cadena capilar e índice 617…",
                           command=lambda: review_motion617(studio, dialog, motion617))
    motion617.pack(anchor="w", pady=4)
    ttk.Button(frame, text="Validar anclas 3D de un donante…",
               command=lambda: review_registration(dialog)).pack(anchor="w", pady=4)
    ttk.Button(frame, text="Revisar marcas anatómicas…",
               command=lambda: open_anatomical_marks(studio, dialog)).pack(anchor="w", pady=4)
    icp_review = ttk.Button(frame, text="Comparar registro anatómico con ICP…",
                            command=lambda: review_registration(dialog, studio=studio, button=icp_review))
    icp_review.pack(anchor="w", pady=4)
    ttk.Button(frame, text="Inspeccionar capas en profundidad…",
               command=lambda: inspect_geometry(dialog, depth=True)).pack(anchor="w")
    npu_mode = tk.StringVar(value="Automático")
    ttk.Combobox(frame, values=("Automático", "CPU", "NPU"), textvariable=npu_mode,
                 state="readonly", width=15).pack(anchor="w", pady=(8, 0))
    prepare = ttk.Button(frame, text="Preparar hasta 4 referencias con alfa…",
                         command=lambda: prepare_alpha(studio, dialog, prepare, npu_mode.get()))
    prepare.pack(anchor="w")


def prepare_alpha(studio, parent, button, mode):
    from aethryx_inference_backend import default_openvino_python
    from aethryx_reference import AnimeSilhouette

    sources = filedialog.askopenfilenames(parent=parent, title="Selecciona hasta cuatro referencias")
    if not sources:
        return
    if len(sources) > 4:
        messagebox.showerror("Máscara alfa", "Selecciona hasta cuatro referencias.", parent=parent)
        return
    target = filedialog.asksaveasfilename(parent=parent, title="Nueva referencia RGBA o nombre base del lote",
                                          defaultextension=".png", filetypes=[("PNG", "*.png")])
    if not target:
        return
    base = Path(target)
    outputs = [base] if len(sources) == 1 else [
        base.with_name(f"{base.stem}-{idx:02d}-{Path(source).stem}.png") for idx, source in enumerate(sources)]
    if base.suffix.lower() != ".png" or any(path.exists() for path in outputs):
        messagebox.showerror("Máscara alfa", "Elige un nombre PNG nuevo.", parent=parent)
        return
    button.state(["disabled"])

    def finish(message, error=False):
        if not button.winfo_exists():
            return
        button.state(["!disabled"])
        (messagebox.showerror if error else messagebox.showinfo)("Máscara alfa", message, parent=parent)

    def work():
        start = perf_counter()
        try:
            images = [reference_image(source)[0] for source in sources]
            segmenter = AnimeSilhouette(defer_cpu=mode == "NPU")
            segmenter.backend.mode = {"Automático": "auto", "CPU": "off", "NPU": "prefer-npu"}[mode]
            segmenter.backend.python = default_openvino_python()
            masks = segmenter.predict_many(images)
            if any(mask.getextrema() != (0, 255) for mask in masks):
                raise ValueError("Cada máscara necesita fondo y primer plano para revisión.")
            for image, mask, output in zip(images, masks, outputs):
                rgba = image.convert("RGBA")
                rgba.putalpha(mask)
                with output.open("xb") as stream:
                    rgba.save(stream, format="PNG")
            report = segmenter.backend.last_run
        except Exception as exc:
            studio.after(0, finish, str(exc), True)
        else:
            elapsed = perf_counter() - start
            summary = f"{len(images)} vistas · {report.get('device')} · {elapsed:.2f} s totales\n{report.get('npu_status')}"
            if report.get("npu_status") == "verified":
                summary += (f"\nPreparación NPU {report['compile_seconds']:.3f} s"
                            f" · primera inferencia {report['first_seconds']:.3f} s")
            studio.after(0, studio.append_log, f"ISNet · {summary}")
            studio.after(0, finish, summary + "\nRevisa el alfa antes de generar.")

    Thread(target=work, daemon=True).start()


def register_legacy(studio, parent, engine):
    source = filedialog.askopenfilename(parent=parent, title="Referencia o recorte",
                                        filetypes=[("Imágenes", "*.png *.jpg *.jpeg *.webp")])
    if not source:
        return
    output = filedialog.asksaveasfilename(parent=parent, title="Nombre base para las variantes",
                                          defaultextension=".glb", filetypes=[("GLB", "*.glb")])
    if not output:
        return
    options = {}
    if engine == "triposr":
        if not all(studio.triposr_options.get(key) for key in ("source", "checkpoint", "config", "dino-config")):
            messagebox.showerror("TripoSR", "Configura los recursos locales de TripoSR en Studio.", parent=parent)
            return
        resolution = simpledialog.askinteger("TripoSR", "Resolución: 96, 128, 192 o 256",
                                              initialvalue=128, parent=parent)
        if resolution not in (96, 128, 192, 256):
            return
        options = {**studio.triposr_options, "resolution": resolution}
    try:
        settings = {key: getattr(studio, key).get() for key in ("steps", "faces", "seed", "guidance")}
        validate_settings(**settings)
        if Path(output).suffix.lower() != ".glb":
            raise ValueError("La ruta de salida necesita la extensión GLB.")
        data = {"engine": engine, "orchestra": True, "image": source, "output": output,
                "settings": settings, "references": [], "engine_options": options}
        studio.open_component_jobs()
        studio.component_jobs.add(engine, data)
        studio.jobs_dialog.refresh()
    except (OSError, ValueError, sqlite3.Error, tk.TclError) as exc:
        messagebox.showerror("Neural Orchestra", str(exc), parent=parent)


def review_registration(parent, *, studio=None, button=None):
    from aethryx_modular_alignment import save_icp_review, save_registration_review, summarize_icp_review

    selected = []
    for title, extension in (("GLB donante", ".glb"), ("GLB de destino", ".glb"),
                             ("Anclas 3D revisadas", ".json")):
        path = filedialog.askopenfilename(parent=parent, title=title, filetypes=[(extension, f"*{extension}")])
        if not path:
            return
        selected.append(path)
    output = filedialog.asksaveasfilename(parent=parent, title="Guardar informe de registro",
                                          defaultextension=".json", filetypes=[("JSON", "*.json")])
    if not output:
        return
    if studio is not None:
        button.state(["disabled"])

        def finish(summary, error):
            if not parent.winfo_exists():
                return
            button.state(["!disabled"])
            if error:
                messagebox.showerror("Registro anatómico", error, parent=parent)
                return
            studio.last_anatomical_review = summary
            status = "Rechazado" if summary["blocked"] else "Requiere revisión visual"
            messagebox.showinfo("Registro anatómico",
                                f"Similitud {summary['similarity_error']:.2%} · "
                                f"ICP {summary['icp_error']:.2%}\n"
                                f"{status}. {summary['recommendation']}", parent=parent)

        def work():
            try:
                report = save_icp_review(*selected, output)
                summary = summarize_icp_review(report)
            except Exception as exc:
                studio.after(0, finish, None, str(exc))
            else:
                studio.after(0, finish, summary, None)

        Thread(target=work, daemon=True).start()
        return
    try:
        report = save_registration_review(*selected, output)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        messagebox.showerror("Registro anatómico", str(exc), parent=parent)
        return
    blockers = {"spatial_mismatch": "desajuste espacial", "missing_donor_uv": "donante sin UV válidas",
                "landmark_off_surface": "ancla fuera de superficie"}
    summary = ", ".join(blockers[key] for key in report["blockers"]) or "requiere revisión visual"
    messagebox.showinfo("Registro anatómico",
                        f"Error de ajuste {report['fit_error']:.2%} · control independiente "
                        f"{report['holdout_error']:.2%}\nResultado · {summary}", parent=parent)


def review_motion617(studio, parent, button):
    from scripts.liberation_motion import motion
    from scripts.liberation_seams import transition, compare_poses

    def process(source, output):
        intermediate = Path(output).with_suffix(".chain.glb")
        before = motion(source, intermediate)
        after = transition(intermediate, output)
        return compare_poses(before, after)

    _review_copy(studio, parent, button, "Copia facial 617", process)


def review_face617(studio, parent, button):
    from scripts.liberation_face import facial

    def process(source, output):
        report = facial(source, output)
        return (f"19 controles y dos iris experimentales. Máximo de caras autointersectadas "
                f"en expresiones individuales: {max(report['intersections'].values())}. "
                "La boca sigue cerrada y falta validar el contacto de párpados.")

    _review_copy(studio, parent, button, "Copia 617 reducida a 100k", process)


def review_liberation(studio, parent, button):
    from aethryx_liberation import split
    from scripts.liberation_budget import reduce_rig

    def process(source, output):
        modular = Path(output).with_suffix(".modular.glb")
        split(source, modular)
        report = reduce_rig(modular, output)
        return (f"{report['after']['faces']} caras. Revisa cabello, falda y botas en el visor. "
                "Los cortes pueden abrirse en pose. Solo investigación.")

    _review_copy(studio, parent, button, "Rig neuronal verificado 617", process)


def repair_neural_cut(studio, parent, button):
    from scripts.repair_neural_floor import repair_neural_floor

    def process(source, output):
        result = repair_neural_floor(source, output)
        return f"{result['added_faces']} caras de cierre. Revisa la copia en el visor."

    _review_copy(studio, parent, button, "Superficie neuronal sin textura", process)


def _review_copy(studio, parent, button, title, process):

    if not studio._workspace_available():
        return
    types = [("Malla GLB", "*.glb")]
    source = filedialog.askopenfilename(parent=parent, title=title, filetypes=types)
    if not source:
        return
    output = filedialog.asksaveasfilename(parent=parent, title="Copia de revisión",
                                         defaultextension=".glb", filetypes=types)
    if not output:
        return
    button.state(["disabled"])

    def finish(result, error):
        if not parent.winfo_exists():
            return
        button.state(["!disabled"])
        if error:
            messagebox.showerror(title, error, parent=parent)
            return
        studio.load_model(output)
        if isinstance(result, dict):
            studio.last_liberation_review = result
            result = result["recommendation"]
        messagebox.showinfo(title, result, parent=parent)

    def work():
        try:
            result = process(source, output)
        except Exception as exc:
            studio.after(0, finish, None, str(exc))
        else:
            studio.after(0, finish, result, None)

    Thread(target=work, daemon=True).start()


def repair_floor(studio, parent):
    from scripts.attach_floor_extension import attach_floor_extension

    if not studio._workspace_available():
        return
    filetypes = [("Malla GLB", "*.glb")]
    atlas = filedialog.askopenfilename(parent=parent, title="Malla original con atlas UV", filetypes=filetypes)
    if not atlas:
        return
    extended = filedialog.askopenfilename(parent=parent, title="Extracción inferior con color por vértice",
                                          filetypes=filetypes)
    if not extended:
        return
    output = filedialog.asksaveasfilename(parent=parent, title="Guardar copia con piso reparado",
                                          filetypes=filetypes, defaultextension=".glb")
    if not output:
        return
    try:
        result = attach_floor_extension(Path(atlas), Path(extended), Path(output))
    except (OSError, ValueError) as exc:
        messagebox.showerror("Reparar piso", str(exc), parent=parent)
        return
    messagebox.showinfo("Reparar piso",
                        f"Copia guardada con {result['added_floor_faces']} caras nuevas y el atlas original. "
                        "Revisa el parche y los materiales en el visor.",
                        parent=parent)
    studio.load_model(output)


def inspect_geometry(parent, *, depth=False, head=False):
    import json
    from aethryx_geometry_recovery import _world_mesh_from_path, review_boundary_groups
    from scripts.review_depth_layers import compare_depth_layers

    paths = filedialog.askopenfilenames(parent=parent, filetypes=[("Mallas GLB", "*.glb")],
                                        title=("Dos volúmenes aislados" if depth else
                                               "Candidato de cabeza estático y aislado" if head else "Una malla GLB"))
    if not paths:
        return
    try:
        if len(paths) != (2 if depth else 1):
            raise ValueError("Selecciona dos volúmenes." if depth else "Selecciona una malla.")
        if depth:
            axis = simpledialog.askstring("Profundidad", "Eje de observación (x, y, z)",
                                          initialvalue="z", parent=parent)
            if axis is None:
                return
            if axis.strip().lower() not in ("x", "y", "z"):
                raise ValueError("Elige x, y o z.")
            report = compare_depth_layers([_world_mesh_from_path(path) for path in paths],
                                          "xyz".index(axis.strip().lower()))
        elif head:
            from face_quality import screen_head
            report = screen_head(paths[0])
            report["scope"] = "Cribado experimental de topología. Requiere revisión visual y anatómica."
        else:
            report = review_boundary_groups(paths[0])
    except (OSError, ValueError) as exc:
        messagebox.showerror("Inspección geométrica", str(exc), parent=parent)
        return
    window = tk.Toplevel(parent)
    window.title("Inspección geométrica")
    text = tk.Text(window, width=75, height=25)
    text.pack(fill="both", expand=True)
    text.insert("1.0", json.dumps(report, ensure_ascii=False, indent=2))
    text.configure(state="disabled")


def queue_stage(studio, parent, stage, source, *, digest=None, original_sha256=None, region=None):
    default = 8 if stage == "hunyuan_shape" else 30
    steps = default
    resolution = 128
    atlas = False
    if stage != "instantmesh_mesh":
        steps = simpledialog.askinteger("Calidad", "Pasos de difusión", parent=parent, initialvalue=default,
                                         minvalue=1, maxvalue=50 if stage == "hunyuan_shape" else 150)
        if steps is None:
            return
    if stage != "instantmesh_views":
        resolution = simpledialog.askinteger("Resolución", "Resolución de extracción: 96, 128, 192 o 256",
                                              parent=parent, initialvalue=128)
        if resolution is None:
            return
        if resolution not in (96, 128, 192, 256):
            messagebox.showerror("Resolución", "Elige 96, 128, 192 o 256.", parent=parent)
            return
    if stage == "instantmesh_mesh":
        atlas = messagebox.askyesno("Materiales", "¿Generar atlas UV de 1.024²?", parent=parent)
    try:
        data = job_parameters(stage, source, resolution=resolution, steps=steps, atlas=atlas,
                              accepted_views=digest, region=region)
        if original_sha256 is not None:
            data["original_sha256"] = original_sha256
        studio.open_component_jobs()
        label = STAGES[stage][0] if region is None else f"{STAGES[stage][0]} · {REGIONS[region]}"
        studio.component_jobs.add(label, data)
        studio.jobs_dialog.refresh()
    except (OSError, ValueError, sqlite3.Error) as exc:
        messagebox.showerror("Neural Orchestra", str(exc), parent=parent)


def review_views(studio, path):
    try:
        image, digest = reference_image(path)
        if image.size != (640, 960):
            raise ValueError("Se requiere la lámina InstantMesh de 640 × 960.")
    except (OSError, ValueError) as exc:
        messagebox.showerror("Identidad de referencia", str(exc), parent=studio)
        return
    window = tk.Toplevel(studio)
    window.title("Identidad de referencia · seis vistas sintetizadas")
    ttk.Label(window, text="Compara cada perspectiva con el original y marca las seis vistas aceptables.",
              padding=8).grid(row=0, column=0, columnspan=2, sticky="w")
    flags = [tk.BooleanVar(master=window) for _ in range(6)]
    original_reference = None
    window.photos = []
    for index, flag in enumerate(flags):
        row, column = divmod(index, 2)
        tile = image.crop((column * 320, row * 320, (column + 1) * 320, (row + 1) * 320))
        tile.thumbnail((165, 165))
        photo = ImageTk.PhotoImage(tile, master=window)
        window.photos.append(photo)
        view = ttk.Frame(window, padding=4)
        view.grid(row=row + 1, column=column)
        ttk.Label(view, image=photo).pack()
        ttk.Checkbutton(view, text=f"Vista {index + 1} aceptada", variable=flag).pack()

    def compare():
        IdentityLockDialog(window, image, digest, kind="Sintetizada")

    def annotate_original():
        if original_reference is None:
            messagebox.showinfo(window.title(), "Selecciona primero la referencia original.", parent=window)
            return
        IdentityLockDialog(window, *original_reference, comparison_path=path)

    def original():
        nonlocal original_reference
        source = filedialog.askopenfilename(parent=window, title="Referencia original",
                                            filetypes=[("Imágenes", "*.png *.jpg *.jpeg *.webp")])
        if source:
            try:
                reference, source_digest = reference_image(source)
                if source_digest == digest:
                    raise ValueError("Selecciona la imagen original de la que proceden las vistas.")
            except (OSError, ValueError) as exc:
                messagebox.showerror(window.title(), str(exc), parent=window)
                return
            if studio.open_visual_comparison((source, path)):
                original_reference = reference, source_digest
                for flag in flags:
                    flag.set(False)

    def accept():
        if original_reference is None or not all(flag.get() for flag in flags):
            messagebox.showinfo(window.title(), "Selecciona el original y confirma las seis vistas.",
                                parent=window)
            return
        queue_stage(studio, window, "instantmesh_mesh", path, digest=digest,
                    original_sha256=original_reference[1])

    ttk.Button(window, text="Comparar con original…",
               command=original).grid(row=4, column=0)
    ttk.Button(window, text="Anotar lámina…", command=compare).grid(row=4, column=1)
    ttk.Button(window, text="Anotar original y comparar…", command=annotate_original).grid(
        row=5, column=0, columnspan=2, pady=4)
    ttk.Button(window, text="Encolar reconstrucción…", command=accept).grid(
        row=6, column=0, columnspan=2, pady=8)
