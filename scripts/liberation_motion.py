"""Measure index cross-talk and attach a four-bone research hair chain."""
import argparse
from hashlib import sha256
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree
import trimesh

from aethryx_liberation import save, skeleton
from aethryx_rig import _GlbBuffers, pose_matrices, deform_pose, hair_chain_weights
from scripts.liberation_budget import read, audit

HAIR = "cabello-largo-617"


def measure(g, key, angles, hand=False):
    parts = list(read(g))
    names, _, bind = rig = skeleton(g)
    pose = pose_matrices(rig, {key: angles})
    report = {}
    posed = []
    for idx, (a, f) in enumerate(parts):
        v, j, w = (a[k] for k in ("POSITION", "JOINTS_0", "WEIGHTS_0"))
        moved = deform_pose(v, j, w, pose)
        # Preserve exact rest positions outside affected subtrees at split seams.
        delta = np.linalg.norm(moved-v, axis=1)
        moved[delta < 1e-7] = v[delta < 1e-7]
        posed.append(({"POSITION": moved}, f))
        report[g.document["meshes"][idx]["name"]] = int((delta > .001).sum())
        if idx == 0:
            sleeve = (v[:, 0] > .31) & (v[:, 1] > .08) & (v[:, 1] < .18)
            report["left_sleeve_mean"] = float(delta[sleeve].mean())
            report["below_waist_peak"] = float(delta[v[:, 1] < .035].max())
            report["body_peak"] = float(delta.max())
            report["body_p95"] = float(np.quantile(delta, .95))
        if idx != 0 or not hand:
            continue
        fingers = [i for i, name in enumerate(names) if name.startswith("Left")
                   and name.endswith(("Proximal", "Intermediate", "Distal"))]
        distance, near = cKDTree(bind[fingers]).query(v)
        labels = np.asarray([names[i] for i in fingers])[near]
        for digit in ("Thumb", "Index", "Middle", "Ring", "Little"):
            zone = np.char.startswith(labels, "Left"+digit) & (distance < .025)
            report[digit] = dict(samples=int(zone.sum()), moved=int((zone & (delta > .001)).sum()),
                                 peak=float(delta[zone].max(initial=0)))
        report["joint_to_nearest_vertex"] = float(cKDTree(v).query(bind[names.index(key)])[0])
        a0, b0 = trimesh.geometry.faces_to_edges(f).T
        edge = np.linalg.norm(v[a0]-v[b0], axis=1)
        report["compressed_corners"] = int((np.linalg.norm(moved[a0]-moved[b0], axis=1) < .1*edge).sum())
    report["intersections"] = audit(posed)["intersections"]
    return report


def motion(source, destination):
    raw = Path(source).read_bytes()
    signature = sha256(raw).hexdigest()
    if signature != "223af888fff135c8a71af4c182dfe981c903c549bc078f255067652a8d613f3b":
        raise ValueError("Se requiere el candidato facial 617 verificado")
    g = _GlbBuffers(raw)
    doc = g.document
    names, _, bind = skeleton(g)
    skin = doc["skins"][0]
    mesh = doc["meshes"][1]
    node = next(n for n in doc["nodes"] if n.get("mesh") == 1)
    mesh["name"] = node["name"] = HAIR
    attrs = mesh["primitives"][0]["attributes"]
    v = g.packed(attrs["POSITION"])
    t = (v[:, 1]-v[:, 1].min())/np.ptp(v[:, 1])
    joints, weights = hair_chain_weights(t, len(names))
    # Keep the original head anchor near every cut. Weld UV duplicates only for distance.
    positions, inv = np.unique(v, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    faces = inv[g.packed(mesh["primitives"][0]["indices"]).reshape(-1, 3)]
    edges = np.sort(trimesh.geometry.faces_to_edges(faces), axis=1)
    edges, counts = np.unique(edges, axis=0, return_counts=True)
    boundary = np.unique(edges[counts == 1])
    clearance = cKDTree(positions[boundary]).query(v)[0]
    blend = np.minimum(1, clearance/.10)**2
    weights *= blend[:, None]
    joints[:, 2] = names.index("Head")
    weights[:, 2] = 1-blend
    if not np.allclose(weights.sum(1), 1):
        raise ValueError("Pesos capilares sin normalizar")
    attrs["JOINTS_0"] = g.accessor(joints, "VEC4", 5123)
    attrs["WEIGHTS_0"] = g.accessor(weights, "VEC4")
    matrices = list(g.packed(skin["inverseBindMatrices"]))
    parent = skin["joints"][names.index("Head")]
    last = bind[names.index("Head")]
    for i, level in enumerate((1., .7, .35, 0.)):
        point = np.array([0., v[:, 1].min()+level*np.ptp(v[:, 1]), -.135])
        doc["nodes"][parent].setdefault("children", []).append(len(doc["nodes"]))
        parent = len(doc["nodes"])
        skin["joints"].append(parent)
        doc["nodes"].append(dict(name=f"{HAIR}-junta-{i}", translation=(point-last).tolist()))
        inverse = np.eye(4)
        inverse[3, :3] = -point
        matrices.append(inverse.ravel())
        last = point
    skin["inverseBindMatrices"] = g.accessor(matrices, "MAT4")
    g = _GlbBuffers(g.encode())
    report = dict(source_sha256=signature, delivery_approved=False,
                  index=measure(g, "LeftIndexProximal", (20, 0, 0), True),
                  hair=measure(g, HAIR+"-junta-1", (8, 0, 0)),
                  arm=measure(g, "LeftUpperArm", (0, 0, 30)))
    return save(g, destination, report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("destination")
    motion(**vars(parser.parse_args()))
