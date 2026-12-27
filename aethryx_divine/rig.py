"""Renaissance standing cage in metres, +Z up and -Y forward."""
import numpy as np

DIGITS = {
    "Thumb": ((264, -53, 1031), (254, -71, 983)),
    "Index": ((274, -51, 1007), (280, -63, 958)),
    "Middle": ((288, -50, 1005), (299, -66, 936)),
    "Ring": ((302, -49, 1006), (318, -61, 943)),
    "Little": ((313, -48, 1009), (336, -56, 960)),
}


def smooth(x, a, b):
    t = np.clip((x-a)/(b-a), 0., 1.)
    return t*t*(3-2*t)


def fit(points, profile):
    """The same continuous displacement field follows skin, garments, nails and bones."""
    p = points.copy()
    x, y, z = p.T
    torso = 1-smooth(abs(x), .136, .201)
    abdomen = np.exp(-((z-1.26)/.081)**2)*torso
    pelvis = np.exp(-((z-1.04)/.12)**2)*(1-smooth(abs(x), .19, .235))
    x *= 1 + profile["waist"]*abdomen + profile["hips"]*pelvis
    y *= 1 + profile["depth"]*(abdomen+pelvis)
    # The reference is on tiptoe. Rotate the sole under the leg for a standing bind pose.
    angle = .71*(1-smooth(z,.135,.268))
    s, c = np.sin(angle), np.cos(angle)
    u = (y-.04)*c+(z-.17)*s
    v = -(y-.04)*s+(z-.17)*c
    y[:] = u+.04
    z[:] = .06+v
    low = z < .012
    z[low] = .012*np.exp((z[low]-.012)/.012)
    return p


def skeleton(profile):
    bones = {}
    def add(name, parent, a, b):
        bones[name] = (parent, *fit(np.array([a,b],float)/1000, profile))

    add("Hips", None, (0,18,1030), (0,15,1140))
    add("Spine", "Hips", (0,15,1140), (0,12,1270))
    add("Chest", "Spine", (0,12,1270), (0,6,1440))
    add("Neck", "Chest", (0,6,1440), (0,3,1560))
    add("Head", "Neck", (0,3,1560), (0,5,1740))
    for sign, side in [(1,"Left"), (-1,"Right")]:
        def joint(name, parent, a, b):
            def mirror(v):
                return (sign*v[0], *v[1:])
            add(side+name, parent if parent in ("Chest","Hips","Head") else side+parent,
                mirror(a), mirror(b))
        joint("UpperLeg","Hips",(94,18,1030),(82,6,631))
        joint("LowerLeg","UpperLeg",(82,6,631),(99,40,170))
        joint("Foot","LowerLeg",(99,40,170),(98,-60,49))
        joint("Toes","Foot",(98,-60,49),(98,-100,25))
        joint("Shoulder","Chest",(43,6,1448),(132,3,1440))
        joint("UpperArm","Shoulder",(132,3,1440),(200,-13,1255))
        joint("LowerArm","UpperArm",(200,-13,1255),(269,-40,1080))
        joint("Hand","LowerArm",(269,-40,1080),(290,-51,1006))
        for digit, (start,end) in DIGITS.items():
            parent = "Hand"
            coords = np.linspace(start,end,4)
            for j, part in enumerate(("Proximal","Intermediate","Distal")):
                joint(digit+part, parent, coords[j], coords[j+1])
                parent = digit+part
        joint("Eye","Head",(39,-49,1638),(39,-78,1638))
        joint("Locks","Head",(80,102,1650),(130,146,1390))
        joint("Tips","Locks",(130,146,1390),(170,154,1160))
        joint("Earring","Head",(85,-30,1608),(88,-56,1560))
    return bones


def weights(points, role):
    """Use pre-fit world coordinates to keep both sides of each seam synchronized."""
    x, y, z = points.T
    r = abs(x)
    result = {}
    def put(name, w):
        if np.any(w > 0):
            result[name] = np.broadcast_to(w, x.shape)

    if role == "head":
        return {"Head": np.ones(len(x))}
    if role in ("earring","hair"):
        swing = 1-smooth(z,1.41,1.63) if role == "hair" else np.ones(len(x))
        tip = 1-smooth(z,1.30,1.46)
        put("Head",1-swing)
        side = "Left" if np.mean(x)>0 else "Right"
        if role == "hair":
            put(side+"Locks",swing*(1-tip))
            put(side+"Tips",swing*tip)
        else:
            put(side+"Earring",swing)
        return result
    # The lower edge of the deltoid becomes an independent limb below the axilla.
    # A wide radial ramp here would leave the inside of the raised arm on the chest.
    arm = smooth(r, np.interp(z,[1.1,1.25,1.32,1.38,1.46],[.222,.118,.114,.107,.095]),
                    np.interp(z,[1.1,1.25,1.32,1.38,1.46],[.234,.15,.129,.13,.164]))
    arm *= smooth(z,.92,1.)*(1-smooth(abs(y),.047,.082))
    arm = np.where((r>.232)&(z>.9),1,arm)
    if role == "garment":
        arm = np.zeros_like(x)
    leg = (1-arm)*(1-smooth(z,.941,1.087))
    leg *= smooth(r,.002,.054)+(1-smooth(r,.002,.054))*(1-smooth(z,.86,.986))
    core = 1-arm-leg
    spine = smooth(z,1.08,1.216)
    chest = smooth(z,1.214,1.323)
    neck = smooth(z,1.46,1.54)*(1-smooth(r,.043,.099))
    head = smooth(z,1.526,1.584)
    put("Hips",core*(1-spine))
    put("Spine",core*spine*(1-chest))
    put("Chest",core*chest*(1-neck))
    put("Neck",core*neck*(1-head))
    put("Head",core*neck*head)
    for side, mask in [("Left",x>=0),("Right",x<0)]:
        def add(name, w):
            put(side+name,mask*w)
        knee = smooth(z,.558,.70)
        ankle = smooth(z,.121,.229)
        toes = 1-smooth(y,-.079,-.04)
        add("UpperLeg",leg*knee)
        add("LowerLeg",leg*(1-knee)*ankle)
        add("Foot",leg*(1-ankle)*(1-toes))
        add("Toes",leg*(1-ankle)*toes)
        shoulder = smooth(z,1.39,1.51)*(1-smooth(r,.10,.17))
        elbow = smooth(z,1.20,1.307)
        wrist = smooth(z,1.044,1.115)
        add("Shoulder",arm*shoulder)
        add("UpperArm",arm*(1-shoulder)*elbow)
        add("LowerArm",arm*(1-elbow)*wrist)
        hand = arm*(1-wrist)
        ids = np.flatnonzero(mask & (hand>0) & (z<1.049))
        if len(ids):
            p = np.column_stack((r[ids],y[ids],z[ids]))*1000
            segments = np.array(list(DIGITS.values()))
            d = segments[:,1]-segments[:,0]
            rel = p[:,None]-segments[:,0]
            t = np.sum(d*rel,axis=2)/np.sum(d*d,axis=1)
            nearest = np.argmin(np.linalg.norm(rel-np.clip(t,0,1)[...,None]*d,axis=2),axis=1)
            for i,digit in enumerate(DIGITS):
                js = ids[nearest == i]
                u = t[nearest == i,i]
                a,b,c = smooth(u,-.16,.15),smooth(u,.2,.46),smooth(u,.53,.8)
                for part, w in zip(("Proximal","Intermediate","Distal"),(a-b,b-c,c)):
                    field = np.zeros_like(x)
                    field[js] = hand[js]*w
                    put(side+digit+part,field)
                hand[js] *= 1-a
        add("Hand",hand)
    return result
