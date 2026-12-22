"""Local reference inspection. All coordinates refer to the EXIF-oriented image."""
import json
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
from PIL import Image, ImageOps

from aethryx_reference import (AnimeSilhouette, default_see_through_paths, import_see_through_v2,
                               segment_see_through_v2)


def parser_for(cancel):
    assets = default_see_through_paths() or default_see_through_paths(Path(__file__).resolve().parent.parent)
    if not assets:
        return None

    def infer(image, folder):
        path = folder/"input.png"
        image.convert("RGB").save(path)
        layer = folder/"layers.npy"
        segment_see_through_v2(path,image.size,*assets,cancelled=cancel,timeout=900,
                               log_path=folder/"inference.log",layers_path=layer)
        return layer if layer.exists() else None
    return infer


def detail_grid(rgb):
    # Uniform contact sheets have isolated rectangular tiles, unlike touching figures.
    bg = rgb[0,0].astype(int)
    different = np.max(np.abs(rgb.astype(np.int16)-bg),axis=2)>10
    _,_,stats,_ = cv2.connectedComponentsWithStats(different.astype('uint8'))
    boxes = [(int(x),int(y),int(x+w),int(y+h)) for x,y,w,h,area in stats[1:]
             if area > different.size*.002 and area > w*h*.8]
    if len(boxes)>=4 and sum((b-a)*(d-c) for a,c,b,d in boxes) < different.size*.8:
        return sorted(boxes,key=lambda b:(b[1],b[0]))
    return []


def panels(mask):
    """Split standing figures at gaps between heads, even when hands touch."""
    y, x = np.nonzero(mask)
    if not len(x):
        raise ValueError("Silueta vacía. Revisa el fondo o el canal alfa.")
    left, right = int(x.min()), int(x.max()+1)
    top, bottom = int(y.min()), int(y.max()+1)
    h = bottom-top
    if right-left < h*.8 or h < 32:
        return [(left, top, right, bottom)]
    active = mask[top+h//40:top+h//7].mean(0) > .35
    runs = np.flatnonzero(np.diff(np.r_[False, active, False])).reshape(-1, 2)
    heads = [(int(a), int(b)) for a,b in runs if b-a >= .055*h]
    cuts = [left]
    for (_, end), (start, _) in zip(heads, heads[1:]):
        if start-end >= h*.025:
            cuts.append((end+start)//2)
    cuts.append(right)
    return [(a, top, b, bottom) for a,b in zip(cuts, cuts[1:])]


def eye_samples(rgb, eyes):
    count, labels, stats, centers = cv2.connectedComponentsWithStats(eyes.astype('uint8'))
    ranked = sorted(range(1, count), key=lambda i: -stats[i,4])
    results = []
    for i in ranked[:2]:
        if stats[i,4] < 6:
            continue
        pixels = rgb[labels == i]
        chroma = np.ptp(pixels,axis=1)
        iris = (chroma >= max(65,np.percentile(chroma,90))) & (pixels.max(1)>90)
        color = None
        if iris.sum() >= 4:
            color = np.median(pixels[iris], axis=0).astype(int).tolist()
        results.append(dict(center=centers[i].tolist(), box=stats[i,:4].tolist(), rgb=color))
    results.sort(key=lambda e:e["center"][0])
    different = None
    if len(results)==2 and all(e["rgb"] for e in results):
        a,b = results
        if abs(a["center"][1]-b["center"][1]) < max(a["box"][3],b["box"][3]):
            different = bool(np.linalg.norm(np.subtract(a["rgb"],b["rgb"])) > 85)
    return results, different


def describe(rgb, mask, parts):
    h,w = mask.shape
    profile = []
    for row in np.array_split(mask, min(h,48)):
        occupied = np.flatnonzero(row.mean(0) >= .5)
        profile.append([int(occupied.min()),int(occupied.max())] if occupied.size else None)
    evidence = {}
    for label, region in parts.items():
        y,x = np.nonzero(region & mask)
        if x.size:
            pixels = rgb[y,x]
            evidence[label] = dict(area=int(x.size), center=[float(x.mean()),float(y.mean())],
                                   median_rgb=np.median(pixels,axis=0).astype(int).tolist())
    eyes, different = eye_samples(rgb, parts.get("eyes",np.zeros_like(mask)) & mask)
    view = "unknown"
    face = evidence.get("face")
    hair = evidence.get("hair")
    # A portrait or a contact strip can be tall too. Require a small head region.
    if h > 2*w and hair and hair["center"][1]<h*.3 and (not face or face["area"]<h*w*.04):
        if not face and not eyes:
            view = "back"
        elif face and abs(face["center"][0]-hair["center"][0]) > .23*w and len(eyes)<2:
            view = "side"
        elif len(eyes)==2:
            mid = np.mean([e["center"][0] for e in eyes])
            view = "front" if abs(mid-hair["center"][0])<.1*w else "three_quarter"
    measured = {}
    if len(eyes)==2:
        measured["eye_distance_px"] = float(np.linalg.norm(np.subtract(*[e["center"] for e in eyes])))
        measured["eye_width_over_panel"] = [e["box"][2]/w for e in eyes]
    if face:
        y,x = np.nonzero(parts["face"] & mask)
        measured["face_extent_px"] = [int(np.ptp(x)+1),int(np.ptp(y)+1)]
    estimates = {}
    if view=="front" and face:
        top = int(np.nonzero(mask)[0].min())
        chin = int(np.nonzero(parts["face"] & mask)[0].max())
        estimates["head_over_visible_height"] = (chin+1-top)/(h-top)
        for name,fraction in (("shoulder",.2),("waist",.36),("hip",.46)):
            row = profile[round(fraction*(len(profile)-1))]
            if row:
                estimates[name+"_outer_span_px"] = row[1]-row[0]+1
    return dict(view=view, confidence="low" if view!="unknown" else "unknown",
                measured_2d=measured, low_confidence=estimates,
                touches_bottom=bool(mask[-1].any()),
                regions=evidence, eyes=eyes, possible_heterochromia=different,
                unobserved=sorted(set(parts)-set(evidence)), silhouette_rows=profile,
                width_height=w/h, depth=None, occlusion=None)


def analyze(paths, output, *, layers=None, progress=lambda *_:None, cancelled=lambda:False,
            semantic=None):
    if not 1 <= len(paths) <= 4:
        raise ValueError("Selecciona de una a cuatro imágenes.")
    root = Path(output)
    root.mkdir(parents=True, exist_ok=False)
    model = None
    records = []
    for index,path in enumerate(paths,1):
        if cancelled():
            return
        start = perf_counter()
        progress(index, len(paths))
        with Image.open(path) as source:
            im = ImageOps.exif_transpose(source).convert("RGBA")
        folder = root / str(index)
        folder.mkdir()
        rgb = np.asarray(im.convert("RGB"))
        alpha = np.asarray(im.getchannel("A"))
        tiles = detail_grid(rgb) if alpha.min()==255 else []
        if tiles:
            mask = np.zeros(alpha.shape,bool)
            for x,y,r,b in tiles:
                mask[y:b,x:r] = True
            backend = "tile_bounds_only"
        elif alpha.min()<128:
            mask = alpha>=128
            backend = "alpha"
        else:
            model = model or AnimeSilhouette(path=Path(__file__).resolve().parent.parent/"models/anime/isnetis.onnx")
            mask = np.asarray(model.predict(im))>0
            backend = "ISNet"
        Image.fromarray(mask).save(folder/"silhouette.png")
        parts = {}
        overlay = rgb.copy()
        layer = (layers or {}).get(index)
        warning = None
        if semantic and not layer and not cancelled():
            try:
                layer = semantic(im,folder)
            except (RuntimeError, TimeoutError, MemoryError, OSError):
                warning = "Segmentación no disponible. Se conserva la silueta. Revisa el registro local."
        if cancelled():
            return
        if layer:
            colors = import_see_through_v2(layer,im.size,include_eyes=True)
            colors.save(folder/"semantic.png")
            overlay = cv2.addWeighted(rgb,.6,np.asarray(colors),.4,0)
            raw = np.load(layer,mmap_mode="r",allow_pickle=False)
            for name,ids in dict(hair=[0],face=[2],eyes=[3],nose=[7],mouth=[8],
                                 clothing=[11,12,13,14,15],accessories=[1,4,6,10,16,17,18]).items():
                parts[name] = raw[ids].any(axis=0)
                Image.fromarray(parts[name]).save(folder/(name+".png"))
        contours,_ = cv2.findContours(mask.astype('uint8'),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(overlay,contours,-1,(50,240,180),2)
        observations = []
        for number,box in enumerate(tiles or panels(mask),1):
            x,y,r,b = box
            sl = np.s_[y:b,x:r]
            data = describe(rgb[sl],mask[sl],{k:v[sl] for k,v in parts.items()})
            observations.append(dict(box=box,**data))
            im.crop(box).save(folder/f"panel-{number}.png")
            cv2.rectangle(overlay,(x,y),(r-1,b-1),(255,200,40),2)
            cv2.putText(overlay,str(number),(x+4,y+24),0,.7,(255,200,40),2)
        Image.fromarray(overlay).save(folder/"overlay.png")
        record = dict(source=Path(path).name,size=im.size,backend=backend,semantic=bool(layer),
                      warning=warning,seconds=perf_counter()-start,panels=observations)
        (folder/"profile.json").write_text(json.dumps(record,indent=2),encoding="utf8")
        records.append(record)
    manifest = dict(version=1,coordinates="xy pixels relative to panel; boxes xyxy exclusive; eye boxes xywh",
                    limitations="Outer spans include clothing, arms and hair. Reflections and crops bias height. "
                                "Missing masks do not establish occlusion. Tile bounds are not silhouettes.",
                    calibrated=False,images=records)
    (root/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf8")
    return manifest
