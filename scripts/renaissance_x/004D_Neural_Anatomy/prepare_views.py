from PIL import Image
from pathlib import Path
import sys

source = Path(sys.argv[1])
out = Path(sys.argv[2])

im = Image.open(source).convert("RGB")
w, h = im.size

views = {
    "01_FRONT": (185, 0, 523, 925),
    "02_SIDE": (503, 0, 707, 925),
    "03_BACK": (687, 0, 993, 925),
    "04_THREE_QUARTER": (963, 0, 1220, 925)
}

for name, box in views.items():
    box = (
        round(box[0]*w/1536),
        round(box[1]*h/1024),
        round(box[2]*w/1536),
        round(box[3]*h/1024)
    )

    crop = im.crop(box)
    crop.save(out / f"{name}.png")

    print(name, crop.size)

print("NEURAL_REFERENCES_READY")
