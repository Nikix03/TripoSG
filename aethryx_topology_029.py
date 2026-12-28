from pathlib import Path
import sys
import json
import numpy as np
import trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

def inspect(mesh):
    total = len(mesh.faces)
    edges = mesh.face_adjacency

    graph = coo_matrix(
        (
            np.ones(len(edges), dtype=np.uint8),
            (edges[:, 0], edges[:, 1])
        ),
        shape=(total, total)
    ).tocsr()

    count, labels = connected_components(
        graph, directed=False
    )

    sizes = np.bincount(labels)

    return {
        "vertices": int(len(mesh.vertices)),
        "triangles": int(total),
        "components": int(count),
        "largest_component_ratio": float(
            sizes.max() / total
        ),
        "degenerate_faces": int(
            np.count_nonzero(
                mesh.area_faces <= 1e-12
            )
        ),
        "watertight": bool(mesh.is_watertight)
    }

path = Path(sys.argv[1])

print("Cargando geometria original...", flush=True)

scene = trimesh.load(
    str(path), force="scene", process=False
)

original = scene.to_geometry()

print("Analizando original...", flush=True)
before = inspect(original)

print("Reconstruyendo conectividad...", flush=True)

mesh = trimesh.Trimesh(
    vertices=np.asarray(original.vertices).copy(),
    faces=np.asarray(original.faces).copy(),
    process=False
)

mesh.merge_vertices(digits_vertex=7)
mesh.update_faces(mesh.nondegenerate_faces())
mesh.update_faces(mesh.unique_faces())
mesh.remove_unreferenced_vertices()

print("Analizando topologia recuperada...", flush=True)

after = inspect(mesh)

report = {
    "source": str(path),
    "original": before,
    "welded_geometry": after,
    "original_preserved": True,
    "artistic_validation": "PENDING"
}

target = path.with_suffix(".topology.json")

target.write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print(json.dumps(report, indent=2))
print("Informe:", target)
print("PASS: Original conservado")
