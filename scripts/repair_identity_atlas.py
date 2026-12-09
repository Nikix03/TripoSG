"""Make a localized appearance variant from reviewed native-atlas masks."""
from argparse import ArgumentParser
from io import BytesIO
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
from PIL import Image
import trimesh


def tint_atlas(image, edits, max_fraction=.01):
    """Adjust chroma in disjoint, explicitly reviewed masks, preserving alpha and untouched pixels."""
    output = np.array(image.convert("RGBA"))
    occupied = np.zeros(output.shape[:2], dtype=bool)
    for mask_image, rgb in edits:
        if mask_image.size != image.size or mask_image.mode != "L":
            raise ValueError("Every mask must be an L image matching the atlas.")
        weights = np.asarray(mask_image)
        selected = weights > 0
        if not selected.any() or np.any(occupied & selected):
            raise ValueError("Masks must be nonempty and disjoint.")
        occupied |= selected
        if occupied.mean() > max_fraction:
            raise ValueError("Edits exceed the localized atlas budget.")
        pixels = output[selected, :3].astype(np.float32)
        color = np.asarray(rgb, dtype=np.float32)
        if color.shape != (3,) or not np.all(np.isfinite(color) & (color >= 0) & (color <= 255)):
            raise ValueError("Expected an RGB color in the range 0–255.")
        luma = np.array([.2126, .7152, .0722], dtype=np.float32)
        target = (pixels @ luma)[:, None] + color - color @ luma
        alpha = weights[selected, None] / 255
        output[selected, :3] = np.rint(np.clip(pixels * (1-alpha) + target * alpha, 0, 255))
    return Image.fromarray(output), int(occupied.sum())


def export_variant(source, destination, masks):
    scene = trimesh.load(source, force="scene", process=False)
    (node,) = scene.graph.nodes_geometry
    transform, name = scene.graph[node]
    mesh = scene.geometry[name]
    material = mesh.visual.material
    atlas = material.baseColorTexture
    if atlas is None or mesh.visual.uv is None:
        raise ValueError("A native Base Color atlas and UV are required.")
    material.baseColorTexture, pixels = tint_atlas(atlas, masks)
    payload = scene.export(file_type="glb")
    reopened = trimesh.load(BytesIO(payload), file_type="glb", force="scene", process=False)
    (new_node,) = reopened.graph.nodes_geometry
    exported_transform, exported_name = reopened.graph[new_node]
    exported = reopened.geometry[exported_name]
    if not (np.array_equal(mesh.faces, exported.faces)
            and np.allclose(mesh.vertices, exported.vertices, rtol=0, atol=2e-7)
            and np.allclose(mesh.visual.uv, exported.visual.uv, rtol=0, atol=2e-7)
            and np.array_equal(transform, exported_transform)
            and np.array_equal(np.asarray(material.baseColorTexture),
                               np.asarray(exported.visual.material.baseColorTexture))):
        raise ValueError("Variant failed the geometry, UV, transform or image round-trip.")
    destination = Path(destination)
    stream = NamedTemporaryFile(dir=destination.parent, prefix=".atlas-", delete=False)
    temporary = Path(stream.name)
    try:
        with stream:
            stream.write(payload)
        os.link(temporary, destination)
    finally:
        temporary.unlink()
    return pixels


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--edit", nargs=4, action="append", metavar=("MASK", "R", "G", "B"), required=True)
    args = parser.parse_args()
    masks = []
    for path, *channels in args.edit:
        with Image.open(path) as mask:
            masks.append((mask.copy(), [int(channel) for channel in channels]))
    print(f"Reviewed atlas texels: {export_variant(args.source, args.destination, masks)}")


if __name__ == "__main__":
    main()
