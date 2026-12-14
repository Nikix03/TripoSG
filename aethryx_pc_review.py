"""Texture-aware PC review for a single closed, skinned Genesis body without morphs."""
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from scipy.spatial import cKDTree
import trimesh

from aethryx_focus import audit


def pc_review(content, budget=68000, *, consolidate=False):
    import pymeshlab as pm

    g = audit(content)
    doc = g.document
    candidates = [m for m in doc["meshes"] if m.get("name") == "cuerpo-base"]
    if len(candidates) != 1 or len(candidates[0]["primitives"]) != 1:
        raise ValueError("Se requiere un cuerpo Genesis único.")
    body = candidates[0]["primitives"][0]
    primitives = [p for m in doc["meshes"] for p in m["primitives"]]
    if any(p.get("mode", 4) != 4 or "indices" not in p for p in primitives):
        raise ValueError("Se requieren triángulos indexados.")
    target = budget - sum(doc["accessors"][p["indices"]]["count"] // 3
                          for p in primitives if p is not body)
    attributes = body["attributes"]
    if body.get("targets") or body.get("extensions") or set(attributes) != {
            "POSITION", "NORMAL", "JOINTS_0", "WEIGHTS_0", "TEXCOORD_0"}:
        raise ValueError("La reducción no admite morphs, extensiones o atributos adicionales.")
    indices = g.packed(body["indices"]).reshape(-1, 3)
    if not 1000 <= target < len(indices):
        raise ValueError("Presupuesto incompatible con los componentes conservados.")
    xyz = g.packed(attributes["POSITION"])
    uv = g.packed(attributes["TEXCOORD_0"])
    vertices, first, inverse = np.unique(xyz, axis=0, return_index=True, return_inverse=True)
    inverse = inverse.ravel()
    faces = inverse[indices]
    original = trimesh.Trimesh(vertices, faces, process=False)
    if not original.is_volume:
        raise ValueError("El cuerpo original no es un volumen orientado.")
    for key in ("JOINTS_0", "WEIGHTS_0"):
        data = g.packed(attributes[key])
        if not np.array_equal(data, data[first[inverse]]):
            raise ValueError("La costura tiene influencias incompatibles.")

    # MeshLab needs a texture index per wedge. OBJ supplies it without welding UV seams.
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        material = doc["materials"][body["material"]]["pbrMetallicRoughness"]
        image = doc["textures"][material["baseColorTexture"]["index"]]["source"]
        spec = doc["images"][image]
        view = doc["bufferViews"][spec["bufferView"]]
        start = view.get("byteOffset", 0)
        name = "atlas.png" if spec["mimeType"] == "image/png" else "atlas.jpg"
        (folder / name).write_bytes(g.binary[start:start + view["byteLength"]])
        (folder / "skin.mtl").write_text(f"newmtl skin\nmap_Kd {name}\n")
        obj = folder / "seams.obj"
        with obj.open("w") as stream:
            stream.write("mtllib skin.mtl\n")
            np.savetxt(stream, vertices, fmt="v %.10g %.10g %.10g")
            np.savetxt(stream, uv, fmt="vt %.10g %.10g")
            stream.write("usemtl skin\n")
            pairs = np.stack([faces, indices], axis=2).reshape(-1, 6)
            np.savetxt(stream, pairs + 1, fmt="f %d/%d %d/%d %d/%d")
        session = pm.MeshSet()
        session.load_new_mesh(str(obj))
        session.meshing_decimation_quadric_edge_collapse_with_texture(
            targetfacenum=target, preservenormal=True, preserveboundary=True, optimalplacement=False)
        reduced = session.current_mesh()
        points, triangles = reduced.vertex_matrix(), reduced.face_matrix()
        wedges = reduced.wedge_tex_coord_matrix()
    shape = trimesh.Trimesh(points, triangles, process=False)
    distance, nearest = cKDTree(vertices).query(points)
    if (not shape.is_volume or shape.euler_number != original.euler_number or len(triangles) > target
            or abs(shape.volume / original.volume - 1) > .01 or distance.max() > original.scale * 1e-7
            or cKDTree(points).query(vertices)[0].max() > .015 * original.scale):
        raise ValueError("La reducción excedió las tolerancias de forma, topología o presupuesto.")
    _, ids, new = np.unique(np.column_stack((triangles.ravel(), wedges)), axis=0,
                            return_index=True, return_inverse=True)
    source = triangles.ravel()[ids]
    values = {"POSITION": vertices[nearest[source]], "NORMAL": shape.vertex_normals[source],
              "TEXCOORD_0": wedges[ids]}
    for key in ("JOINTS_0", "WEIGHTS_0"):
        values[key] = g.packed(attributes[key])[first[nearest[source]]]
    for key, data in values.items():
        acc = doc["accessors"][attributes[key]]
        attributes[key] = g.accessor(data, acc["type"], acc["componentType"], bounds=key == "POSITION")
    body["indices"] = g.accessor(new.ravel(), "SCALAR", 5125)
    if consolidate:
        _combine_static_siblings(g, body)
    output = g.encode()
    audit(output)
    return output


def _combine_static_siblings(g, body):
    # This is an optional runtime copy. Keep the modular master and all node indices.
    doc = g.document
    nodes, meshes = doc["nodes"], doc["meshes"]
    ids = [i for i, node in enumerate(nodes) if "mesh" in node]
    parents = [n for n in nodes if set(ids).issubset(n.get("children", []))]
    animated = {ch["target"].get("node") for anim in doc.get("animations", []) for ch in anim["channels"]}
    if (len(parents) != 1 or animated.intersection(ids)
            or sorted(nodes[i]["mesh"] for i in ids) != list(range(len(meshes)))
            or any(set(nodes[i]) != {"mesh", "skin", "name"} or nodes[i]["skin"] != 0 for i in ids)):
        raise ValueError("Las instancias no comparten una transformación estática.")
    pieces = []
    for i in ids:
        mesh = meshes[nodes[i]["mesh"]]
        piece, = mesh["primitives"]
        if (piece.get("material") != body.get("material") or piece.get("targets") or piece.get("extensions")
                or set(piece["attributes"]) != set(body["attributes"])):
            raise ValueError("Los materiales o los atributos son incompatibles.")
        pieces.append(piece)
    owner = next(i for i, piece in zip(ids, pieces) if piece is body)
    arrays = {}
    for key in body["attributes"]:
        values = [g.packed(p["attributes"][key]) for p in pieces]
        info = doc["accessors"][body["attributes"][key]]
        if any(v.dtype != values[0].dtype for v in values):
            raise ValueError("Los tipos de atributo no coinciden.")
        arrays[key] = g.accessor(np.concatenate(values), info["type"], info["componentType"],
                                 bounds=key == "POSITION")
    offsets = np.cumsum([0] + [doc["accessors"][p["attributes"]["POSITION"]]["count"] for p in pieces])
    faces = [g.packed(p["indices"]).astype(np.int64) + offset for p, offset in zip(pieces, offsets)]
    body["attributes"] = arrays
    body["indices"] = g.accessor(np.concatenate(faces).ravel(), "SCALAR", 5125)
    for i in ids:
        nodes[i].pop("skin")
        nodes[i].pop("mesh")
    nodes[owner].update(mesh=0, skin=0)
    doc["meshes"] = [{"name": "cuerpo-base", "primitives": [body],
                      "extras": {"aethryxSources": [nodes[i]["name"] for i in ids]}}]
