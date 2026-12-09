"""Export a pair of auxiliary eye volumes from reviewed 3D centers and radii."""

import argparse
import json
from pathlib import Path
import sys

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aethryx_modular import EYES, _iris, apply_material, write_new_glb


def _unwrap_back_seam(eye):
    uv = eye.visual.uv[eye.faces].copy()
    longitude = uv[..., 0]
    polar = np.isclose(uv[..., 1], 0) | np.isclose(uv[..., 1], 1)
    high = np.where(polar, -np.inf, longitude).max(axis=1)
    low = np.where(polar, np.inf, longitude).min(axis=1)
    longitude += ((high - low) > .5)[:, None] & (longitude < .5)
    mean = np.where(polar, 0, longitude).sum(axis=1) / (~polar).sum(axis=1)
    longitude[polar] = np.broadcast_to(mean[:, None], longitude.shape)[polar]
    corners = np.column_stack((eye.faces.ravel(), uv.reshape(-1, 2)))
    indexed, reverse = np.unique(corners, axis=0, return_inverse=True)
    normals = eye.vertex_normals
    vertex_ids = indexed[:, 0].astype(int)
    return trimesh.Trimesh(
        vertices=eye.vertices[vertex_ids], faces=reverse.reshape(-1, 3),
        vertex_normals=normals[vertex_ids], process=False,
        visual=trimesh.visual.TextureVisuals(uv=indexed[:, 1:], material=eye.visual.material),
    )


def build_eye_review(placements):
    """Use Studio axes (+Z front), the character's sides, and the source scene's units."""
    centers = np.asarray([placements[name]["center"] for name in EYES], dtype=float)
    radii = np.asarray([placements[name]["radii"] for name in EYES], dtype=float)
    if centers.shape != (2, 3) or radii.shape != (2, 3) or not (
        np.isfinite(centers).all() and np.isfinite(radii).all() and (radii > 0).all()
    ):
        raise ValueError("Each eye needs a finite 3D center and three positive radii.")
    if centers[0, 0] - centers[1, 0] <= radii[:, 0].sum():
        raise ValueError("The left and right eye volumes must be separated along X.")

    scene = trimesh.Scene()
    for name, center, radius in zip(EYES, centers, radii):
        eye = trimesh.creation.icosphere(subdivisions=3)
        eye.vertices *= radius
        eye.metadata["aethryx_iris"] = 3
        material = _iris(placements[name]["iris"], refined=True)
        eye = apply_material(eye, "#ffffff", projection="cylindrical", roughness=.26, image=material)
        eye = _unwrap_back_seam(eye)
        eye.visual.material.name = name
        eye.metadata["aethryx_auxiliary"] = True
        scene.add_geometry(eye, node_name=name, geom_name=name,
                           transform=trimesh.transformations.translation_matrix(center))
    return scene


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("placements", type=Path, help="Local JSON keyed by ojo-izquierdo and ojo-derecho.")
    parser.add_argument("output", type=Path, help="New GLB for anatomical review.")
    args = parser.parse_args()
    placements = json.loads(args.placements.read_text(encoding="utf-8"))
    write_new_glb(build_eye_review(placements), args.output)


if __name__ == "__main__":
    main()
