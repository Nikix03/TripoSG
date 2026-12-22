"""Niki's reviewed correspondence for the 250 x 160 head and orbital grids."""
import numpy as np
from anime import gauss, ramp
from model import Eye

EYES = (Eye(19.65,10.97,11.92,85.14,1.35,2.18),
        Eye(20.15,12.12,12.87,85.95,1.65,2.58),
        Eye(19.77,11.47,12.01,85.58,1.52,2.35))


def outline(points, index):
    x,y,z = points.T
    a = abs(x)
    sign = np.sign(x)
    front = ramp((5-z)/28)
    # Narrow the cheek and lower jaw across the whole ring. Retain the skull behind the ear.
    jaw = (2.69,1.16,2.27)[index]
    dx = -sign*ramp(a/12)*ramp((22-z)/35)*(
        jaw*gauss(a-29,y-111,19,14)+.88*gauss(a-38,y-95,14,11)
        +.62*gauss(a-12,y-124,10,6))
    dy = front*((.51,1.01,1.9)[index]*gauss(x,y-130,9,6)
                -.62*gauss(a-17,y-121,11,7))
    # Subtle planes either side of the tip, philtrum and lower lip.
    dz = front*(.98*gauss(x,y-93,4.6,5.7)-(.21,.53,1.14)[index]*gauss(x,y-98,3.2,2.2)
                +.94*gauss(x,y-101,4.4,3.2)-.57*gauss(x,y-106,6,3.9)
                -.71*gauss(x,y-110,7,2)+.53*gauss(x,y-114.55,7,1.83)
                -.73*gauss(x,y-121,8,4.8)-.76*gauss(a-20,y-98,13,10)
                +.91*gauss(a-20,y-86,13,7)+.58*gauss(a-10,y-63,25,11))
    return points+np.column_stack((dx,dy,dz))


def depth_surface(cage):
    # Interpolate oriented rows at constant x before interpolation in y.
    rings = cage.reshape(250,160,3)[61:209,:41]
    sx = np.arange(0,40,.125)
    sy = np.arange(58,121,.125)
    yz = [np.array([np.interp(sx,row[:,0],row[:,k]) for row in rings]) for k in (1,2)]
    lookup = np.array([np.interp(sy,y,z) for y,z in zip(yz[0].T,yz[1].T)])
    def depth(x,y):
        u = np.clip(abs(x)/.125,0,len(sx)-2)
        v = np.clip((y-58)/.125,0,len(sy)-2)
        a,b = u.astype(int),v.astype(int)
        du,dv = u-a,v-b
        return ((lookup[a,b]*(1-du)+lookup[a+1,b]*du)*(1-dv)
                +(lookup[a,b+1]*(1-du)+lookup[a+1,b+1]*du)*dv)
    return depth


def expression(name,p,i,depth):
    if name.startswith("Nostril"):
        side = np.sign(p[:,0].mean())
        a = side*.52+(p[:,0]-p[:,0].mean())*.54
        b = 101.7+(p[:,1]-p[:,1].mean())*.76
        return np.c_[a,b,depth(a,b)+.052+(p[:,2]-p[:,2].mean())*.37]
    t,v = np.indices((69,39)).reshape(2,-1)/np.array([[34.],[38.]])
    t -= 1
    fall = np.maximum(0,1-t*t)**.72
    x = t*(9.13,10.29,9.56)[i]
    y = (112.9,112.46,112.58)[i]-(1.52,2.51,2.16)[i]*t*t-.29*t+.14*np.cos(t*7)
    y += fall*(v-.43)*(2.42,3.03,2.68)[i]
    z = depth(x,y)-.127-fall*(.089+.14*np.exp(-((v-.24)/.2)**2)
                              +.29*np.exp(-((v-.69)/.21)**2))
    return np.column_stack((x,y,z))


def lids(full_name,p,i,depth,closed):
    eye = EYES[i]
    s = np.sign(p[:,0].mean())
    name = full_name.split(".")[0]
    if name.startswith("Iris"):
        return eye.patch(s,depth,closed).reshape(-1,3)
    if name in ("Lash","Lower lid","Fold","Brow"):
        u,j = np.indices((41,9)).reshape(2,-1)
        t = u/20.-1
        phi = j*(2*np.pi/9)
        x = s*(eye.center+eye.half_width*t)
        y = eye.line(t,name=="Lash",closed)
        if name=="Brow":
            x = s*(20.2+12.21*t)
            y = (70.2,71.95,71.45)[i]+1.03*t*t-.51*t+.27*np.sin(3*t)
            radius = .048+1.18*np.sin(np.pi*u/40)**.68
        elif name=="Fold":
            t *= .83
            x = s*(eye.center+eye.half_width*t)
            y = eye.line(t,True,closed)-(2.46 if closed else 3.69)
            radius = .024+.142*np.sin(np.pi*u/40)
        elif name=="Lash":
            radius = .09+(1.47,1.27,1.56)[i]*np.sin(np.pi*u/51)**.8
            y -= radius*.54
        else:
            radius = .052+.124*np.sin(np.pi*u/51)**.8
        y += radius*np.cos(phi)
        z = depth(x,y)-(.42 if name in ("Brow","Fold") else .61)+.29*radius*np.sin(phi)
    elif name=="Outer lash":
        number = int(full_name.split(".")[-1])%5 if "." in full_name else 0
        u,j = np.indices((17,9)).reshape(2,-1)
        f = u/16
        t = (.19,.41,.59,.78,.945)[number]
        root = eye.line(t,True,closed)
        span = (1.62,2.74,3.75,4.75,6.88)[number]
        lift = (4.55,5.,4.78,3.91,3.12)[number]
        x = s*(eye.center+eye.half_width*t+span*f)
        radius = (1-f)**(1.5 if number<3 else 1.17)*(.74+.24*number)+.015
        y = root-.31-lift*f**1.43+radius*np.cos(j*2*np.pi/9)
        z = depth(x,np.full_like(x,root))-.69-f*(.27+.64*number)+radius*.48*np.sin(j*2*np.pi/9)
    else:
        number = int(full_name.split(".")[-1])%3 if "." in full_name else 0
        t = .41+number*.142
        x = s*(eye.center+eye.half_width*t+(abs(p[:,0])-abs(p[:,0]).min())*.77)
        y = eye.line(t,False,closed)+(p[:,1]-p[:,1].min())*.68-.11
        z = depth(x,y)-.46
    return np.column_stack((x,y,z))


def figure_delta(p):
    x,y,z = p.T
    a = abs(x)
    def g(cx,cy,w,h):
        return gauss(a-cx,y-cy,w,h)
    dx = np.sign(x)*(-.79*g(22,138,10,15)-1.02*g(68,160,15,11)
                     -.68*g(54,272,16,24)+.72*g(79,376,19,31)
                     -.9*g(77,497,16,35)+.47*g(63,652,26,46)
                     -.64*g(65,784,10,31)+.046*(a-149)*g(148,427,27,16)
                     +.032*(a-49)*g(49,895,27,11))
    dy = .88*g(60,161,17,14)-.61*g(23,209,27,19)+.71*g(147,432,24,16)
    dz = ramp(-z/20)*(-.72*g(27,167,13,3)+.98*g(33,224,20,22)
                        +.51*g(0,277,6,17)-.58*g(48,559,18,11)-.56*g(42,870,24,13))
    dz += ramp(z/27)*(.64*g(45,378,24,30)-.6*g(40,440,18,13))
    return np.column_stack((dx,dy,dz))
