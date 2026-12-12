"""Reduce a modular research rig by retaining original UV and skin samples."""
import argparse
from hashlib import sha256
from pathlib import Path

import numpy as np
import trimesh
from scipy.sparse import csr_matrix

from aethryx_liberation import add_part, save, skeleton
from aethryx_rig import _GlbBuffers


def read(g):
    for mesh in g.document["meshes"]:
        prim = mesh["primitives"][0]
        yield ({k: g.packed(i) for k, i in prim["attributes"].items()},
               g.packed(prim["indices"]).reshape(-1, 3).astype(int))


def audit(parts):
    import pymeshlab
    v, f = trimesh.util.append_faces([a["POSITION"] for a, _ in parts], [b for _, b in parts])
    v, remap = np.unique(v, axis=0, return_inverse=True)
    f = remap.reshape(-1)[f]
    m = pymeshlab.MeshSet()
    m.add_mesh(pymeshlab.Mesh(v, f))
    m.compute_selection_by_self_intersections_per_face()
    mesh = trimesh.Trimesh(v, f, process=False)
    return dict(intersections=int(m.current_mesh().selected_face_number()),
                watertight=bool(mesh.is_volume), faces=len(f), euler=int(mesh.euler_number))


def simplify_batch(attrs, f, pivots, limit, *, refine=False, reverse=False):
    v = attrs["POSITION"]
    mesh = trimesh.Trimesh(v, f, process=False)
    edges = mesh.edges_unique
    lock = (v[:, 1] > .32) | (abs(v[:, 0]) > .32)
    if refine:
        lock = (v[:, 1] > .327) & (v[:, 2] > .055) & (abs(v[:, 0]) < .105)
        # Preserve both cuffs across intermediate arm rotations.
        lock |= abs(v[:, 0]) > .32
    for point in pivots:
        lock |= np.linalg.norm(v-point, axis=1) < (.012 if refine else .023)
    lock[edges[np.bincount(mesh.edges_unique_inverse) != 2]] = True
    # Protect creases and silhouette edges for front and profile.
    normals = mesh.face_normals[mesh.face_adjacency]
    contour = ((normals[:, 0]*normals[:, 1])[:, [0, 2]] < 0).any(1)
    if refine:
        contour &= mesh.face_adjacency_angles > .45
    lock[mesh.face_adjacency_edges[contour | (mesh.face_adjacency_angles > .7)]] = True
    a, b = edges.T
    graph = csr_matrix((np.ones(len(a)), (a, b)), shape=(len(v),)*2)
    graph = graph + graph.T
    common = np.asarray((graph @ graph)[a, b]).ravel()
    # Only the disappearing endpoint must be unlocked.
    candidates = np.flatnonzero((~lock[a] | ~lock[b]) & (common == 2))
    lengths = mesh.edges_unique_length[candidates]
    busy = np.zeros(len(v), bool)
    mapping = np.arange(len(v))
    for k in candidates[np.argsort(lengths)]:
        i, j = edges[k]
        if busy[i] or busy[j]:
            continue
        if lock[i] or (reverse and not lock[j]):
            i, j = j, i
        mapping[i] = j
        busy[graph.indices[graph.indptr[i]:graph.indptr[i+1]]] = True
        busy[i] = True
        busy[j] = True
    # Reject flips in either geometry or texture coordinates.
    proposed = mapping[f]
    alive = (proposed != np.roll(proposed, 1, axis=1)).all(1)
    bad = np.zeros(len(f), bool)
    for points in (v, np.column_stack((attrs["TEXCOORD_0"], np.zeros(len(v))))):
        def cross(t):
            x, y, z = points[t].transpose(1, 0, 2)
            return np.cross(y-x, z-x)
        old, new = cross(f), cross(proposed)
        dot = (old*new).sum(1)
        bad |= (dot <= .12*(old*old).sum(1)) | (dot < .8*np.linalg.norm(old, axis=1)*np.linalg.norm(new, axis=1))
    rejected = f[bad & alive]
    mapping[rejected] = rejected
    moved = np.flatnonzero(mapping != np.arange(len(v)))
    mapping[moved[limit:]] = moved[limit:]
    result = mapping[f]
    return result[(result != np.roll(result, 1, axis=1)).all(1)]


def reduce_rig(source, destination, target=100000):
    raw = Path(source).read_bytes()
    g = _GlbBuffers(raw)
    if sha256(raw).hexdigest() != "e0dbde7bb0772a22c82d5de41f462a9396b9321c7bb01106f4694ffdba9ea1ce":
        raise ValueError("Se requiere la separación 617 verificada.")
    parts = list(read(g))
    before = audit(parts)
    remaining = (before["faces"] - target)//2
    for _ in range(20):
        start = remaining
        for i, (attrs, f) in enumerate(parts):
            if remaining <= 0:
                break
            new = simplify_batch(attrs, f, skeleton(g)[2], remaining)
            remaining -= (len(f)-len(new))//2
            parts[i] = attrs, new
        if remaining <= 0 or start-remaining < 30:
            break
    for i, (attrs, f) in enumerate(parts):
        used, inv = np.unique(f, return_inverse=True)
        name = g.document["meshes"][i]["name"]
        # Replace the primitive, preserving the node and skin.
        add_part(g, i, name, {k: v[used] for k, v in attrs.items()}, inv.reshape(-1, 3))
    after = audit(list(read(_GlbBuffers(g.encode()))))
    print(before, after, flush=True)
    if after["intersections"] or not after["watertight"] or before["euler"] != after["euler"]:
        raise ValueError("Rechazada por topología")
    return save(g, destination, dict(source_sha256=sha256(raw).hexdigest(), before=before, after=after,
                                     delivery_approved=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("destination")
    parser.add_argument("--target", type=int, default=100000)
    reduce_rig(**vars(parser.parse_args()))
