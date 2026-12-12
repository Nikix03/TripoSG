"""Lift reviewed pixels to visible mesh surfaces for an experimental registration."""

import argparse
import json
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageDraw

from aethryx_geometry_recovery import sha256_file
from aethryx_rendering import orthographic_camera


def lift_front_pixels(mesh, bounds, pixels, size, front_z):
    """Return the visible intersection and count distinct depth layers on each ray."""
    if front_z not in (-1, 1):
        raise ValueError("El frente debe ser +Z o −Z según la captura.")
    width, height = size
    points = np.asarray(pixels, dtype=float)
    if (points.ndim != 2 or points.shape[1] != 2 or not np.isfinite(points).all()
            or np.any(points < 0) or np.any(points >= (width, height))):
        raise ValueError("Las anclas deben estar dentro de la captura frontal.")
    _, center, _, scale = orthographic_camera(bounds, (0, 0, front_z), (0, 1, 0), size)
    units = 2 * scale / height
    xy = center[:2] + (points + .5 - np.array(size) / 2) * units * [front_z, -1]
    triangles = mesh.triangles
    xy_triangles = triangles[:, :, :2]
    low, high = xy_triangles.min(axis=1), xy_triangles.max(axis=1)
    results = []
    for point in xy:
        eligible = np.flatnonzero(np.all((low <= point) & (point <= high), axis=1))
        tri = xy_triangles[eligible]
        a, b = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
        p = point - tri[:, 0]
        def cross(left, right):
            return left[:, 0] * right[:, 1] - left[:, 1] * right[:, 0]
        area = cross(a, b)
        valid = np.abs(area) > np.finfo(float).eps * units**2
        u = np.divide(cross(p, b), area, out=np.zeros(len(area)), where=valid)
        v = np.divide(cross(a, p), area, out=np.zeros(len(area)), where=valid)
        hit = valid & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9)
        if not hit.any():
            results.append(None)
            continue
        z = triangles[eligible[hit], :, 2]
        depth = (z[:, 0] + u[hit] * (z[:, 1] - z[:, 0]) + v[hit] * (z[:, 2] - z[:, 0]))
        visible_index = int(np.argmax(front_z * depth))
        sorted_depth = np.sort(depth)
        layers = 1 + np.count_nonzero(np.diff(sorted_depth) > units * .1)
        normal = mesh.face_normals[eligible[hit][visible_index]]
        results.append({"position": [*point.tolist(), float(depth[visible_index])],
                        "depth_layers": int(layers),
                        "depth_span": float(sorted_depth[-1] - sorted_depth[0]),
                        "visible_normal": normal.tolist()})
    return results


def build_annotations(donor, target, spec, output):
    """Bind separate fit and validation marks to exact GLBs and frontal renders."""
    landmarks = spec["landmarks"]
    report = {"landmarks": {name: {"role": pair["role"]} for name, pair in landmarks.items()},
              "landmark_evidence": {"kind": "visible_surface_rays", "depth": "inferred_from_mesh"}}
    if isinstance(spec.get("annotation_provenance"), str):
        report["landmark_evidence"]["annotation_provenance"] = spec["annotation_provenance"]
    for side, path in (("donor", donor), ("target", target)):
        view = spec[side]
        digest = sha256_file(path)
        if digest != view["mesh_sha256"]:
            raise ValueError("Cambió el GLB de la captura anotada.")
        scene = trimesh.load(path, force="scene", process=False)
        mesh = trimesh.util.concatenate(scene.dump())
        capture = Path(view["capture"])
        if sha256_file(capture) != view["capture_sha256"]:
            raise ValueError("Cambió la captura anotada.")
        with Image.open(capture) as illustration:
            board = illustration.convert("RGB")
        pixels = [pair[side] for pair in landmarks.values()]
        hits = lift_front_pixels(mesh, scene.bounds, pixels, board.size, view["front_z"])
        if any(hit is None for hit in hits):
            names = ", ".join(name for name, hit in zip(landmarks, hits) if hit is None)
            raise ValueError(f"Anclas sin superficie visible ({side}): {names}")
        draw = ImageDraw.Draw(board)
        details = {}
        for index, (name, pixel, hit) in enumerate(zip(landmarks, pixels, hits), start=1):
            report["landmarks"][name][side] = hit["position"]
            details[name] = {"pixel": pixel, **{
                field: hit[field] for field in ("depth_layers", "depth_span", "visible_normal")
            }}
            x, y = pixel
            color = "#e7ff74" if landmarks[name]["role"] == "holdout" else "#26e5eb"
            draw.ellipse((x-3, y-3, x+3, y+3), outline=color, width=2)
            draw.text((x+5, y-8), str(index), fill=color, stroke_width=1, stroke_fill="black")
        board.save(output / f"{side}-markings.png")
        report[f"{side}_sha256"] = digest
        report["landmark_evidence"][side] = {"capture_sha256": view["capture_sha256"],
                                             "front_z": view["front_z"], "details": details}
    with (output / "anchors.json").open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("donor", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("reviewed_pixels", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    specification = json.loads(args.reviewed_pixels.read_text(encoding="utf-8"))
    args.output.mkdir(exist_ok=False)
    build_annotations(args.donor, args.target, specification, args.output)


if __name__ == "__main__":
    main()
