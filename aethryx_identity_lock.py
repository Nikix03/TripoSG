"""Local reference annotations and review of matching image regions."""

import hashlib
import io
import json
import os
import tempfile
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from PIL import Image, ImageOps


REGIONS = (
    "Rostro", "Iris izquierdo", "Iris derecho", "Mano izquierda", "Mano derecha",
    "Cabello", "Ropa", "Accesorios", "Ojo izquierdo", "Ojo derecho",
)


def reference_image(path):
    data = Path(path).read_bytes()
    with Image.open(io.BytesIO(data)) as image:
        return ImageOps.exif_transpose(image).convert("RGB"), hashlib.sha256(data).hexdigest()


def save_annotations(path, digest, size, kind, points, masks):
    manifest = {"version": 1, "image_sha256": digest, "image_size": size,
                "kind": kind, "points": points}
    path = Path(path)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temporary = Path(temp.name)
    try:
        with ZipFile(temporary, "w") as archive:
            archive.writestr("annotations.json", json.dumps(manifest, ensure_ascii=False))
            for region, mask in masks.items():
                pixels = io.BytesIO()
                mask.save(pixels, format="PNG")
                archive.writestr(f"{REGIONS.index(region)}.png", pixels.getvalue())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def load_annotations(path, digest, size):
    with ZipFile(path) as archive:
        manifest = json.loads(archive.read("annotations.json"))
        if (not isinstance(manifest, dict) or manifest["version"] != 1 or manifest["image_sha256"] != digest
                or manifest["image_size"] != list(size)):
            raise ValueError("Las anotaciones deben corresponder a la imagen exacta.")
        kind, points = manifest["kind"], manifest["points"]
        if kind not in ("Original", "Sintetizada") or not isinstance(points, dict):
            raise ValueError("Archivo de anotaciones inválido.")
        for name, point in points.items():
            if (not name.strip() or not isinstance(point, list) or len(point) != 2
                    or any(type(v) is not int or not 0 <= v < limit
                           for v, limit in zip(point, size))):
                raise ValueError("Punto anatómico inválido.")
        masks = {}
        entries = set(archive.namelist())
        for index, region in enumerate(REGIONS):
            entry = f"{index}.png"
            if entry in entries:
                with archive.open(entry) as pixels, Image.open(pixels) as mask:
                    if mask.size != size or mask.mode != "1":
                        raise ValueError("Máscara de tamaño o formato inválido.")
                    masks[region] = mask.copy()
    return kind, points, masks


def compare_regions(original, original_masks, candidate, candidate_masks):
    """Measure observed color drift on manually identified homologous surfaces."""
    results = {}
    for region in REGIONS:
        if region not in original_masks or region not in candidate_masks:
            continue
        samples = [
            np.asarray(image)[np.asarray(masks[region], dtype=bool)]
            for image, masks in ((original, original_masks), (candidate, candidate_masks))
        ]
        if all(len(sample) for sample in samples):
            before, after = (np.median(sample, axis=0) for sample in samples)
            results[region] = (before.astype(int).tolist(), after.astype(int).tolist(),
                               float(np.linalg.norm(before - after)))
    return results
