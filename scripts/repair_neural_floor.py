"""Close verified coplanar extraction boundaries on an untextured neural copy."""

import argparse
import io
import json
from pathlib import Path

import numpy as np
import trimesh

from aethryx_geometry_recovery import (_component_entries, _edge_report, _intersection_faces,
                                       review_boundary_groups, sha256_file)
from scripts.review_neural_budgets import _load_static


def repair_neural_floor(source, destination):
    import pymeshlab

    source, destination = Path(source), Path(destination)
    if destination.suffix.lower() != ".glb" or destination.exists():
        raise ValueError("Selecciona un archivo GLB nuevo para la copia.")
    sha = sha256_file(source)
    scene = _load_static(source)
    node, = scene.graph.nodes_geometry
    matrix, geometry = scene.graph[node]
    mesh = scene.geometry[geometry]
    world = mesh.copy()
    world.apply_transform(matrix)
    report = review_boundary_groups(source)
    loops = report["groups"]
    tolerance = world.extents[1] * 1e-6
    if not loops or any(not group["closed_loop"] or group["edges"] > 256
                        or np.any(np.abs(np.asarray(group["bounds"])[:, 1] - world.bounds[0, 1]) > tolerance)
                        for group in loops):
        raise ValueError("La versión experimental requiere únicamente bucles en el plano inferior de extracción.")
    if report["indexed"]["boundary_edges"] != report["geometric"]["boundary_edges"]:
        raise ValueError("Las costuras o vértices duplicados requieren revisión previa.")
    if len(_intersection_faces(_component_entries(scene))[0]):
        raise ValueError("La superficie de origen requiere una revisión de autointersecciones.")
    work = pymeshlab.MeshSet()
    work.add_mesh(pymeshlab.Mesh(vertex_matrix=mesh.vertices, face_matrix=mesh.faces))
    work.meshing_close_holes(maxholesize=max(group["edges"] for group in loops) + 1, selfintersection=True)
    found = work.current_mesh()
    vertices, faces = found.vertex_matrix(), found.face_matrix()
    if not np.array_equal(vertices, mesh.vertices) or not np.array_equal(faces[:len(mesh.faces)], mesh.faces):
        raise ValueError("Se alteró la geometría original durante el cierre.")
    cap = trimesh.Trimesh(vertices, faces, process=False)
    added = faces[len(mesh.faces):]
    world_vertices = trimesh.transform_points(vertices, matrix)
    if not len(added) or np.any(np.abs(world_vertices[added, 1] - world.bounds[0, 1]) > tolerance):
        raise ValueError("El parche salió del plano verificado.")
    scene.geometry[geometry] = cap
    data = scene.export(file_type="glb")
    reopened = trimesh.load(io.BytesIO(data), file_type="glb", force="scene", process=False)
    reopened_matrix, reopened_geometry = reopened.graph[node]
    reopened_mesh = reopened.geometry[reopened_geometry]
    edges = _edge_report(reopened_mesh)
    if (not np.allclose(matrix, reopened_matrix) or edges["boundary_edges"] or edges["nonmanifold_edges"]
            or not reopened_mesh.is_winding_consistent
            or np.any(reopened_mesh.area_faces[len(mesh.faces):] <= 0)
            or len(_intersection_faces(_component_entries(reopened))[0])):
        raise ValueError("La copia cerrada falló los controles de topología o intersección.")
    if sha256_file(source) != sha:
        raise ValueError("La malla de origen cambió durante el ensayo.")
    with destination.open("xb") as stream:
        stream.write(data)
    return {"source_sha256": sha, "output_sha256": sha256_file(destination),
            "closed_loops": [group["edges"] for group in loops], "added_faces": len(added),
            "faces": len(reopened_mesh.faces), "before": report["geometric"], "after": edges,
            "self_intersecting_faces": 0, "review_required": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    print(json.dumps(repair_neural_floor(args.source, args.destination), indent=2))


if __name__ == "__main__":
    main()
