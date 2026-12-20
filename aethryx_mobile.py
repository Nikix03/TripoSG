"""Build an opaque, diffuse mobile copy of a native skinned GLB."""
from io import BytesIO
import math

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

from aethryx_focus import audit
from aethryx_rig import _batch_skin_nodes, _coalesce_material_slots


def _reduce(g, primitive, target, facial_faces=None):
    from scripts.mobile_decimate import decimate
    attrs = primitive['attributes']
    xyz = g.packed(attrs['POSITION'])
    uv = g.packed(attrs['TEXCOORD_0'])
    faces = g.packed(primitive['indices']).reshape(-1, 3)
    # Small articulated components (especially fingers) can collapse to tips
    # while a parent-joint rotation still passes a whole-renderer motion check.
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    joints = g.packed(attrs['JOINTS_0'])
    weights = g.packed(attrs['WEIGHTS_0'])
    counts = np.bincount(joints[weights>.01], minlength=int(joints.max())+1)
    rare = ((weights>.01) & (counts[joints]<=80)).any(axis=1)
    edges = faces[:,[0,1,2]].ravel()
    graph = coo_matrix((np.ones(len(edges),bool),(edges,faces[:,[1,2,0]].ravel())),
                       shape=(len(xyz),len(xyz)))
    _, component = connected_components(graph,directed=False)
    keep = np.isin(component[faces[:,0]],component[rare])
    if facial_faces is not None:
        keep |= facial_faces
    if keep.all() or keep.sum()>=target:
        raise ValueError("El presupuesto no conserva las piezas articuladas pequeñas.")
    working_ids, local = np.unique(faces[~keep],return_inverse=True)
    pinned=np.isin(working_ids,faces[keep])
    args=(xyz[working_ids],local.reshape(-1,3),uv[working_ids],int(target-keep.sum()),pinned)
    try:
        points,tex,triangles=decimate(*args)
    except ModuleNotFoundError as exc:
        if exc.name!='pymeshlab':
            raise
        from pathlib import Path
        import subprocess
        from tempfile import TemporaryDirectory
        from aethryx_runtime import resolve_generation_python,find_script
        python=resolve_generation_python()
        script=find_script('scripts/mobile_decimate.py')
        if not python or not script:
            raise ValueError("Configura el runtime de generación con PyMeshLab para Mobile.") from exc
        with TemporaryDirectory() as tmp:
            src,dst=Path(tmp)/'input.npz',Path(tmp)/'output.npz'
            np.savez(src,xyz=args[0],faces=args[1],uv=args[2],target=args[3],pinned=args[4])
            subprocess.run([str(python),'-I',str(script),str(src),str(dst)],check=True,timeout=180,
                           creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            with np.load(dst,allow_pickle=False) as data:
                points,tex,triangles=data['xyz'],data['uv'],data['faces']
    # Identify original endpoints in both rest space and UV space across seams.
    distance, nearest = cKDTree(np.column_stack((xyz[working_ids], uv[working_ids]))).query(
        np.column_stack((points,tex)))
    if distance.max() > 1e-7:
        raise ValueError("La simplificación movió anclas o coordenadas UV.")
    restored = working_ids[nearest][triangles]
    if facial_faces is not None:
        boundary = np.intersect1d(faces[keep],working_ids)
        if not np.isin(boundary,restored).all():
            raise ValueError("La reducción alteraría el contorno de la expresión.")
    ids, remapped = np.unique(np.vstack((faces[keep],restored)),return_inverse=True)
    for group in [attrs, *primitive.get('targets', [])]:
        for key, index in group.items():
            spec = g.document['accessors'][index]
            group[key] = g.accessor(g.packed(index)[ids], spec['type'], spec['componentType'],
                                    bounds=key == 'POSITION')
    primitive['indices'] = g.accessor(remapped.ravel(), 'SCALAR', 5125, bounds=True)


def _compact(g):
    doc = g.document
    refs = []
    for mesh in doc['meshes']:
        for p in mesh['primitives']:
            refs.append((p, 'indices'))
            for group in [p['attributes'], *p.get('targets', [])]:
                refs.extend((group, k) for k in group)
    refs.extend((s, 'inverseBindMatrices') for s in doc['skins'] if 'inverseBindMatrices' in s)
    for anim in doc.get('animations', []):
        for sampler in anim['samplers']:
            refs.extend((sampler, key) for key in ('input','output'))
    accessors = sorted({group[key] for group, key in refs})
    renumber = {old: i for i, old in enumerate(accessors)}
    for group, key in {(id(group),key):(group,key) for group,key in refs}.values():
        group[key] = renumber[group[key]]
    doc['accessors'] = [doc['accessors'][i] for i in accessors]
    views = {}
    binary = bytearray()
    for item in [*doc['accessors'], *doc['images']]:
        old = item['bufferView']
        if old not in views:
            spec = doc['bufferViews'][old].copy()
            offset = spec.get('byteOffset', 0)
            binary.extend(bytes(-len(binary) % 4))
            spec['byteOffset'] = len(binary)
            binary.extend(g.binary[offset:offset+spec['byteLength']])
            views[old] = (len(views), spec)
        item['bufferView'] = views[old][0]
    doc['bufferViews'] = [spec for _, spec in views.values()]
    g.binary = binary


def mobile_copy(content, budget=19500):
    """Preserve facial deltas, joints and animation on compatible sibling meshes."""
    g = audit(content)
    doc = g.document
    nodes = doc['nodes']
    owners = [i for i,n in enumerate(nodes) if 'mesh' in n]
    animated = {c['target'].get('node') for a in doc.get('animations', []) for c in a['channels']}
    if (not owners or len(doc.get('skins', [])) != 1 or doc.get('extensionsUsed')
            or sorted(nodes[i]['mesh'] for i in owners) != list(range(len(doc['meshes'])))
            or any(nodes[i].get('skin') != 0 or set(nodes[i]) - {'mesh','skin','name'} for i in owners)
            or animated.intersection(owners)
            or len(owners)>1 and not any(set(owners)<=set(n.get('children', [])) for n in nodes)):
        raise ValueError("Mobile requiere mallas hermanas con la misma piel y transformación local identidad.")
    if any(any(m.get('weights', [])) for m in doc['meshes']):
        raise ValueError("La copia requiere una pose facial de reposo neutra.")
    pieces = [p for m in doc['meshes'] for p in m['primitives']]
    sizes = []
    for p in pieces:
        if (p.get('mode',4)!=4 or 'indices' not in p or set(p['attributes']) !=
                {'POSITION','NORMAL','JOINTS_0','WEIGHTS_0','TEXCOORD_0'}):
            raise ValueError("Se requieren triángulos con una UV y cuatro influencias.")
        sizes.append(g.packed(p['indices']).size//3)
    protected = [any(np.any(g.packed(i)) for t in p.get('targets',[]) for i in t.values()) for p in pieces]
    reserved = sum(n for n, keep in zip(sizes,protected) if keep)
    facial_masks = [None]*len(pieces)
    locked = [n if keep else 0 for n,keep in zip(sizes,protected)]
    if reserved > budget:
        for i,p in enumerate(pieces):
            if not protected[i]:
                continue
            active = np.zeros(doc['accessors'][p['attributes']['POSITION']]['count'],bool)
            for target in p['targets']:
                for index in target.values():
                    active |= np.any(g.packed(index)!=0,axis=1)
            mask = active[g.packed(p['indices']).reshape(-1,3)].any(axis=1)
            if not mask.all():
                facial_masks[i]=mask
                protected[i]=False
                locked[i]=int(mask.sum())
        reserved=sum(locked)
        if reserved>budget:
            raise ValueError("La geometría con expresiones ya excede el presupuesto.")
    ratio = min(1., (budget-reserved)/max(1,sum(sizes)-reserved))
    mats = sorted({p['material'] for p in pieces})
    grid = math.ceil(math.sqrt(len(mats)))
    cell = 1024//grid
    atlas = Image.new('RGB',(1024,1024))
    for tile, mat in enumerate(mats):
        material = doc['materials'][mat]
        pbr = material['pbrMetallicRoughness']
        tex = pbr['baseColorTexture']
        if (material.get('alphaMode','OPAQUE')!='OPAQUE' or material.get('doubleSided')
                or tex.get('texCoord',0)!=0 or pbr.get('baseColorFactor',[1]*4)!=[1]*4):
            raise ValueError("Mobile admite materiales opacos con albedo sin tinte.")
        source = doc['textures'][tex['index']]['source']
        view = doc['bufferViews'][doc['images'][source]['bufferView']]
        start = view.get('byteOffset',0)
        with Image.open(BytesIO(g.binary[start:start+view['byteLength']])) as im:
            patch = im.convert('RGB').resize((cell-8,cell-8),Image.Resampling.LANCZOS)
        origin = np.array([tile%grid, tile//grid])*cell
        atlas.paste(Image.fromarray(np.pad(np.array(patch),((4,4),(4,4),(0,0)),mode='edge')), tuple(origin))
        for i,(p, n, keep) in enumerate(zip(pieces,sizes,protected)):
            if p['material']!=mat:
                continue
            if not keep and ratio<1:
                _reduce(g,p,max(1,locked[i]+int((n-locked[i])*ratio)),facial_masks[i])
            attrs=p['attributes']
            uv=g.packed(attrs['TEXCOORD_0'])
            if uv.min()<0 or uv.max()>1:
                raise ValueError("La UV repetida requiere horneado antes de crear el atlas.")
            attrs['TEXCOORD_0']=g.accessor((origin+4+uv*(cell-8))/1024,'VEC2')
    for p in pieces:
        p['material']=0
    stream=BytesIO()
    atlas.save(stream,format='PNG')
    g.binary.extend(bytes(-len(g.binary)%4))
    doc['bufferViews'].append(dict(buffer=0,byteOffset=len(g.binary),byteLength=stream.tell()))
    g.binary.extend(stream.getvalue())
    doc['images']=[dict(bufferView=len(doc['bufferViews'])-1,mimeType='image/png')]
    doc['textures']=[dict(source=0)]
    doc['materials']=[dict(name='Mobile',pbrMetallicRoughness=dict(
        baseColorTexture=dict(index=0),metallicFactor=0.,roughnessFactor=1.))]
    if len(owners)>1:
        _batch_skin_nodes(g,[nodes[i] for i in owners])
        doc['meshes']=[doc['meshes'][-1]]
        nodes[owners[0]]['mesh']=0
    _coalesce_material_slots(g,nodes)
    # Keep the tip transforms as physics endpoints. Only remove a known
    # generated guide's final palette entry if it carries no animation.
    skin = doc['skins'][0]
    palette = skin['joints']
    slots = {node:i for i,node in enumerate(palette)}
    parents = {child:i for i,node in enumerate(nodes) for child in node.get('children',[])}
    tips = {i:slots[parents[node]] for i,node in enumerate(palette)
            if nodes[node].get('extras',{}).get('aethryxPhysicsEndpoint') is True
            and not nodes[node].get('children') and node not in animated and parents.get(node) in slots}
    if tips:
        retained = [i for i in range(len(palette)) if i not in tips]
        order = {old:new for new,old in enumerate(retained)}
        remap = np.array([order[tips.get(i,i)] for i in range(len(palette))])
        for mesh in doc['meshes']:
            for p in mesh['primitives']:
                attrs=p['attributes']
                joints=remap[g.packed(attrs['JOINTS_0'])]
                weights=g.packed(attrs['WEIGHTS_0'])
                for i in range(1,4):
                    for j in range(i):
                        same=joints[:,i]==joints[:,j]
                        weights[same,j]+=weights[same,i]
                        weights[same,i]=0
                attrs['JOINTS_0']=g.accessor(joints,'VEC4',5123)
                attrs['WEIGHTS_0']=g.accessor(weights,'VEC4')
        skin['joints']=[palette[i] for i in retained]
        if 'inverseBindMatrices' in skin:
            skin['inverseBindMatrices']=g.accessor(g.packed(skin['inverseBindMatrices'])[retained],'MAT4')
    triangles=sum(g.packed(p['indices']).size//3 for m in doc['meshes'] for p in m['primitives'])
    if triangles>budget:
        raise ValueError("La topología protegida supera el presupuesto Mobile.")
    _compact(g)
    result=g.encode()
    audit(result)
    return result,atlas,dict(triangles=triangles,original_triangles=sum(sizes),bones=len(doc['skins'][0]['joints']),
                             renderers=len(doc['meshes']),materials=1,atlas=1024)


def export_mobile(data, folder, cancelled, progress):
    import hashlib
    import json
    from pathlib import Path
    from time import monotonic
    from aethryx_blender import find_blender, export_with_blender
    from aethryx_genesis import inference_slot

    blender=find_blender(data.get('executable'))
    if not blender:
        raise FileNotFoundError("Selecciona Blender para exportar el editable Mobile.")
    with inference_slot():
        start=monotonic()
        if cancelled.is_set():
            return None
        progress("Mobile · reduciendo geometría y preparando atlas")
        source=Path(data['source']).read_bytes()
        result,atlas,stats=mobile_copy(source)
        folder.mkdir(parents=True)
        glb=folder/'Avatar_Mobile.glb'
        glb.write_bytes(result)
        atlas.save(folder/'Mobile-Albedo.png')
        for name in ('Avatar_Mobile.blend','Avatar_Mobile.fbx'):
            if cancelled.is_set():
                return None
            report=export_with_blender(blender,glb,folder/name,cancelled,progress=progress)
            if not report:
                return None
            if any(m['invalid_weight_totals'] for m in report['geometry']):
                raise ValueError("Pesos inválidos al exportar Mobile")
        stats.update(profile='Mobile',sha256=hashlib.sha256(result).hexdigest(),
                     source=hashlib.sha256(source).hexdigest(),seconds=monotonic()-start)
        (folder/'build.json').write_text(json.dumps(stats,indent=2),encoding='utf8')
        return glb
