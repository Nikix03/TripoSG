"""Export an untextured Hunyuan3D-2mini shape using local code and safetensors."""

import argparse
import json
import os
from pathlib import Path
import sys
from time import perf_counter

from PIL import Image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Reviewed RGBA reference.")
    parser.add_argument("output", type=Path)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--weights", required=True, type=Path)
    parser.add_argument("--steps", type=int, default=8, choices=range(1, 51), metavar="1–50")
    parser.add_argument("--seed", type=int, default=2333)
    parser.add_argument("--resolution", type=int, default=128, choices=(96, 128, 192, 256))
    parser.add_argument("--precision", choices=("float16", "float32"), default="float16",
                        help="Inference precision. Both modes use the same FP16 weight snapshot.")
    parser.add_argument("--decoder-precision", choices=("float16", "float32"),
                        help="Compare the decoder separately from diffusion on matching latents.")
    parser.add_argument("--latent-cache", type=Path,
                        help="Optional local safetensors cache for control experiments.")
    parser.add_argument("--raw-grid", type=Path, help="Optional local NPY field before surface extraction.")
    parser.add_argument("--staged-load", action="store_true",
                        help="Move each initialized submodel to CUDA before reading the next.")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".glb" or args.output.exists():
        parser.error("Choose a new GLB output.")
    subfolder = "hunyuan3d-dit-v2-mini-turbo"
    model = args.weights / subfolder
    if not (args.source / "hy3dgen" / "shapegen" / "pipelines.py").is_file() or not all(
        (model / name).is_file() for name in ("config.yaml", "model.fp16.safetensors")
    ):
        parser.error("Provide a local Hunyuan3D-2 checkout and the mini turbo FP16 snapshot.")
    with Image.open(args.input) as reference:
        image = reference.convert("RGBA")
    if image.getchannel("A").getextrema() != (0, 255):
        parser.error("The reference needs a reviewed foreground alpha mask.")

    sys.path[:0] = [str(args.source.resolve()), str(Path(__file__).resolve().parents[1])]
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
    import torch
    from aethryx_adaptive import configure_cuda_worker, configure_worker_cpu
    from aethryx_geometry_recovery import sha256_file
    from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline
    from hy3dgen.shapegen.pipelines import export_to_trimesh

    if not torch.cuda.is_available():
        parser.error("Hunyuan3D-2mini requires CUDA in this runner.")
    configure_worker_cpu(torch)
    limits = configure_cuda_worker(torch, "cuda")
    torch.cuda.reset_peak_memory_stats()
    start = perf_counter()
    dtype = getattr(torch, args.precision)
    if args.staged_load:
        pipeline = load_staged(Hunyuan3DDiTFlowMatchingPipeline, model, dtype)
    else:
        pipeline = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(
            str(args.weights.resolve()), subfolder=subfolder,
            device="cuda", dtype=dtype, use_safetensors=True,
        )
    loaded = perf_counter()
    input_sha256 = sha256_file(args.input)
    sampling = dict(image=image, num_inference_steps=args.steps, guidance_scale=5.0,
                    generator=torch.Generator(device="cuda").manual_seed(args.seed))
    decode = dict(bounds=1.01, mc_level=0.0, num_chunks=8000, octree_resolution=args.resolution)
    latent_seconds = None
    with torch.inference_mode():
        if args.decoder_precision or args.latent_cache or args.raw_grid:
            latents = diagnostic_latents(pipeline, sampling, args, input_sha256, torch)
            torch.cuda.synchronize()
            latent_seconds = perf_counter() - loaded
            decoder_dtype = getattr(torch, args.decoder_precision or args.precision)
            pipeline.model.to("cpu")
            pipeline.conditioner.to("cpu")
            pipeline.vae.to(dtype=decoder_dtype)
            decoded = pipeline.vae(1. / pipeline.vae.scale_factor * latents.to(decoder_dtype))
            grid = pipeline.vae.volume_decoder(decoded, pipeline.vae.geo_decoder, **decode)
            if not torch.isfinite(grid).all():
                raise ValueError("The diagnostic field contains invalid values.")
            if args.raw_grid:
                import numpy as np
                with args.raw_grid.open("xb") as stream:
                    np.save(stream, grid.cpu().numpy(), allow_pickle=False)
            mesh = export_to_trimesh(pipeline.vae.surface_extractor(grid, **decode))[0]
        else:
            mesh = pipeline(**sampling, octree_resolution=args.resolution, num_chunks=8000)[0]
    if mesh is None or not len(mesh.faces):
        raise ValueError("Hunyuan3D-2mini returned empty geometry.")
    with args.output.open("xb") as stream:
        stream.write(mesh.export(file_type="glb"))
    torch.cuda.synchronize()
    print(json.dumps({
        "device": torch.cuda.get_device_name(), "input_sha256": input_sha256,
        "load_seconds": loaded - start, "total_seconds": perf_counter() - start,
        "faces": len(mesh.faces), "vertices": len(mesh.vertices),
        "watertight": bool(mesh.is_watertight), "seed": args.seed, "steps": args.steps,
        "octree": args.resolution, "dtype": args.precision, "allocator": limits,
        "decoder_dtype": args.decoder_precision or args.precision, "latent_seconds": latent_seconds,
        "staged_load": args.staged_load,
        "peak_allocated_mib": torch.cuda.max_memory_allocated() / 2**20,
        "peak_reserved_mib": torch.cuda.max_memory_reserved() / 2**20,
        "axes": "native",
    }))


def load_staged(pipeline_class, model, dtype):
    import yaml
    from safetensors import safe_open
    from hy3dgen.shapegen.pipelines import instantiate_from_config

    config = yaml.safe_load((model / "config.yaml").read_text(encoding="utf-8"))
    modules = {}
    with safe_open(model / "model.fp16.safetensors", framework="pt", device="cpu") as checkpoint:
        keys = checkpoint.keys()
        for role in ("model", "vae", "conditioner"):
            print(f"Loading {role}...", flush=True)
            module = instantiate_from_config(config[role])
            prefix = role + "."
            values = {key[len(prefix):]: checkpoint.get_tensor(key) for key in keys if key.startswith(prefix)}
            if values or role != "conditioner":
                module.load_state_dict(values, strict=role != "vae")
            del values
            modules[role] = module.to(device="cuda", dtype=dtype)
    return pipeline_class(**modules,
                          image_processor=instantiate_from_config(config["image_processor"]),
                          scheduler=instantiate_from_config(config["scheduler"]), device="cuda", dtype=dtype)


def diagnostic_latents(pipeline, sampling, args, input_sha256, torch):
    from safetensors import safe_open
    from safetensors.torch import save
    from aethryx_geometry_recovery import sha256_file

    path = args.latent_cache
    if path is not None:
        snapshot = args.weights / "hunyuan3d-dit-v2-mini-turbo"
        metadata = {"input_sha256": input_sha256, "seed": str(args.seed), "steps": str(args.steps),
                    "guidance_scale": "5.0", "precision": args.precision,
                    "config_sha256": sha256_file(snapshot / "config.yaml"),
                    "weights_sha256": sha256_file(snapshot / "model.fp16.safetensors"),
                    "pipeline_sha256": sha256_file(args.source / "hy3dgen/shapegen/pipelines.py")}
        if path.exists():
            with safe_open(path, framework="pt", device="cpu") as cache:
                if cache.metadata() != metadata:
                    raise ValueError("The cached latents belong to a different experiment.")
                latents = cache.get_tensor("latents")
            if latents.dtype != getattr(torch, args.precision) or not torch.isfinite(latents).all():
                raise ValueError("The cached latents contain invalid values.")
            return latents.to("cuda")
    latents = pipeline(**sampling, output_type="latent")
    if path is not None:
        with path.open("xb") as stream:
            stream.write(save({"latents": latents.detach().cpu().contiguous()}, metadata=metadata))
    return latents


if __name__ == "__main__":
    main()
