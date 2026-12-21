import sys
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps, ImageDraw

source = Path(sys.argv[1])
out = Path(sys.argv[2])

im = ImageOps.exif_transpose(
    Image.open(source)
).convert("RGB")

im = im.resize((1536, 1024))
rgb = np.asarray(im).copy()

# Approximate manual envelopes.
# These exclude neighboring illustrations.
# GrabCut refines the initial boundaries.

views = {
    "front": [
        (275,5),(390,5),(432,80),
        (442,155),(478,215),(490,290),
        (467,318),(490,365),(523,440),
        (480,447),(438,390),(414,358),
        (448,435),(435,565),(421,675),
        (412,795),(430,907),(258,907),
        (275,795),(266,675),(252,565),
        (245,435),(269,358),(241,390),
        (211,445),(188,435),(211,365),
        (232,320),(214,280),(220,220),
        (261,160),(270,80)
    ],
    "side": [
        (538,5),(635,5),(670,50),
        (680,125),(700,190),(710,285),
        (700,345),(655,355),(670,410),
        (651,490),(620,570),(640,670),
        (617,790),(650,840),(600,907),
        (530,907),(530,865),(568,800),
        (566,690),(545,600),(530,490),
        (530,375),(512,330),(500,265),
        (507,205),(542,155),(526,120),
        (528,55)
    ],
    "back": [
        (784,5),(879,5),(922,80),
        (934,150),(967,215),(976,290),
        (949,320),(973,370),(997,438),
        (964,445),(932,385),(916,360),
        (946,435),(933,565),(916,680),
        (906,795),(930,907),(752,907),
        (775,795),(761,680),(746,565),
        (734,435),(758,360),(727,390),
        (700,445),(681,435),(704,365),
        (725,320),(711,280),(721,220),
        (765,150),(777,75)
    ],
    "three_quarter": [
        (1020,5),(1110,5),(1155,80),
        (1160,150),(1200,215),(1218,310),
        (1184,350),(1218,438),(1190,446),
        (1150,380),(1140,355),(1158,450),
        (1115,570),(1100,650),(1160,790),
        (1180,850),(1160,910),(1018,910),
        (1010,870),(1040,800),(1020,690),
        (998,590),(982,475),(977,400),
        (968,340),(983,265),(988,200),
        (1010,145),(1005,75)
    ]
}

folder = out / "Clean_Views"
folder.mkdir(exist_ok=True)

report = []

for name, polygon in views.items():

    envelope = np.zeros(rgb.shape[:2], np.uint8)

    cv2.fillPoly(
        envelope,
        [np.array(polygon, np.int32)],
        255
    )

    # Hard background outside the envelope.
    mask = np.full(
        envelope.shape,
        cv2.GC_BGD,
        dtype=np.uint8
    )

    mask[envelope > 0] = cv2.GC_PR_BGD

    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)

    # Bright pixels within the envelope are
    # initial foreground candidates.
    foreground = (
        (hsv[:,:,2] > 110) &
        (envelope > 0)
    )

    mask[foreground] = cv2.GC_PR_FGD

    core = cv2.erode(
        foreground.astype(np.uint8),
        np.ones((9,9), np.uint8)
    )

    mask[core > 0] = cv2.GC_FGD

    bg = np.zeros((1,65), np.float64)
    fg = np.zeros((1,65), np.float64)

    cv2.grabCut(
        rgb, mask, None, bg, fg, 5,
        cv2.GC_INIT_WITH_MASK
    )

    alpha = np.where(
        (mask == cv2.GC_FGD) |
        (mask == cv2.GC_PR_FGD),
        255, 0
    ).astype(np.uint8)

    rgba = np.dstack([rgb, alpha])

    result = Image.fromarray(rgba)
    bbox = result.getbbox()

    if bbox is None:
        raise RuntimeError(f"Empty mask: {name}")

    result = result.crop(bbox)

    result.thumbnail(
        (440, 960),
        Image.Resampling.LANCZOS
    )

    canvas = Image.new(
        "RGBA", (512,1024), (0,0,0,0)
    )

    canvas.alpha_composite(
        result,
        ((512-result.width)//2,
         992-result.height)
    )

    canvas.save(folder / f"{name}.png")

    canvas.getchannel("A").save(
        folder / f"{name}_mask.png"
    )

    report.append({
        "view": name,
        "bbox": list(bbox),
        "foreground_pixels": int(
            np.count_nonzero(alpha)
        ),
        "method": "manual_envelope_grabcut",
        "visual_validation": "pending"
    })

    print(f"[OK] {name}")

review = Image.new(
    "RGB", (2048,1080), (55,60,70)
)

draw = ImageDraw.Draw(review)

for i, name in enumerate(views):
    view = Image.open(folder / f"{name}.png")

    review.paste(
        view, (i*512,56),
        view.getchannel("A")
    )

    draw.text(
        (i*512+20,20),
        name.upper(),
        fill="white"
    )

review.save(out / "007B_Clean_Review.png")

(out / "007B_segmentation.json").write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print("MULTIVIEW CLEAN COMPLETE")
