"""Fit reviewed cross-sections to uncalibrated alpha silhouettes, in reference units."""
import numpy as np
import json
from pathlib import Path
from PIL import Image
from scipy.interpolate import PchipInterpolator


def observations(path, axis, height):
    with Image.open(path) as image:
        if "A" not in image.getbands():
            raise ValueError("Se necesita una vista recortada con canal alfa.")
        mask = np.asarray(image.getchannel("A")) >= 128
    rows = []
    for row in mask:
        edges = np.flatnonzero(np.diff(np.r_[False, row, False]))
        rows.append((edges-axis)*height/len(mask))
    return rows


def fit_sections(anchors, views, height, limit=.12):
    """Rows are height from crown, lateral center, depth center, half width and half depth.

    Side pose can translate independently. Only use unambiguous, locally compatible
    spans. Confidence flags are manual exclusions for hair, arms and foreshortening.
    """
    rows = np.array(anchors,dtype=float)
    if (rows.ndim!=2 or rows.shape[1]!=7 or len(rows)<2 or not np.isfinite(rows).all()
            or np.any(np.diff(rows[:,0])<=0) or np.min(rows[:,3:5])<=0
            or not 0<=limit<=.3 or height<=0):
        raise ValueError("Secciones anatómicas inválidas.")
    evidence = []
    for i,(y,x,z,rx,rz,frontal,profile) in enumerate(rows):
        for axis,r,enabled in [(3,rx,frontal),(4,rz,profile)]:
            if not enabled:
                continue
            samples = []
            for name in (("front","back") if axis==3 else ("side",)):
                if name not in views:
                    continue
                series = views[name]
                j = round(y/height*(len(series)-1))
                if j<1 or j+1>=len(series):
                    continue
                for edges in series[j-1:j+2]:
                    for left,right in edges.reshape(-1,2):
                        observed = (right-left)*.5
                        if axis==3:
                            if x==0 and not left<0<right:
                                continue
                            if x and abs((right+left)/2-x)>r*.6:
                                continue
                        if abs(observed/r-1)<.27:
                            samples.append(observed)
            if samples:
                target = float(np.median(samples))
                rows[i,axis] += .8*np.clip(target-r,-r*limit,r*limit)
                evidence.append(dict(row=i,axis=axis,prior=r,observed=target,fit=rows[i,axis]))
    return rows[:,:5],evidence


def surface(parts, step=2., max_cells=16000000):
    """Smooth union of bilateral anatomical sections. Inputs must share a sagittal plane."""
    from skimage.measure import marching_cubes
    if not np.isfinite(step) or step<=0:
        raise ValueError("Resolución inválida.")
    points = np.vstack([p for p,_ in parts])
    margin = 5*step+max(k for _,k in parts)
    low = np.array([0,points[:,0].min()-margin,(points[:,2]-points[:,4]).min()-margin])
    high = np.array([(points[:,1]+points[:,3]).max(),points[:,0].max(),
                     (points[:,2]+points[:,4]).max()])+margin
    shape = np.ceil((high-low)/step)+1
    if not np.isfinite(shape).all() or np.prod(shape)>max_cells:
        raise ValueError("La resolución excede el presupuesto de memoria.")
    field = np.full(shape.astype(int),1e4,dtype=np.float32)
    x,y,z = [a+np.arange(n,dtype=np.float32)*step for a,n in zip(low,field.shape)]
    for p,k in parts:
        if k<=0:
            raise ValueError("El radio de unión debe ser positivo.")
        ix = np.where((x>=min(p[:,1]-p[:,3])-margin)&(x<=max(p[:,1]+p[:,3])+margin))[0]
        iz = np.where((z>=min(p[:,2]-p[:,4])-margin)&(z<=max(p[:,2]+p[:,4])+margin))[0]
        iy = np.where((y>=p[0,0]-margin)&(y<=p[-1,0]+margin))[0]
        cx,cz,w,d = PchipInterpolator(p[:,0],p[:,1:],axis=0)(np.clip(y[iy],p[0,0],p[-1,0])).T
        dx = ((x[ix,None]-cx)/w)**2
        dz = ((z[None,iz]-cz[:,None])/d[:,None])**2
        distance = (np.sqrt(dx[:,:,None]+dz)-1)*np.minimum(w,d)[:,None]
        distance = np.maximum(distance,np.maximum(p[0,0]-y[iy],y[iy]-p[-1,0])[:,None])
        window = field[ix[0]:ix[-1]+1,iy[0]:iy[-1]+1,iz[0]:iz[-1]+1]
        window[:] = np.minimum(window,distance)-np.maximum(0,k-np.abs(window-distance))**2/(4*k)
    mirrored = np.concatenate([field[:0:-1],field],axis=0)
    vertices,faces,_,_ = marching_cubes(mirrored,0,spacing=(step,)*3,allow_degenerate=False)
    vertices += low-[step*(len(x)-1),0,0]
    return vertices,faces


def reconstruct(profile, destination, cancelled=lambda:False):
    """Rebuild reviewed anatomy from local data only, never execute a project script."""
    import trimesh
    from trimesh.smoothing import filter_taubin

    profile = Path(profile)
    spec = json.loads(profile.read_text(encoding="utf-8-sig"))
    if spec.get("version") != 1:
        raise ValueError("Se necesita un perfil de secciones v1 con vistas revisadas.")
    height = float(spec["height"])
    scale = float(spec["meters_per_unit"])
    if not np.isfinite([height,scale]).all() or min(height,scale)<=0 or not 1<=len(spec["parts"])<=100:
        raise ValueError("Altura o cantidad de regiones inválida.")
    views = {}
    for name in ("front","side","back"):
        if name in spec["axes"]:
            views[name] = observations(profile.parent/(name+".png"),spec["axes"][name],height)
    if not {"front","side"} <= views.keys():
        raise ValueError("Se requieren vistas frontal y lateral limpias.")
    report = {}
    parts = []
    for name,part in spec["parts"].items():
        if cancelled():
            return
        rows,evidence = fit_sections(part["anchors"],views,height)
        report[name] = evidence
        parts.append((rows,float(part["blend"])))
    if not any(report.values()):
        raise ValueError("Las siluetas no sustentan ningún ajuste. Verifica las secciones.")
    vertices,faces = surface(parts,float(spec["step"]))
    if cancelled():
        return
    model = trimesh.Trimesh(vertices,faces,process=False)
    filter_taubin(model,iterations=14)
    if not model.is_volume or model.body_count!=1:
        raise ValueError("La superficie no es un volumen continuo. Revisa las uniones.")
    if cancelled():
        return
    dest = Path(destination)
    dest.mkdir(parents=True,exist_ok=False)
    np.savez(dest/"anatomy.npz",vertices=model.vertices,faces=model.faces)
    (dest/"fit.json").write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf8")
    # Convert image Y down / depth away to glTF Y up / +Z toward the viewer.
    model.vertices = (model.vertices-[0,height,0])*[1,-1,-1]*scale
    model.export(dest/"anatomy.glb")
    return dest/"anatomy.glb"
