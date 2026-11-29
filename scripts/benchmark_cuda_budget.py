"""Probe a CUDA allocator budget in an isolated process without loading production weights."""

import argparse
import json
from time import perf_counter


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("budget_gib", type=float)
    parser.add_argument("--reserve-gib", type=float, default=1.)
    args = parser.parse_args()
    import torch
    from aethryx_adaptive import configure_cuda_worker

    start = perf_counter()
    device = torch.device("cuda", 0)
    limits = configure_cuda_worker(torch, device, budget_gib=args.budget_gib,
                                   reserve_gib=args.reserve_gib)
    sample = torch.ones(1024**2, device=device)
    if sample.sum().item() != sample.numel():
        raise RuntimeError("Unexpected calculation result")
    rejected = False
    try:
        oversized = torch.empty((limits["allocator_ceiling_mib"] + 16) * 1024**2,
                                dtype=torch.uint8, device=device)
    except torch.cuda.OutOfMemoryError:
        rejected = True
    else:
        del oversized
    recovered = torch.square(sample[:4]).sum().item() == 4
    print(json.dumps({**limits, "device": torch.cuda.get_device_name(device),
                      "mode": "allocator_simulation_on_detected_gpu",
                      "oversized_allocation_rejected": rejected, "calculation_recovered": recovered,
                      "seconds": perf_counter() - start}))
    return 0 if rejected and recovered else 1


if __name__ == "__main__":
    raise SystemExit(main())
