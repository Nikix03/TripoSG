from pathlib import Path
import json
import sys
import numpy as np
import trimesh

def inspect_mesh(path):
    path = Path(path)
    scene = trimesh.load(str(path), force="scene", process=False)
    mesh = scene.to_geometry()

    if not len(mesh.vertices) or not len(mesh.faces):
        raise ValueError("Malla vacia")

    if not np.isfinite(mesh.vertices).all():
        raise ValueError("Vertices invalidos")

    # FAST_INSPECTOR_0291B
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    total = len(mesh.faces)

    print("Analizando conectividad...", flush=True)

    edges = mesh.face_adjacency

    graph = coo_matrix(
        (
            np.ones(len(edges), dtype=np.uint8),
            (edges[:, 0], edges[:, 1])
        ),
        shape=(total, total)
    ).tocsr()

    count, labels = connected_components(
        graph,
        directed=False
    )

    sizes = np.bincount(labels, minlength=count)
    small = sizes[sizes < max(10, total * 0.001)]

    print("Componentes:", count, flush=True)

    degenerate = int(
        np.count_nonzero(mesh.area_faces <= 1e-12)
    )

    report = {
        "file": str(path.resolve()),
        "vertices": int(len(mesh.vertices)),
        "triangles": int(total),
        "components": int(count),
        "small_components": len(small),
        "degenerate_faces": degenerate,
        "watertight": bool(mesh.is_watertight),
        "dimensions": mesh.extents.tolist(),
        "largest_component_ratio": (
            float(sizes.max() / total) if sizes.size else 0
        ),
        "warnings": [],
        "artistic_validation": "PENDING"
    }

    if len(small):
        report["warnings"].append(
            "Revisar fragmentos pequenos y accesorios"
        )

    if degenerate:
        report["warnings"].append(
            "Caras degeneradas detectadas"
        )

    if not mesh.is_watertight:
        report["warnings"].append(
            "Superficie no cerrada"
        )

    return report

def main():
    if len(sys.argv) < 2:
        raise SystemExit("Indica un archivo GLB")

    report = inspect_mesh(sys.argv[1])
    print(json.dumps(report, indent=2))

    output = Path(sys.argv[1]).with_suffix(
        ".quality.json"
    )

    output.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8"
    )

    print("Informe:", output)

if __name__ == "__main__":
    main()
