import sys
import json
import hashlib
from pathlib import Path
from PIL import Image, ImageOps, ImageDraw

source = Path(sys.argv[1])
out = Path(sys.argv[2])

im = ImageOps.exif_transpose(Image.open(source)).convert("RGB")
w, h = im.size

print(f"MASTER: {w} x {h}")

# Coordinates calibrated against the supplied 1536x1024 sheet.
# These are reference crops, not segmentation masks.

regions = {
    "01_Multiview": {
        "front": (192, 3, 526, 912),
        "side": (504, 3, 714, 912),
        "back": (685, 3, 990, 912),
        "three_quarter": (965, 3, 1218, 916),
    },
    "02_Face": {
        "face_detail": (10, 104, 202, 379),
        "face_portrait": (1228, 12, 1530, 452),
        "face_front": (286, 18, 411, 148),
        "face_side": (531, 19, 652, 151),
        "face_three_quarter": (1017, 17, 1151, 149),
    },
    "03_Eyes": {
        "pink_eye": (10, 389, 99, 468),
        "cyan_eye": (105, 389, 197, 468),
    },
    "04_Mouth": {
        "open_mouth": (12, 478, 194, 562),
    },
    "05_Hair": {
        "hair_front": (217, 6, 485, 339),
        "hair_side": (534, 7, 709, 354),
        "hair_back": (717, 5, 971, 340),
        "hair_three_quarter": (990, 5, 1209, 344),
    },
    "06_Hands": {
        "hand_front_left_image": (191, 345, 245, 437),
        "hand_front_right_image": (448, 343, 523, 443),
        "hand_side": (539, 351, 594, 468),
    },
    "07_Feet": {
        "feet_detail": (10, 891, 194, 1011),
        "feet_front": (260, 796, 430, 910),
        "feet_side": (532, 788, 656, 909),
        "feet_back": (758, 792, 932, 909),
    },
    "08_Clothing": {
        "top_detail": (10, 677, 194, 776),
        "bottom_detail": (10, 787, 194, 881),
    },
    "09_Accessories": {
        "tree_of_life": (10, 574, 101, 664),
        "hamsa": (107, 574, 194, 664),
        "bracelet": (453, 337, 494, 379),
    },
    "10_Portrait": {
        "master_portrait": (1226, 10, 1531, 1014),
    },
}

manifest = {
    "project": "AETHRYX",
    "stage": "007A Reference Intelligence X",
    "character": "Niki",
    "source": str(source),
    "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
    "source_resolution": [w, h],
    "reference_type": "illustrated_multiview_sheet",
    "orthographic_verified": False,
    "regions": [],
}

master = out / "00_Master"
master.mkdir(exist_ok=True)
im.save(master / "Niki_Master_Reference.png")

overlay = im.copy()
draw = ImageDraw.Draw(overlay)

colors = [
    "#00E5FF", "#FF3399", "#FFD700",
    "#00FF88", "#BB88FF"
]

for index, (category, items) in enumerate(regions.items()):
    folder = out / category
    folder.mkdir(exist_ok=True)

    for name, coords in items.items():
        x1, y1, x2, y2 = coords

        box = (
            round(x1 * w / 1536),
            round(y1 * h / 1024),
            round(x2 * w / 1536),
            round(y2 * h / 1024),
        )

        crop = im.crop(box)
        target = folder / f"{name}.png"
        crop.save(target)

        manifest["regions"].append({
            "category": category,
            "name": name,
            "path": str(target.relative_to(out)),
            "bbox": list(box),
            "resolution": list(crop.size),
            "method": "calibrated_reference_crop",
            "segmentation_verified": False,
        })

        color = colors[index % len(colors)]
        draw.rectangle(box, outline=color, width=2)
        draw.text((box[0]+3, box[1]+3), name, fill=color)

        print(f"[OK] {category}/{name}: {crop.size}")

overlay.save(out / "Reference_Region_Map.png")

# Build a normalized review sheet without stretching the views.
canvas = Image.new("RGB", (1600, 1100), (38, 38, 46))
d = ImageDraw.Draw(canvas)

for i, name in enumerate(
    ["front", "side", "back", "three_quarter"]
):
    p = out / "01_Multiview" / f"{name}.png"
    view = Image.open(p)
    view.thumbnail((380, 1000), Image.Resampling.LANCZOS)

    x = i * 400 + (400 - view.width) // 2
    y = 55 + (1000 - view.height) // 2

    canvas.paste(view, (x, y))
    d.text((i * 400 + 20, 20), name.upper(), fill="white")

canvas.save(out / "Multiview_Review.png")

manifest["region_count"] = len(manifest["regions"])

(out / "reference_manifest.json").write_text(
    json.dumps(manifest, indent=2, ensure_ascii=False),
    encoding="utf-8"
)

print()
print("=" * 55)
print("REFERENCE INTELLIGENCE X - EXTRACTION COMPLETE")
print(f"REGIONS: {manifest['region_count']}")
print(f"OUTPUT: {out}")
print("=" * 55)
