"""Rig a selected neural volume for research while keeping its delivery gate closed."""

import argparse
import json
from pathlib import Path
from time import perf_counter

import numpy as np
import trimesh

from aethryx_geometry_recovery import _load_scene, sha256_file
from aethryx_rig import BODY, deform_pose, export_rigged_avatar, humanoid_skeleton, pose_matrices, skin_weights


def review_neural_rig(source, destination, *, body_node, front_axis):
    source, destination = Path(source), Path(destination)
    if destination.suffix.lower() != ".glb" or destination.exists() or front_axis not in (-1, 1):
        raise ValueError("Indica un GLB nuevo y el eje frontal verificado.")
    start = perf_counter()
    source_sha = sha256_file(source)
    scene = _load_scene(source)
    if body_node not in scene.graph.nodes_geometry:
        raise ValueError("El nodo de prueba no está en el GLB.")
    transform, geometry = scene.graph[body_node]
    body = scene.geometry[geometry].copy()
    body.apply_transform(transform)
    if front_axis == -1:
        # A proper half-turn puts the reviewed front on +Z and preserves handedness.
        body.apply_transform(np.diag([-1., 1., -1., 1.]))
    skeleton = humanoid_skeleton(body)
    vertices = np.asarray(body.vertices)
    report = {}
    poses = {"left_arm": {"LeftUpperArm": (0, 0, 30)},
             "right_knee": {"RightLowerLeg": (25, 0, 0)},
             "left_index": {"LeftIndexProximal": (20, 0, 0)}}
    for finger_focus in (False, True):
        joints, weights = skin_weights(vertices, skeleton, 4, finger_focus=finger_focus)
        left, right = body.edges_unique.T
        edge = np.linalg.norm(vertices[right] - vertices[left], axis=1)
        valid = edge > np.finfo(float).eps
        if not np.isfinite(weights).all() or np.any(weights < 0) or not np.allclose(weights.sum(axis=1), 1):
            raise ValueError("El control de skinning devolvió pesos inválidos.")
        metrics = {}
        for name, pose in poses.items():
            moved = deform_pose(vertices, joints, weights, pose_matrices(skeleton, pose))
            delta = np.linalg.norm(moved - vertices, axis=1) / body.extents[1]
            ratios = np.linalg.norm(moved[right[valid]] - moved[left[valid]], axis=1) / edge[valid]
            metrics[name] = {"peak_displacement_over_height": float(delta.max()),
                             "moved_vertices_above_0_1_percent_height": int(np.count_nonzero(delta > .001)),
                             "edge_change_p95": float(np.quantile(np.abs(ratios - 1), .95)),
                             "extreme_compression_edges": int(np.count_nonzero(ratios < .1))}
        report["finger_focused" if finger_focus else "genesis"] = metrics
    if sha256_file(source) != source_sha:
        raise ValueError("El GLB neural cambió durante el ensayo.")
    exported = export_rigged_avatar(trimesh.Scene({BODY: body}), destination, estimate_face=False, research_only=True)
    return {"status": "research_only", "delivery_approved": False, "body_node": body_node,
            "source_sha256": source_sha, "output_sha256": sha256_file(destination),
            "source_front_z": front_axis, "faces": len(body.faces), "vertices": len(vertices),
            "excluded_source_nodes": len(scene.graph.nodes_geometry) - 1, "seconds": perf_counter() - start,
            "pose_metrics": report, **exported}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "destination"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--body-node", required=True)
    parser.add_argument("--front-z", required=True, type=int, choices=(-1, 1))
    args = parser.parse_args()
    print(json.dumps(review_neural_rig(args.source, args.destination, body_node=args.body_node,
                                       front_axis=args.front_z), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
