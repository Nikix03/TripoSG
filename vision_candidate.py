"""Build an editable procedural study from a reviewed front panel."""
import json
from pathlib import Path

import numpy as np
from PIL import Image


def parameters(folder, panel):
    x,y,r,b = panel["box"]
    eyes = panel["eyes"]
    if len(eyes)!=2 or not all(e["rgb"] for e in eyes):
        raise ValueError("Se necesitan dos ojos con muestras de color. Revisa la vista frontal.")
    distance = panel["measured_2d"]["eye_distance_px"]
    ratio = np.mean([e["box"][2] for e in eyes])/max(distance,1)
    # Genesis v6 has eye diameter .048 and eye spacing .060 in body-height units.
    width = float(np.clip(ratio/.8,.8,1.12))
    with Image.open(folder/"hair.png") as im:
        mask = np.asarray(im.crop((x,y,r,b)),bool)
    with Image.open(folder/"panel-{}.png".format(panel["number"])) as im:
        rgb = np.asarray(im.convert("RGB"))
    yy,xx = np.nonzero(mask)
    if len(yy)<64:
        raise ValueError("Falta una máscara capilar suficiente para ajustar el cabello.")
    colors = rgb[yy,xx]
    top,bottom = np.percentile(yy,[1,98])
    center = np.mean([e["center"][0] for e in eyes])

    def color(pixels):
        return "#%02x%02x%02x" % tuple(np.median(pixels,axis=0).astype(int))

    root = color(colors[yy<=np.percentile(yy,30)])
    tips = []
    for side in (xx<center,xx>=center):
        sample = colors[side & (yy>=np.percentile(yy,75))]
        tips.append(color(sample) if len(sample)>10 else root)
    return dict(eye_width=width, eyes=["#%02x%02x%02x"%tuple(e["rgb"]) for e in eyes],
                root=root,tips=tips,length=float(np.clip(((bottom-top)/(b-y)-.14)/.35,0,1)))


def build(folder, number, destination, profile="Anime neutro", strength=1., cancelled=lambda:False,
          wardrobe=None):
    import trimesh
    from aethryx_anime import layered_hair, sculpted_body, sculpted_face_parts
    from aethryx_modular import BODY, apply_material, fit_footwear, fit_garment_with_clearance
    from aethryx_rig import export_rigged_avatar

    folder, destination = Path(folder),Path(destination)
    panels = json.loads((folder/"profile.json").read_text(encoding="utf8"))["panels"]
    if not 1<=number<=len(panels) or not 0<=strength<=1:
        raise ValueError("Panel o intensidad fuera de rango.")
    panel = dict(panels[number-1],number=number)
    params = parameters(folder,panel)
    style = panel
    if wardrobe:
        reference, = json.loads((Path(wardrobe)/"profile.json").read_text(encoding="utf8"))["panels"]
        if "clothing" not in reference["regions"]:
            raise ValueError("No se detectó vestimenta en la referencia adicional.")
        style = reference
        with Image.open(Path(wardrobe)/"hair.png") as image:
            hair = np.asarray(image.convert("L"))>0
        if hair.sum()>64:
            yy,xx = np.nonzero(hair)
            with Image.open(Path(wardrobe)/"panel-1.png") as image:
                rgb = np.asarray(image.convert("RGB"))
            x,y,r,b = reference["box"]
            valid = (xx>=x)&(xx<r)&(yy>=y)&(yy<b)
            xx,yy = xx[valid]-x,yy[valid]-y
            if len(yy)>64:
                params["length"] = float(np.clip((np.ptp(np.percentile(yy,[1,98]))/(b-y)-.14)/.35,0,1))
                for i,side in enumerate((xx<(r-x)/2,xx>=(r-x)/2)):
                    tip = side & (yy>=np.percentile(yy,65))
                    if tip.sum()>16:
                        params["tips"][i] = "#%02x%02x%02x"%tuple(np.median(rgb[yy[tip],xx[tip]],axis=0).astype(int))
    destination.mkdir(parents=True,exist_ok=False)
    body = sculpted_body(profile,refined=True,facial_loops=True)
    if cancelled():
        return
    dress,_ = fit_garment_with_clearance(body,.016,.006,"vestido")
    shade = style["regions"].get("clothing",{}).get("median_rgb",[90,90,90])
    width = 1+(params["eye_width"]-1)*strength
    # The positive X eye is on the viewer's right in a +Z frontal render.
    parts = {BODY:body, "ropa-vestido":apply_material(dress,"#%02x%02x%02x"%tuple(shade)),
             **fit_footwear(body,rounded=True),
             **sculpted_face_parts(body,params["eyes"][::-1],widths={"eye":width}),
             **layered_hair(body,length=params["length"],root=params["root"],
                            tips=params["tips"],follow_scalp=True)}
    if cancelled():
        return
    path = destination/"study.glb"
    export_rigged_avatar(trimesh.Scene(parts),path)
    (destination/"settings.json").write_text(json.dumps(dict(panel=number,profile=profile,
        strength=strength,applied_width=width,parameters=params,clothing_rgb=shade,
        parts=list(parts)),indent=2),encoding="utf8")
    return path
