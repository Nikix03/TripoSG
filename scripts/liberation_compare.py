"""Fixed orthographic comparisons of actual skinned geometry, without source photography."""
import argparse
from io import BytesIO
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from aethryx_liberation import skeleton, SOURCE
from aethryx_rig import _GlbBuffers, pose_matrices, deform_pose
from scripts.liberation_budget import read
from hashlib import sha256


def render(g, pose, scale, center, size):
    matrices = pose_matrices(skeleton(g), pose)
    batches = []
    doc = g.document
    for (attrs, faces), mesh in zip(read(g), doc["meshes"]):
        positions = deform_pose(attrs["POSITION"], attrs["JOINTS_0"], attrs["WEIGHTS_0"], matrices)
        mat = doc["materials"][mesh["primitives"][0]["material"]]
        idx = mat["pbrMetallicRoughness"]["baseColorTexture"]["index"]
        image = doc["images"][doc["textures"][idx]["source"]]
        view = doc["bufferViews"][image["bufferView"]]
        start = view["byteOffset"]
        atlas = np.asarray(Image.open(BytesIO(g.binary[start:start+view["byteLength"]])).convert("RGB"))
        uv = attrs["TEXCOORD_0"][faces].mean(1)
        ij = np.int32(np.clip(uv[:, ::-1], 0, .999999)*atlas.shape[:2])
        batches.append((positions[faces], atlas[tuple(ij.T)]))
    tri, color = [np.concatenate(data) for data in zip(*batches)]
    pixels = np.int32((tri[:, :, :2]-center)*[scale, -scale]+np.array(size)/2)
    surface = np.full((size[1], size[0], 3), [37, 36, 45], np.uint8)
    visible = ((pixels.max(1) >= 0) & (pixels.min(1) < size)).all(1)
    order = np.argsort(tri[:, :, 2].mean(1))
    for idx in order[visible[order]]:
        cv2.fillConvexPoly(surface, pixels[idx], color[idx].tolist())
    return surface


def comparison(source, candidate, destination):
    original, final = (Path(path).read_bytes() for path in (source, candidate))
    if sha256(original).hexdigest() != SOURCE or sha256(final).hexdigest() != (
            "7c0dfd88a8496ede219a329453ff2b5fd55cf6d8a95eee693d8bc33ffeadaece"):
        raise ValueError("Se requieren el rig inicial y la transición 617.")
    panels = []
    for data, title in ((original, "Rig 617"), (final, "Liberation 617")):
        g = _GlbBuffers(data)
        top = render(g, {"LeftUpperArm": (0, 0, 30)}, 880, (.055, .18), (620, 580))
        face = render(g, {}, 3000, (0, .399), (620, 330))
        bar = np.full((48, 620, 3), [24, 24, 32], np.uint8)
        cv2.putText(bar, title+"   /   30 grados", (18, 31), cv2.FONT_HERSHEY_SIMPLEX, .68,
                    (243, 232, 222), 1, cv2.LINE_AA)
        panels.append(np.vstack((bar, top, face)))
    with Path(destination).open("xb") as stream:
        Image.fromarray(np.hstack(panels)).save(stream, format="PNG")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "candidate", "destination"):
        parser.add_argument(key)
    comparison(**vars(parser.parse_args()))
