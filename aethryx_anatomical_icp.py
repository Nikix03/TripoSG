"""Locally refine a reviewed similarity transform with surface correspondences."""

import numpy as np
import trimesh
from scipy.optimize import least_squares
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation


def _sample_region(mesh, center, extent, seed):
    # Sample only triangles near the reviewed fit landmarks. Area weighting avoids
    # favoring a denser triangulation of the same surface.
    triangles = (mesh.triangles - center) / extent
    mask = np.linalg.norm(triangles.mean(axis=1), axis=1) <= .85
    indices = np.flatnonzero(mask & (mesh.area_faces > 0))
    if not len(indices):
        raise ValueError("La región no contiene caras utilizables.")
    rng = np.random.default_rng(seed)
    areas = mesh.area_faces[indices]
    faces = rng.choice(indices, size=3500, p=areas / areas.sum())
    uv = rng.random((3500, 2))
    uv[uv.sum(axis=1) > 1] = 1 - uv[uv.sum(axis=1) > 1]
    a, b, c = triangles[faces].transpose(1, 0, 2)
    return a + (b - a) * uv[:, :1] + (c - a) * uv[:, 1:], mesh.face_normals[faces]


def refine_anatomical_icp(donor, target, similarity, donor_fit, target_fit):
    """Estimate a bounded proper rigid correction using fit points and surfaces only."""
    center = target_fit.mean(axis=0)
    extent = np.linalg.norm(np.ptp(target_fit, axis=0))
    baseline = donor.copy()
    baseline.apply_transform(similarity)
    source, source_normals = _sample_region(baseline, center, extent, 2333)
    destination, target_normals = _sample_region(target, center, extent, 2334)
    moving_anchors = (trimesh.transform_points(donor_fit, similarity) - center) / extent
    fixed_anchors = (target_fit - center) / extent
    static_tree = cKDTree(destination)

    def correspondences(parameters):
        rotation = Rotation.from_rotvec(parameters[:3])
        moved = rotation.apply(source) + parameters[3:]
        normals = rotation.apply(source_normals)
        forward_distance, forward = static_tree.query(moved)
        reverse_distance, reverse = cKDTree(moved).query(destination)
        left = np.concatenate((np.arange(len(source)), reverse))
        right = np.concatenate((forward, np.arange(len(destination))))
        distance = np.concatenate((forward_distance, reverse_distance))
        dots = np.einsum("ij,ij->i", normals[left], target_normals[right])
        keep = (distance < .12) & (dots > .6)
        if np.count_nonzero(keep) < 50:
            return left[:0], right[:0], distance[:0]
        trimmed = keep & (distance <= np.quantile(distance[keep], .75))
        return left[trimmed], right[trimmed], distance[trimmed]

    parameters = np.zeros(6)
    steps = []
    for _ in range(12):
        left, right, distances = correspondences(parameters)
        if len(left) < 50:
            break
        weights = np.sqrt((1 / (1 + (distances / .035)**2)) / len(left))

        def residual(values):
            rotation = Rotation.from_rotvec(values[:3])
            surface = rotation.apply(source[left]) + values[3:] - destination[right]
            anchors = rotation.apply(moving_anchors) + values[3:] - fixed_anchors
            return np.concatenate(((surface * weights[:, None]).ravel(),
                                   (anchors / np.sqrt(len(anchors))).ravel()))

        bounds = np.array([.12, .12, .12, .05, .05, .05])
        updated = least_squares(residual, parameters, bounds=(-bounds, bounds)).x
        steps.append({"pairs": len(left), "median_surface_distance": float(np.median(distances))})
        change = np.linalg.norm(updated - parameters)
        parameters = updated
        if change < 1e-5:
            break

    rotation = Rotation.from_rotvec(parameters[:3]).as_matrix()
    correction = np.eye(4)
    correction[:3, :3] = rotation
    correction[:3, 3] = center - rotation @ center + extent * parameters[3:]
    return correction @ similarity, steps
