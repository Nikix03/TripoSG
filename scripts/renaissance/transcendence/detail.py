"""Accessory layers, vertex-preserving trims and secondary hair geometry."""
from collections import defaultdict
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from materials import paint
from locks import pigment
from model import ribbon
from finish import wisp


def geometry(group,name,points,faces,material):
    data = bpy.data.meshes.new(name)
    data.from_pydata(points,[],faces)
    data.update()
    data.polygons.foreach_set("use_smooth",np.ones(len(faces),bool))
    data.materials.append(material)
    ob = bpy.data.objects.new(name,data)
    group.objects.link(ob)
    return ob


def underlayers(scene):
    group = bpy.data.collections.new("11 | Contours")
    scene.collection.children.link(group)
    silk = bpy.data.materials["HD_Silk"]
    for side in (-1,1):
        for name,rows,normal in [
            ("Sweep",[(4,12,-5,3,.66),(22,15,-15,6,2.1),(36,27,-25,8,2.9),
                      (45,42,-29,11,3.54),(51,62,-27,10,3.46),(55,78,-16,8.46,2.9),
                      (57,90,-1,6.48,2.25),(58,99,20,2.9,1.2),(53,99,34,.06,.04)],[side*.93,0,-.4]),
            ("Temple veil",[(8,11,1,4,1.1),(25,16,-4,12,3.3),(42,34,-9,16,4.2),
                            (50,55,-12,17,4.3),(52,73,-6,15,4.2),(54,85,10,12,3.8),
                            (51,94,30,7,2.7),(49,94,53,.06,.04)],[side,0,-.28]),
            ("Back veil",[(2,10,11,3,1),(18,17,45,13,4.5),(24,48,65,19,6),
                          (23,91,76,18,5.3),(17,128,96,18,4.4),(8,159,107,11,3.1),
                          (2,186,123,4,1.5),(6,193,126,.04,.03)],[side*.25,0,1]),
            ("Rear wave",[(23,19,31,3,.71),(32,48,58,11,4),(41,87,75,12,4),
                          (31,123,96,14,4.4),(21,152,111,14,4.5),(29,184,123,13,3.9),
                          (45,207,129,12,3.3),(38,238,133,10,3.1),(19,258,138,5,2),
                          (12,276,129,2,1.1),(17,285,116,.05,.04)],[side*.38,0,1])]:
            rows = np.array(rows,float)
            rows[:,0] *= side
            p = ribbon(rows,89,24,normal)
            fs = [(k*24+j,k*24+(j+1)%24,(k+1)*24+(j+1)%24,(k+1)*24+j)
                  for k in range(88) for j in range(24)]
            fs += [list(reversed(range(24))),list(range(88*24,89*24))]
            ob = geometry(group,name,(p[:,[0,2,1]]*[1,1,-1]+[0,0,904])*.002,fs,silk)
            paint(ob.data,pigment(name,p))
            ob["HairGroup"] = name+(".L" if side>0 else ".R")
            root = ob.vertex_groups.new(name="Root")
            for k in range(13):
                root.add(list(range(k*24,(k+1)*24)),1-k/13,"REPLACE")
            mod = ob.modifiers.new("Finish","SUBSURF")
            mod.levels = mod.render_levels = 1
        wisp(group,[(1,11,-3),(10,5.9,-12),(26,12,-25),(43,34,-31),(56,66,-33),(69,77,-21)],
             .31,[1,.41,.25],silk,side)
        wisp(group,[(6,24,-33),(15,37,-52),(20,53,-53),(29,71,-47),(41,81,-37)],
             .42,[.95,.34,.23],silk,side)


def boundary_loops(mesh):
    links = defaultdict(list)
    ids = np.empty(len(mesh.loops),"i")
    mesh.loops.foreach_get("edge_index",ids)
    for index in np.flatnonzero(np.bincount(ids,minlength=len(mesh.edges))==1):
        a,b = mesh.edges[int(index)].vertices
        links[a].append(b)
        links[b].append(a)
    visited = set()
    for first in links:
        if first in visited:
            continue
        loop = []
        v = first
        while v not in visited and len(links[v])==2:
            visited.add(v)
            loop.append(v)
            v = next((w for w in links[v] if len(loop)==1 or w!=loop[-2]),first)
        if v==first and len(loop)>100:
            yield loop


def piping(scene):
    group = bpy.data.collections.new("12 | Tailoring")
    scene.collection.children.link(group)
    graph = bpy.context.evaluated_depsgraph_get()
    body = next(o for o in scene.objects if o.name.startswith("Anatomy"))
    tree = BVHTree.FromObject(body,graph)
    material = bpy.data.materials["Orchid"]
    for name in ("Bodice","Briefs"):
        garment = bpy.data.objects[name]
        data = garment.evaluated_get(graph).data
        for loop in boundary_loops(garment.data):
            p = np.array([data.vertices[i].co[:] for i in loop])
            for _ in range(8):
                p = .25*np.roll(p,1,axis=0)+.5*p+.25*np.roll(p,-1,axis=0)
            mid,normal = [],[]
            for point in p:
                q,n,_,_ = tree.find_nearest(Vector(point))
                mid.append(q+n*.00218)
                normal.append(n)
            mid = np.array(mid)
            normal = np.array(normal)
            across = np.cross(normal,np.roll(mid,-1,axis=0)-np.roll(mid,1,axis=0))
            across /= np.maximum(1e-8,np.linalg.norm(across,axis=1,keepdims=True))
            angles = np.linspace(0,2*np.pi,10,endpoint=False)
            vertices = mid[:,None]+.00264*across[:,None]*np.cos(angles)[None,:,None]
            vertices += .00116*normal[:,None]*np.sin(angles)[None,:,None]
            if name=="Bodice":
                vertices[:,:,1] -= .006*(mid[:,1,None]<0)*np.exp(-(mid[:,0,None]/.012)**2-((mid[:,2,None]-1.372)/.022)**2)
            faces = [(i*10+j,i*10+(j+1)%10,(i+1)%len(p)*10+(j+1)%10,(i+1)%len(p)*10+j)
                     for i in range(len(p)) for j in range(10)]
            geometry(group,"Satin "+name,vertices.reshape(-1,3),faces,material)


def earring_details(scene):
    group = bpy.data.collections.new("13 | Earrings")
    scene.collection.children.link(group)
    metal = bpy.data.materials["Amber gold"]
    for s in (-1,1):
        paths = [[(42,97,-2),(43,99,-10),(43,102,-18)],
                 [(44,110,-21),(44,111,-24),(44,111,-29)]]
        # Thin bail, central eye and repeated bead rims around the original Hamsa.
        for center,radius in [(108.6,1.28),(117,2.31),(117,1.38),(122,.76)]:
            paths.append([(44+radius*np.cos(a),center+radius*np.sin(a),-30.45)
                          for a in np.linspace(0,2*np.pi,29)])
        paths.append([(44,117,-25),(44,117,-27),(44,117,-29)])
        for index,path in enumerate(paths):
            p = np.array(path,float)
            p[:,0] *= s
            tangent = np.gradient(p,axis=0)
            tangent /= np.linalg.norm(tangent,axis=1,keepdims=True)
            u = np.cross(tangent,[1,0,0] if index<2 or index==6 else [0,0,1])
            u /= np.maximum(np.linalg.norm(u,axis=1,keepdims=True),1.e-8)
            v = np.cross(tangent,u)
            angles = np.arange(8)*np.pi/4
            radius = (.46,.41,.29,.29,.225,.23,1.47)[index]
            r = p[:,None]+radius*(u[:,None]*np.cos(angles)[None,:,None]+v[:,None]*np.sin(angles)[None,:,None])
            fs = [(k*8+j,k*8+(j+1)%8,k*8+(j+1)%8+8,k*8+j+8) for k in range(len(p)-1) for j in range(8)]
            geometry(group,"Bail",(r.reshape(-1,3)[:,[0,2,1]]*[1,1,-1]+[0,0,904])*.002,fs,metal)



def separate_digits(body):
    """Non-destructive clearance of the two residual index/middle bridges in 016."""
    for side in (-1,1):
        # A slim tapered wedge through the web. The unlinked operand is kept by the modifier.
        rows = [(140.84,403.5,.14),(141.18,404,.75),(141.54,407,1.02),
                (142.36,414.6,1.24),(143.45,419,.8)]
        outline = [(x-w,y) for x,y,w in rows]+[(x+w,y) for x,y,w in reversed(rows)]
        n = len(outline)
        vertices = [(side*x*.002,z,(904-y)*.002) for z in (-.08,-.036) for x,y in outline]
        faces = [tuple(reversed(range(n))),tuple(range(n,2*n))]
        faces += [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
        data = bpy.data.meshes.new("Index clearance")
        data.from_pydata(vertices,[],faces if side==-1 else [f[::-1] for f in faces])
        data.materials.append(body.data.materials[0])
        data.polygons.foreach_set("use_smooth",np.ones(len(faces),bool))
        paint(data,np.tile([1.,.486,.395],(len(vertices),1)))
        tool = bpy.data.objects.new("Index clearance",data)
        tool.use_fake_user = True
        cut = body.modifiers.new("Index clearance","BOOLEAN")
        cut.operation = "DIFFERENCE"
        cut.solver = "EXACT"
        cut.object = tool
