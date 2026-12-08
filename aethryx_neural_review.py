"""Evidence and manual gates for rigging a reconstructed body."""

import numpy as np

from aethryx_geometry_recovery import _edge_report, sha256_file


REVIEW_LABELS = {
    "head_and_torso": "Cabeza, cuello y torso identificables con transiciones anatómicas.",
    "limbs_and_hands": "Brazos, piernas y manos aptos para definir y probar articulaciones.",
    "clothing_and_hair": "Pelo, prendas y accesorios no impiden la deformación prevista del cuerpo.",
}


def suggest_body_candidate(components):
    """Suggest a tall, centered component when the spatial evidence is unambiguous."""
    if not components:
        return None
    bounds = np.asarray([component["bounds"] for component in components], dtype=float)
    if bounds.shape != (len(components), 2, 3) or not np.isfinite(bounds).all():
        return None
    extents = bounds[:, 1] - bounds[:, 0]
    minimum, maximum = bounds[:, 0].min(axis=0), bounds[:, 1].max(axis=0)
    height = maximum[1] - minimum[1]
    if height <= 0:
        return None
    center_x = (minimum[0] + maximum[0]) * .5
    candidates = [
        component["id"] for component, box, extent in zip(components, bounds, extents)
        if extent[1] >= .80 * height and extent[1] > max(extent[0], extent[2])
        and box[0, 0] <= center_x <= box[1, 0] and box[0, 1] <= minimum[1] + .12 * height
    ]
    return candidates[0] if len(candidates) == 1 else None


def body_topology(mesh):
    """Measure welded topology without editing the render mesh or its UVs."""
    probe = mesh.copy()
    probe.merge_vertices(merge_tex=True, merge_norm=True, digits_vertex=8)
    bounds = np.asarray(mesh.bounds)
    extent = bounds[1] - bounds[0]
    return {
        "faces": len(mesh.faces),
        "closed_volume": bool(probe.is_volume),
        "dimensions": extent.tolist(),
        "longest_axis": "XYZ"[int(np.argmax(extent))],
        "uv_present": getattr(mesh.visual, "uv", None) is not None,
        **_edge_report(probe),
    }


def require_neural_review(anatomy, model):
    if anatomy.get("geometry_source") != "charactergen":
        return
    review = anatomy.get("neural_body_review")
    review = review if isinstance(review, dict) else {}
    checks = review.get("checks")
    checks = checks if isinstance(checks, dict) else {}
    if (not model or not anatomy.get("source_component")
            or not all(checks.get(key) is True for key in REVIEW_LABELS)
            or review.get("mesh_sha256") != sha256_file(model)):
        raise ValueError("CharacterGen requiere revisar cabeza, extremidades y prendas sobre esta copia antes del rig.")
