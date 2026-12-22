"""Blender background review for an explicitly mapped rig, in a disposable scene."""
import argparse
import json
from pathlib import Path
import sys

import bpy
import numpy as np


def positions(obj):
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    xyz = np.empty(len(evaluated.data.vertices)*3, dtype=np.float32)
    evaluated.data.vertices.foreach_get("co", xyz)
    transform = np.asarray(evaluated.matrix_world)
    return xyz.reshape(-1,3) @ transform[:3,:3].T + transform[:3,3]


def blink_ratio(neutral, blink):
    # Use the two moving eyelid regions as a proxy, in frontal world X.
    delta = np.linalg.norm(neutral-blink,axis=1)
    x = neutral[delta > delta.max()*.25,0]
    if len(x)<12:
        raise ValueError("No se detectó movimiento bilateral suficiente.")
    middle = (x.min()+x.max())/2
    sides = [x[x<middle], x[x>middle]]
    if min(map(len,sides))<6:
        raise ValueError("Revisa el eje frontal y la asignación de párpados.")
    return float(np.mean([np.ptp(s) for s in sides]) / (sides[1].mean()-sides[0].mean()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("profile",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("blink")
    parser.add_argument("control")
    parser.add_argument("--expression",action="append",default=[])
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    panel, = [p for p in json.loads(args.profile.read_text(encoding="utf8"))["panels"]
              if p["view"]=="front" and len(p["eyes"])==2]
    target = float(np.mean([e["box"][2] for e in panel["eyes"]])/panel["measured_2d"]["eye_distance_px"])
    scene = bpy.context.scene
    obj, = [o for o in scene.objects if o.type=="MESH" and o.data.shape_keys and
            all(k in o.data.shape_keys.key_blocks for k in (args.blink,args.control))]
    keys = obj.data.shape_keys.key_blocks
    control = keys[args.control]
    blink = keys[args.blink]
    original = control.value
    out = args.output
    out.mkdir(parents=True,exist_ok=False)
    if blink.value!=0:
        raise ValueError("Se requiere una pose con los ojos abiertos.")
    report = dict(target=target,control=args.control,original=original,candidates=[],expressions={})

    def capture(name):
        scene.render.filepath = str(out/(name+".png"))
        bpy.ops.render.render(write_still=True)

    for i,value in enumerate((original,max(control.slider_min,original-.2),min(control.slider_max,original+.2))):
        control.value = value
        base = positions(obj)
        blink.value = 1
        ratio = blink_ratio(base,positions(obj))
        blink.value = 0
        report["candidates"].append(dict(value=value,ratio=ratio,absolute_error=abs(ratio-target)))
        capture("candidate-"+str(i))
    control.value = original
    base = positions(obj)
    for key in keys:
        if key.name not in [args.blink,*args.expression] and not key.name.startswith("vrc.v_"):
            continue
        previous = key.value
        key.value = 1
        delta = np.linalg.norm(positions(obj)-base,axis=1)
        report["expressions"][key.name] = dict(moving=int((delta>1e-6).sum()),max_world=float(delta.max()))
        if key.name in [args.blink,*args.expression,"vrc.v_aa"]:
            capture("expression-"+str(key.index if hasattr(key,"index") else keys.find(key.name)))
        key.value = previous
    (out/"fit.json").write_text(json.dumps(report,indent=2),encoding="utf8")


if __name__=="__main__":
    main()
