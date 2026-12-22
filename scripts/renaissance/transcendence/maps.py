"""Analytic material fields calibrated from sampled pigment, without projection."""
import sys
import json
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"awakening"))
from anime import mix, gauss, ramp, skin


def iris(u,v,side):
    x,y = (u-.5)*40,(.5-v)*28
    r = np.hypot(x/6.27,y/6.46)
    a = np.arctan2(y,x)
    pink = side<0
    top = [32,1,31] if pink else [7,7,33]
    mid = [195,0,109] if pink else [0,114,192]
    glint = [255,88,216] if pink else [55,226,255]
    c = mix(top,mid,ramp((y+4.9)/6.1))
    c = mix(c,glint,ramp((y-.3)/4.8))
    fibers = .09*np.sin(a*55+9*r)+.105*np.sin(a*29+3*r)+.067*np.sin(a*137-5*r)
    c = c*(1+(fibers*ramp((r-.38)/.4))[...,None])
    c = mix(c,[255,195,236] if pink else [165,251,255],
            .78*gauss(r-.787,y-4.45,.13,2.25))
    c = mix(c,top,ramp((r-.82)/.18))
    pupil = np.hypot(x/2.03,(y+.59)/2.93)
    c = mix(c,[21,1,20] if pink else [2,3,20],ramp((1-pupil)/.086))
    white = mix([255,245,246],[116,53,81],.79*ramp((-y-1.4)/4))
    white = mix(white,[234,125,133],.44*ramp((abs(x)-7.4)/5))
    c = mix(white,c,ramp((1.011-r)/.026))
    light = np.zeros_like(r)
    for px,py,w,h,k in [(-.83,-2.86,.98,.93,1.),(3.56,-1.83,.39,.51,.88),
                        (-4.41,1.09,.41,.48,.93),(2.7,3.04,.48,.3,.65),(-2.4,3.82,.3,.24,.72)]:
        d = np.hypot((x-px)/w,(y-py)/h)
        light += k*(ramp((1-d)/.16)+.18*np.exp(-.5*d*d))
    name = "Rose" if pink else "Azure"
    return {name+"Base":c, name:mix(c,[255,255,255],np.minimum(light,1.))}


def face(u,v,samples):
    x,y = (u-.5)*104,(1-v)*140
    a = abs(x)
    front = ramp((50-a)/7)
    flush = gauss(a-23,y-97+.11*(a-23),12.8,6.8)
    shade = gauss(a-20,y-79+.09*(a-20),14,5.2)
    tone = np.median([s["skin"] for s in samples],axis=0)*[1.,.923,.872]
    blush = np.median([s["blush"] for s in samples],axis=0)*[1.,.56,.63]
    color = mix(tone,[213,100,90],front*.25*ramp((a-21)/22))
    hatch = np.maximum(0,np.sin(6*(a+.57*y)))**12
    color = mix(color,blush,front*((.58+.14*hatch)*flush+.31*gauss(x,y-99,5,4)))
    color = mix(color,[131,38,47],front*(.48*shade+.13*gauss(a-28,y-89,7,4)))
    color = mix(color,[212,79,91],.33*gauss(x,y-112,9,2.8)+.24*gauss(x,y-116,5,1.2))
    highlight = gauss(x+.63,y-98.35,.66,1.26)+.31*gauss(a-24,y-94.3,1.2,.42)
    color = mix(color,[255,248,237],np.minimum(highlight,1.))
    color = mix(color,[157,65,61],.64*gauss(x-.38,y-101.4,.17,1.11))
    rough = skin(u,v,{"skin":tone,"lip":[238,145,143]})["SilkRough"]
    return {"Peach":color,"SilkRough":rough}


def bake(root,size):
    samples = json.loads((root/"MultiView_Analysis.json").read_text(encoding="utf8"))["finish"]
    folder = root/"Textures_HD"/str(size)
    folder.mkdir(exist_ok=True,parents=True)
    u = (np.arange(size,dtype="f")[None,:]+.5)/size
    maps = {}
    for row in range(0,size,128):
        v = 1-(np.arange(row,row+128,dtype="f")[:,None]+.5)/size
        block = {**face(u,v,samples),**iris(u,v,1),**iris(u,v,-1)}
        for name,data in block.items():
            if name not in maps:
                maps[name] = np.empty((size,*data.shape[1:]),"uint8")
            maps[name][row:row+128] = np.clip(data,0,255).round().astype("uint8")
    for name,data in maps.items():
        Image.fromarray(data).save(folder/(name+".png"))


if __name__=="__main__":
    for size in (1024,2048):
        bake(Path(sys.argv[1]),size)
