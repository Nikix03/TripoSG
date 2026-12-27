"""Optional live OpenGL view of evaluated meshes. Operates exclusively on copies."""
import math
import numpy as np
from PIL import Image

VERTEX = """#version 330
uniform mat4 mvp;
uniform mat3 orbit;
in vec3 position;
in vec3 normal;
in vec2 uv;
out vec3 n;
out vec2 st;
void main() {
    gl_Position = mvp*vec4(position,1);
    n = orbit*normal;
    st = uv;
}
"""

FRAGMENT = """#version 330
uniform sampler2D pigment;
uniform vec3 color;
uniform float gloss;
in vec3 n;
in vec2 st;
out vec4 pixel;
void main() {
    vec3 a = texture(pigment,st).rgb*color;
    vec3 view = normalize(n);
    vec3 l = normalize(vec3(-0.42,0.54,0.76));
    float d = dot(view,l);
    vec3 shade=mix(vec3(.81,.62,.73),vec3(.95,.86,.92),smoothstep(-.4,.1,d));
    shade=mix(shade,vec3(1),smoothstep(.14,.28,d));
    float shine=gloss*smoothstep(.94,.995,dot(view,normalize(l+vec3(0,0,1))));
    vec3 rim=vec3(.07,.046,.12)*pow(1.-abs(view.z),4.);
    pixel = vec4(a*shade+rim+shine,1.);
}
"""


class Orbit:
    def __init__(self):
        import moderngl
        self.gl=moderngl
        self.ctx=moderngl.create_standalone_context(require=330)
        self.program=self.ctx.program(vertex_shader=VERTEX,fragment_shader=FRAGMENT)
        self.resources=[]
        self.items=[]
        self.target=None
        self.yaw=self.pitch=0.
        self.zoom=1.
        self.focus=.5

    def clear(self):
        for item in reversed(self.resources):
            item.release()
        self.resources.clear()
        self.items.clear()

    def load(self, scene):
        import trimesh
        if not isinstance(scene,trimesh.Scene):
            scene=trimesh.load_scene(scene,process=False)
        self.clear()
        textures={}
        self.bounds=scene.bounds
        for node in scene.graph.nodes_geometry:
            transform, key=scene.graph[node]
            mesh=scene.geometry[key]
            if not isinstance(mesh,trimesh.Trimesh) or not len(mesh.faces):
                continue
            if not np.allclose(transform,np.eye(4)):
                mesh=mesh.copy()
                mesh.apply_transform(transform)
            mat=getattr(mesh.visual,"material",None)
            texture=getattr(mat,"baseColorTexture",None)
            if texture is None:
                texture=getattr(mat,"image",None)
            factor=getattr(mat,"baseColorFactor",None)
            color=(np.asarray(factor)[:3]/255.)**(1/2.2) if factor is not None else np.ones(3)
            ident=getattr(mat,"name",None), texture is not None
            if ident not in textures:
                image=texture.convert("RGB") if texture else Image.new("RGB",(1,1),"white")
                image=image.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
                tex=self.ctx.texture(image.size,3,image.tobytes())
                tex.build_mipmaps()
                self.resources.append(tex)
                textures[ident]=tex
            uv=getattr(mesh.visual,"uv",None)
            if uv is None:
                uv=np.zeros((len(mesh.vertices),2))
            data=np.column_stack([mesh.vertices,mesh.vertex_normals,uv])
            buf=self.ctx.buffer(data.astype("f4").tobytes())
            idx=self.ctx.buffer(mesh.faces.astype("u4").tobytes())
            vao=self.ctx.vertex_array(self.program,[(buf,"3f 3f 2f","position","normal","uv")],idx)
            self.resources.extend((buf,idx,vao))
            self.items.append((node,vao,textures[ident],tuple(color),.4 if ident[0]=="DG_Gold" else .045))
        if not self.items:
            raise ValueError("Sin superficies visibles")
        self.yaw=self.pitch=0.
        self.zoom=1.
        self.focus=.5

    def draw(self, width, height, hidden=()):
        if not self.target or self.target.size!=(width,height):
            if self.target:
                self.target.release()
            self.target=self.ctx.simple_framebuffer((width,height),components=3)
        self.target.use()
        self.ctx.enable(self.gl.DEPTH_TEST)
        self.target.clear(.067,.063,.112,1,depth=1)
        a,b=map(math.radians,(self.yaw,self.pitch))
        c,s=math.cos(a),math.sin(a)
        d,t=math.cos(b),math.sin(b)
        orbit=np.array([[c,0,s],[t*s,d,-t*c],[-d*s,t,d*c]])
        span=np.ptp(self.bounds,axis=0)
        center=self.bounds.mean(0)
        center[1]+=span[1]*(self.focus-.5)
        size=max(span[1],span[0]*height/width,1.e-4)
        scale=1.84*self.zoom/size
        m=np.eye(4)
        m[:3,:3]=np.diag([scale*height/width,scale,-.5/max(span)])@orbit
        m[:3,3]=-m[:3,:3]@center
        self.program["mvp"].write(m.T.astype("f4").tobytes())
        self.program["orbit"].write(orbit.T.astype("f4").tobytes())
        for node,vao,texture,color,gloss in self.items:
            if node in hidden:
                continue
            texture.use()
            self.program["color"].value=color
            self.program["gloss"].value=gloss
            vao.render()
        return Image.frombytes("RGB",(width,height),self.target.read(alignment=1)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
