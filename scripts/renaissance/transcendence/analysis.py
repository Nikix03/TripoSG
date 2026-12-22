"""Local atlas calibration and post-render silhouette analysis."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from model import envelope, span_error


def pixels(path):
    with Image.open(path) as im:
        return np.asarray(im.convert("RGB"))


def fields(rgb):
    mid = np.median(rgb.reshape(-1,3),axis=0)
    return mid.round().astype(int).tolist()


def analyze(folder, baseline, stage):
    sheets = [folder/name for name in ("nikifinal2.png","nikifinal3.png","nikifinal4.jpeg")]
    body, faces, turn = map(pixels,sheets)
    if [image.shape[:2] for image in (body,faces,turn)]!=[(1024,1536),(433,1366),(1512,2688)]:
        raise ValueError("Reannotate crops for these dimensions")
    meta = {path.name:dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                            pixels=list(rgb.shape[:2][::-1]))
            for path,rgb in zip(sheets,(body,faces,turn))}
    boxes = [[x,8,x+326,416] for x in (6,348,689,1031)]
    panels = []
    for x,y,r,b in boxes:
        p = faces[y:b,x:r]
        panels.append(dict(crop=[x,y,r,b],skin=fields(p[249:261,145:179]),
                           blush=fields(p[229:244,100:132]),gold=fields(p[87:102,147:172]),
                           shadow=fields(p[295:310,185:199]),
                           lash=fields(p[193:199,103:121])))
    report = dict(version=1,sources=meta,finish=panels,
                  method="Anotaciones manuales en píxeles de lámina. Máscaras por máximo RGB > 75. Sin calibración fotográfica.",
                  face_px=dict(top=35,chin=321,eyes=[[124,217],[214,217]],
                               left_opening=[98,200,147,230],nose=[166,249],mouth=[148,278,190,281],
                               cheek_span_at_250=[93,244],jaw_span_at_290=[122,216]),
                  profile_px=dict(brow=[1214,384],bridge=[1218,433],tip=[1183,466],
                                  lip=[1199,511],chin=[1231,572]),
                  body_px=dict(height=895,waist=102,hips=184,knee_y=557,ankle_y=800),
                  issues_016=["Mandíbula redondeada y sonrisa con una franja clara más ancha.",
                              "Párpado inferior curvo y canthus interior más próximo al puente.",
                              "Flequillo corto y diagonal. La referencia divide la frente cerca del centro.",
                              "Mechones gruesos con huecos posteriores y reflejos anchos.",
                              "La vista ilustrada de 135 grados gira la cabeza sobre el hombro."],
                  camera=dict(type="orthographic",height_m=.748,center_z_m=1.456,aspect="502/1220"),
                  views={})
    rows = np.linspace(.035,.97,101)
    report["sample_y"] = rows.round(6).tolist()
    for i,x in enumerate((36,565,1093,1622,2150)):
        angle = i*45
        ref = turn[113:1333,x:x+502]
        view = dict(crop=[x,113,x+502,1333],reference=envelope(ref,rows))
        for label,path in [("base",baseline/f"Base16_{angle}.png"),("selected",stage/f"Turn_{angle}.png")]:
            if label=="selected" and not path.exists():
                continue
            spans = envelope(pixels(path),rows)
            view[label] = spans
            view[label+"_mae_width_fraction"] = span_error(view["reference"],spans)
            view[label+"_head_mae"] = span_error(view["reference"][:36],spans[:36])
        report["views"][angle] = view
    report["interpretation"] = ("Error medio absoluto de los dos extremos de la silueta como fracción "
        "del ancho del panel. Las filas vacías se omiten. El recorte satura los extremos. Incluye pelo y accesorios. "
        "El perfil y los giros no son poses idénticas. No mide calidad ni semejanza artística.")
    for landmark_file in (baseline/"base_landmarks.json",stage/"landmarks.json"):
        if landmark_file.exists():
            report[landmark_file.stem] = json.loads(landmark_file.read_text())
    (stage/"MultiView_Analysis.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf8")


if __name__=="__main__":
    analyze(*map(Path,sys.argv[1:]))
