"""Typed read-only tool registry for future KIRIA and AETHRYX Connect clients."""
from dataclasses import asdict, dataclass
from pathlib import Path
import re
import unicodedata

import trimesh
from aethryx_avatar import build_avatar_scene_graph, split_disconnected_components


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    input_schema: dict
    permissions: tuple
    available: bool
    project_context_required: bool = False


def list_scene_nodes(model_path):
    path = Path(model_path)
    if not path.is_file():
        return {"status": "unavailable", "reason": "Malla no encontrada"}
    scene = trimesh.load(str(path), force="scene", process=False)
    nodes = []
    for name, geometry in scene.geometry.items():
        nodes.append({
            "id": name,
            "name": name,
            "vertices": int(len(geometry.vertices)),
            "faces": int(len(geometry.faces)),
            "visible": True,
        })
    return {"status": "available", "nodes": nodes}


def get_mesh_statistics(model_path):
    path = Path(model_path)
    if not path.is_file():
        return {"status": "unavailable", "reason": "Malla no encontrada"}
    scene = trimesh.load(str(path), force="scene", process=False)
    vertex_count = sum(len(geometry.vertices) for geometry in scene.geometry.values())
    face_count = sum(len(geometry.faces) for geometry in scene.geometry.values())
    bounds = scene.bounds
    if bounds is None:
        return {"status": "unavailable", "reason": "No se pudieron calcular los límites"}
    return {
        "status": "available",
        "vertices": int(vertex_count),
        "faces": int(face_count),
        "bounds_min": [float(value) for value in bounds[0]],
        "bounds_max": [float(value) for value in bounds[1]],
    }


def get_avatar_scene_graph(context):
    if not isinstance(context, dict):
        return {"status": "unavailable", "reason": "Contexto de proyecto no proporcionado"}
    project_id = context.get("project_id")
    revision = context.get("revision")
    if not project_id or not revision:
        return {"status": "unavailable", "reason": "Faltan project_id o revision"}
    nodes = build_avatar_scene_graph(
        context.get("references"),
        context.get("mesh_stats"),
    )
    return {
        "status": "available",
        "project_id": project_id,
        "revision": revision,
        "nodes": nodes,
    }


def validate_avatar_placeholder():
    return {
        "status": "unavailable",
        "reason": "La validación Unity/VRChat requiere un rig y SDK compatibles",
    }


def get_project_context(context):
    if not isinstance(context, dict):
        return {"status": "unavailable", "reason": "Contexto de proyecto no proporcionado"}
    project_id = context.get("project_id")
    revision = context.get("revision")
    if not project_id or not revision:
        return {"status": "unavailable", "reason": "Faltan project_id o revision"}
    allowed = {}
    for key in ("image", "model", "output", "references", "settings", "mesh_stats", "scene_components"):
        if key in context:
            allowed[key] = context[key]
    return {
        "status": "available",
        "project_id": project_id,
        "revision": revision,
        "context": allowed,
    }


def analyze_project_diagnostics(context):
    project = get_project_context(context)
    if project["status"] != "available":
        return project
    data = project["context"]
    references = data.get("references", [])
    full_views = {
        region.get("view")
        for region in references
        if isinstance(region, dict) and region.get("confirmed") and region.get("origin") != "charactergen-synthetic"
    }
    missing = [
        view for view in ("front", "side", "back", "three_quarter")
        if view not in full_views
    ]
    findings = []
    if not references:
        findings.append("No hay referencias registradas.")
    if missing:
        findings.append("Vistas completas no confirmadas: " + ", ".join(missing) + ".")
    mesh_stats = data.get("mesh_stats")
    if not mesh_stats:
        findings.append("No hay una malla cargada o estadisticas 3D disponibles.")
    else:
        vertices = mesh_stats.get("vertices", 0)
        faces = mesh_stats.get("faces", 0)
        findings.append(f"Malla real cargada: {vertices} vertices y {faces} caras.")
    if not data.get("model"):
        findings.append("No hay modelo 3D importado en el proyecto.")
    anatomy = context.get("anatomy_setup")
    if isinstance(anatomy, dict) and anatomy.get("geometry_source") == "charactergen":
        from aethryx_neural_review import REVIEW_LABELS

        review = anatomy.get("neural_body_review")
        checks = review.get("checks") if isinstance(review, dict) else None
        if not isinstance(checks, dict) or not all(checks.get(key) is True for key in REVIEW_LABELS):
            findings.append("CharacterGen: revisa cabeza, torso, extremidades, pelo y prendas antes de AutoRig.")
        else:
            findings.append("CharacterGen: el proyecto registra una revisión manual; la entrega verifica la copia.")
    components = data.get("scene_components")
    if isinstance(components, list):
        valid_components = [
            component for component in components
            if isinstance(component, dict)
            and isinstance(component.get("node"), str)
            and isinstance(component.get("vertices"), int)
            and isinstance(component.get("faces"), int)
            and isinstance(component.get("visible"), bool)
        ]
        if valid_components:
            visible_count = sum(component["visible"] for component in valid_components)
            findings.append(
                f"Objetos reales en la escena: {len(valid_components)}; "
                f"visibles {visible_count}, ocultos {len(valid_components) - visible_count}."
            )
            findings.extend(
                f"{component['node']}: {component['vertices']} vertices, "
                f"{component['faces']} caras, "
                f"{'visible' if component['visible'] else 'oculto'}."
                for component in valid_components
            )
        elif components:
            findings.append("Los datos de componentes de escena no tienen un formato válido.")
        else:
            findings.append("No hay componentes geométricos cargados en la escena.")
    return {
        "status": "available",
        "project_id": project["project_id"],
        "revision": project["revision"],
        "findings": findings,
        "missing_full_views": missing,
        "source": "deterministic-local",
    }


def inspect_component_geometry(path):
    from pathlib import Path
    import numpy as np
    import trimesh

    if not path or not Path(path).is_file():
        return {"status": "unavailable", "reason": "No hay una malla existente cargada."}
    try:
        scene = trimesh.load(path, force="scene", process=False)
        pieces = {}
        for node in sorted(scene.graph.nodes_geometry):
            _, geometry = scene.graph[node]
            mesh = scene.geometry[geometry]
            if not isinstance(mesh, trimesh.Trimesh):
                continue
            incidence = np.bincount(mesh.edges_unique_inverse)
            hair = mesh.metadata.get("aethryx_hair_review")
            pieces[node] = {
                "triangles": len(mesh.faces),
                "boundary_edges": int(np.count_nonzero(incidence == 1)),
                "nonmanifold_edges": int(np.count_nonzero(incidence > 2)),
                "degenerate_or_duplicate_faces": int(np.count_nonzero(
                    ~(mesh.nondegenerate_faces() & mesh.unique_faces()))),
                "closed_volume": bool(mesh.is_volume),
            }
            if isinstance(hair, dict):
                pieces[node]["hair_review"] = hair
        return {"status": "available", "source": "deterministic-local", "components": pieces}
    except (OSError, ValueError, TypeError) as exc:
        return {"status": "error", "reason": str(exc)}


def summarize_reference_evidence(setup):
    """Report only aggregate evidence without filenames or landmark coordinates."""
    if not setup or not setup.get("views"):
        return {"status": "unavailable", "reason": "Aún no hay un ajuste anatómico."}
    evidence = {}
    for name in ("front", "side", "back"):
        view = setup["views"].get(name)
        if not isinstance(view, dict) or not view.get("image"):
            continue
        origins = view.get("landmark_sources", {})
        evidence[name] = {
            "calibrated": bool(view.get("projection")),
            "detected": sum(value in {"pose_detector", "face_detector"} for value in origins.values()),
            "inferred": sum(value == "silhouette_inference" for value in origins.values()),
            "marked": sum(value == "user_marked" for value in origins.values()),
            "reviewed": len(set(view.get("reviewed_landmarks", []))),
        }
    return {"status": "available", "views": evidence,
            "review_roles": sorted(set(setup.get("review_references", {}))),
            "permits_inferred_depth": setup.get("allow_inferred_depth") is True,
            "source": "deterministic-local"}


TOOL_REGISTRY = {
    "get_hardware_snapshot": ToolDefinition(
        "get_hardware_snapshot", "Consulta el inventario local y una lectura puntual de recursos.",
        {}, ("read",), True,
    ),
    "get_installed_environment": ToolDefinition(
        "get_installed_environment", "Detecta modelos y runtimes locales sin mostrar sus rutas.",
        {}, ("read",), True,
    ),
    "get_last_worker_diagnostic": ToolDefinition(
        "get_last_worker_diagnostic",
        "Muestra el indicio local del último fallo y una acción reversible.",
        {}, ("read",), True, True,
    ),
    "get_reference_evidence": ToolDefinition(
        "get_reference_evidence",
        "Resume calibraciones y procedencia de puntos sin mostrar imágenes, rutas o coordenadas.",
        {}, ("read",), True, True,
    ),
    "inspect_blender_backend": ToolDefinition(
        "inspect_blender_backend",
        "Comprueba si Blender está disponible como backend de exportación local.",
        {}, ("read",), True,
    ),
    "audit_articulated_glb": ToolDefinition(
        "audit_articulated_glb",
        "Audita localmente articulaciones, morphs, materiales y mallas de un GLB articulado.",
        {"model_path": "string"}, ("read",), True,
    ),
    "get_regional_candidate_review": ToolDefinition(
        "get_regional_candidate_review",
        "Muestra las métricas de la última priorización regional sin abrir ni exponer archivos.",
        {}, ("read",), True, True,
    ),
    "get_anatomical_review": ToolDefinition(
        "get_anatomical_review",
        "Resume el último registro anatómico ejecutado en Studio.",
        {}, ("read",), True, True,
    ),
    "get_generation_preferences": ToolDefinition(
        "get_generation_preferences",
        "Muestra la selección del motor y la configuración local sin exponer rutas.",
        {}, ("read",), True, True,
    ),
    "get_component_job_counts": ToolDefinition(
        "get_component_job_counts",
        "Cuenta los trabajos de generación por estado sin exponer rutas ni referencias.",
        {}, ("read",), True, True,
    ),
    "inspect_component_geometry": ToolDefinition(
        "inspect_component_geometry",
        "Mide caras degeneradas, bordes abiertos y cierre de cada pieza guardada.",
        {"model_path": "string"},
        ("read",),
        True,
    ),
    "split_disconnected_components": ToolDefinition(
        "split_disconnected_components",
        "Separa componentes geométricos desconectados sin asignar anatomía.",
        {"model_path": "string"},
        ("read",),
        True,
    ),
    "get_avatar_scene_graph": ToolDefinition(
        "get_avatar_scene_graph",
        "Devuelve el scene graph humanoide y el estado real de sus componentes.",
        {
            "project_id": "string",
            "revision": "string",
            "references": "array",
            "mesh_stats": "object",
        },
        ("read",),
        True,
        True,
    ),
    "list_scene_nodes": ToolDefinition(
        "list_scene_nodes",
        "Lista nodos reales y recuentos básicos de geometría.",
        {"model_path": "string"},
        ("read",),
        True,
    ),
    "get_mesh_statistics": ToolDefinition(
        "get_mesh_statistics",
        "Calcula vértices, caras y límites de una malla existente.",
        {"model_path": "string"},
        ("read",),
        True,
    ),
    "validate_avatar": ToolDefinition(
        "validate_avatar",
        "Valida requisitos reales de avatar humanoide.",
        {"project_id": "string", "revision": "string"},
        ("read",),
        False,
    ),
    "get_project_context": ToolDefinition(
        "get_project_context",
        "Devuelve solo el contexto de proyecto autorizado para lectura.",
        {
            "project_id": "string",
            "revision": "string",
            "fields": "array<string>",
        },
        ("read",),
        True,
        True,
    ),
    "analyze_project_diagnostics": ToolDefinition(
        "analyze_project_diagnostics",
        "Produce diagnosticos locales deterministas basados en referencias y malla.",
        {
            "project_id": "string",
            "revision": "string",
            "references": "array",
            "mesh_stats": "object",
            "model": "string",
            "scene_components": "array<object>",
        },
        ("read",),
        True,
        True,
    ),
}


def tool_catalog():
    return [asdict(tool) for tool in TOOL_REGISTRY.values()]


def answer_local_question(question, context):
    """Map text to fixed read-only tools. Question text never becomes a tool argument."""
    if not isinstance(question, str) or len(question) > 300:
        return {"status": "unavailable", "reason": "Escribe una consulta de hasta 300 caracteres."}
    normalized = unicodedata.normalize("NFKD", question.casefold())
    words = set(re.findall(r"[a-z]+", "".join(char for char in normalized if not unicodedata.combining(char))))
    if words & {"poses", "pose", "liberation", "arrastre"} and context and context.get("last_liberation_review"):
        return {"tool": "get_anatomical_review", **context["last_liberation_review"]}
    routes = (
        ({"anatomia", "anatomico", "anclas", "icp"}, "get_anatomical_review"),
        ({"error", "fallo", "falla", "fallan", "funciona"}, "get_last_worker_diagnostic"),
        ({"vram", "ram", "gpu", "cpu", "npu", "hardware", "recursos"}, "get_hardware_snapshot"),
        ({"motor", "motores", "modelo", "modelos", "runtime", "runtimes"}, "get_installed_environment"),
        ({"referencia", "referencias", "vistas", "calibracion"}, "get_reference_evidence"),
        ({"cola", "trabajo", "trabajos"}, "get_component_job_counts"),
        ({"proyecto", "piezas", "componentes", "malla"}, "analyze_project_diagnostics"),
    )
    for terms, tool in routes:
        if words & terms:
            result = execute_tool(tool, {}, context)
            evidence = {key: value for key, value in result.items() if key not in ("project_id", "revision")}
            return {"tool": tool, **evidence}
    return {"status": "unavailable",
            "reason": "Pregunta por el proyecto, piezas, referencias, cola, hardware, motores o último error."}


def execute_tool(name, inputs, project_context=None, write_allowed=False):
    tool = TOOL_REGISTRY.get(name)
    if tool is None:
        return {"status": "unavailable", "reason": "Herramienta no registrada"}
    if not tool.available:
        return {"status": "unavailable", "reason": "Herramienta no implementada"}
    if not isinstance(inputs, dict):
        return {"status": "error", "reason": "Entrada invalida"}
    if "write" in tool.permissions and not write_allowed:
        return {"status": "denied", "reason": "La herramienta requiere permiso de escritura"}
    if name == "get_hardware_snapshot":
        from aethryx_adaptive import detect_hardware
        snapshot = detect_hardware()
        return {"status": "available", "cpu": snapshot.cpu_name, "ram_gib": snapshot.ram_gib,
                "ram_available_gib": snapshot.ram_available_gib, "gpu": snapshot.gpu_name,
                "vram_total_gib": snapshot.vram_gib,
                "vram_global": snapshot.nvidia_adapters, "accelerators_detected": snapshot.accelerators}
    if name == "get_installed_environment":
        from aethryx_runtime import diagnose_installed_environment
        inventory = diagnose_installed_environment()
        return {"status": "available", "models": {key: bool(path) for key, path in inventory["models"].items()},
                "runtimes": {key: bool(inventory["runtimes"].get(key))
                             for key in ("generation_python", "openvino_python", "blender")}}
    if tool.project_context_required:
        context = dict(project_context or {})
        context.update({
            key: value for key, value in inputs.items()
            if key in ("project_id", "revision", "references", "mesh_stats", "model", "scene_components")
        })
        if name == "get_project_context":
            return get_project_context(context)
        if name == "get_anatomical_review":
            return context.get("last_anatomical_review") or {
                "status": "unavailable", "reason": "Ejecuta la comparación anatómica en Neural Orchestra.",
            }
        if name == "analyze_project_diagnostics":
            return analyze_project_diagnostics(context)
        if name == "get_avatar_scene_graph":
            return get_avatar_scene_graph(context)
        if name == "get_last_worker_diagnostic":
            from aethryx_feedback import STAGES, diagnostic_summary
            stage = context.get("last_failure_stage")
            return {"status": "available", "stage": stage if stage in STAGES else None,
                    **diagnostic_summary(context.get("last_worker_finding"))}
        if name == "get_reference_evidence":
            return summarize_reference_evidence(context.get("anatomy_setup"))
        if name == "get_component_job_counts":
            counts = context.get("component_job_counts")
            if isinstance(counts, dict):
                result = {"status": "available", "counts": counts}
                if isinstance(context.get("charactergen_job_counts"), dict):
                    result["charactergen"] = context["charactergen_job_counts"]
                if isinstance(context.get("charactergen_resource_evidence"), dict):
                    result["charactergen_resources"] = context["charactergen_resource_evidence"]
                if context.get("oneclick_status"):
                    result["oneclick_stage"] = context["oneclick_status"]
                return result
            return {"status": "unavailable", "reason": "La cola local aún no está disponible."}
        if name == "get_generation_preferences":
            config = context.get("generation_preferences")
            if isinstance(config, dict) and config:
                return {"status": "available", "preferences": config}
            return {"status": "unavailable", "reason": "Abre la herramienta desde Studio."}
        if name == "get_regional_candidate_review":
            review = context.get("regional_candidate_review")
            if review:
                return {"status": "available", "candidates": review}
            return {"status": "unavailable", "reason": "Aún no hay una priorización de candidatos."}
    if name == "list_scene_nodes":
        return list_scene_nodes(inputs.get("model_path", ""))
    if name == "get_mesh_statistics":
        return get_mesh_statistics(inputs.get("model_path", ""))
    if name == "inspect_component_geometry":
        return inspect_component_geometry(inputs.get("model_path", ""))
    if name == "audit_articulated_glb":
        from aethryx_bridge import inspect_avatar_glb
        try:
            return {"status": "available", **inspect_avatar_glb(inputs.get("model_path", ""))}
        except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
            return {"status": "error", "reason": str(exc)}
    if name == "inspect_blender_backend":
        import subprocess
        from aethryx_blender import blender_version, find_blender
        executable = find_blender()
        if executable is None:
            return {"status": "unavailable", "reason": "No se detectó una instalación local de Blender."}
        try:
            return {"status": "available", "version": blender_version(executable)}
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            return {"status": "unavailable", "reason": str(exc)}
    if name == "split_disconnected_components":
        return split_disconnected_components(inputs.get("model_path", ""))
    if name == "validate_avatar":
        return validate_avatar_placeholder()
    return {"status": "unavailable", "reason": "Sin ejecutor implementado"}
