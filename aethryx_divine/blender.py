"""Blender worker. Bake the evaluated Renaissance stack into an independently rigged copy."""
from pathlib import Path
import json
import math
import sys

import bpy
from mathutils import Vector
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aethryx_divine.rig import fit, skeleton, weights, smooth

VOWELS = {
    "sil": (0,0,0), "pp": (-.7,-.10,0), "ff": (1.5,.04,1),
    "th": (2.4,.01,-.4), "dd": (3,.08,.6), "kk": (4.1,.12,-.3),
    "ch": (2.7,-.22,.3), "ss": (1,.18,.8), "nn": (1.6,.11,0),
    "rr": (3.7,-.25,-.3), "aa": (7.4,.04,-.8), "e": (4,.21,1.5),
    "ih": (2.4,.2,1.2), "oh": (6,-.31,-1), "ou": (3,-.49,0)
}
PALETTE = {
    "Face": "ffffff", "Skin": "ffffff", "Rose": "ffffff", "Azure": "ffffff",
    "Lips": "ffffff", "Silk": "ffffff", "Liner": "290e24", "Brows": "a95048",
    "Fold": "d57e73", "Gold": "f6b047", "Milk": "fce4f3", "Pink": "fc4d94",
    "Coral": "db4362", "Ocean": "24cdeb", "Wine": "6d1830", "Ivory": "fff3eb",
}


def coords(seq):
    p = np.empty((len(seq),3),"f")
    seq.foreach_get("co",p.ravel())
    return p.astype(float)


def set_uv(mesh, uv):
    layer = mesh.uv_layers.active or mesh.uv_layers.new(name="UVMap")
    ids = np.empty(len(mesh.loops),"i")
    mesh.loops.foreach_get("vertex_index",ids)
    layer.uv.foreach_set("vector", np.ascontiguousarray(uv[ids],"f").ravel())


def materials(folder):
    mats = {}
    for name, value in PALETTE.items():
        mat = bpy.data.materials.new("DG_"+name)
        mat.use_nodes = True
        tree = mat.node_tree
        bs = tree.nodes.get("Principled BSDF")
        color = tuple((int(value[i:i+2],16)/255.)**2.2 for i in (0,2,4))+(1.,)
        mat.diffuse_color = color
        bs.inputs["Base Color"].default_value = color
        bs.inputs["Roughness"].default_value = .35 if name in ("Rose","Azure","Gold") else .61
        bs.inputs["Specular IOR Level"].default_value = .2
        if name=="Gold":
            bs.inputs["Metallic"].default_value = .68
        if name in ("Face","Rose","Azure","Lips","Silk","Skin"):
            path = folder / (name+".png")
            if name in ("Face","Rose","Azure"):
                src = bpy.data.images["Peach" if name=="Face" else name]
                src.save(filepath=str(path))
            im = bpy.data.images.load(str(path),check_existing=False)
            im.pack()
            tex = tree.nodes.new("ShaderNodeTexImage")
            tex.location = (-460,280)
            tex.image = im
            tree.links.new(tex.outputs[0],bs.inputs["Base Color"])
            mat.use_backface_culling = False
        mats[name] = mat
    return mats


def classify(ob):
    n = ob.name.split(".")[0]
    m = ob.material_slots[0].material.name
    if n.startswith("Anatomy"):
        return "body","Skin"
    if n.startswith("Head"):
        return "head","Face"
    if n.startswith("Iris"):
        return "head","Rose" if "Rose" in m else "Azure"
    if n.startswith("Lips"):
        return "head","Lips"
    if n.startswith(("025B","Filament")) or "Hair" in m:
        return "hair" if n.startswith("025B") else "head","Silk"
    if n in ("Bodice","Briefs","Halter","Satin Bodice","Satin Briefs"):
        return "garment","Milk" if n in ("Bodice","Briefs") else "Pink"
    if n in ("Bangle","Manicure","Pedicure"):
        return "body","Gold" if n=="Bangle" else ("Ocean" if "Cyan" in m else "Pink")
    if n in ("Bail","Hamsa","Hamsa stone","Drop","Pearl","Teardrop"):
        return "earring",{"Aquamarine":"Ocean","Tourmaline":"Pink","Jewel":"Pink",
                          "Jewel.001":"Ocean"}.get(m,"Gold")
    if n in ("Branch","Root","Leaf","Medallion","Tree","Fine chain"):
        return "garment","Gold"
    return "head",{"Brow":"Brows","Nostril":"Fold","Lower lid":"Brows","Fold":"Fold",
                   "Ear":"Skin","Tongue":"Coral","Oral cavity":"Wine","Incisors":"Ivory"}.get(n,"Liner")


def hair(ob, p, mesh):
    # Rebuild the regular 025B rings in a curved frame. Roots sit inside the crown.
    x, y, z = p.T
    if ob.name.startswith("025B"):
        parts = ob.name.split()
        side, i = int(parts[2]), int(parts[-1])
        back = parts[1]=="Rear"
        layer = int(parts[3]) if back else 0
        if len(p) != 101*12:
            raise ValueError("La plantilla no tiene anillos de cabello 025B.")
        t = np.arange(101)/100.
        f = i/9 if back else i/7
        phase = i*1.74+layer*1.8+side*.43
        fan = smooth(t,0,.76)
        amp = (.009+.024*t)
        if back:
            cx = (.009+.076*f)*(1-fan)+(.004+.179*f)*fan
            cx += amp*np.sin(t*math.pi*3.15+phase*.27)*(.32+fan)
            cy = .029+.044*(1-f)+.009*layer+smooth(t,0,.29)*(.066+.021*layer)
            cy += .057*np.sin(math.pi*t)+.018*np.sin(9*t+phase)*t
            length = .47+.16*(.5+.5*np.sin(phase))+.035*layer
        else:
            cx = .061+.033*f+(.129+.032*f)*smooth(t,0,.57)
            cx += .031*np.sin(t*math.pi*3.26+f*1.6)*t
            cy = .006+.052*f+(.042+.052*f)*smooth(t,.07,.6)+.027*np.sin(10*t+phase)*t
            length = .53+.095*np.sin(phase)
        cz = 1.749-.022*f-t*length
        centers = np.column_stack((side*cx,cy,cz))
        tangent = np.gradient(centers,axis=0)
        tangent /= np.linalg.norm(tangent,axis=1)[:,None]
        across = np.cross(tangent,[side*(.42 if back else 1.15),1,0])
        across /= np.linalg.norm(across,axis=1)[:,None]
        normal = np.cross(tangent,across)
        a = np.arange(12)[None,:]*np.pi/6
        radius = (.24+.76*np.sin(np.pi*t)**.45)*(1-.94*smooth(t,.59,1))
        radius = radius[:,None,None]*(.022+.007*np.sin(phase))
        rings = centers[:,None]+radius*(across[:,None]*np.cos(a)[...,None]+
                                        .38*normal[:,None]*np.sin(a)[...,None])
        p[:] = rings.reshape(-1,3)
        blue = (i in (2,7) and layer!=2) if back else i in (0,3,7)
        u = .02+.46*np.tile(np.arange(12)/11,101)+(.5 if blue else 0)
        set_uv(mesh,np.column_stack((u,1-np.repeat(t,12)*.987)))
    else:
        u = .08+.16*(x-x.min())/max(.0001,np.ptp(x))
        v = .995-np.clip((1.8-z)*1.67,.01,.88)
        set_uv(mesh,np.column_stack((u,v)))


def morphs(ob, original, p):
    keys = original.data.shape_keys
    def key(name, delta):
        if not ob.data.shape_keys:
            ob.shape_key_add(name="Basis",from_mix=False)
        block = ob.shape_key_add(name=name,from_mix=False)
        block.value = 0.
        block.data.foreach_set("co",np.ascontiguousarray(p+delta,"f").ravel())

    if keys and "HD Parpadeo C" in keys.key_blocks:
        for target,source in [("Blink","HD Parpadeo C"),("LookLeft","Arc 3 X 1"),
                              ("LookRight","Arc 3 X -1"),("LookUp","Arc 3 Y 1"),
                              ("LookDown","Arc 3 Y -1")]:
            if source in keys.key_blocks:
                k = keys.key_blocks[source]
                key(target,coords(k.data)-coords(k.relative_key.data))
    if original.name.startswith("Brow"):
        for name,z in (("Surprise",.006),("Frown",-.003)):
            d = np.zeros_like(p)
            d[:,2] = z*(1.3-abs(p[:,0])*14)
            key(name,d)
    if original.name.startswith("Lips"):
        if len(p)!=69*39:
            raise ValueError("Topología labial incompatible.")
        u,v = np.indices((69,39)).reshape(2,-1)/np.array([[68.],[38.]])
        set_uv(ob.data,np.column_stack((u,1-v)))
        t = u*2-1
        poses = {"vrc.v_"+n:params for n,params in VOWELS.items()}
        poses.update(Smile=(.7,.14,3.2),Frown=(.2,-.03,-4),Surprise=(5,-.42,0))
        for name,(gap,width,smile) in poses.items():
            d = np.zeros_like(p)
            d[:,0] = p[:,0]*width
            d[:,2] = (smile*t*t-gap*(1-t*t)*np.tanh((v-.425)*13))*.001
            d[:,1] = -.00035-.0007*abs(width)-.0007*t*t*max(0,width)*5
            if name=="vrc.v_sil":
                d[:] = 0
            key(name,d)


def armature(profile):
    data = bpy.data.armatures.new("Humanoid")
    rig = bpy.data.objects.new("Genesis",data)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for name,(parent,head,tail) in skeleton(profile).items():
        bone = data.edit_bones.new(name)
        bone.head, bone.tail = head, tail
        if parent:
            bone.parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    rig.show_in_front = True
    data.display_type = "STICK"
    return rig


def bind(ob, rig, p, role):
    fields = weights(p,role)
    if not np.allclose(sum(fields.values()),1.,atol=1e-6):
        raise ValueError("Pesos sin normalizar en "+ob.name)
    # Quantize weights as a partition of 255 to batch Blender vertex assignments.
    ob.vertex_groups.clear()
    cumulative = np.zeros(len(p))
    for name,field in fields.items():
        group = ob.vertex_groups.new(name=name)
        previous = np.rint(cumulative*255)
        cumulative += field
        quant = (np.rint(cumulative*255)-previous).astype(int)
        ids = np.flatnonzero(quant)
        if not len(ids):
            continue
        ids = ids[np.argsort(quant[ids])]
        for indices in np.split(ids,np.flatnonzero(np.diff(quant[ids]))+1):
            group.add(indices.tolist(),float(quant[indices[0]]/255),"REPLACE")
    ob.parent = rig
    ob.modifiers.new("Skin","ARMATURE").object = rig


def build(out, profile):
    scene = bpy.context.scene
    originals = [o for o in scene.objects if o.type=="MESH" and not o.hide_render and not o.hide_get()]
    if not any(o.name.startswith("025B Rear") for o in originals):
        raise ValueError("Elige una plantilla Renaissance con cabello 025B o posterior.")
    rig = armature(profile)
    mats = materials(out/"Textures")
    dg = bpy.context.evaluated_depsgraph_get()
    groups = {}
    meshes = []
    for src in originals:
        role, paint = classify(src)
        if role not in groups:
            groups[role] = bpy.data.collections.new("Genesis | "+role)
            scene.collection.children.link(groups[role])
        evaluated = src.evaluated_get(dg)
        mesh = bpy.data.meshes.new_from_object(evaluated,depsgraph=dg)
        local = coords(mesh.vertices)
        matrix = np.array(evaluated.matrix_world)
        p = local@matrix[:3,:3].T+matrix[:3,3]
        if paint=="Silk":
            hair(src,p,mesh)
        if src.name.startswith(("Briefs","Satin Briefs")):
            # Add clearance at the centre line where leg influences diverge.
            t = (1-smooth(abs(p[:,0]),.015,.085))*(1-smooth(p[:,2],1.01,1.075))
            p[:,1] += np.tanh(p[:,1]/.02)*t*.0024
            p[:,2] -= .0018*t
        if paint=="Skin":
            set_uv(mesh,np.column_stack((.5+p[:,0],p[:,2]/1.8)))
        adjusted = (fit(p,profile)-matrix[:3,3])@np.linalg.inv(matrix[:3,:3]).T
        mesh.vertices.foreach_set("co",np.ascontiguousarray(adjusted,"f").ravel())
        mesh.materials.clear()
        mesh.materials.append(mats[paint])
        while mesh.color_attributes:
            mesh.color_attributes.remove(mesh.color_attributes[0])
        mesh.polygons.foreach_set("use_smooth",np.ones(len(mesh.polygons),bool))
        mesh.update()
        ob = bpy.data.objects.new("DG "+src.name,mesh)
        groups[role].objects.link(ob)
        ob.matrix_world = evaluated.matrix_world
        morphs(ob,src,adjusted)
        bind(ob,rig,p,role)
        meshes.append(ob)
    # Disable the source collections as a whole. Accessory visibility has legacy drivers.
    for src in originals:
        for collection in src.users_collection:
            if collection != scene.collection:
                collection.hide_render = collection.hide_viewport = True
        src.driver_remove("hide_render")
        src.driver_remove("hide_viewport")
        src.hide_render = src.hide_viewport = True
    bpy.ops.object.select_all(action="DESELECT")
    # Reduce high density regions on the derivative only. Preserve all facial lattices.
    for ob in meshes:
        if ob.data.shape_keys or len(ob.data.vertices)<300:
            continue
        mod = ob.modifiers.new("Reduction","DECIMATE")
        mod.ratio = .14 if "Anatomy" in ob.name else .25
        if "025B" in ob.name:
            mod.ratio = .18
        if "Head" in ob.name:
            mod.ratio = .4
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_move_to_index(modifier=mod.name,index=0)
        bpy.ops.object.modifier_apply(modifier=mod.name)
    for ob in meshes:
        ob.select_set(True)
        if len(ob.vertex_groups)>1:
            bpy.context.view_layer.objects.active = ob
            bpy.ops.object.vertex_group_limit_total(limit=4,group_select_mode="ALL")
            bpy.ops.object.vertex_group_normalize_all(lock_active=False)
        ob.select_set(False)
    for ob in meshes+[rig]:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = rig
    for obj in scene.objects:
        if obj.type=="EMPTY" and obj.name.startswith("00"):
            obj.hide_viewport=True
    return rig, meshes, mats


def camera_setup():
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.exposure = 0
    scene.world = bpy.data.worlds.new("Violet dusk")
    scene.world.use_nodes = True
    sky = scene.world.node_tree.nodes["Background"]
    sky.inputs[0].default_value = (.024,.016,.045,1)
    sky.inputs[1].default_value = .7
    for o in scene.objects:
        if o.type=="LIGHT":
            o.hide_render=True
    for name,xyz,rgb,energy in [
        ("Pearl",(-1.4,-2.3,2.7),(1,.95,.9),79),
        ("Sky",(1.5,-1.6,1.6),(.83,.88,1),28),
        ("Rose",(-1.,1.,1.8),(1,.44,.75),52),
        ("Halo",(.9,.9,2.1),(.6,.82,1),44)]:
        data = bpy.data.lights.new(name,"AREA")
        data.energy, data.size, data.color = energy, 1.45, rgb
        light = bpy.data.objects.new(name,data)
        scene.collection.objects.link(light)
        light.location = xyz
        light.rotation_euler = (Vector((0,0,1.17))-light.location).to_track_quat("-Z","Y").to_euler()
    cam = bpy.data.objects.new("Genesis Review",bpy.data.cameras.new("Review"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type = "ORTHO"
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=="VIEW_3D":
                space=area.spaces.active
                space.camera=cam
                space.region_3d.view_perspective="CAMERA"
                space.region_3d.view_camera_zoom=-2
                space.overlay.show_overlays=False
                space.shading.type="MATERIAL"
    return scene


def view(scene, angle, z, scale, width=900, height=1260):
    cam = scene.camera
    a = math.radians(angle)
    target = Vector((0,0,z))
    cam.location = target+Vector((3*math.sin(a),-3*math.cos(a),0))
    cam.rotation_euler = (target-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.ortho_scale = scale
    scene.render.resolution_x, scene.render.resolution_y = width, height


def toon(mat):
    tree = mat.node_tree
    nodes = tree.nodes
    link = tree.links.new
    bs = nodes.get("Principled BSDF")
    rgb = nodes.new("ShaderNodeShaderToRGB")
    rgb.location = (260,0)
    diffuse = nodes.new("ShaderNodeBsdfDiffuse")
    diffuse.location = (30,-240)
    link(diffuse.outputs[0],rgb.inputs[0])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.location = (470,0)
    link(rgb.outputs[0],ramp.inputs[0])
    steps = ramp.color_ramp
    steps.interpolation = "EASE"
    steps.elements[0].color = (.65,.46,.57,1)
    steps.elements[1].position = .96
    steps.elements.new(.38).color = (.82,.66,.77,1)
    steps.elements.new(.45).color = (.94,.87,.94,1)
    mix = nodes.new("ShaderNodeMixRGB")
    mix.location = (800,150)
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 1
    link(ramp.outputs[0],mix.inputs[1])
    base = bs.inputs["Base Color"]
    if base.is_linked:
        link(base.links[0].from_socket,mix.inputs[2])
    else:
        mix.inputs[2].default_value = base.default_value
    emit = nodes.new("ShaderNodeEmission")
    emit.location = (1020,150)
    layer = nodes.new("ShaderNodeLayerWeight")
    layer.location = (480,-330)
    edge = nodes.new("ShaderNodeMixRGB")
    edge.blend_type = "MULTIPLY"
    edge.location = (850,-230)
    edge.inputs[2].default_value = (.78,.47,.57,1)
    link(layer.outputs["Fresnel"],edge.inputs[0])
    link(mix.outputs[0],edge.inputs[1])
    link(edge.outputs[0],emit.inputs[0])
    output = nodes.get("Material Output")
    output.location = (1260,150)
    link(emit.outputs[0],output.inputs[0])


def main(out, name):
    profile = json.loads((out/"profile.json").read_text())
    rig, meshes, mats = build(out,profile)
    def neutral():
        for ob in meshes:
            if ob.data.shape_keys:
                for key in list(ob.data.shape_keys.key_blocks)[1:]:
                    key.value = 0.
        bpy.context.view_layer.update()
    neutral()
    scene = camera_setup()
    view(scene,0,.85,1.81)
    print("Bound",len(meshes),flush=True)
    errors = []
    for ob in meshes:
        for vertex in ob.data.vertices:
            w = [g.weight for g in vertex.groups if g.weight>0]
            if len(w)>4 or abs(sum(w)-1)>1e-4:
                errors.append(ob.name)
                break
    if errors:
        raise ValueError("Pesos incorrectos "+str(errors[:10]))
    summary = dict(bones=len(rig.data.bones),meshes=len(meshes),
                   vertices=sum(len(o.data.vertices) for o in meshes),
                   triangles=sum(len(o.data.loop_triangles) for o in meshes),
                   shapes={o.name:list(o.data.shape_keys.key_blocks.keys()) for o in meshes if o.data.shape_keys})
    (out/"audit.json").write_text(json.dumps(summary,indent=2))
    final = out/(name+"_Final_027")
    bpy.ops.export_scene.fbx(filepath=str(final)+".fbx",use_selection=True,add_leaf_bones=False,
                             bake_anim=False,object_types={"ARMATURE","MESH"},path_mode="COPY",
                             embed_textures=True,use_mesh_modifiers=False,axis_forward="-Z",axis_up="Y")
    bpy.ops.export_scene.gltf(filepath=str(final)+".glb",use_selection=True,export_format="GLB",
                              export_animations=False,export_morph=True,export_skins=True)
    neutral()
    for name_,mat in mats.items():
        if name_!="Gold":
            toon(mat)
    scene.render.filepath="//Front.png"
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=="VIEW_3D":
                area.spaces.active.region_3d.view_camera_zoom=22.
                area.spaces.active.shading.type="RENDERED"
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(name+"_Master_027.blend")))
    for label,angle,z,scale in [("Face",0,1.51,.393),("Front",0,.85,1.81),
                                ("ThreeQuarter",39,1.447,.57),("Side",90,.85,1.81),("Back",180,.85,1.81),
                                ("Smile",0,1.51,.393),("Blink",0,1.51,.393),("Speech",0,1.51,.393)]:
        for ob in meshes:
            if ob.data.shape_keys:
                for k in list(ob.data.shape_keys.key_blocks)[1:]:
                    k.value = float(k.name==label or (label=="Speech" and k.name=="vrc.v_aa"))
        view(scene,angle,z,scale)
        scene.render.filepath=str(out/(label+".png"))
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main(Path(sys.argv[-2]),sys.argv[-1])
