"""Non-destructive local cage edits for the indexed 015 master (2 mm per unit)."""
import numpy as np

from anime import gauss, ramp
from artistic_controls import add_target, positions


def project(o):
    return positions(o)[:, [0, 2, 1]]*[500, -500, 500]+[0, 904, 0]


def mixed(o):
    # Read the shape stack before modifiers without changing vertex order.
    if not o.data.shape_keys:
        return project(o)
    key = o.shape_key_add(name="Read 015", from_mix=True)
    array = np.empty((len(key.data), 3), "f")
    key.data.foreach_get("co", array.ravel())
    o.shape_key_remove(key)
    return array[:, [0, 2, 1]]*[500, -500, 500]+[0, 904, 0]


def offset(o, delta, ctrl, channel, style=None):
    target = positions(o)+delta[:, [0, 2, 1]]*[.002, .002, -.002]
    suffix = "" if style is None else " "+"ABC"[style]
    return add_target(o, "HD "+channel+suffix, target, ctrl, channel,
                      selector="Variante" if suffix else None,
                      variant=style+1 if suffix else None)


def shape(p, i):
    x, y, z = p.T
    a = abs(x)
    s = np.sign(x)
    front = ramp((-z-2)/21)
    jaw = (.42, .95, 1.33)[i]
    dx = s*front*(.62*gauss(a-30, y-96, 12, 7)
                  -jaw*gauss(a-25, y-114, 15, 11)-.47*gauss(a-9, y-124, 7, 5))
    dy = front*(.62*gauss(a-17, y-119, 13, 8)-(.95, .25, .6)[i]*gauss(a, y-131, 9, 5))
    # Relax the recess below the tip while retaining the small plane at the bridge.
    dz = front*((2.12, 1.72, 1.52)[i]*gauss(x, y-99.4, 4, 4.8)
                -1.2*gauss(x, y-105.7, 4.7, 3.2)-.51*gauss(x, y-109, 9, 6)
                +.55*gauss(x, y-113.6, 8, 2.8)-1.08*gauss(x, y-117, 9, 3.2)
                -.48*gauss(a-21, y-99, 13, 7)-.77*gauss(x, y-60, 26, 16)
                +.35*gauss(x, y-123, 8, 4))
    return p+np.column_stack((dx, dy, dz))


def surface(points):
    # Piecewise bilinear sampling of the reviewed anterior half of the head rings.
    rows = points.reshape(250, 160, 3)[65:157, :40]
    radius = np.arange(0, 41, .125)
    yz = [np.stack([np.interp(radius, row[:, 0], row[:, j]) for row in rows])
          for j in (1, 2)]
    heights = np.arange(60, 110, .125)
    table = np.array([np.interp(heights, y, z) for y, z in zip(yz[0].T, yz[1].T)])

    def sample(x, y):
        u, v = np.clip(abs(x)*8, 0, len(radius)-2), np.clip((y-60)*8, 0, len(heights)-2)
        a, b = u.astype(int), v.astype(int)
        fu, fv = u-a, v-b
        return ((table[a,b]*(1-fu)+table[a+1,b]*fu)*(1-fv)
                +(table[a,b+1]*(1-fu)+table[a+1,b+1]*fu)*fv)
    return sample


def eyes(o, p, i, depth, closed):
    name = o.name.split(".")[0]
    x, y, z = p.T
    side = np.sign(x.mean())
    span = (13.55, 13.72, 13.59)[i]
    center = 20.75
    tilt = (1.32, 1.81, 2.13)[i]

    def line(t, upper):
        f = np.maximum(0, 1-t*t)
        crest = 87.2-tilt*t+.44*t*t
        if closed:
            return crest+2.65*f
        return crest+((-7.42, -6.95, -6.35)[i]*f**.65 if upper
                      else (6.02, 5.67, 5.46)[i]*f**.76)

    if name.startswith("Iris"):
        t, v = np.indices((105, 57)).reshape(2, -1)/np.array([[52.], [56.]])
        t -= 1
        a = side*(center+span*t)
        b = line(t, True)*(1-v)+line(t, False)*v
        if closed:
            b += (v-.5)*.12
        dome = np.maximum(0, 1-t*t)*np.sin(v*np.pi)
        c = depth(a,b)+(.22 if closed else -.34-(2.92, 3.08, 3.1)[i]*dome)
    elif name in ("Lash", "Lower lid", "Fold", "Brow"):
        u, j = np.indices((41, 9)).reshape(2, -1)
        t = u/20.-1
        angle = j*2*np.pi/9
        a = side*(center+span*t)
        b = line(t, name == "Lash")
        if name == "Brow":
            a = side*(20.75+13.15*t)
            b = 72.15+(1.41, 1.85, 2.22)[i]*t*t-.28*t+(1., .27, -.38)[i]
            b -= .72*np.exp(-((t+.7)/.46)**2)
            rad = .09+1.19*np.sin(np.pi*u/40)**.66
        elif name == "Fold":
            t *= .83
            a = side*(center+span*t)
            b = line(t, True)-(2.4 if closed else 3.18)
            rad = .028+.175*np.sin(np.pi*u/40)
        elif name == "Lash":
            rad = .12+(1.12, 1.35, 1.49)[i]*np.sin(np.pi*u/49)**.73
            b -= rad*.38
        else:
            rad = .081+.17*np.sin(np.pi*u/49)**.8
        c = depth(a,b)-(.37 if name in ("Fold","Brow") else .63)+rad*.45*np.sin(angle)
        b += rad*np.cos(angle)
    elif name == "Outer lash":
        number = int(o.name.split(".")[-1])%5 if "." in o.name else 0
        u, j = np.indices((17, 9)).reshape(2, -1)
        f = u/16.
        angle = j*2*np.pi/9
        t = .17+number*.196
        a = side*(center+span*t+f*(1.4+number*1.27))
        root = line(t, True)
        rad = (1-f)**1.57*(.87+.18*number)+.018
        b = root-.42-f**1.34*(4.9-.24*number)
        c = depth(side*np.full_like(a,center+span*t),np.full_like(a,root))-.77
        c = c+f*(number*.57-.4)+rad*.4*np.sin(angle)
        b += rad*np.cos(angle)
    else:
        # The six lower lashes inherited from 015 have their own tapered paths.
        a = x
        t = (abs(x).min()-center)/span
        b = line(t, False)+(y-y.min())*.81-.07
        c = depth(a,b)-.56
    return np.column_stack((a,b,c))


def facial_targets(o, p, ctrl, surfaces):
    for i in range(3):
        if o.users_collection[0].name.startswith("02") or o.name.startswith("Lower lash"):
            dest = eyes(o,p,i,surfaces[i],False)
            if not o.name.startswith("Brow"):
                blink = eyes(o,p,i,surfaces[i],True)
                offset(o,blink-dest,ctrl,"Parpadeo",i)
        else:
            dest = shape(p,i)
            if o.name.startswith("Lips"):
                t = np.linspace(-1,1,69).repeat(39)
                dest[:, 1] += (.56,.16,-.09)[i]*t*t-.16*t+.14*np.cos(t*4)
                dest[:, 0] *= (.96,1.,1.056)[i]
                dest[:, 2] -= .065+.19*t*t
        offset(o,dest-p,ctrl,"Rostro",i)


def figure(p):
    x,y,z = p.T
    a = abs(x)
    def g(cx,cy,w,h):
        return gauss(a-cx,y-cy,w,h)
    dx = np.sign(x)*(-.62*g(20,140,9,15)+.7*g(72,169,18,18)
                     -.61*g(52,279,12,26)+.86*g(78,353,17,40)
                     -.77*g(76,477,22,37)+.69*g(70,615,16,43)
                     -.74*g(65,787,11,19)+.036*(a-148)*g(149,427,28,19)
                     +.027*(a-49)*g(49,892,26,12))
    dy = -.75*g(47,158,19,10)+.5*g(35,211,24,24)
    dz = (ramp(-z/20)*(-.44*g(30,168,19,3)+.49*g(0,273,5,27)
                       -.48*g(31,212,25,22)-1.12*g(45,552,16,14)
                       -.48*g(147,418,17,17)-.6*g(47,863,17,20))
          +ramp(z/26)*(.73*g(46,388,26,28)-.85*g(43,438,22,14)+.86*g(50,821,15,17)))
    return np.column_stack((dx,dy,dz))


def strands(p, name, rear):
    x,y,z = p.T
    s = np.sign(x.mean())
    phase = x.mean()*.053+z.mean()*.097
    fall = ramp((y-96)/175) if rear else np.zeros_like(y)
    dx = fall*s*(4.1*np.sin(y*.071+phase)-1.8)
    dy = fall*(5.8*np.sin(phase)-3.2)
    dz = fall*(2.8*np.sin(y*.065+phase)-4.)
    if name=="Side cascade":
        dz += 14.6*gauss(abs(x)-72,y-173,42,35)
    if name in ("Curtain","Part","Forelock","Wisp","Cheek frame","Temple sweep"):
        rings = p.reshape(-1,24,3)
        axis = np.repeat(rings.mean(axis=1),24,axis=0)
        end = ramp((np.repeat(np.linspace(0,1,len(rings)),24)-.59)/.39)
        scale = .49 if name=="Part" else .32
        dx -= scale*(x-axis[:,0])*end
        dz -= scale*(z-axis[:,2])*end
    if name in ("Forelock","Parting glint"):
        dx += 5.8*ramp((y-36)/47)-2.15*gauss(x,y-49,16,13)
        dy -= 1.65*ramp((y-59)/26)
        dz -= 1.74*ramp((y-18)/22)
    if name in ("Curtain","Wisp","Part"):
        dx += s*(3.45 if name=="Curtain" else 1.85)*ramp((y-30)/42)
        dy -= (5.3 if s>0 else 3.9)*ramp((y-46)/24)
        if name=="Part":
            dx += s*3.4*ramp((y-44)/26)
            dz += 2.65*ramp((y-34)/32)
    if name=="Temple underlayer":
        dx += s*3.1*gauss(abs(x)-28,y-37,16,24)
        dz -= 4.6*gauss(abs(x)-32,y-44,16,20)
        spread = p - np.repeat(p.reshape(-1,24,3).mean(axis=1),24,axis=0)
        dx += .48*spread[:,0]
        dz += .4*spread[:,2]
    if name in ("Temple sweep", "Temple curl", "Temple underlayer"):
        dy -= 4.6*gauss(abs(x)-56,y-83,16,20)
    if name in ("Cheek frame","Filament"):
        dx += s*1.7*gauss(abs(x)-41,y-112,14,22)
        dz -= 2.25*gauss(abs(x)-40,y-137,17,44)
    return np.column_stack((dx,dy,dz))


def soften_border(mesh, boundary, p):
    """Diffuse the tangential boundary displacement one row into a triangular garment."""
    edges = np.empty((len(mesh.edges),2), "i")
    mesh.edges.foreach_get("vertices",edges.ravel())
    normals = np.empty((len(p),3),"f")
    mesh.vertices.foreach_get("normal",normals.ravel())
    normals = normals[:,[0,2,1]]*[1,-1,1]
    a,b = np.vstack((edges,edges[:,::-1])).T
    i,j = np.vstack((edges[boundary],edges[boundary,::-1])).T
    degree = np.bincount(i,minlength=len(p))
    valid = degree==2
    moved = p.copy()
    for _ in range(5):
        total = np.zeros_like(p)
        np.add.at(total,i,moved[j])
        moved[valid] += .42*(.5*total[valid]-moved[valid])
    delta = moved-p
    near = np.zeros_like(p)
    np.add.at(near,a,delta[b])
    count = np.bincount(a,minlength=len(p))
    delta[~valid] = near[~valid]/np.maximum(count[~valid,None],1)
    delta -= normals*np.sum(delta*normals,axis=1,keepdims=True)
    return delta-normals*.11
