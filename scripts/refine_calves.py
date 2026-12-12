"""Separate the thin calf bridge on the verified Stability GLB."""
from hashlib import sha256
from pathlib import Path

import numpy as np
import trimesh

from aethryx_liberation import save, skeleton
from aethryx_rig import _GlbBuffers, deform_pose, pose_matrices
from scripts.liberation_budget import read, audit
from scripts.stability import evaluate, ramp, write_weights
from scripts.stability_seams import gaps

STABLE = "11fa669fc18aca6ba838b57883cd6168aa69ca29e3828551826b39d608ee1436"


def separate(g):
    parts = list(read(g))
    a, f = parts[0]
    v = a["POSITION"]
    x, y, z = v[f].transpose(2, 0, 1)
    cut = np.flatnonzero((y.max(1) < -.2) & (x.min(1) < 0) & (x.max(1) > 0))
    if len(cut) != 27:
        raise ValueError("Puente inesperado")
    # Each crossing triangle has one oriented boundary edge on its own side.
    # Fan each ring to a common geometric point, with separate UV corners
    # sampling only the corresponding removed triangle in the original atlas.
    tri = f[cut]
    same = np.sign(x[cut]) == np.sign(np.roll(x[cut], -1, axis=1))
    rows = np.arange(len(cut))
    i = same.argmax(1)
    start, end, tip = (tri[rows, (i+k)%3] for k in range(3))
    side = np.sign(v[start, 0])
    centers = np.column_stack((side*.00002, np.full(len(cut), -.293), np.full(len(cut), .008)))
    uv = a["TEXCOORD_0"]
    samples = .36*(uv[start]+uv[end]) + .28*uv[tip]
    f[cut] = np.c_[start, end, len(v)+rows]
    a["POSITION"] = np.vstack((v, centers)).astype(np.float32)
    a["TEXCOORD_0"] = np.vstack((uv, samples))
    for k in ("JOINTS_0", "WEIGHTS_0"):
        a[k] = np.vstack((a[k], a[k][start]))
    prim = g.document["meshes"][0]["primitives"][0]
    for shape in prim["targets"]:
        delta = g.packed(shape["POSITION"])
        if delta[tri].any():
            raise ValueError("Expresión en el corte")
        shape["POSITION"] = g.accessor(np.vstack((delta, delta[start])), "VEC3", bounds=True)
    # Open a small clearance with a compact displacement away from the midline.
    p = a["POSITION"]
    radius = np.linalg.norm((p-[0, -.293, .008])/[.025, .019, .034], axis=1)
    p[:, 0] += np.sign(p[:, 0])*.002*ramp(1-radius)
    prim["indices"] = g.accessor(f.ravel(), "SCALAR", 5125)
    prim["attributes"]["POSITION"] = g.accessor(p, "VEC3", bounds=True)
    prim["attributes"]["TEXCOORD_0"] = g.accessor(a["TEXCOORD_0"], "VEC2")
    names = skeleton(g)[0]
    for region in (0, 3):
        a = parts[region][0]
        x, y, _ = a["POSITION"].T
        j, w = a["JOINTS_0"], a["WEIGHTS_0"]
        for sign, label in ((-1, "Right"), (1, "Left")):
            mask = (sign*x > 0) & (abs(x) < .016) & (y < -.24) & (y > -.37)
            knee = ramp((-.15-y[mask])/.124)
            j[mask] = [names.index(label+"UpperLeg"), names.index(label+"LowerLeg"), 0, 0]
            w[mask] = np.c_[1-knee, knee, knee*0, knee*0]
        write_weights(g, region, j, w)


def strain(g, angle):
    a, f = next(read(g))
    v = a["POSITION"]
    i, j = trimesh.Trimesh(v, f, process=False).edges_unique.T
    keep = (v[i, 1] < -.14) & (v[i, 0] < .015) & (v[i, 1] > -.31)
    i, j = i[keep], j[keep]
    pose = pose_matrices(skeleton(g), {"RightLowerLeg": (angle, 0, 0)})
    moved = deform_pose(v, a["JOINTS_0"], a["WEIGHTS_0"], pose)
    ratio = np.linalg.norm(moved[i]-moved[j], axis=1)/np.linalg.norm(v[i]-v[j], axis=1)
    return dict(peak=float(ratio.max()), p95=float(np.quantile(abs(ratio-1), .95)),
                compressed=int((ratio < .1).sum()))


def refine(source, destination):
    raw = Path(source).read_bytes()
    if sha256(raw).hexdigest() != STABLE:
        raise ValueError("Se requiere stable.glb verificado")
    g = _GlbBuffers(raw)
    report = dict(source_sha256=STABLE, delivery_approved=False,
                  before={angle: strain(g, angle) for angle in (25, 60)})
    separate(g)
    g = _GlbBuffers(g.encode())
    report["after"] = {angle: strain(g, angle) for angle in (25, 60)}
    for angle, result in report["after"].items():
        if result["compressed"] or any(result[k] >= report["before"][angle][k] for k in ("peak", "p95")):
            raise ValueError("Sin mejora de estiramiento")
    parts = list(read(g))
    shell = report["shell"] = audit(parts[:4])
    if not shell["watertight"] or shell["euler"] != -26 or sum(len(f) for _, f in parts) != 70000:
        raise ValueError("Cierre de pantorrillas inválido")
    simultaneous = {"LeftUpperArm": (0, 0, 30), "RightUpperArm": (0, 0, -30),
                    "RightLowerLeg": (25, 0, 0), "Head": (0, 10, 0),
                    "cabello-largo-617-junta-1": (8, 0, 0)}
    poses = {"rest": {}, "combined": simultaneous,
             "trunk": {"Hips": (2, 5, 0), "Chest": (0, 0, 5), "Head": (0, -10, 0),
                       "RightLowerLeg": (60, 0, 0)}}
    for key in ("Head", "cabello-largo-617-junta-1"):
        poses[key] = {key: simultaneous[key]}
    for side, sign in (("Left", 1), ("Right", -1)):
        for angle in (10, 20, 25, 30, 35, 45):
            poses[f"{side}Arm{angle}"] = {side+"UpperArm": (0, 0, sign*angle)}
        for angle in (15, 25, 45, 60):
            poses[f"{side}Knee{angle}"] = {side+"LowerLeg": (angle, 0, 0)}
    # The historical trunk check covered gaps only. Compare inherited collisions too.
    report["trunk_before"] = evaluate(_GlbBuffers(raw), poses["trunk"])
    for name, pose in poses.items():
        stats = report.setdefault("poses", {})[name] = evaluate(g, pose)
        stats["gap"] = max(gaps(g, pose).values())
        baseline = report["trunk_before"]["intersections"] if name == "trunk" else 0
        if stats["gap"] > 1e-7 or stats["intersections"] > baseline:
            raise ValueError(f"{name}: {stats}")
    return save(g, destination, report)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("destination")
    refine(**vars(parser.parse_args()))
