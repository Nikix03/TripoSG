"""Fit a modular donor with reviewed 3D landmarks and an independent holdout."""
import json
from pathlib import Path

import numpy as np
import trimesh

from aethryx_geometry_recovery import sha256_file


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


def review_mesh_registration(donor, target, annotations):
    """Check source-bound landmarks and both surfaces before proposing a transform."""
    donor, target = Path(donor), Path(target)
    hashes = [sha256_file(mesh) for mesh in (donor, target)]
    if [annotations["donor_sha256"], annotations["target_sha256"]] != hashes:
        raise ValueError("Las anclas deben corresponder a los GLB exactos.")
    pairs = annotations["landmarks"]
    if not isinstance(pairs, dict) or any(not name.strip() or not isinstance(pair, dict)
                                         or pair.get("role") not in ("fit", "holdout")
                                         for name, pair in pairs.items()):
        raise ValueError("Cada ancla necesita nombre y rol fit o holdout.")
    fit, held = ([pair for pair in pairs.values() if pair["role"] == role] for role in ("fit", "holdout"))
    points = [[pair[side] for pair in group] for group in (fit, held) for side in ("donor", "target")]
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
            "max_surface_distance_relative": distances, "landmark_count": len(pairs)}


def save_registration_review(donor, target, annotation_path, output):
    annotations = json.loads(Path(annotation_path).read_text(encoding="utf-8"))
    report = review_mesh_registration(donor, target, annotations)
    with Path(output).open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
    return report
