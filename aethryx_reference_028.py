"""Normalize four observed views without altering original references."""
import json
from PIL import Image, ImageOps
import numpy as np
import cv2


def prepare_views(paths, folder, check_cancel):
    from aethryx_reference import AnimeSilhouette
    segmenter = None
    report = []
    for i, path in enumerate(paths):
        check_cancel()
        with Image.open(path) as src:
            image = ImageOps.exif_transpose(src).convert("RGBA")
        alpha = np.asarray(image.getchannel("A"))
        if alpha.min() == 255:
            if segmenter is None:
                segmenter = AnimeSilhouette(defer_cpu=True)
            alpha = np.asarray(segmenter.predict(image.convert("RGB")))
        mask = np.uint8(alpha >= 128)
        count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
        if count < 2:
            raise ValueError(f"Vista {i+1}: no se detectó personaje.")
        largest = int(np.argmax(stats[1:, cv2.CC_STAT_AREA])) + 1
        area = int(stats[largest, cv2.CC_STAT_AREA])
        if area < mask.size * .02 or area > mask.size * .95:
            raise ValueError(f"Vista {i+1}: máscara sospechosa; revisa el fondo y recorte.")
        # Keep meaningful disconnected parts (hair, jewelry); discard only tiny islands.
        keep = [j for j in range(1, count) if stats[j, cv2.CC_STAT_AREA] >= max(8, area * .001)]
        clean = np.isin(labels, keep)
        if any(stats[j, cv2.CC_STAT_AREA] > area * .20 for j in keep if j != largest):
            raise ValueError(f"Vista {i+1}: múltiples regiones grandes; revisa el recorte.")
        image.putalpha(Image.fromarray(np.uint8(np.where(clean, alpha, 0))))
        bbox = image.getbbox()
        crop = image.crop(bbox)
        scale = min(896 / crop.width, 896 / crop.height)
        crop = crop.resize((max(1, round(crop.width * scale)), max(1, round(crop.height * scale))), Image.Resampling.LANCZOS)
        canvas = Image.new("RGBA", (1024, 1024))
        canvas.paste(crop, ((1024-crop.width)//2, 960-crop.height))
        canvas.save(folder / f"view-{i:02}.png")
        report.append(dict(index=i, source=str(path.name), bbox=list(bbox), removed_pixels=int(mask.sum()-clean.sum()), output_size=[1024,1024]))
    (folder / "reference-cleaning-028.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
