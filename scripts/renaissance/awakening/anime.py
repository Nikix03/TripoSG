"""Portable material parameters and analytic fields in normalized UV space."""
import numpy as np

# roughness amplitude, specular IOR level, scatter weight, fill, hair glint, rim
PROFILES = {
    "Soft Anime": (.99, .21, .12, .14, .65, .12),
    "Premium Anime": (.9, .28, .085, .095, 1., .19),
    "Cinematic Anime": (.81, .31, .11, .05, 1.24, .30),
    "Performance Anime": (1., .14, 0., .10, .42, 0.),
}
FIELDS = ("roughness", "specular", "scatter", "fill", "glint", "rim")


def ramp(t):
    t = np.clip(t, 0., 1.)
    return t*t*(3-2*t)


def mix(a, b, t):
    f = np.asarray(t)[..., None]
    return np.asarray(a)*(1-f)+np.asarray(b)*f


def gauss(x, y, w, h):
    return np.exp(-(x/w)**2-(y/h)**2)


def skin(u, v, samples):
    # Frontal planar atlas. A separate UV strip at u=0 covers the back.
    x, y = (u-.5)*104., (1-v)*140.
    a = abs(x)
    front = ramp((51-a)/6)
    flush = gauss(a-24, y-96+.15*(a-24), 14, 7.3)
    upper = gauss(a-22, y-80+.1*(a-22), 16, 5.)
    nose = gauss(x, y-100, 5., 4.)
    lip = gauss(x, y-113, 9., 3.4)
    base = np.array(samples["skin"])*[1., .935, .865]
    c = mix(base, [236, 128, 116], front*.27*ramp((a-20)/24))
    c = mix(c, [247, 79, 109], front*(.59*flush+.38*nose+.14*gauss(x, y-96, 21, 7)))
    c = mix(c, [149, 46, 62], front*(.49*upper+.15*gauss(a-27, y-89, 11, 4)))
    c = mix(c, samples["lip"], .5*lip)
    c = mix(c, [219, 98, 105], .25*gauss(x, y-116, 5, 1))
    c = mix(c, [255, 248, 233], .83*gauss(x+1, y-99, .38, 1.1)
            +.94*gauss(x+1.15, y-98.6, .45, .42)+.46*gauss(a-22, y-94, 2.1, .36))
    for px, py, radius in ((18.7, 95.1, .18), (20, 94.7, .29), (27, 94, .22)):
        c = mix(c, [255, 239, 226], .78*gauss(a-px, y-py, radius, radius))
    rough = .69-.19*flush-.28*nose-.09*upper-.28*lip-.07*gauss(x, y-65, 25, 20)
    return {"Peach": c, "SilkRough": 255*np.clip(rough, .25, .85)}


def eye(u, v, side, samples, ratio):
    if side not in (-1, 1) or not .35 < ratio < .75:
        raise ValueError("Invalid eye calibration")
    dx, dy = (u-.5)*40., (.5-v)*28.
    r = np.hypot(dx/(14*ratio), dy/(15.4*ratio))
    angle = np.arctan2(dy, dx)
    pink = side < 0
    night = [35, 4, 44] if pink else [12, 9, 48]
    mid = [218, 5, 121] if pink else [0, 126, 218]
    low = samples["pink" if pink else "blue"]
    iris = mix(night, mid, ramp((dy+5.4)/6.7))
    iris = mix(iris, low, ramp((dy+.4)/6))
    rays = (.09*np.sin(54*angle+6*r)+.04*np.sin(143*angle+9*r)+.06*np.sin(27*angle-4*r))
    iris = iris*(1+(rays*ramp((r-.35)/.33))[..., None])
    arc = np.exp(-((r-.77)/.119)**2)*ramp((dy-1.2)/4)
    iris = mix(iris, [255, 191, 234] if pink else [183, 255, 255], arc*.81)
    iris = mix(iris, night, .98*ramp((r-.86)/.14))
    pupil = np.hypot(dx/2.66, (dy+.43)/3.29)
    iris = mix(iris, [20, 3, 31] if pink else [5, 6, 29], ramp((1-pupil)/.085))
    iris = mix(iris, night, .55*ramp((-dy-2)/3.1))
    white = mix([255, 242, 248], [164, 90, 121], .74*ramp((-dy-1.9)/4.6))
    white = mix(white, [239, 125, 152], .44*ramp((abs(dx)-9)/6))
    c = mix(white, iris, ramp((1.012-r)/.028))
    spec = np.zeros_like(r)
    for cx, cy, w, h, power in [(-1.67, -2.45, .95, 1.07, 1), (3.94, -1.5, .53, .55, .98),
                                (-4.46, .55, .36, .38, .97), (2.53, 3.8, .49, .39, .8),
                                (-3.52, 3.44, .28, .31, 1), (3.65, 3.08, .2, .18, .99)]:
        d = np.hypot((dx-cx)/w, (dy-cy)/h)
        spec += power*(ramp((1-d)/.13)+.24*np.exp(-.5*d*d))
    name = "Rose" if pink else "Azure"
    return {name+"Base": c, name: mix(c, [255, 255, 255], np.minimum(spec, 1.))}


def maps(profile, size):
    """Yield rows in bounded chunks for generating material data at native resolution."""
    if size not in (1024, 2048, 4096):
        raise ValueError("Unsupported resolution")
    palette = {k: v["srgb"] for k, v in profile["samples"].items()}
    u = (np.arange(size, dtype=np.float32)[None, :]+.5)/size
    for start in range(0, size, 128):
        v = 1-(np.arange(start, start+128, dtype=np.float32)[:, None]+.5)/size
        fields = skin(u, v, palette)
        for side in (-1, 1):
            fields.update(eye(u, v, side, palette, profile["ratios"]["iris_to_aperture"]))
        yield start, {key: np.clip(val, 0, 255).round().astype("uint8") for key, val in fields.items()}


if __name__ == "__main__":
    import json
    import sys
    import time
    from pathlib import Path
    from PIL import Image

    out = Path(sys.argv[1])
    profile = json.loads((out/"Facial_Reference_Analysis.json").read_text(encoding="utf8"))
    for size in (1024, 2048):
        start = time.monotonic()
        target = out/"Textures_HD"/str(size)
        target.mkdir(parents=True, exist_ok=True)
        fields = {}
        for row, data in maps(profile, size):
            for name, block in data.items():
                if name not in fields:
                    fields[name] = np.empty((size, *block.shape[1:]), dtype="uint8")
                fields[name][row:row+len(block)] = block
        for name, pixels in fields.items():
            Image.fromarray(pixels).save(target/(name+".png"))
        print(size, time.monotonic()-start)
