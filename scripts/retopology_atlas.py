"""Propose guarded triangle decimation with an existing single glTF atlas."""
import argparse
from io import BytesIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.spatial import cKDTree
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aethryx_geometry_recovery import _edge_report, _require_unrigged_source, sha256_file


def topology(vertices, faces):
    mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=False)
    components = trimesh.graph.connected_components(mesh.face_adjacency, nodes=np.arange(len(faces)))
    edges = _edge_report(mesh)
    return {"components": len(components), "boundary_edges": edges["boundary_edges"],
            "nonmanifold_edges": edges["nonmanifold_edges"]}


def propose(source, target_faces):
    import pymeshlab

    fingerprint = sha256_file(source)
    _require_unrigged_source(source)
    scene = trimesh.load(source, force="scene", process=False)
    if len(scene.graph.nodes_geometry) != 1:
        raise ValueError("This route expects one static geometry instance.")
    (node,) = scene.graph.nodes_geometry
    transform, key = scene.graph[node]
    mesh = scene.geometry[key]
    uv = getattr(mesh.visual, "uv", None)
    material = getattr(mesh.visual, "material", None)
    image = getattr(material, "baseColorTexture", None)
    if (image is None or uv is None or len(uv) != len(mesh.vertices) or not np.isfinite(uv).all()
            or not np.isfinite(mesh.vertices).all() or not 4 <= target_faces < len(mesh.faces)):
        raise ValueError("Expected a smaller face budget and a local texture atlas with valid UV.")
    vertices, reverse = np.unique(mesh.vertices, axis=0, return_inverse=True)
    indexed_faces = reverse[mesh.faces]
    before = topology(vertices, indexed_faces)
    worker = pymeshlab.MeshSet()
    # PyMeshLab's array constructor supplies wedge coordinates without a texture slot.
    # The OBJ import associates every wedge with the actual single atlas.
    with TemporaryDirectory(prefix="aethryx-wedge-") as folder:
        root = Path(folder)
        image.save(root / "atlas.png")
        (root / "atlas.mtl").write_text("newmtl atlas\nmap_Kd atlas.png\n", encoding="ascii")
        wedges = uv[mesh.faces].reshape(-1, 2)
        with (root / "source.obj").open("w", encoding="ascii") as stream:
            stream.write("mtllib atlas.mtl\nusemtl atlas\n")
            np.savetxt(stream, vertices, fmt="v %.10g %.10g %.10g")
            np.savetxt(stream, wedges, fmt="vt %.10g %.10g")
            indices = np.stack((indexed_faces + 1, np.arange(1, wedges.shape[0] + 1).reshape(-1, 3)), axis=-1)
            np.savetxt(stream, indices.reshape(-1, 6), fmt="f %d/%d %d/%d %d/%d")
        worker.load_new_mesh(str(root / "source.obj"))
        worker.meshing_decimation_quadric_edge_collapse_with_texture(
            targetfacenum=target_faces, extratcoordw=2., preserveboundary=True, preservenormal=True,
            optimalplacement=False,
        )
        reduced = worker.current_mesh()
        points = reduced.vertex_matrix()
        faces = reduced.face_matrix()
        wedges = reduced.wedge_tex_coord_matrix()
    if len(faces) == 0 or not np.isfinite(points).all() or not np.isfinite(wedges).all():
        raise ValueError("Decimator returned empty or non-finite geometry.")
    after = topology(points, faces)
    extent = np.linalg.norm(np.ptp(vertices, axis=0))
    if not extent > 0:
        raise ValueError("Mesh has zero extent.")
    # Vertex coverage is a conservative metric and stays separate from visual review.
    distances = cKDTree(points).query(vertices, workers=1)[0] / extent
    report = {"source_sha256": fingerprint, "faces_in": len(mesh.faces), "faces_out": len(faces),
              "faces_requested": target_faces, "topology_in": before, "topology_out": after,
              "vertex_coverage_q95": float(np.quantile(distances, .95)),
              "vertex_coverage_max": float(distances.max()), "review_required": True}
    if (before != after or report["vertex_coverage_q95"] > .01 or report["vertex_coverage_max"] > .04
            or len(faces) == len(mesh.faces)):
        return None, {**report, "status": "rejected"}
    # Weld in topology space, then duplicate only position/UV pairs at atlas seams.
    corner_data = np.column_stack((faces.ravel(), wedges))
    paired, lookup = np.unique(corner_data, axis=0, return_inverse=True)
    texture_slots = ("baseColorTexture", "normalTexture", "metallicRoughnessTexture",
                     "emissiveTexture", "occlusionTexture")
    new_material = material.copy()
    for slot in texture_slots:
        texture = getattr(material, slot)
        if texture is not None:
            # A format-free PIL copy exports as lossless PNG instead of re-encoding JPEG.
            setattr(new_material, slot, texture.copy())
    visual = trimesh.visual.TextureVisuals(uv=paired[:, 1:], material=new_material)
    new_mesh = trimesh.Trimesh(vertices=points[paired[:, 0].astype(int)], faces=lookup.reshape(-1, 3),
                               visual=visual, process=False)
    output = trimesh.Scene()
    output.add_geometry(new_mesh, node_name=node, transform=transform)
    payload = output.export(file_type="glb")
    reopened = trimesh.load(BytesIO(payload), file_type="glb", force="scene", process=False)
    (check_node,) = reopened.graph.nodes_geometry
    check_transform, check_key = reopened.graph[check_node]
    check = reopened.geometry[check_key]
    checks = {
        "transform": np.array_equal(check_transform, transform),
        "faces": np.array_equal(new_mesh.faces, check.faces),
        "positions": np.allclose(new_mesh.vertices, check.vertices, rtol=0, atol=2e-7),
        "uv": np.allclose(new_mesh.visual.uv, check.visual.uv, rtol=0, atol=2e-7),
        "textures": all(np.array_equal(np.asarray(getattr(material, slot)),
                                       np.asarray(getattr(check.visual.material, slot)))
                        for slot in texture_slots),
        "source": sha256_file(source) == fingerprint,
    }
    failures = [name for name, valid in checks.items() if not valid]
    if failures:
        raise ValueError("Retopology failed the GLB data round-trip: " + ", ".join(failures))
    return payload, {**report, "status": "review_candidate"}


def export_proposal(source, destination, target_faces):
    destination = Path(destination)
    if destination.suffix.lower() != ".glb" or destination.exists():
        raise ValueError("Elige un archivo GLB nuevo.")
    payload, report = propose(source, target_faces)
    if payload is not None:
        with TemporaryDirectory(prefix=".atlas-budget-", dir=destination.parent) as folder:
            staged = Path(folder) / "candidate.glb"
            staged.write_bytes(payload)
            os.link(staged, destination)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path, help="New directory for the proposal and report.")
    parser.add_argument("faces", type=int)
    args = parser.parse_args()
    args.output.mkdir()
    payload, report = propose(args.source, args.faces)
    if payload is not None:
        with (args.output / "candidate.glb").open("xb") as stream:
            stream.write(payload)
    with (args.output / "retopology.json").open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
    print(report)


if __name__ == "__main__":
    main()
