"""Prepare a reviewed unrigged GLB and reference set for Genesis delivery."""

import json
from pathlib import Path
import re

import numpy as np
import trimesh
from PIL import Image

from aethryx_avatar import _mesh_components, split_disconnected_components
from aethryx_charactergen import CharacterGenCancelled, run_character_gen
from aethryx_delivery import DELIVERY_PROFILES, DeliveryCancelled, build_reviewed_delivery
from aethryx_materials import orthographic_reference_projection
from aethryx_modular import BODY
from aethryx_neural_review import body_topology, sha256_file
from aethryx_rig import _closed_volume_for_rigging
from aethryx_reference import build_auto_front_setup, classify_reference_set
from character_sheet import crop_reference, generation_reference
from studio_project import load_project, save_project


class OneClickCancelled(Exception):
    """Cancellation requested while preparing a mesh-based avatar project."""


def run_neural_avatar(folder, request, cancelled, on_stage, *, resource_policy=None, on_progress=None):
    """Route observed references into the private neural runtime without a template fallback."""
    paths = request["images"]
    if len(paths) == 1:
        inputs = list(paths)
    else:
        views, review = classify_reference_set(paths)
        observed = views | review
        roles = ("right_profile", "back", "left_profile", "front")
        if set(observed) != set(roles):
            raise ValueError("CharacterGen requiere frontal, espalda y ambos perfiles identificables por nombre. "
                             "Para sintetizar las vistas restantes, selecciona solo la frontal.")
        inputs = [observed[role] for role in roles]
    if cancelled.is_set():
        raise OneClickCancelled()
    on_stage(0, "Verificar referencias para CharacterGen")
    for source in inputs:
        with Image.open(source) as image:
            image.verify()
    folder = Path(folder)
    approved = next((region for region in request["references"] if region["view"] == "front"
                     and region["primary"] and Path(region["path"]) == Path(inputs[-1])), None)
    hashes = [sha256_file(source) for source in inputs]
    if approved:
        folder.mkdir(parents=True, exist_ok=True)
        front = folder / f"frontal-{hashes[-1]}.png"
        # The crop is regenerated from the verified source and its hash is checked by the engine.
        crop_reference(inputs[-1], approved["bbox"]).save(front)
        if sha256_file(inputs[-1]) != hashes[-1]:
            raise ValueError("La referencia frontal cambió mientras se preparaba.")
        inputs[-1] = str(front)
        hashes[-1] = sha256_file(front)
    checkpoint = folder / "entradas.json"
    if checkpoint.is_file() and json.loads(checkpoint.read_text(encoding="utf-8")) != hashes:
        raise ValueError("Las referencias cambiaron. Inicia un trabajo nuevo.")
    if not checkpoint.is_file():
        folder.mkdir(parents=True, exist_ok=True)
        temporary = checkpoint.with_suffix(".tmp")
        temporary.write_text(json.dumps(hashes), encoding="utf-8")
        temporary.replace(checkpoint)
    try:
        return Path(run_character_gen(
            folder, {"inputs": inputs, "hashes": hashes, "settings": request["settings"]}, cancelled,
            lambda index, label: on_stage(index + 1, label), resource_policy, on_progress=on_progress,
        ))
    except CharacterGenCancelled as exc:
        raise OneClickCancelled() from exc


def run_automatic_avatar(folder, request, cancelled, on_stage, *, resource_policy=None):
    """Prepare an editable frontal draft, then run the native Unity export."""
    def check_cancelled():
        if cancelled.is_set():
            raise OneClickCancelled()

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if resource_policy is not None:
        import psutil
        available = psutil.virtual_memory().available / 1024**3
        if available < resource_policy.minimum_available_ram_gib:
            raise MemoryError(f"RAM insuficiente: {available:.1f} GiB libres; "
                              f"el perfil requiere {resource_policy.minimum_available_ram_gib:.1f} GiB.")
    project = folder / "Genesis.aeth"
    paths = request["images"]
    references = request["references"]
    sources = dict.fromkeys([*paths, *(region["path"] for region in references)])
    hashes = {path: sha256_file(path) for path in sources}
    check_cancelled()
    on_stage(0, "Preparar referencias")
    if project.is_file():
        setup = load_project(project)["anatomy_setup"]
        if setup["source_hashes"] != hashes or any(
            sha256_file(folder / name) != digest
            for name, digest in setup["prepared_hashes"].items()
        ):
            raise ValueError("Las referencias cambiaron. Inicia una generación nueva con estos archivos.")
    else:
        views, review = classify_reference_set(paths) if len(paths) > 1 else ({"front": paths[0]}, {})
        if "front" not in views:
            raise ValueError("Identifica la vista frontal en el nombre del archivo o usa una selección revisada.")
        original = views["front"]
        for path in paths:
            with Image.open(path) as image:
                image.verify()
        frontal_regions = [
            region for region in references
            if region["view"] == "front" and Path(region["path"]).resolve() == Path(original).resolve()
        ]
        image, primary = generation_reference(frontal_regions, original)
        input_kind = "multiview_set" if len(paths) > 1 else "single_image"
        if primary:
            image = folder / "front-panel.png"
            crop_reference(primary["path"], primary["bbox"]).save(image)
            input_kind = "reviewed_sheet"
        on_stage(1, "Detectar silueta y ajustar anatomía frontal")
        setup = build_auto_front_setup(image, work_dir=folder, use_see_through=True, profile="Auto",
                                       cancelled=cancelled, detect_sheet=not primary and len(paths) == 1)
        if "detected_sheet_panel" in setup:
            input_kind = "detected_sheet"
        check_cancelled()
        front = setup["views"]["front"]
        origins = list(front["landmark_sources"].values())
        evidence = {
            "pose_detector_anchors": origins.count("pose_detector"),
            "silhouette_inferred_anchors": origins.count("silhouette_inference"),
            "facial_anchors": len(front["facial_points"]),
            "semantic_mask_available": "mask" in front,
            "observed_views_used_for_fit": ["front"],
            "depth_source": "template",
            "anatomical_confidence": "limited_frontal_evidence",
        }
        setup.update(geometry_source="fitted_template", multiview_reconstruction=False,
                     reference_processing="automatic_frontal_template_fit",
                     automatic_quality="draft", automatic_evidence=evidence, source_hashes=hashes,
                     input_kind=input_kind, observed_reference_paths=views | review,
                     review_references=review)
        setup["prepared_hashes"] = {
            Path(front[key]).name: sha256_file(front[key]) for key in ("image", "body_mask", "mask") if key in front
        }
        if any(sha256_file(path) != digest for path, digest in hashes.items()):
            raise ValueError("Las referencias cambiaron durante el ajuste.")
        save_project(project, image=original, model=None, output=folder / "avatar-articulado.glb",
                     anatomy_setup=setup, references=references, overwrite=False, **request["settings"])
    check_cancelled()
    try:
        return build_reviewed_delivery(
            project, folder, profile=request["profile"], cancelled=cancelled,
            on_stage=lambda index, label: on_stage(index + 2, label),
        )
    except DeliveryCancelled as exc:
        raise OneClickCancelled() from exc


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
    from aethryx_focus import matching_neural_material
    weld_uv = geometry_source == "charactergen"
    neural_material = matching_neural_material(source) if weld_uv else None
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
        if neural_material is not None and getattr(piece.visual, "uv", None) is not None:
            piece.visual.material = neural_material
        if np.asarray(transform).shape != (4, 4) or not np.isfinite(transform).all():
            raise ValueError(f"Transformación no finita o inválida en {identifier}.")
        if not np.isfinite(piece.vertices).all():
            raise ValueError(f"Vértices no finitos en {identifier}.")
        piece.apply_transform(orientation @ transform)
        if not np.isfinite(piece.vertices).all():
            raise ValueError(f"La transformación produjo vértices no finitos en {identifier}.")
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
