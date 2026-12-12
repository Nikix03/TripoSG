"""Regional skin correction for the verified Refinement rig."""
from hashlib import sha256
from pathlib import Path

import numpy as np
from aethryx_rig import _GlbBuffers
from aethryx_liberation import save, skeleton
from scripts.stability import read, evaluate, ramp, write_weights
from scripts.stability_seams import gaps

SOURCE = "d27aee41c3cf90df424c278b7bd7394ab40daec862e77fbbcfb7d44ee66d83a6"
TRUNK = {"Hips": (2, 5, 0), "Chest": (0, 0, 5), "Head": (0, -10, 0),
         "RightLowerLeg": (60, 0, 0)}


def transfer(g):
    names = skeleton(g)[0]
    for idx, (a, _) in enumerate(read(g)):
        if idx > 2:
            break
        x, y, z = a["POSITION"].T
        j, w = a["JOINTS_0"], a["WEIGHTS_0"]
        pool = np.zeros((len(j), len(names)))
        rows = np.arange(len(j))
        for k in range(4):
            pool[rows, j[:, k]] += w[:, k]
        # Limit head rotation on lateral shoulder folds, preserving the face.
        lateral = ramp((abs(x)-.085)/.075)*ramp((y-.18)/.085)
        for bone in (3, 4):
            moved = pool[:, bone]*lateral
            pool[:, bone] -= moved
            pool[:, 2] += moved
        # Remove chest pull on the rear hanging panel below the hip.
        depth = .008 + .062*ramp((abs(x)-.20)/.08)
        rear = ramp((depth-z)/.075)*ramp((.42-abs(x))/.10)*ramp((.25-y)/.09)
        rear *= ramp((y+.18)/.05)
        target = ramp((y+.09)/.19)
        donors = [0, 1, 2, 9, 33]
        moved = pool[:, donors]*rear[:, None]
        pool[:, donors] -= moved
        pool[:, 0] += moved.sum(1)*(1-target)
        pool[:, 2] += moved.sum(1)*target
        front = ramp((z-.02)/.08)*ramp((y-.05)/.105)
        support = front*ramp((.22-abs(x))/.09)
        for bone in (0, 1, 9, 33):
            moved = pool[:, bone]*support
            pool[:, bone] -= moved
            pool[:, 2] += moved
        ix = np.argsort(-pool, axis=1)[:, :4]
        values = np.take_along_axis(pool, ix, axis=1)
        values /= values.sum(1, keepdims=True)
        write_weights(g, idx, ix, values)


def poses():
    yield "rest", {}
    yield "trunk", TRUNK
    combined = {"LeftUpperArm": (0, 0, 30), "RightUpperArm": (0, 0, -30),
                "RightLowerLeg": (25, 0, 0), "Head": (0, 10, 0),
                "cabello-largo-617-junta-1": (8, 0, 0)}
    yield "combined", combined
    for key in ("Head", "cabello-largo-617-junta-1"):
        yield key, {key: combined[key]}
    for side, sign in (("Left", 1), ("Right", -1)):
        for angle in (10, 20, 25, 30, 35, 45):
            yield f"{side}Arm{angle}", {side+"UpperArm": (0, 0, sign*angle)}
        for angle in (15, 25, 45, 60):
            yield f"{side}Knee{angle}", {side+"LowerLeg": (angle, 0, 0)}
    for axis in range(3):
        for angle in (-10, -5, 5, 10):
            rotation = [0]*3
            rotation[axis] = angle
            yield f"Chest{axis}_{angle}", {"Chest": rotation}


def mobility(g):
    from aethryx_rig import deform_pose, pose_matrices
    a, _ = next(read(g))
    v = a["POSITION"]
    x, y, z = v.T
    out = {}
    for bone, angles, mask in (
        ("Chest", (10, 0, 0), (abs(x) < .09) & (y > .20) & (y < .28) & (z > .05)),
        ("Hips", (2, 5, 0), (abs(x) < .09) & (abs(y) < .045)),
    ):
        matrices = pose_matrices(skeleton(g), {bone: angles})
        moved = deform_pose(v, a["JOINTS_0"], a["WEIGHTS_0"], matrices)
        out[bone] = float(np.linalg.norm(moved[mask]-v[mask], axis=1).mean())
    return out


def validate(g):
    results = {}
    for label, pose in poses():
        stats = evaluate(g, pose)
        stats["gap"] = max(gaps(g, pose).values())
        if stats["intersections"] or stats["gap"] > 1e-7 or stats["faces"] != 70000:
            raise ValueError(f"{label}: {stats}")
        results[label] = stats
    return results


def correct(source, destination):
    raw = Path(source).read_bytes()
    if sha256(raw).hexdigest() != SOURCE:
        raise ValueError("Se requiere refined.glb verificado")
    g = _GlbBuffers(raw)
    report = dict(source_sha256=SOURCE, delivery_approved=False, baseline=evaluate(g, TRUNK),
                  before=mobility(g), combined_before=evaluate(g, dict(poses())["combined"]))
    transfer(g)
    g = _GlbBuffers(g.encode())
    report.update(after=mobility(g), poses=validate(g))
    return save(g, destination, report)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("destination")
    correct(**vars(parser.parse_args()))
