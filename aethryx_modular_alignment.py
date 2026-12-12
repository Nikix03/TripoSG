"""Fit a modular donor with reviewed 3D landmarks and an independent holdout."""
import json
from pathlib import Path

import numpy as np
import trimesh

from aethryx_geometry_recovery import _load_scene, sha256_file


def review_donor_alignment(source_fit, target_fit, source_holdout, target_holdout, *,
                           donor_has_uv, relative_tolerance=.025):
    """Return a uniform, orientation-preserving registration proposal for review."""
    source, target, check_source, check_target = (
        np.asarray(points, dtype=float)
        for points in (source_fit, target_fit, source_holdout, target_holdout)
    )
    for pair, minimum in (((source, target), 4), ((check_source, check_target), 2)):
        left, right = pair
        if (left.ndim != 2 or left.shape != right.shape or left.shape[1] != 3
                or len(left) < minimum or not np.isfinite(left).all() or not np.isfinite(right).all()):
            raise ValueError("Reviewed fit and holdout landmarks must be finite paired 3D points.")
    if not 0 < relative_tolerance <= .1:
        raise ValueError("Invalid registration tolerance.")
    for fit, holdout in ((source, check_source), (target, check_target)):
        landmarks = np.concatenate((fit, holdout))
        if len(np.unique(landmarks, axis=0)) != len(landmarks):
            raise ValueError("Fit and holdout landmarks must be distinct.")
    origin, destination = source.mean(axis=0), target.mean(axis=0)
    c_source, c_target = source - origin, target - destination
    if min(np.linalg.matrix_rank(c_source), np.linalg.matrix_rank(c_target)) < 3:
        raise ValueError("Fit landmarks must constrain all three spatial axes.")
    u, singular, vt = np.linalg.svd(c_source.T @ c_target)
    correction = np.diag([1, 1, np.sign(np.linalg.det(u @ vt))])
    rotation = (u @ correction @ vt).T
    scale = np.sum(singular * correction.diagonal()) / np.sum(c_source**2)
    translation = destination - scale * rotation @ origin
    matrix = np.eye(4)
    matrix[:3, :3] = scale * rotation
    matrix[:3, 3] = translation
    extent = np.linalg.norm(np.ptp(target, axis=0))

    def error(points, expected):
        return float(np.linalg.norm(points @ matrix[:3, :3].T + translation - expected, axis=1).max() / extent)

    fit_error = error(source, target)
    holdout_error = error(check_source, check_target)
    blockers = []
    if max(fit_error, holdout_error) > relative_tolerance:
        blockers.append("spatial_mismatch")
    if not donor_has_uv:
        blockers.append("missing_donor_uv")
    return {"transform": matrix.tolist(), "fit_error": fit_error, "holdout_error": holdout_error,
            "blockers": blockers, "review_required": True}


def _paired_landmarks(annotations):
    pairs = annotations["landmarks"]
    if not isinstance(pairs, dict) or any(not name.strip() or not isinstance(pair, dict)
                                         or pair.get("role") not in ("fit", "holdout")
                                         for name, pair in pairs.items()):
        raise ValueError("Cada ancla necesita nombre y rol fit o holdout.")
    fit, held = ([pair for pair in pairs.values() if pair["role"] == role] for role in ("fit", "holdout"))
    return [[pair[side] for pair in group] for group in (fit, held) for side in ("donor", "target")]


def review_mesh_registration(donor, target, annotations):
    """Check source-bound landmarks and both surfaces before proposing a transform."""
    donor, target = Path(donor), Path(target)
    hashes = [sha256_file(mesh) for mesh in (donor, target)]
    if [annotations["donor_sha256"], annotations["target_sha256"]] != hashes:
        raise ValueError("Las anclas deben corresponder a los GLB exactos.")
    points = _paired_landmarks(annotations)
    scenes = [trimesh.load(mesh, force="scene", process=False) for mesh in (donor, target)]
    donor_has_uv = all(
        getattr(mesh.visual, "uv", None) is not None and
        len(mesh.visual.uv) == len(mesh.vertices) and np.isfinite(mesh.visual.uv).all()
        for mesh in scenes[0].geometry.values()
    )
    report = review_donor_alignment(*points, donor_has_uv=donor_has_uv)
    distances = {}
    for side, scene, fit_points, held_points in zip(("donor", "target"), scenes, points[:2], points[2:]):
        geometries = scene.dump()
        if not len(geometries) or not all(isinstance(mesh, trimesh.Trimesh) for mesh in geometries):
            raise ValueError("La revisión necesita superficies trianguladas.")
        surface = trimesh.util.concatenate(geometries)
        if not isinstance(surface, trimesh.Trimesh) or not len(surface.faces):
            raise ValueError("La revisión necesita superficies trianguladas.")
        anchors = np.asarray([*fit_points, *held_points], dtype=float)
        offsets = [float(trimesh.proximity.closest_point_naive(surface, point[None, :])[1][0])
                   for point in anchors]
        distances[side] = max(offsets) / float(np.linalg.norm(surface.extents))
    if max(distances.values()) > .005:
        report["blockers"].append("landmark_off_surface")
    return {**report, "donor_sha256": hashes[0], "target_sha256": hashes[1],
            "max_surface_distance_relative": distances, "landmark_count": len(annotations["landmarks"])}


def save_registration_review(donor, target, annotation_path, output):
    annotations = json.loads(Path(annotation_path).read_text(encoding="utf-8"))
    report = review_mesh_registration(donor, target, annotations)
    with Path(output).open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
    return report


def save_icp_review(donor, target, annotation_path, output):
    """Compare a normal-filtered surface registration with the original similarity."""
    from aethryx_anatomical_icp import refine_anatomical_icp

    annotations = json.loads(Path(annotation_path).read_text(encoding="utf-8"))
    report = review_mesh_registration(donor, target, annotations)
    donor_fit, target_fit, donor_holdout, target_holdout = map(np.asarray, _paired_landmarks(annotations))
    extent = np.linalg.norm(np.ptp(target_fit, axis=0))
    similarity = np.asarray(report["transform"])
    refined = similarity
    steps = []
    blockers = [blocker for blocker in report["blockers"] if blocker != "spatial_mismatch"]
    if not blockers:
        surfaces = [trimesh.util.concatenate(_load_scene(path).dump()) for path in (donor, target)]
        refined, steps = refine_anatomical_icp(*surfaces, similarity, donor_fit, target_fit)

    def errors(points, expected, transform):
        return np.linalg.norm(trimesh.transform_points(points, transform) - expected, axis=1) / extent

    fit_error = float(errors(donor_fit, target_fit, refined).max())
    initial = errors(donor_holdout, target_holdout, similarity)
    final = errors(donor_holdout, target_holdout, refined)
    if not steps:
        blockers.append("insufficient_surface_correspondence")
    if fit_error > .025 or final.max() > .025 or final.max() >= initial.max() - 1e-6:
        blockers.append("independent_registration_failed")
    report.update(method="anchored_regional_icp", surface_iterations=steps,
                  refined_transform=refined.tolist(), refined_fit_error=fit_error,
                  refined_holdout_error=float(final.max()), fit_extent=float(extent), icp_blockers=blockers,
                  holdout_landmarks={
                      name: {"similarity": float(before), "icp": float(after)}
                      for name, before, after in zip(
                          (name for name, pair in annotations["landmarks"].items() if pair["role"] == "holdout"),
                          initial, final,
                      )
                  })
    evidence = annotations.get("landmark_evidence")
    if isinstance(evidence, dict):
        report["landmark_evidence"] = evidence
        if evidence.get("kind") == "visible_surface_rays":
            # This is a projection diagnostic in the declared target camera basis.
            offsets = (trimesh.transform_points(donor_holdout, refined) - target_holdout) / extent
            for record, offset in zip(report["holdout_landmarks"].values(), offsets):
                record.update(in_plane_error=float(np.linalg.norm(offset[:2])),
                              depth_error=float(abs(offset[2])))
    with Path(output).open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
    return report


def summarize_icp_review(report):
    """Provide a path-free diagnosis for Studio and KIRIA."""
    blockers = report["icp_blockers"]
    checks = tuple(report["holdout_landmarks"].values())
    worst = max(checks, key=lambda check: check["icp"])
    recommendation = "Revisa el encaje visual por región antes de continuar."
    if blockers:
        recommendation = "Revisa las correspondencias y aporta controles independientes."
        if worst.get("depth_error", 0) > worst.get("in_plane_error", 0):
            recommendation = "Revisa la profundidad del control más afectado en una vista independiente."
    return {"status": "available", "blocked": bool(blockers), "similarity_error": report["holdout_error"],
            "icp_error": report["refined_holdout_error"], "threshold": .025,
            "independent_points": len(checks), "recommendation": recommendation}


def save_hybrid_review(donor, target, annotation_path, report_path, output, *, localized=False):
    """Fit the carrier in world space and export a positional review copy when it passes."""
    from scipy.interpolate import RBFInterpolator

    report_path, output = Path(report_path), Path(output)
    if (Path(donor).suffix.lower() != ".glb" or Path(target).suffix.lower() != ".glb"
            or report_path.suffix.lower() != ".json" or output.suffix.lower() != ".glb"
            or report_path.exists() or output.exists()):
        raise ValueError("Selecciona dos GLB de entrada y rutas nuevas JSON y GLB de salida.")
    annotations = json.loads(Path(annotation_path).read_text(encoding="utf-8"))
    alignment = review_mesh_registration(donor, target, annotations)
    blockers = [blocker for blocker in alignment["blockers"] if blocker != "spatial_mismatch"]
    report = {"alignment": alignment, "status": "hold_for_review", "blockers": blockers,
              "deformation": "localized" if localized else "global"}
    if "landmark_evidence" in annotations:
        report["landmark_evidence"] = annotations["landmark_evidence"]
    if not blockers:
        scene = _load_scene(donor)
        if len(scene.graph.nodes_geometry) != 1:
            raise ValueError("El ajuste requiere una sola instancia de la superficie portadora.")
        world, name = scene.graph[scene.graph.nodes_geometry[0]]
        mesh = scene.geometry[name]
        if not isinstance(mesh, trimesh.Trimesh):
            raise ValueError("La superficie portadora debe estar triangulada.")
        source_fit, target_fit, source_held, target_held = (
            np.asarray(points, dtype=float) for points in _paired_landmarks(annotations)
        )
        extent = np.linalg.norm(np.ptp(target_fit, axis=0))
        center = target_fit.mean(axis=0)
        rigid = np.array(alignment["transform"])
        rigid_fit = trimesh.transform_points(source_fit, rigid)
        rigid_held = trimesh.transform_points(source_held, rigid)
        rbf = RBFInterpolator((rigid_fit - center) / extent, (target_fit - rigid_fit) / extent,
                              kernel="thin_plate_spline", smoothing=1e-5)
        fit_radius = np.linalg.norm(rigid_fit - center, axis=1).max() / extent

        def offsets_at(points):
            normalized = (points - center) / extent
            offsets = rbf(normalized) * extent
            if localized:
                # Keep the fit region intact and fade to zero over one fit diagonal.
                t = np.clip(np.linalg.norm(normalized, axis=1) - fit_radius, 0, 1)
                offsets *= (1 - t * t * (3 - 2 * t))[:, None]
            return offsets

        held = rigid_held + offsets_at(rigid_held)
        rigid_errors = np.linalg.norm(rigid_held - target_held, axis=1) / extent
        adjusted_errors = np.linalg.norm(held - target_held, axis=1) / extent
        holdout_error = float(adjusted_errors.max())
        baseline = trimesh.transform_points(mesh.vertices, rigid @ world)
        offsets = offsets_at(baseline)
        adjusted = baseline + offsets
        displacement = float(np.linalg.norm(offsets, axis=1).max() / extent)
        before = baseline[mesh.faces]
        after = adjusted[mesh.faces]
        before_edges = np.roll(before, -1, axis=1) - before
        after_edges = np.roll(after, -1, axis=1) - after
        lengths = np.linalg.norm(before_edges, axis=2)
        ratios = np.divide(np.linalg.norm(after_edges, axis=2), lengths,
                           out=np.zeros_like(lengths), where=lengths > 0)
        before_normal = np.cross(before_edges[:, 0], before_edges[:, 1])
        after_normal = np.cross(after_edges[:, 0], after_edges[:, 1])
        fold_count = int(np.count_nonzero(np.einsum("ij,ij->i", before_normal, after_normal) <= 0))
        report.update(holdout_error=holdout_error, max_relative_displacement=displacement,
                      edge_ratio=[float(ratios.min()), float(ratios.max())], flipped_or_degenerate_faces=fold_count,
                      vertices=len(mesh.vertices), triangles=len(mesh.faces))
        report["holdout_landmarks"] = {
            name: {"similarity_error": float(initial), "nonrigid_error": float(final)}
            for name, initial, final in zip(
                (name for name, pair in annotations["landmarks"].items() if pair["role"] == "holdout"),
                rigid_errors, adjusted_errors,
            )
        }
        if holdout_error > .025 or holdout_error >= alignment["holdout_error"] - 1e-6:
            blockers.append("independent_holdout")
        if displacement > .08 or ratios.min() < .60 or ratios.max() > 1.60 or fold_count:
            blockers.append("surface_distortion")
        if not blockers:
            if sha256_file(donor) != alignment["donor_sha256"] or sha256_file(target) != alignment["target_sha256"]:
                raise ValueError("Las superficies cambiaron durante el ajuste.")
            mesh.vertices = trimesh.transform_points(adjusted, np.linalg.inv(world))
            payload = scene.export(file_type="glb")
            with output.open("xb") as stream:
                stream.write(payload)
            report.update(status="visual_review_required", output_sha256=sha256_file(output))
    with report_path.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
    return report
