import sys
import json
from pathlib import Path
from PIL import Image, ImageOps
from rembg import remove, new_session

base = Path(sys.argv[1])
out = Path(sys.argv[2])

session = new_session("isnet-general-use")

references = {
    "front": "01_FRONT.png",
    "side": "02_SIDE.png",
    "back": "03_BACK.png"
}

images = {}
report = {}

for role, filename in references.items():
    print("SEGMENTING:", role, flush=True)

    with Image.open(base / filename) as source:
        image = remove(
            source.convert("RGB"),
            session=session
        ).convert("RGBA")

    alpha = image.getchannel("A")
    bbox = alpha.point(
        lambda p: 255 if p > 127 else 0
    ).getbbox()

    if bbox is None:
        raise RuntimeError("Empty mask: " + role)

    image = image.crop(bbox)

    report[role] = {
        "source": filename,
        "bounds": list(bbox),
        "size": list(image.size)
    }

    images[role] = image

def normalize(image):
    scale = 944 / image.height

    width = round(image.width * scale)

    if width > 984:
        raise RuntimeError("Reference too wide")

    image = image.resize(
        (width, 944),
        Image.Resampling.LANCZOS
    )

    canvas = Image.new(
        "RGBA",
        (1024, 1024),
        (0, 0, 0, 0)
    )

    canvas.paste(
        image,
        ((1024 - width) // 2, 40)
    )

    return canvas

front = normalize(images["front"])
back = normalize(images["back"])

# Original side faces image-left.
# Treat it as right-side camera view.
right = normalize(images["side"])
left = ImageOps.mirror(right)

views = [
    ("00_RIGHT.png", right),
    ("01_BACK.png", back),
    ("02_LEFT.png", left),
    ("03_FRONT.png", front)
]

for name, image in views:
    image.save(out / name)
    print("READY:", name, flush=True)

preview = Image.new(
    "RGB",
    (2048, 512),
    (40, 40, 40)
)

for index, (_, image) in enumerate(views):
    image = image.resize((512, 512))
    preview.paste(
        image,
        (index * 512, 0),
        image
    )

preview.save(out / "MULTIVIEW_PREVIEW.png")

report["order"] = [
    "right", "back", "left", "front"
]

report["left_is_mirrored"] = True

(out / "REFERENCE_REPORT.json").write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print("MULTIVIEW_PREPARATION_COMPLETE")
