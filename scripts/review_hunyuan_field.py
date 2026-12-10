"""Compare a dense Hunyuan field before and after export, or extract a review copy."""

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.ndimage import binary_propagation, gaussian_filter, generate_binary_structure, grey_closing, label
from skimage.measure import marching_cubes
import trimesh

from aethryx_geometry_recovery import sha256_file
from face_quality import screen_head, screen_topology


def prepare_field(grid, *, level=0., sigma=0., close_cells=0):
    if (grid.ndim != 4 or grid.shape[0] != 1 or len(set(grid.shape[1:])) != 1
            or grid.shape[1] < 2 or not np.isfinite(grid).all()):
        raise ValueError("Se requiere un campo finito con forma [1,N,N,N].")
    if not np.isfinite(level) or not 0 <= sigma <= 2 or close_cells not in (0, 1, 2):
        raise ValueError("Nivel, sigma o radio de cierre fuera del rango del ensayo.")
    field = grid[0]
    if close_cells:
        axis = np.arange(-close_cells, close_cells + 1)
        radius_squared = sum(axis_i**2 for axis_i in np.ix_(axis, axis, axis))
        field = grey_closing(field, footprint=radius_squared <= close_cells**2)
    if sigma:
        field = gaussian_filter(field, sigma)
    return field


def classify_air(field, level):
    """Label air reachable from any grid face, including diagonal passages."""
    air = field <= level
    seed = np.zeros_like(air)
    for axis in range(3):
        seed.swapaxes(0, axis)[[0, -1]] = air.swapaxes(0, axis)[[0, -1]]
    structure = generate_binary_structure(3, 3)
    exterior = binary_propagation(seed, structure=structure, mask=air)
    cavities = air & ~exterior
    regions, count = label(cavities, structure=structure)
    sizes = np.bincount(regions.ravel())[1:]
    return cavities, {
        "exterior_air_voxels": int(np.count_nonzero(exterior)),
        "enclosed_air_voxels": int(sizes.sum()),
        "enclosed_regions": count,
        "largest_enclosed_region_voxels": int(sizes.max()) if count else 0,
        "solid_border_voxels": int(sum(
            np.count_nonzero(~air.swapaxes(0, axis)[[0, -1]]) for axis in range(3)
        )),
    }


def mesh_from_field(field, level):
    positions, faces, _, _ = marching_cubes(field, level, method="lewiner")
    # Match Hunyuan's scaling and winding before comparing the GLB round trip.
    positions = (positions / np.array(field.shape) * 2.02 - 1.01).astype(np.float32)
    return trimesh.Trimesh(positions, faces[:, ::-1], process=False)


def extract_field(grid, *, level=0., sigma=0., close_cells=0):
    return mesh_from_field(prepare_field(grid, level=level, sigma=sigma, close_cells=close_cells), level)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("field", type=Path)
    parser.add_argument("report", type=Path)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--compare", type=Path, help="GLB extracted previously from this field.")
    target.add_argument("--export", type=Path, help="New experimental GLB.")
    parser.add_argument("--level", type=float, default=0.)
    parser.add_argument("--sigma", type=float, default=0.)
    parser.add_argument("--close-cells", type=int, choices=(0, 1, 2), default=0)
    parser.add_argument("--fill-enclosed", action="store_true",
                        help="Fill only air disconnected from the grid boundary.")
    args = parser.parse_args()
    if args.compare and (args.sigma or args.level or args.close_cells or args.fill_enclosed):
        parser.error("The round-trip control uses the upstream field and level zero.")
    if args.report.exists() or args.export and (args.export.suffix.lower() != ".glb" or args.export.exists()):
        parser.error("Choose new JSON and GLB output paths.")
    field = np.load(args.field, allow_pickle=False)
    prepared = prepare_field(field, level=args.level, sigma=args.sigma, close_cells=args.close_cells)
    air = None
    if args.fill_enclosed:
        cavities, air = classify_air(prepared, args.level)
        prepared = prepared.copy()
        # Preserve the unmodified field at every exterior-connected air sample.
        prepared[cavities] = np.maximum(2 * args.level - prepared[cavities],
                                        np.nextafter(np.float32(args.level), np.float32(np.inf)))
    mesh = mesh_from_field(prepared, args.level)
    if args.export:
        payload = mesh.export(file_type="glb")
        with args.export.open("xb") as stream:
            stream.write(payload)
    report = {"field_sha256": sha256_file(args.field), "grid_shape": list(field.shape),
              "level": args.level, "sigma_cells": args.sigma, "close_cells": args.close_cells,
              "air_classification": air,
              "before_export": screen_topology(mesh), "reopened_glb": screen_head(args.export or args.compare)}
    with args.report.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)


if __name__ == "__main__":
    main()
