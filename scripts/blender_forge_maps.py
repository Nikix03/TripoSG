"""CPU-only material bakes on a transient copy. Never save the source blend."""
from pathlib import Path
import sys
import time
import json
import bpy


def bake_maps(folder, size):
    if size not in (1024,2048):
        raise ValueError("Unsupported bake resolution")
    folder = folder.resolve()
    folder.mkdir(parents=True)
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=4
    scene.render.threads_mode='FIXED'
    scene.render.threads=4
    scene.render.bake.margin=4
    scene.render.bake.use_selected_to_active=False
    body=max((o for o in scene.objects if o.type=='MESH'),key=lambda o:len(o.data.polygons))
    if not body.data.uv_layers or len(body.material_slots)!=1:
        raise ValueError("Expected the original body atlas")
    bpy.ops.object.select_all(action='DESELECT')
    body.select_set(True)
    bpy.context.view_layer.objects.active=body
    nodes=body.active_material.node_tree.nodes
    dest=nodes.new('ShaderNodeTexImage')
    nodes.active=dest
    log={}
    for kind,name in [('NORMAL','Normal'),('AO','AO')]:
        start=time.monotonic()
        image=bpy.data.images.new(name,width=size,height=size,alpha=False)
        image.colorspace_settings.name='Non-Color'
        dest.image=image
        if 'FINISHED' not in bpy.ops.object.bake(type=kind,normal_space='TANGENT'):
            raise RuntimeError('Bake failed: '+kind)
        image.filepath_raw=str(folder/(name+'.png'))
        image.file_format='PNG'
        image.save()
        log[name]=time.monotonic()-start
        (folder/'bake.json').write_text(json.dumps(log))


if __name__=='__main__':
    folder,size=sys.argv[sys.argv.index('--')+1:]
    bake_maps(Path(folder),int(size))
