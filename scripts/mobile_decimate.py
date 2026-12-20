"""Simplify indexed, UV-split triangles in the configured MeshLab runtime."""
import numpy as np


def _reduce_interior(xyz, faces, uv, target, pinned):
    """Collapse disjoint interior edges, locking the boundary of a facial edit."""
    faces=faces.copy()
    while len(faces)>target:
        edges=np.sort(np.vstack((faces[:,[0,1]],faces[:,[1,2]],faces[:,[2,0]])),axis=1)
        edges,counts=np.unique(edges,axis=0,return_counts=True)
        locked=pinned.copy()
        locked[edges[counts!=2].ravel()]=True
        candidates=edges[(counts==2)&~locked[edges].any(axis=1)]
        if not len(candidates):
            raise ValueError("Sin aristas interiores suficientes para el presupuesto.")
        neighbours=[set() for _ in xyz]
        incident=[[] for _ in xyz]
        for i,j in edges:
            neighbours[i].add(j)
            neighbours[j].add(i)
        for face_id,tri in enumerate(faces):
            for i in tri:
                incident[i].append(face_id)
        diff=xyz[candidates[:,0]]-xyz[candidates[:,1]]
        duv=uv[candidates[:,0]]-uv[candidates[:,1]]
        cost=(diff*diff).sum(1)+.01*np.ptp(xyz,axis=0).max()**2*(duv*duv).sum(1)
        remap=np.arange(len(xyz))
        collapsed=0
        for i,j in candidates[np.argsort(cost)]:
            if locked[i] or locked[j] or len(neighbours[i]&neighbours[j])!=2:
                continue
            local=faces[incident[j]]
            local=local[~(local==i).any(1)]
            moved=np.where(local==j,i,local)
            def normals(points):
                return np.cross(points[:,1]-points[:,0],points[:,2]-points[:,0])
            before,after=normals(xyz[local]),normals(xyz[moved])
            if np.any((before*after).sum(1)<=0):
                continue
            remap[j]=i
            locked[list(neighbours[i]|neighbours[j])]=True
            collapsed+=1
            if len(faces)-2*collapsed<=target:
                break
        if not collapsed:
            raise ValueError("La reducción requeriría alterar el contorno o invertir caras.")
        faces=remap[faces]
        faces=faces[(faces[:,0]!=faces[:,1])&(faces[:,1]!=faces[:,2])&(faces[:,0]!=faces[:,2])]
    ids,indices=np.unique(faces,return_inverse=True)
    return ids,indices.reshape(-1,3)


def decimate(xyz, faces, uv, target, pinned):
    if pinned.any():
        return _reduce_interior(xyz,faces,uv,target,pinned)
    import pymeshlab as pm
    session=pm.MeshSet()
    if len(xyz)>=2**24:
        raise ValueError("Demasiados vértices por pieza para identificar los extremos.")
    shifts=np.array([0,8,16])
    rgb=((np.arange(len(xyz))[:,None]>>shifts)&255)/255.
    session.add_mesh(pm.Mesh(vertex_matrix=xyz,face_matrix=faces,v_tex_coords_matrix=uv,
                             v_color_matrix=np.column_stack((rgb,np.ones(len(xyz)))),
                             v_scalar_array=pinned.astype(float)))
    session.meshing_decimation_quadric_edge_collapse(targetfacenum=target,optimalplacement=False,
                                                      preservenormal=True,preservetopology=True,
                                                      selected=False)
    mesh=session.current_mesh()
    ids=(np.rint(mesh.vertex_color_matrix()[:,:3]*255).astype(int)<<shifts).sum(1)
    if (ids.max()>=len(xyz) or not np.array_equal(xyz[ids],mesh.vertex_matrix())
            or not np.array_equal(uv[ids],mesh.vertex_tex_coord_matrix())):
        raise ValueError("El reductor modificó los extremos o las UV.")
    return ids,mesh.face_matrix()


if __name__=='__main__':
    import sys
    with np.load(sys.argv[1],allow_pickle=False) as data:
        ids,faces=decimate(data['xyz'],data['faces'],data['uv'],int(data['target'].item()),
                                 data['pinned'])
    np.savez(sys.argv[2],ids=ids,faces=faces)
