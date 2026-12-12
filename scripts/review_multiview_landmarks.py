"""Audit cross-view observations against the mesh and their declared cameras."""

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image
import trimesh

from aethryx_geometry_recovery import _world_mesh_from_path, sha256_file
from aethryx_rendering import orthographic_camera


def view_projection(bounds, direction, size):
    """Match the front, side and three-quarter cameras of render_review."""
    origin, center, up, scale = orthographic_camera(bounds, direction, (0, 1, 0), size)
    look = center - origin
    look /= np.linalg.norm(look)
    right = np.cross(look, up)
    projection = np.stack((right, -up)) * (size[1] / (2 * scale))
    offset = (np.asarray(size) - 1) / 2 - projection @ center
    return projection, offset


def review_point(observations, cameras, mesh, *, pixel_tolerance=6):
    """Triangulate a mark and check both reprojection and surface proximity."""
    if len(observations) < 2:
        raise ValueError("Se requieren dos observaciones como mínimo.")
    pairs = [cameras[view] for view in observations]
    points = np.asarray(list(observations.values()), dtype=float)
    if points.shape != (len(pairs), 2) or not np.isfinite(points).all():
        raise ValueError("Cada observación requiere dos coordenadas finitas.")
    matrix = np.concatenate([projection for projection, _ in pairs])
    offsets = np.asarray([offset for _, offset in pairs])
    point, _, rank, singular = np.linalg.lstsq(matrix, (points - offsets).ravel(), rcond=None)
    if rank < 3 or singular[-1] / singular[0] < .1:
        raise ValueError("Los ángulos entre cámaras no permiten medir profundidad de forma estable.")
    errors = np.linalg.norm((matrix @ point).reshape(-1, 2) + offsets - points, axis=1)
    _, distance, _ = trimesh.proximity.closest_point_naive(mesh, [point])
    relative_distance = float(distance[0] / np.linalg.norm(mesh.extents))
    return {"point": point.tolist(), "pixel_error": dict(zip(observations, errors.tolist())),
            "surface_distance_over_diagonal": relative_distance,
            "admissible": bool(errors.max() <= pixel_tolerance and relative_distance <= .005)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("source", "observations", "report"):
        parser.add_argument(argument, type=Path)
    args = parser.parse_args()
    spec = json.loads(args.observations.read_text(encoding="utf-8-sig"))
    digest = sha256_file(args.source)
    if digest != spec["mesh_sha256"]:
        raise ValueError("Las observaciones corresponden a otro GLB.")
    mesh = _world_mesh_from_path(args.source)
    cameras = {}
    sizes = {}
    for name, view in spec["views"].items():
        capture = args.observations.parent / view["capture"]
        if sha256_file(capture) != view["capture_sha256"]:
            raise ValueError("Cambió una de las capturas de revisión.")
        with Image.open(capture) as image:
            x, y, width, height = view.get("panel", [0, 0, *image.size])
            if min(x, y) < 0 or x + width > image.width or y + height > image.height:
                raise ValueError("Panel fuera de la captura.")
        cameras[name] = view_projection(mesh.bounds, view["direction"], (width, height))
        sizes[name] = (width, height)
    if any(not (0 <= x < sizes[view][0] and 0 <= y < sizes[view][1])
           for point in spec["points"].values() for view, (x, y) in point.items()):
        raise ValueError("Una observación quedó fuera del panel declarado.")
    result = {name: review_point(mark, cameras, mesh) for name, mark in spec["points"].items()}
    report = {"mesh_sha256": digest, "scope": "within_mesh_projection_consistency",
              "view_provenance": spec["view_provenance"], "points": result}
    with args.report.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
