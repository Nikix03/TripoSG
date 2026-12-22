"""Coordinate-independent patch deformation and projected landmark comparisons."""
from dataclasses import dataclass
import numpy as np


@dataclass(frozen=True)
class Eye:
    center: float
    half_width: float
    height: float
    mid_y: float
    tilt: float
    bulge: float

    def __post_init__(self):
        values = tuple(vars(self).values())
        if (not np.isfinite(values).all() or self.center <= self.half_width
                or min(self.height, self.half_width, self.bulge) <= 0):
            raise ValueError("Invalid orbital calibration")

    def line(self, t, upper, closed=False):
        # A broader lower arc and a lifted lateral canthus.
        shape = np.maximum(0., 1-t*t)
        edge = self.mid_y+.02*self.height-self.tilt*t+.47*t*t
        if closed:
            return edge+.218*self.height*shape
        return edge+self.height*(-.542*shape**.66 if upper else .458*shape**.48)

    def patch(self, side, depth, closed=False, resolution=(105,57)):
        if side not in (-1,1) or min(resolution)<3:
            raise ValueError("Invalid side or grid")
        t,v = np.meshgrid(np.linspace(-1,1,resolution[0]),
                          np.linspace(0,1,resolution[1]),indexing="ij")
        x = side*(self.center+t*self.half_width)
        y = (1-v)*self.line(t,True,closed)+v*self.line(t,False,closed)
        if closed:
            y += (v-.5)*.008*self.height
        dome = np.sin(np.pi*v)*(1-t*t)
        z = depth(x,y)+(.019*self.height if closed else -.03*self.height-self.bulge*dome)
        return np.stack((x,y,z),axis=2)


def look_at(patch, horizontal, vertical):
    """Resample points on a curved rectangular lattice, preserving its UVs and corners.

    Axis signs follow the lattice, not world space. The derivative of each
    warp stays positive over the permitted range. The boundary moves only
    along itself. Supports world or object coordinates and either handedness.
    """
    grid = np.asarray(patch,dtype=float)
    if (grid.ndim!=3 or grid.shape[-1]!=3 or min(grid.shape[:2])<3 or
            not np.isfinite(grid).all() or not -1<=horizontal<=1 or not -1<=vertical<=1):
        raise ValueError("Invalid grid or gaze")
    coords = []
    for count, amount in zip(grid.shape[:2],(.119*horizontal,.099*vertical)):
        t = np.linspace(0,1,count)
        sample = (t+amount*4*t*(1-t))*(count-1)
        index = np.minimum(sample.astype(int),count-2)
        coords.append((index,sample-index))
    (a,u),(b,v) = coords
    col = grid[a]*(1-u[:,None,None])+grid[a+1]*u[:,None,None]
    return col[:,b]*(1-v[None,:,None])+col[:,b+1]*v[None,:,None]


def spline(rows, t):
    rows = np.asarray(rows,float)
    if len(rows)<2 or not np.isfinite(rows).all():
        raise ValueError("Need at least two finite anchors")
    t = np.clip(t,0,1)*(len(rows)-1)
    i = np.minimum(t.astype(int),len(rows)-2)
    f = (t-i)[...,None]
    a,b,c,d = (rows[np.clip(i+j,0,len(rows)-1)] for j in (-1,0,1,2))
    return b+.5*f*(c-a+f*(2*a-5*b+4*c-d+f*(3*(b-c)+d-a)))


def ribbon(rows, rings, segments, normal):
    """Sweep a variable-width flattened lock through (x,y,z,width,depth) anchors."""
    if rings<3 or segments<6:
        raise ValueError("Not enough rings or segments")
    path = spline(rows,np.linspace(0,1,rings))
    tangent = np.gradient(path[:,:3],axis=0)
    def unit(v):
        lengths = np.linalg.norm(v,axis=1,keepdims=True)
        if np.any(lengths<1e-8):
            raise ValueError("Ambiguous ribbon frame")
        return v/lengths
    along = unit(tangent)
    across = unit(np.cross(along,normal))
    n = np.cross(across,along)
    theta = 2*np.pi*np.arange(segments)/segments
    u,v = np.cos(theta)[None,:],np.sin(theta)[None,:]
    w = np.maximum(.023,path[:,3:4])*u
    h = np.maximum(.019,path[:,4:5])*(v-.28*u*u)
    return (path[:,None,:3]+w[:,:,None]*across[:,None]+h[:,:,None]*n[:,None]).reshape(-1,3)


def envelope(rgb, rows, threshold=75):
    """Estimate horizontal silhouette spans against a dark background."""
    array = np.asarray(rgb)
    if array.ndim!=3 or array.shape[2]!=3 or not 0<threshold<255:
        raise ValueError("Expected RGB and an 8-bit threshold")
    mask = array.max(2)>threshold
    h,w = mask.shape
    spans = []
    for f in rows:
        if not 0<=f<=1:
            raise ValueError("Invalid row")
        y = round(f*(h-1))
        ids = np.flatnonzero(mask[max(0,y-1):y+2].mean(0)>.5)
        spans.append([round(ids[0]/w,5),round((ids[-1]+1)/w,5)] if len(ids) else None)
    return spans


def span_error(reference, model):
    if len(reference)!=len(model):
        raise ValueError("Mismatched samples")
    valid = [(a,b) for a,b in zip(reference,model) if a and b]
    if not valid:
        return None
    offsets = [abs(x-y) for a,b in valid for x,y in zip(a,b)]
    return round(float(np.mean(offsets)),5)
