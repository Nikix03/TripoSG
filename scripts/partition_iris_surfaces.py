"""Partition manually mapped ocular surface faces into editable GLB material slots."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import sys

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aethryx_nightfall import fingerprint


EYE_REGIONS = ("iris_pink", "iris_cyan")


def partition_iris_surfaces(source, destination, selections):
    expected_hash = fingerprint(source)
    base = trimesh.load(source, force="scene", process=False)
    (original_node,) = base.graph.nodes_geometry
    transform, name = base.graph[original_node]
    mesh = base.geometry[name]
    if (set(selections) != set(EYE_REGIONS) or mesh.visual.uv is None
            or mesh.visual.material.baseColorTexture is None):
        raise ValueError("Both iris selections and the native albedo and UV are required.")

    taken = np.zeros(len(mesh.faces), dtype=bool)
    parts = {}
    for role in EYE_REGIONS:
        ids = np.asarray(selections[role])
        if (ids.ndim != 1 or not len(ids) or ids.dtype.kind not in "iu" or np.any(ids < 0)
                or np.any(ids >= len(taken)) or len(np.unique(ids)) != len(ids) or np.any(taken[ids])):
            raise ValueError("Iris selections must be nonempty, disjoint, valid face IDs.")
        taken[ids] = True
        parts[role] = np.sort(ids)
    if taken.mean() > .01:
        raise ValueError("The iris selections exceed the local surface budget.")
    parts["native_surface"] = np.flatnonzero(~taken)

    texture_slots = ("baseColorTexture", "normalTexture", "metallicRoughnessTexture",
                     "emissiveTexture", "occlusionTexture")
    candidate = trimesh.Scene()
    for role, ids in parts.items():
        part = mesh.submesh([ids], append=True, repair=False)
        material = mesh.visual.material.copy()
        for slot in texture_slots:
            texture = getattr(material, slot)
            if texture is not None:
                setattr(material, slot, texture.copy())
        material.name = role
        part.visual.material = material
        candidate.add_geometry(part, geom_name=role, node_name=role, transform=transform)
    payload = candidate.export(file_type="glb")
    check = trimesh.load(BytesIO(payload), file_type="glb", force="scene", process=False)
    for node in check.graph.nodes_geometry:
        matrix, key = check.graph[node]
        piece = check.geometry[key]
        ids = parts[node]
        if not (np.array_equal(matrix, transform) and piece.visual.material.name == node
                and np.allclose(piece.vertices[piece.faces], mesh.vertices[mesh.faces[ids]], rtol=0, atol=2e-7)
                and np.allclose(piece.visual.uv[piece.faces], mesh.visual.uv[mesh.faces[ids]], rtol=0, atol=2e-7)
                and all(np.array_equal(np.asarray(getattr(piece.visual.material, slot)),
                                       np.asarray(getattr(mesh.visual.material, slot))) for slot in texture_slots)):
            raise ValueError("A material slot changed positions, UV, or instance transform.")
    if set(check.graph.nodes_geometry) != set(parts) or fingerprint(source) != expected_hash:
        raise ValueError("A material slot or the original surface changed.")
    with Path(destination).open("xb") as stream:
        stream.write(payload)
    return {"faces": {name: len(ids) for name, ids in parts.items()},
            "anatomy_review_required": True, "independent_eyeballs": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("selections", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    spec = json.loads(args.selections.read_text(encoding="utf-8"))
    if spec["source_sha256"] != fingerprint(args.source):
        parser.error("The working GLB differs from the reviewed selection source.")
    print(json.dumps(partition_iris_surfaces(args.source, args.destination, spec["face_ids"])))


if __name__ == "__main__":
    main()
