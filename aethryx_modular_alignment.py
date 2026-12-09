"""Fit a modular donor with reviewed 3D landmarks and an independent holdout."""
import numpy as np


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
