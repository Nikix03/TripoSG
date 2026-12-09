"""Run local, isolated InstantMesh view synthesis or NeRF reconstruction."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
from PIL import Image


def synthesize(args, torch):
    from diffusers import DiffusionPipeline, EulerAncestralDiscreteScheduler

    zero = args.weights / "zero123"
    pipeline = DiffusionPipeline.from_pretrained(
        str(zero), custom_pipeline=str((args.source / "zero123plus").resolve()),
        local_files_only=True, torch_dtype=torch.float16,
    )
    pipeline.scheduler = EulerAncestralDiscreteScheduler.from_config(
        pipeline.scheduler.config, timestep_spacing="trailing",
    )
    checkpoint = args.weights / "instantmesh" / "diffusion_pytorch_model.bin"
    pipeline.unet.load_state_dict(torch.load(checkpoint, map_location="cpu", weights_only=True))
    pipeline.to("cuda")
    with Image.open(args.input) as original:
        image = original.convert("RGBA")
    with torch.inference_mode():
        views = pipeline(image, num_inference_steps=args.steps,
                         generator=torch.Generator("cuda").manual_seed(args.seed)).images[0]
    if views.size != (640, 960):
        raise ValueError(f"Unexpected Zero123++ tile size: {views.size}")
    with args.output.open("xb") as stream:
        views.save(stream, format="PNG")
    return {"views": 6, "steps": args.steps, "seed": args.seed, "precision": "float16"}


def _texture_visual(vertices, faces, uv, uv_faces, texture):
    import trimesh

    # glTF uses one index for position and UV, so duplicate position/UV pairs at seams.
    pairs, indices = np.unique(np.column_stack((faces.ravel(), uv_faces.ravel())),
                               axis=0, return_inverse=True)
    pixels = np.rint(np.clip(texture, 0, 1) * 255).astype(np.uint8)
    atlas = Image.fromarray(np.ascontiguousarray(pixels[::-1]))
    material = trimesh.visual.material.PBRMaterial(baseColorTexture=atlas, metallicFactor=0)
    visual = trimesh.visual.TextureVisuals(uv=uv[pairs[:, 1]], material=material)
    return vertices[pairs[:, 0]], indices.reshape(-1, 3), visual


def _extract_extended_floor(model, planes, resolution, threshold, samples, torch):
    """Evaluate additional field samples below the original floor at unchanged spacing."""
    import mcubes

    synthesizer = model.synthesizer
    minimum = synthesizer.rendering_kwargs["sampler_bbox_min"]
    maximum = synthesizer.rendering_kwargs["sampler_bbox_max"]
    spacing = (maximum - minimum) / (resolution - 1)
    axis = torch.linspace(minimum, maximum, resolution, device=planes.device)
    lower = minimum - spacing * torch.arange(samples, 0, -1, device=planes.device)
    points = torch.stack(torch.meshgrid(axis, axis, lower, indexing="ij"), dim=-1)
    extra = synthesizer.forward_points(planes, points.reshape(1, -1, 3))["sigma"]
    field = synthesizer.forward_grid(planes, grid_size=resolution)["sigma"]
    density = torch.cat((extra.reshape(1, resolution, resolution, samples, 1), field), dim=3)
    vertices, faces = mcubes.marching_cubes(density[0, ..., 0].cpu().numpy(), threshold)
    vertices = vertices * spacing + [minimum, minimum, minimum - samples * spacing]
    if len(vertices) == 0:
        return vertices, faces, np.empty((0, 3), dtype=np.uint8)
    positions = torch.as_tensor(vertices, dtype=torch.float32, device=planes.device).unsqueeze(0)
    rgb = synthesizer.forward_points(planes, positions)["rgb"][0].cpu().numpy()
    return vertices, faces, (np.clip(rgb, 0, 1) * 255).astype(np.uint8)


def reconstruct(args, torch):
    from einops import rearrange
    from omegaconf import OmegaConf
    import trimesh
    from src.utils.camera_util import get_zero123plus_input_cameras
    from src.utils.train_util import instantiate_from_config

    config = OmegaConf.load(args.source / "configs" / "instant-nerf-base.yaml")
    config.model_config.params.encoder_model_name = str(args.weights / "dino")
    model = instantiate_from_config(config.model_config)
    checkpoint = args.weights / "instantmesh" / "instant_nerf_base.ckpt"
    state = torch.load(checkpoint, map_location="cpu", weights_only=True)["state_dict"]
    prefix = "lrm_generator."
    model.load_state_dict({key.removeprefix(prefix): value for key, value in state.items()
                           if key.startswith(prefix)}, strict=True)
    del state
    model.eval().to("cuda")
    with Image.open(args.input) as contact_sheet:
        if contact_sheet.size != (640, 960):
            raise ValueError("Expected the 640 × 960 Zero123++ contact sheet.")
        rgb = np.asarray(contact_sheet.convert("RGB"), dtype=np.float32) / 255
    tiles = rearrange(rgb, "(row h) (col w) c -> 1 (row col) c h w", row=3, col=2)
    images = torch.from_numpy(np.ascontiguousarray(tiles)).to("cuda")
    cameras = get_zero123plus_input_cameras(batch_size=1, radius=4.0).to("cuda")
    with torch.inference_mode():
        planes = model.forward_planes(images, cameras)
        if args.lower_samples:
            result = _extract_extended_floor(model, planes, args.resolution,
                                             config.infer_config.mesh_threshold, args.lower_samples, torch)
        else:
            result = model.extract_mesh(
                planes, mesh_resolution=args.resolution, mesh_threshold=config.infer_config.mesh_threshold,
                use_texture_map=args.atlas, texture_resolution=1024,
            )
    if args.atlas:
        vertices, faces, uv, uv_faces, texture = (item.detach().cpu().numpy() for item in result)
        texture = texture.transpose(1, 2, 0)
        if not np.isfinite(uv).all() or not np.isfinite(texture).all():
            raise ValueError("InstantMesh returned invalid UV or atlas values.")
    else:
        vertices, faces, colors = result
    if not len(faces) or not np.isfinite(vertices).all():
        raise ValueError("InstantMesh returned empty or invalid geometry.")
    # InstantMesh cameras use +X front and Z up. Studio uses +Z front and Y up.
    vertices = vertices[:, [1, 2, 0]]
    closed = bool(trimesh.Trimesh(vertices=vertices, faces=faces, process=False).is_watertight)
    if args.atlas:
        vertices, faces, visual = _texture_visual(vertices, faces, uv, uv_faces, texture)
    else:
        visual = trimesh.visual.ColorVisuals(vertex_colors=colors)
    mesh = trimesh.Trimesh(vertices=vertices, faces=faces, visual=visual, process=False)
    with args.output.open("xb") as stream:
        stream.write(mesh.export(file_type="glb"))
    return {"faces": len(faces), "vertices": len(vertices), "resolution": args.resolution,
            "watertight_before_uv_seams": closed, "precision": "float32", "lower_samples": args.lower_samples,
            "appearance": "atlas_1024" if args.atlas else "vertex_colors"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("views", "mesh"))
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--weights", required=True, type=Path)
    parser.add_argument("--steps", type=int, default=30, choices=range(1, 151), metavar="1–150")
    parser.add_argument("--seed", type=int, default=2333)
    parser.add_argument("--resolution", type=int, default=128, choices=(96, 128, 192, 256))
    parser.add_argument("--atlas", action="store_true", help="Bake a UV atlas with xatlas and nvdiffrast.")
    parser.add_argument("--lower-samples", type=int, default=0, choices=range(17), metavar="0–16",
                        help="Experimental extra Z-up samples below the standard floor.")
    args = parser.parse_args()
    extension = ".png" if args.stage == "views" else ".glb"
    if args.output.suffix.lower() != extension or args.output.exists():
        parser.error(f"Choose a new {extension} output.")
    if not args.input.is_file() or not (args.source / "configs" / "instant-nerf-base.yaml").is_file():
        parser.error("The input image and a local InstantMesh checkout are required.")
    if args.atlas and args.stage != "mesh":
        parser.error("--atlas applies to reconstruction.")
    if args.lower_samples and (args.stage != "mesh" or args.atlas):
        parser.error("--lower-samples requires vertex-color reconstruction.")
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
    os.environ.setdefault("HF_MODULES_CACHE", str(args.output.resolve().parent / ".instantmesh-modules"))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    sys.path.insert(0, str(args.source.resolve()))
    from aethryx_adaptive import configure_cuda_worker, configure_worker_cpu
    import torch

    if not torch.cuda.is_available():
        parser.error("InstantMesh requires CUDA.")
    configure_worker_cpu(torch)
    limits = configure_cuda_worker(torch, "cuda")
    torch.manual_seed(args.seed)
    torch.cuda.reset_peak_memory_stats()
    start = perf_counter()
    operation = synthesize if args.stage == "views" else reconstruct
    result = operation(args, torch)
    torch.cuda.synchronize()
    print(json.dumps({**result, "stage": args.stage, "device": torch.cuda.get_device_name(),
                      "input_sha256": hashlib.sha256(args.input.read_bytes()).hexdigest(),
                      "elapsed_seconds": perf_counter() - start, "allocator": limits,
                      "peak_allocated_mib": torch.cuda.max_memory_allocated() / 2**20,
                      "peak_reserved_mib": torch.cuda.max_memory_reserved() / 2**20}))


if __name__ == "__main__":
    main()
