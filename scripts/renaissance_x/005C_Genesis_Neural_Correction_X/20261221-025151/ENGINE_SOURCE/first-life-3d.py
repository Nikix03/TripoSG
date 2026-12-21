import argparse
import json
import os
from pathlib import Path
import sys
import time

import psutil
from PIL import Image

experiment = Path(__file__).resolve().parents[2]
os.environ["HF_HOME"] = str(experiment / "hf_cache")
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

parser = argparse.ArgumentParser()
parser.add_argument("views", type=Path)
parser.add_argument("output", type=Path)
parser.add_argument("--back-project", action="store_true")
args = parser.parse_args()
images = [Image.open(experiment / args.views / f"view-{index:02}.png").convert("RGBA")
          for index in (1, 3, 0, 2)]
output = experiment / args.output
output.mkdir(parents=True, exist_ok=True)
os.chdir(experiment / "source" / "3D_Stage")
sys.path.insert(0, os.getcwd())

import torch
from webui import Inference_API

torch.set_num_threads(4)
start = time.perf_counter()
torch.cuda.reset_peak_memory_stats()
print("Available RAM bytes", psutil.virtual_memory().available, "CUDA free/total bytes", torch.cuda.mem_get_info(), flush=True)
try:
    engine = Inference_API(experiment_mode=True)
    engine.process_images(*images, args.back_project, output_dir=output)
finally:
    metrics = dict(total_seconds=time.perf_counter()-start, back_projection=args.back_project,
                   peak_cuda_allocated_bytes=torch.cuda.max_memory_allocated(),
                   peak_cuda_reserved_bytes=torch.cuda.max_memory_reserved(),
                   peak_process_rss_bytes=psutil.Process().memory_info().peak_wset,
                   ram_available_at_end_bytes=psutil.virtual_memory().available)
    (output / "metrics.json").write_text(json.dumps(metrics, indent=2))
    print(metrics, flush=True)
