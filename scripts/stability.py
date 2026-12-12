"""Pose corrections calibrated on the verified 617 research rig."""
import argparse
from hashlib import sha256
from pathlib import Path

import numpy as np

from aethryx_liberation import save, skeleton
from aethryx_rig import _GlbBuffers, deform_pose, pose_matrices
from scripts.liberation_budget import read, audit

FITTED = "7c0dfd88a8496ede219a329453ff2b5fd55cf6d8a95eee693d8bc33ffeadaece"


def ramp(t):
    t = np.clip(t, 0., 1.)
    return t*t*(3-2*t)


def write_weights(g, index, joints, weights):
    if not np.allclose(weights.sum(1), 1) or (weights < 0).any():
        raise ValueError("Pesos inválidos")
    attrs = g.document["meshes"][index]["primitives"][0]["attributes"]
    attrs["JOINTS_0"] = g.accessor(joints, "VEC4", 5123)
    attrs["WEIGHTS_0"] = g.accessor(weights, "VEC4")


def legs(g):
    names, parents, bind = skeleton(g)
    skin = g.document["skins"][0]
    inverse = g.packed(skin["inverseBindMatrices"])
    parts = list(read(g))
    for sign, side in ((-1, "Right"), (1, "Left")):
        chain = [names.index(side+suffix) for suffix in ("UpperLeg", "LowerLeg", "Foot", "Toes")]
        # Median plane of each leg section, excluding lateral ornaments.
        for bone, region, level in zip(chain[1:], (0, 3, 3), (-.212, -.434, -.47)):
            v = parts[region][0]["POSITION"]
            x, y, z = v.T
            section = v[(abs(y-level) < .009) & (sign*x > .005) & (abs(x) < .11) &
                        (abs(z) < (.08 if region == 0 else .17))]
            center = (section.min(0)+section.max(0))*.5
            center[1] = level
            if region == 3:
                center[2] = .022 if bone == chain[2] else .115
            bind[bone] = center
            inverse[bone, 12:15] = -center
            node = g.document["nodes"][skin["joints"][bone]]
            node["translation"] = (center-bind[parents[bone]]).tolist()
        for region in (0, 3):
            attrs = parts[region][0]
            j, w = attrs["JOINTS_0"], attrs["WEIGHTS_0"]
            # Clear cross-talk on both sides before writing the new distal chain.
            j[np.isin(j, chain[1:])] = chain[0]
    skin["inverseBindMatrices"] = g.accessor(inverse, "MAT4")
    for region in (0, 3):
        attrs = parts[region][0]
        x, y, z = attrs["POSITION"].T
        j, w = attrs["JOINTS_0"], attrs["WEIGHTS_0"]
        for sign, side in ((-1, "Right"), (1, "Left")):
            zone = (sign*x > 0) & (abs(x) < .11) & (y < -.136) & (abs(z) < .17)
            knee = ramp((-.15-y[zone])/.124)
            ankle = ramp((-.39-y[zone])/.08)
            toe = ankle*ramp((z[zone]-.085)/.06)
            j[zone] = [names.index(side+s) for s in ("UpperLeg", "LowerLeg", "Foot", "Toes")]
            w[zone] = np.c_[1-knee, knee-ankle, ankle-toe, toe]
        # The neural mesh joins the inner calves on a thin strip near y=-.29.
        # Blend both chains only there, identically on both sides of the boot cut.
        cross = (abs(x) < .016) & (y < -.24) & (y > -.37)
        mix = ramp((x[cross]+.016)/.032)
        fade = ramp((-.24-y[cross])/.035)*ramp((y[cross]+.37)/.04)
        mix = mix*fade+(x[cross] > 0)*(1-fade)
        knee = ramp((-.15-y[cross])/.124)
        j[cross] = [names.index(side+part) for side in ("Right", "Left")
                    for part in ("UpperLeg", "LowerLeg")]
        w[cross] = np.c_[(1-mix)*(1-knee), (1-mix)*knee, mix*(1-knee), mix*knee]
        write_weights(g, region, j, w)


def evaluate(g, rotations):
    matrices = pose_matrices(skeleton(g), rotations)
    posed = []
    stats = {}
    for i, (a, f) in enumerate(read(g)):
        v = a["POSITION"]
        q = deform_pose(v, a["JOINTS_0"], a["WEIGHTS_0"], matrices)
        delta = np.linalg.norm(q-v, axis=1)
        q[delta < 1e-7] = v[delta < 1e-7]
        x, y, _ = v.T
        if i == 3:
            for side, sign in (("right", -1), ("left", 1)):
                stats[side+"_boot"] = float(delta[sign*x > 0].mean())
        if i == 0:
            for side, sign in (("right", -1), ("left", 1)):
                stats[side+"_sleeve"] = float(delta[(sign*x > .31) & (y > .08) & (y < .18)].mean())
            stats["shin"] = float(delta[(x < 0) & (y < -.275)].mean())
        posed.append(({"POSITION": q}, f))
    stats.update(audit(posed))
    return stats


def stabilize(source, destination):
    raw = Path(source).read_bytes()
    if sha256(raw).hexdigest() != FITTED:
        raise ValueError("Se requiere fitted.glb verificado.")
    g = _GlbBuffers(raw)
    pose = {"RightLowerLeg": (25, 0, 0)}
    report = dict(source_sha256=FITTED, delivery_approved=False, before=evaluate(g, pose))
    legs(g)
    g = _GlbBuffers(g.encode())
    for angle in (0, 15, 25, 45, 60):
        report[str(angle)] = evaluate(g, {"RightLowerLeg": (angle, 0, 0)})
    return save(g, destination, report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("destination")
    stabilize(**vars(parser.parse_args()))
