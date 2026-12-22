"""Secondary tapered locks and camera-only graduated background."""
import bpy
import numpy as np
from anime import mix, ramp
from artistic_controls import drive
from materials import paint


def wisp(parent, path, width, hue, silk, side):
    # Uniform Catmull-Rom path. Parallel rings stay perpendicular to the tangent.
    rows = np.array([path[0],*path,path[-1]],dtype=float)
    rows[:,0] *= side
    u = np.linspace(0,1,81)
    t = u*(len(path)-1)
    i = np.minimum(t.astype(int),len(path)-2)
    f = (t-i)[:,None]
    a,b,c,d = [rows[i+j] for j in range(4)]
    mid = b+.5*f*(c-a+f*(2*a-5*b+4*c-d+f*(3*(b-c)+d-a)))
    tangent = np.gradient(mid,axis=0)
    tangent /= np.linalg.norm(tangent,axis=1,keepdims=True)
    cross = np.cross(tangent,[0,0,1])
    cross /= np.linalg.norm(cross,axis=1,keepdims=True)
    normal = np.cross(tangent,cross)
    angles = np.arange(8)*np.pi/4
    radius = width*(.028+np.sin(np.pi*u)**.7)*(1-.41*u)
    ring = cross[:,None]*np.cos(angles)[None,:,None]+.55*normal[:,None]*np.sin(angles)[None,:,None]
    p = (mid[:,None]+radius[:,None,None]*ring).reshape(-1,3)
    faces = [(8*k+j,8*k+(j+1)%8,8*k+(j+1)%8+8,8*k+j+8) for k in range(80) for j in range(8)]
    faces += [list(reversed(range(8))),list(range(640,648))]
    data = bpy.data.meshes.new("Filament HD")
    data.from_pydata((p[:,[0,2,1]]*[1,1,-1]+[0,0,904])*.002,[],faces)
    data.update()
    data.polygons.foreach_set("use_smooth",np.ones(len(faces),bool))
    ob = bpy.data.objects.new("Filament HD",data)
    parent.objects.link(ob)
    ob["HairGroup"] = ("Side" if p[:,1].max()<150 else "Back")+(".L" if side>0 else ".R")
    root = ob.vertex_groups.new(name="Root")
    for k in range(13):
        root.add(list(range(k*8,k*8+8)),1-k/13,"REPLACE")
    col = mix([1.15,.55,.29],hue,ramp((p[:,1]-90)/128))
    paint(data,col)
    data.materials.append(silk)


def accents(scene,silk):
    group = bpy.data.collections.new("10 | Fine locks")
    scene.collection.children.link(group)
    for side in (-1,1):
        wisp(group,[(8,19,-21),(15,32,-48),(18,46,-56),(24,58,-56),(39,71,-48),(51,72,-32)],
             .52,[1,.42,.23],silk,side)
        wisp(group,[(15,17,-13),(29,26,-34),(37,47,-46),(47,67,-41),(59,77,-29),(70,72,-17)],
             .43,[1,.4,.24],silk,side)
        wisp(group,[(34,51,-34),(41,73,-36),(48,97,-30),(42,113,-28),(28,121,-35),(22,120,-36)],
             .32,[1,.29,.23],silk,side)
        wisp(group,[(49,96,6),(58,134,17),(96,172,34),(138,211,34),(142,236,28),
                    (129,256,36),(126,273,46),(134,278,50)],.92,[.03,.67,1.2],silk,side)
        wisp(group,[(44,75,4),(57,111,8),(56,137,22),(88,174,38),(127,206,17),
                    (136,234,20),(128,253,34)],.49,[1,.056,.36],silk,side)
    wisp(group,[(-6,23,-34),(-12,36,-53),(-13,53,-57),(-9,66,-56),
                (1,76,-55),(10,81,-49)],.71,[1,.32,.2],silk,1)


def background(world,controller):
    tree = world.node_tree
    link = tree.links.new
    def node(name,x,y):
        n = tree.nodes.new("ShaderNode"+name)
        n.location = x,y
        return n
    output = next(n for n in tree.nodes if n.type=="OUTPUT_WORLD")
    original = output.inputs[0].links[0].from_socket
    coords = node("TexCoord",-1350,500)
    dist = node("VectorMath",-1130,420)
    dist.operation = "DISTANCE"
    link(coords.outputs["Window"],dist.inputs[0])
    dist.inputs[1].default_value = (.51,.55,0.)
    ramp_node = node("ValToRGB",-890,480)
    link(dist.outputs["Value"],ramp_node.inputs[0])
    ramp_node.color_ramp.elements[0].color = (.225,.119,.169,1)
    ramp_node.color_ramp.elements[1].color = (.014,.009,.031,1)
    ramp_node.color_ramp.elements[1].position = .7
    backdrop = node("Background",-560,480)
    link(ramp_node.outputs["Color"],backdrop.inputs[0])
    ray = node("LightPath",-900,160)
    weight = node("Math",-510,100)
    weight.operation = "MULTIPLY"
    link(ray.outputs["Is Camera Ray"],weight.inputs[0])
    drive(weight.inputs[1],"default_value",controller,"Retrato")
    combine = node("MixShader",-100,330)
    link(weight.outputs[0],combine.inputs[0])
    link(original,combine.inputs[1])
    link(backdrop.outputs[0],combine.inputs[2])
    link(combine.outputs[0],output.inputs[0])
    output.location = (130,330)
