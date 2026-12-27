import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
import traceback
from time import monotonic
from uuid import uuid4
from collections import deque
from queue import Empty, Queue
from tkinter import colorchooser, filedialog, messagebox, simpledialog, ttk

import numpy as np
import trimesh
from PIL import Image, ImageTk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

from character_sheet import (
    REVIEW_REFERENCE_LABELS,
    REFERENCE_VIEW_LABELS,
    crop_reference,
    generation_reference,
    validate_reference_regions,
)
from character_sheet_dialog import CharacterSheetDialog
from anatomy_dialog import AnatomyDialog
from aethryx_modular import BODY, visible_body_faces
from modular_dialog import ComponentDialog
from kiria_dialog import KiriaDialog
from aethryx_jobs import ComponentJobs
from aethryx_blender import export_with_blender, find_blender
from aethryx_reference import classify_reference_set
from aethryx_workers import terminate_worker
from aethryx_sentinel import set_capture_enabled, sentinel_directory
from aethryx_feedback import (CATEGORIES, FINDINGS, REPORT_PRIORITIES, RESOLUTION_STATES, LocalFeedback,
                             classify_worker_error)
from aethryx_delivery import DELIVERY_PROFILES, DELIVERY_STAGES, DeliveryCancelled, build_reviewed_delivery
from aethryx_unity import import_in_isolated_unity
from aethryx_generation import ENGINES, TRIPOSR_FILES, choose_engine, generation_command, save_engine_settings
from jobs_dialog import JobsDialog
from identity_lock_dialog import open_identity_lock
from aethryx_orchestra import STAGES, admission, inspect_stage, missing_dependencies, run_stage
from orchestra_dialog import open_orchestra
from eye_review_dialog import open_eye_review
from aethryx_analytics import open_analytics
from uv_review_dialog import open_uv_review
from studio_project import (
    validate_settings, validate_glb, validate_finite_json, save_project, load_project, newer_recovery, recovery_path,
    unsaved_recovery_directory, unsaved_recovery_path,
    generation_recovery_directory, generation_recovery_path,
)
from aethryx_engines import engine_catalog, prepare_character_alpha
from aethryx_tools import analyze_project_diagnostics, execute_tool, tool_catalog
from aethryx_viewer import viewer_catalog
from aethryx_adaptive import (RESOURCE_PRESETS, ResourcePolicy, adaptive_plan_dict, build_adaptive_plan,
                              sample_generation_resources)
from aethryx_avatar import (
    analyze_mesh_symmetry,
    build_avatar_scene_graph,
    export_disconnected_components,
    prepare_autorig_candidate,
    repair_mesh_copy,
    retopologize_mesh_copy,
    split_disconnected_components,
    transform_scene_object,
)
from aethryx_oneclick import OneClickCancelled, create_mesh_project, run_automatic_avatar, run_neural_avatar
from aethryx_neural_review import REVIEW_LABELS, suggest_body_candidate
from aethryx_charactergen import (CharacterGenCancelled, fingerprint, latest_resource_evidence,
                                 run_character_gen, verified_native_orientation)
from aethryx_rig import PosePreview, demo_rotations, export_rigged_avatar
from aethryx_bridge import inspect_avatar_glb

from aethryx_runtime import (
    diagnose_installed_environment,
    find_model,
    find_resource,
    heavy_resources_root,
    install_optional_backend,
    plan_optional_backend_install,
    resolve_generation_python,
    set_heavy_resources_root,
    set_runtime_python,
    user_data_root,
    validate_python_runtime,
    worker_cwd,
    worker_environment,
)
from aethryx_model_weights import ModelWeightsError, missing_model_weights
from studio_metadata import (
    ASSISTANT_NAME,
    ENGINE_NAME,
    PRODUCT_NAME,
    TAGLINE,
    VERSION_LABEL,
    WORKING_BRAND,
)


ROOT = os.path.dirname(os.path.abspath(__file__))
FROZEN = getattr(sys, "frozen", False)
PYTHON = resolve_generation_python()
README_PATH = str(find_resource("README.md") or os.path.join(ROOT, "README.md"))
ACCENT = "#ef7dc5"
CYAN = "#83dff2"
GOLD = "#d6b766"
BG = "#10101c"
PANEL = "#1b1a2b"
TEXT = "#edf0f7"
MUTED = "#9ba7bb"
SUPPORTED_IMAGES = (".png", ".jpg", ".jpeg", ".webp", ".bmp")
SUPPORTED_MODELS = (".glb", ".gltf", ".obj", ".stl", ".ply")
MAX_PREVIEW_FACES = 8000
MAX_LOG_LINES = 500


class AethryxStudio(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(PRODUCT_NAME)
        self.geometry("1420x920")
        self.minsize(1120, 760)
        self.configure(background=BG)

        default_image = find_resource("assets/example_data/niki_divine.png") or os.path.join(
            ROOT, "assets", "example_data", "niki_divine.png"
        )
        default_output = (
            str(user_data_root() / "Exports" / "output.glb")
            if FROZEN
            else os.path.join(ROOT, "output.glb")
        )
        self.image_path = tk.StringVar(value="")
        self.output_path = tk.StringVar(value="")
        self.steps = tk.IntVar(value=50)
        self.faces = tk.IntVar(value=-1)
        self.seed = tk.IntVar(value=42)
        self.guidance = tk.DoubleVar(value=7.0)
        self.oneclick_profile = tk.StringVar(value="Studio Quality")
        self.oneclick_mode = tk.StringVar(value='Automático')
        self.oneclick_status = tk.StringVar(value="Listo")
        self.oneclick_resources = tk.StringVar()
        self.oneclick_images = ()
        self.oneclick_result = None
        self.oneclick_workfolder = None
        self.project_path = None
        self._unsaved_recovery = unsaved_recovery_path()
        self._recovery_signature = None
        self.reference_regions = []
        self.anatomy_setup = None
        self.avatar_nodes = build_avatar_scene_graph()
        self.generation_active = False
        self.generation_recovery = None
        self.component_jobs = None
        self.jobs_dialog = None
        self.active_component_job = None
        self.engine_probe_active = False
        self.regional_review = []
        self.engine_settings_path = generation_recovery_directory() / "engines.json"
        try:
            config = json.loads(self.engine_settings_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            config = {}
        if not isinstance(config, dict):
            config = {}
        modes = {"off", "auto", "prefer-npu"}
        mode = config.get("npu_mode", os.environ.get("AETHRYX_NPU_MODE", "prefer-npu"))
        self.npu_mode = tk.StringVar(value=mode if isinstance(mode, str) and mode in modes else "prefer-npu")
        os.environ["AETHRYX_NPU_MODE"] = self.npu_mode.get()
        from aethryx_inference_backend import default_openvino_python
        interpreter = default_openvino_python()
        if interpreter:
            os.environ.setdefault("AETHRYX_OPENVINO_PYTHON", str(interpreter))
        self.resource_policy = RESOURCE_PRESETS['equilibrado']
        os.environ["AETHRYX_PERFORMANCE_MODE"] = self.resource_policy.mode
        self.resource_profile_label = tk.StringVar(value=self.resource_policy.mode.capitalize())
        preference = config.get("preference")
        self.engine = tk.StringVar(value=preference if preference in ENGINES else "triposg")
        options = config.get("triposr")
        self.triposr_options = options if isinstance(options, dict) else {}
        self.model_loading = False
        self.scene_history = []
        self.scene_future = []
        self.projection = tk.StringVar(value="persp")
        self.display_mode = tk.StringVar(value="solid")
        self.selection_mode = tk.StringVar(value="object")
        self.grid_visible = tk.BooleanVar(value=False)

        self.preview_image = None
        self.loaded_scene = None
        self.current_model_path = None
        self.model_parts = []
        self.model_stats = {}
        self.mesh_artists = []
        self.tree_to_part = {}
        self.part_to_tree = {}
        self.load_request_id = 0
        self.generation_process = None
        self.cancel_event = None
        self.log_line_count = 0

        self._configure_styles()
        self._build_menu()
        self._build_ui()
        if os.name == "nt":
            self.bind("<Map>", self._map_image_drop, add="+")
        self.protocol("WM_DELETE_WINDOW", self.close_window)
        self.bind("<Control-n>", lambda event: self.new_project())
        self.bind("<Control-o>", lambda event: self.open_project())
        self.bind("<Control-s>", lambda event: self.save_current_project())
        self.bind("<Control-z>", lambda event: self.undo_scene_change())
        self.bind("<Control-y>", lambda event: self.redo_scene_change())
        self._load_reference_preview()
        self._refresh_system_status()
        self._recovery_signature = self._project_signature(self._project_fields())
        self.after(45000, self._auto_recovery)

        # Empty workspace at startup.

    def _configure_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        self.option_add("*TCombobox*Listbox.background", PANEL)
        self.option_add("*TCombobox*Listbox.foreground", TEXT)
        self.option_add("*TCombobox*Listbox.selectBackground", "#6840a8")
        self.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")
        self.option_add("*Toplevel.background", BG)
        style.map("Treeview", background=[("selected", "#6840a8")],
                  foreground=[("selected", "#ffffff")])
        style.configure(".", font=("Segoe UI", 10), background=BG, foreground=TEXT)
        style.configure("TFrame", background=BG)
        style.configure("Panel.TFrame", background=PANEL)
        style.configure("TLabel", background=BG, foreground=TEXT)
        style.configure("Panel.TLabel", background=PANEL, foreground=TEXT)
        style.configure("Muted.TLabel", background=PANEL, foreground=MUTED)
        style.configure("Title.TLabel", background=BG, foreground=TEXT, font=("Segoe UI", 20, "bold"))
        style.configure("Brand.TLabel", background=BG, foreground=ACCENT, font=("Segoe UI", 10, "bold"))
        style.configure("Section.TLabel", background=PANEL, foreground=CYAN, font=("Segoe UI", 11, "bold"))
        style.configure(
            "Accent.TButton",
            background=ACCENT,
            foreground="#11141b",
            font=("Segoe UI", 10, "bold"),
            padding=(12, 8),
        )
        style.map("Accent.TButton", background=[("active", "#ff5aa9"), ("disabled", "#55515b")])
        style.configure(
            "Hero.TButton",
            background=ACCENT,
            foreground="#11141b",
            font=("Segoe UI", 14, "bold"),
            padding=(18, 14),
        )
        style.map("Hero.TButton", background=[("active", "#ff5aa9"), ("disabled", "#55515b")])
        style.configure("TButton", background="#293140", foreground=TEXT, padding=(8, 6))
        style.map("TButton", background=[("active", "#3a4659")])
        style.configure("TEntry", fieldbackground="#202633", foreground=TEXT, insertcolor=TEXT)
        style.configure("TSpinbox", fieldbackground="#202633", foreground=TEXT)
        style.configure("TCombobox", fieldbackground="#202633", foreground=TEXT)
        style.configure(
            "Treeview",
            background="#151a23",
            foreground=TEXT,
            fieldbackground="#151a23",
            rowheight=27,
        )
        style.map("Treeview", background=[("selected", "#5a2443")], foreground=[("selected", TEXT)])
        style.configure("Treeview.Heading", background="#252d3b", foreground=TEXT)
        style.configure(
            "Horizontal.TProgressbar",
            background=ACCENT,
            troughcolor="#252d3b",
            bordercolor="#252d3b",
        )

        # DIVINE_ATELIER_UI_0142
        style = ttk.Style(self)

        surface = "#29283f"
        hover = "#413860"
        border = "#3a3654"
        accent = "#8051d5"
        disabled = "#778195"

        style.configure(
            ".", font=("Segoe UI", 10),
            background=BG, foreground=TEXT,
            bordercolor=border,
            lightcolor=border,
            darkcolor=border,
            focuscolor=CYAN
        )

        style.configure(
            "TButton",
            background=surface,
            foreground=TEXT,
            borderwidth=1,
            relief="flat",
            padding=(9, 6)
        )

        style.map(
            "TButton",
            background=[
                ("disabled", PANEL),
                ("pressed", "#4b3650"),
                ("active", hover)
            ],
            foreground=[
                ("disabled", disabled),
                ("active", TEXT)
            ]
        )

        for name in ("Accent.TButton", "Hero.TButton"):
            style.configure(
                name,
                background=accent,
                foreground="#ffffff",
                bordercolor=accent,
                lightcolor=accent,
                darkcolor=accent,
                borderwidth=0,
                relief="flat",
                padding=(14, 10),
                font=("Segoe UI", 11, "bold")
            )

            style.map(
                name,
                background=[
                    ("disabled", surface),
                    ("pressed", "#a82c70"),
                    ("active", "#e95ca8")
                ],
                foreground=[
                    ("disabled", disabled),
                    ("active", "#ffffff")
                ]
            )

        style.configure(
            "Title.TLabel",
            font=("Segoe UI", 18, "bold"),
            foreground=TEXT
        )

        style.configure(
            "Section.TLabel",
            font=("Segoe UI", 10, "bold"),
            foreground=CYAN
        )

        for name in ("TEntry", "TSpinbox", "TCombobox"):
            style.configure(
                name,
                background=surface,
                fieldbackground=surface,
                foreground=TEXT,
                bordercolor=border,
                lightcolor=border,
                darkcolor=border,
                arrowcolor=CYAN,
                padding=5
            )

            style.map(
                name,
                fieldbackground=[
                    ("disabled", PANEL),
                    ("readonly", surface)
                ],
                foreground=[
                    ("disabled", disabled),
                    ("readonly", TEXT)
                ],
                selectbackground=[("readonly", surface)],
                selectforeground=[("readonly", TEXT)],
                bordercolor=[("focus", CYAN)]
            )

        self.option_add("*TCombobox*Listbox.background", surface)
        self.option_add("*TCombobox*Listbox.foreground", TEXT)
        self.option_add("*TCombobox*Listbox.selectBackground", accent)
        self.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")

        style.configure(
            "Treeview",
            background=surface,
            fieldbackground=surface,
            foreground=TEXT,
            borderwidth=0,
            rowheight=28
        )

        style.map(
            "Treeview",
            background=[("selected", "#59304e")],
            foreground=[("selected", "#ffffff")]
        )

        style.configure(
            "Treeview.Heading",
            background=PANEL,
            foreground=CYAN,
            relief="flat"
        )

        style.configure(
            "TCheckbutton",
            background=PANEL,
            foreground=TEXT
        )

        style.configure(
            "Horizontal.TProgressbar",
            background=accent,
            troughcolor=surface,
            borderwidth=0
        )

        for name in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
            style.configure(
                name,
                background=hover,
                troughcolor=PANEL,
                arrowcolor=MUTED,
                borderwidth=0
            )


    def _build_menu(self):
        menu_colors = {
            "bg": PANEL,
            "fg": TEXT,
            "activebackground": "#3a2637",
            "activeforeground": TEXT,
            "disabledforeground": "#667080",
            "tearoff": False,
        }
        self.main_menu = tk.Menu(self, **menu_colors)
        self.config(menu=self.main_menu)

        file_menu = tk.Menu(self.main_menu, **menu_colors)
        file_menu.add_command(label="Nuevo proyecto (.aeth)", accelerator="Ctrl+N", command=self.new_project)
        file_menu.add_command(label="Abrir proyecto...", accelerator="Ctrl+O", command=self.open_project)
        file_menu.add_command(label="Recuperar sesión sin guardar…", command=self.recover_unsaved_session)
        file_menu.add_command(label="Recuperar generación TripoSG…", command=self.recover_generation)
        file_menu.add_command(label="Cola de componentes…", command=self.open_component_jobs)
        file_menu.add_command(label="Neural Orchestra…", command=lambda: open_orchestra(self))
        file_menu.add_command(label="Estadísticas locales de trabajos…", command=lambda: open_analytics(self))
        bridge = tk.Menu(file_menu, **menu_colors)
        file_menu.add_cascade(label="Blender", menu=bridge)
        for title, action in (
            ("Instalación y versión", self.blender_info),
            ("Texture Forge · Niki PC", lambda: self.queue_texture_forge("PC")),
            ("Texture Forge · Niki Showcase", lambda: self.queue_texture_forge("Showcase")),
            ("Optimizar avatar GLB para Mobile/Quest", self.queue_mobile_avatar),
            ("Texture Forge · revisar en Unity oficial", self.review_texture_forge),
            ("Elegir ejecutable para esta sesión…", lambda: self.blender_info(True)),
            ("Analizar y exportar copia…", lambda: self.queue_blender_export(False)),
            ("Reparación conservadora y exportación…", lambda: self.queue_blender_export(True)),
            ("Optimización opcional de atlas…", self.reduce_atlas_faces),
            ("Ver informe comparativo…", lambda: self.open_bridge_file(False)),
            ("Edición avanzada en Blender…", lambda: self.open_bridge_file(True)),
            ("Unity · probar FBX en proyecto nuevo", self.review_blender_fbx)):
            bridge.add_command(label=title, command=action)
        file_menu.add_command(label="Crear avatar desde imagen…", command=self.create_avatar_from_image)
        file_menu.add_command(label="GENERAR AVATAR PARA UNITY", command=self.generate_avatar_unity)
        file_menu.add_command(label="Preparar avatar desde proyecto revisado…", command=self.build_avatar_delivery)
        file_menu.add_command(label="Configurar TripoSR…", command=self.configure_triposr)
        file_menu.add_command(label="Carpeta de recursos pesados…", command=self.configure_heavy_resources)
        file_menu.add_command(label="Configurar Python de generación…", command=self.configure_external_runtime)
        file_menu.add_command(label="Instalar backend opcional…", command=self.install_optional_backend_ui)
        file_menu.add_command(label="Perfil de recursos…", command=self.configure_resources)
        npu_menu = tk.Menu(file_menu, tearoff=False)
        for label, mode in (("Automática", "auto"), ("Preferir NPU", "prefer-npu"),
                            ("Desactivada", "off")):
            npu_menu.add_radiobutton(label=label, value=mode, variable=self.npu_mode,
                                     command=self._apply_npu_mode)
        file_menu.add_cascade(label="NPU para segmentación", menu=npu_menu)
        file_menu.add_command(label="Guardar proyecto", accelerator="Ctrl+S", command=self.save_current_project)
        file_menu.add_command(label="Guardar proyecto como...", command=lambda: self.save_current_project(True))
        file_menu.add_separator()
        file_menu.add_command(label="Importar imagen de referencia...", command=self.choose_image)
        file_menu.add_command(label="Importar malla 3D...", command=self.choose_model)
        file_menu.add_command(label="Exportar escena original como GLB...", command=self.export_model)
        file_menu.add_command(label="Archivos recientes - proximo", state="disabled")
        file_menu.add_separator()
        file_menu.add_command(label="Salir", command=self.close_window)
        self.main_menu.add_cascade(label="Archivo", menu=file_menu)

        edit_menu = tk.Menu(self.main_menu, **menu_colors)
        edit_menu.add_command(label="Deshacer escena", accelerator="Ctrl+Z", command=self.undo_scene_change)
        edit_menu.add_command(label="Rehacer escena", accelerator="Ctrl+Y", command=self.redo_scene_change)
        edit_menu.add_command(label="Transformar objeto seleccionado...", command=self.transform_selected_object)
        edit_menu.add_separator()
        for label in ("Duplicar objeto - proximo", "Eliminar objeto - proximo", "Preferencias - proximo"):
            edit_menu.add_command(label=label, state="disabled")
        self.main_menu.add_cascade(label="Editar", menu=edit_menu)

        select_menu = tk.Menu(self.main_menu, **menu_colors)
        select_menu.add_command(label="Seleccionar todo", command=self.select_all_objects)
        select_menu.add_command(label="Deseleccionar todo", command=self.deselect_all_objects)
        select_menu.add_command(label="Invertir seleccion", command=self.invert_object_selection)
        select_menu.add_separator()
        select_menu.add_radiobutton(label="Modo objeto", value="object", variable=self.selection_mode)
        for label in ("Modo vertices - proximo", "Modo aristas - proximo", "Modo caras - proximo"):
            select_menu.add_command(label=label, state="disabled")
        self.main_menu.add_cascade(label="Seleccionar", menu=select_menu)

        view_menu = tk.Menu(self.main_menu, **menu_colors)
        for label, camera in (
            ("Frontal", "front"),
            ("Lateral", "side"),
            ("Trasera", "back"),
            ("Superior", "top"),
        ):
            view_menu.add_command(label=label, command=lambda name=camera: self.set_camera(name))
        view_menu.add_command(label="Encuadrar todo", command=self.frame_model)
        view_menu.add_command(label="Abrir visor PyVista/VTK...", command=self.open_pyvista_viewer)
        view_menu.add_separator()
        view_menu.add_radiobutton(
            label="Perspectiva",
            variable=self.projection,
            value="persp",
            command=self.apply_view_settings,
        )
        view_menu.add_radiobutton(
            label="Ortografica",
            variable=self.projection,
            value="ortho",
            command=self.apply_view_settings,
        )
        view_menu.add_checkbutton(
            label="Rejilla",
            variable=self.grid_visible,
            command=self.apply_view_settings,
        )
        view_menu.add_separator()
        view_menu.add_radiobutton(
            label="Solido",
            variable=self.display_mode,
            value="solid",
            command=self.apply_display_mode,
        )
        view_menu.add_radiobutton(
            label="Estructura alambre",
            variable=self.display_mode,
            value="wireframe",
            command=self.apply_display_mode,
        )
        view_menu.add_command(label="Materiales / texturas - proximo", state="disabled")
        view_menu.add_command(label="Huesos - proximo", state="disabled")
        self.main_menu.add_cascade(label="Vista", menu=view_menu)

        image_menu = tk.Menu(self.main_menu, **menu_colors)
        image_menu.add_command(label="Cargar referencia...", command=self.choose_image)
        image_menu.add_command(label="Analizar hoja de personaje...", command=self.analyze_character_sheet)
        image_menu.add_command(label="Reference Vision · máscaras y perfil...", command=self.reference_vision)
        image_menu.add_command(label="Neural Reconstruction · CharacterGen…",
                               command=lambda: self._workspace_available() and self._queue_character_gen())
        image_menu.add_command(label="Adaptive Anatomy · secciones revisadas…", command=self.fit_sections)
        image_menu.add_command(label="Artistic Master · abrir en Blender…", command=self.inspect_master)
        image_menu.add_command(label="Comparar evidencia visual…", command=self.open_visual_comparison)
        image_menu.add_command(label="Identidad de referencia…", command=lambda: open_identity_lock(self))
        image_menu.add_command(label="Generar malla 3D", command=self.generate)
        for label in ("Recortar - proximo", "Quitar fondo - proximo", "Resolucion de salida - proximo"):
            image_menu.add_command(label=label, state="disabled")
        image_menu.add_command(label="Reconstrucción anatómica multivista…", command=self.reconstruct_anatomy)
        self.main_menu.add_cascade(label="Imagen", menu=image_menu)

        scene_menu = tk.Menu(self.main_menu, **menu_colors)
        scene_menu.add_command(label="Alternar visibilidad seleccionada", command=self.toggle_selected_visibility)
        scene_menu.add_command(label="Aislar seleccion", command=self.isolate_selection)
        scene_menu.add_command(label="Mostrar todos los objetos", command=self.show_all_objects)
        scene_menu.add_command(label="Scene graph del avatar...", command=self.show_avatar_scene_graph)
        scene_menu.add_command(label="Administrador de componentes…", command=self.manage_components)
        scene_menu.add_command(label="Mirada de ojos auxiliares…", command=lambda: open_eye_review(self))
        scene_menu.add_command(
            label="Exportar componentes 3D desconectados...",
            command=self.export_disconnected_components,
        )
        scene_menu.add_command(label="Renombrar objeto - proximo", state="disabled")
        self.main_menu.add_cascade(label="Escena", menu=scene_menu)

        materials_menu = tk.Menu(self.main_menu, **menu_colors)
        materials_menu.add_command(label="Materiales y UV por componente…", command=self.manage_components)
        materials_menu.add_command(label="Inspector de UV…", command=lambda: open_uv_review(self))
        from aethryx_fusion import open_selection
        materials_menu.add_command(label="Comparar y elegir geometría por región…",command=lambda:open_selection(self))
        materials_menu.add_command(label="Corregir color en máscara de atlas…", command=self.edit_atlas_color)
        materials_menu.add_command(label="Refinar piel y detalle en textura PNG…", command=self.refine_texture)
        materials_menu.add_command(label="Reducir triángulos con atlas…", command=self.reduce_atlas_faces)
        self.main_menu.add_cascade(label="Colores / materiales", menu=materials_menu)

        tools_menu = tk.Menu(self.main_menu, **menu_colors)
        tools_menu.add_command(label="KIRIA · Herramientas del proyecto…", command=self.open_kiria_tools)
        tools_menu.add_command(label="Estadisticas de malla...", command=self.show_mesh_statistics)
        tools_menu.add_command(
            label="Motores y herramientas disponibles...",
            command=self.show_engine_inventory,
        )
        tools_menu.add_command(
            label="Diagnostico local del proyecto...",
            command=self.show_project_diagnostics,
        )
        tools_menu.add_command(
            label="AETHRYX Adaptive Engine...",
            command=self.show_adaptive_engine,
        )
        tools_menu.add_command(
            label="Reparar copia de malla...",
            command=self.repair_loaded_mesh,
        )
        tools_menu.add_command(
            label="Analizar simetría X...",
            command=self.analyze_loaded_symmetry,
        )
        tools_menu.add_command(
            label="Retopología conservadora...",
            command=self.retopologize_loaded_mesh,
        )
        tools_menu.add_command(
            label="AutoRig Genesis...",
            command=self.autorig_loaded_mesh,
        )
        for label in ("Reparacion - proximo", "Simetria - proximo", "Retopologia - proximo"):
            tools_menu.add_command(label=label, state="disabled")
        self.main_menu.add_cascade(label="Herramientas", menu=tools_menu)

        filters_menu = tk.Menu(self.main_menu, **menu_colors)
        filters_menu.add_command(label="Analizar malla...", command=self.show_mesh_statistics)
        for label in ("Suavizar - proximo", "Reducir malla original - proximo"):
            filters_menu.add_command(label=label, state="disabled")
        self.main_menu.add_cascade(label="Filtros", menu=filters_menu)

        animation_menu = tk.Menu(self.main_menu, **menu_colors)
        for label in ("Pose y huesos - proximo", "Pesos - proximo", "Prueba de movimiento - proximo", "Visemas - proximo"):
            animation_menu.add_command(label=label, state="disabled")
        self.main_menu.add_cascade(label="Animacion", menu=animation_menu)

        windows_menu = tk.Menu(self.main_menu, **menu_colors)
        windows_menu.add_command(label="Expandir / reducir consola", command=self._resize_console)
        windows_menu.add_command(label="Restablecer espacio de trabajo", command=self.reset_workspace)
        self.main_menu.add_cascade(label="Ventanas", menu=windows_menu)

        workflow_menu = tk.Menu(self.main_menu, **menu_colors)
        self._add_workflow_actions(workflow_menu, menu_colors)
        self.main_menu.add_cascade(label="Flujo de trabajo", menu=workflow_menu)

        export_menu = tk.Menu(self.main_menu, **menu_colors)
        for label, command in (
            ("Guardar proyecto editable…", lambda: self.save_current_project(True)),
            ("Exportar GLB…", self.export_model),
            ("Validar GLB articulado…", self._validate_export_mesh),
            ("Preparar entrega Unity y VRChat…", self.build_avatar_delivery),
            ("Validar proyecto Creator Companion…", self._validate_vcc_project),
            ("Importar entrega en Unity", self._open_oneclick_unity),
        ):
            export_menu.add_command(label=label, command=command)
        self.main_menu.add_cascade(label="Exportación", menu=export_menu)

        help_menu = tk.Menu(self.main_menu, **menu_colors)
        help_menu.add_command(label="Manual del proyecto", command=self.open_manual)
        help_menu.add_command(label="Registrar informe local…", command=self.record_feedback)
        help_menu.add_command(label="Revisar informes locales…", command=self.review_feedback)
        help_menu.add_command(label="Captura local de cierres…", command=self.configure_exit_capture)
        help_menu.add_command(label="Revisar cierre anormal…", command=self.review_abnormal_exit)
        help_menu.add_command(label="Diagnostico...", command=self.show_diagnostics)
        help_menu.add_command(label="Creditos y licencias", command=self.show_credits)
        help_menu.add_command(label=f"Acerca de {PRODUCT_NAME}", command=self.show_about)

        # STUDIO_PROJECT_MENU_0278
        studio_menu = tk.Menu(
            self.main_menu, **menu_colors
        )

        def open_storage(name):
            folder = Path.cwd() / "user_images" / name
            folder.mkdir(parents=True, exist_ok=True)
            os.startfile(str(folder.resolve()))

        studio_menu.add_command(
            label="Nuevo proyecto",
            command=self.new_project
        )
        studio_menu.add_command(
            label="Importar referencias",
            command=self._choose_oneclick_images
        )
        studio_menu.add_separator()
        studio_menu.add_command(
            label="Cancelar generacion",
            command=self.cancel_generation
        )
        studio_menu.add_command(
            label="Abrir resultados",
            command=self._open_oneclick_result
        )
        studio_menu.add_separator()

        storage_menu = tk.Menu(
            studio_menu, **menu_colors
        )

        for label, folder in (
            ("Referencias recortadas", "ReferenceCrops"),
            ("Conjuntos de referencias", "ReferenceSets"),
            ("Entregas Genesis027", "Genesis027"),
            ("Almacenamiento general", ""),
        ):
            storage_menu.add_command(
                label=label,
                command=lambda f=folder: open_storage(f)
            )

        studio_menu.add_cascade(
            label="Almacenamiento",
            menu=storage_menu
        )

        advanced = tk.Menu(studio_menu, **menu_colors)
        advanced.add_command(label="Genesis 027 (plantilla artística)", command=lambda: self.divine.generate())
        advanced.add_command(label="Borrador de plantilla", command=lambda: self._queue_automatic_avatar(neural=False))
        advanced.add_command(label="Preparar malla existente", command=self._oneclick_mesh_avatar)
        studio_menu.add_cascade(label="Herramientas avanzadas", menu=advanced)

        self.main_menu.add_cascade(
            label="Proyecto",
            menu=studio_menu
        )

        self.main_menu.add_cascade(label="Ayuda", menu=help_menu)

    def _add_workflow_actions(self, workflow_menu, colors):
        modes = (
            ("Automático", (
                ("Crear desde una imagen…", self.create_avatar_from_image),
                ("Previsualizar y revisar entregas…", self.open_component_jobs),
                ("Exportar un proyecto revisado…", self.build_avatar_delivery),
            )),
            ("Creativo", (
                ("Editar componentes y materiales…", self.manage_components),
                ("Deshacer cambio de escena", self.undo_scene_change),
                ("Ayuda y diagnósticos de KIRIA…", self.open_kiria_tools),
            )),
            ("Profesional", (
                ("Reconstrucción anatómica…", self.reconstruct_anatomy),
                ("Inventario de motores…", self.show_engine_inventory),
                ("Conversiones con Blender…", self.queue_blender_export),
                ("Exportar malla…", self.export_model),
            )),
        )
        for mode, actions in modes:
            group = tk.Menu(workflow_menu, **colors)
            for label, command in actions:
                group.add_command(label=label, command=command)
            workflow_menu.add_cascade(label=mode, menu=group)

    def _build_ui(self):
        from aethryx_divine.studio import Studio
        self.divine = Studio(self)
        header = ttk.Frame(self, padding=(16, 10))
        header.pack(fill="x")
        ttk.Label(header, text="◈", foreground="#c597ff", font=("Segoe UI Symbol", 23)).pack(side="left")
        ttk.Label(header, text=" AETHRYX", style="Title.TLabel").pack(side="left")
        ttk.Label(header, text="  STUDIO    /    028.1", style="Brand.TLabel").pack(side="left")
        self.oneclick_button = ttk.Button(header, text="GENERAR PERSONAJE COMPLETO",
                                         style="Hero.TButton", command=self.generate_avatar_unity)
        self.oneclick_button.pack(side="right")

        ttk.Button(
            header,
            text="IMPORTAR IMAGENES",
            style="Hero.TButton",
            command=self._choose_oneclick_images
        ).pack(side="right", padx=6)

        ttk.Button(
            header,
            text="NUEVO",
            command=self.new_project
        ).pack(side="right", padx=6)

        ttk.Label(header, text="Reconstrucción automática", style="Muted.TLabel").pack(side="right", padx=12)
        self.oneclick_progress = ttk.Progressbar(self, maximum=6)
        self.oneclick_progress.pack(fill="x", padx=16, pady=(0, 6))
        self.main_panes = tk.PanedWindow(self, orient="horizontal",background=BG,
                                         sashwidth=7,borderwidth=0,showhandle=False)
        self.main_panes.pack(fill="both", expand=True, padx=10, pady=(4, 8))
        self.scene_panel = self._build_scene_panel(self.main_panes)
        self.viewport_panel = self._build_viewport_panel(self.main_panes)
        self.inspector_panel = self._build_inspector_panel(self.main_panes)
        self.main_panes.add(self.scene_panel, minsize=245, width=258, stretch="never")
        self.main_panes.add(self.viewport_panel, minsize=400, stretch="always")
        self.main_panes.add(self.inspector_panel, minsize=296, width=316, stretch="never")
        self.after(120, self.divine.layout)

        self.console_frame = ttk.Frame(self, style="Panel.TFrame", padding=(10, 6))
        console_grip = ttk.Separator(self.console_frame, orient="horizontal", cursor="sb_v_double_arrow")
        console_grip.pack(fill="x", ipady=3)
        console_grip.bind("<ButtonPress-1>", self._start_console_resize)
        console_grip.bind("<B1-Motion>", self._drag_console_resize)
        console_header = ttk.Frame(self.console_frame, style="Panel.TFrame")
        console_header.pack(fill="x")
        ttk.Label(console_header, text="CONSOLA", style="Section.TLabel").pack(side="left")
        ttk.Button(console_header, text="Limpiar", command=self.clear_log).pack(side="right")
        ttk.Button(console_header, text="Copiar registro", command=self._copy_console).pack(side="right")
        ttk.Button(console_header, text="Guardar diagnóstico…", command=self._save_console_diagnostic).pack(side="right")
        ttk.Button(console_header, text="Expandir / reducir", command=self._resize_console).pack(side="right")
        self.log_filters = {level: tk.BooleanVar(value=True) for level in ("INFO", "WARNING", "ERROR", "DEBUG")}
        for level, enabled in self.log_filters.items():
            ttk.Checkbutton(console_header, text=level, variable=enabled,
                            command=lambda name=level: self.log.tag_configure(
                                name, elide=not self.log_filters[name].get()
                            )).pack(side="left", padx=(8, 0))
        self.log = tk.Text(
            self.console_frame,
            height=6,
            bg="#0b0e13",
            fg="#d3d9e3",
            insertbackground=TEXT,
            relief="flat",
            wrap="word",
            state="disabled",
            font=("Consolas", 9),
        )
        self.log.pack(fill="x", expand=False, pady=(5, 0))

        footer = ttk.Frame(self, padding=(12, 3, 12, 8))
        footer.pack(side="bottom", fill="x", before=self.main_panes)
        ttk.Button(footer, text="Registro", command=self.divine.console).pack(side="left", padx=(0, 9))
        ttk.Label(footer, textvariable=self.resource_profile_label, foreground=CYAN).pack(side="right", padx=8)
        self.status = tk.StringVar(value="Listo")
        ttk.Label(footer, textvariable=self.status, width=44).pack(side="left")
        ttk.Label(footer, textvariable=self.oneclick_resources, foreground=CYAN).pack(side="right", padx=8)
        self.gpu_status = tk.StringVar(value="GPU: comprobando...")
        ttk.Label(footer, textvariable=self.gpu_status, foreground=CYAN).pack(side="right")
        # CLEAN_WORKSPACE_0277: manual recovery only

    def _build_scene_panel(self, parent):
        panel = ttk.Frame(parent, style="Panel.TFrame", padding=10)
        ttk.Label(panel, text="PROYECTO", style="Section.TLabel").pack(anchor="w", pady=(0, 8))
        actions = ttk.Frame(panel, style="Panel.TFrame")
        actions.pack(fill="x", pady=(0, 6))
        for name, action in (("Abrir",self.open_project),("Guardar",self.save_current_project),
                             ("Recuperar",self.recover_unsaved_session)):
            ttk.Button(actions, text=name, command=action, width=9 if name=="Recuperar" else 6).pack(side="left", expand=True, fill="x", padx=1)
        ttk.Button(panel, text="＋  Importar referencias", command=self._choose_oneclick_images).pack(fill="x")
        row = ttk.Frame(panel, style="Panel.TFrame")
        row.pack(fill="x", pady=5)
        ttk.Button(row,text="Analizar hoja",command=self.analyze_character_sheet).pack(side="left",expand=True,fill="x")
        ttk.Button(row,text="Identidad",command=lambda: open_identity_lock(self,self.image_path.get())).pack(side="right",expand=True,fill="x",padx=(4,0))
        ttk.Label(panel, text="ESCENA", style="Section.TLabel").pack(anchor="w", pady=(12, 4))
        ttk.Button(panel, text="Abrir malla 3D", command=self.choose_model).pack(fill="x")
        self.scene_tree = ttk.Treeview(panel, show="tree", selectmode="extended", height=5)
        self.scene_tree.column("#0",width=216)
        self.scene_tree.pack(fill="both", expand=True, pady=(5, 8))
        self.scene_tree.bind("<Double-1>", lambda _event: self.toggle_selected_visibility())
        self.scene_tree.bind("<<TreeviewSelect>>", lambda _event: self._update_object_inspector())
        ttk.Label(panel, text="REFERENCIA", style="Section.TLabel").pack(anchor="w", pady=(8, 4))
        self.reference_preview = ttk.Label(panel, text="Importa una imagen", style="Muted.TLabel")
        self.reference_preview.pack(fill="x", pady=(0, 6))
        self.reference_summary = tk.StringVar(value="Sin referencia")
        ttk.Label(panel, textvariable=self.reference_summary,
                  foreground=CYAN, wraplength=220).pack(anchor="w")

        self.object_summary = tk.StringVar(value="Sin malla cargada")
        ttk.Label(panel, textvariable=self.object_summary, style="Muted.TLabel", wraplength=220).pack(anchor="w")
        self.scene_panel_ref = panel
        return panel

    def _build_viewport_panel(self, parent):
        panel = ttk.Frame(parent, style="Panel.TFrame", padding=8)
        toolbar = ttk.Frame(panel, style="Panel.TFrame")
        toolbar.pack(fill="x", pady=(0, 4))
        ttk.Label(toolbar, text="VISOR 3D", style="Section.TLabel").pack(side="left")
        self.divine.toolbar(toolbar)

        self.figure = Figure(figsize=(8, 6), dpi=100, facecolor=PANEL)
        self.model_axes = self.figure.add_subplot(111, projection="3d")
        self.model_axes.set_facecolor(PANEL)
        self.model_axes.set_title("Importa una malla 3D para comenzar", color=MUTED, pad=18)
        self.model_axes.set_axis_off()
        self.model_canvas = FigureCanvasTkAgg(self.figure, master=panel)
        self.model_canvas.get_tk_widget().pack(fill="both", expand=True)
        self.toolbar = NavigationToolbar2Tk(self.model_canvas, panel, pack_toolbar=False)
        self.toolbar.update()
        self.divine.viewport(panel)
        self.model_canvas.mpl_connect("draw_event",lambda _: self.divine.refresh())
        self.model_canvas.mpl_connect("scroll_event", self._zoom_model)
        self.viewport_panel_ref = panel
        return panel

    def _build_inspector_panel(self, parent):
        container = ttk.Frame(parent, style="Panel.TFrame", padding=8)
        panel = self.divine.inspector(container, DELIVERY_PROFILES)
        ttk.Label(panel, text="GENERACION", style="Section.TLabel").pack(anchor="w", pady=(0, 8))

        ttk.Label(panel, text="Imagen de entrada", style="Muted.TLabel").pack(anchor="w")
        image_row = ttk.Frame(panel, style="Panel.TFrame")
        image_row.pack(fill="x", pady=(3, 9))
        ttk.Entry(image_row, textvariable=self.image_path).pack(side="left", fill="x", expand=True)
        ttk.Button(image_row, text="...", width=3, command=self.choose_image).pack(side="right", padx=(4, 0))

        ttk.Label(panel, text="Guardar GLB en", style="Muted.TLabel").pack(anchor="w")
        output_row = ttk.Frame(panel, style="Panel.TFrame")
        output_row.pack(fill="x", pady=(3, 10))
        ttk.Entry(output_row, textvariable=self.output_path).pack(side="left", fill="x", expand=True)
        ttk.Button(output_row, text="...", width=3, command=self.choose_output).pack(side="right", padx=(4, 0))

        settings = ttk.Frame(panel, style="Panel.TFrame")
        settings.pack(fill="x", pady=4)
        ttk.Label(settings, text="Pasos", style="Muted.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Spinbox(settings, from_=10, to=100, textvariable=self.steps, width=8).grid(row=1, column=0, sticky="ew", pady=(3, 8))
        ttk.Label(settings, text="Limite de caras", style="Muted.TLabel").grid(row=2, column=0, sticky="w")
        ttk.Spinbox(settings, from_=-1, to=2000000, increment=1000, textvariable=self.faces, width=8).grid(
            row=3, column=0, sticky="ew", pady=(3, 8)
        )

        ttk.Label(settings, text="-1 conserva el detalle original", style="Muted.TLabel").grid(row=4, column=0, sticky="w")
        ttk.Label(settings, text="Semilla", style="Muted.TLabel").grid(row=5, column=0, sticky="w")
        ttk.Spinbox(settings, from_=0, to=2147483647, textvariable=self.seed, width=10).grid(row=6, column=0, sticky="ew")
        ttk.Label(settings, text="Guidance", style="Muted.TLabel").grid(row=7, column=0, sticky="w")
        ttk.Spinbox(settings, from_=0, to=20, increment=0.5, textvariable=self.guidance, width=8).grid(row=8, column=0, sticky="ew")
        self.progress = ttk.Progressbar(panel, mode="determinate", maximum=100)
        self.progress.pack(fill="x", pady=(4, 6))
        engine_picker = ttk.Combobox(panel, textvariable=self.engine, values=ENGINES, state="readonly")
        engine_picker.pack(fill="x", pady=(4, 0))
        engine_picker.bind("<<ComboboxSelected>>", lambda _event: self._save_engine_preferences())
        self.generate_button = ttk.Button(
            panel,
            text="GENERAR MODELO 3D",
            style="Accent.TButton",
            command=self.generate,
        )
        self.generate_button.pack(fill="x", pady=(8, 5))
        self.cancel_button = ttk.Button(panel, text="Cancelar generacion", command=self.cancel_generation, state="disabled")
        self.cancel_button.pack(fill="x")

        ttk.Separator(panel).pack(fill="x", pady=14)
        ttk.Label(panel, text="INSPECTOR", style="Section.TLabel").pack(anchor="w", pady=(0, 6))
        self.inspector_text = tk.StringVar(value="Selecciona un objeto para ver sus datos.")
        ttk.Label(panel, textvariable=self.inspector_text, style="Muted.TLabel", wraplength=225, justify="left").pack(
            anchor="w", fill="x"
        )
        self.inspector_panel_ref = panel
        return container

    def _load_reference_preview(self):
        path, primary = generation_reference(
            self.reference_regions, self.image_path.get().strip()
        )
        self.reference_preview.configure(image="", text="")
        if not os.path.isfile(path):
            self.reference_summary.set("Sin referencia disponible")
            return
        try:
            if primary:
                image = crop_reference(path, primary["bbox"])
                name = REFERENCE_VIEW_LABELS[primary["view"]]
                summary = f"{name} principal | {len(self.reference_regions)} regiones"
            else:
                with Image.open(path) as source:
                    image = source.convert("RGB")
                summary = "Imagen completa | Sin recorte principal"
            image.thumbnail((220, 180))
            self.preview_image = ImageTk.PhotoImage(image)
            self.reference_preview.configure(image=self.preview_image)
            self.reference_summary.set(summary)
        except (OSError, ValueError) as exc:
            self.reference_summary.set("Error de referencia")
            self.append_log(f"No se pudo mostrar la referencia: {exc}")

    def _workspace_available(self):
        if self.generation_active or self.model_loading or getattr(self, "engine_probe_active", False):
            self.status.set("Espera a que termine la operación actual.")
            return False
        return True

    def _clear_scene(self):
        self.divine.close_view()
        self.scene_history.clear()
        self.scene_future.clear()
        self.load_request_id += 1
        self.model_loading = False
        self.loaded_scene = None
        self.current_model_path = None
        self.model_parts = []
        self.model_stats = {}
        self.mesh_artists = []
        self.tree_to_part.clear()
        self.part_to_tree.clear()
        for item in self.scene_tree.get_children():
            self.scene_tree.delete(item)
        self.model_axes.clear()
        self.model_axes.set_axis_off()
        self.model_canvas.draw_idle()
        self._update_object_inspector()

    def new_project(self):
        if not self._workspace_available():
            return
        if not messagebox.askyesno("Nuevo proyecto", "¿Crear un proyecto nuevo? Guarda antes la configuración que quieras conservar. Los archivos existentes no se eliminan."):
            return
        self._save_recovery_if_changed()
        self._clear_scene()
        self.project_path = None
        self._unsaved_recovery = unsaved_recovery_path()
        self.reference_regions = []
        self.anatomy_setup = None
        self.image_path.set("")
        self.output_path.set("")
        self.steps.set(50); self.faces.set(-1); self.seed.set(42); self.guidance.set(7.0)
        self._load_reference_preview()
        self._recovery_signature = self._project_signature(self._project_fields())
        self.title(PRODUCT_NAME)
        self.status.set("Proyecto nuevo.")

    def recover_unsaved_session(self):
        root = unsaved_recovery_directory()
        if not root.is_dir():
            messagebox.showinfo("Recuperación", "Todavía no existen sesiones locales de recuperación.")
            return
        path = filedialog.askopenfilename(
            initialdir=str(root), title="Recuperar una sesión sin guardar", filetypes=[("Proyecto AETHRYX", "*.aeth")],
        )
        if path:
            self.open_project(path, as_unsaved=True)

    def open_project(self, path=None, *, as_unsaved=False):
        if not self._workspace_available():
            return
        if path is None:
            path = filedialog.askopenfilename(filetypes=[("Proyecto AETHRYX", "*.aeth")])
        if not path:
            return
        try:
            recovery = None if as_unsaved else newer_recovery(path)
            chosen = (
                recovery if recovery and messagebox.askyesno(
                    "Recuperación disponible", "Hay una copia más reciente. ¿Abrirla en el proyecto activo?"
                ) else path
            )
            try:
                data = load_project(chosen)
            except (ValueError, OSError) as exc:
                if chosen == path:
                    raise
                data = load_project(path)
                self.append_log(f"Recuperación descartada. Se abrió el proyecto original. {exc}")
            if data["model"] and os.path.splitext(data["model"])[1].lower() not in SUPPORTED_MODELS:
                raise ValueError("Formato de malla no compatible.")
            if not messagebox.askyesno("Abrir proyecto", "¿Reemplazar la configuración actual? Los archivos existentes se conservan."):
                return
            if not self.project_path or not self._same_path(self.project_path, path):
                self._save_recovery_if_changed()
            self._clear_scene()
            self.project_path = None if as_unsaved else path
            self._unsaved_recovery = unsaved_recovery_path()
            self.reference_regions = data["references"]
            self.anatomy_setup = data["anatomy_setup"]
            self.avatar_nodes = data.get("avatar_nodes") or build_avatar_scene_graph(
                self.reference_regions,
                self.model_stats,
            )
            self.image_path.set(data["image"]); self.output_path.set(data["output"])
            for key in ("steps", "faces", "seed", "guidance"):
                getattr(self, key).set(data["settings"][key])
            self._load_reference_preview()
            self.title(f"{PRODUCT_NAME} — Sesión recuperada" if as_unsaved else f"{PRODUCT_NAME} — {os.path.basename(path)}")
            fields = self._project_fields()
            fields.update(model=data["model"] or None, hidden_components=sorted(data["hidden_components"]))
            self._recovery_signature = self._project_signature(fields)
            if data["model"]:
                self.load_model(data["model"], hidden=data["hidden_components"])
            else:
                self.status.set("Proyecto abierto.")
        except Exception as exc:
            messagebox.showerror("Abrir proyecto", str(exc))

    def save_current_project(self, save_as=False):
        if not self._workspace_available():
            return
        path = self.project_path if not save_as else None
        if not path:
            path = filedialog.asksaveasfilename(defaultextension=".aeth", filetypes=[("Proyecto AETHRYX", "*.aeth")])
        if not path:
            return
        try:
            fields = self._project_fields()
            save_project(path, **fields)
            self._recovery_signature = self._project_signature(fields)
            self.project_path = path
            self.title(f"{PRODUCT_NAME} — {os.path.basename(path)}")
            self.status.set("Proyecto guardado. Los recursos se conservan como archivos externos.")
        except Exception as exc:
            messagebox.showerror("Guardar proyecto", str(exc))

    def _project_fields(self):
        return {
            "image": self.image_path.get(), "model": self.current_model_path, "output": self.output_path.get(),
            "steps": self.steps.get(), "faces": self.faces.get(), "seed": self.seed.get(),
            "guidance": self.guidance.get(), "references": self.reference_regions, "avatar_nodes": self.avatar_nodes,
            "hidden_components": sorted(self._hidden_component_nodes()), "anatomy_setup": self.anatomy_setup,
        }

    @staticmethod
    def _project_signature(fields):
        validate_finite_json(fields, "Recuperación")
        return json.dumps(fields, sort_keys=True, ensure_ascii=False, allow_nan=False)

    def _auto_recovery(self):
        self._save_recovery_if_changed()
        self.after(45000, self._auto_recovery)

    def _save_recovery_if_changed(self):
        try:
            if not (self.generation_active or self.model_loading):
                if self.project_path and Path(self.project_path).stem.endswith(".recovery"):
                    return
                fields = self._project_fields()
                signature = self._project_signature(fields)
                if signature != self._recovery_signature:
                    snapshot = recovery_path(self.project_path) if self.project_path else self._unsaved_recovery
                    if not self.project_path:
                        snapshot.parent.mkdir(parents=True, exist_ok=True)
                    save_project(snapshot, **fields)
                    self._recovery_signature = signature
                    self.append_log(f"Recuperación local guardada en {snapshot.name}.")
        except (OSError, ValueError, TypeError, tk.TclError) as exc:
            self.append_log(f"No se pudo guardar la recuperación: {exc}\n{traceback.format_exc()}")

    def close_window(self):
        if self.engine_probe_active:
            self.status.set("Espera a que termine la operación externa antes de cerrar Studio.")
            return
        if self.generation_active:
            messagebox.showinfo("Generación activa", "Cancela la generación y espera a que termine antes de cerrar.")
            return
        if self.model_loading:
            messagebox.showinfo("Carga activa", "Espera a que termine la carga antes de cerrar.")
            return
        self._save_recovery_if_changed()
        self.destroy()

    def choose_image(self):
        if not self._workspace_available():
            return
        path = filedialog.askopenfilename(
            title="Importar imagen de referencia",
            filetypes=[("Imagenes", "*.png *.jpg *.jpeg *.webp *.bmp"), ("Todos los archivos", "*.*")],
        )
        if path:
            self.image_path.set(path)
            self._load_reference_preview()
            self.status.set(f"Imagen cargada: {os.path.basename(path)}")

    def _save_genesis_reference_crop(self, path, region):
        root = user_data_root() / "GenesisReferences"
        root.mkdir(parents=True, exist_ok=True)
        destination = root / f"{region['view']}-{uuid4().hex}.png"
        crop_reference(path, region["bbox"]).save(destination, format="PNG")
        return str(destination)

    def _review_character_sheet(self, path):
        existing = [
            region for region in self.reference_regions
            if os.path.normcase(os.path.realpath(region["path"])) ==
            os.path.normcase(os.path.realpath(path))
        ]
        dialog = CharacterSheetDialog(self, path, existing)
        self.wait_window(dialog)
        if dialog.result is None:
            return None
        regions = dialog.result
        primary = next((region for region in regions if region.get("primary")), None)
        if not primary or primary.get("view") != "front" or not primary.get("confirmed"):
            messagebox.showerror(
                "Recorte frontal",
                "Confirma un recorte frontal y márcalo como vista principal.",
                parent=self,
            )
            return None
        return regions

    def create_avatar_from_image(self):
        if not self._workspace_available():
            return
        paths = filedialog.askopenfilenames(
            parent=self, title="Elige una imagen frontal o hasta cuatro referencias nombradas",
            filetypes=[("Imágenes", "*.png *.jpg *.jpeg *.webp *.bmp")],
        )
        if not paths:
            return
        try:
            views, review = ({"front": paths[0]}, {}) if len(paths) == 1 else classify_reference_set(paths)
            if "front" not in views:
                raise ValueError("Incluye una imagen con frontal en el nombre.")
            if len(paths) > 1:
                descriptions = {"front": "Frontal", "side": "Lateral", "back": "Posterior", **REVIEW_REFERENCE_LABELS}
                assignments = "\n".join(f"{descriptions[view]} · {Path(path).name}" for view, path in (views | review).items())
                if not messagebox.askyesno("Confirmar perspectivas", assignments, parent=self):
                    return
            front_source = views["front"]
            sheet_regions = self._review_character_sheet(front_source)
            if sheet_regions is None:
                return
            saved_regions = list(sheet_regions)
            for region in sheet_regions:
                role = region["view"]
                if role in ("front", "side", "back") and region.get("confirmed"):
                    views[role] = self._save_genesis_reference_crop(front_source, region)
                elif role in REVIEW_REFERENCE_LABELS and region.get("confirmed"):
                    review[role] = self._save_genesis_reference_crop(front_source, region)
            for role, path in (views | review).items():
                if any(region.get("view") == role for region in saved_regions):
                    continue
                saved_regions.append({
                    "id": f"oneclick-{role}-{uuid4().hex[:12]}",
                    "path": str(Path(path).resolve()),
                    "view": role,
                    "bbox": [0, 0, 1, 1],
                    "primary": False,
                    "confirmed": True,
                    "origin": "manual",
                })
            if len(review) > 3:
                raise ValueError("El diálogo actual conserva hasta tres referencias auxiliares de revisión.")
            self.reference_regions = saved_regions
            image = views["front"]
        except ValueError as exc:
            messagebox.showerror("Referencias", str(exc), parent=self)
            return
        dialog = AnatomyDialog(self)
        if len(views) == 1:
            dialog.begin_from_image(image)
            dialog.review_references = review
        else:
            try:
                dialog.begin_from_views(views, review)
            except (OSError, ValueError) as exc:
                dialog.destroy()
                messagebox.showerror("Referencias", str(exc), parent=self)
                return
        self.wait_window(dialog)
        if dialog.result is None:
            return
        folder = Path(dialog.result[0]).parent
        project = folder / "Avatar-revisado.aeth"
        model = folder / "avatar-modular.glb"
        try:
            setup = json.loads((folder / "referencias.json").read_text(encoding="utf-8"))
            setup["profile_selection"] = self.oneclick_profile.get()
            calibrated_views = len(setup.get("views", {}))
            setup["geometry_source"] = "fitted_template"
            setup["multiview_reconstruction"] = False
            setup["reference_processing"] = (
                "template_fit_from_calibrated_views" if calibrated_views > 1
                else "single_front_crop"
            )
            save_project(project, image=image, model=model, output=folder / "avatar-articulado.glb",
                         steps=self.steps.get(), faces=self.faces.get(), seed=self.seed.get(), guidance=self.guidance.get(),
                         references=self.reference_regions, anatomy_setup=setup)
        except (OSError, ValueError, KeyError) as exc:
            messagebox.showerror("Guardar avatar", str(exc), parent=self)
            return
        self._queue_avatar_delivery(project, folder, profile=self.oneclick_profile.get())

    def generate_avatar_unity(self):
        if not self._workspace_available():
            return
        self.oneclick_mode.set("Automático")
        self.divine.mode()
        self._queue_automatic_avatar(neural=True)

    # MULTIVIEW_INTELLIGENCE_0276
    def _choose_oneclick_images(self):
        if not self._workspace_available():
            return

        dialog = tk.Toplevel(self)
        dialog.title("AETHRYX - Referencias del personaje")
        # STUDIO_EVOLUTION_0278
        sw = dialog.winfo_screenwidth()
        sh = dialog.winfo_screenheight()
        w = min(1040, int(sw * 0.88))
        h = min(800, int(sh * 0.85))
        dialog.geometry(
            f"{w}x{h}+{(sw-w)//2}+{(sh-h)//2}"
        )
        dialog.minsize(min(760,w), min(580,h))
        dialog.configure(background=BG)
        dialog.transient(self)
        dialog.grab_set()

        body = ttk.Frame(dialog, padding=20)
        body.pack(fill="both", expand=True)

        ttk.Label(
            body,
            text="IMPORTAR REFERENCIAS",
            style="Title.TLabel"
        ).pack(anchor="w")

        ttk.Label(
            body,
            text="Una imagen frontal es suficiente.\n"
                 "Para multivista, a?ade ambos perfiles y espalda.",
            justify="left"
        ).pack(anchor="w", pady=(8, 15))

        roles = (
            ("front", "FRONTAL"),
            ("left_profile", "LATERAL IZQUIERDA"),
            ("back", "POSTERIOR"),
            ("right_profile", "LATERAL DERECHA"),
        )

        values = {
            key: tk.StringVar(master=dialog)
            for key, label in roles
        }

        previews = {}


        # REFERENCE_CROP_STUDIO_02761
        def crop_reference_image(path):
            import uuid
            from PIL import Image, ImageTk, ImageOps

            with Image.open(path) as original:
                source = ImageOps.exif_transpose(
                    original
                ).convert("RGBA")

            win = tk.Toplevel(dialog)
            win.title("AETHRYX - Recortar referencia")
            win.geometry("1100x800")
            win.transient(dialog)

            ttk.Label(
                win,
                text="Selecciona la region del personaje",
                style="Title.TLabel"
            ).pack(pady=8)

            ttk.Label(
                win,
                text="Arrastra el raton para marcar "
                     "la vista que deseas utilizar."
            ).pack(pady=4)

            controls = ttk.Frame(win, padding=8)
            controls.pack(side="bottom", fill="x")

            canvas = tk.Canvas(
                win,
                background="#10101a",
                highlightthickness=0
            )
            canvas.pack(fill="both", expand=True)

            # CROP_VIEWPORT_FIX_02762
            win.update_idletasks()
            win.wait_visibility()
            win.update_idletasks()

            available_w = max(
                canvas.winfo_width(), 1000
            )
            available_h = max(
                canvas.winfo_height(), 600
            )

            scale = min(
                (available_w - 40) / source.width,
                (available_h - 40) / source.height,
                2.0
            )

            scale = max(scale, 0.01)

            preview = source.resize(
                (
                    max(1, round(source.width * scale)),
                    max(1, round(source.height * scale))
                ),
                Image.Resampling.LANCZOS
            )

            photo = ImageTk.PhotoImage(preview)
            canvas.photo = photo

            offset_x = max(
                10, (available_w - preview.width) // 2
            )
            offset_y = max(
                10, (available_h - preview.height) // 2
            )

            canvas.create_image(
                offset_x, offset_y,
                image=photo, anchor="nw"
            )

            state = {
                "start": None,
                "rect": None,
                "bbox": None,
                "result": None
            }

            def point(event):
                return (
                    max(offset_x, min(event.x, preview.width + offset_x)),
                    max(offset_y, min(event.y, preview.height + offset_y))
                )

            def start(event):
                x, y = point(event)

                if state["rect"] is not None:
                    canvas.delete(state["rect"])

                state["start"] = (x, y)
                state["bbox"] = None

                state["rect"] = canvas.create_rectangle(
                    x, y, x, y,
                    outline="#bc91ff",
                    width=3,
                    dash=(6, 3)
                )

            def move(event):
                if state["start"] is None:
                    return

                x, y = point(event)
                x0, y0 = state["start"]

                canvas.coords(
                    state["rect"], x0, y0, x, y
                )

            def finish(event):
                if state["start"] is None:
                    return

                move(event)

                x, y = point(event)
                x0, y0 = state["start"]

                box = (
                    max(0, round((min(x, x0)-offset_x)/scale)),
                    max(0, round((min(y, y0)-offset_y)/scale)),
                    min(source.width,
                        round((max(x, x0)-offset_x)/scale)),
                    min(source.height,
                        round((max(y, y0)-offset_y)/scale))
                )

                if box[2]-box[0] >= 16 and box[3]-box[1] >= 16:
                    state["bbox"] = box

                state["start"] = None

            def accept(full=False):
                if not full and state["bbox"] is None:
                    messagebox.showwarning(
                        "Recorte",
                        "Selecciona una region primero.",
                        parent=win
                    )
                    return

                folder = (
                    Path.cwd() / "user_images" /
                    "ReferenceCrops"
                )
                folder.mkdir(parents=True, exist_ok=True)

                target = folder / (
                    uuid.uuid4().hex + ".png"
                )

                result = (
                    source if full
                    else source.crop(state["bbox"])
                )

                result.save(target)
                state["result"] = str(target.resolve())
                win.destroy()

            canvas.bind("<ButtonPress-1>", start)
            canvas.bind("<B1-Motion>", move)
            canvas.bind("<ButtonRelease-1>", finish)

            ttk.Button(
                controls,
                text="USAR RECORTE",
                style="Accent.TButton",
                command=accept
            ).pack(side="right", padx=5, ipady=5)

            ttk.Button(
                controls,
                text="Usar imagen completa",
                command=lambda: accept(True)
            ).pack(side="right", padx=5)

            ttk.Button(
                controls,
                text="Cancelar",
                command=win.destroy
            ).pack(side="left")

            win.grab_set()
            dialog.wait_window(win)
            dialog.grab_set()

            return state["result"]


        def select_image(key, preview):
            path = filedialog.askopenfilename(
                parent=dialog,
                title="Seleccionar referencia",
                filetypes=[
                    ("Imagenes", "*.png *.jpg *.jpeg *.webp *.bmp")
                ]
            )
            if not path:
                return

            try:
                path = crop_reference_image(path)

                if not path:
                    return

                with Image.open(path) as source:
                    image = source.convert("RGB")
                    image.thumbnail((160, 90))
                photo = ImageTk.PhotoImage(image)
                previews[key] = photo
                preview.configure(image=photo, text="")
                values[key].set(path)
            except Exception as exc:
                messagebox.showerror(
                    "Referencia", str(exc), parent=dialog
                )

        footer = ttk.Frame(body)
        footer.pack(side="bottom", fill="x")
        grid = ttk.Frame(body)
        grid.pack(fill="both", expand=True)

        for index, (key, label) in enumerate(roles):
            card = ttk.Frame(
                grid, style="Panel.TFrame", padding=10
            )
            card.grid(
                row=index // 2,
                column=index % 2,
                sticky="nsew",
                padx=5, pady=5
            )

            ttk.Label(
                card, text=label,
                style="Section.TLabel"
            ).pack(anchor="w")

            preview = ttk.Label(
                card, text="Sin imagen",
                style="Muted.TLabel"
            )
            preview.pack(side="top", expand=True, pady=2)

            ttk.Button(
                card,
                text="+ Seleccionar imagen",
                command=lambda k=key, w=preview:
                    select_image(k, w)
            ).pack(fill="x")

            ttk.Button(
                card,
                text="Quitar",
                command=lambda k=key, w=preview: (
                    values[k].set(""),
                    w.configure(image="", text="Sin imagen"),
                    previews.pop(k, None)
                )
            ).pack(fill="x", pady=(3, 0))

        for index in range(2):
            grid.columnconfigure(index, weight=1)
            grid.rowconfigure(index, weight=1)

        def accept():
            selected = {
                key: var.get()
                for key, var in values.items()
                if var.get()
            }

            if "front" not in selected:
                messagebox.showwarning(
                    "Referencias",
                    "Selecciona una imagen frontal.",
                    parent=dialog
                )
                return

            if len(selected) not in (1, 4):
                messagebox.showwarning(
                    "Referencias",
                    "CharacterGen admite una imagen frontal "
                    "o las cuatro perspectivas completas.",
                    parent=dialog
                )
                return

            import uuid

            folder = (
                Path.cwd() / "user_images" /
                "ReferenceSets" / uuid.uuid4().hex
            )

            names = {
                "front": "front",
                "left_profile": "left_profile",
                "right_profile": "right_profile",
                "back": "back"
            }

            paths = []

            try:
                folder.mkdir(parents=True, exist_ok=False)

                for key, label in roles:
                    if key not in selected:
                        continue

                    target = folder / (names[key] + ".png")

                    with Image.open(selected[key]) as source:
                        source.convert("RGBA").save(target)

                    paths.append(str(target.resolve()))

            except Exception as exc:
                messagebox.showerror(
                    "Referencias", str(exc), parent=dialog
                )
                return

            self.reference_regions = []
            self.anatomy_setup = None
            self.oneclick_result = None
            self.oneclick_workfolder = None
            self._clear_scene()
            self.output_path.set("")
            self.oneclick_progress.configure(value=0)
            self.oneclick_mode.set("Automático")
            self._set_oneclick_images(paths)

            dialog.destroy()

        ttk.Button(
            footer,
            text="CONFIRMAR REFERENCIAS",
            style="Accent.TButton",
            command=accept
        ).pack(fill="x", pady=(12, 0))

        ttk.Button(
            footer,
            text="Cancelar",
            command=dialog.destroy
        ).pack(fill="x", pady=(5, 0))

    def _set_oneclick_images(self, paths):
        if not self._workspace_available():
            return
        if not 1 <= len(paths) <= 4 or any(Path(path).suffix.lower() not in SUPPORTED_IMAGES for path in paths):
            self.status.set("Selecciona entre una y cuatro imágenes PNG, JPG, WEBP o BMP.")
            return
        self.oneclick_images = tuple(paths)
        self.image_path.set(paths[0])
        self._load_reference_preview()
        self.status.set(f"{len(paths)} referencia(s) lista(s) para OneClick.")

    def _map_image_drop(self, event):
        if event.widget is self and not hasattr(self, "_image_drop_callback"):
            self._enable_image_drop()

    def _enable_image_drop(self):
        import ctypes
        from ctypes import wintypes

        shell, user, controls = ctypes.windll.shell32, ctypes.windll.user32, ctypes.windll.comctl32
        pointer = ctypes.c_size_t
        result = ctypes.c_ssize_t
        callback_type = ctypes.WINFUNCTYPE(
            result, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM, pointer, pointer,
        )
        user.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
        user.GetAncestor.restype = wintypes.HWND
        controls.SetWindowSubclass.argtypes = [wintypes.HWND, callback_type, pointer, pointer]
        controls.SetWindowSubclass.restype = wintypes.BOOL
        controls.RemoveWindowSubclass.argtypes = [wintypes.HWND, callback_type, pointer]
        controls.DefSubclassProc.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        controls.DefSubclassProc.restype = result
        shell.DragAcceptFiles.argtypes = [wintypes.HWND, wintypes.BOOL]
        shell.DragQueryFileW.argtypes = [wintypes.HANDLE, wintypes.UINT, wintypes.LPWSTR, wintypes.UINT]
        shell.DragQueryFileW.restype = wintypes.UINT
        shell.DragFinish.argtypes = [wintypes.HANDLE]
        window = user.GetAncestor(self.winfo_id(), 2)
        subclass_id = 1

        @callback_type
        def drop(hwnd, message, wparam, lparam, identifier, _data):
            if message == 0x0233:  # WM_DROPFILES
                try:
                    count = shell.DragQueryFileW(wparam, 0xFFFFFFFF, None, 0)
                    paths = []
                    for index in range(min(count, 5)):
                        size = shell.DragQueryFileW(wparam, index, None, 0) + 1
                        name = ctypes.create_unicode_buffer(size)
                        if shell.DragQueryFileW(wparam, index, name, size):
                            paths.append(name.value)
                    if paths:
                        self.after_idle(self._set_oneclick_images, paths)
                except Exception as exc:
                    self.after_idle(lambda err=str(exc): self.append_log(f"Error al recibir archivos arrastrados: {err}", level="WARNING"))
                finally:
                    shell.DragFinish(wparam)
                return 0
            if message == 0x0082:  # WM_NCDESTROY
                try:
                    controls.RemoveWindowSubclass(hwnd, drop, identifier)
                except Exception:
                    pass
            return controls.DefSubclassProc(hwnd, message, wparam, lparam)

        if window and controls.SetWindowSubclass(window, drop, subclass_id, 0):
            self._image_drop_callback = drop
            shell.DragAcceptFiles(window, True)

    def _queue_automatic_avatar(self, *, neural=True):
        image = self.image_path.get().strip()
        if not image:
            self._choose_oneclick_images()
            image = self.image_path.get().strip()
            if not image:
                return
        selected = self.oneclick_images if self.oneclick_images and self._same_path(
            self.oneclick_images[0], image) else (image,)
        try:
            fields = self._project_fields()
            settings = {key: fields[key] for key in ("steps", "faces", "seed", "guidance")}
            validate_settings(**settings)
            paths = [str(Path(path).resolve()) for path in selected]
            references = [region for region in self.reference_regions if any(
                self._same_path(region["path"], path) for path in paths)]
            data = {"engine": "genesis_neural" if neural else "genesis_auto",
                    "images": paths, "references": references,
                    "settings": settings, "profile": self.oneclick_profile.get()}
            if self.component_jobs is None:
                self.component_jobs = ComponentJobs(generation_recovery_directory() / "components.sqlite3")
            self.component_jobs.entries()
            identifier = self.component_jobs.add("Genesis OneClick", data)
            self._run_automatic_avatar_job(identifier, data)
        except (OSError, ValueError, sqlite3.Error, tk.TclError) as exc:
            self.append_log(traceback.format_exc())
            messagebox.showerror("Genesis OneClick", str(exc), parent=self)

    def _open_oneclick_result(self):
        folder = self.oneclick_workfolder or self.oneclick_result
        if folder is not None and folder.is_dir():
            os.startfile(folder)

    def _save_oneclick_result(self):
        parent = filedialog.askdirectory(parent=self, title="Guardar una copia de la entrega")
        if parent and self.oneclick_result is not None:
            destination = Path(parent) / f"AETHRYX-{uuid4().hex[:12]}"
            try:
                if destination.resolve().is_relative_to(self.oneclick_result.resolve()):
                    raise ValueError("Elige una carpeta fuera de la entrega actual.")
                shutil.copytree(self.oneclick_result, destination)
            except (OSError, ValueError) as exc:
                messagebox.showerror("Guardar avatar", str(exc), parent=self)
            else:
                self.status.set(f"Avatar guardado en {destination}")

    def _validate_export_mesh(self):
        from aethryx_bridge import inspect_avatar_glb

        if not self._workspace_available():
            return
        path = filedialog.askopenfilename(parent=self, title="GLB articulado para validar",
                                         filetypes=[("GLB", "*.glb")])
        if not path:
            return
        try:
            audit = inspect_avatar_glb(path)
        except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
            messagebox.showerror("Validar exportación", str(exc), parent=self)
            return
        summary = (f"{audit['joints']} juntas · {audit['visemes']} visemas · "
                   f"{audit['materials']} materiales · {audit['triangles']} triángulos")
        problems = list(audit["errors"])
        if audit["visemes"] != 15:
            problems.append("La entrega VRChat requiere revisar el conjunto de 15 visemas.")
        if not audit["materials"]:
            problems.append("Faltan materiales para revisar.")
        if problems:
            messagebox.showwarning("Validar exportación", "\n".join((summary, *problems)), parent=self)
        else:
            messagebox.showinfo("Validar exportación",
                                summary + "\nResultado técnico. La aprobación anatómica se revisa por separado.",
                                parent=self)

    def _validate_vcc_project(self):
        from aethryx_unity import inspect_creator_companion_project

        folder = filedialog.askdirectory(parent=self, title="Proyecto de avatar de Creator Companion")
        if not folder:
            return
        try:
            result = inspect_creator_companion_project(folder)
        except (OSError, ValueError, KeyError, AttributeError, TypeError) as exc:
            messagebox.showerror("Creator Companion", str(exc), parent=self)
            return
        details = [f"Unity {result['unity']}", *(f"{name} {version}" for name, version in result["sdk"].items())]
        details.extend(f"{name} · {version or 'opcional, ausente'}" for name, version in result["community"].items())
        show = messagebox.showwarning if result["warnings"] else messagebox.showinfo
        show("Creator Companion", "\n".join((*details, *result["warnings"])), parent=self)

    def _open_oneclick_unity(self):
        if not self._workspace_available():
            return
        if self.oneclick_result is None:
            messagebox.showinfo("Importar en Unity", "Prepara primero una entrega de avatar.", parent=self)
            return
        delivery = self.oneclick_result
        self.engine_probe_active = True
        self.oneclick_unity_button.state(["disabled"])
        events = Queue()
        started = monotonic()
        self.progress.configure(mode="indeterminate")
        self.progress.start(12)

        def work():
            try:
                from aethryx_production import preferred_project, produce
                project = preferred_project()
                if not project.is_dir():
                    raise FileNotFoundError("Configura el proyecto de producción en AETHRYX_UNITY_PROJECT.")
                import_in_isolated_unity(delivery, generation_recovery_directory() / "Unity")
                from aethryx_delivery import verify_delivery
                filename = "avatar-articulado.glb"
                result = produce(Path(delivery) / filename, verify_delivery(delivery)["files"][filename], project)
            except Exception as exc:
                events.put(("error", str(exc)))
            else:
                events.put(("ok", result))

        def poll():
            try:
                state, value = events.get_nowait()
            except Empty:
                self.status.set(f"Unity · validación e importación · {int(monotonic() - started)} s")
                self.after(200, poll)
                return
            self.engine_probe_active = False
            self.oneclick_unity_button.state(["!disabled"])
            self.progress.stop()
            self.progress.configure(mode="determinate", value=100 if state == "ok" else 0)
            if state == "error":
                self.status.set("Unity · importación pendiente")
                self.append_log(value, level="ERROR")
                messagebox.showwarning("Importar en Unity", value, parent=self)
            else:
                project, prefab = value
                self.oneclick_workfolder = project
                self.append_log(f"Unity validó el prefab humanoide: {prefab}")
                self.status.set("Humanoid validado · abriendo la escena de revisión")

        threading.Thread(target=work, daemon=True).start()
        self.after(100, poll)

    def _run_automatic_avatar_job(self, identifier, data):
        neural = data["engine"] == "genesis_neural"
        attempt = self.component_jobs.start(identifier)
        self.active_component_job = (identifier, attempt)
        self.generation_active = True
        self.cancel_event = cancelled = threading.Event()
        self.generate_button.state(["disabled"])
        self.oneclick_button.state(["disabled"])
        self.cancel_button.state(["!disabled"])
        self.progress.configure(mode="indeterminate")
        self.progress.start(12)
        self.oneclick_progress.configure(value=0)
        folder = generation_recovery_directory() / "Genesis" / identifier
        self.oneclick_result = None
        self.oneclick_workfolder = folder
        for button in (self.oneclick_folder_button, self.oneclick_save_button, self.oneclick_unity_button):
            button.state(["disabled"])
        events = Queue()
        started = stage_started = monotonic()
        label = "Iniciar OneClick"
        index = 0
        total = 3 if neural else len(DELIVERY_STAGES) + 2
        self.oneclick_progress.configure(maximum=total)
        policy = self.resource_policy
        self.oneclick_status.set(label)
        self.status.set(label)
        finished = threading.Event()

        def monitor():
            peak = 0
            while not finished.is_set():
                cpu, ram, adapters, vram = sample_generation_resources(os.getpid())
                values = []
                if cpu is not None:
                    values.append(f"CPU global {cpu:.0f}%")
                if ram is not None:
                    values.append(f"RAM libre {ram:.1f} GiB")
                if adapters:
                    capacity = adapters[0]["vram_total_mib"]
                    free = adapters[0]["vram_free_mib"]
                    if capacity is not None and free is not None:
                        values.append(f"VRAM global {(capacity - free) / 1024:.1f} GiB")
                        peak = max(peak, capacity - free)
                    utilization = adapters[0]["compute_utilization_percent"]
                    if utilization is not None:
                        values.append(f"GPU {utilization:.0f}%")
                if vram is not None:
                    values.append(f"VRAM Studio {vram / 1024:.1f} GiB")
                events.put(("resources", " · ".join(values)))
                finished.wait(3)
            if peak:
                try:
                    (folder / f"recursos-{attempt}.json").write_text(
                        json.dumps({"observed_global_vram_peak_mib": peak,
                                    "sampling_interval_seconds": 3},
                                   allow_nan=False), encoding="utf-8",
                    )
                except OSError as exc:
                    events.put(("log_warn", f"No se pudo guardar recursos-{attempt}.json: {exc}"))

        def work():
            try:
                runner = run_neural_avatar if neural else run_automatic_avatar
                options = {"on_progress": lambda done, count: events.put(("progress", (done, count)))} if neural else {}
                output = runner(
                    folder, data, cancelled,
                    lambda step, title: events.put(("stage", (step, title))),
                    resource_policy=policy, **options,
                )
            except OneClickCancelled:
                events.put(("cancelled", None))
            except Exception as exc:
                trace = traceback.format_exc()
                try:
                    folder.mkdir(parents=True, exist_ok=True)
                    (folder / f"intento-{attempt}.log").write_text(trace, encoding="utf-8")
                except OSError:
                    trace += traceback.format_exc()
                events.put(("failed", (str(exc), trace)))
            else:
                events.put(("complete", output))

        def poll():
            nonlocal label, index, stage_started
            while True:
                try:
                    state, value = events.get_nowait()
                except Empty:
                    elapsed = int(monotonic() - started)
                    idle = " · etapa prolongada" if monotonic() - stage_started >= 60 else ""
                    activity = "Cancelando" if cancelled.is_set() else f"{index + 1}/{total} · {label}"
                    self.status.set(f"{activity} · {elapsed}s{idle}")
                    self.after(150, poll)
                    return
                if state == "stage":
                    index, label = value
                    waiting = label.startswith("En espera de recursos")
                    self.oneclick_status.set("En espera de recursos" if waiting else label)
                    self.oneclick_progress.configure(value=index)
                    stage_started = monotonic()
                    self.progress.stop()
                    self.progress.configure(mode="indeterminate", maximum=100, value=0)
                    if waiting:
                        label, reason = label.split(" · ", 1)
                        self.append_log(reason, level="WARNING")
                    else:
                        self.progress.start(12)
                        self.append_log(f"OneClick {index + 1}/{total} · {label}")
                    continue
                if state == "progress":
                    done, count = value
                    self.progress.stop()
                    self.progress.configure(mode="determinate", maximum=100, value=100 * done / count)
                    stage_started = monotonic()
                    continue
                if state == "resources":
                    self.oneclick_resources.set(value)
                    continue
                if state == "log_warn":
                    self.append_log(value, level="WARNING")
                    continue
                finished.set()
                self.oneclick_resources.set("")
                if folder.is_dir():
                    self.oneclick_folder_button.state(["!disabled"])
                if state == "failed":
                    error, trace = value
                    self.append_log(trace, level="ERROR")
                    self.oneclick_status.set(f"Error · {label}")
                    self._generation_failed(error)
                elif state == "cancelled" or cancelled.is_set():
                    self.oneclick_status.set("Cancelado")
                    self._generation_cancelled(detail=f"OneClick cancelado. Reintenta desde la cola. Archivos en {folder}")
                elif neural:
                    model = str(value)
                    self._generation_finished(model)
                    self.oneclick_progress.configure(value=total)
                    self.load_model(model)
                    self.oneclick_status.set("Malla CharacterGen por revisar")
                    self.status.set("Malla CharacterGen lista · revisa y acepta en la cola para preparar Unity")
                    self.open_component_jobs()
                else:
                    self.oneclick_result = value
                    self.oneclick_workfolder = value
                    self.oneclick_save_button.state(["!disabled"])
                    self.oneclick_unity_button.state(["!disabled"])
                    model = str(value / "avatar-modular.glb")
                    self._generation_finished(model)
                    self.oneclick_progress.configure(value=total)
                    self.load_model(model)
                    self.oneclick_status.set("Borrador exportado")
                    self.status.set("Borrador exportado · Unity y VRChat pendientes de validación")
                return

        threading.Thread(target=work, daemon=True).start()
        threading.Thread(target=monitor, daemon=True).start()
        self.after(150, poll)

    def _queue_character_gen(self, *, queue_only=False):
        dialog = tk.Toplevel(self)
        dialog.title("Entrada para CharacterGen privado")
        dialog.transient(self)
        dialog.grab_set()
        result = []

        def select(mode):
            result.append(mode)
            dialog.destroy()

        for label, mode in (("Una imagen", "imagen"), ("Hoja de personaje", "hoja"),
                            ("Cuatro vistas", "cuatro vistas"), ("GLB existente", "resultado glb")):
            ttk.Button(dialog, text=label, command=lambda value=mode: select(value)).pack(fill="x", padx=12, pady=4)
        ttk.Button(dialog, text="Cancelar", command=dialog.destroy).pack(fill="x", padx=12, pady=8)
        self.wait_window(dialog)
        if not result:
            return
        mode = result[0]
        if mode == "resultado glb":
            path = filedialog.askopenfilename(title="GLB producido por CharacterGen", parent=self,
                                              filetypes=[("GLB", "*.glb")])
            if not path:
                return
            try:
                path = str(Path(path).resolve())
                data = {"engine": "charactergen", "existing_mesh": path, "hashes": [fingerprint(path)]}
                if queue_only:
                    self._register_character_gen(data, queue_only=True)
                else:
                    self._register_character_gen(data)
            except (OSError, ValueError, sqlite3.Error) as exc:
                messagebox.showerror("CharacterGen", str(exc), parent=self)
            return
        labels = {"imagen": ("imagen",), "hoja": ("hoja",),
                  "cuatro vistas": ("derecha", "espalda", "izquierda", "frente")}
        if mode not in labels:
            messagebox.showerror("CharacterGen", "Selecciona imagen, hoja o cuatro vistas.", parent=self)
            return
        inputs = []
        for label in labels[mode]:
            path = filedialog.askopenfilename(title=f"CharacterGen · {label}", parent=self,
                                              filetypes=[("Imágenes", "*.png *.jpg *.jpeg *.webp *.bmp")])
            if not path:
                return
            inputs.append(str(Path(path).resolve()))
        try:
            if mode == "hoja":
                regions = self._review_character_sheet(inputs[0])
                if regions is None:
                    return
                primary = next(region for region in regions if region.get("primary"))
                inputs[0] = self._save_genesis_reference_crop(inputs[0], primary)
            if len(set(inputs)) != len(inputs):
                raise ValueError("Selecciona cuatro archivos de vista distintos.")
            if not messagebox.askyesno("CharacterGen privado",
                                       "¿Ejecutar el motor offline en este equipo?\n\n" +
                                       "\n".join(f"{label}: {Path(path).name}"
                                                 for label, path in zip(labels[mode], inputs)), parent=self):
                return
            settings = {"steps": self.steps.get(), "seed": self.seed.get()}
            validate_settings(**settings, faces=-1, guidance=5)
            data = {"engine": "charactergen", "inputs": inputs, "settings": settings,
                    "hashes": [fingerprint(path) for path in inputs]}
            if queue_only:
                self._register_character_gen(data, queue_only=True)
            else:
                self._register_character_gen(data)
        except (OSError, ValueError, sqlite3.Error, tk.TclError) as exc:
            messagebox.showerror("CharacterGen", str(exc), parent=self)

    def _register_character_gen(self, data, *, queue_only=False):
        if self.component_jobs is None:
            self.component_jobs = ComponentJobs(generation_recovery_directory() / "components.sqlite3")
        data = {**data, "orchestra": True} if queue_only else data
        identifier = self.component_jobs.add("CharacterGen privado", data)
        if queue_only:
            self.open_component_jobs()
            self.jobs_dialog.refresh()
        else:
            self._run_character_gen_job(identifier, data)

    def _run_character_gen_job(self, identifier, data):
        self.active_component_job = (identifier, self.component_jobs.start(identifier))
        self.cancel_event = cancelled = threading.Event()
        self.generation_active = True
        self.generate_button.state(["disabled"])
        self.oneclick_button.state(["disabled"])
        self.cancel_button.state(["!disabled"])
        self.progress.configure(mode="determinate", maximum=100, value=0)
        folder = generation_recovery_directory() / "CharacterGen" / identifier
        policy = self.resource_policy
        events = Queue()

        def review_views(paths):
            reviewed = []
            ready = threading.Event()
            events.put(("review", (paths, reviewed, ready)))
            while not cancelled.is_set() and not ready.wait(.2):
                pass
            return reviewed[0] if reviewed else None

        def work():
            try:
                result = run_character_gen(folder, data, cancelled,
                                           lambda index, label: events.put(("stage", (index, label))), policy,
                                           review_views=review_views)
            except CharacterGenCancelled:
                events.put(("cancelled", None))
            except Exception as exc:
                events.put(("failed", str(exc)))
            else:
                events.put(("complete", result))

        def poll():
            try:
                state, value = events.get_nowait()
            except Empty:
                self.after(100, poll)
                return
            if state == "stage":
                index, label = value
                self.progress.configure(value=50 * index)
                self.status.set(f"{index + 1}/2 · {label}")
                self.after(100, poll)
            elif state == "review":
                paths, reviewed, ready = value
                try:
                    if not cancelled.is_set():
                        reviewed.append(self._review_character_gen_views(paths))
                except (OSError, tk.TclError) as exc:
                    self.append_log(f"No se completó la revisión de vistas: {exc}")
                finally:
                    ready.set()
                self.after(100, poll)
            elif state == "cancelled" or cancelled.is_set():
                self._generation_cancelled(detail="CharacterGen cancelado. Reintenta desde la cola.")
            elif state == "failed":
                self._generation_failed(value)
            else:
                self._generation_finished(value)
                self.status.set("CharacterGen listo. Revisa la malla en la cola antes de preparar Unity.")
                self.open_component_jobs()

        threading.Thread(target=work, daemon=True).start()
        self.after(100, poll)

    def _review_character_gen_views(self, paths):
        thumbnails = []
        for path in paths:
            with Image.open(path) as source:
                tile = source.convert("RGBA")
                tile.thumbnail((160, 244))
            thumbnails.append(tile)
        dialog = tk.Toplevel(self)
        dialog.title("Revisar vistas sintéticas de CharacterGen")
        dialog.transient(self)
        dialog.grab_set()
        roles = ("Derecha", "Espalda", "Izquierda", "Frente")
        roles_by_view = []
        previews = []
        reviewed = []
        for column, (tile, role) in enumerate(zip(thumbnails, roles)):
            photo = ImageTk.PhotoImage(tile, master=dialog)
            previews.append(photo)
            ttk.Label(dialog, image=photo).grid(row=0, column=column, padx=4, pady=8)
            selection = tk.StringVar(dialog, value=role)
            roles_by_view.append(selection)
            ttk.Combobox(dialog, values=roles, textvariable=selection, state="readonly",
                         width=12).grid(row=1, column=column, padx=4)

        def accept():
            chosen = [value.get() for value in roles_by_view]
            if set(chosen) != set(roles):
                messagebox.showerror("CharacterGen", "Asigna cada ángulo a una sola vista.", parent=dialog)
                return
            reviewed.append([chosen.index(role) for role in roles])
            dialog.destroy()

        ttk.Button(dialog, text="Reconstruir con este orden", command=accept).grid(
            row=2, column=0, columnspan=2, padx=4, pady=8)
        ttk.Button(dialog, text="Dejar para después", command=dialog.destroy).grid(
            row=2, column=2, columnspan=2, padx=4, pady=8)
        self.wait_window(dialog)
        return reviewed[0] if reviewed else None

    def _choose_autorig_component(self, components):
        suggestion = suggest_body_candidate(components)
        if suggestion is not None:
            self.append_log("Candidato geométrico único. La anatomía queda pendiente de revisión.")
            return suggestion
        dialog = tk.Toplevel(self)
        dialog.title("Revisar candidato del cuerpo")
        dialog.geometry("760x560")
        dialog.transient(self)
        dialog.grab_set()
        ttk.Label(
            dialog,
            text="Elige el cuerpo principal. El resto de los componentes se conservará como geometría adjunta.",
            wraplength=720,
        ).pack(anchor="w", padx=12, pady=10)
        columns = ("source", "vertices", "faces", "bounds")
        tree = ttk.Treeview(dialog, columns=columns, show="headings", selectmode="browse")
        for key, title, width in (
            ("source", "Componente", 300), ("vertices", "Vértices", 100),
            ("faces", "Triángulos", 110), ("bounds", "Límites", 180),
        ):
            tree.heading(key, text=title)
            tree.column(key, width=width, stretch=key in ("source", "bounds"))
        tree.pack(fill="both", expand=True, padx=12)
        scrollbar = ttk.Scrollbar(dialog, orient="vertical", command=tree.yview)
        scrollbar.place(relx=.98, rely=.15, relheight=.69, anchor="ne")
        tree.configure(yscrollcommand=scrollbar.set)
        ordered = sorted(enumerate(components), key=lambda pair: pair[1]["faces"], reverse=True)
        for index, component in ordered:
            dimensions = np.asarray(component["bounds"][1]) - np.asarray(component["bounds"][0])
            tree.insert(
                "", "end", iid=str(index),
                values=(
                    component["name"] + (" · candidato geométrico" if component["id"] == suggestion else ""),
                    f"{component['vertices']:,}",
                    f"{component['faces']:,}",
                    " × ".join(f"{value:.4g}" for value in dimensions),
                ),
            )
            if component["id"] == suggestion:
                tree.selection_set(str(index))
                tree.see(str(index))
        result = []
        buttons = ttk.Frame(dialog, padding=12)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Cancelar", command=dialog.destroy).pack(side="right")

        def accept():
            selected = tree.selection()
            if not selected:
                messagebox.showinfo("Candidato del cuerpo", "Selecciona un componente para continuar.", parent=dialog)
                return
            result.append(components[int(selected[0])]["id"])
            dialog.destroy()

        ttk.Button(buttons, text="Usar componente seleccionado", command=accept).pack(side="right", padx=8)
        self.wait_window(dialog)
        return result[0] if result else None

    def _oneclick_mesh_avatar(self, source=None, *, geometry_source="reviewed_mesh", saved_front=None,
                             reuse_saved_front=False):
        if source is None and self.current_model_path and os.path.isfile(self.current_model_path):
            use_current = messagebox.askyesno(
                "Malla de entrada",
                f"¿Usar la malla actualmente cargada?\n{self.current_model_path}",
                parent=self,
            )
            if use_current:
                source = self.current_model_path
        if source is None:
            source = filedialog.askopenfilename(
                title="Seleccionar malla 3D existente",
                filetypes=[("Mallas 3D", "*.glb *.gltf *.obj *.stl *.ply")],
                parent=self,
            )
        if not source:
            return
        front_axis = 1
        if geometry_source == "charactergen":
            native_axis = verified_native_orientation(Path(source).absolute())
            if native_axis is not None:
                front_axis = native_axis
            else:
                faces_back = messagebox.askyesnocancel(
                    "Orientación del personaje",
                    "¿El personaje mira hacia atrás en la vista inicial (−Z)?\n\n"
                    "Sí: girar al frente estándar (+Z, exportaciones nativas de CharacterGen).\n"
                    "No: conservar la orientación actual.",
                    parent=self,
                )
                if faces_back is None:
                    return
                front_axis = -1 if faces_back else 1
        analysis = split_disconnected_components(source, weld_uv=geometry_source == "charactergen")
        if analysis["status"] != "available":
            messagebox.showerror("AutoRig", analysis.get("reason", "No se pudo analizar la malla."), parent=self)
            return
        component_id = self._choose_autorig_component(analysis["components"])
        if component_id is None:
            return
        neural_checks = None
        if geometry_source == "charactergen":
            neural_checks = self._review_neural_anatomy()
            if neural_checks is None:
                return

        reuse_front = saved_front and (reuse_saved_front or messagebox.askyesno(
            "Referencia frontal del trabajo",
            "¿Usar la vista frontal sintética conservada en la cola?" if saved_front[1]
            else "¿Usar la vista frontal proporcionada al registrar este trabajo?",
            parent=self,
        ))
        paths = (saved_front[0],) if reuse_front else filedialog.askopenfilenames(
            title="Seleccionar una referencia frontal y, opcionalmente, lateral/posterior",
            filetypes=[("Imágenes", "*.png *.jpg *.jpeg *.webp *.bmp")],
            parent=self,
        )
        if not paths:
            return
        try:
            if len(paths) == 1:
                views, review = {"front": paths[0]}, {}
            else:
                views, review = classify_reference_set(paths)
            if "front" not in views:
                raise ValueError("Nombra o selecciona una referencia frontal antes de generar.")
            if len(paths) > 1:
                labels = {"front": "Frontal", "side": "Lateral", "back": "Posterior", **REVIEW_REFERENCE_LABELS}
                mapping = "\n".join(
                    f"{labels.get(name, name)}: {path}" for name, path in (views | review).items()
                )
                if not messagebox.askyesno("Confirmar referencias", mapping, parent=self):
                    return
            front_source = views["front"]
            sheet_regions = [] if reuse_front else self._review_character_sheet(front_source)
            if sheet_regions is None:
                return
            reference_records = list(sheet_regions)
            for region in sheet_regions:
                role = region["view"]
                if not region.get("confirmed"):
                    continue
                cropped = self._save_genesis_reference_crop(front_source, region)
                if role in ("front", "side", "back"):
                    views[role] = cropped
                elif role in REVIEW_REFERENCE_LABELS:
                    review[role] = cropped
            for role, path in (views | review).items():
                if any(record.get("view") == role and
                       os.path.normcase(os.path.realpath(record["path"])) ==
                       os.path.normcase(os.path.realpath(path)) for record in reference_records):
                    continue
                reference_records.append({
                    "id": f"oneclick-{role}-{uuid4().hex[:12]}",
                    "path": str(Path(path).resolve()),
                    "view": role,
                    "bbox": [0, 0, 1, 1],
                    "primary": False,
                    "confirmed": True,
                    "origin": "charactergen-synthetic" if reuse_front and saved_front[1] else "manual",
                })
            if len(review) > 3:
                raise ValueError("El flujo actual conserva hasta tres referencias auxiliares de revisión.")
        except (OSError, ValueError) as exc:
            messagebox.showerror("Referencias", str(exc), parent=self)
            return
        folder = filedialog.askdirectory(title="Carpeta para el paquete de avatar", parent=self)
        if not folder:
            return
        workdir = Path(tempfile.mkdtemp(prefix="AETHRYX-OneClick-", dir=folder))
        try:
            settings = {
                "steps": self.steps.get(),
                "faces": self.faces.get(),
                "seed": self.seed.get(),
                "guidance": self.guidance.get(),
            }
            validate_settings(**settings)
        except (ValueError, tk.TclError) as exc:
            messagebox.showerror("Parámetros", str(exc), parent=self)
            return
        self._run_oneclick_mesh_project(source, workdir, component_id, views,
                                        self.oneclick_profile.get(), settings, reference_records,
                                        geometry_source, front_axis, neural_checks)

    def _review_neural_anatomy(self):
        dialog = tk.Toplevel(self)
        dialog.title("Revisión anatómica para AutoRig")
        dialog.transient(self)
        dialog.grab_set()
        ttk.Label(dialog, text="Marca solo lo que puedas confirmar en la vista previa.",
                  padding=12).pack(anchor="w")
        checks = {key: tk.BooleanVar(master=dialog, value=False) for key in REVIEW_LABELS}
        result = []
        for key, label in REVIEW_LABELS.items():
            ttk.Checkbutton(dialog, text=label, variable=checks[key]).pack(anchor="w", padx=12, pady=4)

        def checked():
            proceed.state(["!disabled"] if all(check.get() for check in checks.values()) else ["disabled"])

        def accept():
            result.append({key: check.get() for key, check in checks.items()})
            dialog.destroy()

        buttons = ttk.Frame(dialog, padding=12)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Volver a revisión", command=dialog.destroy).pack(side="right")
        proceed = ttk.Button(buttons, text="Confirmar para AutoRig", command=accept)
        proceed.pack(side="right", padx=8)
        for check in checks.values():
            check.trace_add("write", lambda *_: checked())
        checked()
        self.wait_window(dialog)
        return result[0] if result else None

    def _run_oneclick_mesh_project(self, source, folder, component_id, views, profile, settings,
                                   reference_records, geometry_source="reviewed_mesh", front_axis=1, neural_checks=None):
        self.cancel_event = cancelled = threading.Event()
        self.generation_active = True
        self.generate_button.state(["disabled"])
        self.oneclick_button.state(["disabled"])
        self.cancel_button.state(["!disabled"])
        self.progress.configure(mode="determinate", maximum=100, value=0)
        events = Queue()

        def work():
            try:
                result = create_mesh_project(
                    source, folder, component_id, views, profile,
                    cancelled=cancelled,
                    on_stage=lambda index, label: events.put(("stage", (index, label))),
                    reference_records=reference_records,
                    geometry_source=geometry_source,
                    front_axis=front_axis,
                    neural_checks=neural_checks,
                    **settings,
                )
            except OneClickCancelled:
                events.put(("cancelled", None))
            except Exception as exc:
                events.put(("failed", str(exc)))
            else:
                events.put(("complete", result))

        def poll():
            while True:
                try:
                    status, value = events.get_nowait()
                except Empty:
                    self.after(100, poll)
                    return
                if status == "stage":
                    index, label = value
                    self.progress.configure(value=100 * (index + 1) / 4)
                    if not cancelled.is_set():
                        self.status.set(f"{index + 1}/4 · {label}")
                    continue
                if status == "cancelled" or cancelled.is_set():
                    self._generation_cancelled(detail=f"Cancelado. Los archivos parciales se conservaron en {folder}.")
                elif status == "failed":
                    self._generation_failed(value)
                else:
                    self.generation_active = False
                    self.cancel_button.state(["disabled"])
                    self.append_log(
                        f"OneClick: {value['components_preserved']} componentes preservados; "
                        f"vista(s) para color={', '.join(value['reference_views'])}; "
                        "reconstrucción multivista=False."
                    )
                    self._queue_avatar_delivery(value["project"], folder, profile=profile)
                return

        threading.Thread(target=work, daemon=True).start()
        self.after(100, poll)

    def reconstruct_anatomy(self):
        if not self._workspace_available():
            return
        dialog = AnatomyDialog(self, self.reference_regions)
        if self.anatomy_setup:
            try:
                dialog.load_setup(self.anatomy_setup)
            except (OSError, ValueError, KeyError, TypeError) as exc:
                dialog.status.set(f"No se pudo recuperar el ajuste. {exc}")
        self.wait_window(dialog)
        if dialog.result is None:
            if dialog.draft is not None:
                self.anatomy_setup = dialog.draft
            if dialog.triposg_crop:
                self.image_path.set(dialog.triposg_crop)
                self._load_reference_preview()
                self.status.set("Recorte semántico cargado para la próxima generación TripoSG.")
            return
        body, patches = dialog.result
        setup = Path(body).parent / "referencias.json"
        if setup.is_file():
            self.anatomy_setup = json.loads(setup.read_text(encoding="utf-8"))
        self.append_log(f"Genesis: cuerpo base guardado en {body}")
        if patches:
            self.append_log(f"Genesis: parches de referencia disponibles para importar en {patches}")
        modular = Path(body).parent / "avatar-modular.glb"
        if modular.is_file():
            self.append_log(f"Genesis: avatar articulado guardado en {modular.with_name('avatar-articulado.glb')}")
        self.load_model(str(modular if modular.is_file() else body), edit=True)

    def _hidden_component_nodes(self):
        return [part["node"] for part, artist in zip(self.model_parts, self.mesh_artists)
                if not artist.get_visible()]

    def _apply_hidden_component_nodes(self, hidden):
        hidden = set(hidden)
        for index, part in enumerate(self.model_parts):
            visible = part["node"] not in hidden
            self.mesh_artists[index].set_visible(visible)
            self.scene_tree.item(self.part_to_tree[index], text=f"[{'x' if visible else ' '}] {part['node']}")
        self.model_canvas.draw_idle()

    def manage_components(self, *, candidate=None):
        if not self._workspace_available():
            return
        dialog = ComponentDialog(self, self.loaded_scene, self._hidden_component_nodes(), candidate=candidate)
        self.wait_window(dialog)
        if dialog.result is None:
            return
        path, hidden = dialog.result
        if path:
            self.load_model(path, edit=True, hidden=hidden)
        elif self.loaded_scene is not None:
            self.checkpoint_scene_change()
            self._apply_hidden_component_nodes(hidden)

    def open_kiria_tools(self):
        if self.generation_active or self.engine_probe_active:
            window = getattr(self, "_kiria_activity_window", None)
            if window is not None and window.winfo_exists():
                window.lift()
                return
            window = self._kiria_activity_window = tk.Toplevel(self)
            window.title("KIRIA · Actividad local")
            window.transient(self)
            window.configure(background=BG)
            panel = ttk.Frame(window, padding=16)
            panel.pack(fill="both", expand=True)
            ttk.Label(panel, textvariable=self.status, wraplength=550).pack(anchor="w")
            ttk.Label(panel, textvariable=self.oneclick_resources, wraplength=550).pack(anchor="w", pady=(6, 0))
            ttk.Button(panel, text="Cerrar", command=window.destroy).pack(anchor="e", pady=(8, 0))
            return
        if not self._workspace_available():
            return
        nodes = [self.model_parts[index]["node"] for index in self._selected_part_indices()]
        dialog = KiriaDialog(self, self._kiria_context(), self.loaded_scene, nodes, self._hidden_component_nodes())
        self.wait_window(dialog)
        requested = getattr(dialog, "genesis_action", None)
        if requested:
            handlers = {"import": self.choose_image, "sheet": self.analyze_character_sheet,
                        "anatomy": self.reconstruct_anatomy, "components": self.manage_components}
            handlers[requested]()
            return
        if dialog.jobs_requested:
            self.open_component_jobs()
            return
        if dialog.creation_requested:
            self.create_avatar_from_image()
            return
        if dialog.delivery_requested:
            self.build_avatar_delivery()
            return
        if dialog.result:
            path, hidden, action = dialog.result
            self.append_log(f"KIRIA · {action} · {', '.join(nodes)}")
            if path:
                self.load_model(path, edit=True, hidden=hidden)
            else:
                self.checkpoint_scene_change()
                self._apply_hidden_component_nodes(hidden)

    def refine_texture(self):
        from aethryx_materials import refine_surface
        def pick(title):
            return filedialog.askopenfilename(parent=self,title=title,filetypes=[("PNG","*.png")])
        source=pick("Textura de color para refinar")
        if not source:
            return
        skin=pick("Máscara de piel · cancelar para omitir")
        detail=pick("Máscara de detalle · cancelar para omitir")
        if not (skin or detail):
            return
        tone=colorchooser.askcolor(parent=self,title="Tono de piel")[0] if skin else (0,0,0)
        if tone is None:
            return
        output=filedialog.asksaveasfilename(parent=self,title="Guardar copia PNG nueva",
                                            defaultextension=".png",filetypes=[("PNG","*.png")])
        if not output:
            return
        try:
            with Image.open(source) as im:
                pixels=np.asarray(im.convert("RGBA"))
            def mask(path):
                if not path:
                    return np.zeros(pixels.shape[:2],np.uint8)
                with Image.open(path) as image:
                    return np.asarray(image.convert("L"))
            refined=refine_surface(pixels,mask(skin)*(.32/255),mask(detail)>0,tone)
            with open(output,"xb") as stream:
                Image.fromarray(refined).save(stream,format="PNG")
            self.status.set(f"Textura refinada · {Path(output).name}")
        except (ValueError,OSError) as exc:
            messagebox.showerror("Refinar textura",str(exc),parent=self)

    def edit_atlas_color(self):
        """Write a local atlas variant while keeping the current project and source file."""
        source = filedialog.askopenfilename(
            parent=self, title="Elegir GLB con atlas Base Color", filetypes=[("Malla GLB", "*.glb")],
        )
        if not source:
            return
        mask_path = filedialog.askopenfilename(
            parent=self, title="Elegir máscara de escala de grises del atlas", filetypes=[("PNG", "*.png")],
        )
        if not mask_path:
            return
        rgb, _ = colorchooser.askcolor(parent=self, title="Color de la región")
        if rgb is None:
            return
        destination = filedialog.asksaveasfilename(
            parent=self, title="Guardar una variante GLB nueva", defaultextension=".glb",
            filetypes=[("Malla GLB", "*.glb")],
        )
        if not destination:
            return
        if Path(destination).suffix.lower() != ".glb" or Path(destination).exists():
            messagebox.showerror("Corrección de atlas", "Elige un archivo GLB nuevo.", parent=self)
            return

        def work():
            try:
                from scripts.repair_identity_atlas import export_variant
                with Image.open(mask_path) as mask:
                    count = export_variant(source, destination, [(mask, rgb)])
            except Exception as exc:
                self.after(0, lambda error=str(exc): messagebox.showerror("Corrección de atlas", error, parent=self))
                self.after(0, lambda: self.status.set("Error al corregir el atlas."))
                return
            self.after(0, lambda: self.status.set(f"Variante guardada · {count} texeles · {Path(destination).name}"))

        self.status.set("Verificando y aplicando máscara al atlas…")
        threading.Thread(target=work, daemon=True).start()

    def reduce_atlas_faces(self):
        title = "Reducir triángulos con atlas"
        filetypes = [("Malla GLB", "*.glb")]
        source = filedialog.askopenfilename(parent=self, title="GLB estático con atlas", filetypes=filetypes)
        if not source:
            return
        target = simpledialog.askinteger(title, "Objetivo de triángulos", minvalue=4, parent=self)
        if target is None:
            return
        destination = filedialog.asksaveasfilename(
            parent=self, title="Guardar una variante GLB nueva", defaultextension=".glb", filetypes=filetypes,
        )
        if not destination:
            return

        def finish(report):
            if report["status"] == "review_candidate":
                self.status.set(f"Variante para revisión · {report['faces_out']:,} triángulos")
            else:
                self.status.set("Reducción rechazada por los controles de geometría.")
            messagebox.showinfo(
                title, f"{self.status.get()}\nOriginal: {report['faces_in']:,} · "
                f"Objetivo: {target:,} · Resultado evaluado: {report['faces_out']:,}", parent=self,
            )

        def work():
            try:
                from scripts.retopology_atlas import export_proposal
                report = export_proposal(source, destination, target)
            except Exception as exc:
                self.after(0, lambda: self.status.set("Error al reducir los triángulos."))
                self.after(0, lambda error=str(exc): messagebox.showerror(title, error, parent=self))
                return
            self.after(0, finish, report)

        self.status.set("Reduciendo y verificando geometría, UV y atlas…")
        threading.Thread(target=work, daemon=True).start()

    def open_visual_comparison(self, paths=None):
        """Open two local evidence images without altering the active project."""
        if paths is None:
            selected = []
            for title in ("Elegir imagen de referencia", "Elegir captura del candidato"):
                path = filedialog.askopenfilename(
                    parent=self, title=title, filetypes=[("Imágenes", "*.png *.jpg *.jpeg *.webp")],
                )
                if not path:
                    return None
                selected.append(path)
            paths = selected
        paths = tuple(paths)
        if len(paths) != 2:
            raise ValueError("Se necesitan una referencia y una captura.")
        previews = []
        try:
            for path in paths:
                with Image.open(path) as image:
                    image.thumbnail((540, 690))
                    previews.append(image.convert("RGB"))
        except (OSError, Image.DecompressionBombError) as exc:
            messagebox.showerror("Comparación visual", f"No se pudo abrir la imagen. {exc}", parent=self)
            return None

        dialog = tk.Toplevel(self)
        dialog.title("Comparación visual")
        dialog.resizable(True, True)
        dialog.columnconfigure((0, 1), weight=1)
        dialog.rowconfigure(1, weight=1)
        dialog.preview_images = [ImageTk.PhotoImage(image, master=dialog) for image in previews]
        for column, (label, path, photo) in enumerate(
            zip(("Referencia", "Candidato"), paths, dialog.preview_images, strict=True)
        ):
            ttk.Label(dialog, text=f"{label} · {os.path.basename(path)}").grid(
                row=0, column=column, padx=12, pady=(10, 6),
            )
            ttk.Label(dialog, image=photo).grid(row=1, column=column, padx=12, pady=(0, 12))
        return dialog


    def inspect_master(self):
        executable = find_blender(getattr(self, "_bridge_exe", None))
        if not executable:
            return messagebox.showerror("Artistic Master","Configura Blender para abrir el maestro editable.")
        path = filedialog.askopenfilename(parent=self, filetypes=[("Blender","*.blend")])
        if path:
            try:
                subprocess.Popen([str(executable),"--disable-autoexec",os.path.abspath(path)])
            except OSError as exc:
                messagebox.showerror("Artistic Master",str(exc),parent=self)

    def fit_sections(self):
        if not self._workspace_available():
            return
        from vision_dialog import open_sections
        open_sections(self)

    def reference_vision(self):
        if self._workspace_available():
            from vision_dialog import open_vision
            open_vision(self)

    def analyze_character_sheet(self):
        if not self._workspace_available():
            return
        current_image = self.image_path.get().strip()
        options = {
            "title": "Seleccionar hoja de personaje",
            "filetypes": [("Imágenes", "*.png *.jpg *.jpeg *.webp *.bmp")],
        }
        if current_image and os.path.isfile(current_image):
            options["initialdir"] = os.path.dirname(current_image)
            options["initialfile"] = os.path.basename(current_image)
        path = filedialog.askopenfilename(**options)
        if not path:
            return

        existing = [
            region
            for region in self.reference_regions
            if os.path.normcase(os.path.realpath(region["path"])) == os.path.normcase(os.path.realpath(path))
        ]
        dialog = CharacterSheetDialog(self, path, existing)
        self.wait_window(dialog)
        if dialog.result is None:
            return
        other_sources = [
            dict(region)
            for region in self.reference_regions
            if os.path.normcase(os.path.realpath(region["path"])) != os.path.normcase(os.path.realpath(path))
        ]
        if any(region["primary"] for region in dialog.result):
            for region in other_sources:
                region["primary"] = False
        try:
            self.reference_regions = validate_reference_regions(other_sources + dialog.result)
            self.avatar_nodes = build_avatar_scene_graph(
                self.reference_regions,
                self.model_stats,
            )
        except ValueError as exc:
            messagebox.showerror("Referencias no válidas", str(exc))
            return
        self.image_path.set(path)
        self._load_reference_preview()
        self.status.set(f"Referencias aplicadas: {len(dialog.result)}")
        self.append_log(f"Referencias analizadas: {len(dialog.result)}")
        if dialog.generate_requested:
            self.generate()

    @staticmethod
    def _same_path(first, second):
        return os.path.normcase(os.path.realpath(first)) == os.path.normcase(os.path.realpath(second))

    def choose_output(self):
        path = filedialog.asksaveasfilename(
            title="Guardar modelo generado",
            defaultextension=".glb",
            filetypes=[("GLB", "*.glb")],
        )
        if path:
            self.output_path.set(path)

    def choose_model(self):
        if not self._workspace_available():
            return
        path = filedialog.askopenfilename(
            title="Importar malla 3D",
            filetypes=[
                ("Mallas 3D", "*.glb *.gltf *.obj *.stl *.ply"),
                ("Todos los archivos", "*.*"),
            ],
        )
        if path:
            self.load_model(path)

    def load_model(self, path, *, edit=False, hidden=None):
        if not os.path.isfile(path):
            messagebox.showerror("No se encontro el archivo", path)
            return
        if os.path.splitext(path)[1].lower() not in SUPPORTED_MODELS:
            messagebox.showerror("Formato no compatible", "El visor acepta GLB, GLTF, OBJ, STL y PLY.")
            return

        self.load_request_id += 1
        request_id = self.load_request_id
        self.model_loading = True
        self.status.set(f"Cargando malla: {os.path.basename(path)}")
        self.append_log(f"Importando malla: {path}")
        threading.Thread(target=self._prepare_model, args=(request_id, path, edit, hidden), daemon=True).start()

    def _prepare_model(self, request_id, path, edit=False, hidden=None):
        try:
            scene = trimesh.load(path, force="scene")
            if isinstance(scene, trimesh.Trimesh):
                wrapper = trimesh.Scene()
                wrapper.add_geometry(scene, node_name=os.path.basename(path), geom_name="mesh")
                scene = wrapper

            parts = []
            nodes = list(scene.graph.nodes_geometry)
            for index, node_name in enumerate(nodes):
                transform, geometry_name = scene.graph[node_name]
                source_mesh = scene.geometry[geometry_name]
                if not isinstance(source_mesh, trimesh.Trimesh):
                    continue
                preview_mesh = source_mesh.copy()
                if node_name == BODY:
                    mask = visible_body_faces(preview_mesh)
                    if not mask.all():
                        preview_mesh.update_faces(mask)
                        preview_mesh.remove_unreferenced_vertices()
                preview_mesh.apply_transform(transform)
                vertices = np.asarray(preview_mesh.vertices, dtype=np.float32)
                faces = np.asarray(preview_mesh.faces, dtype=np.int32)
                if len(faces) == 0:
                    continue
                color = self._preview_color(preview_mesh, index)
                if len(faces) > MAX_PREVIEW_FACES:
                    mesh_set = self._decimate_preview(vertices, faces)
                    vertices = mesh_set.current_mesh().vertex_matrix().astype(np.float32)
                    faces = mesh_set.current_mesh().face_matrix().astype(np.int32)
                    # Transfer only preview samples. Original UV seams stay on the source.
                    sample_faces = self._preview_sample_faces(preview_mesh, vertices, faces)
                else:
                    sample_faces = faces
                texture_color = self._preview_texture_color(preview_mesh, sample_faces)
                if texture_color is not None:
                    color = texture_color
                parts.append(
                    {
                        "node": str(node_name),
                        "geometry": str(geometry_name),
                        "vertices": vertices,
                        "faces": faces,
                        "source_vertices": len(source_mesh.vertices),
                        "source_faces": len(source_mesh.faces),
                        "color": color,
                    }
                )

            if not parts:
                raise ValueError("El archivo no contiene geometria de malla visible.")

            geometries = [
                mesh for mesh in scene.geometry.values() if isinstance(mesh, trimesh.Trimesh)
            ]
            bounds = scene.bounds
            stats = {
                "objects": len(parts),
                "geometries": len(geometries),
                "vertices": sum(part["source_vertices"] for part in parts),
                "faces": sum(part["source_faces"] for part in parts),
                "watertight": all(mesh.is_watertight for mesh in geometries),
                "bounds": bounds,
            }
            self.after(0, lambda: self._finish_model_load(request_id, path, scene, parts, stats, edit, hidden))
        except Exception as exc:
            self.after(0, lambda error=str(exc): self._model_load_failed(request_id, error))

    @staticmethod
    def _preview_sample_faces(mesh, vertices, faces):
        if getattr(mesh.visual, "uv", None) is None:
            return np.empty((0, 3), dtype=int)
        from scipy.spatial import cKDTree
        centers = vertices[faces].mean(axis=1)
        nearest = cKDTree(mesh.triangles_center).query(centers)[1]
        return mesh.faces[nearest]

    @staticmethod
    def _preview_texture_color(mesh, faces):
        visual = mesh.visual
        uv = getattr(visual, "uv", None)
        material = getattr(visual, "material", None)
        texture = getattr(material, "baseColorTexture", None)
        if uv is None or texture is None or len(uv) != len(mesh.vertices):
            return None
        coords = np.asarray(uv, dtype=float)[faces]
        if not np.isfinite(coords).all():
            return None
        # Keep UV samples on the correct side of the cylindrical seam.
        if mesh.metadata.get("aethryx_uv_projection") == "cylindrical":
            wrap = np.ptp(coords[:, :, 0], axis=1) > .5
            coords[wrap, :, 0] += coords[wrap, :, 0] < .5
        sample = coords.mean(axis=1)
        sample[:, 0] %= 1
        colors = material.to_color(sample)
        if colors is None:
            return None
        factor = getattr(material, "baseColorFactor", None)
        # glTF factors are linear. Matplotlib displays the sampled sRGB colors directly.
        tint = 1.0
        if factor is not None:
            linear = np.asarray(factor, dtype=float)[:3] / 255.0
            tint = np.where(linear <= .0031308, 12.92 * linear, 1.055 * linear ** (1 / 2.4) - .055)
        return np.clip(np.asarray(colors)[:, :3] / 255.0 * tint, 0, 1)

    @staticmethod
    def _preview_color(mesh, index):
        visual = getattr(mesh, "visual", None)
        colors = None
        if visual is not None and getattr(visual, "kind", None) == "vertex":
            colors = getattr(visual, "vertex_colors", None)
        elif visual is not None and getattr(visual, "kind", None) == "face":
            colors = getattr(visual, "face_colors", None)
        if colors is not None and len(colors):
            color = np.asarray(colors, dtype=np.float64)[:, :3].mean(axis=0)
            if color.max() > 1:
                color /= 255.0
            return tuple(np.clip(color, 0, 1))

        material = getattr(visual, "material", None)
        for attribute in ("baseColorFactor", "diffuse"):
            factor = getattr(material, attribute, None)
            if factor is not None:
                color = np.asarray(factor, dtype=np.float64)[:3]
                if color.max() > 1:
                    color /= 255.0
                return tuple(np.clip(color, 0, 1))

        palette = (ACCENT, CYAN, GOLD, "#a78bfa", "#6ee7b7")
        return palette[index % len(palette)]

    @staticmethod
    def _decimate_preview(vertices, faces):
        import pymeshlab

        mesh_set = pymeshlab.MeshSet()
        mesh_set.add_mesh(pymeshlab.Mesh(vertex_matrix=vertices, face_matrix=faces))
        mesh_set.meshing_decimation_quadric_edge_collapse(targetfacenum=MAX_PREVIEW_FACES)
        return mesh_set

    def _finish_model_load(self, request_id, path, scene, parts, stats, edit, hidden=None):
        if request_id != self.load_request_id:
            return
        if edit and self.loaded_scene is not None:
            if hidden is None:
                hidden = self._hidden_component_nodes()
            self.checkpoint_scene_change()
        else:
            self.scene_history.clear()
            self.scene_future.clear()
        self._show_model(request_id, path, scene, parts, stats)
        if hidden:
            self._apply_hidden_component_nodes(hidden)

    def _show_model(self, request_id, path, scene, parts, stats):
        if request_id != self.load_request_id:
            return
        self.model_loading = False
        self.loaded_scene = scene
        self.model_parts = parts
        self.model_stats = stats
        self.mesh_artists = []
        self.tree_to_part.clear()
        self.part_to_tree.clear()

        for item in self.scene_tree.get_children():
            self.scene_tree.delete(item)
        self.model_axes.clear()
        self.model_axes.set_facecolor(PANEL)
        self.model_axes.set_title(os.path.basename(path), color=TEXT, pad=14)

        for index, part in enumerate(parts):
            artist = Poly3DCollection(
                part["vertices"][part["faces"]],
                facecolors=part["color"],
                edgecolor="none",
                linewidth=0,
                antialiased=False,
                shade=not isinstance(part["color"], np.ndarray),
            )
            self.model_axes.add_collection3d(artist)
            self.mesh_artists.append(artist)
            part["shaded_color"] = part["color"] if isinstance(part["color"], np.ndarray) else artist.get_facecolor()
            item_id = f"object-{index}"
            label = part["node"] if part["node"] != part["geometry"] else part["node"]
            self.scene_tree.insert("", "end", iid=item_id, text=f"[x] {label}")
            self.tree_to_part[item_id] = index
            self.part_to_tree[index] = item_id

        self.apply_display_mode()
        self._fit_bounds(stats.get("bounds"))
        self.model_axes.view_init(elev=15, azim=225)
        self.apply_view_settings()
        self.model_canvas.draw_idle()
        self.current_model_path = path
        self._update_object_inspector()
        self.divine.show_scene(scene)
        self.status.set(f"Malla cargada: {os.path.basename(path)}")
        self.append_log(
            f"Malla cargada: {stats['objects']} objeto(s), {stats['vertices']:,} vertices, {stats['faces']:,} caras."
        )

    def _model_load_failed(self, request_id, error):
        if request_id != self.load_request_id:
            return
        self.model_loading = False
        self.status.set("No se pudo cargar la malla")
        self.append_log(f"Error al importar malla: {error}")
        messagebox.showerror("Error al importar malla", error)

    def _fit_bounds(self, bounds=None):
        if not self.model_parts:
            return
        if bounds is None:
            vertices = np.concatenate([part["vertices"] for part in self.model_parts], axis=0)
            minimum, maximum = vertices.min(axis=0), vertices.max(axis=0)
        else:
            minimum, maximum = np.asarray(bounds[0]), np.asarray(bounds[1])
        center = (minimum + maximum) / 2
        radius = max(float((maximum - minimum).max()) / 2, 1e-4)
        self.model_axes.set_xlim(center[0] - radius, center[0] + radius)
        self.model_axes.set_ylim(center[1] - radius, center[1] + radius)
        self.model_axes.set_zlim(center[2] - radius, center[2] + radius)
        self.model_axes.set_box_aspect((1, 1, 1), zoom=1.24)

    def frame_model(self):
        if not self.model_parts:
            self.status.set("Importa una malla para encuadrar la vista.")
            return
        self._fit_bounds(self.model_stats.get("bounds"))
        self.model_canvas.draw_idle()

    def set_camera(self, name):
        cameras = {
            "front": (0, -90),
            "side": (0, 0),
            "back": (0, 90),
            "top": (90, -90),
        }
        elevation, azimuth = cameras[name]
        self.model_axes.view_init(elev=elevation, azim=azimuth)
        self.model_canvas.draw_idle()

    def apply_view_settings(self):
        self.model_axes.set_proj_type(self.projection.get())
        if self.grid_visible.get():
            self.model_axes.set_axis_on()
            self.model_axes.grid(True, color="#3a4352", alpha=0.45)
            self.model_axes.tick_params(colors=MUTED, labelsize=7)
        else:
            self.model_axes.set_axis_off()
        self.model_canvas.draw_idle()

    def apply_display_mode(self):
        wireframe = self.display_mode.get() == "wireframe"
        for index, artist in enumerate(self.mesh_artists):
            if wireframe:
                artist.set_edgecolor("#d8e0ec")
                artist.set_linewidth(0.18)
                artist.set_facecolor((0.08, 0.1, 0.14, 0.06))
            else:
                artist.set_edgecolor("none")
                artist.set_linewidth(0)
                artist.set_facecolor(self.model_parts[index]["shaded_color"])
                artist.set_alpha(1.0)
        self.model_canvas.draw_idle()

    def _zoom_model(self, event):
        if event.inaxes is not self.model_axes or event.button not in ("up", "down"):
            return
        factor = 0.85 if event.button == "up" else 1.18
        for getter, setter in (
            (self.model_axes.get_xlim3d, self.model_axes.set_xlim3d),
            (self.model_axes.get_ylim3d, self.model_axes.set_ylim3d),
            (self.model_axes.get_zlim3d, self.model_axes.set_zlim3d),
        ):
            low, high = getter()
            center = (low + high) / 2
            half_range = (high - low) * factor / 2
            setter(center - half_range, center + half_range)
        self.model_canvas.draw_idle()

    def _selected_part_indices(self):
        return [
            self.tree_to_part[item]
            for item in self.scene_tree.selection()
            if item in self.tree_to_part
        ]

    def select_all_objects(self):
        self.scene_tree.selection_set(self.scene_tree.get_children())
        self._update_object_inspector()

    def deselect_all_objects(self):
        self.scene_tree.selection_remove(self.scene_tree.selection())
        self._update_object_inspector()

    def invert_object_selection(self):
        selected = set(self.scene_tree.selection())
        items = self.scene_tree.get_children()
        self.scene_tree.selection_set([item for item in items if item not in selected])
        self._update_object_inspector()

    def toggle_selected_visibility(self):
        indices = self._selected_part_indices()
        if not indices:
            self.status.set("Selecciona uno o mas objetos de la escena.")
            return
        self.checkpoint_scene_change()
        for index in indices:
            artist = self.mesh_artists[index]
            visible = not artist.get_visible()
            artist.set_visible(visible)
            item = self.part_to_tree[index]
            label = self.model_parts[index]["node"]
            self.scene_tree.item(item, text=f"[{'x' if visible else ' '}] {label}")
        self.model_canvas.draw_idle()

    def isolate_selection(self):
        selected = set(self._selected_part_indices())
        if not selected:
            self.status.set("Selecciona los objetos que quieras aislar.")
            return
        if all(artist.get_visible() == (index in selected) for index, artist in enumerate(self.mesh_artists)):
            return
        self.checkpoint_scene_change()
        for index, artist in enumerate(self.mesh_artists):
            visible = index in selected
            artist.set_visible(visible)
            label = self.model_parts[index]["node"]
            self.scene_tree.item(self.part_to_tree[index], text=f"[{'x' if visible else ' '}] {label}")
        self.model_canvas.draw_idle()

    def show_all_objects(self):
        if all(artist.get_visible() for artist in self.mesh_artists):
            return
        self.checkpoint_scene_change()
        for index, artist in enumerate(self.mesh_artists):
            artist.set_visible(True)
            self.scene_tree.item(
                self.part_to_tree[index],
                text=f"[x] {self.model_parts[index]['node']}",
            )
        self.model_canvas.draw_idle()

    def _update_object_inspector(self):
        indices = self._selected_part_indices()
        if not indices:
            stats = self.model_stats
            if stats:
                self.object_summary.set(f"{stats['objects']} objeto(s) en escena")
                self.inspector_text.set(
                    f"Escena completa\n"
                    f"{stats['vertices']:,} vertices\n"
                    f"{stats['faces']:,} caras\n"
                    f"Manifold cerrado: {'si' if stats['watertight'] else 'no'}"
                )
            else:
                self.object_summary.set("Sin malla cargada")
                self.inspector_text.set("Importa un modelo para inspeccionar sus datos.")
            return
        index = indices[0]
        part = self.model_parts[index]
        self.inspector_text.set(
            f"Objeto: {part['node']}\n"
            f"Geometria: {part['geometry']}\n"
            f"Vertices de vista: {len(part['vertices']):,}\n"
            f"Caras de vista: {len(part['faces']):,}\n"
            "La decimacion afecta solo la vista previa."
        )

    def show_mesh_statistics(self):
        if not self.model_stats:
            messagebox.showinfo("Estadisticas de malla", "Importa primero una malla 3D.")
            return
        stats = self.model_stats
        bounds = stats["bounds"]
        bounds = np.asarray(bounds) if bounds is not None else np.empty((0, 3))
        dimensions = bounds[1] - bounds[0] if bounds.shape == (2, 3) else np.zeros(3)
        messagebox.showinfo(
            "Estadisticas de malla",
            f"Objetos: {stats['objects']}\n"
            f"Geometrias: {stats['geometries']}\n"
            f"Vertices fuente: {stats['vertices']:,}\n"
            f"Caras fuente: {stats['faces']:,}\n"
            f"Cerrada (watertight): {'si' if stats['watertight'] else 'no'}\n"
            f"Dimensiones locales: {dimensions[0]:.4g} x {dimensions[1]:.4g} x {dimensions[2]:.4g}",
        )

    def show_engine_inventory(self):
        engines = []
        for engine in engine_catalog():
            state = "disponible" if engine.available else "no disponible"
            engines.append(
                f"{engine.name}: {state}; monovista={engine.single_view}; "
                f"multivista={engine.multi_view}; licencia={engine.license}; "
                f"comercial={engine.commercial_review}"
            )
        tools = []
        for tool in tool_catalog():
            state = "disponible" if tool["available"] else "no disponible"
            tools.append(f"{tool['name']}: {state}")
        viewers = []
        for viewer in viewer_catalog():
            state = "disponible" if viewer.available else "no disponible"
            viewers.append(
                f"{viewer.name}: {state}; GPU={viewer.gpu_accelerated}; {viewer.reason}"
            )
        messagebox.showinfo(
            "Motores y herramientas",
            "Motores\n" + "\n".join(engines)
            + "\n\nHerramientas\n" + "\n".join(tools)
            + "\n\nVisores\n" + "\n".join(viewers),
        )

    def _kiria_context(self):
        hidden_components = set(self._hidden_component_nodes())
        queue = None
        neural_queue = None
        neural_resources = None
        jobs_path = generation_recovery_directory() / "components.sqlite3"
        if jobs_path.is_file():
            try:
                queue = {}
                neural_queue = {}
                for row in ComponentJobs(jobs_path).entries():
                    state = row["status"]
                    queue[state] = queue.get(state, 0) + 1
                    if row["parameters"].get("engine") in ("charactergen", "genesis_neural"):
                        neural_queue[state] = neural_queue.get(state, 0) + 1
                        identifier = row["id"]
                        if len(identifier) == 32 and all(char in "0123456789abcdef" for char in identifier):
                            group = "Genesis" if row["parameters"]["engine"] == "genesis_neural" else "CharacterGen"
                            resources = latest_resource_evidence(jobs_path.parent / group / identifier)
                            if resources:
                                neural_resources = resources
            except (OSError, sqlite3.Error):
                queue = None
                neural_queue = None
        return {
            "project_id": self.project_path or "unsaved-project",
            "revision": "1",
            "references": self.reference_regions,
            "mesh_stats": self.model_stats,
            "model": self.current_model_path,
            "image": self.image_path.get(),
            "component_job_counts": queue,
            "charactergen_job_counts": neural_queue,
            "charactergen_resource_evidence": neural_resources,
            "oneclick_status": self.oneclick_status.get() if hasattr(self, "oneclick_status") else None,
            "anatomy_setup": getattr(self, "anatomy_setup", None),
            "last_worker_finding": getattr(self, "last_worker_finding", None),
            "last_failure_stage": getattr(self, "last_failure_stage", None),
            "last_liberation_review": getattr(self, "last_liberation_review", None),
            "last_anatomical_review": getattr(self, "last_anatomical_review", None),
            "regional_candidate_review": getattr(self, "regional_review", []),
            "generation_preferences": {
                "engine": self.engine.get(),
                "triposr_configured": all(self.triposr_options.get(key) for key in TRIPOSR_FILES),
            } if hasattr(self, "engine") else {},
            "scene_components": [
                {
                    "node": str(part["node"]),
                    "vertices": int(part["source_vertices"]),
                    "faces": int(part["source_faces"]),
                    "visible": str(part["node"]) not in hidden_components,
                }
                for part in self.model_parts
            ],
        }

    def show_project_diagnostics(self):
        context = self._kiria_context()
        result = execute_tool(
            "analyze_project_diagnostics",
            {
                "project_id": context["project_id"],
                "revision": context["revision"],
                "references": context["references"],
                "mesh_stats": context["mesh_stats"],
                "model": context["model"],
            },
            context,
        )
        if result["status"] != "available":
            messagebox.showinfo("Diagnóstico local", result.get("reason", "No disponible"))
            return
        messagebox.showinfo(
            "Diagnóstico local",
            "\n".join("- " + finding for finding in result["findings"]),
        )

    def retopologize_loaded_mesh(self):
        if not self.current_model_path or not os.path.isfile(self.current_model_path):
            messagebox.showinfo("Retopología", "Importa o genera una malla primero.")
            return
        target = simpledialog.askinteger(
            "Retopología conservadora",
            "Número objetivo de caras:",
            initialvalue=25000,
            minvalue=100,
            maxvalue=200000,
            parent=self,
        )
        if target is None:
            return
        path = filedialog.asksaveasfilename(
            title="Guardar retopología",
            defaultextension=".glb",
            filetypes=[("GLB", "*.glb")],
        )
        if not path:
            return
        result = retopologize_mesh_copy(self.current_model_path, path, target)
        if result["status"] != "available":
            messagebox.showerror("Retopología", result.get("reason", "Operación rechazada"))
            return
        after = result["after"]
        messagebox.showinfo(
            "Retopología conservadora",
            f"Antes: {result['before']['faces']} caras\n"
            f"Después: {after['faces']} caras\n"
            f"Variación máxima de dimensiones: {result['maximum_dimension_delta']:.3%}\n"
            f"Watertight: {'sí' if after['watertight'] else 'no'}",
        )

    def autorig_loaded_mesh(self):
        if not self._workspace_available():
            return
        if not self.current_model_path or not os.path.isfile(self.current_model_path):
            messagebox.showinfo("AutoRig", "Importa o genera una malla GLB primero.")
            return
        current_neural = (self.anatomy_setup or {}).get("geometry_source") == "charactergen"
        if not current_neural and self.component_jobs is not None:
            current_neural = any(
                row["parameters"].get("engine") in ("charactergen", "genesis_neural") and row["result"]
                and self._same_path(row["result"], self.current_model_path)
                for row in self.component_jobs.entries()
            )
        if current_neural:
            messagebox.showinfo("AutoRig", "Abre la cola y prepara el candidato CharacterGen con la revisión anatómica.",
                                parent=self)
            return

        analysis = split_disconnected_components(self.current_model_path)
        if analysis["status"] != "available":
            messagebox.showerror("AutoRig", analysis["reason"])
            return
        components = analysis["components"]
        if not components:
            messagebox.showerror("AutoRig", "No se encontró geometría candidata.")
            return

        selected = self._selected_part_indices()
        component_id = None
        if len(selected) == 1:
            selected_node = str(self.model_parts[selected[0]]["node"])
            candidate = next(
                (item for item in components if item["id"].startswith(selected_node + "-component-")),
                None,
            )
            if candidate:
                component_id = candidate["id"]
        if component_id is None:
            lines = [
                f"{index + 1}. {item['name']} | {item['vertices']:,} vértices | {item['faces']:,} caras"
                for index, item in enumerate(components)
            ]
            choice = simpledialog.askinteger(
                "Candidato del cuerpo",
                "Selecciona el componente revisado:\n" + "\n".join(lines),
                initialvalue=1,
                minvalue=1,
                maxvalue=len(components),
                parent=self,
            )
            if choice is None:
                return
            component_id = components[choice - 1]["id"]

        target = simpledialog.askinteger(
            "Optimización AutoRig",
            "Objetivo de triángulos para la copia candidata:",
            initialvalue=25000,
            minvalue=100,
            maxvalue=200000,
            parent=self,
        )
        if target is None:
            return

        folder = filedialog.askdirectory(title="Guardar archivos preparados de AutoRig")
        if not folder:
            return
        folder = Path(folder)
        candidate_path = folder / "Niki-Body.glb"
        prepared = prepare_autorig_candidate(
            self.current_model_path, component_id, candidate_path, target_faces=target,
        )
        if prepared["status"] != "available":
            messagebox.showerror("AutoRig", prepared.get("reason", "Candidato incompatible"))
            return

        output = filedialog.asksaveasfilename(
            title="Exportar GLB articulado",
            defaultextension=".glb",
            filetypes=[("GLB", "*.glb")],
            initialfile="Niki-Rigged.glb",
        )
        if not output:
            return
        try:
            candidate_mesh = trimesh.load(prepared["path"], force="mesh", process=False)
            scene = trimesh.Scene({BODY: candidate_mesh})
            rig_result = export_rigged_avatar(scene, output, profile="Studio Original")
        except Exception as exc:
            messagebox.showerror(
                "AutoRig",
                f"El rigging no fue compatible con el candidato.\n{exc}\n"
                "La malla original y el candidato preparado se conservaron.",
            )
            self.append_log(f"AutoRig rechazado: {exc}")
            return

        report = inspect_avatar_glb(output)
        if not report["valid_native_glb"]:
            messagebox.showerror(
                "Validación del rig",
                "GLB creado, pero la validación encontró errores:\n" + "\n".join(report["errors"]),
            )
        else:
            preview_scene = trimesh.Scene({BODY: candidate_mesh})
            preview = PosePreview(preview_scene)
            posed, joints = preview.evaluate(demo_rotations())
            displacement = float(np.max(np.abs(
                np.asarray(posed[BODY]) - np.asarray(candidate_mesh.vertices)
            )))
            messagebox.showinfo(
                "AutoRig Genesis",
                f"Candidato: {component_id}\n"
                f"Copia preparada: {prepared['path']}\n"
                f"Exportado: {output}\n"
                f"Juntas: {rig_result['joints']}\n"
                f"Nodos con skin: {rig_result['skinned_nodes']}\n"
                f"Triángulos: {report['triangles']:,}\n"
                f"Previsualización de movimiento: desplazamiento máximo {displacement:.4g}\n"
                "VRChat no se declara validado hasta probarlo en Unity/VRChat SDK.",
            )
        self.append_log(
            f"AutoRig creado: {output}; joints={rig_result['joints']}; "
            f"valid_native_glb={report['valid_native_glb']}"
        )

    def repair_loaded_mesh(self):
        if not self.current_model_path or not os.path.isfile(self.current_model_path):
            messagebox.showinfo("Reparación", "Importa o genera una malla primero.")
            return
        path = filedialog.asksaveasfilename(
            title="Guardar copia reparada",
            defaultextension=".glb",
            filetypes=[("GLB", "*.glb")],
        )
        if not path:
            return
        result = repair_mesh_copy(self.current_model_path, path)
        if result["status"] != "available":
            messagebox.showerror("Reparación", result["reason"])
            return
        after = result["after"]
        messagebox.showinfo(
            "Reparación no destructiva",
            f"Antes: {result['before']['vertices']} vértices / {result['before']['faces']} caras\n"
            f"Después: {after['vertices']} vértices / {after['faces']} caras\n"
            f"Watertight: {'sí' if after['watertight'] else 'no'}\n"
            "La malla original no fue modificada.",
        )

    def analyze_loaded_symmetry(self):
        if not self.current_model_path or not os.path.isfile(self.current_model_path):
            messagebox.showinfo("Simetría", "Importa o genera una malla primero.")
            return
        result = analyze_mesh_symmetry(self.current_model_path, axis="x")
        if result["status"] != "available":
            messagebox.showerror("Simetría", result["reason"])
            return
        messagebox.showinfo(
            "Simetría X",
            f"Distancia media espejo: {result['mean_vertex_mirror_distance']:.6f}\n"
            f"Distancia máxima espejo: {result['max_vertex_mirror_distance']:.6f}",
        )

    def export_disconnected_components(self):
        if not self._workspace_available():
            return
        if not self.current_model_path or not os.path.isfile(self.current_model_path):
            messagebox.showinfo(
                "Componentes geométricos",
                "Importa o genera una malla primero.",
            )
            return
        output_dir = filedialog.askdirectory(title="Exportar componentes 3D")
        if not output_dir:
            return
        result = export_disconnected_components(self.current_model_path, output_dir)
        if result["status"] != "available":
            messagebox.showerror("Componentes geométricos", result["reason"])
            return
        messagebox.showinfo(
            "Componentes geométricos",
            f"Se exportaron {len(result['components'])} componente(s) desconectado(s).\n"
            f"Escena editable: {result['scene_path']}\n"
            "La asignación anatómica permanece pendiente.",
        )
        self.load_model(result["scene_path"], edit=True)

    def show_avatar_scene_graph(self):
        nodes = build_avatar_scene_graph(self.reference_regions, self.model_stats)
        self.avatar_nodes = nodes
        lines = [
            f"{node['name']}: {node['status']} ({node['source']})"
            for node in nodes
        ]
        messagebox.showinfo(
            "Scene graph humanoide",
            "\n".join(lines),
        )

    def show_adaptive_engine(self):
        plan = build_adaptive_plan()
        data = adaptive_plan_dict(plan)
        hardware = data["hardware"]
        profile = data["profile"]
        vram = (
            f"{hardware['vram_gib']:.2f} GiB"
            if hardware["vram_gib"] is not None
            else "no detectada"
        )
        messagebox.showinfo(
            "AETHRYX Adaptive Engine",
            f"RAM: {hardware['ram_gib']:.2f} GiB\n"
            f"VRAM: {vram}\n"
            f"CPU: {hardware['cpu_count']} núcleos\n"
            f"GPU: {hardware['gpu_name'] or 'no detectada'}\n"
            f"Almacenamiento libre: {hardware['storage_free_gib']:.2f} GiB\n"
            f"Perfil objetivo: {profile['target_vram_gib']} GiB\n"
            f"Precisión: {profile['dtype']}\n"
            f"CPU Offloading: {'sí' if profile['cpu_offload'] else 'no'}\n"
            f"Carga secuencial: {'sí' if profile['sequential_loading'] else 'no'}\n"
            f"Generación: {'sí' if profile['generation_enabled'] else 'no'}\n"
            f"Cuantización: {profile['quantization']}\n"
            f"{data['reason']}",
        )

    def open_pyvista_viewer(self):
        scene = self.loaded_scene
        if scene is None or not scene.graph.nodes_geometry:
            messagebox.showinfo("Visor PyVista/VTK", "Importa o genera una malla primero.")
            return
        hidden = set(self._hidden_component_nodes())
        if hidden.issuperset(scene.graph.nodes_geometry):
            messagebox.showinfo("Visor PyVista/VTK", "Muestra al menos un componente en la escena.")
            return

        def open_viewer():
            try:
                import pyvista as pv
                plotter = pv.Plotter(title="AETHRYX PyVista/VTK")
                try:
                    self._populate_pyvista(plotter, pv, scene, hidden)
                    actors = {actor.GetAddressAsString(""): name for name, actor in plotter.renderer.actors.items()
                              if name in scene.graph.nodes_geometry}

                    def pick(actor):
                        node = actors.get(actor.GetAddressAsString("")) if actor is not None else None
                        if node is not None:
                            self.after(0, lambda: self._select_viewer_component(scene, node))

                    plotter.enable_mesh_picking(callback=pick, use_actor=True, left_clicking=True,
                                                color="#24cee8", show_message=False)
                    for key, direction in (("1", (0, 0, 1)), ("2", (1, 0, 0)), ("3", (0, 0, -1))):
                        plotter.add_key_event(key, lambda vector=direction: plotter.view_vector(
                            vector, viewup=(0, 1, 0)))
                    plotter.show(auto_close=False)
                finally:
                    plotter.close()
            except Exception as exc:
                self.after(0, lambda detail=str(exc): messagebox.showerror(
                    "Visor PyVista/VTK",
                    detail,
                ))

        threading.Thread(target=open_viewer, daemon=True).start()

    def _select_viewer_component(self, scene, node):
        if self.loaded_scene is not scene:
            return
        for index, part in enumerate(self.model_parts):
            if part["node"] == node:
                item = self.part_to_tree[index]
                self.scene_tree.selection_set(item)
                self.scene_tree.see(item)
                self.status.set(f"Componente seleccionado en 3D · {node}")
                break

    @staticmethod
    def _populate_pyvista(plotter, pv, scene, hidden):
        plotter.set_background("#11141b")
        surfaces = {}
        for index, node in enumerate(sorted(scene.graph.nodes_geometry)):
            if node in hidden:
                continue
            transform, name = scene.graph[node]
            geometry = scene.geometry[name]
            if name not in surfaces:
                surface = pv.wrap(geometry)
                visual = getattr(geometry, "visual", None)
                material = getattr(visual, "material", None)
                image = getattr(material, "baseColorTexture", None)
                if image is None:
                    image = getattr(material, "image", None)
                uv = getattr(visual, "uv", None)
                texture = None
                if image is not None and uv is not None and np.isfinite(uv).all():
                    surface.active_texture_coordinates = np.asarray(uv)
                    bitmap = np.asarray(image.convert("RGBA")).copy()
                    tint = getattr(material, "baseColorFactor", None)
                    if tint is not None:
                        factors = np.asarray(tint, dtype=float)
                        if factors.max() > 1:
                            factors /= 255.
                        bitmap = np.rint(np.clip(bitmap * factors, 0, 255)).astype(np.uint8)
                    if getattr(material, "alphaMode", None) == "MASK":
                        cutoff = getattr(material, "alphaCutoff", None)
                        bitmap[:, :, 3] = np.uint8(bitmap[:, :, 3] >= 255 * (.5 if cutoff is None else cutoff)) * 255
                    elif getattr(material, "alphaMode", "OPAQUE") != "BLEND":
                        bitmap[:, :, 3] = 255
                    texture = pv.numpy_to_texture(bitmap)
                    texture.interpolate = True
                surfaces[name] = surface, texture
            surface, texture = surfaces[name]
            appearance = {"texture": texture} if texture is not None else {
                "color": AethryxStudio._preview_color(geometry, index),
            }
            plotter.add_mesh(surface, name=node, user_matrix=transform, smooth_shading=True, **appearance)
        plotter.add_axes()
        # Studio meshes are Y-up. Look from +Z with +Y at the top.
        plotter.view_vector((0, 0, 1), viewup=(0, 1, 0))

    def open_output_folder(self):
        path = os.path.dirname(os.path.abspath(self.output_path.get()))
        if os.path.isdir(path):
            os.startfile(path)
        else:
            self.status.set("La carpeta de salida todavia no existe.")

    def export_model(self):
        if not self._workspace_available():
            return
        if self.loaded_scene is None:
            self.status.set("Importa una malla antes de exportar.")
            return
        path = filedialog.asksaveasfilename(
            title="Exportar escena original como GLB",
            defaultextension=".glb",
            filetypes=[("GLB", "*.glb")],
        )
        if not path:
            return
        try:
            if self.current_model_path and self.current_model_path.lower().endswith(".glb"):
                # Preserve the original bytes, including skin/morph/animation data not supported by trimesh.
                self._copy_original_glb(self.current_model_path, path)
            else:
                self._write_scene_glb(self.loaded_scene, path)
            self.status.set(f"Escena original exportada: {os.path.basename(path)}")
            self.append_log(f"Exportacion GLB completada: {path}")
        except Exception as exc:
            self.status.set("Error al exportar la escena")
            self.append_log(f"Error al exportar GLB: {exc}")
            messagebox.showerror("Error al exportar", str(exc))

    @staticmethod
    def _copy_original_glb(source, path):
        if os.path.realpath(source) == os.path.realpath(path):
            return
        directory = os.path.dirname(os.path.abspath(path))
        handle, temp_path = tempfile.mkstemp(prefix=".aethryx-", suffix=".glb", dir=directory)
        os.close(handle)
        try:
            shutil.copyfile(source, temp_path)
            validate_glb(temp_path)
            os.replace(temp_path, path)
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)

    @staticmethod
    def _write_scene_glb(scene, path):
        directory = os.path.dirname(os.path.abspath(path))
        handle, temp_path = tempfile.mkstemp(prefix=".aethryx-", suffix=".glb", dir=directory)
        os.close(handle)
        try:
            scene.export(temp_path, file_type="glb")
            validate_glb(temp_path)
            os.replace(temp_path, path)
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)

    def _monitor_generation(self, process, stop):
        def display(text):
            if self.generation_process is process:
                self.gpu_status.set(text)

        while not stop.is_set() and process.poll() is None:
            cpu, ram, adapters, worker_vram = sample_generation_resources(process.pid)
            parts = []
            if cpu is not None:
                parts.append(f"CPU {cpu:.0f}%")
            if ram is not None:
                parts.append(f"RAM libre {ram:.1f} GiB")
            if adapters:
                gpu = adapters[0]
                total, free = gpu["vram_total_mib"], gpu["vram_free_mib"]
                if total is not None and free is not None:
                    parts.append(f"VRAM global {(total - free) / 1024:.1f}/{total / 1024:.1f} GiB")
                if gpu["compute_utilization_percent"] is not None:
                    parts.append(f"GPU {gpu['compute_utilization_percent']:.0f}%")
                if gpu["temperature_c"] is not None:
                    parts.append(f"{gpu['temperature_c']:.0f} °C")
            if worker_vram is not None:
                parts.append(f"Worker {worker_vram / 1024:.1f} GiB")
            if parts and not stop.is_set():
                self.after(0, display, " · ".join(parts))
            stop.wait(3)

    def _refresh_system_status(self):
        def inspect():
            try:
                result = subprocess.run(
                    [
                        "nvidia-smi",
                        "--query-gpu=name,memory.free,memory.total",
                        "--format=csv,noheader,nounits",
                    ],
                    capture_output=True,
                    text=True,
                    check=True,
                    timeout=5,
                )
                name, free, total = (value.strip() for value in result.stdout.splitlines()[0].split(","))
                text = f"GPU: {name} | VRAM libre {int(free) / 1024:.1f}/{int(total) / 1024:.1f} GB"
            except (OSError, subprocess.SubprocessError, IndexError, ValueError):
                text = "GPU: estado disponible en Diagnóstico de runtime"
            weights_marker = find_model("pretrained_weights/TripoSG/model_index.json")
            worker_py = self._resolve_worker_python()
            text += " | pesos TripoSG listos" if weights_marker else " | faltan pesos TripoSG"
            text += " | worker externo listo" if worker_py else " | falta runtime externo"
            self.after(0, lambda: self.gpu_status.set(text))

        threading.Thread(target=inspect, daemon=True).start()

    def _resolve_worker_python(self):
        if PYTHON and not FROZEN and os.path.isfile(PYTHON):
            return PYTHON
        return resolve_generation_python()

    def configure_heavy_resources(self):
        if not self._workspace_available():
            return
        folder = filedialog.askdirectory(
            title="Seleccionar carpeta para modelos pesados y caché",
            initialdir=str(heavy_resources_root()),
            parent=self,
        )
        if not folder:
            return
        try:
            target = set_heavy_resources_root(folder)
            os.environ["AETHRYX_RESOURCES_DIR"] = str(target)
        except OSError as exc:
            messagebox.showerror("Recursos pesados", str(exc), parent=self)
            return
        self._refresh_system_status()
        self.status.set(f"Carpeta de recursos configurada: {target}")

    def configure_external_runtime(self):
        if not self._workspace_available():
            return
        selected = filedialog.askopenfilename(
            title="Seleccionar python.exe externo (TripoSG / CUDA)",
            initialdir=str(heavy_resources_root()),
            filetypes=[("Ejecutable Python", "python.exe"), ("Ejecutables", "*.exe")],
            parent=self,
        )
        if not selected:
            return
        report = validate_python_runtime(selected, ("torch",))
        if not report.get("valid"):
            missing = ", ".join(report.get("missing") or ())
            detail = report.get("reason") or (f"Faltan módulos: {missing}" if missing else "Intérprete no válido.")
            if not messagebox.askyesno(
                "Runtime externo incompleto",
                f"{detail}\n\n¿Deseas guardarlo de todas formas?",
                parent=self,
            ):
                return
        try:
            saved = set_runtime_python("runtime_python", selected)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Runtime externo", str(exc), parent=self)
            return
        self._refresh_system_status()
        self.status.set(f"Runtime de generación configurado: {saved}")

    def install_optional_backend_ui(self):
        if not self._workspace_available():
            return
        choice = simpledialog.askstring(
            "Instalar backend opcional",
            "Escribe openvino-npu o generation-cuda:",
            initialvalue="openvino-npu",
            parent=self,
        )
        if not choice:
            return
        kind = choice.strip().casefold()
        try:
            plan = plan_optional_backend_install(kind)
        except ValueError as exc:
            messagebox.showerror("Backend opcional", str(exc), parent=self)
            return
        if not plan["base_python"]:
            messagebox.showerror(
                "Python base requerido",
                "No se encontró el Python de workers incluido ni un intérprete externo.\n"
                "Usa «Configurar Python de generación…» si ya tienes un entorno preparado.",
                parent=self,
            )
            return
        summary = (
            f"Backend: {plan['label']}\n"
            f"Carpeta destino: {plan['target_dir']}\n"
            f"Python base: {plan['base_python']}\n"
            f"Paquetes: {', '.join(plan['cuda_packages'] + plan['packages'])}\n\n"
            "¿Confirmas la instalación aislada?"
        )
        if not messagebox.askyesno("Confirmar instalación", summary, parent=self):
            return
        self.status.set(f"Instalando {plan['label']}…")
        self.append_log(f"Instalando backend opcional {kind} en {plan['target_dir']}...")

        def worker():
            try:
                install_optional_backend(
                    kind,
                    target_dir=plan["target_dir"],
                    base_python=plan["base_python"],
                    on_line=lambda line: self.after(0, lambda msg=line: self.append_log(msg)),
                )
            except Exception as exc:
                self.after(0, lambda err=str(exc): messagebox.showerror("Backend opcional", err, parent=self))
                self.after(0, lambda: self.status.set("Error al instalar el backend opcional."))
                return
            self.after(0, self._refresh_system_status)
            self.after(0, lambda: self.status.set(f"Backend {plan['label']} instalado y configurado."))

        threading.Thread(target=worker, daemon=True).start()

    def show_diagnostics(self):
        diag = diagnose_installed_environment()
        runtimes = diag["runtimes"]
        gen_py = runtimes.get("generation_python")
        torch_info = "No disponible en el editor empaquetado"
        if gen_py:
            probe = validate_python_runtime(gen_py, ("torch", "trimesh"))
            if probe.get("valid"):
                torch_info = f"Python {probe.get('python')} externo con PyTorch listo"
            else:
                missing = ", ".join(probe.get("missing") or ())
                torch_info = probe.get("reason") or f"Falta en runtime externo: {missing}"
        else:
            try:
                import torch
                cuda = torch.cuda.is_available()
                gpu = torch.cuda.get_device_name(0) if cuda else "No detectada"
                torch_info = f"PyTorch {torch.__version__} | CUDA {'sí' if cuda else 'no'} | {gpu}"
            except ImportError:
                pass
        missing_text = ", ".join(diag["missing"]) if diag["missing"] else "Ninguna"
        messagebox.showinfo(
            "Diagnóstico local",
            f"Modo instalado: {'sí' if runtimes['frozen'] else 'desarrollo'}\n"
            f"Carpeta datos: {runtimes['user_data_root']}\n"
            f"Recursos pesados: {runtimes['heavy_resources_root']}\n"
            f"Runtime generación: {gen_py or 'No configurado'}\n"
            f"Runtime OpenVINO NPU: {runtimes.get('openvino_python') or 'No configurado'}\n"
            f"Blender detectado: {runtimes.get('blender') or 'No detectado'}\n"
            f"Motor Torch/CUDA: {torch_info}\n"
            f"Dependencias/modelos faltantes: {missing_text}",
            parent=self,
        )

    def show_about(self):
        messagebox.showinfo(
            f"Acerca de {PRODUCT_NAME}",
            f"{PRODUCT_NAME} (nombre provisional)\n"
            f"Marca de trabajo: {WORKING_BRAND}\n"
            f"{TAGLINE}\n\n"
            f"Version: {VERSION_LABEL}\n"
            f"Motor de generacion: {ENGINE_NAME}\n"
            f"Asistente previsto: {ASSISTANT_NAME}\n\n"
            "Aplicacion local experimental. No representa una entidad legal ni una marca registrada.",
        )

    def show_credits(self):
        messagebox.showinfo(
            "Creditos y licencias",
            f"Motor de generacion: {ENGINE_NAME} (VAST-AI-Research).\n"
            "El modelo y los pesos de RMBG conservan sus licencias originales.\n"
            "Revisa las licencias upstream antes de redistribuir o usar comercialmente.\n"
            "Esta interfaz no implica afiliacion con Unity o VRChat.",
        )

    def configure_exit_capture(self):
        enabled = messagebox.askyesnocancel(
            "Captura local de cierres",
            "Sí activa el registro local de códigos de salida. No lo desactiva. Cancelar conserva el ajuste.",
            parent=self,
        )
        if enabled is not None:
            try:
                set_capture_enabled(enabled)
                self.status.set("Captura local activada." if enabled else "Captura local desactivada.")
            except OSError as exc:
                messagebox.showerror("Captura local", str(exc), parent=self)

    def review_abnormal_exit(self):
        notice = sentinel_directory() / "last-exit.json"
        try:
            details = json.loads(notice.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.status.set("No hay un cierre anormal registrado.")
            return
        if messagebox.askyesno("Cierre registrado",
                               f"Código {details.get('exit_code')}. Si había un proyecto abierto, "
                               "usa la recuperación del menú Archivo. ¿Borrar este registro?", parent=self):
            try:
                notice.unlink(missing_ok=True)
            except OSError as exc:
                messagebox.showerror("Cierre registrado", str(exc), parent=self)

    def report_callback_exception(self, exc_type, value, tb):
        details = "".join(traceback.format_exception(exc_type, value, tb)).strip()
        finding = classify_worker_error(f"{value}\n{details}")
        self.last_worker_finding = finding
        self.last_failure_stage = "general"
        detail = FINDINGS[finding]
        self.append_log(f"Excepción de interfaz ({exc_type.__name__}: {value})\n{details}", level="ERROR")
        self.status.set(f"{exc_type.__name__}: {value}")
        messagebox.showerror("Error en la interfaz", f"{exc_type.__name__}: {value}\n\n{detail}", parent=self)

    def _feedback_store(self):
        return LocalFeedback(generation_recovery_directory().with_name("Feedback") / "reports.sqlite3")

    def record_feedback(self):
        category = simpledialog.askstring("Informe local", "Escribe error, compatibilidad, rendimiento o sugerencia.",
                                          parent=self)
        if category is None:
            return
        category = category.strip().casefold()
        if category not in CATEGORIES:
            messagebox.showerror("Informe local", "Tipo de informe desconocido.", parent=self)
            return
        description = simpledialog.askstring("Informe local", "Describe lo ocurrido. El texto queda en este equipo.",
                                             parent=self)
        if description is None:
            return
        finding = getattr(self, "last_worker_finding", "unclassified") if category == "error" else "unclassified"
        if not messagebox.askyesno("Guardar informe en este equipo", FINDINGS[finding], parent=self):
            return
        try:
            identifier = self._feedback_store().record(
                category, getattr(self, "last_failure_stage", "general") if category == "error" else "general",
                finding, description, consent=True)
        except (OSError, sqlite3.Error, ValueError) as exc:
            messagebox.showerror("Informe local", str(exc), parent=self)
            return
        self.status.set(f"Informe guardado localmente {identifier}.")

    def review_feedback(self):
        try:
            store = self._feedback_store()
            rows = store.entries()
            if not rows:
                messagebox.showinfo("Informes locales", "La cola está vacía.", parent=self)
                return
            summary = "\n".join(f"{row['id']}  {row['category']}  {row['state']}  {row['priority']}  ({row['occurrences']})"
                                for row in rows[:12])
            identifier = simpledialog.askstring("Informes locales",
                                                 summary + "\n\nEscribe un identificador.", parent=self)
            if not identifier:
                return
            row = next(row for row in rows if row["id"] == identifier.strip())
            action = simpledialog.askstring("Revisar informe",
                                            row["description"] + "\n\nEscribe clasificar, historial, exportar o borrar.",
                                            parent=self)
            if action == "borrar" and messagebox.askyesno("Borrar informe local", row["id"], parent=self):
                store.forget(row["id"])
            elif action == "historial":
                history = store.resolution_history(row["id"])
                changes = "\n".join(
                    f"{item['previous_state']} → {item['state']} ({item['priority']})\n{item['comment']}"
                    for item in history[-12:]
                )
                messagebox.showinfo("Historial local", changes or "El informe aún no tiene cambios.", parent=self)
            elif action == "clasificar":
                state = simpledialog.askstring("Estado", ", ".join(RESOLUTION_STATES),
                                               initialvalue=row["state"], parent=self)
                if state is None:
                    return
                priority = simpledialog.askstring("Prioridad", ", ".join(REPORT_PRIORITIES),
                                                  initialvalue=row["priority"], parent=self)
                if priority is None:
                    return
                comment = simpledialog.askstring("Comentario local", "Comentario opcional para el historial.", parent=self)
                if comment is not None:
                    store.update_resolution(row["id"], state.strip().casefold(), priority.strip().casefold(), comment)
            elif action == "exportar":
                include = messagebox.askyesno("Descripción opcional",
                                               "¿Incluir una copia filtrada de la descripción?", parent=self)
                payload = json.dumps(store.export_summary(row["id"], include_description=include),
                                     indent=2, ensure_ascii=False)
                if messagebox.askyesno("Revisar el contenido exportado", payload, parent=self):
                    path = filedialog.asksaveasfilename(parent=self, defaultextension=".json",
                                                        filetypes=[("JSON", "*.json")])
                    if path:
                        with open(path, "x", encoding="utf-8") as stream:
                            stream.write(payload)
        except (OSError, sqlite3.Error, ValueError, StopIteration):
            messagebox.showerror("Informes locales", "No se pudo abrir el informe o guardar la copia.", parent=self)

    def open_manual(self):
        if os.path.isfile(README_PATH):
            os.startfile(README_PATH)

    def _scene_snapshot(self):
        return (
            self.current_model_path, self.loaded_scene, self.model_parts, self.model_stats,
            self.scene_tree.selection(), [artist.get_visible() for artist in self.mesh_artists],
        )

    def checkpoint_scene_change(self):
        self.scene_history.append(self._scene_snapshot())
        del self.scene_history[:-20]
        self.scene_future.clear()

    def undo_scene_change(self):
        self._restore_scene_change(self.scene_history, self.scene_future, "deshacer")

    def redo_scene_change(self):
        self._restore_scene_change(self.scene_future, self.scene_history, "rehacer")

    def _restore_scene_change(self, source, destination, action):
        if not self._workspace_available():
            return
        if not source:
            self.status.set(f"No hay cambios de escena para {action}.")
            return
        destination.append(self._scene_snapshot())
        path, scene, parts, stats, selection, visibility = source.pop()
        self._show_model(self.load_request_id, path, scene, parts, stats)
        self.scene_tree.selection_set(selection)
        for index, visible in enumerate(visibility):
            self.mesh_artists[index].set_visible(visible)
            label = parts[index]["node"]
            self.scene_tree.item(self.part_to_tree[index], text=f"[{'x' if visible else ' '}] {label}")
        self._update_object_inspector()
        self.model_canvas.draw_idle()
        self.status.set("Cambio de escena restaurado.")

    def transform_selected_object(self):
        if not self._workspace_available():
            return
        selected = self._selected_part_indices()
        if len(selected) != 1:
            self.status.set("Selecciona un objeto para transformarlo.")
            return
        value = simpledialog.askstring(
            "Transformar objeto",
            "Introduce 7 valores separados por espacios. Traslación X Y Z en el "
            "sistema padre, rotación local X Y Z en grados y escala uniforme local. "
            "La edición se guarda como una escena GLB estática.",
            initialvalue="0 0 0 0 0 0 1", parent=self,
        )
        if value is None:
            return
        try:
            node = self.model_parts[selected[0]]["node"]
            scene = transform_scene_object(self.loaded_scene, node, [float(v) for v in value.split()])
            path = filedialog.asksaveasfilename(
                title="Guardar nueva versión de la escena", defaultextension=".glb",
                filetypes=[("GLB", "*.glb")], parent=self,
            )
            if not path:
                return
            if not path.lower().endswith(".glb"):
                raise ValueError("La salida debe ser GLB.")
            glb = scene.export(file_type="glb")
            with open(path, "xb") as file:
                file.write(glb)
        except (ValueError, OSError) as exc:
            messagebox.showerror("Transformar objeto", str(exc))
            return
        self.load_model(path, edit=True)

    def reset_workspace(self):
        self.geometry("1420x920")
        self.after(100, self.divine.layout)
        self.status.set("Espacio de trabajo restablecido.")

    def _resize_console(self):
        self.log.configure(height=15 if int(self.log.cget("height")) == 6 else 6)

    def _start_console_resize(self, event):
        self.console_drag = (event.y_root, int(self.log.cget("height")))

    def _drag_console_resize(self, event):
        y, height = self.console_drag
        line_height = max(1, self.log.winfo_height() // int(self.log.cget("height")))
        self.log.configure(height=max(4, min(20, height + (y - event.y_root) // line_height)))

    def append_log(self, text, *, level="INFO"):
        lines = (text.rstrip() + "\n").splitlines(keepends=True)
        self.log.configure(state="normal")
        self.log.insert("end", f"[{level}] " + "".join(lines), level)
        self.log_line_count += len(lines)
        if self.log_line_count > MAX_LOG_LINES:
            overflow = self.log_line_count - MAX_LOG_LINES
            self.log.delete("1.0", f"{overflow + 1}.0")
            self.log_line_count = MAX_LOG_LINES
        self.log.see("end")
        self.log.configure(state="disabled")

    def clear_log(self):
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")
        self.log_line_count = 0

    def _copy_console(self):
        self.clipboard_clear()
        self.clipboard_append(self.log.get("1.0", "end-1c"))
        self.status.set("Registro copiado al portapapeles local.")

    def _save_console_diagnostic(self):
        from aethryx_feedback import diagnostic_summary

        path = filedialog.asksaveasfilename(parent=self, title="Guardar diagnóstico sanitizado",
                                           defaultextension=".json", filetypes=[("JSON", "*.json")])
        if not path:
            return
        fields = {
            "studio_version": VERSION_LABEL,
            "generation_active": self.generation_active,
            "last_failure": diagnostic_summary(getattr(self, "last_worker_finding", None)),
        }
        try:
            Path(path).write_text(json.dumps(fields, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError as exc:
            messagebox.showerror("Guardar diagnóstico", str(exc), parent=self)
        else:
            self.status.set("Diagnóstico sanitizado guardado.")

    def configure_resources(self):
        if not self._workspace_available():
            return
        answer = simpledialog.askstring(
            "Perfil de recursos",
            "Elige Gaming, Equilibrado o Máximo rendimiento. Escribe personalizado para ajustar los límites.",
            initialvalue=self.resource_policy.mode,
            parent=self,
        )
        if answer is None:
            return
        choice = answer.strip().casefold()
        if choice == "maximo rendimiento":
            choice = "máximo rendimiento"
        if choice == "predeterminado":
            choice = "equilibrado"
        policy = RESOURCE_PRESETS.get(choice)
        if choice == "personalizado":
            values = simpledialog.askstring(
                "Perfil personalizado",
                "Presupuesto VRAM, reserva VRAM, hilos CPU, RAM libre mínima y espera máxima en segundos.",
                initialvalue=f"{self.resource_policy.budget_gib:g} {self.resource_policy.reserve_gib:g} "
                             f"{self.resource_policy.cpu_threads} {self.resource_policy.minimum_available_ram_gib:g} "
                             f"{self.resource_policy.wait_seconds}", parent=self,
            )
            if values is None:
                return
            try:
                budget, reserve, threads, ram, wait = values.split()
                policy = ResourcePolicy(float(budget), float(reserve), int(threads), float(ram),
                                        mode=self.resource_policy.mode, wait_seconds=int(wait))
            except ValueError as exc:
                messagebox.showerror("Perfil de recursos", str(exc), parent=self)
                return
        elif policy is None:
            messagebox.showerror("Perfil de recursos", "Selecciona uno de los perfiles indicados.", parent=self)
            return
        previous = self.resource_policy
        self.resource_policy = policy
        try:
            self._save_engine_preferences()
        except OSError as exc:
            self.resource_policy = previous
            messagebox.showerror("Perfil de recursos", str(exc), parent=self)
            return
        os.environ["AETHRYX_PERFORMANCE_MODE"] = policy.mode
        self.resource_profile_label.set(policy.mode.capitalize())
        self.status.set(f"Perfil para el próximo worker: {choice}.")

    def _apply_npu_mode(self):
        previous = os.environ.get("AETHRYX_NPU_MODE", "off")
        try:
            self._save_engine_preferences()
        except OSError as exc:
            self.npu_mode.set(previous)
            messagebox.showerror("NPU", str(exc), parent=self)
            return
        os.environ["AETHRYX_NPU_MODE"] = self.npu_mode.get()
        self.status.set("Preferencia NPU guardada para la próxima segmentación.")

    def _save_engine_preferences(self):
        resources = vars(self.resource_policy) if self.resource_policy is not None else None
        save_engine_settings(self.engine_settings_path,
                             {"preference": self.engine.get(), "triposr": self.triposr_options,
                              "resources": resources, "npu_mode": self.npu_mode.get()})

    def resolve_engine_async(self, preference, options, complete, parent=None):
        if self.engine_probe_active:
            return
        if preference == "triposg":
            complete(preference)
            return
        self.engine_probe_active = True
        self.status.set("Comprobando el motor local…")
        result = Queue()

        def worker():
            try:
                worker_py = self._resolve_worker_python()
                if not worker_py:
                    raise ValueError("Los motores 3D requieren un runtime Python externo configurado.")
                result.put((True, choose_engine(preference, options, worker_py, worker_cwd())))
            except (OSError, ValueError) as exc:
                result.put((False, str(exc)))

        def poll():
            try:
                ok, value = result.get_nowait()
            except Empty:
                self.after(40, poll)
                return
            self.engine_probe_active = False
            if parent is not None and not parent.winfo_exists():
                return
            if ok:
                complete(value)
            else:
                self.status.set("Motor local no disponible.")
                messagebox.showerror("Motor local", value, parent=parent or self)

        threading.Thread(target=worker, daemon=True).start()
        self.after(40, poll)

    def configure_triposr(self):
        if not self._workspace_available():
            return
        source = filedialog.askdirectory(title="Código local de TripoSR",
                                         initialdir=self.triposr_options.get("source", str(Path(ROOT) / "external")))
        if not source:
            return
        options = {"source": source}
        for key, title in (("checkpoint", "Pesos locales de TripoSR"),
                           ("config", "Configuración YAML de TripoSR"),
                           ("dino-config", "Configuración JSON de DINO")):
            usage = self.triposr_options.get(key)
            value = filedialog.askopenfilename(title=title, initialdir=str(Path(usage).parent) if usage else ROOT)
            if not value:
                return
            options[key] = value
        resolution = simpledialog.askinteger("Resolución TripoSR", "Rejilla de extracción. Elige 96, 128, 192 o 256.",
                                             initialvalue=self.triposr_options.get("resolution", 128), parent=self)
        if resolution is None:
            return
        if resolution not in (96, 128, 192, 256):
            messagebox.showerror("Resolución TripoSR", "Elige 96, 128, 192 o 256.")
            return
        options["resolution"] = resolution

        def save(_engine):
            self.triposr_options = options
            self._save_engine_preferences()
            self.status.set("TripoSR disponible con CUDA. Selecciónalo en el panel de generación.")
        self.resolve_engine_async("triposr", options, save)

    def open_component_jobs(self):
        if self.jobs_dialog and self.jobs_dialog.winfo_exists():
            self.jobs_dialog.lift()
            return
        try:
            self.component_jobs = ComponentJobs(generation_recovery_directory() / "components.sqlite3")
            self.jobs_dialog = JobsDialog(self, self.component_jobs)
        except (OSError, sqlite3.Error) as exc:
            messagebox.showerror("Cola de componentes", str(exc))

    def component_job_parameters(self, *, resolve=True):
        settings = {key: getattr(self, key).get() for key in ("steps", "faces", "seed", "guidance")}
        validate_settings(**settings)
        image = self.image_path.get().strip()
        actual, _ = generation_reference(self.reference_regions, image)
        output = self.output_path.get().strip()
        if not Path(actual).is_file() or Path(output).suffix.lower() != ".glb":
            raise ValueError("Selecciona una referencia existente y una ruta de salida GLB.")
        engine = self.engine.get()
        worker_py = self._resolve_worker_python()
        if not worker_py:
            raise ValueError("Los motores 3D requieren un runtime Python externo configurado.")
        if resolve:
            engine = choose_engine(engine, self.triposr_options, worker_py, worker_cwd())
        options = {"resolution": 128, **self.triposr_options} if engine != "triposg" else {}
        return {"image": os.path.abspath(image or actual), "output": os.path.abspath(output),
                "settings": settings, "references": self.reference_regions, "engine": engine,
                "engine_options": options}

    def build_avatar_delivery(self):
        if not self._workspace_available():
            return
        source = filedialog.askopenfilename(title="Proyecto con ajuste revisado", filetypes=[("AETHRYX", "*.aeth")])
        if not source or not messagebox.askyesno("Ajuste revisado",
                                                 "¿Confirmas que revisaste las referencias y correspondencias guardadas?"):
            return
        folder = filedialog.askdirectory(title="Carpeta para la entrega del avatar")
        if not folder:
            return
        self._queue_avatar_delivery(source, folder, profile=self.oneclick_profile.get())

    def _queue_avatar_delivery(self, source, folder, *, profile="Studio Quality"):
        data = {"engine": "delivery", "source": str(source), "output": str(folder), "profile": profile}
        try:
            if self.component_jobs is None:
                self.component_jobs = ComponentJobs(generation_recovery_directory() / "components.sqlite3")
            identifier = self.component_jobs.add("Entrega de avatar", data)
            self._run_delivery_job(identifier, data)
        except (OSError, ValueError, sqlite3.Error) as exc:
            self.generation_active = False
            self.generate_button.state(["!disabled"])
            self.oneclick_button.state(["!disabled"])
            self.cancel_button.state(["disabled"])
            messagebox.showerror("Preparar avatar", str(exc), parent=self)

    def _run_delivery_job(self, identifier, data):
        attempt = self.component_jobs.start(identifier)
        self.active_component_job = (identifier, attempt)
        self.cancel_event = cancelled = threading.Event()
        self.generation_active = True
        self.generate_button.state(["disabled"])
        self.oneclick_button.state(["disabled"])
        self.cancel_button.state(["!disabled"])
        self.progress.configure(mode="determinate", value=0)
        events = Queue()
        output_folder = None

        def work():
            try:
                output = build_reviewed_delivery(
                    data["source"], data["output"], cancelled=cancelled,
                    profile=data.get("profile", "Studio Quality"),
                    on_stage=lambda index, label: events.put(("stage", (index, label))),
                    expected_inputs=data.get("input_hashes"),
                    on_inputs=lambda inputs: self.component_jobs.record_delivery_inputs(identifier, attempt, inputs),
                    on_output=lambda path: events.put(("output", path)),
                )
            except DeliveryCancelled:
                events.put(("cancelled", None))
            except Exception as exc:
                events.put(("failed", str(exc)))
            else:
                events.put(("complete", str(output / "avatar-modular.glb")))

        def poll():
            nonlocal output_folder
            while True:
                try:
                    status, value = events.get_nowait()
                except Empty:
                    self.after(100, poll)
                    return
                if status == "stage":
                    index, label = value
                    self.progress.configure(value=100 * index / len(DELIVERY_STAGES))
                    if not cancelled.is_set():
                        self.status.set(f"{index + 1}/{len(DELIVERY_STAGES)} · {label}")
                    continue
                if status == "output":
                    output_folder = value
                    continue
                if cancelled.is_set() or status == "cancelled":
                    detail = (f"Cancelado. Pueden quedar archivos parciales en {output_folder}"
                              if output_folder else "Cancelado antes de crear la carpeta de entrega.")
                    self._generation_cancelled(detail=detail)
                elif status == "complete":
                    self._generation_finished(value)
                    self.oneclick_result = Path(value).parent
                    self.oneclick_workfolder = self.oneclick_result
                    for button in (self.oneclick_folder_button, self.oneclick_save_button, self.oneclick_unity_button):
                        button.state(["!disabled"])
                    self.status.set("Entrega lista para revisar en la cola.")
                else:
                    self._generation_failed(value)
                return

        threading.Thread(target=work, daemon=True).start()
        self.after(100, poll)

    def queue_texture_forge(self, profile):
        if not self._workspace_available():
            return
        root = Path(__file__).resolve().parent / "user_images"
        source = root / ("Niki-PC1.glb" if profile == "PC" else "Niki-review.glb")
        if not source.is_file():
            selected = filedialog.askopenfilename(parent=self, title="Selecciona el GLB registrado de Niki · " + profile,
                                                  filetypes=[("GLB", "*.glb")])
            if not selected:
                return
            source = Path(selected)
        reference = filedialog.askopenfilename(parent=self, title="Selecciona la referencia original de Niki",
                                               filetypes=[("PNG", "*.png")])
        if not reference:
            return
        output = filedialog.askdirectory(title="Carpeta para una nueva versión de Niki", parent=self)
        if not output:
            return
        self.open_component_jobs()
        if self.component_jobs is not None:
            self.component_jobs.add("Niki " + profile, dict(engine="texture_forge", profile=profile,
                source=str(source), reference=str(reference), output=output,
                executable=getattr(self, "_bridge_exe", None)))
            self.jobs_dialog.refresh()

    def queue_mobile_avatar(self):
        if not self._workspace_available():
            return
        source = filedialog.askopenfilename(parent=self, title="Avatar articulado para Mobile/Quest",
                                            filetypes=[("GLB", "*.glb")])
        if not source:
            return
        output = filedialog.askdirectory(parent=self, title="Carpeta para la variante Mobile")
        if output:
            self.open_component_jobs()
            if self.component_jobs is not None:
                self.component_jobs.add("Mobile/Quest", dict(engine="mobile_avatar", source=source,
                                        output=output, executable=getattr(self, "_bridge_exe", None)))
                self.jobs_dialog.refresh()

    def review_texture_forge(self):
        if not self._workspace_available():
            return
        source = filedialog.askopenfilename(parent=self, title="GLB de Texture Forge junto a build.json",
                                            filetypes=[("GLB", "*.glb")])
        if not source:
            return
        self.engine_probe_active = True
        self.status.set("Unity · preparando revisión versionada de Niki")
        def finish(text):
            self.engine_probe_active = False
            self.status.set(text)
            self.append_log(text)
        def run():
            try:
                from aethryx_production import produce
                info = json.loads(Path(source).with_name("build.json").read_text("utf8"))
                if info.get("profile") not in ("PC", "Showcase", "Mobile"):
                    raise ValueError("Perfil de Niki inválido")
                _, prefab = produce(source, info["sha256"], Path("G:/unity/AETHRYXUnityValidation"),
                                    show=False, rebirth=info["profile"])
                text = "Revisión de Niki guardada en " + str(prefab)
            except Exception as exc:
                text = "Revisión de Niki interrumpida · " + str(exc)
            self.after(0, finish, text)
        threading.Thread(target=run, daemon=True).start()

    def review_blender_fbx(self):
        if not self._workspace_available():
            return
        source = filedialog.askopenfilename(parent=self, filetypes=[("FBX de Blender", "*.fbx")])
        if not source:
            return
        self.engine_probe_active = True
        self.status.set("Unity · importación en un proyecto nuevo")
        def finish(text):
            self.engine_probe_active = False
            self.status.set(text)
            self.append_log(text)
        def work():
            try:
                from aethryx_unity import inspect_blender_fbx
                project, stats = inspect_blender_fbx(source, generation_recovery_directory() / "Unity")
                text = f"Revisión Unity · {stats} · {project}"
            except Exception as exc:
                text = f"Revisión Unity fallida · {exc}"
            self.after(0, finish, text)
        threading.Thread(target=work, daemon=True).start()

    def blender_info(self, choose=False):
        from aethryx_blender import blender_version
        path = getattr(self, "_bridge_exe", None)
        if choose:
            path = filedialog.askopenfilename(parent=self, filetypes=[("Blender", "blender.exe")])
            if not path:
                return
        try:
            exe = find_blender(path)
            if not exe:
                raise ValueError("Selecciona blender.exe en el menú Blender.")
            version = blender_version(exe)
            self._bridge_exe = str(exe)
            messagebox.showinfo("Blender", f"{version}\n{exe}", parent=self)
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            messagebox.showerror("Blender", str(exc), parent=self)

    def open_bridge_file(self, advanced):
        suffix = ".blend" if advanced else ".quality.json"
        path = filedialog.askopenfilename(parent=self, filetypes=[("Blender", "*"+suffix)])
        if not path or not path.lower().endswith(suffix):
            return
        try:
            if advanced:
                exe = find_blender(getattr(self, "_bridge_exe", None))
                if not exe:
                    raise ValueError("Selecciona blender.exe.")
                subprocess.Popen([str(exe), "--disable-autoexec", str(Path(path).resolve())])
            else:
                self.append_log(Path(path).read_text(encoding="utf8"))
        except (ValueError, OSError) as exc:
            messagebox.showerror("Blender", str(exc), parent=self)

    def queue_blender_export(self, repair=None):
        if not self._workspace_available():
            return
        executable = find_blender(getattr(self, "_bridge_exe", None))
        if executable is None:
            selected = filedialog.askopenfilename(title="Ejecutable local de Blender",
                                                  filetypes=[("Blender", "blender.exe")], parent=self)
            if not selected:
                return
            executable = find_blender(selected)
        if executable is None:
            messagebox.showerror("Blender", "Selecciona una instalación local de Blender.")
            return
        source = filedialog.askopenfilename(title="GLB de entrada", filetypes=[("GLB", "*.glb")], parent=self)
        if not source:
            return
        output = filedialog.asksaveasfilename(title="Salida profesional", defaultextension=".blend",
                                              filetypes=[("BLEND", "*.blend"), ("FBX", "*.fbx"), ("GLB", "*.glb")],
                                              parent=self)
        if not output:
            return
        if repair is not False:
            repair = messagebox.askyesno("Revisión geométrica",
                "¿Limpiar degenerados y orientar caras en mallas simples? Se excluyen UV, materiales, normales personalizadas, instancias, rig y formas. Se exportará una copia.", parent=self)
        self.open_component_jobs()
        if self.component_jobs is not None:
            self.component_jobs.add(Path(source).stem, {"engine": "blender", "source": source,
                                                       "output": output, "executable": str(executable), "repair": repair})
            self.jobs_dialog.refresh()

    def run_component_job(self, row):
        if not self._workspace_available():
            return
        data = row["parameters"]
        if data.get("engine") in STAGES:
            self._run_orchestra_job(row)
            return
        if data.get("orchestra") and not data.get("existing_mesh"):
            estimate = {
                "charactergen": "hasta ~15 min en el fixture · 8 GiB RAM · 5 GiB VRAM libre",
                "triposg": "~1–4 min · 10 GiB RAM · hasta 7 GiB CUDA observados",
                "triposr": "~20–40 s a 128³ · 8 GiB RAM · 2,5 GiB VRAM libre",
            }[data["engine"]]
            if not messagebox.askyesno("Autorizar inferencia", f"{data['engine']} · {estimate}\n"
                                       "Reserva 2 GiB de disco para resultados y registros.\n\n"
                                       "¿Autorizas este intento?", parent=self):
                return
        if data.get("engine") == "charactergen":
            self._run_character_gen_job(row["id"], data)
            return
        if data.get("engine") == "delivery":
            self._run_delivery_job(row["id"], data)
            return
        if data.get("engine") in ("genesis_auto", "genesis_neural"):
            self._run_automatic_avatar_job(row["id"], data)
            return
        if data.get("engine") in ("texture_forge", "mobile_avatar"):
            from uuid import uuid4
            prefix = "Mobile-" if data["engine"] == "mobile_avatar" else "Niki-"
            folder = Path(data["output"]) / (prefix + uuid4().hex[:12])
            self._run_blender_job(row["id"], data, folder)
            return
        output = Path(data["output"])
        output = output.with_name(f"{output.stem}-{row['id'][:12]}-intento-{row['attempt'] + 1}{output.suffix}")
        if data.get("engine") == "blender":
            self._run_blender_job(row["id"], data, output)
            return
        self.image_path.set(data["image"])
        self.output_path.set(str(output))
        for key, value in data["settings"].items():
            getattr(self, key).set(value)
        self.reference_regions = data["references"]
        self._load_reference_preview()
        self.generate(queued_job=row["id"], engine=data.get("engine", "triposg"),
                      engine_options=data.get("engine_options", {}))

    def _run_orchestra_job(self, row):
        from aethryx_adaptive import detect_hardware
        import shutil

        identifier, data = row["id"], row["parameters"]
        stage = data["engine"]
        label, ram, vram, disk, seconds = STAGES[stage]
        runtime, missing = inspect_stage(stage, self._resolve_worker_python())
        if missing:
            raise ValueError("Recursos incompletos. " + ", ".join(missing))
        policy = self.resource_policy
        root = generation_recovery_directory() / "Orchestra" / identifier
        root.mkdir(parents=True, exist_ok=True)
        blockers = admission(stage, policy, detect_hardware(), shutil.disk_usage(root).free / 2**30)
        if blockers:
            raise ValueError("Admisión aplazada. " + " · ".join(blockers))
        if not messagebox.askyesno(
            "Autorizar inferencia",
            f"{label} · ~{seconds} s en el fixture medido\n"
            f"RAM libre {max(ram, policy.minimum_available_ram_gib):g} GiB · VRAM utilizable {vram:g} GiB\n"
            f"Disco libre {disk} GiB · Perfil {policy.mode}\n\n¿Autorizas este intento?",
            parent=self,
        ):
            return
        attempt = self.component_jobs.start(identifier)
        self.active_component_job = (identifier, attempt)
        self.cancel_event = cancelled = threading.Event()
        self.generation_active = True
        self.generate_button.state(["disabled"])
        self.oneclick_button.state(["disabled"])
        self.cancel_button.state(["!disabled"])
        self.progress.configure(mode="indeterminate")
        self.progress.start(10)
        self.status.set(label)
        events = Queue()

        def work():
            try:
                missing = missing_dependencies(runtime)
                if missing:
                    raise ValueError("Dependencias sin instalar. " + ", ".join(missing))
                blockers = admission(stage, policy, detect_hardware(), shutil.disk_usage(root).free / 2**30)
                if blockers:
                    raise ValueError("Recursos cambiaron. " + " · ".join(blockers))
                result = run_stage(data, runtime, root / f"attempt-{attempt}", policy, cancelled)
                events.put((result, None))
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                events.put((None, str(exc)))

        def poll():
            try:
                result, error = events.get_nowait()
            except Empty:
                self.after(100, poll)
                return
            if cancelled.is_set() or (result is None and error is None):
                self._generation_cancelled()
            elif error:
                self._generation_failed(error)
            else:
                self._generation_finished(str(result))
                if stage == "instantmesh_views":
                    self.status.set("Seis vistas listas para revisión de identidad.")

        threading.Thread(target=work, daemon=True).start()
        self.after(100, poll)

    def _run_blender_job(self, identifier, data, output):
        self.active_component_job = (identifier, self.component_jobs.start(identifier))
        self.cancel_event = cancelled = threading.Event()
        self.generation_active = True
        self.progress.configure(mode="indeterminate")
        self.progress.start(10)
        self.generate_button.state(["disabled"])
        self.cancel_button.state(["!disabled"])
        self.status.set("Exportando con Blender en segundo plano…")

        def run():
            try:
                def progress(text):
                    self.after(0, self.status.set, text)
                if data.get("engine") in ("texture_forge", "mobile_avatar"):
                    if data["engine"] == "mobile_avatar":
                        from aethryx_mobile import export_mobile as studio_export
                    else:
                        from aethryx_texture_forge import studio_export
                    result = studio_export(data, output, cancelled, progress)
                    if result is None:
                        self.after(0, self._generation_cancelled)
                    else:
                        self.after(0, self._generation_finished, str(result))
                    return
                report = export_with_blender(data["executable"], data["source"], output, cancelled,
                                             repair=data.get("repair", False), progress=progress)
            except Exception as exc:
                self.after(0, self._generation_failed, str(exc))
                return
            if report is None:
                self.after(0, self._generation_cancelled)
            else:
                self.after(0, self.append_log, json.dumps(report, ensure_ascii=False))
                self.after(0, self._generation_finished, str(output))

        threading.Thread(target=run, daemon=True).start()

    def _finish_component_job(self, status, *, error=None, result=None):
        active, self.active_component_job = self.active_component_job, None
        if active is None:
            return
        identifier, attempt = active
        try:
            self.component_jobs.transition(identifier, status, error, result, expected="running", attempt=attempt)
            if self.jobs_dialog and self.jobs_dialog.winfo_exists():
                self.jobs_dialog.refresh()
        except (OSError, sqlite3.Error, ValueError) as exc:
            self.append_log(f"No se pudo actualizar la cola de componentes. {exc}")

    def recover_generation(self):
        if not self._workspace_available():
            return
        path = filedialog.askopenfilename(initialdir=str(generation_recovery_directory()),
                                          filetypes=[("Generación de Studio", "triposg-*.aeth")])
        if not path:
            return
        try:
            data = load_project(path)
            if not data["image"] or not data["output"]:
                raise ValueError("La recuperación necesita una referencia y un archivo de salida.")
        except (OSError, ValueError) as exc:
            messagebox.showerror("Recuperar generación", str(exc))
            return
        if not messagebox.askyesno("Recuperar generación", "¿Restaurar la referencia y los parámetros de TripoSG?"):
            return
        self.image_path.set(data["image"])
        self.output_path.set(data["output"])
        self.engine.set("triposg")
        for key in ("steps", "faces", "seed", "guidance"):
            getattr(self, key).set(data["settings"][key])
        self.reference_regions = data["references"]
        self._load_reference_preview()
        self.status.set("Parámetros recuperados. Puedes iniciar un intento nuevo.")

    def _finish_generation_record(self, status):
        path, self.generation_recovery = self.generation_recovery, None
        if path is None:
            return
        try:
            if status == "complete":
                path.unlink(missing_ok=True)
            else:
                path.rename(path.with_name(path.stem.removesuffix("-started") + f"-{status}.aeth"))
        except OSError as exc:
            self.append_log(f"No se pudo actualizar la recuperación de TripoSG. {exc}")

    def generate(self, *, queued_job=None, engine=None, engine_options=None, resolved=False):
        if not self._workspace_available():
            return
        image, primary_region = generation_reference(self.reference_regions, self.image_path.get().strip())
        if primary_region is None and any(
                self._same_path(r["path"], image) for r in self.reference_regions):
            messagebox.showerror(
                "Referencia principal requerida",
                "Abre Analizar hoja y aprueba una vista principal antes de generar."
            )
            return
        self._load_reference_preview()
        output = self.output_path.get().strip()
        if not os.path.isfile(image):
            messagebox.showerror("Imagen no valida", "Selecciona un archivo de imagen existente.")
            return
        if os.path.splitext(image)[1].lower() not in SUPPORTED_IMAGES:
            messagebox.showerror("Formato no compatible", "La imagen debe ser PNG, JPG, WEBP o BMP.")
            return
        if not output.lower().endswith(".glb"):
            messagebox.showerror("Formato de salida", "La salida de generacion debe tener extension .glb.")
            return
        worker_py = self._resolve_worker_python()
        if not worker_py or not os.path.isfile(worker_py):
            messagebox.showerror(
                "Entorno no encontrado",
                "Configura un runtime Python externo (Archivo → Configurar Python de generación…) o instala el backend CUDA.",
            )
            return
        try:
            for label, variable, default in (
                ("Pasos", self.steps, 50),
                ("Limite de caras", self.faces, -1),
                ("Semilla", self.seed, 42),
                ("Guidance", self.guidance, 7.0),
            ):
                if not str(self.getvar(str(variable))).strip():
                    variable.set(default)
                try:
                    variable.get()
                except tk.TclError:
                    raise ValueError(f"{label}: introduce un numero valido.") from None
            steps, faces = self.steps.get(), self.faces.get()
            seed, guidance = self.seed.get(), self.guidance.get()
            validate_settings(steps, faces, seed, guidance)
            engine_options = self.triposr_options if engine_options is None else engine_options
            engine = engine or self.engine.get()
            if engine != "triposg" and not resolved:
                fields = (self.image_path, self.output_path, self.steps, self.faces, self.seed, self.guidance)
                snapshot = tuple(field.get() for field in fields)

                def ready(selected):
                    if tuple(field.get() for field in fields) != snapshot:
                        self.status.set("Los parámetros cambiaron durante la comprobación. Inicia la generación de nuevo.")
                        return
                    self.generate(queued_job=queued_job, engine=selected, engine_options=engine_options, resolved=True)

                self.resolve_engine_async(engine, dict(engine_options), ready)
                return
            output = os.path.abspath(output)
            if os.path.exists(output) and not messagebox.askyesno("Reemplazar GLB", f"¿Reemplazar el archivo existente si la generación es válida?\n{output}"):
                return
            os.makedirs(os.path.dirname(output), exist_ok=True)
        except (ValueError, OSError, tk.TclError) as exc:
            messagebox.showerror("Configuración no válida", str(exc))
            return

        allow_model_download = False
        if engine == "triposg":
            try:
                missing_weights = missing_model_weights(skip_background_removal=True)
            except ModelWeightsError as exc:
                messagebox.showerror("Ruta de modelo no válida", str(exc), parent=self)
                return
            if missing_weights:
                model_list = ", ".join(missing_weights)
                if not messagebox.askyesno(
                    "Autorizar descarga de modelos",
                    f"Faltan los pesos de {model_list}.\n\n"
                    "¿Autorizar su descarga ahora? Si eliges No, no se descargarán archivos "
                    "y podrás configurar una ruta local o volver a intentarlo más tarde.",
                    parent=self,
                ):
                    self.status.set("Generación cancelada; no se descargaron pesos.")
                    return
                allow_model_download = True

        if queued_job is None and engine == "triposr":
            self.component_jobs = ComponentJobs(generation_recovery_directory() / "components.sqlite3")
            queued_job = self.component_jobs.add(Path(output).stem, {
                "image": self.image_path.get().strip() or image, "output": output,
                "references": self.reference_regions, "engine": engine,
                "engine_options": {"resolution": 128, **engine_options},
                "settings": {"steps": steps, "faces": faces, "seed": seed, "guidance": guidance},
            })
        if queued_job is not None:
            self.active_component_job = (queued_job, self.component_jobs.start(queued_job))

        temporary_image = None
        input_description = image
        if engine == "triposg":
            try:
                record = generation_recovery_path()
                record.parent.mkdir(parents=True, exist_ok=True)
                save_project(record, image=image, output=output, model=None, steps=steps, faces=faces,
                             seed=seed, guidance=guidance, references=self.reference_regions)
                self.generation_recovery = record
            except (OSError, ValueError) as exc:
                self.append_log(f"No se pudo guardar la recuperación de TripoSG. {exc}")
        if primary_region:
            try:
                crop = crop_reference(primary_region["path"], primary_region["bbox"])
                handle, temporary_image = tempfile.mkstemp(
                    prefix=".aethryx-reference-",
                    suffix=".png",
                    dir=os.path.dirname(output),
                )
                os.close(handle)
                crop.save(temporary_image, format="PNG")
                input_description = (
                    f"{REFERENCE_VIEW_LABELS[primary_region['view']]} "
                    f"de {os.path.basename(primary_region['path'])}"
                )
            except (OSError, ValueError) as exc:
                if temporary_image and os.path.exists(temporary_image):
                    try:
                        os.remove(temporary_image)
                    except OSError as cleanup_error:
                        self.append_log(f"No se pudo eliminar el recorte temporal: {cleanup_error}")
                messagebox.showerror("No se pudo preparar el recorte", str(exc))
                self._finish_generation_record("failed")
                self._finish_component_job("failed", error=str(exc))
                return
            image = temporary_image
        alpha_path = os.path.join(
            os.path.dirname(output),
            f".aethryx-alpha-{os.path.splitext(os.path.basename(output))[0]}.png",
        )
        try:
            alpha_result = prepare_character_alpha(image, alpha_path)
        except (OSError, ValueError) as exc:
            alpha_result = {"status": "unavailable", "reason": str(exc)}
        if alpha_result["status"] == "available":
            if temporary_image and os.path.exists(temporary_image):
                try:
                    os.remove(temporary_image)
                except OSError:
                    pass
            temporary_image = alpha_path
            image = alpha_path
            self.append_log(f"Primer plano preparado. Fuente de la máscara: {alpha_result['provider']}.")
        else:
            reason = alpha_result["reason"]
            self.append_log("ISNet: fondo no preparado; " + reason)
            messagebox.showerror(
                "ISNet no disponible",
                "No se pudo preparar un canal alfa válido.\n"
                "La generación se canceló para evitar usar una imagen sin máscara.\n\n"
                + reason,
            )
            if temporary_image and os.path.exists(temporary_image):
                try:
                    os.remove(temporary_image)
                except OSError:
                    pass
            self.status.set("Generacion cancelada: canal alfa ISNet no disponible.")
            self._finish_generation_record("failed")
            self._finish_component_job("failed", error=reason)
            return

        self.generation_active = True
        self.cancel_event = threading.Event()
        self.progress.configure(mode="indeterminate")
        self.progress.start(12)
        self.generate_button.state(["disabled"])
        self.cancel_button.state(["!disabled"])
        self.status.set("Preparando generacion...")
        self.append_log(f"Entrada: {input_description}")
        self.append_log(f"Salida: {output}")
        self.append_log(f"Motor: {engine}")
        thread = threading.Thread(
            target=self._run_generation,
            args=(image, output, steps, faces, seed, guidance, self.cancel_event, temporary_image),
            kwargs={
                "engine": engine,
                "engine_options": dict(engine_options),
                "allow_model_download": allow_model_download,
            },
            daemon=True,
        )
        thread.start()

    def cancel_generation(self):
        if self.cancel_event is None:
            return
        self.cancel_event.set()
        process = self.generation_process
        if process is not None and process.poll() is None:
            try:
                terminate_worker(process)
            except OSError as exc:
                self.append_log(f"No se pudo cancelar el proceso: {exc}")
        self.status.set("Cancelando generacion...")

    def _run_generation(
        self, image, output, steps, faces, seed, guidance, cancel_event, temporary_image=None,
        *, engine="triposg", engine_options=None, allow_model_download=False
    ):
        directory = os.path.dirname(output)
        temp_path = None
        process = None
        completion = None
        completion_args = ()
        cleanup_errors = []
        from contextlib import ExitStack
        reservation = ExitStack()
        try:
            handle, temp_path = tempfile.mkstemp(
                prefix=f".{os.path.basename(output)}.",
                suffix=".tmp.glb",
                dir=directory,
            )
            os.close(handle)
            os.remove(temp_path)
            worker_py = self._resolve_worker_python()
            if not worker_py:
                raise RuntimeError("No hay un runtime Python externo configurado para la generación.")
            command = generation_command(worker_py, engine, image, temp_path, steps, faces, seed, guidance,
                                         engine_options, allow_model_download=allow_model_download)
            if cancel_event.is_set():
                completion = self._generation_cancelled
                return

            policy = getattr(self, "resource_policy", None)
            environment = worker_environment(policy=policy)
            from aethryx_genesis import inference_slot
            reservation.enter_context(inference_slot())
            process = subprocess.Popen(
                command,
                cwd=worker_cwd(),
                env=environment,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                creationflags=policy.creation_flags if policy else getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            self.generation_process = process
            threading.Thread(target=self._monitor_generation, args=(process, cancel_event), daemon=True).start()
            if cancel_event.is_set() and process.poll() is None:
                terminate_worker(process)
            recent_output = deque(maxlen=40)
            for line in process.stdout:
                recent_output.append(line)
                self.after(0, lambda text=line: self.append_log(text))
                if "Loading pipeline" in line:
                    self.after(0, lambda: self.status.set("Cargando componentes del modelo..."))
                elif "step " in line.lower():
                    self.after(0, lambda: self.status.set("Reconstruyendo geometria 3D..."))

            process.wait()
            if cancel_event.is_set():
                completion = self._generation_cancelled
            elif process.returncode == 0 and temp_path and os.path.isfile(temp_path):
                validate_glb(temp_path)
                candidate = trimesh.load(temp_path, force="scene")
                if not any(isinstance(mesh, trimesh.Trimesh) and len(mesh.faces) and np.isfinite(mesh.vertices).all() for mesh in candidate.geometry.values()):
                    raise ValueError("La salida no contiene una malla válida.")
                if cancel_event.is_set():
                    completion = self._generation_cancelled
                else:
                    os.replace(temp_path, output)
                    temp_path = None
                    completion = self._generation_finished
                    completion_args = (output,)
            else:
                error = "".join(recent_output) or "El proceso termino sin producir un modelo."
                completion = self._generation_failed
                completion_args = (error,)
        except Exception as exc:
            completion = self._generation_failed
            completion_args = (str(exc),)
        finally:
            reservation.close()
            self.generation_process = None
            for temporary_path in (temp_path, temporary_image):
                if temporary_path and os.path.exists(temporary_path):
                    try:
                        os.remove(temporary_path)
                    except OSError as exc:
                        cleanup_errors.append(f"No se pudo eliminar el archivo temporal {temporary_path}: {exc}")

            if completion is not None:
                def deliver_result(callback=completion, args=completion_args, errors=tuple(cleanup_errors)):
                    for error in errors:
                        self.append_log(error)
                    self._refresh_system_status()
                    callback(*args)

                self.after(0, deliver_result)

    def _generation_finished(self, output):
        queued = self.active_component_job is not None
        self._finish_generation_record("complete")
        self._finish_component_job("complete", result=output)
        self.generation_active = False
        self.progress.stop()
        self.progress.configure(mode="determinate", value=100)
        self.generate_button.state(["!disabled"])
        self.oneclick_button.state(["!disabled"])
        self.cancel_button.state(["disabled"])
        self.status.set(f"Generacion completada: {output}")
        self.append_log(f"Modelo guardado: {output}")
        if not queued:
            self.load_model(output)

    def _generation_cancelled(self, *, detail=None):
        self._finish_generation_record("cancelled")
        self._finish_component_job("cancelled", error=detail)
        self.generation_active = False
        self.progress.stop()
        self.progress.configure(mode="determinate", value=0)
        self.generate_button.state(["!disabled"])
        self.oneclick_button.state(["!disabled"])
        self.cancel_button.state(["disabled"])
        self.status.set(detail or "Generación cancelada. Se conservó cualquier salida anterior.")
        self.append_log(detail or "Generación cancelada. El archivo temporal se descartó.")

    def _generation_failed(self, error):
        self.last_worker_finding = classify_worker_error(error)
        self.last_failure_stage = "generacion"
        self._finish_generation_record("failed")
        self._finish_component_job("failed", error=error)
        self.generation_active = False
        self.progress.stop()
        self.progress.configure(mode="determinate", value=0)
        self.generate_button.state(["!disabled"])
        self.oneclick_button.state(["!disabled"])
        self.cancel_button.state(["disabled"])
        self.status.set("Error durante la generacion")
        self.append_log(error, level="ERROR")
        messagebox.showerror("Error al generar", error[-4000:])


def main():
    if sys.argv[1:] == ["--diagnostico"]:
        report = diagnose_installed_environment()
        out = user_data_root() / "Diagnostics" / "latest.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(report, ensure_ascii=False, indent=2)
        out.write_text(payload, encoding="utf-8")
        print(payload)
        return
    app = AethryxStudio()
    if sys.argv[1:] == ["--smoke-test"]:
        app.withdraw()
        app.update_idletasks()
        app.destroy()
        return
    if sys.argv[1:] == ["--open-diagnostics"]:
        app.after(200, app.show_diagnostics)
    if len(sys.argv) == 3 and sys.argv[1] == "--project":
        project = os.path.abspath(sys.argv[2])
        app.after(200, lambda: app.open_project(project))
    app.mainloop()


if __name__ == "__main__":
    main()
