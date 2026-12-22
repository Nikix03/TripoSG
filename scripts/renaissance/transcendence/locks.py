"""Reviewed splines in the original model's design coordinates."""
import numpy as np
from anime import gauss, ramp, mix
from model import ribbon

# Each handle describes the centre, half width and depth of the section.
BANG = [(0,10,-9,4,1.21),(0,16,-27,8,2.1),(-1,26,-44,11,2.62),(-1,43,-54,12.7,2.83),
        (-1,58,-54,10.42,2.37),(0,71,-51,7.16,1.68),(3,81,-48,2.64,.71),(7,86,-45,.04,.04)]
PANELS = {
    "Curtain":[(1,19,-25,3,.6),(8,13,-15,6,1.9),(17,17,-21,10.6,3.35),
               (21,29,-40,11.4,3.88),(27,48,-48,10.6,3.38),(38,65,-43,7.52,2.48),
               (46,77,-35,5.64,2.13),(57,82,-26,.04,.03)],
    "Part":[(1,12,-8,2,.6),(8,16,-29,6,2.2),(9,31,-46,6,1.77),(10,48,-51,5.24,1.42),
            (9,64,-50,3.19,1.12),(6,78,-48,1.16,.44),(-1,86,-46,.05,.04)],
    "Wisp":[(11,25,-35,.7,.3),(17,38,-51,1,.53),(21,56,-54,1.04,.5),
            (26,70,-50,.53,.29),(35,80,-42,.025,.025)],
    "Temple sweep":[(0,10,-4,1.1,.31),(12,6,-7,7.42,2.25),(25,16,-20,10.8,3.8),
                    (35,36,-33,11.9,4.2),(44,59,-34,9.6,3.31),(57,74,-22,5.7,1.75),
                    (72,77,-13,.05,.026)],
    "Temple underlayer":[(6,16,-8,4,1.6),(23,22,-29,9,3.2),(35,42,-38,10.6,3.3),
                         (43,67,-37,6.85,2.44),(40,88,-31,6.02,1.97),
                         (35,99,-34,3.06,1.02),(26,106,-39,.04,.034)],
    "Temple curl":[(17,19,-6,6,2.7),(39,34,-20,11,3.4),(46,54,-22,13.1,4.36),(50,76,-20,10,3.11),
                   (55,91,-15,7.3,2.34),(63,101,-8,4.21,1.35),(70,105,3,.04,.023)],
    "Cheek frame":[(27,32,-22,4,1.3),(40,56,-28,8,2.67),(46,81,-24,6.1,2.42),
                   (41,103,-19,5.7,2.3),(34,123,-25,5.3,2.16),(31,141,-32,4.72,2.07),
                   (33,157,-40,3.22,1.55),(41,170,-50,1.73,.72),(51,178,-55,.04,.035)],
    "Filament":[(34,44,-31,1,.3),(47,68,-34,1,.38),(53,85,-27,.54,.25),
                (68,104,-16,.53,.26),(69,115,-10,.36,.16),(64,121,-7,.04,.03)],
}


def design(name,p):
    side = np.sign(p[:,0].mean())
    if name=="Forelock":
        return ribbon(BANG,len(p)//24,24,[0,0,-1])
    if name=="Parting glint":
        rows = [(-3,26,-40,.14,.14),(-10,37,-53,.57,.22),(-10,53,-58,.68,.29),
                (-7,68,-55,.52,.28),(1,81,-51,.3,.15),(8,86,-47,.027,.026)]
        return ribbon(rows,len(p)//24,24,[0,0,-1])
    if name in PANELS:
        rows = np.array(PANELS[name],float)
        rows[:,0] *= side
        if name=="Curtain":
            # Avoid a twist at the part where the first tangents point upwards.
            rows[0,:3] = (side*.2,13,-12)
            rows[1,:3] = (side*10,10,-17)
        if name=="Temple sweep":
            rows[0,:3] = (side*.15,15,5)
            rows[1,:3] = (side*14,12,-8)
        normal = {"Temple sweep":.53,"Temple curl":.46,"Cheek frame":.29}.get(name,.12)
        return ribbon(rows,len(p)//24,24,[side*normal,0,-1])
    # Rear ribbons retain the 016 roots and shoulder clearance.
    rings = p.reshape(-1,24,3)
    centers = np.repeat(rings.mean(axis=1),24,axis=0)
    x,y,z = centers.T
    phase = x.mean()*.061+z.mean()*.033
    f = ramp((y-155)/125)
    inner = ramp((86-abs(x))/43)
    drift = -x*.159*f+side*4.58*f*np.sin(.088*y+phase)
    dz = f*(-10*inner+4.4*np.cos(y*.049+phase))
    if name=="Side cascade":
        relief = gauss(abs(x)-73,y-320,22,24)
        drift += side*6*relief
        dz += 2*relief
    dy = f*(13.6*inner+8.1*np.sin(phase))
    mid = centers+np.c_[drift,dy,dz]
    local = p-centers
    local[:,2] *= 1-.32*ramp((y-94)/48)
    local[:,0] *= 1+.09*inner*ramp((y-105)/42)
    return mid+local


def pigment(name,p):
    x,y,z = p.T
    if name=="Crown":
        return np.tile([.59,.227,.101],(len(p),1))
    phase = x.mean()*.046+z.mean()*.12
    t = np.arange(len(y))%24*np.pi/12
    progress = (np.arange(len(y))//24)/(len(y)//24-1)
    edge = abs(np.cos(t))
    f = .5+.3*np.cos(4*t+phase)+.2*np.sin(7*t+phase)
    base = mix([.702,.232,.103],[1.07,.468,.231],f)
    fall = ramp((y-153-13*np.sin(phase))/80)
    blue = ramp((progress-.76-.04*np.sin(phase))/.19)*ramp((abs(x)-24)/57)
    if name in ("Accent","Flyaway"):
        blue = ramp((y-191)/84)
    color = mix(base,mix([1.16,.004,.239],[.002,.581,1.26],blue),fall)
    # Narrow edge shadow, longer parallel bands instead of cylindrical shine.
    shade = .886+.081*np.cos(9*t+.013*y+phase)-.665*edge**6
    shade *= 1-.51*gauss(x,y-15,15,7)
    if name in ("Temple veil","Cheek frame","Back veil"):
        shade *= .84
    if name in ("Side cascade","Wave 09","Wave 08","Temple curl"):
        color = mix(color,[1.,.013,.183],.68*gauss(abs(x)-61,y-152,30,47))
    stripe = y-45-.0032*x*x-1.37*np.sin(6*t+phase)-1.13*np.sin(x*1.73)
    flash = np.exp(-(stripe/3.8)**4)*(.25+.61*np.cos(7*t)**4)
    rgb = mix(color*shade[:,None],[2.36,1.68,1.09],flash)
    rgb += (.17*np.cos(t*3+.4)**18*ramp((y-22)/27))[:,None]*[1.,.64,.42]
    return rgb
