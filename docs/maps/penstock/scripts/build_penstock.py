"""Build PENSTOCK (Iris Online, Search & Destroy) in Blender 4.5 LTS.

    blender -b --python build_penstock.py -- --out penstock.blend [--variant 3v3|6v6] [--greybox]

Z4 experimental work. The layout is data in this file; geometry helpers live in penstock_geo.py.
Collections:
  COLLISION       what Iris collides with; the only geometry the G5 checks use
  VARIANT_3v3     collision present only in the 3v3 layout (closures)
  VARIANT_6v6     collision present only in the 6v6 layout (Switchyard)
  DRESSING        visual only (never support, never cover)
  GAMEPLAY        spawns, plant volumes, callout regions, check anchors
  PRESENTATION    lights and cameras
"""
import math
import os
import sys

import bpy
import bmesh

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import penstock_geo as G  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[ARGS.index("--out") + 1] if "--out" in ARGS else "penstock.blend"
VARIANT = ARGS[ARGS.index("--variant") + 1] if "--variant" in ARGS else "3v3"
CONTROL = ARGS[ARGS.index("--control") + 1] if "--control" in ARGS else None   # invalid-control builds only

# ----------------------------------------------------------------------------------------------- scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene["iris_map"] = "PENSTOCK"
scene["iris_variant"] = VARIANT
scene["iris_version"] = "1.2"

COL = G.collection("COLLISION")
V3 = G.collection("VARIANT_3v3")
V6 = G.collection("VARIANT_6v6")
DRS = G.collection("DRESSING")
GP = G.collection("GAMEPLAY")
PRS = G.collection("PRESENTATION")

# Greybox materials (the art pass replaces these by name in dress_penstock.py)
M = {
    "floor": G.material("grey_floor", (0.32, 0.33, 0.36)),
    "wall": G.material("grey_wall", (0.22, 0.23, 0.26)),
    "rock": G.material("grey_rock", (0.15, 0.15, 0.17)),
    "rail": G.material("grey_rail", (0.55, 0.75, 0.95)),
    "cover": G.material("grey_cover", (0.42, 0.36, 0.55)),
    "metal": G.material("grey_metal", (0.30, 0.34, 0.42)),
    "glass": G.material("grey_glass", (0.20, 0.30, 0.45)),
}

RAIL_LOW, PARAPET = 1.0, 1.4      # 1.0 m rails can be jumped (apex 1.21 m); 1.4 m parapets cannot


def rail_x(name, x0, x1, y0, y1, z, h=RAIL_LOW, col=COL):
    return G.box(name, x0, x1, y0, y1, z, z + h, col, M["rail"], "rail")


def ramp_rail(name, x0, x1, y0, y1, axis, z_from, z_to, h=RAIL_LOW, col=COL):
    """A rail or wall strip that follows a ramp's slope (its top is h above the ramp surface)."""
    bm = bmesh.new()
    pts = []
    for x in (x0, x1):
        for y in (y0, y1):
            t = (x - x0) / (x1 - x0) if axis == "x" else (y - y0) / (y1 - y0)
            zt = z_from + (z_to - z_from) * t
            pts += [(x, y, zt - 0.6), (x, y, zt + h)]
    G._hull(bm, pts)
    return G._object(name, bm, col, M["rail"], "rail")


def beam(name, p0, p1, width, col, mat, thickness=0.6, kind="floor"):
    """Oriented slab whose top centre line runs from p0 to p1 (x, y, z)."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    length = math.hypot(dx, dy)
    nx, ny = -dy / length * width / 2, dx / length * width / 2
    pts = []
    for (px, py, pz) in (p0, p1):
        for s in (-1, 1):
            pts += [(px + s * nx, py + s * ny, pz), (px + s * nx, py + s * ny, pz - thickness)]
    bm = bmesh.new()
    G._hull(bm, pts)
    obj = G._object(name, bm, col, mat, kind)
    obj["iris_slope_deg"] = math.degrees(math.atan2(abs(p1[2] - p0[2]), length))
    return obj


# =============================================================================== INTAKE (attack spawn)
G.floor("Intake.Deck", -64, -40, -14, 14, 4, COL, M["floor"], thickness=6)
G.floor("Intake.DeckSW", -64, -56, -30, -14, 4, COL, M["floor"], thickness=6)
G.floor("Intake.DeckS", -52, -40, -23.5, -14, 4, COL, M["floor"], thickness=12)
G.box("Intake.ParapetW", -64.5, -64, -30, 14, 4, 4 + PARAPET, COL, M["rail"], "rail")
G.box("Bound.CliffN.W1", -64.5, -60, 14, 16, -2, 16, COL, M["rock"])
G.box("Bound.CliffN.W2", -52, -26, 14, 16, -2, 16, COL, M["rock"])
G.box("Bound.CliffN.Plug", -60, -52, 14, 16, -2, 16, V3, M["rock"])          # 6v6 opens this
G.box("Bound.CutS", -64.5, -36, -31, -28.5, -8, 8, COL, M["rock"])
# Deck edge facing the Forecourt (x = -40): parapet with openings for the two ramps
G.wall("Intake.ParapetE", "y", -40.4, -40, -14, 14, 4, 4 + PARAPET, COL, M["rail"],
       holes=[(-3, 3, 4, 9), (11, 14, 4, 9)], kind="rail")
# Trench edges for the Tailrace cut (jumpable rails: dropping in is a choice)
rail_x("Intake.RailCutW", -56.3, -56, -24, -14, 4)
rail_x("Intake.RailCutE", -52, -51.7, -23.5, -14, 4)
rail_x("Intake.RailCutN", -52, -36, -23.5, -23.2, 4)

# Trash-rack screen: shields the spawn and breaks the long sightline through the hall's west door
G.box("Intake.TrashRack", -47.0, -46.2, -7.0, 7.0, 4, 8.5, COL, M["metal"], "wall")
# Ramps out of the Intake
G.ramp("Intake.RampHall", -40, -30, -3, 3, "x", 4, 0, COL, M["floor"], base=0)
ramp_rail("Intake.RampHall.RailS", -40, -30, -3.3, -3, "x", 4, 0)
ramp_rail("Intake.RampHall.RailN", -40, -30, 3, 3.3, "x", 4, 0)
G.ramp("Intake.RampGallery", -44, -34, 11, 14, "x", 4, 8, COL, M["floor"], base=0)
G.floor("Intake.GalleryLanding", -34, -26, 11, 14, 8, COL, M["floor"])
ramp_rail("Intake.RampGallery.RailS", -44, -34, 10.7, 11, "x", 4, 8)
rail_x("Intake.GalleryLanding.RailS", -34, -26, 10.7, 11, 8)

# ================================================================================= FORECOURT (z = 0)
G.floor("Forecourt", -40, -26, -14, 14, 0, COL, M["floor"])
G.box("Forecourt.RockS", -40, -26, -23.5, -14, -8, 12, COL, M["rock"])

# ============================================================================== TAILRACE (low conduit)
G.ramp("Tailrace.A", -56, -52, -24, -14, "y", 0, 4, COL, M["floor"], base=0)            # deck -> cut floor
G.floor("Tailrace.Corner", -56, -52, -28.5, -24, 0, COL, M["floor"])
G.ramp("Tailrace.B", -52, -36, -28.5, -23.5, "x", 0, -6, COL, M["floor"], base=-6.6)        # cut -> conduit
G.floor("Tailrace.Conduit", -36, 22, -28.5, -23.5, -6, COL, M["floor"])
G.floor("Tailrace.Sump", 22, 27.5, -34, -23.5, -6, COL, M["floor"])                 # the dogleg
G.ramp("Tailrace.D", 27.5, 34, -34, -29, "x", -6, -8, COL, M["floor"], base=-8.6)     # sump -> Well
G.box("Tailrace.RockS", -40, 22, -40, -28.5, -10, 12, COL, M["rock"])
G.box("Tailrace.RockN", -36, 26, -23.5, -16, -6.6, 12, COL, M["rock"])
G.box("Tailrace.RockRoof", -36, 26, -28.5, -23.5, -2.6, 12, COL, M["rock"])
G.box("Tailrace.RoofE", 22, 34, -34, -23.5, -2.6, -0.6, COL, M["wall"])
G.box("Tailrace.WallSE", 22, 34, -34.5, -34, -8.6, -0.6, COL, M["wall"])
G.box("Tailrace.WallNE", 22, 34, -23.5, -23, -8.6, -0.6, COL, M["wall"])
G.box("Tailrace.SumpBaffle", 27.5, 34, -29, -23.5, -8.6, -0.6, COL, M["wall"])

# ================================================================================ TURBINE HALL (z = 0)
G.floor("Hall.Floor", -27, 27, -16, 16, 0, COL, M["floor"])
G.wall("Hall.WallW", "y", -27, -26, -16, 16, 0, 20, COL, M["wall"],
       holes=[(-3, 3, 0, 4), (-14, -10, 0, 4), (11, 15, 8, 11)])
G.wall("Hall.WallE", "y", 26, 27, -16, 16, 0, 20, COL, M["wall"],
       holes=[(-9, -5, 0, 4), (6, 12, 0, 4), (11, 15, 8, 11), (-15, -11, 8, 11), (0, 4.5, 12, 15.5)])
G.wall("Hall.WallN", "x", 15, 16, -27, 27, 0, 20, COL, M["wall"], holes=[(-4, 4, 0, 4)])
G.box("Hall.DoorN.Plug", -4, 4, 15, 16, 0, 4, V3, M["wall"])                  # 6v6 opens this
G.box("Hall.WallS", -27, 27, -16, -15, 0, 20, COL, M["wall"])
G.box("Hall.Roof", -27, 27, -16, 16, 20, 20.6, COL, M["wall"], "ceiling")
# Galleries (+8) along the long walls; 1.0 m rails toward the floor (drop-ins are legitimate)
G.floor("Hall.GalleryN", -27, 27, 11, 15, 8, COL, M["floor"])
G.floor("Hall.GalleryS", -27, 27, -15, -11, 8, COL, M["floor"])
rail_x("Hall.GalleryN.RailW", -26, -7, 10.7, 11, 8)
rail_x("Hall.GalleryN.RailE", -3, 0.3, 10.7, 11, 8)   # gap -7..-3: Gantry ramp foot
G.floor("Hall.GalleryN.Wide", 0, 27, 10, 11, 8, COL, M["floor"])   # east half widened to 5 m
rail_x("Hall.GalleryN.RailStep", 0, 0.3, 10, 10.7, 8)
rail_x("Hall.GalleryN.RailE2", 0, 26, 9.7, 10, 8)
rail_x("Hall.GalleryS.Rail", -2, 26, -11, -10.7, 8)                  # gap at x<-2: South ramp arrives
rail_x("Hall.GalleryS.RailW", -26, -22, -11, -10.7, 8)
# Ramp from the hall floor up to the south gallery (attack side)
G.ramp("Hall.RampS", -22, -2, -11, -7, "x", 0, 8, COL, M["floor"], base=0)
ramp_rail("Hall.RampS.RailN", -22, -2, -7, -6.7, "x", 0, 8)
# Generators: three cylinders, the hall's landmark and its juke pillars
G.cylinder("Hall.SpillValve", 21.0, -6.0, 2.2, 0, 5.0, COL, M["cover"], segments=28)   # breaks the door-to-door line
for i, gx in enumerate((-13, 0, 13)):
    G.cylinder(f"Hall.Generator{i + 1}", gx, 1.0, 3.6, 0, 6.5, COL, M["cover"], segments=40)
# Gantry (+12) with its access ramp from the north gallery
G.ramp("Hall.GantryRamp", -18, -4, 6.5, 11, "x", 12, 8, COL, M["metal"])
ramp_rail("Hall.GantryRamp.Parapet", -15.5, -4, 6.5, 6.8, "x", 12 - 4 * 2.5 / 14, 8, h=PARAPET)
G.floor("Hall.Gantry", -18, 24, 3.5, 6.5, 12, COL, M["metal"], thickness=0.8)
# Valve housings on Gallery N: a chicane that breaks the 100 m line Intake -> Gallery N -> Catwalk
G.box("Hall.GalleryN.HousingA", 12.0, 15.0, 12.4, 15.0, 8, 12.0, COL, M["cover"], "cover")
G.box("Hall.GalleryN.HousingB", 18.0, 21.0, 10.0, 12.6, 8, 12.0, COL, M["cover"], "cover")

# ========================================================================================== EAST GROUND
# Yard (z 0) between the hall and Control; ground south of the Well trench with the tower cut out
G.floor("East.Yard", 27, 60, -4.5, 16, 0, COL, M["floor"])
G.box("Yard.Transformer", 29.5, 33.0, 5.0, 13.0, 0, 4.5, COL, M["cover"], "cover")
TOWER = (46.0, -20.0)
R_TOWER = 11.5


def in_tower(x, y):
    return math.hypot(x - TOWER[0], y - TOWER[1]) < R_TOWER


def grid_slab(name, x0, x1, y0, y1, z, holes, cell=1.0, thickness=0.6, col=COL, mat=None):
    bm = bmesh.new()
    nx, ny = int(round((x1 - x0) / cell)), int(round((y1 - y0) / cell))
    for i in range(nx):
        for j in range(ny):
            cx0, cy0 = x0 + i * cell, y0 + j * cell
            if any(h(cx0 + cell / 2, cy0 + cell / 2) for h in holes):
                continue
            vs = [bm.verts.new((cx0 + a * cell, cy0 + b * cell, z - c * thickness))
                  for a in (0, 1) for b in (0, 1) for c in (0, 1)]
            bmesh.ops.convex_hull(bm, input=vs)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return G._object(name, bm, col, mat or M["floor"], "floor")


def in_rect(x0, x1, y0, y1):
    return lambda x, y: x0 <= x <= x1 and y0 <= y <= y1


grid_slab("East.GroundS", 26, 80, -42, -10, 0,
          holes=[in_tower, in_rect(58, 62, -34, -14)])
G.box("East.ControlBase", 60, 80, -10, 16, -0.6, 7.4, COL, M["rock"])
G.annulus("Tower.Skirt", TOWER[0], TOWER[1], 11.0, 13.2, 0, 360, 0, 0, COL, M["floor"])   # closes the stepped gaps
G.box("Bound.CliffE", 80, 82, -42, 16, -2, 18, COL, M["rock"])
G.box("Bound.CliffS", 26, 82, -44, -42, -10, 14, COL, M["rock"])
G.box("Bound.CliffN.E1", 27, 70, 16, 18, -2, 18, COL, M["rock"])
G.box("Bound.CliffN.E2", 74, 80, 16, 18, -2, 18, COL, M["rock"])
G.box("Bound.CliffN.EPlug", 70, 74, 16, 18, -2, 18, V3, M["rock"])          # 6v6 opens this
G.box("Bound.CliffSW", 22, 34, -42, -34.5, -10, 0, COL, M["rock"])  # under the south ground near the Tailrace

# ========================================================================= WELL RAMP (attack main to B)
G.floor("WellRamp.Landing", 26.5, 28, -9.5, -5, 0, COL, M["floor"])
G.ramp("WellRamp.Ramp", 28, 48, -9.5, -5, "x", 0, -8, COL, M["floor"], base=-8.6)
G.floor("WellRamp.Pocket", 48, 56, -9.5, -4.5, -8, COL, M["floor"])
G.wall("WellRamp.WallS", "x", -10, -9.5, 27, 62, -8, RAIL_LOW, COL, M["wall"],
       holes=[(49, 52.5, -8, -4.5)])
G.box("WellRamp.WallN", 26.5, 37, -5, -4.5, -8, RAIL_LOW, COL, M["wall"])
G.box("WellRamp.WallN.Covered", 37, 56.5, -5, -4.5, -8, -0.5, COL, M["wall"])   # v1.1: under the Cover the deck meets the Yard flush
G.box("WellRamp.WallE", 56, 56.5, -9.5, -4.5, -8, RAIL_LOW, COL, M["wall"])
# v1.1: the Ramp Cover. A deck at yard level over the lower Well Ramp and the Pocket: drops from the Crown's north edge or
# the Jib land here, not at the Well's door, and the lower ramp becomes a covered approach (headroom >= 2.9 m).
G.box("WellRamp.Cover", 37, 56.5, -9.5, -4.5, -0.5, 0, COL, M["floor"], "floor")
G.box("WellRamp.Hood", 33.5, 37, -9.5, -4.5, 1.1, 1.6, COL, M["metal"], "wall")   # v1.1: louvred hood; the Jib's shadow over the trench is closed
G.box("WellRamp.Cover.Housing", 44, 46, -9.5, -5.8, 0, 2.6, COL, M["wall"], "wall")   # a valve house: breaks the hall-to-deck line

# ============================================================================= WELL (site B, z = -8)
G.floor("Well.Floor", 34, 53.5, -34, -9.5, -8, COL, M["floor"])
G.box("Well.Ceiling", 34, 53, -34, -10, -2, -1.4, COL, M["wall"], "ceiling")
G.wall("Well.WallW", "y", 33.5, 34, -34.5, -9.5, -8, -2, COL, M["wall"], holes=[(-33.5, -29.5, -8, -4.6)])
G.wall("Well.WallE", "y", 53, 53.5, -34.5, -9.5, -8, -1.4, COL, M["wall"], holes=[(-21, -17.8, -8, -4.5)])
G.box("Well.WallS", 33.5, 53.5, -34.5, -34, -8, -1.4, COL, M["wall"])
G.cylinder("Well.Runner", 43.5, -21, 2.8, -8, -5.6, COL, M["cover"], segments=40)
G.cylinder("Well.Shaft", 43.5, -21, 0.9, -5.6, -2, COL, M["metal"], segments=24)
G.box("Well.CoverNW", 37, 39.5, -15, -13, -8, -6.7, COL, M["cover"], "cover")
G.box("Well.CoverSE", 48, 50.5, -29, -27, -8, -6.7, COL, M["cover"], "cover")
G.box("Well.CoverSW", 37, 38.5, -29.5, -26.5, -8, -5.8, COL, M["cover"], "cover")

# ======================================================================= VALVE PIT (Plunge landing)
G.floor("ValvePit.Floor", 53, 58, -24, -10, -8, COL, M["floor"])
G.floor("ValvePit.FloorNE", 58, 62, -14, -10, -8, COL, M["floor"])
G.box("ValvePit.WallS", 53.5, 58, -24.5, -24, -8, 0, COL, M["wall"])
G.box("ValvePit.WallE", 62, 62.5, -34, -10, -8, RAIL_LOW, COL, M["wall"])
G.box("ValvePit.WallTrenchW", 57.5, 58, -34, -24, -8, RAIL_LOW, COL, M["wall"])
# Control stair: flight 1 (+8 -> 0) and flight 2 (0 -> -8, in an open trench)
G.ramp("ControlStair.Flight1", 62.5, 66.5, -34, -10, "y", 0, 8, COL, M["floor"], base=0)
ramp_rail("ControlStair.Flight1.RailE", 66.5, 66.8, -34, -10, "y", 0, 8)
G.floor("ControlStair.Landing", 58, 66.5, -38, -34, 0, COL, M["floor"])
G.ramp("ControlStair.Flight2", 58, 62, -34, -14, "y", 0, -8, COL, M["floor"], base=-8.6)

# =========================================================================== CONTROL (defense spawn)
G.floor("Control.Floor", 60, 78, -10, 15, 8, COL, M["floor"])
G.wall("Control.WallW", "y", 60, 60.5, -10, 10, 8, 14, COL, M["wall"],
       holes=[(-4, 0, 8, 11.5), (-10, -7, 8, 11.5)])
G.wall("Control.WallS", "x", -10.5, -10, 60, 78, 8, 14, COL, M["wall"], holes=[(62.5, 66.5, 8, 11.5)])
G.box("Control.WallE", 77.5, 78, -10, 10, 8, 14, COL, M["wall"])
G.wall("Control.WallN", "x", 10, 10.5, 60, 78, 8, 14, COL, M["wall"], holes=[(62, 70, 8, 11.5)])
G.box("Control.Roof", 60, 78, -10.5, 10.5, 14, 14.6, COL, M["wall"], "ceiling")
G.box("Control.Desk1", 68, 70, -4, 4, 8, 9.1, COL, M["cover"], "cover")
G.box("Control.Baffle", 62.0, 63.0, -6.5, 2.0, 8, 11.5, COL, M["wall"], "wall")
G.box("Control.RailTerraceN1", 60, 70, 15, 15.3, 8, 8 + PARAPET, COL, M["rail"], "rail")
G.box("Control.RailTerraceN2", 74, 78, 15, 15.3, 8, 8 + PARAPET, COL, M["rail"], "rail")
G.box("Control.RailTerraceNPlug", 70, 74, 15, 15.3, 8, 8 + PARAPET, V3, M["rail"], "rail")
G.box("Control.RailTerraceE", 77.7, 78, 10.5, 15, 8, 8 + PARAPET, COL, M["rail"], "rail")
# Catwalk (+8) from Control's north terrace to the hall's north gallery
G.floor("Catwalk", 27, 60, 11, 15, 8, COL, M["metal"])
rail_x("Catwalk.RailS", 27, 60, 10.7, 11, 8)
rail_x("Catwalk.RailN", 27, 60, 15, 15.3, 8)
# Yard ramp (Yard 0 -> Control +8)
G.ramp("Yard.Ramp", 40, 60, -4, 0, "x", 0, 8, COL, M["floor"], base=0)
ramp_rail("Yard.Ramp.RailN", 40, 60, 0, 0.3, "x", 0, 8)
# Valve Walk (+8): Control -> tower (Riser landing)
G.floor("ValveWalk", 55.0, 60.5, -11.0, -7.0, 8, COL, M["metal"])
G.floor("ValveWalk.Drop", 54.5, 59.0, -16.6, -11.0, 8, COL, M["metal"])
# v1.1: parapets (1.4 m, not hoppable) so the +8 walk cannot shortcut into the attackers' Pocket; the Plunge is the way down
G.box("ValveWalk.RailN", 55.0, 60, -7.0, -6.7, 8, 8 + PARAPET, COL, M["rail"], "rail")
rail_x("ValveWalk.RailE", 59.0, 59.3, -16.6, -11.0, 8)
G.box("ValveWalk.RailW", 54.2, 54.5, -14.0, -7.0, 8, 8 + PARAPET, COL, M["rail"], "rail")

# =================================================================== SURGE TOWER (Crown, Riser, Plunge)
TX, TY = TOWER
SP_END = 330.0   # 170 degrees of climb: the screened route is a commitment, landing beside the Plunge mouth
G.ring_wall("Tower.Wall", TX, TY, 11.0, R_TOWER, -2, 15.4, COL, M["wall"],   # the platform slab caps it
            openings=[(14, 32, 8, 11.5)])
G.cylinder("Tower.Core", TX, TY, 3.4, 8, 19.5, COL, M["metal"], segments=40)
# Riser: helix r 3.5..7.2 from 60 deg (z 8) CCW 330 deg to 30 deg (z 16), walled at r 7.2..7.6
RISER_A0, RISER_SPAN = 60.0, 390.0
G.polar_platform("Tower.Plinth", TX, TY, 11.0, 8, COL, M["floor"], holes=[lambda x, y: 53.5 <= x <= 57.2 and -22.5 <= y <= -17.5], thickness=9.4)
for k in range(65):
    a0 = RISER_A0 + RISER_SPAN * k / 65
    a1 = RISER_A0 + RISER_SPAN * (k + 1) / 65
    z0_, z1_ = 8 + 8 * k / 65, 8 + 8 * (k + 1) / 65
    solid = a1 <= RISER_A0 + 360 - 2
    G.annulus(f"Tower.Riser.{k}", TX, TY, 3.4, 7.6, a0, a1, z0_, z1_, COL, M["floor"],
              thickness=(max(0.6, z0_ - 8 + 0.3) if solid else 0.6))
for k in range(22):  # outer wall of the Riser following the helix, open at the landing and the top
    a0 = RISER_A0 + 15 + k * 15
    a1 = a0 + 15
    if a1 > RISER_A0 + RISER_SPAN - 40:
        break
    z_lo = 8 + 8 * (a0 - RISER_A0) / RISER_SPAN
    G.annulus(f"Tower.RiserWall.{k}", TX, TY, 7.6, 8.0, a0, a1, z_lo + 3.0, z_lo + 3.0, COL, M["wall"],
              kind="wall", thickness=z_lo + 3.0 - 8.0)
# Plunge shaft (old penstock): open at the +8 landing (north face) and at the Crown mouth, lands in the pit
G.box("Plunge.WallN", 53.5, 57.2, -17.5, -17.0, -3, 8, COL, M["wall"])
G.box("Plunge.WallN.Top", 53.5, 57.2, -17.5, -17.0, 11.5, 16, COL, M["wall"])
G.box("Plunge.WallS", 53.5, 57.2, -23.0, -22.5, -8, 16, COL, M["wall"])
G.box("Plunge.WallW", 53.0, 53.5, -23.0, -17.0, -1.4, 16, COL, M["wall"])
G.box("Plunge.WallE", 57.2, 57.7, -24.0, -17.0, -8, 16, COL, M["wall"])
# Crown platform (+16) with the Riser hatch hole and the Plunge mouth
HATCH_A0, HATCH_A1 = 300.0, 450.0


def in_hatch(x, y):
    r = math.hypot(x - TX, y - TY)
    a = math.degrees(math.atan2(y - TY, x - TX)) % 360
    return 3.5 <= r <= 7.6 and G._angle_in(a, HATCH_A0, HATCH_A1 - 360)


def in_plunge(x, y):
    return 53.5 <= x <= 57.2 and -22.5 <= y <= -17.5


def in_core(x, y):
    return math.hypot(x - TX, y - TY) < 3.4


G.polar_platform("Crown.Platform", TX, TY, R_TOWER, 16, COL, M["floor"], holes=[in_hatch, in_plunge, in_core])
G.ring_wall("Crown.RailOuter", TX, TY, 11.1, R_TOWER, 16, 16 + PARAPET, COL, M["rail"],
            openings=[(92, 108, 16, 18), (SP_END - 3, SP_END + 13, 16, 18)], kind="rail")
G.ring_wall("Crown.RailHatch", TX, TY, 7.6, 8.0, 16, 16 + RAIL_LOW, COL, M["rail"],
            openings=[(91, 299, 16, 18)], kind="rail")
G.box("Crown.RailPlungeN", 53.5, 57.2, -17.5, -17.2, 16, 16 + RAIL_LOW, COL, M["rail"], "rail")
G.box("Crown.RailPlungeW", 53.2, 53.5, -22.5, -17.5, 16, 16 + RAIL_LOW, COL, M["rail"], "rail")   # hatch side: keeps risers out of the shaft
G.box("Crown.RailPlungeS", 53.5, 57.2, -22.8, -22.5, 16, 16 + RAIL_LOW, COL, M["rail"], "rail")
# Plant cover on Crown: a tall valve stack (not jumpable) and a low lip (jumpable)
G.box("Crown.CoverStack", 39.2, 41.0, -26.0, -23.2, 16, 17.35, COL, M["cover"], "cover")
G.box("Crown.CoverLip", 41.5, 44.5, -28.6, -27.6, 16, 16.9, COL, M["cover"], "cover")
G.box("Crown.CoverNW", 38.5, 40.5, -15.0, -13.2, 16, 17.35, COL, M["cover"], "cover")
G.box("Crown.HatchScreen", 43.4, 44.4, -14.8, -11.6, 16, 17.35, COL, M["cover"], "cover")   # v1.2: screens the Riser hatch from the NW arc (S5 margin, O1)

# Spiral: attack's screened ordinary ramp outside the tower, +8 at 160 deg CCW to +16 at 250 deg
SP_R0, SP_R1 = 11.6, 14.4
G.annulus("Spiral.Start", TX, TY, SP_R0, SP_R1, 140, 160, 8, 8, COL, M["floor"])
G.annulus("Spiral.Climb", TX, TY, SP_R0, SP_R1, 160, SP_END, 8, 16, COL, M["floor"])
G.annulus("Spiral.Top", TX, TY, SP_R0, SP_R1, SP_END, SP_END + 14, 16, 16, COL, M["floor"])
for k in range(int((SP_END + 14 - 156) / 4)):
    a0 = 156 + 4 * k
    a1 = a0 + 4
    am = (a0 + a1) / 2
    zf = 8 if am <= 160 else (16 if am >= SP_END else 8 + 8 * (am - 160) / (SP_END - 160))
    G.annulus(f"Spiral.Parapet.{k}", TX, TY, SP_R1, SP_R1 + 0.4, a0, a1, zf + PARAPET, zf + PARAPET, COL, M["rail"],
              kind="rail", thickness=PARAPET + 0.6)
# v1.1: close the Spiral top's end face (it dropped players onto the defenders' Control stair)
G.annulus("Spiral.EndWall", TX, TY, SP_R0, SP_R1 + 0.4, SP_END + 14, SP_END + 15.5, 16 + PARAPET, 16 + PARAPET, COL, M["rail"],
          kind="rail", thickness=PARAPET + 0.6)
# Penstock Bridge (+8): hall south gallery -> Spiral start
G.floor("PenstockBridge", 27, 36.5, -15, -11, 8, COL, M["metal"])
rail_x("PenstockBridge.RailN", 27, 35, -11, -10.7, 8)
rail_x("PenstockBridge.RailS", 27, 33.5, -15.3, -15, 8)

# Jib: Gantry east end -> Crown NW (no rails: the exposed fast traverse)
beam("Jib", (23.0, 5.0, 12.0), (44.0, -8.7, 16.0), 2.0, COL, M["metal"])

# ====================================================================== SWITCHYARD (6v6 variant only)
# Two yards (West, East) joined only through the Switch House, which the hall's north door opens into.
G.floor("Switchyard.Ground", -64, 80, 16, 36, 0, V6, M["floor"])
G.floor("Switchyard.HallStep", -4, 4, 14.5, 17, 0, V6, M["floor"])
G.ramp("Switchyard.RampIntake", -60, -52, 16, 26, "y", 4, 0, V6, M["floor"], base=0)
G.floor("Switchyard.IntakeLanding", -60, -52, 14, 16, 4, V6, M["floor"])
G.ramp("Switchyard.RampControl", 70, 74, 15, 35, "y", 8, 0, V6, M["floor"], base=0)
G.box("Switchyard.CliffN", -66, 82, 36, 38, -2, 18, V6, M["rock"])
G.box("Switchyard.CliffW", -66, -64, 16, 36, -2, 18, V6, M["rock"])
G.box("Switchyard.CliffE", 80, 82, 16, 36, -2, 18, V6, M["rock"])
# Switch House shell x -6..14, y 16..36: west door y 19..23, east door y 29..33 (offset), switchgear block inside
G.wall("SwitchHouse.WallW", "y", -6.5, -6, 16, 36, 0, 9, V6, M["wall"], holes=[(19, 23, 0, 4)])
G.wall("SwitchHouse.WallE", "y", 14, 14.5, 16, 36, 0, 9, V6, M["wall"], holes=[(29, 33, 0, 4)])
G.box("SwitchHouse.Roof", -6.5, 14.5, 16, 36, 9, 9.6, V6, M["wall"], "ceiling")
G.box("SwitchHouse.Switchgear", 2.0, 7.0, 21.0, 31.0, 0, 6.0, V6, M["cover"], "cover")
for k, (tx, ty, w, d) in enumerate([(-46, 18.5, 6, 5), (-30, 30, 6, 5), (-18, 22, 5, 5),
                                     (26, 30, 6, 5), (40, 19, 6, 6), (56, 29, 6, 5), (66, 22, 5, 5)]):
    G.box(f"Switchyard.Transformer{k + 1}", tx - w / 2, tx + w / 2, ty - d / 2, ty + d / 2, 0, 5.5, V6, M["cover"], "cover")
for k, (px, py) in enumerate([(-54, 31), (-36, 21), (32, 21), (50, 33)]):
    G.box(f"Switchyard.Pylon{k + 1}", px - 1, px + 1, py - 1, py + 1, 0, 14, V6, M["metal"], "wall")

# ========================================================================= INVALID CONTROLS (checks only)
if CONTROL in ("block_B", "seal_B"):   # attacker entries to Well sealed (seal_B: every door): M1/S1 must fail
    G.box("CONTROL.SealRamp", 48, 49, -9.5, -4.5, -8, -4, COL, M["wall"])
    G.box("CONTROL.SealTailrace", 21, 22, -28.5, -23.5, -6, -2.6, COL, M["wall"])
    if CONTROL == "seal_B":
        G.box("CONTROL.SealEast", 53, 53.5, -21, -17.8, -8, -4.5, COL, M["wall"])
        G.box("CONTROL.SealNorth", 49, 52.5, -10, -9.5, -8, -4.5, COL, M["wall"])
if CONTROL == "well_skylight":  # an open shaft from Crown into Well: S3 and S4 must fail
    for o in list(bpy.data.objects):
        if o.name in ("Well.Ceiling", "Crown.Platform", "Tower.Plinth", "East.GroundS"):
            bpy.data.objects.remove(o)
    G.box("CONTROL.CeilingN", 34, 53, -14, -10, -2, -1.4, COL, M["wall"], "ceiling")
    G.polar_platform("CONTROL.Platform", TX, TY, R_TOWER, 16, COL, M["floor"],
                     holes=[in_hatch, in_plunge, in_core, lambda x, y: 41 <= x <= 47 and -26 <= y <= -20])
if CONTROL == "ledge_15":      # a 1.5 m step on the Gantry before the Jib: the Jib route must be lost
    G.box("CONTROL.Ledge", 18.0, 18.3, 3.5, 6.5, 12, 13.5, COL, M["wall"])
if CONTROL == "ledge_11":      # a 1.1 m step (jumpable): the Jib route must survive
    G.box("CONTROL.Ledge", 18.0, 18.3, 3.5, 6.5, 12, 13.1, COL, M["cover"], "cover")

# ========================================================================================= GAMEPLAY
for i, y in enumerate((-5, -3, -1, 1, 3, 5)):
    G.marker(f"Spawn.Attack.{i + 1}", (-58, y, 4.0), GP, "spawn_attack")
    G.marker(f"Spawn.Defense.{i + 1}", (73, y * 1.2, 8.0), GP, "spawn_defense")
G.volume("Plant.A.Crown", 38.0, 45.0, -30.1, -23.1, 15.9, 18.0, GP, "plant", {"site": "A"})
if CONTROL == "plant_B_on_crown":   # S3 logic control: a "B" volume beside A on the platform must be seen with A
    G.volume("Plant.B.Well", 46.0, 52.0, -14.0, -10.0, 15.9, 18.0, GP, "plant", {"site": "B"})
else:
    G.volume("Plant.B.Well", 38.0, 49.0, -28.0, -14.0, -8.1, -6.0, GP, "plant", {"site": "B"})
G.marker("Anchor.RiserHatch", (TX + 5.5 * math.cos(math.radians(80)), TY + 5.5 * math.sin(math.radians(80)), 16.0),
         GP, "anchor", props={"anchor": "riser_hatch"})
G.marker("Anchor.SkillStart", (0, 0, 0), GP, "anchor", props={"anchor": "skill_start"})

CALLOUTS = {
    "INTAKE": (-55, 0, 4), "FORECOURT": (-33, -8, 0), "TAILRACE": (-10, -26, -6), "HALL": (0, -4, 0),
    "GALLERY N": (0, 13, 8), "GALLERY S": (10, -13, 8), "GANTRY": (0, 5, 12), "JIB": (33, -2, 14),
    "YARD": (44, 6, 0), "WELL RAMP": (38, -7, -4), "POCKET": (52, -7, -8), "B · WELL": (43, -24, -8),
    "VALVE PIT": (56, -15, -8), "CONTROL": (70, 0, 8), "CATWALK": (44, 13, 8), "VALVE WALK": (56, -10, 8),
    "RISER": (46, -14, 12), "PLUNGE": (55, -20, 4), "SPIRAL": (46, -34, 12), "A · CROWN": (42.5, -25.5, 16),
    "PENSTOCK BRIDGE": (31, -13, 8),
}
for name, loc in CALLOUTS.items():
    G.marker(f"Callout.{name}", loc, GP, "callout", props={"label": name})

# ------------------------------------------------------------------------------- variant visibility
for obj in V6.all_objects if VARIANT == "3v3" else V3.all_objects:
    obj.hide_render = True
    obj.hide_viewport = True
scene["iris_collision_collections"] = ["COLLISION", "VARIANT_3v3" if VARIANT == "3v3" else "VARIANT_6v6"]

# Basic greybox light so a quick render is legible
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.data.energy = 3.0
sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(140))
PRS.objects.link(sun)

bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(OUT))
print("PENSTOCK_BUILT", OUT, "objects", len(bpy.data.objects))
