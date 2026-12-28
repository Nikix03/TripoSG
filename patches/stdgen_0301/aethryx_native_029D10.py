import sys
import runpy
from pathlib import Path

import torch
import torch.nn.functional as F
import xformers.ops as xops
import xformers.ops.fmha as fmha

calls = 0

def native_attention(
    query,
    key,
    value,
    attn_bias=None,
    p=0.0,
    scale=None,
    *,
    op=None,
    output_dtype=None
):
    global calls
    calls += 1

    ndim = query.ndim

    if ndim == 3:
        q = query.unsqueeze(1)
        k = key.unsqueeze(1)
        v = value.unsqueeze(1)

    elif ndim == 4:
        q = query.transpose(1, 2)
        k = key.transpose(1, 2)
        v = value.transpose(1, 2)

    else:
        raise NotImplementedError(
            f"Formato de atencion no soportado: {query.shape}"
        )

    mask = attn_bias

    if mask is not None:
        if not isinstance(mask, torch.Tensor):
            raise NotImplementedError(
                f"Mascara especial no soportada: {type(mask)}"
            )

        if ndim == 3 and mask.ndim == 3:
            mask = mask.unsqueeze(1)

    result = F.scaled_dot_product_attention(
        q, k, v,
        attn_mask=mask,
        dropout_p=float(p),
        is_causal=False,
        scale=scale
    )

    if ndim == 3:
        result = result.squeeze(1)
    else:
        result = result.transpose(1, 2)

    if output_dtype is not None:
        result = result.to(output_dtype)

    return result.contiguous()


def validate():
    print("GPU:", torch.cuda.get_device_name(0))
    print("Torch:", torch.__version__)
    print("CUDA:", torch.version.cuda)

    for dtype in (torch.float32, torch.float16):
        for shape in ((4, 64, 40), (1, 128, 8, 64)):

            q, k, v = [
                torch.randn(shape, device="cuda", dtype=dtype)
                for _ in range(3)
            ]

            result = native_attention(q, k, v)

            a, b, c = [
                t.float().transpose(1, 2)
                if t.ndim == 4 else t.float()
                for t in (q, k, v)
            ]

            scores = (
                a @ b.transpose(-2, -1)
            ) / (a.shape[-1] ** 0.5)

            expected = scores.softmax(dim=-1) @ c

            if q.ndim == 4:
                expected = expected.transpose(1, 2)

            torch.testing.assert_close(
                result.float(),
                expected,
                atol=0.005,
                rtol=0.005
            )

            print("PASS:", dtype, shape, flush=True)

    torch.cuda.synchronize()
    torch.cuda.empty_cache()

    print("PASS: Atencion nativa validada", flush=True)


if __name__ == "__main__":
    with torch.inference_mode():
        validate()

    xops.memory_efficient_attention = native_attention
    fmha.memory_efficient_attention = native_attention

    calls = 0

    print("SDPA NATIVO ACTIVADO", flush=True)

    script = Path.cwd() / "infer_multiview.py"

    sys.argv[0] = str(script)

    try:
        runpy.run_path(str(script), run_name="__main__")
    finally:
        print("Llamadas SDPA:", calls, flush=True)

        if torch.cuda.is_available():
            peak = torch.cuda.max_memory_allocated() / 1024**3
            print("Pico VRAM PyTorch:", round(peak, 2), "GiB")
