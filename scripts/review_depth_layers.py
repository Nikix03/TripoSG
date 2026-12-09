"""Measure two isolated candidate volumes along an explicitly selected view axis."""

import argparse
import json
from pathlib import Path
import sys

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aethryx_geometry_recovery import _world_mesh_from_path, sha256_file


def compare_depth_layers(meshes, axis):
    """Compare convex projected footprints and depth intervals in common scene units."""
    screen = [component for component in range(3) if component != axis]
    vertices = [np.asarray(mesh.vertices) for mesh in meshes]
    if len(vertices) != 2 or any(len(v) < 4 or not np.isfinite(v).all() for v in vertices):
        raise ValueError("Two volumes with finite vertices are required.")
    projected = np.concatenate(vertices)[:, screen]
    origin = np.min(projected, axis=0)
    span = np.ptp(projected, axis=0).max()
    if span <= 0:
        raise ValueError("The projected extent must be positive.")
    masks = []
    for points in vertices:
        pixels = np.rint((points[:, screen] - origin) * (511 / span)).astype(np.int32)
        mask = np.zeros((512, 512), dtype=np.uint8)
        cv2.fillConvexPoly(mask, cv2.convexHull(pixels), 1)
        masks.append(mask)
    overlap = int(np.count_nonzero(masks[0] & masks[1]))
    union = int(np.count_nonzero(masks[0] | masks[1]))
    intervals = [[float(np.min(v[:, axis])), float(np.max(v[:, axis]))] for v in vertices]
    near, far = sorted(intervals)
    gap = max(0., far[0] - near[1])
    footprint_iou = overlap / union
    closed = [bool(mesh.is_volume) for mesh in meshes]
    return {
        "axis": "xyz"[axis], "depth_intervals": intervals, "depth_gap": gap,
        "gap_to_projected_extent": gap / span, "convex_footprint_iou": footprint_iou,
        "closed_volumes": closed, "faces": [len(mesh.faces) for mesh in meshes],
        "overlapping_separate_volumes": bool(all(closed) and gap > 0 and footprint_iou >= .8),
        "anatomical_review_required": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--axis", choices=list("xyz"), required=True)
    args = parser.parse_args()
    sources = (args.first, args.second)
    meshes = [_world_mesh_from_path(path) for path in sources]
    report = compare_depth_layers(meshes, "xyz".index(args.axis))
    report["source_sha256"] = [sha256_file(path) for path in sources]
    with args.report.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)


if __name__ == "__main__":
    main()
