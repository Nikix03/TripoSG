"""Experimental segmentation calibrated to the reviewed CharacterGen 617 rig."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
import trimesh

from aethryx_rig import _GlbBuffers, deform_pose, pose_matrices

SOURCE = "c57abd25bf734b616209389d310ac93f688ad447cda0de93bef6d93a3371a61c"
PARTS = ("cuerpo-base", "cabello-candidato", "falda-candidata", "botas-candidatas")


def skeleton(g):
    nodes = g.document["nodes"]
    skin = g.document["skins"][0]
    ids = skin["joints"]
    parents = {child: i for i, node in enumerate(ids) for child in nodes[node].get("children", [])}
    bind = -g.packed(skin["inverseBindMatrices"])[:, 12:15]
    return [nodes[i]["name"] for i in ids], [parents.get(i, -1) for i in ids], bind


def region_labels(p, faces, rgb):
    # Coordinates in avatar heights, feet at zero and front at +Z.
    centers = p[faces].mean(1)
    x, y, z = centers.T
    r = abs(x)
    red, green, blue = rgb.astype(float).T
    light = (red > 117) | ((blue > 108) & (green > 94))
    rear = (z < -.087) & (y > .48) & (y < .88)
    locks = (r > .156) & (z < -.025) & (y > .386) & (y < .875)
    # A front/back and side orthographic depth test discounts buried samples.
    votes = np.zeros(len(x), int)
    mesh = trimesh.Trimesh(p, faces, process=False)
    for axis, sign in ((2, 1), (2, -1), (0, 1), (0, -1)):
        u = centers[:, 2-axis]
        cell = np.floor((u + .6)*160).astype(int) + 256*np.floor(y*160).astype(int)
        depth = centers[:, axis]*sign
        buffer = np.full(cell.max()+1, -np.inf)
        np.maximum.at(buffer, cell, depth)
        votes += (depth >= buffer[cell]-.012) & (mesh.face_normals[:, axis]*sign > .1)
    hair = (rear | locks) & (light | (z < -.16)) & (votes > 0)
    skirt = (y > .485) & (y < .637) & (r < .19) & (z > -.105) & ~light
    labels = np.select([hair, skirt, y < .19], [1, 2, 3], 0)
    # Weld only for adjacency. Smooth ambiguous texels across similar normals.
    _, welded = np.unique(p, axis=0, return_inverse=True)
    adj = trimesh.graph.face_adjacency(faces=welded.reshape(-1)[faces])
    a, b = adj.T
    weight = np.clip((mesh.face_normals[a]*mesh.face_normals[b]).sum(1), .1, 1.)
    graph = csr_matrix((weight, (a, b)), shape=(len(labels),)*2)
    graph = graph + graph.T
    for _ in range(5):
        labels = ((graph @ np.eye(4)[labels]) + .6*np.eye(4)[labels]).argmax(1)
    for k in (1, 2, 3):
        idx = np.flatnonzero(labels == k)
        _, groups = connected_components(graph[idx][:, idx])
        labels[idx[np.bincount(groups)[groups] < 180]] = 0
    return labels, welded.reshape(-1)[faces]


def anchor(joints, weights, bone):
    joints[:] = bone
    weights[:] = 0
    weights[:, 0] = 1


def add_part(g, i, name, arrays, faces):
    doc = g.document
    attrs = {key: g.accessor(value, "VEC"+str(value.shape[1]),
                             5123 if key == "JOINTS_0" else 5126, bounds=key == "POSITION")
             for key, value in arrays.items()}
    primitive = dict(attributes=attrs, indices=g.accessor(faces.ravel(), "SCALAR", 5125), material=0, mode=4)
    mesh = dict(name=name, primitives=[primitive])
    if i == len(doc["meshes"]):
        doc["nodes"][0]["children"].append(len(doc["nodes"]))
        doc["nodes"].append(dict(name=name, mesh=i, skin=0))
        doc["meshes"].append(mesh)
    else:
        doc["meshes"][i] = mesh
    return primitive


def split(source, destination):
    raw = Path(source).read_bytes()
    if sha256(raw).hexdigest() != SOURCE:
        raise ValueError("Se requiere el rig verificado de la semilla 617.")
    g = _GlbBuffers(raw)
    doc = g.document
    prim = doc["meshes"][0]["primitives"][0]
    arrays = {k: g.packed(i) for k, i in prim["attributes"].items()}
    v = arrays["POSITION"]
    h = np.ptp(v[:, 1])
    p = (v - [0, v[:, 1].min(), 0])/h
    faces = g.packed(prim["indices"]).reshape(-1, 3)
    view = doc["bufferViews"][doc["images"][0]["bufferView"]]
    start = view["byteOffset"]
    atlas = np.asarray(Image.open(BytesIO(g.binary[start:start+view["byteLength"]])).convert("RGB"))
    uv = arrays["TEXCOORD_0"][faces].mean(1)
    texels = (np.clip(uv[:, ::-1], 0, .999999)*atlas.shape[:2]).astype(int)
    labels, welded = region_labels(p, faces, atlas[tuple(texels.T)])
    rig = skeleton(g)
    poses = {key: pose_matrices(rig, {key: angles}) for key, angles in
             (("LeftUpperArm", (0, 0, 30)), ("RightLowerLeg", (25, 0, 0)), ("LeftIndexProximal", (20, 0, 0)))}
    report = dict(source_sha256=SOURCE, delivery_approved=False, parts={})
    for i, name in enumerate(PARTS):
        mask = labels == i
        indices = faces[mask].ravel()
        # Index identical corners within UV charts only.
        unique, inv = np.unique(np.column_stack([a[indices] for a in arrays.values()]),
                                axis=0, return_index=False, return_inverse=True)
        del unique
        _, first = np.unique(inv, return_index=True)
        part = {k: a[indices[first]] for k, a in arrays.items()}
        pos, j, w = (part[k] for k in ("POSITION", "JOINTS_0", "WEIGHTS_0"))
        local = inv.reshape(-1, 3)
        edges = np.sort(trimesh.geometry.faces_to_edges(welded[mask]), axis=1)
        cuts = np.count_nonzero(np.unique(edges, axis=0, return_counts=True)[1] == 1)
        metrics = report["parts"][name] = dict(triangles=len(local), boundary_edges=int(cuts))
        for stage in ("before", "after"):
            if stage == "after" and i in (1, 2):
                anchor(j, w, rig[0].index("Head" if i == 1 else "Hips"))
            metrics[stage] = {}
            for key, matrices in poses.items():
                moved = deform_pose(pos, j, w, matrices)
                delta = np.linalg.norm(moved-pos, axis=1)/h
                metrics[stage][key] = dict(peak=float(delta.max()), moved=int((delta > .001).sum()))
        if not np.allclose(w.sum(1), 1) or np.any(w < 0):
            raise ValueError("Pesos inválidos")
        add_part(g, i, name, part, local)
    return save(g, destination, report)


def save(g, destination, report):
    path = Path(destination)
    if path.suffix.lower() != ".glb" or path.with_suffix(".json").exists():
        raise ValueError("Elige un GLB nuevo.")
    data = g.encode()
    report["output_sha256"] = sha256(data).hexdigest()
    with path.open("xb") as stream:
        stream.write(data)
    with path.with_suffix(".json").open("x", encoding="utf8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
    return report


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("destination")
    split(**vars(parser.parse_args()))
