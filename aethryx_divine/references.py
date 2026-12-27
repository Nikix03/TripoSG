"""Read-only reference preparation. Only reviewed panels receive anatomical roles."""
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

from aethryx_reference import AnimeSilhouette, classify_reference_set


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def panels(image):
    """Partition clear vertical gutters. Avoid guessing the view of each panel."""
    rgb = np.asarray(image.convert("RGB"), dtype=float)
    h, w = rgb.shape[:2]
    if w < 1.3*h:
        return [(0, 0, w, h)]
    # Solid strips separate panels. Reject tiny fragments and uneven cuts.
    active = np.flatnonzero(rgb.std(axis=0).max(axis=1) > 18)
    parts = np.split(active, np.flatnonzero(np.diff(active) > max(3, .005*w))+1)
    boxes = [(int(a[0]), 0, int(a[-1])+1, h) for a in parts if len(a) > .12*h]
    return boxes if 2 <= len(boxes) <= 8 else [(0, 0, w, h)]


def reviewed_panels(path, image, template):
    # Match the existing private 017 atlas by content, never by dimensions alone.
    manifest = Path(template).parent / "MultiView_Analysis.json"
    if not manifest.is_file():
        return {}
    data = json.loads(manifest.read_text(encoding="utf8"))
    checksum = digest(path)
    match = next((key for key, meta in data["sources"].items()
                  if meta["sha256"] == checksum and list(image.size) == meta["pixels"]), "")
    if match == "nikifinal2.png":
        return dict(front=(206, 0, 523, 908), side=(499, 0, 722, 908),
                    back=(703, 0, 1000, 908), oblique=(970, 0, 1210, 908))
    if match == "nikifinal3.png":
        return {f"face{i}": row["crop"] for i, row in enumerate(data["finish"])}
    if match == "nikifinal4.jpeg":
        return {"turn"+key: value["crop"] for key, value in data["views"].items()}
    return {}


def clean_foreground(image, segmenter):
    rgba = image.convert("RGBA")
    alpha = rgba.getchannel("A")
    if alpha.getextrema()[0] > 32:
        alpha = segmenter.predict(rgba.convert("RGB"))
    count, indices, stats, _ = cv2.connectedComponentsWithStats(
        (np.asarray(alpha) > 127).astype("uint8"))
    if count < 2:
        raise ValueError("No se detectó silueta. Selecciona una frontal de cuerpo entero.")
    mask = indices == 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])
    rgba.putalpha(Image.fromarray(np.where(mask, alpha, 0).astype("uint8")))
    return rgba.crop(rgba.getchannel("A").getbbox())


def prepare(paths, template, out):
    paths = list(map(Path, paths))
    if not 1 <= len(paths) <= 4:
        raise ValueError("Selecciona entre una y cuatro imágenes.")
    views = {}
    for path in paths:
        try:
            calibrated, _ = classify_reference_set([str(path)])
        except ValueError:
            continue
        if views.keys() & calibrated.keys():
            raise ValueError("Hay dos referencias de la misma vista.")
        views.update(calibrated)
    slots, crops = {}, {}
    for i, path in enumerate(paths):
        with Image.open(path) as raw:
            image = ImageOps.exif_transpose(raw).convert("RGBA")
        boxes = reviewed_panels(path, image, template)
        if not boxes:
            parts = panels(image)
            role = next((k for k, v in views.items() if Path(v) == path), None)
            if role in ("right_profile", "left_profile"):
                role = "side"
            if not role:
                role = "front" if i == 0 and "front" not in views else f"reference{i}"
            boxes = {role if j == 0 else f"panel{i}_{j}": b for j, b in enumerate(parts)}
        for key, box in boxes.items():
            if key in slots:
                raise ValueError("Vista duplicada. Revisa el orden de imágenes.")
            slots[key] = image.crop(box)
            slots[key].save(out / f"{key}.png")
            crops[key] = dict(index=i, box=box)
    if "front" not in slots:
        raise ValueError("Falta la vista frontal de cuerpo entero.")
    segmenter = AnimeSilhouette(defer_cpu=True)
    widths = {}
    for role in ("front", "side", "back"):
        if role not in slots:
            continue
        fg = clean_foreground(slots[role], segmenter)
        if role == "front" and fg.height < 1.5*fg.width:
            raise ValueError("Selecciona una frontal individual de cuerpo entero.")
        fg.save(out / f"{role}_mask.png")
        mask = np.asarray(fg.getchannel("A")) > 127
        # Follow the central trunk, excluding disconnected hands and hair.
        rows = []
        for y in np.linspace(.05, .95, 91):
            row = np.flatnonzero(mask[int(y*len(mask))])
            groups = np.split(row, np.flatnonzero(np.diff(row) > 1)+1)
            rows.append(round(max(map(len, groups))/fg.height, 5))
        widths[role] = rows
    (out/"views.json").write_text(json.dumps(dict(crops=crops, widths=widths), indent=2))


def multiview(views, folder, cancel, progress, policy=None):
    """Optional CharacterGen route. Record that the opposite profile is mirrored."""
    from aethryx_charactergen import run_character_gen
    normalized = folder / "panels"
    normalized.mkdir(parents=True, exist_ok=True)
    inputs = []
    for i, view in enumerate(("side", "back", "side", "front")):
        with Image.open(views / (view+"_mask.png")) as image:
            cut = image.convert("RGBA")
        if i == 2:
            cut = ImageOps.mirror(cut)
        cut.thumbnail((920,920),Image.Resampling.LANCZOS)
        canvas = Image.new("RGBA",(1024,1024))
        canvas.alpha_composite(cut,((1024-cut.width)//2,(1024-cut.height)//2))
        path = normalized / f"{i}.png"
        canvas.save(path)
        inputs.append(str(path))
    request = dict(inputs=inputs,hashes=list(map(digest, inputs)),settings=dict(seed=42,steps=30),
                   mirrored_profile_index=2, synthesized_views=False)
    (folder/"source.json").write_text(json.dumps(request,indent=2))
    return run_character_gen(folder,request,cancel,progress,policy=policy)
