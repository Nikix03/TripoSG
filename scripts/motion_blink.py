"""Head-bound eyelids using the existing atlas and a reduced interior iris grid."""
from hashlib import sha256
from pathlib import Path

import cv2
import numpy as np

from aethryx_liberation import save, skeleton
from aethryx_rig import _GlbBuffers, deform_pose, pose_matrices
from scripts.genesis_motion import read, validate
from scripts.liberation_budget import audit

MOTION = "23cf075cecdd42d7a5a55328403de699a34a9d8af2ea86560827e311da18d287"


def replace(g, mesh, attrs, faces):
    prim = mesh["primitives"][0]
    for key, values in attrs.items():
        prim["attributes"][key] = g.accessor(values, "VEC"+str(values.shape[1]),
                                             5123 if key == "JOINTS_0" else 5126,
                                             bounds=key == "POSITION")
    prim["indices"] = g.accessor(faces.ravel(), "SCALAR", 5125)


def iris(g, idx, a):
    # Preserve the pupil, outer contour, UV samples and rigid eye weights.
    use = np.r_[0, np.concatenate([np.arange(40)+1+40*k for k in (0, 1, 3, 4, 6, 7)])]
    faces = []
    for k in range(40):
        i, j = k+1, (k+1)%40+1
        faces.append((0, i, j))
        for _ in range(5):
            faces.extend(((i, i+40, j), (j, i+40, j+40)))
            i, j = i+40, j+40
    mesh = g.document["meshes"][idx]
    replace(g, mesh, {k: v[use] for k, v in a.items()}, np.array(faces))
    del mesh["primitives"][0]["targets"]
    del mesh["extras"]["targetNames"]


def lids(g):
    parts = list(read(g))
    body, faces = parts[0]
    mesh = g.document["meshes"][0]
    prim = mesh["primitives"][0]
    count = len(body["POSITION"])
    points, uv, triangles, deltas = [], [], [], []
    t = np.linspace(-1, 1, 21)
    arch = np.sqrt(1.04-t*t)
    for idx, sign in ((4, 1), (5, -1)):
        iris(g, idx, parts[idx][0])
        x = sign*.033+.024*t
        line = .403-.002*arch
        for upper in (True, False):
            direction = 1 if upper else -1
            rim = .403+direction*.010*arch
            edge = line-direction*.00035
            depth = (.131 if upper else .1295)-.001*t*t
            # Two skin strips and a narrow lash on top. Duplicate the UV seam.
            for row, (lo, hi) in enumerate(((0., .5), (.5, 1.), (1., 2.)) if upper else ((0., 1.),)):
                start = count+len(points)*len(t)
                for frac in (lo, hi):
                    inset = .0006 if frac == 2 else 0
                    y = rim+direction*(.006*arch*(1-min(frac, 1))-inset)
                    closed = edge+(y-edge)*(1-min(frac, 1))-direction*inset
                    points.append(np.c_[x, y, depth+.00045*frac**2])
                    deltas.append(np.c_[t*0, closed-y, t*0])
                    u, v = (.8717, .3869) if row == 2 else (.896, .3812)
                    uv.append(np.c_[u+.001*t, v+.0005*frac+0*t])
                for i in range(start, start+20):
                    pair = np.array([[i, i+1, i+21], [i+1, i+22, i+21]])
                    triangles.extend(pair[:, ::-1] if upper else pair)
    points, deltas = np.vstack(points), np.vstack(deltas)
    j = np.zeros((len(points), 4), np.uint16)
    j[:, 0] = skeleton(g)[0].index("Head")
    w = np.zeros_like(j, float)
    w[:, 0] = 1
    new = dict(POSITION=points, TEXCOORD_0=np.vstack(uv), JOINTS_0=j, WEIGHTS_0=w)
    replace(g, mesh, {k: np.vstack((a, new[k])) for k, a in body.items()}, np.vstack((faces, triangles)))
    names = mesh["extras"]["targetNames"]
    for target in prim["targets"]:
        delta = g.packed(target["POSITION"])
        target["POSITION"] = g.accessor(np.vstack((delta, deltas*0)), "VEC3", bounds=True)
    for name, active in (("Blink", np.ones(len(points), bool)), ("BlinkLeft", points[:, 0] > 0),
                         ("BlinkRight", points[:, 0] < 0)):
        delta = np.vstack((np.zeros((count, 3)), deltas*active[:, None]))
        target = dict(POSITION=g.accessor(delta, "VEC3", bounds=True))
        if name in names:
            prim["targets"][names.index(name)] = target
        else:
            names.append(name)
            prim["targets"].append(target)
    return len(triangles)


def projected(points, triangles, sign):
    pixels = np.rint((points[:, :2]-[sign*.033, .403])*10000+260).astype(np.int32)
    out = np.zeros((521, 521), np.uint8)
    for tri in pixels[triangles]:
        cv2.fillConvexPoly(out, tri, 1)
    return out


def check(g, added):
    parts = list(read(g))
    mesh = g.document["meshes"][0]
    prim = mesh["primitives"][0]
    a, f = parts[0]
    report = {}
    for name in ("Blink", "BlinkLeft", "BlinkRight"):
        delta = g.packed(prim["targets"][mesh["extras"]["targetNames"].index(name)]["POSITION"])
        for amount in (0., .5, 1.):
            v = a["POSITION"]+amount*delta
            test = [({"POSITION": v}, f)]+parts[1:]
            hits = audit(test)["intersections"]
            coverage = []
            for k, sign in ((4, 1), (5, -1)):
                eye = projected(parts[k][0]["POSITION"], parts[k][1], sign)
                lid = projected(v, f[-added:], sign)
                coverage.append(float((eye & lid).sum()/eye.sum()))
            report[f"{name}_{amount}"] = dict(intersections=hits, coverage=coverage)
    return report


def blink(source, destination):
    raw = Path(source).read_bytes()
    if sha256(raw).hexdigest() != MOTION:
        raise ValueError("Se requiere la copia Motion verificada")
    g = _GlbBuffers(raw)
    added = lids(g)
    g = _GlbBuffers(g.encode())
    checks = check(g, added)
    for name, result in checks.items():
        shape, value = name.split("_")
        for side, coverage in zip(("Left", "Right"), result["coverage"]):
            closed = shape in ("Blink", "Blink"+side)
            if (result["intersections"] or (not closed and coverage != 0)
                    or (value == "1.0" and closed and coverage < .999)
                    or (value == "0.0" and coverage > .001)):
                raise ValueError(f"Parpadeo rechazado: {name}")
    parts = list(read(g))
    gaze = {}
    for angles in ((0, 15, 0), (0, -15, 0), (12, 0, 0), (-12, 0, 0)):
        rotation = {eye: angles for eye in ("LeftEye", "RightEye")}
        matrices = pose_matrices(skeleton(g), rotation)
        posed = parts[:4]
        for a, f in parts[4:]:
            v = deform_pose(a["POSITION"], a["JOINTS_0"], a["WEIGHTS_0"], matrices)
            posed.append(({"POSITION": v}, f))
        body = g.document["meshes"][0]
        slot = body["extras"]["targetNames"].index("Blink")
        target = body["primitives"][0]["targets"][slot]["POSITION"]
        closed = parts[0][0]["POSITION"]+g.packed(target)
        shut = [({"POSITION": closed}, parts[0][1])]+posed[1:]
        cover = []
        for idx, sign in ((4, 1), (5, -1)):
            eye = projected(posed[idx][0]["POSITION"], posed[idx][1], sign)
            lid = projected(closed, parts[0][1][-added:], sign)
            cover.append(float((eye & lid).sum()/eye.sum()))
        gaze[str(angles)] = dict(coverage=cover, open_hits=audit(posed)["intersections"],
                                 closed_hits=audit(shut)["intersections"])
    if any(r["open_hits"] or r["closed_hits"] or min(r["coverage"]) < .999 for r in gaze.values()):
        raise ValueError(f"Mirada rechazada: {gaze}")
    return save(g, destination, dict(source_sha256=MOTION, delivery_approved=False,
                                     eyelids=checks, gaze=gaze, poses=validate(g)))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("destination")
    blink(**vars(parser.parse_args()))
