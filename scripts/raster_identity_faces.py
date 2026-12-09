"""Rasterize native CharacterGen OBJ faces under the upstream reprojection cameras."""
import argparse
from pathlib import Path

import numpy as np
import trimesh


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("obj", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--width", type=int, default=512)
    parser.add_argument("--height", type=int, default=768)
    args = parser.parse_args()
    if not (1 <= args.width <= 2048 and 1 <= args.height <= 2048):
        parser.error("Raster dimensions must be between 1 and 2048.")

    import nvdiffrast.torch as dr
    import torch

    mesh = trimesh.load(args.obj, force="mesh", process=False)
    faces = torch.as_tensor(mesh.faces, dtype=torch.int32, device="cuda").contiguous()
    vertices = torch.as_tensor(mesh.vertices, dtype=torch.float32, device="cuda")
    x, y, z = vertices.T
    scale = 1 / np.tan(np.deg2rad(20))
    near, far = .1, 1000
    ctx = dr.RasterizeCudaContext()
    maps = []
    # Saved synthesis order: right, back, left, front.
    with torch.inference_mode():
        for horizontal, depth in ((-y, 1.5-x), (x, 1.5-y), (y, 1.5+x), (x, 1.5+y)):
            clip = torch.stack((horizontal * scale * args.width / args.height, -z * scale,
                                ((far+near)*depth - 2*far*near)/(far-near), depth), dim=-1)
            raster, _ = dr.rasterize(ctx, clip[None].contiguous(), faces, (args.height, args.width))
            # The upstream projection inverts clip Y before matching image rows.
            maps.append((raster[0, :, :, 3].cpu().numpy().astype(np.int32) - 1))
    with args.output.open("xb") as stream:
        np.savez_compressed(stream, face_ids=maps, triangles=mesh.vertices[mesh.faces])


if __name__ == "__main__":
    main()
