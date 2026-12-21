"""Build a packed Blender review scene from an already rigged Niki master."""
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
scene = bpy.context.scene
rig, = [obj for obj in scene.objects if obj.type == "ARMATURE"]
meshes = [obj for obj in scene.objects if obj.type == "MESH" and obj.find_armature() == rig]
corners = [obj.matrix_world @ Vector(point) for obj in meshes for point in obj.bound_box]
center = Vector([(max(p[i] for p in corners) + min(p[i] for p in corners)) / 2 for i in range(3)])
height = max(p.z for p in corners) - min(p.z for p in corners)
for obj in scene.objects:
    if obj.type == "MESH" and obj not in meshes:
        obj.hide_render = True

def bone(name):
    return rig.matrix_world @ rig.pose.bones[name].head

def aim(obj, location, target):
    obj.location = location
    obj.rotation_euler = (target - location).to_track_quat("-Z", "Y").to_euler()

bpy.ops.object.camera_add()
cam = bpy.context.object
cam.name = "Niki · cámara de inspección"
cam.data.type = "ORTHO"
scene.camera = cam
for offset, power, size in [((-1,-2,2),80,2),((1,-1,.6),40,1.5),((0,1,2),75,1.3)]:
    bpy.ops.object.light_add(type="AREA")
    lamp = bpy.context.object
    aim(lamp, center + Vector(offset)*height, center)
    lamp.data.energy = power * height**2
    lamp.data.shape = "DISK"
    lamp.data.size = size * height
scene.render.engine = "CYCLES"
scene.cycles.samples = 6
scene.cycles.use_denoising = True
scene.world = scene.world or bpy.data.worlds.new("Estudio")
scene.world.use_nodes = True
scene.world.node_tree.nodes.get("Background").inputs[0].default_value = (.18,.21,.29,1)
scene.render.resolution_x = 640
scene.render.resolution_y = 800
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.view_settings.view_transform = "AgX"
scene.render.film_transparent = False

def frame(target, direction, scale):
    aim(cam, target + direction.normalized()*height*2.6, target)
    cam.data.ortho_scale = height * scale

def render(name):
    scene.render.filepath = str(out/"Renders"/(name+".png"))
    bpy.ops.render.render(write_still=True)

front = Vector((0,-1,0))
frame(center,front,1.3)
bpy.ops.file.pack_all()
for image in bpy.data.images:
    if image.source == "FILE" and not image.packed_file:
        raise RuntimeError("External image: " + image.name)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(out/"Niki_Master.blend"))
render("01-Cuerpo")
frame(center,Vector((1,0,0)),1.3)
render("02-Lateral")
frame(center,-front,1.3)
render("03-Posterior")
eyes = (bone("LeftEye") + bone("RightEye"))/2
frame(eyes,front,.31)
render("04-Rostro")
face = next(obj for obj in meshes if obj.data.shape_keys and "Smile" in obj.data.shape_keys.key_blocks)
for shape in ("Smile","Sad","Blink","vrc.v_aa"):
    key = face.data.shape_keys.key_blocks[shape]
    key.value = .85
    render(shape)
    key.value = 0
frame(bone("LeftMiddleProximal"),Vector((0,-1,.35)),.15)
render("05-Mano")
for name,angle in (("LeftUpperArm",32),("RightUpperLeg",24),("RightLowerLeg",-30),("Head",12)):
    joint = rig.pose.bones[name]
    joint.rotation_mode = "XYZ"
    joint.rotation_euler.x += math.radians(angle)
bpy.context.view_layer.update()
frame(center,Vector((.24,-1,.1)),1.3)
render("06-Pose")
