"""Landmarks from evaluated meshes; compare a 016 source and its 017 derivative."""
import sys
import json
from pathlib import Path

import bpy
from mathutils.bvhtree import BVHTree
import numpy as np

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here.parent/"awakening"),str(here.parents[1])]
from sculpt import project

out = Path(bpy.data.filepath).parent
base = Path(sys.argv[-1])


def evaluate(source, baseline=False):
    bpy.ops.wm.open_mainfile(filepath=str(source),use_scripts=False)
    scene = bpy.context.scene
    ctrl = bpy.data.objects["00 | ANIME HD"]
    graph = bpy.context.evaluated_depsgraph_get()
    meshes = [o for o in scene.objects if o.type=="MESH"]
    def fetch(key):
        return next(o for o in meshes if o.name.startswith(key))
    def p(o):
        return project(o.evaluated_get(graph))
    def update(**kw):
        for k,v in kw.items():
            ctrl[k]=v
        ctrl.update_tag()
        bpy.context.view_layer.update()
    views = {}
    head = fetch("Head")
    eyes = [o for o in meshes if o.name.startswith("Iris")]
    prior = None
    for i in ([3] if baseline else [1,2,3]):
        update(Variante=i)
        h = p(head)
        mouth = p(fetch("Lips"))
        aperture = [p(o).reshape(105,57,3) for o in eyes]
        ring = h.reshape(250,160,3)
        chin = h[:,1].max()
        height = chin-5
        centers = [e[52,28] for e in aperture]
        rx = abs(centers[0][0]-centers[1][0])
        values = dict(eye_distance=rx,opening_width=np.ptp(aperture[0][:,:,0]),
                      eye_y=centers[0][1],opening_height=np.ptp(aperture[0][52,:,1]),
                      chin_y=chin,nose_y=h[np.argmin(h[:,2]),1],nose_depth=-h[:,2].min(),
                      lip_depth=-mouth[:,2].min(),mouth_width=np.ptp(mouth[:,0]))
        for y in (98,116,124):
            values["width_y"+str(y)]=np.ptp(ring[np.argmin(abs(ring[:,0,1]-y)),:,0])
        metric = {key:round(float(value),4) for key,value in values.items()}
        metric["normalized"] = dict(eye_distance=round(float(rx/height),5),
                                    mouth_width=round(float(values["mouth_width"]/height),5),
                                    opening_width=round(float(values["opening_width"]/height),5))
        if prior is not None:
            metric["vs_previous_peak_head_mm"] = round(float(np.linalg.norm(h-prior,axis=1).max()*2),4)
        prior = h
        metric["gaze"] = []
        uv = [np.array([entry.uv[:] for entry in o.evaluated_get(graph).data.uv_layers.active.data])
              for o in eyes]
        for x,y in [(2.,1.),(0.,1.),(1.,2.),(1.,0.),(2.,2.),(0.,0.)]:
            update(VistaX=x,VistaY=y)
            step = []
            for j,o in enumerate(eyes):
                grid = p(o).reshape(105,57,3)
                delta = (grid-aperture[j])*2
                if not baseline:
                    assert np.max(abs(delta[[0,-1]]))<1.e-4
                    assert np.linalg.norm(delta[52,28])>1
                    assert np.min(np.diff(abs(grid[:,28,0])))>0
                    assert np.min(np.diff(grid[1:-1,:,1],axis=1))>0
                    assert np.array_equal(uv[j],np.array([entry.uv[:] for entry in
                        o.evaluated_get(graph).data.uv_layers.active.data]))
                step.append(delta[52,28].round(4).tolist())
            metric["gaze"].append(dict(input=[x,y],delta_mm_xyz_design=step))
        update(VistaX=1.,VistaY=1.)
        for j,o in enumerate(eyes):
            np.testing.assert_allclose(p(o),aperture[j].reshape(-1,3),atol=1e-5)
        views[str(i)] = metric
    result = dict(units="2 mm, x lateral, y downward, z depth, origin y=904 at ground",
                  height_reference="chin_y minus nominal hairline top y=5",candidates=views)
    if not baseline:
        body = fetch("Anatomy")
        geom = body.evaluated_get(graph).data
        points = p(body)
        edges = np.empty((len(geom.edges),2),"i")
        geom.edges.foreach_get("vertices",edges.ravel())
        result["finger_sections"] = {}
        for side in (-1,1):
            ids = (points[:,0]*side>116)&(points[:,1]>408)&(points[:,1]<450)
            # Components in the distal slice only, thumb included.
            adj = {i:[] for i in np.flatnonzero(ids)}
            for a,b in edges[ids[edges].all(1)]:
                adj[a].append(b)
                adj[b].append(a)
            counts = []
            while adj:
                group = {next(iter(adj))}
                queue = list(group)
                for i in queue:
                    for j in adj.pop(i):
                        if j not in group:
                            group.add(j)
                            queue.append(j)
                counts.append(len(group))
            result["finger_sections"][side] = sorted(counts)
            print("FINGERS",side,counts)
            assert len(counts)==5
        tree = BVHTree.FromObject(body,graph)
        distances = {}
        for o in meshes:
            if (o.users_collection[0].name[:2] not in ("05","06","07","08","11","12","10")
                    and not o.name.startswith("Bangle")):
                continue
            vs = o.evaluated_get(graph).data.vertices
            mm = np.array([(v.co-q).dot(n)*1000 for v in vs
                           for q,n,_,_ in [tree.find_nearest(v.co)]])
            distances[o.name] = dict(min_mm=round(float(mm.min()),4),sampled=len(vs),
                                     inside=int((mm<-.01).sum()))
        result["contacts"] = distances
        print("CONTACT",[(k,v) for k,v in distances.items() if v["inside"]])
    path = out/("base_landmarks.json" if baseline else "landmarks.json")
    path.write_text(json.dumps(result,indent=2))


master = Path(bpy.data.filepath)
evaluate(base,True)
evaluate(master)
