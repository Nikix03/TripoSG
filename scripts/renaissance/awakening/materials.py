"""Blender shader assembly, independent of the reference atlas and render cameras."""
import bpy
import numpy as np

from anime import PROFILES, FIELDS, gauss, ramp, mix
from artistic_controls import drive


def set_uv(mesh, values):
    uv = mesh.uv_layers.active or mesh.uv_layers.new(name="UV_HD")
    indices = np.empty(len(mesh.loops), dtype=np.int32)
    mesh.loops.foreach_get("vertex_index", indices)
    uv.uv.foreach_set("vector", np.ascontiguousarray(values[indices], "f").ravel())


def paint(mesh, colors):
    attr = mesh.color_attributes.new(name="HD", type="FLOAT_COLOR", domain="POINT")
    col = np.broadcast_to(colors,(len(mesh.vertices),3))
    attr.data.foreach_set("color", np.ascontiguousarray(np.c_[col,np.ones(len(col))],"f").ravel())
    mesh.color_attributes.active_color = attr
    mesh.color_attributes.render_color_index = mesh.color_attributes.keys().index("HD")


def profile(socket, ctrl, field, factor=1., bias=0.):
    values = [bias+factor*params[FIELDS.index(field)] for params in PROFILES.values()]
    curve = drive(socket,"default_value",ctrl,"Material")
    curve.driver.expression = "+".join(f"{v:.6f}*(amount=={i})" for i,v in enumerate(values,1))


class Library:
    def __init__(self, folder, ctrl):
        self.ctrl = ctrl
        self.materials = {}
        self.textures = {}
        for path in sorted(folder.glob("*.png")):
            image = bpy.data.images.load(str(path))
            image.name = path.stem
            if path.stem == "SilkRough":
                image.colorspace_settings.name = "Non-Color"
            image.pack()
            self.textures[path.stem] = image

    def shader(self, role, texture=None, color=None, rough=.6, spec=.18):
        if role in self.materials:
            return self.materials[role]
        ctrl = self.ctrl
        mat = bpy.data.materials.new("HD_"+role)
        self.materials[role] = mat
        if not mat.use_nodes:
            mat.use_nodes = True
        nt = mat.node_tree
        link = nt.links.new
        shader = next(n for n in nt.nodes if n.type=="BSDF_PRINCIPLED")
        shader.inputs["Roughness"].default_value = rough
        shader.inputs["Specular IOR Level"].default_value = spec

        def node(kind,x,y):
            v = nt.nodes.new("ShaderNode"+kind)
            v.location = (x,y)
            return v

        def tex(name,x,y):
            source = node("TexImage",x,y)
            source.image = self.textures[name]
            source.extension = "EXTEND"
            return source

        if color is not None:
            shader.inputs[0].default_value = (*color,1.)
            mat.diffuse_color = (*color,1.)
            return mat
        if texture in ("Azure","Rose"):
            uv = node("TexCoord",-1550,160)
            move = node("VectorMath",-1150,140)
            move.operation = 'ADD'
            link(uv.outputs["UV"],move.inputs[0])
            shift = node("CombineXYZ",-1420,-85)
            link(shift.outputs[0],move.inputs[1])
            for channel, axis, scale in [("VistaX",0,-.076),("VistaY",1,-.057)]:
                drive(shift.inputs[axis],"default_value",ctrl,channel).driver.expression = f"(amount-1)*{scale}"
            blend = node("MixRGB",-410,180)
            drive(blend.inputs[0],"default_value",ctrl,"Reflejo")
            for i,suffix in enumerate(("Base",""),1):
                source = tex(texture+suffix,-860,520-340*i)
                link(move.outputs[0],source.inputs["Vector"])
                link(source.outputs[0],blend.inputs[i])
            pigment = blend.outputs[0]
            shader.inputs["Emission Strength"].default_value = .185
        elif texture == "Peach":
            pigment = tex(texture,-800,340).outputs[0]
            rm = tex("SilkRough",-800,-70)
            mult = node("Math",-420,-115)
            mult.operation = "MULTIPLY"
            link(rm.outputs[0],mult.inputs[0])
            profile(mult.inputs[1],ctrl,"roughness")
            link(mult.outputs[0],shader.inputs["Roughness"])
        else:
            attr = node("VertexColor",-850,150)
            attr.layer_name = "HD"
            pigment = attr.outputs[0]
        if role in ("Peach","Skin"):
            profile(shader.inputs["Specular IOR Level"],ctrl,"specular")
            profile(shader.inputs["Subsurface Weight"],ctrl,"scatter")
            shader.inputs["Subsurface Scale"].default_value = .0015
            shader.subsurface_method = 'BURLEY'
            profile(shader.inputs["Emission Strength"],ctrl,"fill")
        if role == "Silk":
            profile(shader.inputs["Specular IOR Level"],ctrl,"glint",.18)
            profile(shader.inputs["Roughness"],ctrl,"roughness",.42)
            profile(shader.inputs["Emission Strength"],ctrl,"fill",.54)
            shader.inputs["Anisotropic"].default_value = .37
            edge = node("LayerWeight",-860,-130)
            weight = node("Math",-510,-120)
            weight.operation = "MULTIPLY"
            link(edge.outputs["Fresnel"],weight.inputs[0])
            profile(weight.inputs[1],ctrl,"rim")
            sheen = node("MixRGB",-290,250)
            link(weight.outputs[0],sheen.inputs[0])
            link(pigment,sheen.inputs[1])
            sheen.inputs[2].default_value = (1.,.72,.62,1.)
            pigment = sheen.outputs[0]
        link(pigment,shader.inputs[0])
        link(pigment,shader.inputs["Emission Color"])
        return mat

    def assign(self, o, p):
        mesh = o.data
        x,y,z = p.T
        a = abs(x)
        group = o.users_collection[0].name[:2]
        name = o.name.split(".")[0]
        if name.startswith("Head"):
            f = ramp((-z+1)/12)
            set_uv(mesh,np.column_stack((np.where(f>0,.5+x/104,0.),1-y/140)))
            mat = self.shader("Peach","Peach")
        elif name.startswith("Iris"):
            side = np.sign(x.mean())
            role = "Azure" if side>0 else "Rose"
            t,v = np.indices((105,57)).reshape(2,-1)/np.array([[52.],[56.]])
            t -= 1
            # Preserve the same circular iris coordinates over the curved eyelid grid.
            v = (v-.537)*12.49*np.maximum(0,1-t*t)**.71+.49-1.35*t
            set_uv(mesh,np.column_stack((.5+side*(13.65*t+.69)/40,.5-v/28)))
            mat = self.shader(role,role,rough=.32,spec=.105)
        elif group == "02" or name == "Lower lash":
            if name in ("Brow","Fold","Lower lid"):
                colors = {"Brow":[.37,.093,.058], "Fold":[.52,.123,.13],
                          "Lower lid":[.29,.019,.064]}
                mat = self.shader(name.replace(" ",""),color=colors[name])
            else:
                mat = self.shader("Ink",color=(.014,.002,.011))
        elif name.startswith("Lips"):
            t,v = np.indices((69,39)).reshape(2,-1)/np.array([[34.],[38.]])
            t -= 1
            color = mix([.91,.228,.236],[1.,.46,.42],v)
            color = mix(color,[.067,.001,.012],np.exp(-((v-.4)/.119)**2)*(.97+.03*abs(t)))
            color = mix(color,[1.28,1.12,1.06],ramp((.63-abs(t))/.21)*np.exp(-((v-.477)/.075)**2))
            color += (1.75*gauss(t+.14,v-.729,.13,.053))[:,None]
            paint(mesh,color)
            mat = self.shader("Smile",rough=.34,spec=.34)
        elif group == "04":
            color = np.empty((len(p),4),"f")
            mesh.color_attributes["Beauty"].data.foreach_get("color",color.ravel())
            rgb = color[:,:3]*[1.03,.952,.974]
            blush = (.16*gauss(a-44,y-556,20,17)+.14*gauss(a-53,y-888,25,17)
                     +.11*gauss(a-135,y-405,26,27)+.12*gauss(x,y-295,6,10))
            paint(mesh,mix(rgb,[.99,.13,.15],blush))
            mat = self.shader("Skin",rough=.56)
        elif name in ("Bodice","Briefs"):
            colors = np.empty((len(p),4),"f")
            mesh.color_attributes["Beauty"].data.foreach_get("color",colors.ravel())
            band = ramp((.84-colors[:,1])/.48)
            rgb = mix([1.,.907,.976],[.97,.026,.228],band)
            paint(mesh,rgb)
            mat = self.shader("Pearl",rough=.43,spec=.32)
        elif group in ("06","07"):
            paint(mesh,hair(p,name,group=="07"))
            mat = self.shader("Silk",rough=.4,spec=.27)
        else:
            return
        for i,original in enumerate(mesh.materials):
            original.use_fake_user = True
            o["015_slot_"+str(i)] = original.name
            mesh.materials[i] = mat


def hair(p,name,rear):
    x,y,z = p.T
    a = abs(x)
    phase = x.mean()*.047+z.mean()*.065
    if name == "Crown":
        return np.tile([.687,.269,.13],(len(p),1))
    theta = (np.arange(len(p))%24)/24*2*np.pi
    along = np.arange(len(p))//24
    progress = along/along.max()
    edge = abs(np.cos(theta))
    groove = .82+.18*np.cos(7*theta+.63*np.sin(progress*7))+.11*np.cos(11*theta+phase)
    shade = (1-.46*edge**4)*groove
    color = mix([.662,.193,.103],[1.032,.476,.225],.4+.47*np.sin(theta*3+phase)**2)
    if rear:
        sat = ramp((y-115-14*np.sin(phase))/86)
        pink = mix([1.16,.006,.16],[.84,.003,.28],ramp((y-162)/69))
        cyan = ramp((progress-.76-.08*np.sin(phase))/.2)*ramp((a-47)/28)
        if name in ("Accent","Flyaway"):
            cyan = ramp((progress-.68)/.24)
        color = mix(color,mix(pink,[.002,.48,1.38],cyan),sat)
    else:
        color = mix(color,[1.,.211,.18],.42*ramp((y-80)/63))
    # A broken reflection band along the crown, with narrow comb lines.
    stripe = y-41-.006*(a-12)**2-2*np.sin(5*theta+phase)-1.6*np.sin(.86*x)
    glint = np.exp(-(stripe/3.2)**2)*(.15+.85*np.cos(theta*5+.15*x)**6)
    rgb = color*shade[:,None]
    rgb = mix(rgb,[2.98,2.08,1.83],glint)
    rgb += (.21*np.cos(theta*4)**12*(1-edge)*ramp((y-17)/35))[:,None]*[1,.72,.49]
    return rgb
