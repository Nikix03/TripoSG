import bpy
import sys
import json
from pathlib import Path
from mathutils import Vector

args = sys.argv[sys.argv.index("--")+1:]
source = Path(args[0])
out = Path(args[1])

bpy.ops.wm.open_mainfile(filepath=str(source))

scene = bpy.context.scene
report = []

# Recover material response.

for mat in bpy.data.materials:
    if not mat.node_tree:
        continue

    for node in mat.node_tree.nodes:
        if node.type != "BSDF_PRINCIPLED":
            continue

        changes = []

        emission = node.inputs.get("Emission Strength")

        if emission is not None:
            for link in list(emission.links):
                mat.node_tree.links.remove(link)

            emission.default_value = 0.0
            changes.append("emission_disabled")

        roughness = node.inputs.get("Roughness")

        if roughness is not None and not roughness.is_linked:
            roughness.default_value = max(
                0.38, roughness.default_value
            )

        report.append({
            "material": mat.name,
            "changes": changes
        })

# Remove previous studio lights and cameras.

for obj in list(scene.objects):
    if obj.type in {"LIGHT", "CAMERA"}:
        bpy.data.objects.remove(obj, do_unlink=True)

meshes = [
    o for o in scene.objects
    if o.type == "MESH"
    and o.visible_get()
    and not o.hide_render
]

depsgraph = bpy.context.evaluated_depsgraph_get()

points = []

for obj in meshes:
    evaluated = obj.evaluated_get(depsgraph)
    points.extend(
        evaluated.matrix_world @ Vector(p)
        for p in evaluated.bound_box
    )

if not points:
    raise RuntimeError("No visible geometry")

lo = Vector([min(p[i] for p in points) for i in range(3)])
hi = Vector([max(p[i] for p in points) for i in range(3)])

center = (lo+hi)/2
height = hi.z-lo.z

scene.world = bpy.data.worlds.new("Niki Soft Studio")
scene.world.use_nodes = True

bg = scene.world.node_tree.nodes.get("Background")
bg.inputs["Color"].default_value = (0.22,0.22,0.22,1)
bg.inputs["Strength"].default_value = 0.3

scene.view_settings.view_transform = "AgX"
scene.view_settings.exposure = -0.5
scene.view_settings.gamma = 1.0

def aim(obj,target):
    obj.rotation_euler = (
        target-obj.location
    ).to_track_quat("-Z","Y").to_euler()

def light(name,offset,power,size):
    data = bpy.data.lights.new(name,"AREA")
    obj = bpy.data.objects.new(name,data)
    scene.collection.objects.link(obj)

    obj.location = center+Vector(offset)*height

    data.energy = power*height**2
    data.shape = "DISK"
    data.size = size*height

    aim(obj,center)

light("Soft Key",(-1,-2,1.5),65,1.5)
light("Soft Fill",(1.5,-1,0.5),30,1.5)
light("Soft Rim",(0,1.5,1.5),45,1.0)

camera_data = bpy.data.cameras.new("Niki Camera")
camera = bpy.data.objects.new("Niki Camera",camera_data)

scene.collection.objects.link(camera)
scene.camera = camera

camera_data.type = "ORTHO"
camera_data.clip_end = 100

scene.render.engine = "CYCLES"
scene.cycles.samples = 32
scene.cycles.use_denoising = True

try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()

    for device in prefs.devices:
        device.use = device.type == "OPTIX"

    if any(d.use for d in prefs.devices):
        scene.cycles.device = "GPU"

except Exception:
    scene.cycles.device = "CPU"

scene.render.resolution_x = 1200
scene.render.resolution_y = 1500
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"

def setup_camera(target,direction,scale):
    camera.location = target+Vector(direction)*height*3
    camera_data.ortho_scale = scale
    aim(camera,target)

def render(name,target,direction,scale):
    setup_camera(target,direction,scale)
    scene.render.filepath = str(out/(name+".png"))
    bpy.ops.render.render(write_still=True)

scale = max(height*1.15,(hi.x-lo.x)*1.35)

render("01_Front",center,(0,-1,0),scale)
render("02_ThreeQuarter",center,(0.7,-1,0),scale)

face = Vector((center.x,center.y,hi.z-height*0.14))

render("03_Face",face,(0,-1,0),height*0.36)

setup_camera(center,(0,-1,0),scale)

# Clean viewport presentation.

bpy.ops.object.select_all(action="DESELECT")

for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            space.overlay.show_overlays = False
            space.region_3d.view_location = center
            space.region_3d.view_rotation = camera.rotation_euler.to_quaternion()
            space.region_3d.view_distance = height*1.6
            space.region_3d.view_perspective = "ORTHO"
            space.shading.type = "MATERIAL"

bpy.ops.file.pack_all()

bpy.ops.wm.save_as_mainfile(
    filepath=str(out/"Niki_Material_Recovery.blend")
)

# Export avatar without studio cameras or lights.

rig = bpy.data.objects.get("Genesis Humanoid")

if rig is None:
    raise RuntimeError("Humanoid rig missing")

bpy.ops.object.select_all(action="DESELECT")

for obj in meshes+[rig]:
    obj.select_set(True)

bpy.context.view_layer.objects.active = rig

bpy.ops.export_scene.fbx(
    filepath=str(out/"Niki_Material_Recovery.fbx"),
    use_selection=True,
    object_types={"MESH","ARMATURE"},
    add_leaf_bones=False,
    bake_anim=False,
    path_mode="COPY",
    embed_textures=True
)

(out/"material_report.json").write_text(
    json.dumps(report,indent=2),
    encoding="utf-8"
)

print("MATERIAL_RECOVERY_COMPLETE",flush=True)
