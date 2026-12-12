"""Feather limb weights into fixed garment and hair cuts on the residual body."""
import argparse
from hashlib import sha256
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from aethryx_liberation import save, skeleton
from aethryx_rig import _GlbBuffers
from scripts.liberation_budget import read
from scripts.liberation_motion import measure


def feather(g, width):
    parts = list(read(g))
    attrs, _ = parts[0]
    v, j, w = (attrs[k] for k in ("POSITION", "JOINTS_0", "WEIGHTS_0"))
    p = np.unique(v, axis=0)
    names = skeleton(g)[0]
    dist = []
    for i in (1, 2):
        seeds = np.flatnonzero(cKDTree(parts[i][0]["POSITION"]).query(p)[0] < 1e-7)
        dist.append(cKDTree(p[seeds]).query(v)[0])
    t = np.minimum(np.min(dist, axis=0)/width, 1)
    # The old finger fit reached a hanging skirt strip below the wrist.
    # Keep distal sleeve response, excluding the hem and head from all arm chains.
    x, y, _ = v.T
    t = np.maximum(t, np.clip((abs(x)-.24)/.09, 0, 1))
    t *= np.clip((y-.035)/.065, 0, 1)*np.clip((.37-y)/.07, 0, 1)
    t = t*t*(3-2*t)
    # Combine equal joints before reducing to four influences.
    pool = np.zeros((len(v), len(names)))
    rows = np.arange(len(v))
    arm = np.array([any(key in name for key in ("Shoulder", "Arm", "Hand", "Proximal", "Intermediate", "Distal"))
                    for name in names])
    fallback = np.where(y < .035, names.index("Hips"), names.index("Chest"))
    for k in range(4):
        retained = np.where(arm[j[:, k]], t, 1.)
        pool[rows, j[:, k]] += w[:, k]*retained
        pool[rows, fallback] += w[:, k]*(1-retained)
    selected = np.argsort(-pool, axis=1)[:, :4]
    weights = np.take_along_axis(pool, selected, axis=1)
    # Preserve total arm influence when a fifth joint would truncate a bone.
    for side in ("Left", "Right"):
        mask = arm & np.array([name.startswith(side) for name in names])
        current = np.sum(weights*mask[selected], axis=1)
        expected = pool[:, mask].sum(1)
        affected = np.flatnonzero((current > 0) & (expected > current+1e-7))
        strongest = np.argmax(weights*mask[selected], axis=1)
        weights[affected, strongest[affected]] += (expected-current)[affected]
    weights /= weights.sum(1, keepdims=True)
    output = g.document["meshes"][0]["primitives"][0]["attributes"]
    output["JOINTS_0"] = g.accessor(selected, "VEC4", 5123)
    output["WEIGHTS_0"] = g.accessor(weights, "VEC4")


def compare_poses(before, after):
    if before["output_sha256"] != after["source_sha256"]:
        raise ValueError("Las dos etapas pertenecen a candidatos diferentes.")
    counts = [after[key]["intersections"] for key in
              ("LeftUpperArm", "RightUpperArm", "LeftIndexProximal", "RightLowerLeg")]
    left, right, index, knee = counts
    text = (f"Última prueba 617. Caras autointersectadas en brazo izquierdo "
            f"{before['arm']['intersections']} → {left}, derecho {right}, índice izquierdo {index}, "
            f"rodilla derecha {knee}. Revisa los pesos y la posición del índice antes de exportar.")
    return dict(status="available", blocked=bool(any(counts)), recommendation=text,
                output_sha256=after["output_sha256"], delivery_approved=False)


def transition(source, destination, width=.14):
    raw = Path(source).read_bytes()
    digest = sha256(raw).hexdigest()
    if digest != "28caba3a54ec9846817e498b3d65f38acce302a8d067e99a0912f8faf69a95b5":
        raise ValueError("Se requiere la copia de movimiento 617.")
    g = _GlbBuffers(raw)
    feather(g, width)
    report = dict(source_sha256=digest, delivery_approved=False, width=width)
    for key, angles in (("LeftUpperArm", (0, 0, 30)), ("RightUpperArm", (0, 0, -30)),
                        ("LeftIndexProximal", (20, 0, 0)), ("RightLowerLeg", (25, 0, 0))):
        report[key] = measure(g, key, angles)
    return save(g, destination, report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("destination")
    transition(**vars(parser.parse_args()))
