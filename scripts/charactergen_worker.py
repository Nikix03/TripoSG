"""Apply the local allocator budget inside the private CharacterGen process."""

import json
import os
from pathlib import Path
import runpy
import sys


if __name__ == "__main__":
    source = Path(sys.argv[1]).resolve()
    sys.argv = [str(source), *sys.argv[2:]]
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from aethryx_adaptive import configure_cuda_worker, configure_worker_cpu

    import torch

    configure_worker_cpu(torch)
    budget = configure_cuda_worker(torch, "cuda")
    print("AETHRYX allocator", json.dumps(budget), flush=True)
    floor = int(os.environ["AETHRYX_CHARACTERGEN_ALLOCATOR_FLOOR_MIB"])
    if budget["allocator_ceiling_mib"] < floor:
        raise MemoryError("El allocator CharacterGen quedó debajo del mínimo de la etapa tras inicializar CUDA.")
    sys.path.insert(0, str(source.parent))
    runpy.run_path(str(source), run_name="__main__")
