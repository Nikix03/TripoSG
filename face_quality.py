"""Read-only topology screening for an isolated, unrigged head candidate."""
import argparse
import json
from pathlib import Path

import numpy as np
import trimesh
from aethryx_geometry_recovery import sha256_file


def screen_head(path):
    path = Path(path)
    digest = sha256_file(path)
    scene = trimesh.load(path, force="scene", process=False)
    meshes = scene.dump()
    if not len(meshes) or not all(isinstance(m, trimesh.Trimesh) for m in meshes):
        raise ValueError("Expected a triangular scene")
    mesh = trimesh.util.concatenate(meshes)
    report = screen_topology(mesh)
    if sha256_file(path) != digest:
        raise ValueError("Source changed during review")
    return {"sha256": digest, **report}


def screen_topology(mesh):
    """Measure a static, isolated surface without modifying the source."""
    if not len(mesh.faces) or not np.isfinite(mesh.vertices).all():
        raise ValueError("Expected nonempty finite geometry")
    vertices, inverse = np.unique(mesh.vertices, axis=0, return_inverse=True)
    welded = trimesh.Trimesh(vertices=vertices, faces=inverse[mesh.faces], process=False)
    parts = welded.split(only_watertight=False, repair=False)
    if not len(parts):
        raise ValueError("No connected face components")
    main = max(parts, key=lambda part: len(part.faces))
    area, volume = float(main.area), float(main.volume)
    closed = bool(main.is_watertight and main.is_winding_consistent)
    edge_incidence = np.bincount(main.edges_unique_inverse)
    euler = int(main.euler_number)
    genus = (2 - euler) // 2 if closed and euler <= 2 and euler % 2 == 0 else None
    compactness = float(36 * np.pi * volume**2 / area**3) if closed and volume > 0 and area > 0 else None
    flags = []
    if not closed or volume <= 0:
        flags.append("open_or_invalid_dominant_surface")
    if genus is not None and genus > 32:
        flags.append("high_estimated_genus")
    if compactness is not None and compactness < .015:
        flags.append("very_low_compactness")
    if len(parts) > 32:
        flags.append("fragmentation")
    return {"faces": int(len(mesh.faces)), "components": int(len(parts)),
            "dominant_faces": int(len(main.faces)), "closed_consistent": closed,
            "euler": euler, "estimated_genus": genus, "area": area, "volume": volume,
            "dominant_boundary_edges": int(np.count_nonzero(edge_incidence == 1)),
            "dominant_nonmanifold_edges": int(np.count_nonzero(edge_incidence > 2)),
            "compactness": compactness, "flags": flags,
            "status": "hold_for_review" if flags else "visual_review_required"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    print(json.dumps(screen_head(args.input), indent=2, allow_nan=False))
