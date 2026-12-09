"""Extract conservative semantic surface patches from depth-tested multiview masks."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from math import pi
from pathlib import Path
import sys

import numpy as np
from PIL import Image
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aethryx_reference import SEE_THROUGH_COLORS, import_see_through_v2

CLASSES = ("face", "eyes", "hands", "hair", "accessories", "clothing", "neck")


def visible_votes(maps, labels, face_count):
    """Collect at most one vote per face per visible view."""
    counts = np.zeros((face_count, len(CLASSES) + 1), dtype=np.uint8)
    for ids, mask in zip(maps, labels, strict=True):
        if ids.shape != mask.shape or np.any((ids < -1) | (ids >= face_count)):
            raise ValueError("Invalid raster/label correspondence.")
        if np.any((mask < 0) | (mask > len(CLASSES))):
            raise ValueError("Invalid semantic label.")
        valid = (ids >= 0) & (mask > 0)
        ti = ids[valid]
        region = mask[valid]
        n = len(CLASSES) + 1
        tally = np.bincount(ti * n + region, minlength=face_count * n).reshape(-1, n)
        strongest = tally.argmax(axis=1)
        support = tally.max(axis=1)
        agreed = (support >= 2) & (support * 4 >= tally.sum(axis=1) * 3)
        counts[np.flatnonzero(agreed), strongest[agreed]] += 1
    return counts


def agreed_labels(counts, minimum):
    result = counts.argmax(axis=1)
    # An opposing class from any view vetoes extraction.
    return np.where((counts.max(axis=1) >= minimum) & ((counts > 0).sum(axis=1) == 1), result, 0)


def consensus(maps, labels, face_count):
    return agreed_labels(visible_votes(maps, labels, face_count), 2)


def summarize_patch_evidence(votes, seeds, chosen):
    """Report evidence coverage by label before and after adjacency growth."""
    conflicting = (votes > 0).sum(axis=1) > 1
    results = {}
    for index, name in enumerate(CLASSES, 1):
        supported = votes[:, index] > 0
        selected = chosen == index
        support_count = int(supported.sum())
        results[name] = {
            "faces_with_vote": support_count,
            "faces_with_conflicting_vote": int((supported & conflicting).sum()),
            "consensus_faces": int((seeds == index).sum()),
            "adjacency_added_faces": int((selected & (seeds == 0)).sum()),
            "selected_fraction_of_supported": int(selected.sum()) / support_count if support_count else None,
        }
    return results


def expand_supported_patches(seeds, support, adjacency, steps=3):
    """Grow only into faces with a compatible single-view vote and smooth adjacency."""
    labels = seeds.copy()
    source, destination = np.concatenate((adjacency, adjacency[:, ::-1])).T
    for _ in range(steps):
        source_labels = labels[source]
        matching = (source_labels > 0) & (labels[destination] == 0) & (source_labels == support[destination])
        added = destination[matching]
        if not len(added):
            break
        labels[added] = support[added]
    return labels


def label_pixels(raw_path, size):
    palette = np.asarray(import_see_through_v2(raw_path, size, include_eyes=True))
    mask = np.zeros(palette.shape[:2], dtype=np.uint8)
    for i, label in enumerate(CLASSES, 1):
        color = SEE_THROUGH_COLORS.get("body" if label == "neck" else label)
        if color is not None:
            mask[np.all(palette == color, axis=2)] = i
    return mask


def register_mask(mask, visible):
    """Bounded 2D silhouette fit for proposing patches, without anatomical anchors."""
    import cv2

    original = mask > 0

    def iou(candidate):
        fg = candidate > 0
        return float((visible & fg).sum() / max(1, (visible | fg).sum()))

    before = iou(mask)
    parameters = [1., 1., 0., 0.]
    if not original.any() or not visible.any():
        return mask, before, before, parameters
    mask_bounds = np.quantile(np.argwhere(original), [.01, .99], axis=0)
    mesh_bounds = np.quantile(np.argwhere(visible), [.01, .99], axis=0)
    scale = np.clip(np.ptp(mesh_bounds, axis=0) / np.maximum(np.ptp(mask_bounds, axis=0), 1), .75, 1.25)
    shift = np.clip(mesh_bounds.mean(axis=0) - scale * mask_bounds.mean(axis=0),
                    -np.array(mask.shape) * .15, np.array(mask.shape) * .15)
    matrix = np.array([[scale[1], 0, shift[1]], [0, scale[0], shift[0]]])
    transformed = cv2.warpAffine(mask, matrix, mask.shape[::-1], flags=cv2.INTER_NEAREST)
    after = iou(transformed)
    if after <= before:
        return mask, before, before, parameters
    return transformed, before, after, [*scale[::-1].tolist(), *shift[::-1].tolist()]


def reconstruct_hair_volume(obj, labels, aligned, native_rotation):
    """Test whether at least three silhouettes support a localized hair volume."""
    from skimage.measure import marching_cubes

    if aligned.sum() < 3:
        return None
    points = obj.reshape(-1, 3)
    lower, upper = points.min(axis=0), points.max(axis=0)
    # Limit the hypothesis to the upper 72% of the native body.
    lower[2] += .28 * (upper[2] - lower[2])
    extent = upper - lower
    pitch = max(extent) / 100
    axes = [np.arange(low - pitch, high + 2 * pitch, pitch) for low, high in zip(lower, upper)]
    support = np.zeros(tuple(map(len, axes)), dtype=np.uint8)
    x, y, z = np.meshgrid(*axes, indexing="ij", sparse=True)
    scale = 1 / np.tan(np.deg2rad(20))
    for mask, use, (horizontal, depth) in zip(
        labels, aligned, ((-y, 1.5-x), (x, 1.5-y), (y, 1.5+x), (x, 1.5+y)), strict=True,
    ):
        if not use:
            continue
        h, w = mask.shape
        u = np.floor((1 + (horizontal * scale * w / h) / depth) * w / 2).astype(int)
        v = np.floor((1 - z * scale / depth) * h / 2).astype(int)
        valid = (depth > .1) & (u >= 0) & (u < w) & (v >= 0) & (v < h)
        support += valid & (mask[v.clip(0, h - 1), u.clip(0, w - 1)] == CLASSES.index("hair") + 1)
    interior = support >= 3
    if not interior.any():
        return None
    # Pad the spatial hypothesis to close the extracted test volume.
    vertices, triangles, _, _ = marching_cubes(np.pad(interior, 1), .5, spacing=(pitch,) * 3)
    vertices += np.array([axis[0] for axis in axes]) - pitch
    volume = trimesh.Trimesh(vertices=trimesh.transform_points(vertices, native_rotation), faces=triangles)
    volume.fix_normals()
    return volume


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("native", type=Path)
    cli.add_argument("raster", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("masks", type=Path, nargs=4, help="Right, back, left, front")
    cli.add_argument("--hair-volume", action="store_true", help="Export an untextured silhouette hypothesis.")
    cli.add_argument("--grow-patches", action="store_true", help="Expand seeds within supported smooth surfaces.")
    args = cli.parse_args()
    source_hash = sha256(args.native.read_bytes()).hexdigest()
    scene = trimesh.load(args.native, force="scene", process=False)
    (node,) = scene.graph.nodes_geometry
    transform, key = scene.graph[node]
    mesh = scene.geometry[key]
    rotation = trimesh.transformations.rotation_matrix
    world = rotation(pi, (0, 1, 0)) @ rotation(-pi / 2, (1, 0, 0))
    with np.load(args.raster, allow_pickle=False) as raster:
        obj = raster["triangles"]
        faces = raster["face_ids"]
    reference = trimesh.transform_points(obj.reshape(-1, 3), world).reshape(-1, 3, 3)
    current = trimesh.transform_points(mesh.vertices, transform)[mesh.faces]
    if reference.shape != current.shape or not np.allclose(reference, current, rtol=0, atol=2e-7):
        raise ValueError("OBJ triangle order or position differs from the native GLB.")
    if faces.shape[0] != 4:
        raise ValueError("Expected four ordered raster views.")
    size = faces.shape[2], faces.shape[1]
    labels = [label_pixels(path, size) for path in args.masks]
    registrations = [register_mask(mask, ids >= 0) for ids, mask in zip(faces, labels, strict=True)]
    labels = [entry[0] for entry in registrations]
    aligned = np.array([entry[2] >= .55 for entry in registrations])
    votes = visible_votes(faces[aligned], [mask for mask, keep in zip(labels, aligned) if keep], len(mesh.faces))
    seeds = agreed_labels(votes, 2)
    chosen = seeds
    seed_count = int(np.count_nonzero(seeds))
    if args.grow_patches:
        vertices, inverse = np.unique(np.asarray(mesh.vertices), axis=0, return_inverse=True)
        welded = trimesh.Trimesh(vertices=vertices, faces=inverse[mesh.faces], process=False)
        smooth = welded.face_adjacency[welded.face_adjacency_angles <= np.deg2rad(25)]
        chosen = expand_supported_patches(chosen, agreed_labels(votes, 1), smooth)
    args.output.mkdir(exist_ok=False)
    stats = {}
    colors = np.array([(0, 0, 0), *(SEE_THROUGH_COLORS.get("body" if k == "neck" else k, (255, 60, 0)) for k in CLASSES)], dtype=np.uint8)
    for i, (ids, mask) in enumerate(zip(faces, labels, strict=True)):
        visible = ids >= 0
        projected = np.where(visible, chosen[np.maximum(ids, 0)], 0)
        pair = np.concatenate((colors[mask], colors[projected]), axis=1)
        Image.fromarray(pair).save(args.output / f"semantic-{i}.png")
        _, before, after, parameters = registrations[i]
        stats[str(i)] = {"foreground_iou_raw": before, "foreground_iou": after,
                         "fit_scale_and_offset": parameters, "used": bool(aligned[i])}
    # Native atlas and transforms are kept. These are open review patches.
    counts = {"unresolved": int(np.count_nonzero(chosen == 0))}
    for i, name in enumerate(CLASSES, 1):
        indices = np.flatnonzero(chosen == i)
        counts[name] = len(indices)
        if not len(indices):
            continue
        patch = mesh.submesh([indices], append=True, repair=False)
        target = trimesh.Scene()
        target.add_geometry(patch, node_name=name, transform=transform)
        payload = target.export(file_type="glb")
        from io import BytesIO
        reopened = trimesh.load(BytesIO(payload), file_type="glb", force="scene", process=False)
        (reopened_node,) = reopened.graph.nodes_geometry
        patch_transform, patch_key = reopened.graph[reopened_node]
        exported = reopened.geometry[patch_key]
        if not (np.array_equal(patch.faces, exported.faces)
                and np.allclose(patch.vertices, exported.vertices, rtol=0, atol=2e-7)
                and np.allclose(patch.visual.uv, exported.visual.uv, rtol=0, atol=2e-7)
                and np.array_equal(transform, patch_transform)
                and np.array_equal(np.asarray(mesh.visual.material.baseColorTexture),
                                   np.asarray(exported.visual.material.baseColorTexture))):
            raise ValueError("A review patch changed its geometry, UV, albedo or transform.")
        with (args.output / f"{name}.glb").open("xb") as stream:
            stream.write(payload)
    hair_faces = None
    if args.hair_volume:
        volume = reconstruct_hair_volume(obj, labels, aligned, world)
        if volume is not None:
            with (args.output / "hair-silhouette-hypothesis.glb").open("xb") as stream:
                stream.write(volume.export(file_type="glb"))
            hair_faces = len(volume.faces)
    with (args.output / "summary.json").open("x", encoding="utf-8") as stream:
        json.dump({"source_sha256": source_hash, "faces": counts, "views": stats,
                   "evidence_by_class": summarize_patch_evidence(votes, seeds, chosen),
                   "hair_hypothesis_faces": hair_faces, "seed_faces": seed_count}, stream, indent=2)


if __name__ == "__main__":
    main()
