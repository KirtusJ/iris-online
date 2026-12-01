"""Quick greybox views for Z4's own inspection (not presentation).

    blender -b FILE.blend --python quick_views.py -- OUTDIR [samples]
"""
import math
import os
import sys

import bpy

args = sys.argv[sys.argv.index("--") + 1:]
out = args[0]
samples = int(args[1]) if len(args) > 1 else 16
os.makedirs(out, exist_ok=True)
s = bpy.context.scene
s.render.engine = "CYCLES"
s.cycles.device = "CPU"
s.cycles.samples = samples
s.cycles.use_denoising = True
s.render.resolution_x, s.render.resolution_y = 1600, 1000
world = bpy.data.worlds.new("w") if not s.world else s.world
s.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.35, 0.38, 0.45, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.6
for o in bpy.data.objects:  # hide gameplay empties' clutter
    if o.type == "EMPTY":
        o.hide_render = True


def shot(name, loc, rot, ortho=None, lens=24):
    cam = bpy.data.objects.get("QuickCam") or bpy.data.objects.new("QuickCam", bpy.data.cameras.new("QuickCam"))
    if cam.name not in s.collection.objects:
        s.collection.objects.link(cam)
    cam.location = loc
    cam.rotation_euler = [math.radians(a) for a in rot]
    cam.data.clip_end = 1000
    if ortho:
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = ortho
    else:
        cam.data.type = "PERSP"
        cam.data.lens = lens
    s.camera = cam
    s.render.filepath = os.path.join(out, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("VIEW", name)


shot("top", (8, -12, 120), (0, 0, 0), ortho=160)
shot("iso_se", (110, -95, 70), (60, 0, 50), lens=26)
shot("iso_nw", (-95, 70, 65), (58, 0, 225), lens=24)
