"""Localized experimental facial support for the 100k research copy."""
import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.spatial.distance import pdist

from aethryx_liberation import add_part, anchor, save, skeleton
from aethryx_rig import _GlbBuffers, pose_matrices, deform_pose
from scripts.liberation_budget import read, audit

REDUCED = "292007829eac15459f4d412d2b7228a6f60853db78b6b88ed62d2314d57f273b"


def controls(v):
    x, y, z = v.T
    front = np.clip((z-.077)/.02, 0, 1)
    # Smooth compact support. The mouth is still a closed neural surface.
    def region(dx, dy):
        return np.maximum(0, 1-dx*dx-dy*dy)**2 * front
    lip = region(x/.034, (y-.371)/.019)
    jaw = region(x/.044, (y-.362)/.025)
    corners = region((abs(x)-.015)/.017, (y-.371)/.014)
    lid = region((abs(x)-.033)/.029, (y-.403)/.028)
    result = dict(Smile=np.c_[x*.13, .004*corners, .001*lip],
                  Sad=np.c_[x*0, -.003*corners, -.001*lip],
                  JawOpen=np.c_[x*0, -.007*jaw, -.002*jaw],
                  Blink=np.c_[x*0, (.403-y)*lid*.94, .001*lid])
    result["Smile"][:, 0] *= corners
    # Millimetres in the roughly one-unit reference. Silence gently seals lips.
    for name, opening, spread, forward in (
        ("sil", -.4, 0, 0), ("pp", -1, -1, 1), ("ff", .7, 1, -.6),
        ("th", 1.7, .8, 1.4), ("dd", 2, 1, .1), ("kk", 2.8, -.4, -.8),
        ("ch", 2.2, -1.6, 1.7), ("ss", .9, 2.4, .6), ("nn", 1.3, .7, -.2),
        ("rr", 1.9, -2, 2.1), ("aa", 5.8, 1, .4), ("e", 3.1, 3.5, -.4),
        ("ih", 1.5, 4, -.3), ("oh", 4.3, -4, 2.6), ("ou", 2, -3.7, 3.3)):
        result["vrc.v_"+name] = np.c_[spread*x/.016*lip, -opening*jaw, forward*lip]*.001
    return result


def targets(g, mesh, shapes):
    mesh["extras"] = {"targetNames": list(shapes)}
    mesh["primitives"][0]["targets"] = [
        {"POSITION": g.accessor(delta, "VEC3", bounds=True)} for delta in shapes.values()]


def eye_material(g, color):
    y, x = np.mgrid[-1:1:128j, -1:1:128j]
    r = np.hypot(x*1.55, y)
    rgb = np.full((128, 128, 3), [250, 228, 226], np.uint8)
    rgb[r < 1] = [53, 22, 46]
    rgb[r < .85] = (np.array(color)*(1+y[r < .85, None]*.45)).clip(0, 255)
    rgb[r < .39] = [36, 14, 46]
    rgb[np.hypot(x+.17, y+.35) < .16] = 255
    buf = BytesIO()
    Image.fromarray(rgb).save(buf, format="PNG")
    doc = g.document
    g.binary.extend(b"\0"*(-len(g.binary) % 4))
    doc["bufferViews"].append(dict(buffer=0, byteOffset=len(g.binary), byteLength=buf.tell()))
    g.binary.extend(buf.getvalue())
    doc["images"].append(dict(bufferView=len(doc["bufferViews"])-1, mimeType="image/png"))
    doc["textures"].append(dict(source=len(doc["images"])-1))
    doc["materials"].append(dict(pbrMetallicRoughness=dict(
        baseColorTexture=dict(index=len(doc["textures"])-1), metallicFactor=0)))
    return len(doc["materials"])-1


def eyes(g, report):
    doc = g.document
    names, parents, bind = skeleton(g)
    skin = doc["skins"][0]
    inverse = g.packed(skin["inverseBindMatrices"])
    for sign, name, color in ((1, "LeftEye", [69, 174, 230]), (-1, "RightEye", [225, 69, 133])):
        bone = names.index(name)
        center = np.array([sign*.033, .403, .097])
        doc["nodes"][skin["joints"][bone]]["translation"] = (center-bind[parents[bone]]).tolist()
        inverse[bone, 12:15] = -center
        # Convex oval with concentric rings, UV origin at upper left.
        theta = np.arange(40)*np.pi/20
        xy = np.vstack([np.zeros((1, 2))]+[r*np.c_[np.cos(theta), np.sin(theta)]
                                         for r in np.linspace(.125, 1, 8)])
        faces = []
        for k in range(40):
            i, j = 1+k, 1+(k+1)%40
            faces.append((0, i, j))
            for _ in range(7):
                faces.extend([(i, i+40, j), (j, i+40, j+40)])
                i, j = i+40, j+40
        v = center + np.c_[xy*[.015, .009], .027-.003*(xy**2).sum(1)]
        joints = np.zeros((len(v), 4), int)
        weights = np.zeros_like(joints, float)
        anchor(joints, weights, bone)
        prim = add_part(g, len(doc["meshes"]), "iris-"+name,
                        dict(POSITION=v, TEXCOORD_0=.5+xy*[.5, -.5],
                             JOINTS_0=joints, WEIGHTS_0=weights), np.array(faces))
        prim["material"] = eye_material(g, color)
        blink = np.zeros_like(v)
        blink[:, 1] = (.403-v[:, 1])*.98
        targets(g, doc["meshes"][-1], {"Blink": blink})
    skin["inverseBindMatrices"] = g.accessor(inverse, "MAT4")
    rig = skeleton(g)
    parts = list(read(g))
    for idx in (4, 5):
        a, f = parts[idx]
        key = names[a["JOINTS_0"][0, 0]]
        v = a["POSITION"]
        moved = deform_pose(v, a["JOINTS_0"], a["WEIGHTS_0"], pose_matrices(rig, {key: (0, 15, 0)}))
        report[key] = dict(gaze_15_peak=float(np.linalg.norm(moved-v, axis=1).max()))
        for angle in ((0, 15, 0), (0, -15, 0), (12, 0, 0), (-12, 0, 0)):
            posed = deform_pose(v, a["JOINTS_0"], a["WEIGHTS_0"], pose_matrices(rig, {key: angle}))
            test = parts.copy()
            test[idx] = ({"POSITION": posed}, f)
            report[key][str(angle)] = audit(test)["intersections"]


def facial(source, destination):
    raw = Path(source).read_bytes()
    if sha256(raw).hexdigest() != REDUCED:
        raise ValueError("Se requiere la copia reducida 617 verificada.")
    g = _GlbBuffers(raw)
    report = dict(source_sha256=REDUCED, delivery_approved=False)
    attrs, f = next(read(g))
    v = attrs["POSITION"]
    shapes = controls(v)
    targets(g, g.document["meshes"][0], shapes)
    eyes(g, report)
    rebuilt = _GlbBuffers(g.encode())
    parts = list(read(rebuilt))
    mesh = rebuilt.document["meshes"][0]
    offsets = [rebuilt.packed(t["POSITION"]) for t in mesh["primitives"][0]["targets"]]
    report["min_viseme_distance"] = float(pdist(np.array(offsets[-15:]).reshape(15, -1)).min())
    report["peaks"] = {k: float(np.linalg.norm(d, axis=1).max()) for k, d in zip(shapes, offsets)}
    if min(report["peaks"].values()) <= 0 or report["min_viseme_distance"] <= 1e-5:
        raise ValueError("Controles vacíos o equivalentes")
    report["rest"] = audit(parts)
    for i, name in enumerate(shapes):
        test = [({"POSITION": v+offsets[i]}, f)] + parts[1:]
        if name == "Blink":
            for idx in (4, 5):
                target = rebuilt.document["meshes"][idx]["primitives"][0]["targets"][0]
                test[idx] = ({"POSITION": parts[idx][0]["POSITION"]+rebuilt.packed(target["POSITION"])},
                             parts[idx][1])
        report.setdefault("intersections", {})[name] = audit(test)["intersections"]
    return save(g, destination, report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("destination")
    facial(**vars(parser.parse_args()))
