"""Extract approximate artistic color samples from NikiFinal3."""

import sys
import json
import numpy as np
from pathlib import Path
from PIL import Image

source = Path(sys.argv[1])
output = Path(sys.argv[2])

image = Image.open(source).convert("RGB")
w, h = image.size

# NikiFinal3 is a four-panel portrait sheet.
# Use the first portrait as the color reference.
panel = image.crop((0, 0, w // 4, h))
panel = panel.resize((512, 640))

p = np.asarray(panel).astype(float) / 255.0

def sample(x0, y0, x1, y1):
    region = p[
        int(y0*640):int(y1*640),
        int(x0*512):int(x1*512)
    ].reshape(-1, 3)

    return np.median(region, axis=0).tolist()

palette = {
    "source": str(source),
    "image_size": [w, h],
    "skin": sample(.46, .60, .54, .66),
    "blush": sample(.29, .53, .36, .59),
    "gold": sample(.28, .18, .35, .27),
    "pink": sample(.12, .78, .20, .87),
    "method": "approximate normalized portrait samples"
}

output.write_text(
    json.dumps(palette, indent=2),
    encoding="utf-8"
)

print(json.dumps(palette, indent=2))
print("PASS: Reference palette extracted")
