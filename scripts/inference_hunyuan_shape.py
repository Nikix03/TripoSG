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

    if not torch.cuda.is_available():
        parser.error("Hunyuan3D-2mini requires CUDA in this runner.")
    configure_worker_cpu(torch)
    limits = configure_cuda_worker(torch, "cuda")
    torch.cuda.reset_peak_memory_stats()
    start = perf_counter()
    pipeline = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(
        str(args.weights.resolve()), subfolder=subfolder,
        device="cuda", dtype=torch.float16, use_safetensors=True,
    )
    loaded = perf_counter()
    with torch.inference_mode():
        mesh = pipeline(
            image=image, num_inference_steps=args.steps, guidance_scale=5.0,
            octree_resolution=args.resolution, num_chunks=8000,
            generator=torch.Generator(device="cuda").manual_seed(args.seed),
        )[0]
    if mesh is None or not len(mesh.faces):
        raise ValueError("Hunyuan3D-2mini returned empty geometry.")
    with args.output.open("xb") as stream:
        stream.write(mesh.export(file_type="glb"))
    torch.cuda.synchronize()
    print(json.dumps({
        "device": torch.cuda.get_device_name(), "input_sha256": sha256_file(args.input),
        "load_seconds": loaded - start, "total_seconds": perf_counter() - start,
        "faces": len(mesh.faces), "vertices": len(mesh.vertices),
        "watertight": bool(mesh.is_watertight), "seed": args.seed, "steps": args.steps,
        "octree": args.resolution, "dtype": "float16", "allocator": limits,
        "peak_allocated_mib": torch.cuda.max_memory_allocated() / 2**20,
        "peak_reserved_mib": torch.cuda.max_memory_reserved() / 2**20,
        "axes": "native",
    }))


if __name__ == "__main__":
    main()
