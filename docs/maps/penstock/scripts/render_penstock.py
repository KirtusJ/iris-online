"""Render PENSTOCK presentation shots (Cycles, CPU).

    blender -b DRESSED.blend --python render_penstock.py -- OUTDIR SAMPLES WIDTH HEIGHT [shot ...]
"""
import math
import os
import sys

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
out, samples, W, H = args[0], int(args[1]), int(args[2]), int(args[3])
only = set(args[4:])
os.makedirs(out, exist_ok=True)
s = bpy.context.scene
s.render.engine = "CYCLES"
s.cycles.device = "CPU"
s.cycles.samples = samples
s.cycles.use_denoising = True
s.cycles.max_bounces = 6
s.render.resolution_x, s.render.resolution_y = W, H
s.render.film_transparent = False
for o in bpy.data.objects:
    if o.type == "EMPTY":
        o.hide_render = True

# (name, camera location, look-at target, lens mm, note)
SHOTS = [
    ("hero_crown", (20.0, -46.0, 30.0), (46.0, -20.0, 15.0), 24, "The surge tower and Crown, city beyond"),
    ("crown_plant", (43.2, -29.3, 17.6), (49.0, -10.5, 17.2), 20, "Standing on A: plant zone, core, city"),
    ("hall_gallery", (9.0, 12.2, 10.4), (-16.0, -3.0, 1.5), 18, "Turbine Hall from Gallery N"),
    ("hall_floor", (24.0, 8.5, 1.7), (-13.0, 0.0, 3.5), 18, "Turbine Hall floor: generators as juke pillars"),
    ("well", (37.0, -11.5, -6.1), (46.5, -26.0, -6.9), 16, "B Well: the turbine runner"),
    ("plunge", (55.35, -19.4, 24.0), (55.35, -20.0, -8.0), 30, "Looking down the Plunge"),
    ("intake", (-92.0, -34.0, 13.0), (-38.0, 0.0, 6.0), 24, "From the reservoir: the Intake, the hall and the tower"),
    ("overview", (70.0, -78.0, 62.0), (12.0, -12.0, 2.0), 20, "The whole station from above"),
    ("tailrace", (-30.0, -26.0, -4.2), (22.0, -26.0, -4.5), 22, "The Tailrace"),
    ("jib", (34.0, -2.0, 15.4), (44.5, -17.0, 16.8), 20, "Out on the Jib: the exposed fast route to Crown"),
    ("valve_pit", (59.6, -11.0, -6.4), (55.0, -19.8, -4.6), 18, "The catch pool: where every fast way down ends"),
    ("ramp_cover", (27.5, 3.0, 3.4), (50.0, -8.0, -0.5), 20, "The Ramp Cover from the Yard, the Jib overhead"),
]


def look(cam, target):
    d = Vector(target) - cam.location
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


for name, loc, tgt, lens, note in SHOTS:
    if only and name not in only:
        continue
    cam = bpy.data.objects.get("PresCam") or bpy.data.objects.new("PresCam", bpy.data.cameras.new("PresCam"))
    if cam.name not in s.collection.objects:
        s.collection.objects.link(cam)
    cam.location = loc
    look(cam, tgt)
    cam.data.lens = lens
    cam.data.clip_end = 2000
    s.camera = cam
    s.render.filepath = os.path.join(out, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("SHOT", name, note, flush=True)
