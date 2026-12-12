"""Rebuild only the oral patch on the verified Motion GLB, using its own atlas."""
import argparse
from hashlib import sha256
from pathlib import Path

import numpy as np
from scipy.interpolate import LinearNDInterpolator
import trimesh

from aethryx_liberation import save
from aethryx_rig import _GlbBuffers
from scripts.genesis_motion import read, skeleton
from scripts.motion_blink import replace
from scripts.liberation_budget import audit

SOURCE = "b81d0b7aab115df227846e471ba69994b93fa6b288cfe072b125afcfa3fecdc7"
# Approximate full opening, half width, protrusion, tongue lift in thousandths.
SPEECH = {
    "sil": (.14, 11, 0, 0), "pp": (.06, 10, 1.5, 0), "ff": (2.3, 12, -.5, 0),
    "th": (3.3, 12, .7, 1.8), "dd": (3.8, 11, 0, 1.5), "kk": (4.5, 11, -.4, .7),
    "ch": (3.2, 8, 1.6, .6), "ss": (1.8, 13, .2, .2), "nn": (2.8, 11, .1, 1.2),
    "rr": (4, 8, 1.3, 1), "aa": (9, 12, .1, 0), "e": (5.3, 14, 0, .7),
    "ih": (3, 14, -.1, 1), "oh": (7.6, 8, 2.2, 0), "ou": (4.7, 6, 2.8, .2)
}
N = 16
T = np.arange(N)*2*np.pi/N
X, Y = np.cos(T), np.sin(T)


def patch(v, f):
    x, y, z = v[f].mean(1).T
    cut = (x/.032)**2+((y-.371)/.015)**2 < 1
    cut &= (z > .105) & (y > .36)
    edges = trimesh.geometry.faces_to_edges(f[cut])
    _, first, counts = np.unique(np.sort(edges, axis=1), axis=0, return_index=True, return_counts=True)
    boundary = dict(edges[first[counts == 1]])
    loop = [max(boundary, key=lambda i: v[i, 0])]
    while boundary[loop[-1]] != loop[0]:
        if len(loop) >= len(boundary):
            raise ValueError("Contorno oral inválido")
        loop.append(boundary[loop[-1]])
    if len(loop) != 46 or cut.sum() != 206:
        raise ValueError("Parche oral inesperado")
    return cut, np.array(loop)


def bridge(uv, loop, inner):
    # Triangulate in the original continuous facial UV chart. Split the annulus
    # at its shortest bridge and clip ears without swallowing concave corners.
    xy = np.vstack((uv, inner)).astype(float)
    d = np.linalg.norm(uv[loop, None]-inner[None], axis=2)
    i, j = np.unravel_index(d.argmin(), d.shape)
    ring = np.roll(loop, -i).tolist()
    hole = (len(uv)+(j-np.arange(N))%N).tolist()
    polygon = ring+[ring[0]]+hole+[hole[0]]
    faces = []
    while len(polygon) > 2:
        p = np.array(polygon)
        a, b, c = np.roll(p, 1), p, np.roll(p, -1)
        def area(i, j, k):
            u, v = xy[j]-xy[i], xy[k]-xy[i]
            return u[..., 0]*v[..., 1]-u[..., 1]*v[..., 0]
        inside = (area(a[:, None], b[:, None], p) > 0) & (area(b[:, None], c[:, None], p) > 0)
        inside &= area(c[:, None], a[:, None], p) > 0
        valid = (area(a, b, c) > 0) & ~inside.any(1)
        if not valid.any():
            raise ValueError("No se pudo triangular el anillo oral")
        k = np.argmin(np.where(valid, np.linalg.norm(xy[a]-xy[c], axis=1), np.inf))
        faces.append([a[k], b[k], c[k]])
        polygon.pop(k)
    return faces


def strip(a, b):
    triangles = []
    for i in range(N):
        j = (i+1) % N
        triangles.extend([[a+i, a+j, b+i], [a+j, b+j, b+i]])
    return triangles


def oral_details(lift, width=11.5, height=.28, ff=False):
    # One upper dental plate, then a flattened ten-sided tongue inside the recess.
    span = min(6.4, width*.6)
    bottom = 370.34 if ff else 371.3
    teeth = trimesh.creation.box(extents=[2*span, 2.2, 1.2])
    teeth.apply_translation([0, bottom+1.1, 118.2])
    t = np.arange(10)*2*np.pi/10
    # A rounded front and a deeper base behind the lower lip.
    tongue = np.c_[span*np.cos(t), 366.35+lift+2.35*np.sin(t), np.full(10, 114.)]
    tongue = np.vstack([tongue, [0, 367.3+lift, 117.4], [0, 366.5+lift, 111.8]])
    faces = []
    for i in range(10):
        j = (i+1)%10
        faces.extend([[i, j, 10], [j, i, 11]])
    points = np.vstack((teeth.vertices, tongue))
    dental_uv = (teeth.vertices[:, :2]-[0, 371.35])*[.18, .4]
    dental_uv += (teeth.vertices[:, 2:3]-120.4)*[.15, .18]
    uv = np.vstack(([377, 183]+dental_uv,
                    [185, 741]+(tongue[:, :2]-[0, 366])*.17))
    return points, np.vstack((teeth.faces, np.array(faces)+8)), (uv+.5)/1024


def mouth(name):
    key = name.removeprefix("vrc.v_")
    height, width, push, lift = SPEECH.get(key, (.28, 11.5, 0, 0))
    if name == "JawOpen":
        height = 9.5
    smile = {"Smile": 2., "Sad": -1.6}.get(name, 0)
    center = 371-.22*height+smile*X**2
    # Upper and lower margins retain a small clearance at bilabial closure.
    rim = np.c_[width*X, center+height*.5*Y, 130.8-4*X**2+push+.12*Y]
    crest = np.c_[(width+1.8)*X, center+(height*.5+1.55)*Y,
                  131.8-5*X**2+push+1.3*Y]
    cheek = np.c_[20*X, 371+np.where(Y > 0, 11, 9.4)*Y, 130-10*X**2+4.5*Y]
    chamber = np.c_[width*X, 370+7.5*Y, np.full(N, 112.)]
    # Repeated corners isolate skin, lip and cavity UV charts.
    return np.vstack([cheek, crest, crest, rim, rim, chamber, [0, 370, 105], oral_details(lift, width, height, key == "ff")[0]])*.001


def swatch(center, scale):
    return (np.array(center)+np.c_[X, Y]*scale+.5)/1024


def rebuild(g):
    a, f = next(read(g))
    v = a["POSITION"]
    cut, loop = patch(v, f)
    indices = np.unique(f[cut])
    sample = LinearNDInterpolator(v[indices, :2], a["TEXCOORD_0"][indices])
    base = mouth("rest")
    uv = np.vstack([sample(base[:2*N, :2]), swatch((856, 46), 1.3), swatch((856, 46), .6),
                    swatch((717, 839), 1.6), swatch((717, 839), .8), np.array([717.5, 839.5])/1024])
    _, details, detail_uv = oral_details(0)
    uv = np.vstack((uv, detail_uv))
    triangles = bridge(a["TEXCOORD_0"], loop, uv[:N])
    for offset in (0, 2*N, 4*N):
        triangles.extend(strip(len(v)+offset, len(v)+offset+N))
    triangles.extend([[len(v)+5*N+i, len(v)+5*N+(i+1)%N, len(v)+6*N] for i in range(N)])
    faces = np.vstack([f[~cut], triangles, details+len(v)+6*N+1])
    # Remove unused vertices inside the old disk. Keep all remaining attributes verbatim.
    used, remap = np.unique(faces, return_inverse=True)
    j = np.zeros((len(base), 4), np.uint16)
    j[:, 0] = skeleton(g)[0].index("Head")
    w = np.zeros_like(j, float)
    w[:, 0] = 1
    extra = dict(POSITION=base, TEXCOORD_0=uv, JOINTS_0=j, WEIGHTS_0=w)
    mesh = g.document["meshes"][0]
    replace(g, mesh, {k: np.vstack([values, extra[k]])[used] for k, values in a.items()}, remap.reshape(-1, 3))
    targets = mesh["primitives"][0]["targets"]
    for name, target in zip(mesh["extras"]["targetNames"], targets):
        original = g.packed(target["POSITION"])
        values = np.vstack([original, mouth(name)-base])[used]
        target["POSITION"] = g.accessor(values, "VEC3", bounds=True)
    return len(used)-len(base)


def review(g, start):
    parts = list(read(g))
    mesh = g.document["meshes"][0]
    a, f = parts[0]
    shapes = {k: g.packed(t["POSITION"]) for k, t in
              zip(mesh["extras"]["targetNames"], mesh["primitives"][0]["targets"])}
    shapes["rest"] = np.zeros_like(a["POSITION"])
    results = {}
    for name, delta in shapes.items():
        v = a["POSITION"]+delta
        rim = v[start+3*N:start+4*N]
        test = [({"POSITION": v}, f)]+parts[1:]
        hits = audit(test)["intersections"]
        if hits:
            raise ValueError(f"{name}: {hits} caras cruzadas")
        results[name] = dict(intersections=hits, gap=float(rim[N//4, 1]-rim[3*N//4, 1]),
                             width=float(np.ptp(rim[:, 0])),
                             depth=float(rim[:, 2].mean()-v[start+6*N, 2]))
    return results


def voice(source, destination):
    raw = Path(source).read_bytes()
    if sha256(raw).hexdigest() != SOURCE:
        raise ValueError("Se requiere motion-final.glb verificado")
    g = _GlbBuffers(raw)
    start = rebuild(g)
    g = _GlbBuffers(g.encode())
    faces = sum(len(f) for _, f in read(g))
    if faces > 70000:
        raise ValueError("Presupuesto excedido")
    return save(g, destination, dict(source_sha256=SOURCE, delivery_approved=False, faces=faces,
                                     start=start, poses=review(g, start)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("destination")
    voice(**vars(parser.parse_args()))
