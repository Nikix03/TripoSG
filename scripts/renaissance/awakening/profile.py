"""Measure a reviewed set of local reference crops. Never copy pixels to the avatar."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image


def analyze(folder, sheet, manifest):
    landmarks = json.loads(manifest.read_text(encoding="utf-8-sig"))
    entries = {entry["name"]: entry for entry in landmarks}
    with Image.open(sheet) as source:
        atlas = np.asarray(source.convert("RGB"))
    images, measurements = {}, {}
    for path in sorted(folder.rglob("*.png")):
        with Image.open(path) as source:
            pixels = np.asarray(source.convert("RGB"))
        images[path.stem] = pixels
        h, w = pixels.shape[:2]
        region = entries[path.stem]["bounds"]
        x, y, r, b = region
        luminance = pixels @ [.2126, .7152, .0722]
        measurements[path.stem] = {
            "pixels": [w, h], "crop_xyxy": region,
            "matches_sheet": np.array_equal(pixels, atlas[y:b, x:r]),
            "luma_srgb_p05_p50_p95": np.percentile(luminance, [5, 50, 95]).round(2).tolist(),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
    if set(entries) != set(images):
        raise ValueError("El manifiesto y las referencias difieren")
    # Coordinates are reviewed annotations on 008A, not a general landmark detector.
    patches = {
        "skin": ("face_master", 103, 154, 119, 166),
        "blush": ("face_master", 139, 133, 157, 145),
        "lip": ("face_master", 97, 176, 112, 181),
        "pink": ("eye_pink", 42, 53, 54, 59),
        "blue": ("eye_cyan", 34, 52, 45, 57),
        "lash": ("eye_pink", 35, 27, 53, 31),
        "gold": ("hair_front", 128, 32, 139, 45),
        "rose": ("hair_back", 108, 213, 120, 226),
        "tips": ("hair_back", 218, 246, 227, 258),
    }
    samples = {}
    for role, (name, x, y, r, b) in patches.items():
        patch = images[name][y:b, x:r]
        samples[role] = dict(source=name, xyxy=[x, y, r, b],
                             srgb=np.median(patch, axis=(0, 1)).astype(int).tolist())
    return {
        "version": 1, "reference": sheet.name, "pixels": list(atlas.shape[:2][::-1]),
        "sha256": hashlib.sha256(sheet.read_bytes()).hexdigest(),
        "crops": measurements, "samples": samples,
        "manual_annotations": {
            "face_front": {"eye_centers": [[42, 68], [82, 68]], "eye_span_px": 26,
                           "mouth_width_px": 18, "chin_y_px": 111},
            "eye_pink": {"iris_diameter_px": 39, "aperture_width_px": 76},
            "eye_cyan": {"iris_diameter_px": 39, "aperture_width_px": 74},
            "sheet": {"top": 9, "sole": 904, "chin": 130, "waist_width": 102,
                      "hip_width": 184, "knee": 557, "ankle": 800},
        },
        "ratios": {"iris_to_aperture": 39 / 75, "eyes_distance_to_width": 40 / 26,
                   "mouth_to_eye": 18 / 26, "waist_to_hip": 102 / 184,
                   "height_in_heads": 895 / 121},
        "observations": {
            "face": "Mentón corto, mandíbula en V redondeada, puente suave y nariz breve de perfil.",
            "eyes": "Almendra elevada, arco oscuro con abanico exterior, borde inferior fino y cálido.",
            "iris": "Rosa a la izquierda frontal y cian a la derecha. Pupila oval oscura, corona inferior luminosa.",
            "skin": "Melocotón luminoso, rubor ancho bajo el ojo y brillo puntual en el puente.",
            "mouth": "Comisuras finas, sonrisa asimétrica y brillo corto inferior. Interior rosado en apertura.",
            "light": "Luz amplia frontal y contorno magenta en el retrato. Sombra corta bajo el flequillo.",
            "hair": "Mecha central diagonal, reflejos rotos, puntas finas. Rosa interior y cian periférico.",
            "figure": "Cuello estrecho, cintura alta, curvas continuas y postura en punta.",
            "finish": "Contraste selectivo en ojos y joyas. Piel suave y bordes brillantes en el cabello.",
            "accessories": "Hamsa calada, árbol circular y cadena fina.",
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("folder", "sheet", "manifest", "output"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    data = analyze(args.folder, args.sheet, args.manifest)
    args.output.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
