"""Validate original mesh cages and controls, then export separate evaluated copies."""
import hashlib
import json
import sys
import time
from pathlib import Path

import bpy
import numpy as np

started = time.monotonic()
master = Path(bpy.data.filepath)
out = master.parent
report = {"blender":bpy.app.version_string}
config = json.loads((out/"Niki_Anime_Preset.json").read_text())
audit = json.loads((out/"Mesh_Audit.json").read_text())


def signature(o):
    mesh = o.data
    co = np.empty(len(mesh.vertices)*3,"f")
    ids = np.empty(len(mesh.loops),"i")
    starts = np.empty(len(mesh.polygons),"i")
    mesh.vertices.foreach_get("co",co)
    mesh.loops.foreach_get("vertex_index",ids)
    mesh.polygons.foreach_get("loop_start",starts)
    return hashlib.sha256(co.tobytes()+ids.tobytes()+starts.tobytes()
                          +np.array(o.matrix_world).tobytes()).digest()


source = Path(sys.argv[-1])
assert source.resolve()!=master.resolve()
bpy.ops.wm.open_mainfile(filepath=str(source),use_scripts=False)
originals = {o.name:signature(o) for o in bpy.context.scene.objects if o.type=="MESH"}
assert len(originals)==(162 if config.get("order")==17 else 151) and originals.keys()==audit.keys()
bpy.ops.wm.open_mainfile(filepath=str(master),use_scripts=False)
scene = bpy.context.scene
objects = bpy.data.objects
ctrl = objects["00 | ANIME HD"]
graph = bpy.context.evaluated_depsgraph_get()
for name,key in originals.items():
    assert signature(objects[name])==key, name
    assert all(m in bpy.data.materials for m in audit[name]["materials"])
report["unchanged_source_basis_transform_topology"] = len(originals)
report["original_materials_preserved"] = True
report["master_textures"] = {}
for path in (out/"Textures_HD"/"2048").glob("*.png"):
    im = bpy.data.images[path.stem]
    assert im.packed_file and im.size[:]==(2048,2048)
    assert hashlib.sha256(im.packed_file.data).digest()==hashlib.sha256(path.read_bytes()).digest()
    report["master_textures"][im.name] = list(im.size)
assert len(report["master_textures"])==6


def set_values(**values):
    for key,val in values.items():
        ctrl[key] = val
    ctrl.update_tag()
    bpy.context.view_layer.update()


def iris():
    o = next(o for o in scene.objects if o.name.startswith("Iris"))
    vec = np.empty((5985,3),"f")
    o.evaluated_get(graph).data.vertices.foreach_get("co",vec.ravel())
    return vec.reshape(105,57,3)


def aperture_mm():
    p = iris()
    return float(np.max(abs(p[:,0,2]-p[:,-1,2]))*1000)


report["blink_mm"] = {}
for i in (1,2,3):
    samples = []
    for value in (0.,.5,1.):
        set_values(Variante=i,Parpadeo=value)
        samples.append(round(aperture_mm(),3))
    assert samples[0]>20 and samples[0]>samples[1]>samples[2] and samples[2]<.3
    report["blink_mm"][i] = samples
for index,profile in enumerate(config["profiles"],1):
    set_values(Material=index)
    node = bpy.data.materials["HD_Peach"].node_tree.nodes.get("Principled BSDF")
    assert abs(node.inputs["Subsurface Weight"].default_value-profile["scatter"])<1e-5
set_values(**config["channels"])
rest = iris()
set_values(VistaX=2.,VistaY=0.,Reflejo=0.)
if config.get("surface_gaze"):
    moved = iris()
    delta = (moved[52,28]-rest[52,28])*1000
    assert abs(delta[0])>3 and abs(delta[1])>.05 and abs(delta[2])>1
    np.testing.assert_allclose(moved[[0,-1]],rest[[0,-1]],atol=1e-6)
    report["right_eye_center_displacement_mm"] = delta.tolist()
for name in ("HD_Rose","HD_Azure"):
    tree = bpy.data.materials[name].node_tree
    if config.get("surface_gaze"):
        assert all(n.inputs["Vector"].links[0].from_node.type=="TEX_COORD"
                   for n in tree.nodes if n.type=="TEX_IMAGE")
    else:
        shift = next(n for n in tree.nodes if n.type=="COMBXYZ")
        assert shift.inputs[0].default_value<-.07 and shift.inputs[1].default_value>.05
    assert next(n for n in tree.nodes if n.type=="MIX_RGB").inputs[0].default_value==0.
set_values(**config["channels"])
report["controllers"] = "3 apertures, gaze XY, iris reflection and 4 shader presets checked"
for collection in (bpy.data.objects,bpy.data.shape_keys,bpy.data.materials,bpy.data.worlds):
    for item in collection:
        owner = getattr(item,"node_tree",None) or item
        if owner.animation_data:
            assert all(f.driver.is_valid for f in owner.animation_data.drivers), item.name

# Only use simple portable BSDF graphs on export. Keep VC distinct from constant colours.
materials = {}
def simple(old):
    if old.name in materials:
        return materials[old.name]
    name = old.name
    if name.startswith("014.1"):
        name = "HD_Nose"
    m = bpy.data.materials.new("N16_"+name.replace(" ","_"))
    if not m.use_nodes:
        m.use_nodes = True
    materials[old.name] = m
    tree = m.node_tree
    shader = tree.nodes.get("Principled BSDF")
    before = next(n for n in old.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
    shader.inputs["Roughness"].default_value = before.inputs["Roughness"].default_value
    shader.inputs["Metallic"].default_value = before.inputs["Metallic"].default_value
    if name in ("HD_Peach","HD_Azure","HD_Rose"):
        for tex,slot in [(name[3:], "Base Color")]+([("SilkRough","Roughness")] if name=="HD_Peach" else []):
            node = tree.nodes.new("ShaderNodeTexImage")
            node.image = bpy.data.images[tex]
            node.image.filepath = str(out/"Textures_HD"/"2048"/(tex+".png"))
            tree.links.new(node.outputs[0],shader.inputs[slot])
    else:
        rgba = list(before.inputs[0].default_value)
        if name in ("HD_Smile","HD_Pearl","HD_Skin","HD_Silk"):
            rgba = [1.,1.,1.,1.]
        if name=="HD_Nose":
            rgba = [.62,.098,.087,1.]
        shader.inputs[0].default_value = rgba
        m.diffuse_color = rgba
    return m


bpy.ops.object.select_all(action="DESELECT")
vertices = triangles = count = 0
for o in list(scene.objects):
    if o.type!="MESH":
        continue
    assert not o.hide_render
    mesh = bpy.data.meshes.new_from_object(o.evaluated_get(graph),depsgraph=graph)
    co = np.empty(len(mesh.vertices)*3,"f")
    mesh.vertices.foreach_get("co",co)
    assert np.isfinite(co).all() and len(mesh.polygons)
    vertices += len(mesh.vertices)
    triangles += len(mesh.loop_triangles)
    count += 1
    mat = simple(mesh.materials[0])
    mesh.materials.clear()
    mesh.materials.append(mat)
    mesh.polygons.foreach_set("material_index",np.zeros(len(mesh.polygons),"i"))
    for layer in list(mesh.color_attributes):
        if layer.name!="HD":
            mesh.color_attributes.remove(layer)
    if mesh.color_attributes:
        mesh.color_attributes.active_color=mesh.color_attributes["HD"]
        mesh.color_attributes.render_color_index=0
    copy = bpy.data.objects.new("Static "+o.name,mesh)
    scene.collection.objects.link(copy)
    copy.matrix_world=o.matrix_world.copy()
    # Subsurf can interpolate unit guide weights a few ulps above one.
    # Static exchange meshes carry neither guide weights nor an armature.
    copy.vertex_groups.clear()
    assert not mesh.validate(verbose=True), o.name
    copy.select_set(True)
    bpy.context.view_layer.objects.active=copy
assert count==config.get("mesh_count",162)
report.update(meshes=count,vertices=vertices,triangles=triangles,material_count=len(materials))
assert "FINISHED" in bpy.ops.export_scene.fbx(filepath=str(out/"Niki_Anime_Final.fbx"),
        use_selection=True,bake_anim=False,colors_type="LINEAR",path_mode="COPY",embed_textures=True)
assert "FINISHED" in bpy.ops.export_scene.gltf(filepath=str(out/"Niki_Anime_Final.glb"),
        use_selection=True,export_vertex_color="ACTIVE")
report["validation_and_export_seconds"] = round(time.monotonic()-started,3)
(out/"export.json").write_text(json.dumps(report,indent=2))
