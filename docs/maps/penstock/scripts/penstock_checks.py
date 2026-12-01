"""PENSTOCK G5 checks: walkability, routes and timings, visibility. Runs inside Blender.

    blender -b FILE.blend --python penstock_checks.py -- OUT.json [--control NAME]

Only collision collections listed in the scene's `iris_collision_collections` are used. Nothing here reads
DRESSING. Every timing is a movement-model lower bound (brief §7), not a measured play time.
"""
import heapq
import json
import math
import sys
import time
from collections import defaultdict

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ARGS = sys.argv[sys.argv.index("--") + 1:]
OUT = ARGS[0]
CONTROL = ARGS[ARGS.index("--control") + 1] if "--control" in ARGS else None

# ---- constants from the game (participant.lua, Player.prefab) and the brief
RUN, RUN_CAP, ACC, JUMP_GAIN, CARRY_CAP = 7.5, 10.5, 3.5, 1.5, 12.0
JUMP_VZ, GRAV = 5.6, 13.0
RADIUS, HEIGHT, STEP = 0.32, 1.78, 0.31
MAX_SLOPE = 25.0
HEADROOM_REQ = 2.2
EYE, CHEST = 1.6, 0.9
CELL = 0.5
T0 = time.time()
scene = bpy.context.scene
cols = list(scene.get("iris_collision_collections", ["COLLISION"]))


def log(*a):
    print("CHECK", f"{time.time() - T0:6.1f}s", *a, flush=True)


# ------------------------------------------------------------------------------------------ geometry
def build_bvh():
    verts, polys, owner = [], [], []
    names = []
    for cname in cols:
        coll = bpy.data.collections.get(cname)
        if not coll:
            continue
        for obj in coll.all_objects:
            if obj.type != "MESH" or obj.hide_render:
                continue
            if CONTROL and obj.name.startswith("CONTROL_REMOVE"):
                continue
            mw = obj.matrix_world
            base = len(verts)
            verts.extend(mw @ v.co for v in obj.data.vertices)
            for p in obj.data.polygons:
                polys.append([base + i for i in p.vertices])
                owner.append(len(names))
            names.append(obj.name)
    return BVHTree.FromPolygons(verts, polys, epsilon=0.0), owner, names, verts


BVH, OWNER, NAMES, VERTS = build_bvh()
KIND_OF = {o.name: o.get("iris_kind") for o in bpy.data.objects}
OWNER_KIND = [KIND_OF.get(NAMES[o]) for o in OWNER]
xs = [v.x for v in VERTS]
ys = [v.y for v in VERTS]
zs = [v.z for v in VERTS]
X0, X1, Y0, Y1 = min(xs), max(xs), min(ys), max(ys)
ZTOP, ZBOT = max(zs) + 2, min(zs) - 2
log("polys", len(OWNER), "objects", len(NAMES), "bounds", round(X0), round(X1), round(Y0), round(Y1))
COS_SLOPE = math.cos(math.radians(MAX_SLOPE))
DOWN, UP = Vector((0, 0, -1)), Vector((0, 0, 1))


def los(a, b, pad=0.05):
    d = b - a
    dist = d.length
    if dist < 1e-6:
        return True
    hit = BVH.ray_cast(a, d / dist, dist - pad)
    return hit[0] is None


# ------------------------------------------------------------------------------- walkable sampling
NI, NJ = int((X1 - X0) / CELL) + 1, int((Y1 - Y0) / CELL) + 1
nodes = []              # (x, y, z, i, j, headroom, slope_deg)
NODE_OWNER = []
column = defaultdict(list)
low_headroom = []
steep = 0
for i in range(NI):
    x = X0 + (i + 0.5) * CELL
    for j in range(NJ):
        y = Y0 + (j + 0.5) * CELL
        origin = Vector((x, y, ZTOP))
        guard = 0
        while guard < 40:
            guard += 1
            loc, nor, idx, dist = BVH.ray_cast(origin, DOWN, origin.z - ZBOT)
            if loc is None:
                break
            origin = Vector((x, y, loc.z - 0.02))
            if nor.z < 0.2:
                continue
            if OWNER_KIND[idx] not in ("floor", "cover"):
                continue          # rail and wall tops are not floors
            if nor.z < COS_SLOPE:
                steep += 1
                continue
            up = BVH.ray_cast(Vector((x, y, loc.z + 0.02)), UP, 50)
            if up[0] is not None and up[1].z > 0.2:
                continue          # the sample is inside a solid (its first ceiling faces up)
            head = (up[3] + 0.02) if up[0] is not None else 99.0
            if head < HEIGHT + 0.05:
                continue
            blocked = False
            for h in (0.45, 1.0, 1.55):
                if BVH.find_nearest(Vector((x, y, loc.z + h)), RADIUS)[0] is not None:
                    blocked = True
                    break
            if blocked:
                continue
            slope = math.degrees(math.acos(max(-1, min(1, nor.z))))
            nid = len(nodes)
            nodes.append((x, y, loc.z, i, j, head, slope))
            NODE_OWNER.append(NAMES[OWNER[idx]])
            column[(i, j)].append(nid)
            if head < HEADROOM_REQ:
                low_headroom.append(nid)
log("walkable samples", len(nodes), "low-headroom", len(low_headroom), "steep-rejected", steep)


def P(n, h=0.0):
    x, y, z = nodes[n][:3]
    return Vector((x, y, z + h))


# ------------------------------------------------------------------------------------- movement graph
CAPSULE_R = 0.32


def _beyond(a, b):
    """Offset one capsule radius past the landing column, in the direction of travel."""
    d = Vector((nodes[b][0] - nodes[a][0], nodes[b][1] - nodes[a][1], 0))
    return d.normalized() * CAPSULE_R if d.length > 1e-6 else Vector((0, 0, 0))


def _open(p):
    """v1.1 checker: the drop column must not be inside a solid at take-off height (falls through parapets were possible
    where a floor chord and a parapet chord disagree by centimetres)."""
    for dz in (0.3, 1.0, 1.6):
        q = p + Vector((0, 0, dz))
        up = BVH.ray_cast(q, Vector((0, 0, 1)), 3.0)
        dn = BVH.ray_cast(q, Vector((0, 0, -1)), dz + 0.25)
        if up[0] is not None and up[1] is not None and up[1].dot(Vector((0, 0, 1))) > 0.5 and dn[0] is not None and dn[1] is not None and dn[1].dot(Vector((0, 0, 1))) < -0.5:
            return False   # inside a closed solid: the face above points up (its top) and the face below points down (its bottom)
    return True


adj = defaultdict(list)       # nid -> [(nid2, kind, cost_hint)]
NB8 = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]
n_walk = n_fall = n_jump = n_hop = n_hop2 = 0
HOP2 = True   # set False to reproduce the G5 graph exactly
for a, (x, y, z, i, j, *_r) in enumerate(nodes):
    for di, dj in NB8:
        nbr = column.get((i + di, j + dj), ())
        horiz = CELL * math.hypot(di, dj)
        max_dz = (0.36 if di == 0 or dj == 0 else 0.46)
        same = [b for b in nbr if abs(nodes[b][2] - z) <= max_dz]
        for b in same:
            if los(P(a, CHEST), P(b, CHEST)):
                adj[a].append((b, "walk", horiz))
                n_walk += 1
        if same:
            continue
        lower = [b for b in nbr if nodes[b][2] < z - max_dz]
        added = False
        if lower:
            b = max(lower, key=lambda k: nodes[k][2])
            edge_far = Vector((nodes[b][0], nodes[b][1], z))
            clear = edge_far + _beyond(a, b)       # v1.1 checker: the capsule must clear the edge, not just its centre
            if los(P(a, CHEST), clear + Vector((0, 0, CHEST))) and los(edge_far + Vector((0, 0, 0.3)), P(b, 0.3)) and _open(edge_far):
                adj[a].append((b, "fall", z - nodes[b][2]))
                n_fall += 1
                added = True
            elif los(P(a, 1.17), clear + Vector((0, 0, 1.17))) and los(edge_far + Vector((0, 0, 1.0)), P(b, 0.3)) and _open(edge_far):
                adj[a].append((b, "hop", z - nodes[b][2]))       # jump over a 1.0 m rail, then fall
                n_hop += 1
                added = True
        if HOP2 and not added:
            # G6 amendment: a jump carries Iris over a rail on a wall up to 0.5 m thick. When the adjacent column
            # gives no fall or hop, look one column (1 m) further for a lower landing reached over the obstacle.
            far = column.get((i + 2 * di, j + 2 * dj), ())
            lower2 = [b for b in far if nodes[b][2] < z - max_dz]
            if lower2 and not any(abs(nodes[b][2] - z) <= max_dz for b in far):
                b = max(lower2, key=lambda k: nodes[k][2])
                edge_far = Vector((nodes[b][0], nodes[b][1], z))
                if (los(P(a, 1.17), edge_far + _beyond(a, b) + Vector((0, 0, 1.17))) and
                        los(edge_far + Vector((0, 0, 1.0)), P(b, 0.3)) and _open(edge_far)):
                    adj[a].append((b, "hop", z - nodes[b][2]))
                    n_hop += 1
                    n_hop2 += 1
    # jump up onto ledges up to 1.15 m higher within 2 m
    for di in range(-4, 5):
        for dj in range(-4, 5):
            if di == 0 and dj == 0 or di * di + dj * dj > 16:
                continue
            for b in column.get((i + di, j + dj), ()):
                dz = nodes[b][2] - z
                if 0.46 < dz <= 1.15:
                    top = z + dz + 0.25
                    if (los(P(a, CHEST), Vector((x, y, top + CHEST))) and
                            los(Vector((x, y, top + CHEST)), P(b, CHEST))):
                        adj[a].append((b, "jump", dz))
                        n_jump += 1
log("edges walk", n_walk, "fall", n_fall, "hop", n_hop, "(of which 1 m hops", n_hop2, ") jump", n_jump)


# ------------------------------------------------------------------------------------------- routes
def nearest_node(p, max_dz=1.5):
    best, bd = None, 1e9
    for nid, (x, y, z, *_r) in enumerate(nodes):
        if abs(z - p.z) > max_dz:
            continue
        d = (x - p.x) ** 2 + (y - p.y) ** 2
        if d < bd:
            best, bd = nid, d
    return best


def nodes_in(bounds):
    x0, x1, y0, y1, z0, z1 = bounds
    return [n for n, (x, y, z, *_r) in enumerate(nodes) if x0 <= x <= x1 and y0 <= y <= y1 and z0 <= z <= z1]


def edge_time_hint(kind, val):
    if kind == "walk":
        return val / 9.5
    if kind in ("fall", "hop"):
        return math.sqrt(2 * val / GRAV) + (0.45 if kind == "hop" else 0.0) + 0.05
    return 0.62


def dijkstra(sources, forbid=None):
    dist = {s: 0.0 for s in sources}
    prev = {}
    pq = [(0.0, s) for s in sources]
    heapq.heapify(pq)
    while pq:
        d, a = heapq.heappop(pq)
        if d > dist.get(a, 1e18):
            continue
        for b, kind, val in adj[a]:
            if forbid and forbid(a, b, kind):
                continue
            nd = d + edge_time_hint(kind, val)
            if nd < dist.get(b, 1e18):
                dist[b], prev[b] = nd, (a, kind, val)
                heapq.heappush(pq, (nd, b))
    return dist, prev


def path_to(prev, target):
    seq = [(target, None, None)]
    while seq[-1][0] in prev:
        a, kind, val = prev[seq[-1][0]]
        seq[-1] = (seq[-1][0], kind, val)
        seq.append((a, None, None))
    seq.reverse()
    return seq   # [(nid, kind_of_edge_INTO_this_node, val)]


def walkable_segment(a, b):
    """True if the straight segment between nodes a and b (same surface) stays on walkable samples."""
    pa, pb = P(a), P(b)
    d = (pb - pa)
    L = math.hypot(d.x, d.y)
    steps = max(1, int(L / 0.25))
    for k in range(1, steps):
        t = k / steps
        q = pa + d * t
        ci, cj = int((q.x - X0) / CELL), int((q.y - Y0) / CELL)
        ok = False
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                for n in column.get((ci + di, cj + dj), ()):
                    x, y, z = nodes[n][:3]
                    if (x - q.x) ** 2 + (y - q.y) ** 2 <= 0.36 ** 2 and abs(z - q.z) <= 0.45:
                        ok = True
                        break
                if ok:
                    break
            if ok:
                break
        if not ok:
            return False
    return los(pa + Vector((0, 0, CHEST)), pb + Vector((0, 0, CHEST)))


def simplify(seq):
    """String-pull walk runs; keep fall/hop/jump transitions as fixed points."""
    pts = [seq[0]]
    k = 0
    while k < len(seq) - 1:
        if seq[k + 1][1] != "walk":
            pts.append(seq[k + 1])
            k += 1
            continue
        far = k + 1
        lo = k + 1
        while lo < len(seq) and seq[lo][1] == "walk":
            lo += 1
        hi = lo - 1
        # furthest node in this walk run visible-and-walkable from seq[k]
        for m in range(hi, k, -1):
            if walkable_segment(seq[k][0], seq[m][0]):
                far = m
                break
        pts.append((seq[far][0], "walk", None))
        k = far
    return pts


def simulate(pts, speed_factor=1.0):
    """Movement-model time along simplified points (brief §7)."""
    t, v = 0.0, RUN
    prev_dir = None
    total_h = 0.0
    for k in range(1, len(pts)):
        a, b = pts[k - 1][0], pts[k][0]
        kind = pts[k][1]
        pa, pb = P(a), P(b)
        dx, dy = pb.x - pa.x, pb.y - pa.y
        L = math.hypot(dx, dy)
        total_h += L
        if L > 1e-6:
            d = (dx / L, dy / L)
            if prev_dir is not None:
                cos_t = max(-1.0, min(1.0, d[0] * prev_dir[0] + d[1] * prev_dir[1]))
                v = max(RUN, v * cos_t)
            prev_dir = d
        if kind in ("fall", "hop"):
            h = pa.z - pb.z
            tf = math.sqrt(2 * max(h, 0) / GRAV) + (0.86 if kind == "hop" else 0.0)
            t += max(tf, L / v)
            continue
        if kind == "jump":
            t += max(0.62, L / v)
            continue
        # walk: accelerate toward the cap
        vcap = RUN_CAP
        if v < vcap:
            d_acc = (vcap * vcap - v * v) / (2 * ACC)
            if d_acc >= L:
                v2 = math.sqrt(v * v + 2 * ACC * L)
                t += (v2 - v) / ACC
                v = v2
            else:
                t += (vcap - v) / ACC + (L - d_acc) / vcap
                v = vcap
        else:
            t += L / v
    return t / speed_factor, total_h


def route(name, sources, targets, forbid=None):
    dist, prev = dijkstra(sources, forbid)
    reach = [(dist[n], n) for n in targets if n in dist]
    if not reach:
        return {"route": name, "reachable": False}
    _, tgt = min(reach)
    seq = path_to(prev, tgt)
    pts = simplify(seq)
    t, hlen = simulate(pts)
    kinds = defaultdict(int)
    for _, kd, _v in seq[1:]:
        kinds[kd] += 1
    regions = []
    for nid, _k, _v in pts:
        regions.append([round(c, 1) for c in nodes[nid][:3]])
    return {"route": name, "reachable": True, "model_s": round(t, 2), "model_s_at_0.8": round(t / 0.8, 2),
            "horizontal_m": round(hlen, 1), "edges": dict(kinds), "waypoints": regions}


gp = {o.name: o for o in bpy.data.collections["GAMEPLAY"].all_objects}
atk = [nearest_node(o.location) for n, o in gp.items() if n.startswith("Spawn.Attack")]
dfn = [nearest_node(o.location) for n, o in gp.items() if n.startswith("Spawn.Defense")]
A = nodes_in(list(gp["Plant.A.Crown"]["bounds"]))
B = nodes_in(list(gp["Plant.B.Well"]["bounds"]))
log("spawn nodes", atk, dfn, "plant samples A", len(A), "B", len(B))
results = {"map": scene.get("iris_map"), "version": scene.get("iris_version", "1.0"), "variant": scene.get("iris_variant"), "control": CONTROL,
           "collections": cols, "walkable_samples": len(nodes),
           "low_headroom_samples": len(low_headroom), "edges": {"walk": n_walk, "fall": n_fall, "hop": n_hop, "hop_1m": n_hop2,
                                                                  "jump": n_jump}}
R = {}
R["attack_to_A"] = route("attack spawn -> A Crown", atk, A)
R["attack_to_B"] = route("attack spawn -> B Well", atk, B)
R["attack_to_A_no_jib"] = route("attack spawn -> A Crown, Jib excluded (Spiral)", atk, A,
                                forbid=lambda a, b, k: NODE_OWNER[b] == "Jib")
R["attack_to_B_no_tailrace"] = route("attack spawn -> B Well, Tailrace excluded", atk, B,
                                     forbid=lambda a, b, k: NODE_OWNER[b].startswith("Tailrace"))
R["attack_to_B_tailrace"] = route("attack spawn -> B Well, Hall/WellRamp excluded", atk, B,
                                  forbid=lambda a, b, k: NODE_OWNER[b].startswith("WellRamp"))
R["attack_to_A_spiral_only"] = route("attack spawn -> A Crown via the Spiral only (no Jib, no Control/Riser)", atk, A,
    forbid=lambda a, b, k: NODE_OWNER[b].startswith(("Jib", "Control", "ValveWalk", "Yard.Ramp", "Tower.Riser", "Tower.Plinth")))
R["attack_to_A_no_spiral"] = route("attack spawn -> A Crown, Spiral excluded (Jib)", atk, A,
                                   forbid=lambda a, b, k: NODE_OWNER[b].startswith("Spiral"))
R["defense_to_A_screened"] = route("defense -> A without Spiral or Jib (S2)", dfn, A,
                                   forbid=lambda a, b, k: NODE_OWNER[b].startswith(("Spiral", "Jib")))
R["defense_to_B_screened"] = route("defense -> B without WellRamp or Tailrace (S2)", dfn, B,
                                   forbid=lambda a, b, k: NODE_OWNER[b].startswith(("WellRamp", "Tailrace")))
R["defense_to_A"] = route("defense spawn -> A Crown", dfn, A)
R["defense_to_B"] = route("defense spawn -> B Well", dfn, B)
centA = [n for n in A if True]
R["rotate_A_to_B"] = route("A Crown -> B Well (any A sample)", A, B)
R["rotate_B_to_A"] = route("B Well -> A Crown (any B sample)", B, A)
# G6 amendment (reported, not gated): the fastest A->B drop lands in the WellRamp trench, not the Plunge.
# These routes allow only falls that land in the Plunge shaft footprint (x 53.5..57.2, y -22.5..-17.5).
def _plunge_only(a, b, k):
    if k not in ("fall", "hop"):
        return False
    x, y = nodes[b][0], nodes[b][1]
    return not (53.3 <= x <= 57.4 and -22.7 <= y <= -17.3)


R["rotate_A_to_B_plunge"] = route("A Crown -> B Well, falls only into the Plunge", A, B, forbid=_plunge_only)
R["defense_to_B_plunge"] = route("defense -> B Well, falls only into the Plunge", dfn, B, forbid=_plunge_only)
def _not_plunge(a, b, k):
    if k not in ("fall", "hop"):
        return False
    x, y = nodes[b][0], nodes[b][1]
    return 53.3 <= x <= 57.4 and -22.7 <= y <= -17.3


R["rotate_A_to_B_noplunge"] = route("A Crown -> B Well, never landing in the Plunge", A, B, forbid=_not_plunge)
R["defense_to_B_noplunge"] = route("defense -> B Well, never landing in the Plunge", dfn, B, forbid=_not_plunge)
R["rotate_A_to_B_nofall"] = route("A Crown -> B Well with no falls or hops at all", A, B, forbid=lambda a, b, k: k in ("fall", "hop"))
results["routes"] = R
for k, v in R.items():
    log(k, v.get("model_s"), v.get("edges"))

# reachability of the whole walkable set from the attack spawn (islands = unreachable places)
dist_all, _ = dijkstra(atk)
unreach = [n for n in range(len(nodes)) if n not in dist_all]
results["unreachable_from_attack"] = len(unreach)
island = defaultdict(int)
for n in unreach:
    island[(round(nodes[n][0] / 10) * 10, round(nodes[n][1] / 10) * 10, round(nodes[n][2]))] += 1
results["unreachable_clusters"] = sorted(([list(k), c] for k, c in island.items()), key=lambda r: -r[1])[:25]
dist_back = {}
# can every reachable sample get back to both plant volumes? (no traps)
rev = defaultdict(list)
for a_, lst in adj.items():
    for b_, kind, val in lst:
        rev[b_].append((a_, kind, val))


def reverse_reach(targets):
    seen = set(targets)
    stack = list(targets)
    while stack:
        b_ = stack.pop()
        for a_, _k, _v in rev[b_]:
            if a_ not in seen:
                seen.add(a_)
                stack.append(a_)
    return seen


can_reach_A, can_reach_B = reverse_reach(A), reverse_reach(B)
traps = [n for n in dist_all if n not in can_reach_A or n not in can_reach_B]
tcl = defaultdict(int)
for n in traps:
    tcl[(round(nodes[n][0] / 5) * 5, round(nodes[n][1] / 5) * 5, round(nodes[n][2]))] += 1
results["trap_samples"] = len(traps)
results["trap_clusters"] = sorted(([list(k), c] for k, c in tcl.items()), key=lambda r: -r[1])[:25]
log("unreachable", len(unreach), "traps", len(traps))

dist_def, _ = dijkstra(dfn)
REACH = set(dist_all) | set(dist_def)
REACH0 = REACH
results["reachable_samples"] = len(REACH)
callout_reach = {}
for name, o in gp.items():
    if not name.startswith("Callout."):
        continue
    n = nearest_node(o.location, max_dz=2.0)
    if n is None:
        callout_reach[o["label"]] = "no walkable sample near"
        continue
    callout_reach[o["label"]] = {"from_attack": n in dist_all, "from_defense": n in dijkstra(dfn)[0],
                                 "sample": [round(c, 1) for c in nodes[n][:3]]}
results["callout_reachability"] = callout_reach
log("callouts unreachable", [k for k, v in callout_reach.items() if not isinstance(v, dict) or not v["from_attack"]])
# S7: where the movement graph crosses the hall boundary (hall interior x -26..26, y -15..15)
def in_hall(n):
    x, y, z = nodes[n][:3]
    return -26 < x < 26 and -15 < y < 15 and z < 19
crossings = []
for a_, lst in adj.items():
    if a_ not in REACH0:
        continue
    for b_, kind, val in lst:
        if in_hall(a_) != in_hall(b_):
            crossings.append(nodes[a_][:3])
clusters = []
for x, y, z in crossings:
    for c_ in clusters:
        if abs(c_[0] - x) < 3 and abs(c_[1] - y) < 3 and abs(c_[2] - z) < 2.5:
            c_[3] += 1
            break
    else:
        clusters.append([x, y, z, 1])
west = [c_ for c_ in clusters if c_[0] < 0]
east = [c_ for c_ in clusters if c_[0] > 0]
results["S7_hall_entries"] = {"west": len(west), "east": len(east),
                              "openings": [[round(c_[0], 1), round(c_[1], 1), round(c_[2], 1), c_[3]] for c_ in clusters]}
log("S7 hall entries west", len(west), "east", len(east))
# M3: walkable edge samples next to a column with no surface at all (a void)
voids = 0
for n in REACH0:
    i, j = nodes[n][3], nodes[n][4]
    for di, dj in NB8:
        if (i + di, j + dj) in column:
            continue
        x, y = X0 + (i + di + 0.5) * CELL, Y0 + (j + dj + 0.5) * CELL
        q = Vector((x, y, nodes[n][2] + 0.9))
        if not los(P(n, 0.9), q):
            continue
        if BVH.ray_cast(q, DOWN, 200)[0] is None:
            voids += 1
results["M3_void_edges"] = voids
log("M3 void edges", voids)
# ----------------------------------------------------------------------------------------- visibility
EYES = [n for n in REACH if nodes[n][3] % 2 == 0 and nodes[n][4] % 2 == 0]  # 1 m lattice, reachable only


def samples_of(plant):
    pts = []
    for n in plant:
        if nodes[n][3] % 2 == 0 and nodes[n][4] % 2 == 0:
            pts.append(P(n, CHEST))
    return pts


SA, SB = samples_of(A), samples_of(B)


def sees_any(e, targets, maxd=200.0):
    for q in targets:
        if (q - e).length <= maxd and los(e, q):
            return True
    return False


sees_A, sees_B = set(), set()
for n in EYES:
    e = P(n, EYE)
    if sees_any(e, SA):
        sees_A.add(n)
    if sees_any(e, SB):
        sees_B.add(n)
both = sorted(sees_A & sees_B)
results["S3_both_sites_visible"] = {"eye_points": len(EYES), "see_A": len(sees_A), "see_B": len(sees_B),
                                    "see_both": len(both),
                                    "examples": [[round(c, 1) for c in nodes[n][:3]] for n in both[:10]]}
log("S3 see A", len(sees_A), "see B", len(sees_B), "both", len(both))
well_floor = min(nodes[n][2] for n in B)
over = [n for n in sees_B if nodes[n][2] > well_floor + 3.0]
results["S4_overlook_well"] = {"well_floor_z": round(well_floor, 2), "violations": len(over),
                               "examples": [[round(c, 1) for c in nodes[n][:3]] for n in over[:10]]}
log("S4 overlook violations", len(over))
hatch = gp["Anchor.RiserHatch"].location
hatch_pts = [hatch + Vector((dx, dy, CHEST)) for dx in (-1, 0, 1) for dy in (-1, 0, 1)]
cA = Vector((sum(nodes[n][0] for n in A) / len(A), sum(nodes[n][1] for n in A) / len(A), 0))
holds = [n for n in sees_A if math.hypot(nodes[n][0] - cA.x, nodes[n][1] - cA.y) <= 18 and nodes[n][2] > 12]
holds_seeing_hatch = [n for n in holds if sees_any(P(n, EYE), hatch_pts)]
results["S5_crown_holds"] = {"holds": len(holds), "see_hatch": len(holds_seeing_hatch),
                             "fraction": round(len(holds_seeing_hatch) / max(1, len(holds)), 3),
                             "points": [[round(nodes[n][0], 1), round(nodes[n][1], 1), round(nodes[n][2], 1),
                                         int(n in set(holds_seeing_hatch))] for n in holds],   # reported only
                             "hatch": [round(hatch.x, 2), round(hatch.y, 2), round(hatch.z, 2)]}
log("S5 holds", len(holds), "see hatch", len(holds_seeing_hatch))

# S6: longest sightline between walkable eye points (exhaustive over a 2 m lattice of eye points)
E2 = [n for n in REACH if nodes[n][3] % 4 == 0 and nodes[n][4] % 4 == 0]
E2P = [P(n, EYE) for n in E2]
longest, n_long, pairs = 0.0, 0, 0
long_examples = []
for a_ in range(len(E2)):
    pa = E2P[a_]
    for b_ in range(a_ + 1, len(E2)):
        pb = E2P[b_]
        d = (pb - pa).length
        if d <= 70.0:
            continue
        pairs += 1
        if los(pa, pb):
            n_long += 1
            if d > longest:
                longest = d
            long_examples.append([[round(c, 1) for c in pa], [round(c, 1) for c in pb], round(d, 1)])
long_examples = sorted(long_examples, key=lambda r: -r[2])[:15]
results["S6_long_sightlines"] = {"lattice_points": len(E2), "pairs_over_70m_tested": pairs,
                                 "visible_pairs_over_70m": n_long, "longest_m": round(longest, 1),
                                 "examples": long_examples}
log("S6 pairs>70", pairs, "visible", n_long, "longest", round(longest, 1))

# O5: steep fight angles (pairs within 25 m that see each other, elevation > 60 deg)
steep_pairs = close_pairs = 0
for a_ in range(len(E2)):
    pa = E2P[a_]
    for b_ in range(a_ + 1, len(E2)):
        pb = E2P[b_]
        d = pb - pa
        if d.length > 25 or d.length < 2:
            continue
        if los(pa, pb):
            close_pairs += 1
            if abs(math.degrees(math.asin(abs(d.z) / d.length))) > 60:
                steep_pairs += 1
results["O5_steep_fight_angles"] = {"visible_pairs_within_25m": close_pairs, "elevation_over_60deg": steep_pairs,
                                    "fraction": round(steep_pairs / max(1, close_pairs), 4)}
log("O5 close pairs", close_pairs, "steep", steep_pairs)

# M4 / slopes
results["M4"] = {"walkable_samples": len(nodes), "headroom_below_2.2": len(low_headroom),
                 "examples": [[round(c, 1) for c in nodes[n][:3]] + [round(nodes[n][5], 2)] for n in low_headroom[:15]],
                 "max_walkable_slope_deg": round(max(n[6] for n in nodes), 1)}
slopes = sorted({(o.name.split(".")[0], round(o.get("iris_slope_deg"), 1)) for c in cols if bpy.data.collections.get(c)
                 for o in bpy.data.collections[c].all_objects if o.get("iris_slope_deg") is not None})
results["authored_slopes_deg"] = slopes
results["elapsed_s"] = round(time.time() - T0, 1)
with open(OUT, "w") as fh:
    json.dump(results, fh, indent=1)
log("WROTE", OUT)

# ------------------------------------------------------------------ optional: tactical graph export for self-play (reporting only)
import os as _os
GOUT = _os.environ.get("PEN_GRAPH_OUT")
if GOUT:
    import numpy as np
    lat = [n for n in REACH if nodes[n][3] % 6 == 0 and nodes[n][4] % 6 == 0]
    lat += [n for n in A if nodes[n][3] % 2 == 0 and nodes[n][4] % 2 == 0]
    lat += [n for n in B if nodes[n][3] % 2 == 0 and nodes[n][4] % 2 == 0]
    lat = sorted(set(lat) | set(atk) | set(dfn))
    idx = {n: i for i, n in enumerate(lat)}
    L = len(lat)
    T = np.full((L, L), np.inf, dtype=np.float32)
    for i, n in enumerate(lat):
        dd, _ = dijkstra([n])
        for m, j in idx.items():
            if m in dd:
                T[i, j] = dd[m]
    V = np.zeros((L, L), dtype=bool)
    for i, a in enumerate(lat):
        ea = P(a, EYE)
        for j, b in enumerate(lat):
            if i != j and (P(b) - P(a)).length <= 60 and los(ea, P(b, CHEST)):
                V[i, j] = True
    np.savez_compressed(GOUT, pos=np.array([nodes[n][:3] for n in lat], dtype=np.float32), T=T, V=V,
                        owner=np.array([NODE_OWNER[n] for n in lat]), inA=np.array([n in set(A) for n in lat]),
                        inB=np.array([n in set(B) for n in lat]), atk=np.array([idx[n] for n in atk]),
                        dfn=np.array([idx[n] for n in dfn]), hatch=np.array(list(hatch)))
    log("GRAPH", GOUT, "lattice", L, "visible pairs", int(V.sum()))
