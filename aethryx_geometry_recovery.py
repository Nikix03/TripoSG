"""Conservative, copy-only geometry recovery and quality-gated optimization."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
from pathlib import Path
import struct
import subprocess
import threading
import time

import numpy as np
import trimesh
from studio_project import validate_finite_json


DEFAULT_FACE_TARGETS = (300_000, 150_000, 70_000)
_VIEW_NAMES = (
    "frontal",
    "posterior",
    "lateral",
    "tres-cuartos",
    "rostro",
    "cabello",
    "manos-accesorios",
)


class GeometryRecoveryError(ValueError):
    """Raised when an input or a candidate fails an explicit safety check."""


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _gltf_document(path):
    path = Path(path)
    if path.suffix.lower() == ".gltf":
        return json.loads(path.read_text(encoding="utf-8"))
    if path.suffix.lower() != ".glb":
        return {}
    with path.open("rb") as stream:
        header = stream.read(12)
        if len(header) != 12:
            raise GeometryRecoveryError("El GLB no tiene una cabecera completa.")
        magic, version, declared_size = struct.unpack("<4sII", header)
        if magic != b"glTF" or version != 2 or declared_size != path.stat().st_size:
            raise GeometryRecoveryError("La cabecera GLB es inválida o no coincide con el tamaño del archivo.")
        chunk_header = stream.read(8)
        if len(chunk_header) != 8:
            raise GeometryRecoveryError("El GLB no contiene un bloque JSON.")
        chunk_size, chunk_type = struct.unpack("<I4s", chunk_header)
        if chunk_type != b"JSON":
            raise GeometryRecoveryError("El primer bloque GLB no es JSON.")
        try:
            return json.loads(stream.read(chunk_size).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise GeometryRecoveryError(f"No se pudo leer el documento GLB: {exc}") from exc


def _require_unrigged_source(path):
    document = _gltf_document(path)
    has_morphs = any(
        primitive.get("targets")
        for mesh in document.get("meshes", [])
        for primitive in mesh.get("primitives", [])
    )
    if document.get("skins") or document.get("animations") or has_morphs:
        raise GeometryRecoveryError(
            "La recuperación actual no modifica GLB con rig, animación o morph targets; "
            "se preservó la fuente."
        )


def _load_scene(path):
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"No se encontró la malla: {path}")
    _require_unrigged_source(path)
    loaded = trimesh.load(str(path), force="scene", process=False)
    if isinstance(loaded, trimesh.Trimesh):
        loaded = trimesh.Scene([loaded])
    if not isinstance(loaded, trimesh.Scene):
        raise GeometryRecoveryError("El archivo no contiene una escena 3D compatible.")
    if not loaded.graph.nodes_geometry:
        raise GeometryRecoveryError("La escena no contiene mallas triangulares.")
    return loaded


def _face_groups(mesh):
    groups = trimesh.graph.connected_components(
        mesh.face_adjacency,
        nodes=np.arange(len(mesh.faces), dtype=np.int64),
        min_len=1,
    )
    return [np.sort(np.asarray(group, dtype=np.int64)) for group in groups]


def _component_entries(scene):
    entries = []
    for node in sorted(scene.graph.nodes_geometry):
        transform, geometry_name = scene.graph[node]
        geometry = scene.geometry[geometry_name]
        if not isinstance(geometry, trimesh.Trimesh) or not len(geometry.faces):
            continue
        groups = _face_groups(geometry)
        if sum(len(group) for group in groups) != len(geometry.faces):
            raise GeometryRecoveryError(f"La separación topológica de {node} no conservó todas las caras.")
        for local_index, face_indices in enumerate(groups):
            component = geometry.submesh([face_indices], append=True, repair=False)
            if not isinstance(component, trimesh.Trimesh) or not len(component.faces):
                raise GeometryRecoveryError(f"El componente {node}:{local_index} no se pudo extraer.")
            entries.append({
                "id": f"{node}:{local_index:04d}",
                "node": node,
                "geometry": geometry_name,
                "local_index": local_index,
                "face_indices": face_indices,
                "mesh": component,
                "transform": np.asarray(transform, dtype=np.float64).copy(),
                "output_node": f"component-{len(entries):04d}",
            })
    if not entries:
        raise GeometryRecoveryError("No se encontraron componentes topológicos.")
    return entries


def _world_mesh(entry):
    mesh = entry["mesh"].copy()
    mesh.apply_transform(entry["transform"])
    return mesh


def _combined_world_mesh(entries):
    meshes = [_world_mesh(entry) for entry in entries]
    return trimesh.util.concatenate(meshes)


def _scene_bounds(entries):
    bounds = np.asarray([_world_mesh(entry).bounds for entry in entries], dtype=np.float64)
    return np.vstack((bounds[:, 0].min(axis=0), bounds[:, 1].max(axis=0)))


def _edge_report(mesh):
    if not len(mesh.edges_unique):
        return {
            "boundary_edges": 0,
            "nonmanifold_edges": 0,
            "boundary_length": 0.0,
            "nonmanifold_length": 0.0,
        }
    counts = np.bincount(mesh.edges_unique_inverse, minlength=len(mesh.edges_unique))
    edges = mesh.edges_unique
    lengths = np.linalg.norm(mesh.vertices[edges[:, 1]] - mesh.vertices[edges[:, 0]], axis=1)
    boundary = counts == 1
    nonmanifold = counts > 2
    return {
        "boundary_edges": int(np.count_nonzero(boundary)),
        "nonmanifold_edges": int(np.count_nonzero(nonmanifold)),
        "boundary_length": float(lengths[boundary].sum()),
        "nonmanifold_length": float(lengths[nonmanifold].sum()),
    }


def review_boundary_groups(path):
    """Locate true geometric boundaries after welding position-identical UV seams."""
    mesh = _world_mesh_from_path(path)
    positions, indices = np.unique(mesh.vertices, axis=0, return_inverse=True)
    welded = trimesh.Trimesh(vertices=positions, faces=indices[mesh.faces], process=False)
    incidence = np.bincount(welded.edges_unique_inverse)
    edges = welded.edges_unique[incidence == 1]
    groups = []
    for nodes in trimesh.graph.connected_components(edges):
        selected = edges[np.isin(edges[:, 0], nodes)]
        degrees = np.unique(selected.ravel(), return_counts=True)[1]
        bounds = np.array([positions[nodes].min(axis=0), positions[nodes].max(axis=0)])
        groups.append({
            "edges": len(selected), "closed_loop": bool((degrees == 2).all()),
            "relative_center": ((bounds.mean(axis=0) - welded.bounds[0])
                                / np.maximum(welded.extents, 1e-12)).tolist(),
            "bounds": bounds.tolist(),
        })
    return {"indexed": _edge_report(mesh), "geometric": _edge_report(welded),
            "groups": groups}


def _face_quality(mesh):
    areas = np.asarray(mesh.area_faces, dtype=np.float64)
    diagonal = max(float(np.linalg.norm(mesh.extents)), 1e-12)
    tolerance = max(diagonal * diagonal * 1e-12, 1e-15)
    faces = np.sort(np.asarray(mesh.faces, dtype=np.int64), axis=1)
    unique_faces = len(np.unique(faces, axis=0))
    return {
        "zero_area_faces": int(np.count_nonzero(areas == 0.0)),
        "near_degenerate_faces": int(np.count_nonzero(areas <= tolerance)),
        "duplicate_faces": int(len(mesh.faces) - unique_faces),
        "area_tolerance": tolerance,
    }


def _mesh_report(mesh):
    bounds = np.asarray(mesh.bounds, dtype=np.float64)
    if not np.isfinite(bounds).all() or not np.isfinite(mesh.vertices).all():
        raise GeometryRecoveryError("La malla tiene coordenadas o límites no finitos.")
    return {
        "vertices": int(len(mesh.vertices)),
        "faces": int(len(mesh.faces)),
        "bounds": bounds.tolist(),
        "extents": np.asarray(mesh.extents, dtype=np.float64).tolist(),
        "surface_area": float(mesh.area),
        "signed_volume": float(mesh.volume),
        "watertight": bool(mesh.is_watertight),
        "positive_volume": bool(mesh.is_volume),
        "winding_consistent": bool(mesh.is_winding_consistent),
        "visual_kind": getattr(mesh.visual, "kind", None),
        "has_uv": getattr(mesh.visual, "uv", None) is not None,
        "edge_quality": _edge_report(mesh),
        "face_quality": _face_quality(mesh),
    }


def _intersection_faces(entries):
    combined = _combined_world_mesh(entries)
    try:
        import pymeshlab
    except ImportError as exc:
        raise GeometryRecoveryError(
            "PyMeshLab es necesario para verificar intersecciones; no se instaló nada."
        ) from exc
    mesh_set = pymeshlab.MeshSet()
    mesh_set.add_mesh(pymeshlab.Mesh(
        vertex_matrix=np.asarray(combined.vertices),
        face_matrix=np.asarray(combined.faces),
    ))
    try:
        mesh_set.compute_selection_by_self_intersections_per_face()
    except Exception as exc:
        raise GeometryRecoveryError(f"Falló el diagnóstico de auto-intersecciones: {exc}") from exc
    selected = np.flatnonzero(mesh_set.current_mesh().face_selection_array())
    results = {}
    offset = 0
    for entry in entries:
        end = offset + len(entry["mesh"].faces)
        results[entry["id"]] = selected[(selected >= offset) & (selected < end)] - offset
        offset = end
    if offset != len(combined.faces):
        raise GeometryRecoveryError("La selección de intersecciones no coincide con el orden de caras.")
    return selected, results


def _position_hint(bounds, component_bounds):
    extents = np.maximum(bounds[1] - bounds[0], 1e-12)
    center = np.asarray(component_bounds, dtype=np.float64).mean(axis=0)
    normalized = np.clip((center - bounds[0]) / extents, 0.0, 1.0)
    return {
        "normalized_xyz": [float(value) for value in normalized],
        "spatial_zone_y": "lower" if normalized[1] < 0.30 else (
            "upper" if normalized[1] > 0.70 else "middle"
        ),
        "spatial_zone_x": "left" if normalized[0] < 0.35 else (
            "right" if normalized[0] > 0.65 else "center"
        ),
        "spatial_zone_z": "front" if normalized[2] > 0.65 else (
            "back" if normalized[2] < 0.35 else "center"
        ),
    }


def analyze_geometry(source_path, *, detect_intersections=True):
    source_path = Path(source_path).resolve()
    source_hash = sha256_file(source_path)
    scene = _load_scene(source_path)
    entries = _component_entries(scene)
    bounds = _scene_bounds(entries)
    selected = np.array([], dtype=np.int64)
    intersections = {}
    if detect_intersections:
        selected, intersections = _intersection_faces(entries)

    components = []
    for entry in entries:
        mesh = entry["mesh"]
        world = _world_mesh(entry)
        report = _mesh_report(mesh)
        report.update({
            "id": entry["id"],
            "source_node": entry["node"],
            "source_geometry": entry["geometry"],
            "classification": "unreviewed",
            "spatial_hint": _position_hint(bounds, world.bounds),
            "selected_self_intersection_faces": int(len(intersections.get(entry["id"], []))),
        })
        components.append(report)

    combined = _combined_world_mesh(entries)
    exact_unique_vertices = len(np.unique(np.asarray(combined.vertices), axis=0))
    summary = _mesh_report(combined)
    summary["components"] = len(entries)
    summary["duplicate_vertex_positions"] = int(len(combined.vertices) - exact_unique_vertices)
    summary["self_intersection_faces"] = int(len(selected))
    if sha256_file(source_path) != source_hash:
        raise GeometryRecoveryError("El hash de la fuente cambió durante el análisis.")
    return {
        "status": "available",
        "source": str(source_path),
        "source_sha256": source_hash,
        "source_bytes": source_path.stat().st_size,
        "bounds": bounds.tolist(),
        "summary": summary,
        "components": components,
        "self_intersections": {
            "status": "available" if detect_intersections else "not_requested",
            "selected_face_count": int(len(selected)),
            "by_component": {
                entry["id"]: [int(index) for index in intersections.get(entry["id"], [])]
                for entry in entries
                if len(intersections.get(entry["id"], []))
            },
        },
        "classification_note": (
            "La separación es topológica. No se asigna anatomía por tamaño; "
            "la semántica permanece sin revisar y las zonas son solo coordenadas espaciales."
        ),
    }


def _scene_from_entries(entries, metadata=None):
    scene = trimesh.Scene()
    if isinstance(metadata, dict):
        scene.metadata.update(metadata)
    for entry in entries:
        scene.add_geometry(
            entry["mesh"],
            geom_name=entry["output_node"],
            node_name=entry["output_node"],
            transform=entry["transform"],
        )
    return scene


def _sampled_vertex_deviation(before, after, *, sample_count=512):
    from scipy.spatial import cKDTree

    if not len(before.vertices) or not len(after.vertices):
        return math.inf

    def samples(vertices):
        indices = np.linspace(
            0, len(vertices) - 1, min(sample_count, len(vertices)), dtype=np.int64
        )
        return np.asarray(vertices, dtype=np.float64)[indices]

    before_sample = samples(before.vertices)
    after_sample = samples(after.vertices)
    before_tree = cKDTree(np.asarray(before.vertices, dtype=np.float64))
    after_tree = cKDTree(np.asarray(after.vertices, dtype=np.float64))
    forward = before_tree.query(after_sample, k=1)[0]
    backward = after_tree.query(before_sample, k=1)[0]
    return float(max(np.max(forward, initial=0.0), np.max(backward, initial=0.0)))


def _repair_candidate_acceptable(before, after, world_diagonal, *, require_closed):
    if not len(after.faces) or not np.isfinite(after.vertices).all():
        return False, "La operación produjo una malla vacía o no finita."
    if require_closed and not after.is_watertight:
        return False, "La operación dejó abierto un componente que estaba cerrado."
    if before.is_volume and not after.is_volume and after.volume >= 0:
        return False, "La operación dañó el volumen cerrado de la fuente."
    old_edges = _edge_report(before)
    new_edges = _edge_report(after)
    if (new_edges["boundary_length"] > old_edges["boundary_length"] + 1e-9
            or new_edges["nonmanifold_length"] > old_edges["nonmanifold_length"] + 1e-9):
        return False, "La operación aumentó bordes abiertos o no manifold."
    bounds_delta = np.abs(np.asarray(after.bounds) - np.asarray(before.bounds))
    if float(bounds_delta.max(initial=0.0)) > max(world_diagonal * 1e-7, 1e-9):
        return False, "La operación desplazó los límites más que la tolerancia conservadora."
    area_scale = max(float(before.area), 1e-12)
    if abs(float(after.area) - float(before.area)) / area_scale > 1e-3:
        return False, "La operación cambió el área superficial más de 0,1%."
    volume_scale = max(abs(float(before.volume)), world_diagonal ** 3 * 1e-12, 1e-15)
    if abs(abs(float(after.volume)) - abs(float(before.volume))) / volume_scale > 1e-3:
        return False, "La operación cambió el volumen más de 0,1%."
    if _sampled_vertex_deviation(before, after) > max(world_diagonal * 1e-5, 1e-8):
        return False, "La desviación muestreada excedió la tolerancia de reparación."
    return True, None


def repair_geometry_copy(source_path, output_path):
    source_path = Path(source_path).resolve()
    output_path = Path(output_path).resolve()
    if output_path == source_path:
        return {"status": "rejected", "reason": "La copia no puede sobrescribir la fuente."}
    if output_path.exists():
        return {"status": "rejected", "reason": "El destino ya existe; no se sobrescribió."}
    source_hash = sha256_file(source_path)
    scene = _load_scene(source_path)
    entries = _component_entries(scene)
    source_bounds = _scene_bounds(entries)
    world_diagonal = max(float(np.linalg.norm(source_bounds[1] - source_bounds[0])), 1e-12)
    selected, selected_by_component = _intersection_faces(entries)

    repaired = []
    removed = []
    operations = []
    preserved = []
    for entry in entries:
        original = entry["mesh"]
        areas = np.asarray(original.area_faces, dtype=np.float64)
        if len(areas) and np.all(areas == 0.0) and abs(float(original.volume)) == 0.0:
            removed.append({
                "component": entry["id"],
                "reason": "todas las caras tienen área y volumen exactamente cero",
                "faces": int(len(original.faces)),
                "classification": "degenerate_geometry_not_semantic_noise_label",
            })
            continue

        work = original.copy()
        changed = False
        reasons = []
        intersecting = np.asarray(selected_by_component.get(entry["id"], []), dtype=np.int64)
        zero_area = np.flatnonzero(areas == 0.0)
        selected_faces = np.unique(np.concatenate((intersecting, zero_area))).astype(np.int64)
        if len(selected_faces):
            mask = np.ones(len(work.faces), dtype=bool)
            mask[selected_faces] = False
            candidate = work.copy()
            candidate.update_faces(mask)
            candidate.remove_unreferenced_vertices()
            trimesh.repair.fill_holes(candidate)
            acceptable, reason = _repair_candidate_acceptable(
                work, candidate, world_diagonal,
                require_closed=bool(work.is_watertight),
            )
            if acceptable:
                work = candidate
                changed = True
                if len(intersecting):
                    reasons.append(f"reconstruidos {len(intersecting)} caras seleccionadas por auto-intersección")
                if len(zero_area):
                    reasons.append(f"retiradas {len(zero_area)} caras de área cero")
            else:
                preserved.append({
                    "component": entry["id"],
                    "reason": reason,
                    "self_intersection_faces": int(len(intersecting)),
                    "zero_area_faces": int(len(zero_area)),
                })

        if not work.is_watertight and len(work.faces):
            candidate = work.copy()
            trimesh.repair.fill_holes(candidate)
            acceptable, reason = _repair_candidate_acceptable(
                work, candidate, world_diagonal, require_closed=False,
            )
            if acceptable and candidate.is_watertight:
                work = candidate
                changed = True
                reasons.append("cerrado de agujero que pasó límites de forma y volumen")
            elif reason:
                preserved.append({"component": entry["id"], "reason": reason})

        if work.is_watertight and work.volume < 0:
            work.invert()
            changed = True
            reasons.append("orientación invertida a volumen positivo sin mover vértices")
        elif not work.is_winding_consistent:
            candidate = work.copy()
            trimesh.repair.fix_normals(candidate, multibody=False)
            if candidate.is_winding_consistent:
                work = candidate
                changed = True
                reasons.append("orientación de caras corregida sin mover vértices")
            else:
                preserved.append({
                    "component": entry["id"],
                    "reason": "no se pudo corregir la orientación de forma consistente",
                })
        if changed:
            operations.append({"component": entry["id"], "operations": reasons})
        repaired.append({**entry, "mesh": work})

    if sha256_file(source_path) != source_hash:
        raise GeometryRecoveryError("El hash de la fuente cambió durante la reparación.")
    remaining, remaining_by_component = _intersection_faces(repaired)
    if len(remaining):
        return {
            "status": "rejected",
            "reason": "Quedaron caras auto-intersectadas; no se exportó un candidato.",
            "source_sha256": source_hash,
            "selected_before": int(len(selected)),
            "selected_after": int(len(remaining)),
            "removed_degenerate_components": removed,
            "operations": operations,
            "preserved": preserved,
            "remaining_by_component": {
                key: [int(index) for index in value]
                for key, value in remaining_by_component.items() if len(value)
            },
        }

    candidate_scene = _scene_from_entries(repaired, scene.metadata)
    try:
        data = candidate_scene.export(file_type="glb")
        round_trip = trimesh.load(io.BytesIO(data), file_type="glb", force="scene", process=False)
        round_entries = _component_entries(round_trip)
        round_intersections, _ = _intersection_faces(round_entries)
        if len(round_intersections):
            raise GeometryRecoveryError("La exportación GLB reintrodujo auto-intersecciones.")
        if len(round_entries) != len(repaired):
            raise GeometryRecoveryError("La exportación GLB no conservó todos los componentes.")
        if sum(len(item["mesh"].faces) for item in round_entries) != sum(
            len(item["mesh"].faces) for item in repaired
        ):
            raise GeometryRecoveryError("La exportación GLB no conservó el total de caras.")
        if not np.allclose(_scene_bounds(round_entries), source_bounds, rtol=0.0, atol=1e-7):
            raise GeometryRecoveryError("La exportación GLB alteró los límites o las transformaciones.")
        with output_path.open("xb") as stream:
            stream.write(data)
    except Exception as exc:
        if output_path.exists():
            output_path.unlink()
        return {
            "status": "rejected",
            "reason": f"La validación del candidato falló: {exc}",
            "source_sha256": source_hash,
            "operations": operations,
            "removed_degenerate_components": removed,
        }

    if sha256_file(source_path) != source_hash:
        output_path.unlink(missing_ok=True)
        raise GeometryRecoveryError("El hash de la fuente cambió; se retiró la copia incompleta.")
    after_bounds = _scene_bounds(repaired)
    return {
        "status": "available",
        "path": str(output_path),
        "source_sha256": source_hash,
        "output_sha256": sha256_file(output_path),
        "before": {
            "components": len(entries),
            "faces": int(sum(len(item["mesh"].faces) for item in entries)),
            "bounds": source_bounds.tolist(),
            "selected_self_intersection_faces": int(len(selected)),
        },
        "after": {
            "components": len(repaired),
            "faces": int(sum(len(item["mesh"].faces) for item in repaired)),
            "bounds": after_bounds.tolist(),
            "selected_self_intersection_faces": 0,
            "watertight_components": int(sum(item["mesh"].is_watertight for item in repaired)),
            "positive_volume_components": int(sum(item["mesh"].is_volume for item in repaired)),
        },
        "removed_degenerate_components": removed,
        "operations": operations,
        "preserved": preserved,
        "self_intersection_validation": "PyMeshLab selection is empty before and after GLB round-trip",
        "source_preserved": sha256_file(source_path) == source_hash,
    }


def _component_face_budgets(entries, target_faces):
    counts = np.asarray([len(entry["mesh"].faces) for entry in entries], dtype=np.int64)
    minima = np.asarray([
        min(count, 4) if entry["mesh"].is_volume else count
        for entry, count in zip(entries, counts)
    ], dtype=np.int64)
    minimum_total = int(minima.sum())
    if target_faces < minimum_total:
        return None, {
            "status": "rejected",
            "reason": (
                f"El objetivo ({target_faces}) es inferior al mínimo "
                f"({minimum_total}) para conservar todos los componentes."
            ),
            "minimum_faces_to_preserve_components": minimum_total,
        }
    budget = min(target_faces, int(counts.sum()))
    capacity = counts - minima
    reducible = int(capacity.sum())
    available = budget - minimum_total
    if reducible == 0 or available <= 0:
        allocations = minima.copy()
    else:
        ideal = capacity.astype(np.float64) * (available / reducible)
        allocations = minima + np.floor(ideal).astype(np.int64)
        left = budget - int(allocations.sum())
        if left:
            fractions = ideal - np.floor(ideal)
            order = np.argsort(-fractions, kind="stable")
            for index in order:
                if left == 0:
                    break
                if allocations[index] < counts[index]:
                    allocations[index] += 1
                    left -= 1
    return allocations, None


def _visual_attributes_supported(mesh):
    visual = mesh.visual
    return (
        getattr(visual, "kind", None) is None
        and getattr(visual, "uv", None) is None
        and getattr(visual, "material", None) is None
    )


def optimize_geometry_copy(source_path, output_path, target_faces):
    source_path = Path(source_path).resolve()
    output_path = Path(output_path).resolve()
    if type(target_faces) is not int or target_faces < 4:
        return {"status": "rejected", "reason": "El objetivo debe ser un entero de al menos 4 caras."}
    if output_path == source_path:
        return {"status": "rejected", "reason": "La optimización no puede sobrescribir la fuente."}
    if output_path.exists():
        return {"status": "rejected", "reason": "El destino ya existe; no se sobrescribió."}
    source_hash = sha256_file(source_path)
    scene = _load_scene(source_path)
    rendered = (scene.geometry[scene.graph[node][1]] for node in scene.graph.nodes_geometry)
    if any(not _visual_attributes_supported(mesh) for mesh in rendered
           if isinstance(mesh, trimesh.Trimesh) and len(mesh.faces)):
        return {
            "status": "rejected",
            "reason": "No se simplificó: esta ruta no remapea UV, materiales ni colores.",
            "source_sha256": source_hash,
        }
    entries = _component_entries(scene)
    source_bounds = _scene_bounds(entries)
    source_faces = int(sum(len(entry["mesh"].faces) for entry in entries))
    allocations, rejection = _component_face_budgets(entries, target_faces)
    if rejection:
        return rejection
    import fast_simplification

    candidate_entries = []
    outcomes = []
    global_diagonal = max(float(np.linalg.norm(source_bounds[1] - source_bounds[0])), 1e-12)
    simplification_failures = 0
    maximum_deviation = 0.0
    for entry, allocated in zip(entries, allocations):
        original = entry["mesh"]
        if allocated >= len(original.faces):
            candidate_entries.append(entry)
            continue
        try:
            vertices, faces = fast_simplification.simplify(
                np.asarray(original.vertices),
                np.asarray(original.faces),
                target_count=int(allocated),
                lossless=False,
            )
            candidate = trimesh.Trimesh(vertices=vertices, faces=faces, process=True)
            if (not len(candidate.faces) or not np.isfinite(candidate.vertices).all()
                    or not candidate.is_winding_consistent
                    or (original.is_watertight and not candidate.is_watertight)
                    or (original.is_volume and not candidate.is_volume)
                    or len(candidate.split(only_watertight=False, repair=False)) != 1):
                raise GeometryRecoveryError("La simplificación perdió el cierre o la topología del componente.")
            if candidate.volume < 0 and candidate.is_watertight:
                candidate.invert()
            world_before = _world_mesh(entry)
            world_after = candidate.copy()
            world_after.apply_transform(entry["transform"])
            deviation = _sampled_vertex_deviation(world_before, world_after)
            if deviation > global_diagonal * 0.01:
                raise GeometryRecoveryError(
                    f"Desviación vértice-más-cercano {deviation:.6g} > 1% de la diagonal."
                )
            maximum_deviation = max(maximum_deviation, deviation)
            candidate_entries.append({**entry, "mesh": candidate})
            outcomes.append({"component": entry["id"], "status": "simplified",
                             "before_faces": len(original.faces), "after_faces": len(candidate.faces),
                             "sampled_vertex_deviation": deviation})
        except Exception as exc:
            simplification_failures += 1
            candidate_entries.append(entry)
            outcomes.append({"component": entry["id"], "status": "preserved",
                             "reason": str(exc), "faces": len(original.faces)})

    actual_faces = int(sum(len(entry["mesh"].faces) for entry in candidate_entries))
    if actual_faces > target_faces * 1.05:
        return {
            "status": "rejected",
            "reason": "La calidad topológica impidió alcanzar el presupuesto sin forzar componentes.",
            "source_sha256": source_hash,
            "target_faces": target_faces,
            "actual_faces": actual_faces,
            "source_faces": source_faces,
            "components_preserved": len(candidate_entries),
            "simplified_components": sum(item["status"] == "simplified" for item in outcomes),
            "preserved_components": sum(item["status"] == "preserved" for item in outcomes),
            "component_outcomes": outcomes,
        }

    candidate_bounds = _scene_bounds(candidate_entries)
    bounds_tolerance = np.maximum(source_bounds[1] - source_bounds[0], 1e-12) * 0.005
    if np.any(np.abs(candidate_bounds - source_bounds) > np.tile(bounds_tolerance, (2, 1))):
        return {"status": "rejected", "reason": "La optimización alteró los límites globales más de 0,5%."}
    before_volume = sum(abs(float(entry["mesh"].volume)) for entry in entries)
    after_volume = sum(abs(float(entry["mesh"].volume)) for entry in candidate_entries)
    volume_delta = abs(after_volume - before_volume) / max(before_volume, global_diagonal ** 3 * 1e-12, 1e-15)
    if volume_delta > 0.05:
        return {
            "status": "rejected",
            "reason": "La optimización alteró el volumen total más de 5%.",
            "volume_delta_fraction": volume_delta,
        }
    candidate_scene = _scene_from_entries(candidate_entries, scene.metadata)
    try:
        data = candidate_scene.export(file_type="glb")
        reopened = trimesh.load(io.BytesIO(data), file_type="glb", force="scene", process=False)
        round_entries = _component_entries(reopened)
        intersections, _ = _intersection_faces(round_entries)
        if len(round_entries) != len(entries):
            raise GeometryRecoveryError("La simplificación/exportación perdió componentes.")
        if len(intersections):
            raise GeometryRecoveryError(
                f"El candidato optimizado introdujo {len(intersections)} caras auto-intersectadas."
            )
        if not np.allclose(_scene_bounds(round_entries), source_bounds, rtol=0.0,
                           atol=np.maximum(source_bounds[1] - source_bounds[0], 1e-12) * 0.005):
            raise GeometryRecoveryError("El candidato GLB no conservó los límites de la fuente.")
        with output_path.open("xb") as stream:
            stream.write(data)
    except Exception as exc:
        if output_path.exists():
            output_path.unlink()
        return {
            "status": "rejected",
            "reason": f"La validación final de optimización falló: {exc}",
            "source_sha256": source_hash,
            "target_faces": target_faces,
            "actual_faces": actual_faces,
            "component_outcomes": outcomes,
        }
    if sha256_file(source_path) != source_hash:
        output_path.unlink(missing_ok=True)
        raise GeometryRecoveryError("El hash de la fuente cambió; se retiró el candidato.")
    return {
        "status": "available",
        "path": str(output_path),
        "source_sha256": source_hash,
        "output_sha256": sha256_file(output_path),
        "target_faces": target_faces,
        "source_faces": source_faces,
        "actual_faces": actual_faces,
        "components_before": len(entries),
        "components_after": len(round_entries),
        "simplified_components": sum(item["status"] == "simplified" for item in outcomes),
        "preserved_components": sum(item["status"] == "preserved" for item in outcomes),
        "simplification_failures": simplification_failures,
        "maximum_sampled_vertex_deviation": maximum_deviation,
        "volume_delta_fraction": volume_delta,
        "bounds_before": source_bounds.tolist(),
        "bounds_after": _scene_bounds(round_entries).tolist(),
        "geometry_deviation_note": (
            "Desviación máxima muestreada vértice-a-vértice en componentes simplificados; "
            "no es distancia Hausdorff de superficie."
        ),
        "components_preserved": True,
    }


def _world_mesh_from_path(path):
    scene = _load_scene(path)
    meshes = []
    for node in sorted(scene.graph.nodes_geometry):
        transform, geometry_name = scene.graph[node]
        geometry = scene.geometry[geometry_name]
        if isinstance(geometry, trimesh.Trimesh) and len(geometry.faces):
            mesh = geometry.copy()
            mesh.apply_transform(transform)
            meshes.append(mesh)
    if not meshes:
        raise GeometryRecoveryError("No hay geometría para renderizar.")
    return trimesh.util.concatenate(meshes)


def render_review_views(model_path, output_directory, reference_bounds):
    from PIL import Image, ImageDraw
    import pyvista as pv
    from aethryx_rendering import orthographic_camera

    output_directory = Path(output_directory)
    output_directory.mkdir(parents=True, exist_ok=True)
    bounds = np.asarray(reference_bounds, dtype=np.float64)
    if bounds.shape != (2, 3) or not np.isfinite(bounds).all():
        raise ValueError("Los límites de cámara deben ser finitos y tener forma (2, 3).")
    mesh = _world_mesh_from_path(model_path)
    height = max(float(bounds[1, 1] - bounds[0, 1]), 1e-9)
    center = bounds.mean(axis=0)
    window_size = (420, 460)
    specs = (
        ("frontal", np.array([0., 0., 1.]), None, None),
        ("posterior", np.array([0., 0., -1.]), None, None),
        ("lateral", np.array([1., 0., 0.]), None, None),
        ("tres-cuartos", np.array([.70710678, 0., .70710678]), None, None),
        ("rostro", np.array([0., 0., 1.]), center + np.array([0., .375 * height, 0.]), .17 * height),
        ("cabello", np.array([0., 0., -1.]), center + np.array([0., .28 * height, 0.]), .34 * height),
        ("manos-accesorios", np.array([0., 0., 1.]), center + np.array([0., .04 * height, 0.]), .43 * height),
    )
    faces = np.column_stack((np.full(len(mesh.faces), 3, dtype=np.int64), mesh.faces)).ravel()
    poly = pv.PolyData(np.asarray(mesh.vertices), faces)
    paths = {}
    rendered = []
    for name, direction, target, scale in specs:
        plotter = pv.Plotter(off_screen=True, window_size=window_size)
        try:
            plotter.set_background("#121621")
            plotter.add_mesh(poly, color="#c6d4df", smooth_shading=True)
            plotter.enable_parallel_projection()
            if target is None:
                position, focal, up, parallel_scale = orthographic_camera(
                    bounds, direction, np.array([0., 1., 0.]), window_size,
                )
            else:
                focal = target
                up = np.array([0., 1., 0.])
                position = focal + direction * height * 3
                parallel_scale = scale
            plotter.camera_position = (position, focal, up)
            plotter.camera.parallel_scale = parallel_scale
            plotter.reset_camera_clipping_range()
            pixels = plotter.screenshot(return_img=True)
        finally:
            plotter.close()
        image = Image.fromarray(pixels[:, :, :3])
        target_path = output_directory / f"{name}.png"
        with target_path.open("xb") as stream:
            image.save(stream, format="PNG")
        paths[name] = target_path
        rendered.append(image)

    margin = 12
    label_height = 30
    tile_width, tile_height = window_size
    board = Image.new("RGB", (2 * tile_width + 3 * margin,
                              4 * (tile_height + label_height) + 5 * margin), "#121621")
    draw = ImageDraw.Draw(board)
    for index, (name, image) in enumerate(zip(_VIEW_NAMES, rendered)):
        x = margin + (index % 2) * (tile_width + margin)
        y = margin + (index // 2) * (tile_height + label_height + margin)
        draw.text((x, y), name.replace("-", " ").title(), fill="#00d9ff")
        board.paste(image, (x, y + label_height))
    board_path = output_directory / "review-board.png"
    with board_path.open("xb") as stream:
        board.save(stream, format="PNG")
    paths["board"] = board_path
    return {name: str(path) for name, path in paths.items()}


def render_comparison_board(source_views, candidate_views, output_path, candidate_label):
    from PIL import Image, ImageDraw

    output_path = Path(output_path)
    images = []
    for name in _VIEW_NAMES:
        images.append((name, Image.open(source_views[name]).convert("RGB"),
                       Image.open(candidate_views[name]).convert("RGB")))
    tile_width = max(max(left.width, right.width) for _, left, right in images)
    tile_height = max(max(left.height, right.height) for _, left, right in images)
    header = 52
    label = 28
    margin = 10
    row_height = label + tile_height
    board = Image.new(
        "RGB",
        (margin * 3 + tile_width * 2, header + margin * 2 + row_height * len(images)),
        "#121621",
    )
    draw = ImageDraw.Draw(board)
    draw.text((margin, 12), "Original · misma cámara", fill="#00d9ff")
    draw.text((margin + tile_width + margin, 12), candidate_label, fill="#00d9ff")
    for index, (name, left, right) in enumerate(images):
        y = header + margin + index * row_height
        draw.text((margin, y), name.replace("-", " ").title(), fill="#00d9ff")
        board.paste(left, (margin, y + label))
        board.paste(right, (margin * 2 + tile_width, y + label))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("xb") as stream:
        board.save(stream, format="PNG")
    return str(output_path)


def _write_json_new(path, document):
    validate_finite_json(document, str(path.name))
    path = Path(path)
    if path.exists():
        raise FileExistsError(f"No se sobrescribirá la evidencia existente: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(document, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def _write_component_csv(path, components):
    path = Path(path)
    if path.exists():
        raise FileExistsError(f"No se sobrescribirá el inventario existente: {path}")
    fields = (
        "id", "source_node", "source_geometry", "classification", "vertices", "faces",
        "surface_area", "signed_volume", "watertight", "positive_volume",
        "winding_consistent", "boundary_edges", "nonmanifold_edges", "zero_area_faces",
        "near_degenerate_faces", "duplicate_faces", "selected_self_intersection_faces",
        "normalized_xyz", "spatial_zone_x", "spatial_zone_y", "spatial_zone_z",
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for component in components:
            row = {key: component.get(key) for key in fields}
            row["boundary_edges"] = component["edge_quality"]["boundary_edges"]
            row["nonmanifold_edges"] = component["edge_quality"]["nonmanifold_edges"]
            row["zero_area_faces"] = component["face_quality"]["zero_area_faces"]
            row["near_degenerate_faces"] = component["face_quality"]["near_degenerate_faces"]
            row["duplicate_faces"] = component["face_quality"]["duplicate_faces"]
            hint = component["spatial_hint"]
            row["normalized_xyz"] = json.dumps(hint["normalized_xyz"])
            row["spatial_zone_x"] = hint["spatial_zone_x"]
            row["spatial_zone_y"] = hint["spatial_zone_y"]
            row["spatial_zone_z"] = hint["spatial_zone_z"]
            writer.writerow(row)


def _gpu_snapshot():
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,memory.used,utilization.gpu",
             "--format=csv,noheader,nounits"],
            check=True,
            capture_output=True,
            text=True,
            timeout=5,
        )
        return {"status": "available", "scope": "system_global_not_process_attributed",
                "rows": [line.strip() for line in result.stdout.splitlines() if line.strip()]}
    except (OSError, subprocess.SubprocessError) as exc:
        return {"status": "unavailable", "reason": str(exc)}


class _ResourceSampler:
    def __init__(self):
        import psutil

        self._process = psutil.Process()
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._thread = None
        self._start_rss = 0
        self._peak_rss = 0
        self._peak_gpu_used_mib = 0
        self._peak_gpu_snapshot = None
        self._start_cpu = 0.0
        self._start_time = 0.0
        self._gpu_start = None
        self._gpu_end = None

    def _sample(self):
        import psutil

        while not self._stop.is_set():
            try:
                rss = self._process.memory_info().rss
                gpu = _gpu_snapshot()
                with self._lock:
                    self._peak_rss = max(self._peak_rss, rss)
                    if gpu["status"] == "available":
                        for row in gpu["rows"]:
                            fields = [part.strip() for part in row.split(",")]
                            if len(fields) >= 4:
                                used = int(fields[2])
                                if used >= self._peak_gpu_used_mib:
                                    self._peak_gpu_used_mib = used
                                    self._peak_gpu_snapshot = gpu
            except (psutil.Error, ValueError):
                pass
            self._stop.wait(1.0)

    def start(self):
        self._start_rss = self._process.memory_info().rss
        self._peak_rss = self._start_rss
        self._start_cpu = sum(self._process.cpu_times()[:2])
        self._start_time = time.perf_counter()
        self._gpu_start = _gpu_snapshot()
        self._thread = threading.Thread(target=self._sample, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=3)
        self._gpu_end = _gpu_snapshot()
        end_rss = self._process.memory_info().rss
        cpu = sum(self._process.cpu_times()[:2]) - self._start_cpu
        return {
            "process_ram_scope": "entire_current_process_including_studio_when_called_from_ui",
            "process_ram_start_mib": round(self._start_rss / 1048576, 2),
            "process_ram_peak_mib": round(self._peak_rss / 1048576, 2),
            "process_ram_end_mib": round(end_rss / 1048576, 2),
            "process_cpu_seconds": round(cpu, 3),
            "wall_seconds": round(time.perf_counter() - self._start_time, 3),
            "gpu_memory_scope": "global_nvidia_smi_not_attributed_to_this_process",
            "gpu_start": self._gpu_start,
            "gpu_sampled_peak": self._peak_gpu_snapshot,
            "gpu_end": self._gpu_end,
            "gpu_sample_interval_seconds": 1,
            "sampling_note": "VRAM snapshots include unrelated processes and are not a worker peak.",
        }


def run_geometry_recovery(source_path, output_directory, *, targets=DEFAULT_FACE_TARGETS):
    source_path = Path(source_path).resolve()
    output_directory = Path(output_directory).resolve()
    output_directory.mkdir(parents=True, exist_ok=True)
    initial_hash = sha256_file(source_path)
    resources = _ResourceSampler()
    resources.start()
    report = {
        "status": "running",
        "source": str(source_path),
        "source_sha256": initial_hash,
        "output_directory": str(output_directory),
        "requested_face_targets": list(targets),
        "optimization_results": [],
    }
    try:
        audit = analyze_geometry(source_path)
        _write_json_new(output_directory / "source-audit.json", audit)
        _write_component_csv(output_directory / "component-inventory.csv", audit["components"])
        source_views = render_review_views(
            source_path, output_directory / "source-views", audit["bounds"],
        )
        report["source_views"] = source_views

        repair_path = output_directory / "triposg-recovered-high-quality.glb"
        repair = repair_geometry_copy(source_path, repair_path)
        report["recovery"] = repair
        if repair["status"] != "available":
            report["status"] = "rejected"
            return report

        repaired_views = render_review_views(
            repair_path, output_directory / "recovered-views", audit["bounds"],
        )
        report["recovered_views"] = repaired_views
        report["recovery_comparison"] = render_comparison_board(
            source_views, repaired_views,
            output_directory / "source-vs-recovered.png",
            "Recuperación",
        )

        for target in targets:
            target = int(target)
            candidate_path = output_directory / f"triposg-recovered-{target}-faces.glb"
            result = optimize_geometry_copy(repair_path, candidate_path, target)
            if result["status"] == "available":
                views = render_review_views(
                    candidate_path,
                    output_directory / f"candidate-{target}-views",
                    audit["bounds"],
                )
                result["views"] = views
                result["comparison"] = render_comparison_board(
                    source_views, views,
                    output_directory / f"source-vs-{target}-faces.png",
                    f"Objetivo {target:,} · resultado {result['actual_faces']:,}",
                )
            _write_json_new(output_directory / f"optimization-{target}.json", result)
            report["optimization_results"].append(result)
        report["status"] = "available"
    finally:
        report["resources"] = resources.stop()
        report["source_sha256_after"] = sha256_file(source_path)
        report["source_preserved"] = report["source_sha256_after"] == initial_hash
        if not report["source_preserved"]:
            report["status"] = "rejected"
            report["source_integrity_error"] = "El SHA-256 de la fuente cambió durante la operación."
        _write_json_new(output_directory / "recovery-report.json", report)
    return report
