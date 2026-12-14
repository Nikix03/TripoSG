"""Native Focus safeguards for CharacterGen and Genesis export."""
from pathlib import Path
import json
import os


def character_root():
    from aethryx_runtime import heavy_resources_root, install_root, user_data_root

    if os.environ.get("AETHRYX_CHARACTERGEN_ROOT"):
        return Path(os.environ["AETHRYX_CHARACTERGEN_ROOT"]).expanduser().resolve()
    relative = Path("external/charactergen-experiment")
    candidates = [heavy_resources_root() / "External" / relative.name, install_root() / relative]
    try:
        saved = json.loads((user_data_root() / "Focus/runtime.json").read_text("utf-8-sig"))
        path = Path(saved["charactergen_root"])
        if path.is_absolute():
            candidates.append(path)
    except (OSError, KeyError, ValueError, TypeError):
        pass
    candidates.append(install_root().parent / relative)
    files = ("runtime/Scripts/python.exe", "source/first_life/first-life-2d.py",
             "source/first_life/first-life-3d.py")
    return next((p.resolve() for p in candidates if all((p / f).is_file() for f in files)), candidates[1])


def export_surface(mesh, label):
    """Retain split vertices. Recover only invalid rows supported by local area vectors."""
    import numpy as np

    xyz = np.asarray(mesh.vertices, dtype=np.float64)
    faces = np.asarray(mesh.faces)
    if not np.isfinite(xyz).all() or not faces.size or faces.min() < 0 or faces.max() >= len(xyz):
        raise ValueError(f"{label} contiene posiciones o índices inválidos.")
    with np.errstate(invalid="ignore", divide="ignore"):
        normals = np.array(mesh.vertex_normals, dtype=np.float64, copy=True)
    lengths = np.linalg.norm(normals, axis=1)
    invalid = ~np.isfinite(lengths) | (lengths < 1e-12)
    if not invalid.any():
        return mesh
    triangles = xyz[faces[invalid[faces].any(axis=1)]]
    vectors = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    local = faces[invalid[faces].any(axis=1)]
    total = np.zeros_like(xyz)
    area = np.zeros(len(xyz))
    for column in local.T:
        np.add.at(total, column, vectors)
        np.add.at(area, column, np.linalg.norm(vectors, axis=1))
    norm = np.linalg.norm(total, axis=1)
    conflict = invalid & (~np.isfinite(norm) | (norm <= area * 1e-6))
    if conflict.any():
        raise ValueError(f"{label} tiene {conflict.sum()} normales sin evidencia geométrica suficiente.")
    normals[invalid] = total[invalid] / norm[invalid, None]
    result = mesh.copy()
    result.vertex_normals = normals
    return result


def audit(glb):
    """Inspect all packed Genesis accessors including animation, skin and morph streams."""
    import numpy as np
    from aethryx_rig import _GlbBuffers

    g = _GlbBuffers(glb)
    g.encode()  # strict JSON including transforms, bounds and extras
    doc = g.document
    for i, acc in enumerate(doc["accessors"]):
        values = g.packed(i)
        view = doc["bufferViews"][acc["bufferView"]]
        if (acc.get("byteOffset", 0) + values.nbytes > view["byteLength"]
                or not np.isfinite(values).all()):
            raise ValueError(f"GLB accessors[{i}] fuera de rango o no finito.")
        for key, bound in (("min", values.min(0)), ("max", values.max(0))):
            if key in acc and not np.array_equal(np.asarray(acc[key], dtype=values.dtype), bound):
                raise ValueError(f"GLB accessors[{i}].{key} inconsistente.")
    for mesh in doc["meshes"]:
        for primitive in mesh["primitives"]:
            attrs = primitive["attributes"]
            xyz = g.packed(attrs["POSITION"])
            if "indices" in primitive and g.packed(primitive["indices"]).max() >= len(xyz):
                raise ValueError("Índice fuera de rango.")
            for group in [attrs, *primitive.get("targets", [])]:
                if any(doc["accessors"][i]["count"] != len(xyz) for i in group.values()):
                    raise ValueError("Atributos de longitud incompatible.")
            if "NORMAL" in attrs and not np.allclose(np.linalg.norm(g.packed(attrs["NORMAL"]), axis=1), 1, atol=.001):
                raise ValueError("Normales inválidas.")
            if "WEIGHTS_0" in attrs:
                weights = g.packed(attrs["WEIGHTS_0"])
                if weights.min() < 0 or not np.allclose(weights.sum(1), 1, atol=.001):
                    raise ValueError("Pesos de skin inválidos.")
                if len(doc["skins"]) != 1 or g.packed(attrs["JOINTS_0"]).max() >= len(doc["skins"][0]["joints"]):
                    raise ValueError("Articulación fuera de rango.")
    return g


def matching_neural_material(source):
    """Recover a cached OBJ conversion only with matching atlas and native provenance."""
    from aethryx_charactergen import verified_native_orientation
    import numpy as np
    import trimesh

    if verified_native_orientation(source) is None:
        return None
    original = Path(source).with_name("output.glb")
    if not original.is_file():
        return None

    def extract(path):
        scene = trimesh.load(path, force="scene", process=False)
        if len(scene.geometry) != 1:
            return None
        mesh = next(iter(scene.geometry.values()))
        material = getattr(mesh.visual, "material", None)
        if getattr(material, "baseColorTexture", None) is None or mesh.visual.uv is None:
            return None
        return material

    try:
        old, neural = extract(source), extract(original)
        if (old is not None and neural is not None
                and np.array_equal(old.baseColorFactor, [102, 102, 102, 255])
                and np.array_equal(neural.baseColorFactor, [255] * 4)
                and neural.metallicFactor == 0 and neural.roughnessFactor == 1
                and np.array_equal(old.baseColorTexture.convert("RGBA"),
                                   neural.baseColorTexture.convert("RGBA"))):
            return neural
    except (OSError, ValueError, IndexError, KeyError):
        return None
    return None
