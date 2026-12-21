import argparse
import json
import os
from pathlib import Path
import time

import psutil
from PIL import Image

experiment = Path(__file__).resolve().parents[2]
os.environ["HF_HOME"] = str(experiment / "hf_cache")
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
parser = argparse.ArgumentParser()
parser.add_argument("output", type=Path)
parser.add_argument("--steps", type=int, default=40)
parser.add_argument("--seed", type=int, default=2333)
parser.add_argument("--input", type=Path, default=experiment / "inputs" / "nikifinal.png")
args = parser.parse_args()
args.input = args.input.resolve()
os.chdir(experiment / "source" / "2D_Stage")

import sys
sys.path.insert(0, os.getcwd())
import webui as stage
import numpy as np
import torch
from diffusers.models.attention_processor import AttnProcessor2_0
from tuneavideo.models.refunet import ReferenceOnlyAttnProc
from tuneavideo.models.transformer_mv2d import MVAttnProcessor

output = experiment / args.output
output.mkdir(parents=True, exist_ok=True)
config = stage.OmegaConf.load("configs/infer.sd2-community.local.yaml")
start = time.perf_counter()
print("Available RAM bytes", psutil.virtual_memory().available, "CUDA free/total bytes", torch.cuda.mem_get_info())
print("Settings", args.seed, args.steps, "512x768 x4", "FP16 sequential CPU/CUDA", flush=True)
torch.set_num_threads(4)
torch.cuda.reset_peak_memory_stats()
stage.data_type_float = torch.float16
device = torch.device("cuda")
dtype = torch.float16

image = Image.open(args.input).convert("RGBA")
alpha_min, alpha_max = image.getchannel("A").getextrema()
if alpha_max == 0:
    raise ValueError("La referencia es completamente transparente.")
if alpha_min < 255:
    segmentation = "reference_alpha"
else:
    segmenter = stage.rm_bg_api(force_cpu=True, segmenter_path=config.segmenter_path)
    image = segmenter.remove_background([np.array(image)], 0.1, 0.9)[0]
    del segmenter
    segmentation = "isnet_cpu"
print("Segmentation", segmentation, flush=True)
image.save(output / "source-segmented.png")

print("Loading SD2 encoders and VAE", flush=True)
base = config.pretrained_model_path
tokenizer = stage.CLIPTokenizer.from_pretrained(base, subfolder="tokenizer", local_files_only=True)
text_encoder = stage.CLIPTextModel.from_pretrained(base, subfolder="text_encoder", torch_dtype=dtype, low_cpu_mem_usage=True, local_files_only=True)
image_encoder = stage.CLIPVisionModelWithProjection.from_pretrained(config.image_encoder_path, torch_dtype=dtype, low_cpu_mem_usage=True, local_files_only=True)
vae = stage.AutoencoderKL.from_pretrained(base, subfolder="vae", torch_dtype=dtype, local_files_only=True)

unets = []
for cls, filename in ((stage.UNetMV2DConditionModel, "pytorch_model.bin"), (stage.UNetMV2DRefModel, "pytorch_model_2.bin")):
    print("Loading", cls.__name__, flush=True)
    unets.append(cls.from_pretrained_2d(
        base, subfolder="unet", local_files_only=True, local_crossattn=True,
        character_checkpoint=str(Path(config.ckpt_dir) / filename),
        **config.unet_from_pretrained_kwargs,
    ))
unet, ref_unet = unets

def move_to_cuda(model, inputs):
    model.to(device)

def return_to_cpu(model, inputs, result):
    model.to("cpu")

for model in unets:
    processors = {}
    for name in model.attn_processors:
        reference_attention = name.endswith("attn1.processor")
        processor = MVAttnProcessor() if reference_attention else AttnProcessor2_0()
        processors[name] = ReferenceOnlyAttnProc(processor, enabled=reference_attention, name=name)
    model.set_attn_processor(processors)
    for layer in model.modules():
        if hasattr(layer, 'processor'):
            layer.character_sdpa = True
    model.register_forward_pre_hook(move_to_cuda)
    model.register_forward_hook(return_to_cpu, always_call=True)

api = stage.Inference_API()
scheduler = stage.DDIMScheduler.from_pretrained(base, subfolder="scheduler", local_files_only=True)
api.validation_pipeline = stage.TuneAVideoPipeline(
    vae=vae, text_encoder=text_encoder, tokenizer=tokenizer, unet=unet, ref_unet=ref_unet,
    feature_extractor=stage.CLIPImageProcessor(), image_encoder=image_encoder, scheduler=scheduler,
)
api.validation_pipeline.character_device = device
api.validation_pipeline.enable_vae_slicing()
api.validation_pipeline.set_progress_bar_config(disable=True)
load_seconds = time.perf_counter() - start
print("Inference start", load_seconds, flush=True)
generator = torch.Generator(device=device).manual_seed(args.seed)
try:
    images = api.inference(
        image, vae, None, image_encoder, unet, ref_unet, tokenizer, text_encoder, base, generator,
        config.validation, 512, 768, config.unet_condition_type, use_noise=config.use_noise,
        use_shifted_noise=config.use_shifted_noise, crop=True, seed=args.seed, timestep=args.steps,
    )
    for index, view in enumerate(images):
        view.save(output / f"view-{index:02}.png")
finally:
    metrics = dict(seed=args.seed, steps=args.steps, width=512, height=768, precision="FP16",
                   segmentation=segmentation,
                   guidance_scale=config.validation.guidance_scale, loading_seconds=load_seconds,
                   total_seconds=time.perf_counter()-start, peak_cuda_allocated_bytes=torch.cuda.max_memory_allocated(),
                   peak_cuda_reserved_bytes=torch.cuda.max_memory_reserved(),
                   peak_process_rss_bytes=psutil.Process().memory_info().peak_wset,
                   ram_available_at_end_bytes=psutil.virtual_memory().available)
    (output / "metrics.json").write_text(json.dumps(metrics, indent=2))
    print(metrics, flush=True)
