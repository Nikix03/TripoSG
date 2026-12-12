"""Generate static neural mesh LODs without changing the original GLB."""

import argparse
import io
import json
from pathlib import Path
import struct
from time import perf_counter

import numpy as np
import trimesh

from aethryx_geometry_recovery import _component_entries, _intersection_faces, sha256_file


def _load_static(source):
    with source.open("rb") as stream:
        magic, version, _, length, kind = struct.unpack("<4sIII4s", stream.read(20))
        if magic != b"glTF" or version != 2 or kind != b"JSON" or length > 16 * 2**20:
            raise ValueError("Se requiere un GLB 2.0 estático.")
        header = json.loads(stream.read(length))
    primitives = [primitive for mesh in header.get("meshes", ()) for primitive in mesh["primitives"]]
    if (len(primitives) != 1 or any(header.get(key) for key in ("skins", "animations", "extensionsRequired"))
            or primitives[0].get("mode", 4) != 4 or primitives[0].get("targets")
            or "material" in primitives[0] or set(primitives[0]["attributes"]) - {"POSITION", "NORMAL"}):
        raise ValueError("Esta reducción estática requiere una sola primitiva sin atributos de apariencia.")
    scene = trimesh.load(source, force="scene", process=False)
    if len(scene.geometry) != 1 or len(scene.graph.nodes_geometry) != 1:
        raise ValueError("Se requiere una sola instancia de geometría.")
    return scene


def _topology(mesh):
    incidence = np.bincount(mesh.edges_unique_inverse)
    components = trimesh.graph.connected_components(mesh.face_adjacency,
                                                     nodes=np.arange(len(mesh.faces)))
    return {"faces": len(mesh.faces), "components": len(components),
            "boundary_edges": int(np.count_nonzero(incidence == 1)),
            "nonmanifold_edges": int(np.count_nonzero(incidence > 2)),
            "euler_characteristic": int(mesh.euler_number)}


def review_budgets(source, output, budgets):
    import pymeshlab

    source, output = Path(source), Path(output)
    source_hash = sha256_file(source)
    scene = _load_static(source)
    node = scene.graph.nodes_geometry[0]
    transform, name = scene.graph[node]
    mesh = scene.geometry[name]
    if not budgets or any(type(count) is not int or not 4 <= count < len(mesh.faces) for count in budgets):
        raise ValueError("Selecciona presupuestos enteros menores que la superficie inicial.")
    initial = _topology(mesh)
    initial["self_intersecting_faces"] = len(_intersection_faces(_component_entries(scene))[0])
    output.mkdir(exist_ok=False)
    outcomes = []
    for budget in dict.fromkeys(budgets):
        started = perf_counter()
        simplifier = pymeshlab.MeshSet()
        simplifier.add_mesh(pymeshlab.Mesh(vertex_matrix=mesh.vertices, face_matrix=mesh.faces))
        simplifier.meshing_decimation_quadric_edge_collapse(
            targetfacenum=budget, preserveboundary=True, boundaryweight=5,
            preservenormal=True, preservetopology=True, autoclean=True,
        )
        reduced = simplifier.current_mesh()
        candidate = trimesh.Trimesh(reduced.vertex_matrix(), reduced.face_matrix(), process=False)
        copy = scene.copy()
        copy.geometry[name] = candidate
        data = copy.export(file_type="glb")
        reopened = trimesh.load(io.BytesIO(data), file_type="glb", force="scene", process=False)
        new_transform, new_name = reopened.graph[node]
        candidate = reopened.geometry[new_name]
        measured = _topology(candidate)
        blockers = []
        if not np.allclose(new_transform, transform):
            blockers.append("instance_transform_changed")
        if not np.isfinite(candidate.vertices).all() or not len(candidate.faces):
            blockers.append("invalid_surface")
        if any(measured[key] != initial[key] for key in (
                "components", "boundary_edges", "nonmanifold_edges", "euler_characteristic")):
            blockers.append("topology_changed")
        if measured["faces"] > budget:
            blockers.append("above_budget")
        if not blockers:
            count = len(_intersection_faces(_component_entries(reopened))[0])
            measured["self_intersecting_faces"] = count
            if count:
                blockers.append("self_intersections")
        result = {"target_faces": budget, **measured, "blockers": blockers,
                  "seconds": perf_counter() - started}
        if not blockers:
            destination = output / f"neural-{budget}.glb"
            with destination.open("xb") as stream:
                stream.write(data)
            result.update(file=destination.name, sha256=sha256_file(destination))
        outcomes.append(result)
    if sha256_file(source) != source_hash:
        raise ValueError("La superficie fuente cambió durante la reducción.")
    report = {"source_sha256": source_hash, "original": initial, "variants": outcomes}
    (output / "budgets.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("budgets", type=int, nargs="+")
    args = parser.parse_args()
    print(json.dumps(review_budgets(args.source, args.output, args.budgets), indent=2))


if __name__ == "__main__":
    main()
