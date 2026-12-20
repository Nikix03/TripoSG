"""Simplify indexed, UV-split triangles in the configured MeshLab runtime."""
import numpy as np


def decimate(xyz, faces, uv, target, pinned):
    import pymeshlab as pm
    session=pm.MeshSet()
    session.add_mesh(pm.Mesh(vertex_matrix=xyz,face_matrix=faces,v_tex_coords_matrix=uv,
                             v_scalar_array=pinned.astype(float)))
    if pinned.any():
        session.compute_selection_by_condition_per_face(condselect='(q0 < 0.5) && (q1 < 0.5) && (q2 < 0.5)')
    session.meshing_decimation_quadric_edge_collapse(targetfacenum=target,optimalplacement=False,
                                                      preservenormal=True,preservetopology=True,
                                                      selected=bool(pinned.any()))
    mesh=session.current_mesh()
    return mesh.vertex_matrix(),mesh.vertex_tex_coord_matrix(),mesh.face_matrix()


if __name__=='__main__':
    import sys
    with np.load(sys.argv[1],allow_pickle=False) as data:
        points,uv,faces=decimate(data['xyz'],data['faces'],data['uv'],int(data['target'].item()),
                                 data['pinned'])
    np.savez(sys.argv[2],xyz=points,uv=uv,faces=faces)
