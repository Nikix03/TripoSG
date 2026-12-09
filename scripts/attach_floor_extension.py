"""Keep an original atlas and add only verified floor triangles from extended extraction."""

import argparse
from collections import Counter
from io import BytesIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aethryx_geometry_recovery import _world_mesh_from_path, review_boundary_groups, sha256_file


def _triangle_keys(mesh):
    for triangle in mesh.vertices[mesh.faces]:
        a, b, c = map(tuple, triangle)
        yield min((a, b, c), (b, c, a), (c, a, b))


def attach_floor_extension(atlas, extended, output):
    """Require an exact, orientation-preserving superset with additions below the floor."""
    output = Path(output)
    if output.suffix.lower() != ".glb" or output.exists():
        raise ValueError("Choose a new GLB output.")
    source_hashes = [sha256_file(path) for path in (atlas, extended)]
    source = trimesh.load(atlas, force="scene", process=False)
    (atlas_node,) = source.graph.nodes_geometry
    matrix, key = source.graph[atlas_node]
    base = source.geometry[key]
    uv = getattr(base.visual, "uv", None)
    texture = getattr(getattr(base.visual, "material", None), "baseColorTexture", None)
    if uv is None or texture is None:
        raise ValueError("The base needs an existing UV atlas.")
    base_world, expanded = map(_world_mesh_from_path, (atlas, extended))
    original = Counter(_triangle_keys(base_world))
    additions = []
    for index, triangle in enumerate(_triangle_keys(expanded)):
        if original[triangle]:
            original[triangle] -= 1
        else:
            additions.append(index)
    if any(original.values()) or not additions:
        raise ValueError("The extended extraction must retain every original oriented triangle.")
    if np.max(expanded.vertices[expanded.faces[additions], 1]) > base_world.bounds[0, 1] + 1e-7:
        raise ValueError("The extra triangles extend above the original floor.")
    patch = expanded.submesh([additions], append=True, repair=False)
    if patch.visual.kind != "vertex":
        raise ValueError("Expected a vertex-colored floor extension.")
    source.add_geometry(patch, node_name="floor-extension", geom_name="floor-extension")
    payload = source.export(file_type="glb")
    reopened = trimesh.load(BytesIO(payload), file_type="glb", force="scene", process=False)
    transform, atlas_key = reopened.graph[atlas_node]
    original_atlas = reopened.geometry[atlas_key]
    if not (np.array_equal(transform, matrix) and np.array_equal(original_atlas.vertices, base.vertices)
            and np.array_equal(original_atlas.faces, base.faces)
            and np.allclose(original_atlas.visual.uv, uv, atol=1e-7, rtol=0)
            and np.array_equal(np.asarray(original_atlas.visual.material.baseColorTexture), np.asarray(texture))):
        raise ValueError("The original atlas changed during export.")
    with TemporaryDirectory(dir=output.parent, prefix=".floor-extension-") as directory:
        staged = Path(directory) / "variant.glb"
        staged.write_bytes(payload)
        geometry = review_boundary_groups(staged)["geometric"]
        if geometry["boundary_edges"] or geometry["nonmanifold_edges"]:
            raise ValueError("The welded review mesh still has geometric faults.")
        if source_hashes != [sha256_file(path) for path in (atlas, extended)]:
            raise ValueError("The source files changed during inspection.")
        os.link(staged, output)
    return {"original_faces": len(base.faces), "added_floor_faces": len(additions),
            "atlas_preserved": True, "patch_appearance": "vertex_colors", "geometry": geometry,
            "source_sha256": source_hashes, "output_sha256": sha256_file(output)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("atlas", "extended", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    print(json.dumps(attach_floor_extension(args.atlas, args.extended, args.output)))


if __name__ == "__main__":
    main()
