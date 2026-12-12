"""Project verified skin and facial samples onto the existing 87,670 triangle copy."""
import argparse
from hashlib import sha256
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

from aethryx_liberation import skeleton, save
from aethryx_rig import _GlbBuffers
from scripts.liberation_budget import read, simplify_batch, audit
from scripts.stability import evaluate
from scripts.stability_seams import gaps


def project(g, base, target):
    parts = list(read(g))
    low = list(read(base))
    remaining = (sum(len(f) for _, f in low+parts[4:])-target)//2
    for step in range(18):
        if remaining <= 0:
            break
        for idx, (a, f) in enumerate(low):
            if remaining <= 0:
                break
            new = simplify_batch(a, f, skeleton(g)[2], remaining, refine=True, reverse=bool(step%2))
            remaining -= (len(f)-len(new))//2
            low[idx] = a, new
    for i, (a, f) in enumerate(low):
        source = parts[i][0]
        def samples(item):
            return np.hstack((item["POSITION"], item["TEXCOORD_0"]))
        used, inv = np.unique(f, return_inverse=True)
        distance, ix = cKDTree(samples(source)).query(samples(a)[used])
        if np.any(distance != 0):
            raise ValueError("Muestra UV no localizada")
        prim = g.document["meshes"][i]["primitives"][0]
        prim["indices"] = g.accessor(inv.ravel(), "SCALAR", 5125)
        for name, values in source.items():
            prim["attributes"][name] = g.accessor(values[ix], "VEC"+str(values.shape[1]),
                                                  5123 if name == "JOINTS_0" else 5126,
                                                  bounds=name == "POSITION")
        for shape in prim.get("targets", []):
            delta = g.packed(shape["POSITION"])
            if not np.any(delta[ix]):
                raise ValueError("Expresión sin desplazamiento")
            shape["POSITION"] = g.accessor(delta[ix], "VEC3", bounds=True)


def optimize(source, base, destination, target=70000):
    data, lower = Path(source).read_bytes(), Path(base).read_bytes()
    hashes = [sha256(item).hexdigest() for item in (data, lower)]
    if hashes != ["9316051d84d630d94a5e029770bbc416258804953f25f6f84e4e112cab8efafe",
                  "5727030d95968f48638789f2d0ad181007f92217d01ea7e5be346ca5cbb531d7"]:
        raise ValueError("Se requieren las dos copias verificadas.")
    g = _GlbBuffers(data)
    project(g, _GlbBuffers(lower), target)
    g = _GlbBuffers(g.encode())
    report = dict(source_sha256=hashes[0], topology_sha256=hashes[1], delivery_approved=False)
    report["shell"] = audit(list(read(g))[:4])
    poses = {"LeftUpperArm": (0, 0, 30), "RightUpperArm": (0, 0, -30),
             "RightLowerLeg": (25, 0, 0), "Head": (0, 10, 0),
             "cabello-largo-617-junta-1": (8, 0, 0)}
    report["gaps"] = gaps(g, poses)
    for key, rotation in poses.items():
        report[key] = evaluate(g, {key: rotation})
    report["combined"] = evaluate(g, poses)
    report["rest"] = evaluate(g, {})
    print(report["shell"], report["gaps"], {k: v["intersections"] for k, v in report.items()
                                            if isinstance(v, dict) and "intersections" in v})
    if (not report["shell"]["watertight"] or report["shell"]["euler"] != -28
            or max(report["gaps"].values()) > 1e-7
            or any(report[k]["intersections"] for k in [*poses, "combined", "rest"])):
        raise ValueError("Rechazada en pose o topología")
    report["sweep"] = {}
    for key, sign in (("LeftUpperArm", 1), ("RightUpperArm", -1),
                      ("LeftLowerLeg", 1), ("RightLowerLeg", 1)):
        arm = key.endswith("Arm")
        for angle in ((10, 20, 25, 30, 35, 45) if arm else (15, 25, 45, 60)):
            pose = {key: (0, 0, sign*angle) if arm else (angle, 0, 0)}
            measured = evaluate(g, pose)
            measured["gap"] = max(gaps(g, pose).values())
            report["sweep"][f"{key}-{angle}"] = measured
            if measured["intersections"] or measured["gap"] > 1e-7:
                raise ValueError(f"Cruce o grieta en {key} a {angle} grados")
    return save(g, destination, report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "base", "destination"):
        parser.add_argument(key)
    parser.add_argument("--target", type=int, default=70000)
    optimize(**vars(parser.parse_args()))
