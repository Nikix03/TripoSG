"""Keep split vertices coincident under skinning without merging editable nodes."""
import numpy as np
from scipy.spatial import cKDTree
from hashlib import sha256
from pathlib import Path
from aethryx_rig import _GlbBuffers, deform_pose, pose_matrices
from aethryx_liberation import save
from scripts.stability import evaluate

from scripts.stability import read, write_weights, skeleton, ramp


def seams(g, width=.05):
    parts = list(read(g))
    a, _ = parts[0]
    v, first, inverse = np.unique(a["POSITION"], axis=0, return_index=True, return_inverse=True)
    inv = inverse.ravel()
    names = skeleton(g)[0]
    weight = np.zeros((len(v), len(names)))
    for k in range(4):
        weight[np.arange(len(v)), a["JOINTS_0"][first, k]] += a["WEIGHTS_0"][first, k]
    seeds = []
    for part in (1, 2):
        d = cKDTree(parts[part][0]["POSITION"]).query(v)[0]
        seeds.append(cKDTree(v[d == 0]).query(v)[0])
    dist = np.min(seeds, axis=0)
    blend = ramp(1-dist/width)
    weight *= 1-blend[:, None]
    weight[np.arange(len(v)), np.where(seeds[0] < seeds[1], names.index("Head"), names.index("Hips"))] += blend
    arm = np.array([("Arm" in name or "Shoulder" in name or "Hand" in name) for name in names])
    removed = weight[:, arm]*ramp((.15-abs(v[:, 0]))/.065)[:, None]
    weight[:, arm] -= removed
    weight[:, names.index("Chest")] += removed.sum(1)
    # Lower hair roots follow the chest instead of pulling the sleeves during head turns.
    head, chest = names.index("Head"), names.index("Chest")
    def head_fraction(points):
        return ramp((points[:, 1]-.20)/.16)
    transfer = weight[:, head]*(1-head_fraction(v))
    weight[:, head] -= transfer
    weight[:, chest] += transfer
    hair = parts[1][0]
    j, w = hair["JOINTS_0"], hair["WEIGHTS_0"]
    w[:, 3] = w[:, 2]*(1-head_fraction(hair["POSITION"]))
    w[:, 2] -= w[:, 3]
    j[:, 3] = chest

    joints = np.argsort(-weight, axis=1)[:, :4]
    result = np.take_along_axis(weight, joints, axis=1)
    result /= result.sum(1, keepdims=True)
    write_weights(g, 0, joints[inv], result[inv])
    # Identical influence order prevents rounding cracks at split boundaries.
    for idx in (1, 2, 3):
        a = parts[idx][0]
        d, link = cKDTree(v).query(a["POSITION"])
        cut = d == 0
        j, w = a["JOINTS_0"], a["WEIGHTS_0"]
        j[cut] = joints[link[cut]]
        w[cut] = result[link[cut]]
        write_weights(g, idx, j, w)


def gaps(g, rotations):
    parts = list(read(g))
    matrices = pose_matrices(skeleton(g), rotations)
    def pose(a):
        return deform_pose(a["POSITION"], a["JOINTS_0"], a["WEIGHTS_0"], matrices)
    body = parts[0][0]
    tree = cKDTree(body["POSITION"])
    moved = pose(body)
    report = {}
    for idx in (1, 2, 3):
        a = parts[idx][0]
        d, link = tree.query(a["POSITION"])
        cut = d == 0
        separation = np.linalg.norm(pose(a)[cut]-moved[link[cut]], axis=1)
        report[g.document["meshes"][idx]["name"]] = float(separation.max())
    return report


def review(source, destination):
    raw = Path(source).read_bytes()
    digest = sha256(raw).hexdigest()
    if digest != "90ecc65cdbac020bfde82c56068e116221cf4803c17392e52b022a69f27f2d9c":
        raise ValueError("Se requiere la copia de rodilla verificada.")
    g = _GlbBuffers(raw)
    poses = {"LeftUpperArm": (0, 0, 30), "RightUpperArm": (0, 0, -30),
             "RightLowerLeg": (25, 0, 0), "Head": (0, 10, 0),
             "cabello-largo-617-junta-1": (8, 0, 0)}
    report = dict(source_sha256=digest, delivery_approved=False, gaps_before=gaps(g, poses))
    for key in ("LeftUpperArm", "RightUpperArm"):
        report[key+"_before"] = evaluate(g, {key: poses[key]})
    seams(g)
    g = _GlbBuffers(g.encode())
    report["gaps_after"] = gaps(g, poses)
    for key, angle in poses.items():
        report[key] = evaluate(g, {key: angle})
    report["combined"] = evaluate(g, poses)
    return save(g, destination, report)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("destination")
    review(**vars(parser.parse_args()))
