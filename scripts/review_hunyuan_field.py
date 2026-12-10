"""Compare a dense Hunyuan field before and after export, or extract a review copy."""

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter
from skimage.measure import marching_cubes
import trimesh

from aethryx_geometry_recovery import sha256_file
from face_quality import screen_head, screen_topology


def extract_field(grid, *, level=0., sigma=0.):
    if (grid.ndim != 4 or grid.shape[0] != 1 or len(set(grid.shape[1:])) != 1
            or grid.shape[1] < 2 or not np.isfinite(grid).all()):
        raise ValueError("Se requiere un campo finito con forma [1,N,N,N].")
    if not np.isfinite(level) or not 0 <= sigma <= 2:
        raise ValueError("El nivel debe ser finito y sigma debe estar entre 0 y 2 celdas.")
    field = gaussian_filter(grid[0], sigma) if sigma else grid[0]
    positions, faces, _, _ = marching_cubes(field, level, method="lewiner")
    # Match Hunyuan's scaling and winding before comparing the GLB round trip.
    positions = (positions / np.array(grid.shape[1:]) * 2.02 - 1.01).astype(np.float32)
    return trimesh.Trimesh(positions, faces[:, ::-1], process=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("field", type=Path)
    parser.add_argument("report", type=Path)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--compare", type=Path, help="GLB extracted previously from this field.")
    target.add_argument("--export", type=Path, help="New experimental GLB.")
    parser.add_argument("--level", type=float, default=0.)
    parser.add_argument("--sigma", type=float, default=0.)
    args = parser.parse_args()
    if args.compare and (args.sigma or args.level):
        parser.error("The round-trip control uses the upstream field and level zero.")
    if args.report.exists() or args.export and (args.export.suffix.lower() != ".glb" or args.export.exists()):
        parser.error("Choose new JSON and GLB output paths.")
    field = np.load(args.field, allow_pickle=False)
    mesh = extract_field(field, level=args.level, sigma=args.sigma)
    if args.export:
        payload = mesh.export(file_type="glb")
        with args.export.open("xb") as stream:
            stream.write(payload)
    report = {"field_sha256": sha256_file(args.field), "grid_shape": list(field.shape),
              "level": args.level, "sigma_cells": args.sigma,
              "before_export": screen_topology(mesh), "reopened_glb": screen_head(args.export or args.compare)}
    with args.report.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)


if __name__ == "__main__":
    main()
