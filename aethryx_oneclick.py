"""Prepare a reviewed unrigged GLB and reference set for Genesis delivery."""

from pathlib import Path
import re

import numpy as np
import trimesh

from aethryx_avatar import _mesh_components, split_disconnected_components
from aethryx_delivery import DELIVERY_PROFILES
from aethryx_materials import orthographic_reference_projection
from aethryx_modular import BODY
from aethryx_neural_review import body_topology, sha256_file
from aethryx_rig import _closed_volume_for_rigging
from studio_project import save_project


class OneClickCancelled(Exception):
    """Cancellation requested while preparing a mesh-based avatar project."""


def create_mesh_project(source, destination, component_id, reference_views, profile, *,
                        steps=50, faces=-1, seed=42, guidance=7.0, cancelled=None, on_stage=None,
                        reference_records=None, geometry_source="reviewed_mesh", front_axis=1,
                        neural_checks=None):
    """Create an editable .aeth project without dropping unselected components."""
    def stage(index, label):
        if cancelled is not None and cancelled.is_set():
            raise OneClickCancelled()
        if on_stage is not None:
            on_stage(index, label)

    source = Path(source).resolve()
    destination = Path(destination).resolve()
    if not source.is_file() or source.suffix.lower() not in {".glb", ".gltf", ".obj", ".stl", ".ply"}:
        raise ValueError("Selecciona una malla compatible existente.")
    if profile not in DELIVERY_PROFILES:
        raise ValueError("El perfil de generación no es válido.")
    if front_axis not in (-1, 1):
        raise ValueError("El frente debe ser +Z o −Z.")
    if not isinstance(reference_views, dict) or "front" not in reference_views:
        raise ValueError("Selecciona una referencia frontal para texturizar el cuerpo.")
    views = {}
    for name, value in reference_views.items():
        if name not in ("front", "side", "back"):
            continue
        image = Path(value).resolve()
        if not image.is_file():
            raise FileNotFoundError(f"No se encontró la referencia {name}: {image}")
        views[name] = {"image": str(image)}

    stage(0, "Analizar componentes geométricos")
    weld_uv = geometry_source == "charactergen"
    analysis = split_disconnected_components(source, weld_uv=weld_uv)
    if analysis["status"] != "available":
        raise ValueError(analysis.get("reason", "No se pudieron analizar los componentes."))
    known = {component["id"] for component in analysis["components"]}
    if component_id not in known:
        raise ValueError("El componente seleccionado no pertenece a la fuente actual.")

    selected_mesh = None
    scene = trimesh.Scene()
    added = set()
    orientation = np.diag([front_axis, 1, front_axis, 1])
    stage(1, "Seleccionar cuerpo y conservar los demás componentes")
    for node, index, piece, transform in _mesh_components(source, weld_uv=weld_uv):
        identifier = f"{node}-component-{index}"
        piece = piece.copy()
        piece.apply_transform(orientation @ transform)
        if identifier == component_id:
            if not _closed_volume_for_rigging(piece):
                raise ValueError(
                    "El componente elegido no es un volumen cerrado. "
                    "Se conserva la fuente; selecciona otro candidato o repara una copia."
                )
            selected_mesh = piece
            name = BODY
        else:
            safe_node = re.sub(r"[^A-Za-z0-9_-]+", "-", str(node)).strip("-") or "objeto"
            name = f"componente-{safe_node}-{index}"
            suffix = 1
            while name in added or name == BODY:
                name = f"componente-{safe_node}-{index}-{suffix}"
                suffix += 1
        added.add(name)
        scene.add_geometry(piece, node_name=name, geom_name=name)

    if selected_mesh is None:
        raise ValueError("No se encontró el componente seleccionado.")

    stage(2, "Alinear referencias para proyección de color")
    for name, record in views.items():
        record["projection"] = orthographic_reference_projection(
            selected_mesh.bounds, record["image"], name,
        ).tolist()
    scene.metadata["aethryx_reference_views"] = list(views)
    if destination.exists():
        if not destination.is_dir() or any(destination.iterdir()):
            raise FileExistsError(f"La carpeta de entrega no está vacía: {destination}")
    else:
        destination.mkdir(parents=True)
    modular = destination / "avatar-modular.glb"
    scene.export(str(modular), file_type="glb")
    neural_review = {}
    if weld_uv:
        neural_review["neural_body_review"] = {
            "checks": dict(neural_checks or {}),
            "mesh_sha256": sha256_file(modular),
            "body_topology": body_topology(selected_mesh),
        }
    stage(3, "Guardar el proyecto editable")
    project = destination / "Avatar-revisado.aeth"
    save_project(
        project,
        image=views["front"]["image"],
        model=modular,
        output=destination / "avatar-articulado.glb",
        steps=steps,
        faces=faces,
        seed=seed,
        guidance=guidance,
        references=list(reference_records or ()),
        anatomy_setup={
            "views": views,
            "profile_selection": profile,
            "source_component": component_id,
            "source_geometry_classification": "topological-only",
            "geometry_source": geometry_source,
            "source_front_axis": "-Z" if front_axis == -1 else "+Z",
            "multiview_reconstruction": False,
            "reference_processing": "reference_projection_for_base_color",
            **neural_review,
        },
    )
    return {
        "project": str(project),
        "modular": str(modular),
        "components_preserved": len(added),
        "selected_component": component_id,
        "reference_views": list(views),
        "multiview_reconstruction": False,
        "profile": profile,
    }
