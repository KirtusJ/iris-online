"""PENSTOCK art pass (Blender 4.5 LTS). Loads a checked greybox and adds materials, dressing, light and sky.

    blender -b GREYBOX.blend --python dress_penstock.py -- --out DRESSED.blend

Rules: nothing here is added to COLLISION, VARIANT_3v3 or VARIANT_6v6. Collision objects only receive
materials. Dressing objects carry iris_kind = "dressing" and never act as support or cover in the checks.
Palette (Design Atlas pp. 20, 28; brand art B1): near-black space, violet and cobalt architecture,
pale/ice-blue highlights. No team colours are used anywhere in the world.
"""
import math
import os
import random
import sys

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import penstock_geo as G  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:]
OUT = ARGS[ARGS.index("--out") + 1]
RNG = random.Random(1201)          # fixed seed: the dressing is reproducible
scene = bpy.context.scene
DRS = bpy.data.collections["DRESSING"]
PRS = bpy.data.collections["PRESENTATION"]
G.COLLECTIONS.update({c.name: c for c in bpy.data.collections})

# ----------------------------------------------------------------------------------------- palette
INK = (0.006, 0.007, 0.011)
BASALT = (0.018, 0.019, 0.026)
SLATE = (0.035, 0.038, 0.05)
COBALT = (0.05, 0.12, 0.55)
VIOLET = (0.42, 0.2, 1.0)
ICE = (0.62, 0.86, 1.0)
PALE = (0.75, 0.85, 1.0)


def node_mat(name, base, rough=0.7, metal=0.0, emit=None, emit_strength=0.0, noise_bump=0.0,
             grid=None, grid_color=None, grid_strength=0.0, alpha=None, transmission=0.0, ior=1.33):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs[0], out.inputs[0])
    bsdf.inputs["Base Color"].default_value = (*base, 1)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if transmission:
        bsdf.inputs["Transmission Weight"].default_value = transmission
        bsdf.inputs["IOR"].default_value = ior
    if alpha is not None:
        bsdf.inputs["Alpha"].default_value = alpha
    coord = nt.nodes.new("ShaderNodeTexCoord")
    if noise_bump:
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 3.0
        noise.inputs["Detail"].default_value = 8.0
        nt.links.new(coord.outputs["Object"], noise.inputs["Vector"])
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = noise_bump
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        # subtle tonal variation in the base colour
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = (*[c * 0.7 for c in base], 1)
        ramp.color_ramp.elements[1].color = (*[min(1, c * 1.5) for c in base], 1)
        nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    emission_in = None
    if emit:
        bsdf.inputs["Emission Color"].default_value = (*emit, 1)
        bsdf.inputs["Emission Strength"].default_value = emit_strength
    if grid:
        # world-aligned panel lines (2 m) glowing faintly: floor plates and readable scale
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        brick = nt.nodes.new("ShaderNodeTexBrick")
        brick.inputs["Scale"].default_value = 1.0 / grid
        brick.inputs["Mortar Size"].default_value = 0.012
        brick.offset = 0.0
        brick.inputs["Color1"].default_value = (0, 0, 0, 1)
        brick.inputs["Color2"].default_value = (0, 0, 0, 1)
        brick.inputs["Mortar"].default_value = (1, 1, 1, 1)
        nt.links.new(geo.outputs["Position"], brick.inputs["Vector"])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.inputs[6].default_value = (0, 0, 0, 1)
        mix.inputs[7].default_value = (*grid_color, 1)
        nt.links.new(brick.outputs["Fac"], mix.inputs[0])
        nt.links.new(mix.outputs[2], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = grid_strength
    mat.diffuse_color = (*base, 1)
    return mat


def top_glow(mat, color, strength, threshold=0.9):
    """Emission only on upward faces: a lit edge on top of dark metal."""
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Normal"], sep.inputs[0])
    gt = nt.nodes.new("ShaderNodeMath")
    gt.operation = "GREATER_THAN"
    gt.inputs[1].default_value = threshold
    nt.links.new(sep.outputs["Z"], gt.inputs[0])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = strength
    nt.links.new(gt.outputs[0], mul.inputs[0])
    bsdf.inputs["Emission Color"].default_value = (*color, 1)
    nt.links.new(mul.outputs[0], bsdf.inputs["Emission Strength"])
    return mat


MAT = {
    "rock": node_mat("Iris.Basalt", (0.03, 0.031, 0.042), rough=0.9, noise_bump=0.35),
    "wall": node_mat("Iris.Concrete", (0.03, 0.032, 0.045), rough=0.85, noise_bump=0.15),
    "floor": node_mat("Iris.Slate", SLATE, rough=0.45, grid=4.0, grid_color=(0.04, 0.09, 0.35), grid_strength=0.22),
    "paving": node_mat("Iris.Paving", (0.028, 0.03, 0.04), rough=0.8, noise_bump=0.2),
    "deck": node_mat("Iris.CrownDeck", (0.07, 0.075, 0.1), rough=0.35, metal=0.6, grid=2.0,
                     grid_color=(0.35, 0.2, 0.9), grid_strength=0.9),
    "metal": node_mat("Iris.Cobalt", (0.04, 0.07, 0.22), rough=0.32, metal=0.85),
    "rail": top_glow(node_mat("Iris.IceRail", (0.02, 0.035, 0.08), rough=0.3, metal=0.75), ICE, 6.0),
    "cover": node_mat("Iris.VioletPaint", (0.09, 0.06, 0.16), rough=0.45, metal=0.4),
    "glass": node_mat("Iris.Screen", (0.05, 0.08, 0.12), rough=0.1, emit=PALE, emit_strength=1.5),
    "violet_glow": node_mat("Iris.VioletGlow", (0.2, 0.1, 0.5), emit=VIOLET, emit_strength=9.0),
    "cobalt_glow": node_mat("Iris.CobaltGlow", (0.05, 0.1, 0.4), emit=(0.2, 0.35, 1.0), emit_strength=6.0),
    "ice_glow": node_mat("Iris.IceGlow", (0.4, 0.6, 0.8), emit=ICE, emit_strength=7.0),
    "water": node_mat("Iris.Water", (0.004, 0.012, 0.03), rough=0.04, noise_bump=0.25),
    "falls": node_mat("Iris.Falls", (0.35, 0.55, 0.8), rough=0.05, emit=(0.45, 0.7, 1.0), emit_strength=0.35,
                      transmission=0.9),
    "window": node_mat("Iris.CityWindow", (0.02, 0.02, 0.03), rough=0.6),
    "sign": node_mat("Iris.Sign", (0.6, 0.75, 0.95), emit=PALE, emit_strength=4.0),
    "plant_mark": node_mat("Iris.PlantMark", (0.5, 0.45, 0.9), emit=(0.75, 0.6, 1.0), emit_strength=5.0),
}

# City windows: an emissive grid driven by object coordinates (procedural lit windows)
mat = MAT["window"]
nt = mat.node_tree
bsdf = nt.nodes["Principled BSDF"]
coord = nt.nodes.new("ShaderNodeTexCoord")
brick = nt.nodes.new("ShaderNodeTexBrick")
brick.inputs["Scale"].default_value = 0.35
brick.inputs["Mortar Size"].default_value = 0.22
brick.inputs["Brick Width"].default_value = 1.6
brick.inputs["Row Height"].default_value = 1.0
brick.inputs["Color1"].default_value = (0.75, 0.85, 1.0, 1)
brick.inputs["Color2"].default_value = (0.5, 0.35, 1.0, 1)
brick.inputs["Mortar"].default_value = (0, 0, 0, 1)
geo = nt.nodes.new("ShaderNodeNewGeometry")
sxyz = nt.nodes.new("ShaderNodeSeparateXYZ")
nt.links.new(geo.outputs["Position"], sxyz.inputs[0])
addxy = nt.nodes.new("ShaderNodeMath")
addxy.operation = "ADD"
nt.links.new(sxyz.outputs["X"], addxy.inputs[0])
nt.links.new(sxyz.outputs["Y"], addxy.inputs[1])
facade = nt.nodes.new("ShaderNodeCombineXYZ")
nt.links.new(addxy.outputs[0], facade.inputs["X"])
nt.links.new(sxyz.outputs["Z"], facade.inputs["Y"])
nt.links.new(facade.outputs[0], brick.inputs["Vector"])
noise = nt.nodes.new("ShaderNodeTexNoise")
noise.inputs["Scale"].default_value = 0.35
nt.links.new(facade.outputs[0], noise.inputs["Vector"])
gate = nt.nodes.new("ShaderNodeMath")
gate.operation = "GREATER_THAN"
gate.inputs[1].default_value = 0.52
nt.links.new(noise.outputs["Fac"], gate.inputs[0])
mul = nt.nodes.new("ShaderNodeMix")
mul.data_type = "RGBA"
mul.blend_type = "MULTIPLY"
mul.inputs[0].default_value = 1.0
nt.links.new(brick.outputs["Color"], mul.inputs[6])
nt.links.new(gate.outputs[0], mul.inputs[7])
nt.links.new(mul.outputs[2], bsdf.inputs["Emission Color"])
bsdf.inputs["Emission Strength"].default_value = 3.0

# ------------------------------------------------------------------- materials onto collision objects
NAME_MAT = [("Crown.Platform", "deck"), ("Spiral.Top", "deck"), ("Intake.Deck", "paving"), ("Forecourt", "paving"),
            ("East.Yard", "paving"), ("East.GroundS", "paving"), ("Tower.Skirt", "paving"), ("Switchyard.Ground", "paving"),
            ("ControlStair.Landing", "paving"), ("Bound.", "rock"), ("Tailrace.Rock", "rock"), ("Forecourt.Rock", "rock"), ("East.ControlBase", "rock"),
            ("Switchyard.Cliff", "rock"), ("Jib", "metal"), ("Hall.Gantry", "metal"), ("Catwalk", "metal"),
            ("ValveWalk", "metal"), ("PenstockBridge", "metal"), ("Tower.Core", "metal"),
            ("Switchyard.Pylon", "metal"), ("Intake.TrashRack", "metal"),
            ("WellRamp.Cover.Housing", "cover"), ("WellRamp.Cover", "paving"), ("WellRamp.Hood", "metal")]   # v1.1 pieces
for cname in ("COLLISION", "VARIANT_3v3", "VARIANT_6v6"):
    for obj in bpy.data.collections[cname].all_objects:
        if obj.type != "MESH":
            continue
        key = obj.get("iris_kind", "wall")
        for prefix, m in NAME_MAT:
            if obj.name.startswith(prefix):
                key = m
                break
        if key in ("ceiling",):
            key = "wall"
        obj.data.materials.clear()
        obj.data.materials.append(MAT.get(key, MAT["wall"]))
        if key == "floor" and obj.name.startswith(("Tower.Riser", "Spiral")):
            obj.data.materials[0] = MAT["floor"]


def d_box(name, x0, x1, y0, y1, z0, z1, mat):
    o = G.box(name, x0, x1, y0, y1, z0, z1, DRS, MAT[mat], "dressing")
    return o


def d_cyl(name, cx, cy, r, z0, z1, mat, segments=32):
    return G.cylinder(name, cx, cy, r, z0, z1, DRS, MAT[mat], "dressing", segments=segments)


def d_torus(name, loc, major, minor, mat, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, major_segments=64, minor_segments=10,
                                     location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    for c in o.users_collection:
        c.objects.unlink(o)
    DRS.objects.link(o)
    o.data.materials.append(MAT[mat])
    o["iris_kind"] = "dressing"
    return o


def d_pipe(name, p0, p1, r, mat, segments=24):
    """A cylinder between two points (dressing)."""
    import mathutils
    a, b = mathutils.Vector(p0), mathutils.Vector(p1)
    d = b - a
    bpy.ops.mesh.primitive_cylinder_add(vertices=segments, radius=r, depth=d.length, location=(a + b) / 2)
    o = bpy.context.active_object
    o.name = name
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = mathutils.Vector((0, 0, 1)).rotation_difference(d.normalized())
    for c in o.users_collection:
        c.objects.unlink(o)
    DRS.objects.link(o)
    o.data.materials.append(MAT[mat])
    o["iris_kind"] = "dressing"
    return o


def d_text(name, text, loc, rot, size, mat="sign", extrude=0.02, align="CENTER"):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = text
    cu.size = size
    cu.extrude = extrude
    cu.align_x = align
    cu.align_y = "CENTER"
    o = bpy.data.objects.new(name, cu)
    o.location = loc
    o.rotation_euler = [math.radians(a) for a in rot]
    DRS.objects.link(o)
    o.data.materials.append(MAT[mat])
    o["iris_kind"] = "dressing"
    return o


TX, TY = 46.0, -20.0

# ===================================================================================== TURBINE HALL
for i, gx in enumerate((-13, 0, 13)):
    gy = 1.0
    d_cyl(f"D.Gen{i}.Cap", gx, gy, 3.0, 6.5, 7.3, "metal", 48)
    d_cyl(f"D.Gen{i}.Exciter", gx, gy, 1.6, 7.3, 8.6, "cover", 32)
    for k, z in enumerate((1.2, 3.0, 4.8)):
        d_torus(f"D.Gen{i}.Ring{k}", (gx, gy, z), 3.66, 0.07, "violet_glow")
    d_torus(f"D.Gen{i}.CapRing", (gx, gy, 7.3), 3.02, 0.06, "violet_glow")
    for k in range(12):      # cooling fins
        a = 2 * math.pi * k / 12
        x, y = gx + 3.62 * math.cos(a), gy + 3.62 * math.sin(a)
        d_box(f"D.Gen{i}.Fin{k}", x - 0.06, x + 0.06, y - 0.06, y + 0.06, 0.2, 6.3, "metal")
# penstock pipes entering the hall high on the west wall and dropping into each generator
for i, gx in enumerate((-13, 0, 13)):
    d_pipe(f"D.Penstock{i}.Run", (-27.0, gx * 0.0 + 9 - i * 4.5, 17.5), (gx, 9 - i * 4.5, 17.5), 1.1, "metal")
    d_pipe(f"D.Penstock{i}.Drop", (gx, 9 - i * 4.5, 17.5), (gx, 1.0, 9.0), 0.9, "metal")
# roof trusses and light strips
for k, x in enumerate(range(-24, 27, 6)):
    d_box(f"D.Truss{k}", x - 0.25, x + 0.25, -15, 15, 18.6, 19.6, "metal")
    d_box(f"D.Strip{k}", x - 0.08, x + 0.08, -14.5, 14.5, 18.4, 18.55, "ice_glow")
# gantry trolley and hook
d_box("D.Trolley", 4, 8, 3.2, 6.8, 12.0, 13.4, "cover")
d_pipe("D.HookCable", (6, 5, 12), (6, 5, 9.2), 0.05, "metal", 8)
d_torus("D.Hook", (6, 5, 8.9), 0.35, 0.08, "metal", rot=(math.radians(90), 0, 0))
# hall wall pilasters with cobalt light slots
for k, x in enumerate(range(-24, 27, 8)):
    for side, (y0, y1) in (("N", (14.4, 15.0)), ("S", (-15.0, -14.4))):
        d_box(f"D.Pilaster{side}{k}", x - 0.5, x + 0.5, y0, y1, 0, 19, "wall")
        d_box(f"D.Slot{side}{k}", x - 0.08, x + 0.08, y0 - 0.02, y1 + 0.02, 1.0, 7.0, "cobalt_glow")

# ============================================================================================ INTAKE
d_box("D.Reservoir", -400, -64.5, -300, 300, -0.4, 0.6, "water")
for k in range(26):            # trash rack bars on the screen and along the deck edge
    y = -6.8 + k * 0.54
    d_box(f"D.RackBar{k}", -46.9, -46.3, y - 0.05, y + 0.05, 8.5, 10.5, "metal")
for k in range(60):
    y = -29.5 + k * 0.72
    d_box(f"D.EdgeBar{k}", -64.45, -64.05, y - 0.04, y + 0.04, 5.4, 7.6, "metal")
d_box("D.RackBeam", -64.6, -63.9, -30, 14, 7.6, 8.0, "metal")
d_box("D.DamCrest", -420, -380, -300, 300, -2, 26, "rock")       # the dam far across the reservoir
d_box("D.DamLights", -380.5, -380, -300, 300, 22, 22.4, "ice_glow")

# ============================================================================================ TOWER
for k, z in enumerate((2, 6, 10, 14)):
    d_torus(f"D.TowerBand{k}", (TX, TY, z), 11.55, 0.09, "ice_glow")
d_torus("D.CrownLip", (TX, TY, 15.95), 11.5, 0.12, "violet_glow")
d_cyl("D.CoreCap", TX, TY, 3.6, 19.5, 20.2, "metal", 48)
d_torus("D.CoreRing", (TX, TY, 20.2), 3.6, 0.1, "violet_glow")
d_cyl("D.CoreBeacon", TX, TY, 0.35, 20.2, 26.0, "metal", 12)
d_cyl("D.CoreBeaconLight", TX, TY, 0.5, 26.0, 26.6, "violet_glow", 12)
# plant markings: a ring and the site letter laid in the floor
d_torus("D.PlantA.Ring", (41.5, -26.6, 16.03), 3.2, 0.05, "plant_mark")
d_text("D.PlantA.Letter", "A", (41.5, -26.6, 16.04), (0, 0, 30), 2.6, "plant_mark", extrude=0.0)
d_torus("D.PlantB.Ring", (43.5, -21.0, -7.97), 4.0, 0.05, "plant_mark")
d_text("D.PlantB.Letter", "B", (43.5, -15.8, -7.96), (0, 0, 0), 2.4, "plant_mark", extrude=0.0)
# turbine runner blades in the Well
for k in range(14):
    a = 2 * math.pi * k / 14
    x, y = 43.5 + 2.2 * math.cos(a), -21 + 2.2 * math.sin(a)
    d_box(f"D.Runner.Blade{k}", x - 0.9, x + 0.9, y - 0.08, y + 0.08, -5.6, -5.3, "metal").rotation_euler[2] = a + 0.6
d_torus("D.Runner.Glow", (43.5, -21, -5.55), 2.85, 0.06, "violet_glow")
d_box("D.Well.Wet", 34.2, 53.3, -33.8, -9.7, -7.995, -7.99, "water")
for k, (x, y) in enumerate([(35.5, -11.5), (51.5, -11.5), (35.5, -32.5), (51.5, -32.5)]):
    d_cyl(f"D.Well.Lamp{k}", x, y, 0.25, -3.0, -2.3, "ice_glow", 12)
# the Plunge: falling water and the pool
for k in range(14):        # the Plunge: thin falling streaks, not a solid column
    fx, fy = 54.0 + (k * 0.37) % 2.8, -21.8 + (k * 0.61) % 3.6
    d_cyl(f"D.Plunge.Streak{k}", fx, fy, 0.035 + 0.02 * (k % 3), -7.6, 15.4, "falls", 8)
d_box("D.Plunge.Pool", 53.6, 57.1, -22.4, -17.6, -7.99, -7.6, "water")
# v1.1: the catch pool. Every fast way down ends in the Valve Pit, so the whole pit floor carries water
d_box("D.ValvePit.Pool", 53.05, 61.95, -23.95, -10.05, -7.995, -7.985, "water")
d_box("D.ValvePit.PoolEdge", 57.55, 57.65, -23.9, -10.1, -7.985, -7.96, "ice_glow")
# v1.1: the Ramp Cover's open west lip and the hood edge, marked in traversal ice
d_box("D.Cover.Lip", 36.95, 37.05, -9.4, -4.6, 0.0, 0.04, "ice_glow")
d_box("D.Hood.Edge", 33.5, 37.0, -9.52, -9.46, 1.08, 1.12, "ice_glow")
d_box("D.Housing.Band", 43.95, 46.05, -9.5, -5.75, 2.2, 2.28, "violet_glow")

# ========================================================================================== TAILRACE
for k, y in enumerate((-28.2, -23.8)):
    d_pipe(f"D.Tailrace.Conduit{k}", (-36, y, -3.4), (22, y, -3.4), 0.22, "metal", 12)
    d_box(f"D.Tailrace.Strip{k}", -36, 22, y - 0.05, y + 0.05, -2.75, -2.65, "cobalt_glow")
for k in range(9):
    x = -30 + k * 6.5
    d_box(f"D.Tailrace.Rib{k}", x - 0.2, x + 0.2, -28.5, -23.5, -2.9, -2.6, "metal")
    d_box(f"D.Tailrace.Puddle{k}", x - 1.2, x + 1.0, -27.0 + (k % 3) * 0.8, -25.6 + (k % 3) * 0.8, -5.995, -5.99, "water")

# ============================================================================================ CONTROL
d_box("D.Control.Glass", 60.55, 60.6, 1.0, 9.5, 9.2, 13.2, "glass")
for k in range(5):
    d_box(f"D.Control.Panel{k}", 76.8, 77.4, -8 + k * 3.6, -5.5 + k * 3.6, 8.8, 11.5, "glass")
d_box("D.Control.Sign", 59.9, 60.0, 2.0, 8.0, 12.2, 13.0, "ice_glow")

# ======================================================================================= CITY ABOVE
for k in range(70):
    # towers on the cliff top to the north and east; heights and widths from the fixed seed
    side = RNG.choice(["N", "E", "NE"])
    w, d, h = RNG.uniform(10, 26), RNG.uniform(10, 24), RNG.uniform(40, 150)
    if side == "N":
        x, y = RNG.uniform(-200, 220), RNG.uniform(70, 260)
    elif side == "E":
        x, y = RNG.uniform(120, 320), RNG.uniform(-200, 120)
    else:
        x, y = RNG.uniform(110, 300), RNG.uniform(60, 280)
    z0 = 18
    o = G.box(f"D.City.{k}", x - w / 2, x + w / 2, y - d / 2, y + d / 2, z0, z0 + h, DRS, MAT["window"], "dressing")
    if RNG.random() < 0.35:
        d_box(f"D.City.{k}.Crown", x - w / 2, x + w / 2, y - d / 2, y + d / 2, z0 + h, z0 + h + 0.6, "violet_glow")
d_box("D.CliffTopN", -400, 400, 18, 400, -2, 18, "rock")
d_box("D.CliffTopE", 82, 400, -400, 18, -2, 18, "rock")
d_box("D.CliffTopS", -400, 400, -400, -44, -10, 14, "rock")

# =========================================================================================== SIGNAGE
SIGNS = [
    ("INTAKE", (-64.6, 0, 9.2), (90, 0, -90), 1.6), ("TURBINE HALL", (-26.95, 0, 6.2), (90, 0, -90), 1.2),
    ("A · CROWN  ↑", (36.3, -13.0, 9.6), (90, 0, 180), 0.9), ("B · WELL  ↓", (27.05, -7.2, 2.4), (90, 0, 90), 0.8),
    ("CONTROL", (60.6, 5.0, 12.6), (90, 0, -90), 0.9), ("RISER", (56.5, -13.6, 11.2), (90, 0, 30), 0.7),
    ("PLUNGE", (55.4, -17.45, 10.9), (90, 0, 0), 0.6), ("TAILRACE", (-36.0, -23.6, -2.2), (90, 0, 0), 0.9),
    ("B · WELL", (34.05, -31.5, -3.4), (90, 0, 90), 0.8), ("GALLERY", (-26.9, 13, 10.4), (90, 0, 90), 0.6),
]
for k, (txt, loc, rot, size) in enumerate(SIGNS):
    d_text(f"D.Sign.{k}", txt, loc, rot, size)

# ====================================================================================== WORLD / SKY
world = bpy.data.worlds.new("PenstockNight")
scene.world = world
world.use_nodes = True
wn = world.node_tree
wn.nodes.clear()
wout = wn.nodes.new("ShaderNodeOutputWorld")
bg = wn.nodes.new("ShaderNodeBackground")
grad = wn.nodes.new("ShaderNodeTexGradient")
grad.gradient_type = "LINEAR"
tc = wn.nodes.new("ShaderNodeTexCoord")
sep = wn.nodes.new("ShaderNodeSeparateXYZ")
wn.links.new(tc.outputs["Generated"], sep.inputs[0])
ramp = wn.nodes.new("ShaderNodeValToRGB")
ramp.color_ramp.elements[0].position = 0.48
ramp.color_ramp.elements[0].color = (0.045, 0.03, 0.11, 1)     # violet glow at the horizon (the city)
ramp.color_ramp.elements[1].position = 0.75
ramp.color_ramp.elements[1].color = (0.002, 0.003, 0.008, 1)
wn.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
stars = wn.nodes.new("ShaderNodeTexNoise")
stars.inputs["Scale"].default_value = 900.0
stars.inputs["Detail"].default_value = 0.0
thr = wn.nodes.new("ShaderNodeMath")
thr.operation = "GREATER_THAN"
thr.inputs[1].default_value = 0.78
wn.links.new(stars.outputs["Fac"], thr.inputs[0])
starc = wn.nodes.new("ShaderNodeMix")
starc.data_type = "RGBA"
starc.blend_type = "ADD"
wn.links.new(thr.outputs[0], starc.inputs[0])
wn.links.new(ramp.outputs["Color"], starc.inputs[6])
starc.inputs[7].default_value = (0.5, 0.6, 0.8, 1)
wn.links.new(starc.outputs[2], bg.inputs["Color"])
bg.inputs["Strength"].default_value = 1.0
wn.links.new(bg.outputs[0], wout.inputs[0])

# remove greybox sun; add a cool moon and accent lights
for o in list(PRS.objects):
    if o.type == "LIGHT":
        bpy.data.objects.remove(o)


def light(name, kind, loc, energy, color, rot=(0, 0, 0), size=None, spot=None):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy
    ld.color = color
    if size is not None and kind == "AREA":
        ld.size = size
    if size is not None and kind in ("POINT", "SPOT"):
        ld.shadow_soft_size = size
    if spot is not None:
        ld.spot_size = math.radians(spot)
        ld.spot_blend = 0.6
    o = bpy.data.objects.new(name, ld)
    o.visible_camera = False       # light the scene; never appear in it
    o.location = loc
    o.rotation_euler = [math.radians(a) for a in rot]
    PRS.objects.link(o)
    return o


light("Moon", "SUN", (0, 0, 100), 0.9, (0.6, 0.7, 1.0), rot=(55, 0, 210))
light("CityGlowN", "AREA", (40, 60, 60), 30000, (0.55, 0.4, 1.0), size=120, rot=(70, 0, 180))
for k, x in enumerate((-18, -6, 6, 18)):
    light(f"Hall.Area{k}", "AREA", (x, 0, 18), 2200, (0.55, 0.62, 1.0), size=8)
for k, gx in enumerate((-13, 0, 13)):
    light(f"Gen.Glow{k}", "POINT", (gx, 1.0, 3.5), 900, (0.55, 0.35, 1.0), size=2.5)
light("Well.Key", "AREA", (43.5, -21, -2.4), 1400, (0.55, 0.45, 1.0), size=10)
light("Well.Fill", "POINT", (37, -30, -4), 300, (0.4, 0.6, 1.0), size=1.5)
light("Crown.Key", "AREA", (46, -20, 34), 900, (0.6, 0.7, 1.0), size=14)
light("Crown.Beacon", "POINT", (46, -20, 26.3), 2000, (0.55, 0.35, 1.0), size=0.6)
light("Plunge.Glow", "POINT", (55.3, -20, -5.5), 250, (0.45, 0.7, 1.0), size=1.0)
light("ValvePit.Fill", "POINT", (58.5, -15.5, -4.2), 160, (0.55, 0.75, 1.0), size=1.5)   # v1.1: the catch pool reads
light("Intake.Key", "AREA", (-55, 0, 16), 1400, (0.5, 0.65, 1.0), size=16)
light("Tailrace.Glow", "AREA", (-8, -26, -2.9), 900, (0.35, 0.5, 1.0), size=6, rot=(180, 0, 0))
light("Yard.Key", "AREA", (44, 6, 14), 1800, (0.5, 0.55, 1.0), size=12)
light("Control.Key", "AREA", (69, 0, 13.6), 900, (0.65, 0.75, 1.0), size=8, rot=(180, 0, 0))
light("Pit.Key", "AREA", (57, -16, -1), 500, (0.45, 0.6, 1.0), size=4, rot=(180, 0, 0))

# ---------------------------------------------------------------- atmosphere, bevels, glow (render only)
def haze(name, x0, x1, y0, y1, z0, z1, density, color):
    o = G.box(name, x0, x1, y0, y1, z0, z1, DRS, None, "dressing")
    m = bpy.data.materials.new(name + ".Mat")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    outn = nt.nodes.new("ShaderNodeOutputMaterial")
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Density"].default_value = density
    vol.inputs["Color"].default_value = (*color, 1)
    vol.inputs["Anisotropy"].default_value = 0.35
    nt.links.new(vol.outputs[0], outn.inputs["Volume"])
    o.data.materials.append(m)
    return o


haze("D.Haze.Hall", -26, 26, -15, 15, 0.05, 19.5, 0.010, (0.7, 0.72, 1.0))
haze("D.Haze.Well", 34.1, 53.3, -33.9, -9.6, -7.95, -2.05, 0.02, (0.75, 0.7, 1.0))
haze("D.Haze.Tailrace", -36, 22, -28.4, -23.6, -5.95, -2.65, 0.02, (0.6, 0.7, 1.0))
haze("D.Haze.Outside", -66, 82, -44, 18, -8, 40, 0.0025, (0.65, 0.65, 1.0))
for cname in ("COLLISION", "VARIANT_3v3", "VARIANT_6v6"):
    for obj in bpy.data.collections[cname].all_objects:
        if obj.type == "MESH" and len(obj.data.polygons) < 400:
            mod = obj.modifiers.new("RenderBevel", "BEVEL")
            mod.width = 0.035
            mod.segments = 2
            mod.limit_method = "ANGLE"
            mod.show_viewport = False
scene.use_nodes = True
ctree = scene.node_tree
for n in list(ctree.nodes):
    ctree.nodes.remove(n)
rl = ctree.nodes.new("CompositorNodeRLayers")
glare = ctree.nodes.new("CompositorNodeGlare")
glare.glare_type = "FOG_GLOW"
glare.quality = "HIGH"
glare.threshold = 0.9
glare.size = 8
comp = ctree.nodes.new("CompositorNodeComposite")
ctree.links.new(rl.outputs["Image"], glare.inputs["Image"])
ctree.links.new(glare.outputs["Image"], comp.inputs["Image"])

scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene["iris_dressed"] = True
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(OUT))
print("PENSTOCK_DRESSED", OUT, "dressing objects", len(DRS.objects))
