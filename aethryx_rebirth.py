"""Local Niki fitting study. All lengths in the portrait design are in milliscene units."""
from collections import defaultdict
from io import BytesIO
from pathlib import Path
import hashlib

import numpy as np
from PIL import Image
from scipy.interpolate import CubicSpline, PchipInterpolator
import trimesh

from aethryx_focus import audit
from aethryx_rig import GENESIS_SPEECH, hair_chain_weights


# Local origin is the center of the cranium in the reviewed CharacterGen frame.
ORIGIN = np.array([-5., 404., 25.])
PALETTE = {
    "skin": "ffe0ce", "rose": "eb8a92", "lip": "d45170", "shadow": "792542",
    "lash": "251225", "brow": "85424b", "white": "fffaff", "pink": "ff4098",
    "ice": "57e8ff", "irisR": "ff70bd 641040", "irisB": "6bffff 173c87",
    "gold": "ffdd94", "metal": "bf704c", "velvet": "27152c", "wine": "8b275d",
    "honey": "ffda9b fff1d0", "light": "ffe6bb fff7dc", "dark": "cc804e f1b57c",
    "sunset": "ffe8b8 ffd5aa ff96be ff4195", "sky": "ffe6b1 ffe3c4 98e5ff 51cafa",
    "pearl": "fff6da", "tongue": "f2788e", "cavity": "48152f",
}


def material(g, name, keys):
    """Independent strip atlas for procedural swatches and gradients. No photo lighting."""
    data = g.document
    pixels = np.empty((64 * len(keys), 256, 3), np.uint8)
    for row, key in enumerate(keys):
        stops = np.array([list(bytes.fromhex(c)) for c in PALETTE[key].split()])
        pixels[row*64:(row+1)*64] = np.stack([
            np.interp(np.arange(256), np.linspace(0, 255, len(stops)), channel)
            for channel in stops.T], axis=1)
    out = BytesIO()
    Image.fromarray(pixels).save(out, format="PNG")
    g.binary.extend(bytes(-len(g.binary) % 4))
    data["bufferViews"].append(dict(buffer=0, byteOffset=len(g.binary), byteLength=out.tell()))
    g.binary.extend(out.getvalue())
    data["images"].append(dict(bufferView=len(data["bufferViews"])-1, mimeType="image/png"))
    data["textures"].append(dict(source=len(data["images"])-1))
    pbr = dict(baseColorTexture=dict(index=len(data["textures"])-1), baseColorFactor=[1.]*4,
               roughnessFactor=.6, metallicFactor=0.)
    data["materials"].append(dict(name=name, pbrMetallicRoughness=pbr))
    return len(data["materials"])-1


def unit(x):
    return x / np.maximum(1e-12, np.linalg.norm(x, axis=-1, keepdims=True))


def loop(n):
    return np.arange(n) * 2 * np.pi / n


class Part:
    def __init__(self, name):
        self.name = name
        self.blocks = []

    def add(self, key, vertices, faces, *, bone=4, zone="", u=None):
        v = np.asarray(vertices).reshape(-1, 3)
        f = np.asarray(faces, dtype=int).reshape(-1, 3)
        if u is None:
            u = np.full(len(v), .5)
        self.blocks.append((key, v, f, bone, zone, u))

    def rings(self, key, points, reverse=False, **kwargs):
        rows, cols, _ = points.shape
        i = np.arange((rows-1)*cols)
        k = i - i % cols + (i+1) % cols
        faces = np.vstack([np.column_stack(t) for t in ((i, k, i+cols), (k, k+cols, i+cols))])
        self.add(key, points, faces[:, ::-1] if reverse else faces,
                 u=np.repeat(np.linspace(0, 1, rows), cols), **kwargs)

    def orb(self, key, center, size, n=12, **kwargs):
        ball = trimesh.creation.icosphere(subdivisions=1 if n <= 8 else 2 if n <= 16 else 3)
        self.add(key, ball.vertices * size + center, ball.faces, u=ball.vertices[:, 1]*.49+.5, **kwargs)

    def strand(self, key, controls, width, *, depth=1., steps=15, sides=7, chain=None, transport=False, **kwargs):
        t = np.linspace(0, 1, steps)
        centers = CubicSpline(np.linspace(0, 1, len(controls)), controls)(t)
        radius = np.interp(t, np.linspace(0, 1, len(width)), width)
        axis = unit(np.gradient(centers, axis=0))
        wide = unit(np.cross(axis, [0., 0., 1.]))
        thin = unit(np.cross(axis, wide))
        if transport:
            from aethryx_anime import strand_frame
            wide, thin = strand_frame(axis)
        a = loop(sides)
        surface = centers[:, None] + radius[:, None, None] * (
            wide[:, None] * np.cos(a)[:, None] + thin[:, None] * np.sin(a)[:, None] * depth)
        if chain is not None:
            kwargs["bone"] = hair_chain_weights(1-np.repeat(t, sides), chain)
        self.rings(key, surface, **kwargs)

    def finish(self, g, morphs=False):
        doc = g.document
        colors = list(dict.fromkeys(block[0] for block in self.blocks))
        mat = material(g, self.name, colors)
        coords, triangles, joints, weights, tex, zones = [], [], [], [], [], []
        count = 0
        for color, v, f, bone, zone, u in self.blocks:
            coords.append(v)
            triangles.append(f + count)
            count += len(v)
            if isinstance(bone, tuple):
                ji, w = bone
            else:
                ji = np.zeros((len(v), 4), np.uint16)
                ji[:, 0] = bone
                w = np.zeros((len(v), 4))
                w[:, 0] = 1
            joints.append(ji)
            weights.append(w)
            zones.extend([zone]*len(v))
            tex.append(np.column_stack((.02+.96*u, np.full(len(v), (colors.index(color)+.5)/len(colors)))))
        v, f = np.vstack(coords), np.vstack(triangles)
        shape = trimesh.Trimesh(v, f, process=False)
        attrs = dict(POSITION=g.accessor((v+ORIGIN)/1000, "VEC3", bounds=True),
                     NORMAL=g.accessor(shape.vertex_normals, "VEC3"),
                     TEXCOORD_0=g.accessor(np.vstack(tex), "VEC2"),
                     JOINTS_0=g.accessor(np.vstack(joints), "VEC4", 5123),
                     WEIGHTS_0=g.accessor(np.vstack(weights), "VEC4"))
        p = dict(attributes=attrs, material=mat, indices=g.accessor(f.ravel(), "SCALAR", 5125), mode=4)
        mesh = dict(name=self.name, primitives=[p])
        if morphs:
            targets = expressions(v, np.asarray(zones))
            mesh["extras"] = dict(targetNames=list(targets))
            p["targets"] = [dict(POSITION=g.accessor(delta/1000, "VEC3", bounds=True))
                            for delta in targets.values()]
        doc["nodes"][0]["children"].append(len(doc["nodes"]))
        doc["nodes"].append(dict(name=self.name, mesh=len(doc["meshes"]), skin=0))
        doc["meshes"].append(mesh)


# Silhouette fitted to the tapered jaw and full cheeks in the original portrait.
LEVELS = [-78, -74, -65, -48, -27, -4, 24, 56, 78, 88, 92]
WIDTH = PchipInterpolator(LEVELS, [1, 16, 32, 51, 64, 69, 71, 63, 44, 25, 1])
FRONT = PchipInterpolator(LEVELS, [53, 58, 65, 72, 75, 74, 77, 68, 44, 25, 2])
REAR = PchipInterpolator(LEVELS, [52, 35, 11, -35, -60, -72, -78, -70, -49, -24, 0])


def skin(x, y):
    c = np.sqrt(np.maximum(0, 1-(x/WIDTH(y))**2))
    nose = 10*np.exp(-(x/6)**2-((y+26)/7)**2) + 5*np.exp(-(x/5)**2-((y+14)/16)**2)
    return REAR(y)*.5 + FRONT(y)*.5 + (FRONT(y)-REAR(y))*.5*c**.67 + nose


def face():
    part = Part("Niki-Face")
    a, y = np.meshgrid(loop(64), np.linspace(-78, 92, 60))
    x = WIDTH(y)*np.sin(a)
    z = np.where(np.cos(a) >= 0, skin(x, y), (REAR(y)+FRONT(y))/2+(FRONT(y)-REAR(y))/2*np.cos(a))
    part.rings("skin", np.stack([x, y, z], -1), zone="skin")
    for side in (-1, 1):
        bone = 13 if side > 0 else 37
        eye = 29*side
        part.orb("skin", (side*66, -14, -2), (10, 17, 8))
        part.orb("rose", (side*69, -14, 5), (5, 11, 3))
        part.orb("shadow", (side*4, -30, 81), (1.7, .6, .8), n=8)
        def lid(t, top):
            xx = side*(29+20*t)
            yy = 1.5+3*t+(10 if top else -8)*(1-t*t)
            return [xx, yy, skin(xx, yy)+3.1]
        t = np.linspace(-1, 1, 25)
        low, high = (np.array([lid(k, top) for k in t]) for top in (False, True))
        # A curved almond-shaped sclera. The eyeball pivot is behind the iris.
        for k in range(24):
            l, r = low[k:k+2]
            h, b = high[k:k+2]
            faces = [[0, 1, 3], [1, 2, 3]]
            faces = faces[1:] if k == 0 else faces[:1] if k == 23 else faces
            for tri in faces:
                points = np.array([l, r, b, h])[tri]
                points[:, 2] -= 1
                part.add("white", points, [[0, 1, 2] if side > 0 else [2, 1, 0]], zone="eye")
        for key, radius, offset in [("lash", 9.8, 3.6), ("irisB" if side > 0 else "irisR", 8.7, 4.4),
                                    ("lash", 4.3, 5.2)]:
            theta = loop(32)
            xx = eye+radius*np.cos(theta)
            yy = 2+radius*np.sin(theta)*.96
            outline = np.stack([xx, yy, skin(xx, yy)+offset], -1)
            points = np.vstack([[eye, 2, skin(eye, 2)+offset+.6], outline])
            part.add(key, points, [[0, k+1, (k+1)%32+1] for k in range(32)],
                     bone=bone, zone="eye", u=.5+(points[:, 1]-2)/20)
        for dx, dy, r in [(-3.5, 6, 2.35), (4, -2, 1.2), (1, -4, .7)]:
            part.orb("white", (eye+dx, dy, skin(eye+dx, dy)+7), (r, r, .55), 8, bone=bone, zone="eye")
        part.strand("lash", high[::4], [.3, 1.7, 2.8, 1.6], zone="upper")
        part.strand("lash", low[::4], [.15, .47, .95], zone="lower")
        for k in range(3):
            start = high[-1-2*k]
            part.strand("lash", [start, start+[side*5, 2, -1], start+[side*(10-k), 5+k, -3]],
                        [1.7, 1, .1], steps=6, zone="upper")
        brow = [(side*x, h, skin(x, h)+2) for x, h in [(13, 20), (28, 24), (43, 23), (51, 20)]]
        part.strand("brow", brow, [.65, 1.9, 1.4, .12], zone="brow")
        part.strand("rose", high[::4]+[0, 4, -.4], [.1, .6, .25], zone="upper")
    # Crescent below the pink eye.
    angle = np.linspace(.55*np.pi, 1.65*np.pi, 12)
    moon = [(x, y, skin(x, y)+1.2) for x, y in zip(-42+6*np.cos(angle), -18+6*np.sin(angle))]
    part.strand("wine", moon, [.1, 1.3, .1])
    for key, center, scale in [("cavity", (0,-46,74), (15,2.2,1.3)),
                               ("white", (0,-45.2,75), (11,.72,.7)),
                               ("tongue", (0,-47,75), (9,.65,.65))]:
        part.orb(key, center, scale, zone="mouth")
    part.strand("lip", [(-16,-45,73),(-5,-43.7,76),(0,-44.2,76),(5,-43.7,76),(16,-45,73)],
                [.2, 1.2, .2], zone="mouth")
    part.strand("rose", [(-16,-45,73),(0,-48.5,76),(16,-45,73)], [.1,1.8,.1], zone="mouth")
    return part


def expressions(v, zone):
    x, y, z = v.T
    result = {}
    for side, label in [(1, "Left"), (-1, "Right")]:
        d = np.zeros_like(v)
        lid = (side*x > 0) & np.isin(zone, ["eye", "upper", "lower"])
        d[lid, 1] = -4+.011*(abs(x[lid])-29)**2-y[lid]
        d[lid, 2] = np.where(zone[lid] == "eye", -13., 0.)
        result["Blink"+label] = d
    result["Blink"] = result["BlinkLeft"] + result["BlinkRight"]
    for name, amounts in list(GENESIS_SPEECH.items()) + [("Smile", (.018,.18,0)), ("Sad", (0,-.04,0))]:
        opening, spread, rounding = amounts
        mouth = zone == "mouth"
        falloff = np.clip((-y-44)/4, 0, 1)
        d = np.zeros_like(v)
        d[mouth, 0] = (x*spread*2)[mouth]
        d[mouth, 1] = (-opening*62*falloff)[mouth]
        d[mouth, 2] = (rounding*35+1.8*opening)*np.ones(mouth.sum())
        d[zone == "skin", 1] = (-opening*24*falloff)[zone == "skin"]
        if name in ("Smile", "Sad"):
            direction = 1 if name == "Smile" else -1
            d[mouth, 1] += direction*4*(x[mouth]/16)**2
            d[zone == "brow", 1] = direction*(np.abs(x[zone == "brow"])-26)*.16
        result[name if name in ("Smile", "Sad") else "vrc.v_"+name] = d
    return result
