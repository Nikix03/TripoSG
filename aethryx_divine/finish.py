"""Portable texture maps and bounded measurements. Runs in Studio's Python."""
import json
import numpy as np
from PIL import Image


def measure(guide, views):
    import trimesh
    scene = trimesh.load_scene(guide)
    mesh = scene.to_geometry()
    if not isinstance(mesh, trimesh.Trimesh) or not len(mesh.faces) or not np.isfinite(mesh.vertices).all():
        raise ValueError("La guía no contiene una superficie válida.")
    h = mesh.extents[1]
    if h <= 0 or h < max(mesh.extents):
        raise ValueError("Revisa la orientación de la guía. Se espera Y vertical.")
    p = (mesh.vertices-mesh.bounds[0])/h
    trunk = p[(p[:,1]>.68)&(p[:,1]<.73)]
    if len(trunk)<10:
        raise ValueError("Guía sin sección abdominal utilizable.")
    depth = float(np.ptp(trunk[:,2]))
    data = json.loads((views/"views.json").read_text())["widths"]
    torso = [v for k,v in data.items() if k in ("front","back")]
    waist = np.median([min(w[22:30]) for w in torso])
    hips = np.median([max(w[33:40]) for w in torso])
    # The side projection may include hair. Limit its influence as well as neural noise.
    ratio = .35*np.clip(depth/.10-1,-.10,.10)
    if "side" in data:
        ratio += .65*np.clip(np.median(data["side"][23:29])/.092-1,-.09,.09)
    return dict(waist=float(np.clip(waist/.10-1,-.08,.08)),
                hips=float(np.clip(hips/.22-1,-.07,.07)), depth=float(ratio),
                guide_depth=depth, triangles=len(mesh.faces), views=list(data))


def texture_maps(views, out):
    """Longitudinal hair highlights, tinted ends, curved lip opening and body blush."""
    out.mkdir(exist_ok=True)
    gold = np.array([255,203,151])
    if (views/"face0.png").exists():
        with Image.open(views/"face0.png") as im:
            gold = gold*.48 + .52*np.median(np.asarray(im)[87:102,147:172,:3],axis=(0,1))
    def write(name, size, color):
        pixels = np.empty((size,size,3),"uint8")
        x = np.arange(size)[None,:]/size
        for i in range(0,size,128):
            y = np.arange(i,i+128)[:,None]/size
            pixels[i:i+128] = np.clip(color(x,y),0,255)
        Image.fromarray(pixels).save(out/(name+".png"))

    def hair(x,y):
        t = np.minimum(1, (x*2)%1)
        wave = .035*np.cos(t*13)+.012*np.cos(t*41)
        v = y+wave
        edge = np.cos(6.283*t)**2
        shade = (.98-.105*edge+.014*np.sin(85*t)+.008*np.sin(195*t)
                 +.18*np.exp(-((v-.19)/.023)**2)+.11*np.exp(-((v-.54)/.048)**2))
        tip = np.where((x<.5)[...,None],[252,52,151],[43,209,247])
        weight = np.clip((y-.37)*2.35,0,1)[...,None]
        return shade[...,None]*(gold*(1-weight)+tip*weight)

    def skin(x,y):
        blush = .42*np.exp(-((y-.632)/.043)**2)+.18*np.exp(-((y-.92)/.05)**2)
        blush += .16*np.exp(-((y-.26)/.05)**2)
        return np.array([255,198,174])-blush[...,None]*[0,65,44]

    def lips(x,y):
        t = (x-.5)*2
        base = np.array([255,149,136])+np.zeros((*np.broadcast(x,y).shape,1))
        base -= (85*np.exp(-((y-.42)/.135)**2))[...,None]*[1,1,.65]
        base += (46*np.exp(-((y-.74)/.086)**2-(t/.43)**2))[...,None]
        return np.where((abs(y-.425)<.093)[...,None],[84,14,41],base)

    write("Silk",4096,hair)
    write("Skin",2048,skin)
    write("Lips",2048,lips)
