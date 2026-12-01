"""Turn plan_raw.json into a compact tactical-map JSON of SVG paths (tiers, ramps, walls, cover, markers).

    python3 make_plan.py plan_raw.json checks_3v3.json checks_6v6.json OUT.json
"""
import json, math, sys
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union

raw, c3, c6, out = (json.load(open(sys.argv[1])), json.load(open(sys.argv[2])), json.load(open(sys.argv[3])), sys.argv[4])
X0, X1, Y0, Y1, S = -66.0, 82.0, -44.0, 38.0, 7.0
W, H = (X1 - X0) * S, (Y1 - Y0) * S
TIERS = [("well", "Well · −8", -99, -3.0), ("ground", "Ground · 0", -3.0, 2.5), ("mid", "Galleries · +4/+8", 2.5, 10.5),
         ("high", "Gantry · +12", 10.5, 14.5), ("crown", "Crown · +16", 14.5, 99)]


def tx(x, y):
    return (round((x - X0) * S, 1), round((Y1 - y) * S, 1))


def path(geom):
    if geom.is_empty:
        return ""
    polys = geom.geoms if isinstance(geom, MultiPolygon) else [geom]
    d = []
    for p in polys:
        for ring in [p.exterior, *p.interiors]:
            pts = [tx(x, y) for x, y in list(ring.coords)[:-1]]
            if len(pts) < 3:
                continue
            d.append("M" + " L".join(f"{a},{b}" for a, b in pts) + "Z")
    return " ".join(d)


def poly(f):
    pg = Polygon([(p[0], p[1]) for p in f["pts"]])
    return pg.buffer(0) if not pg.is_valid else pg


res = {"size": [W, H], "scale": S, "origin": [X0, Y1], "tiers": [], "ramps": [], "walls": {}, "cover": {}, "markers": {}}
for variant in ("3v3", "6v6"):
    use = lambda f: f["variant"] in ("base", variant)
    tiers = []
    for key, label, lo, hi in TIERS:
        flats = [poly(f) for f in raw["floors"] if use(f) and f["zr"][1] - f["zr"][0] <= 0.35 and lo < f["z"] <= hi]
        g = unary_union(flats).buffer(0.05).buffer(-0.05).simplify(0.08)
        tiers.append({"key": key, "label": label, "d": path(g), "area_m2": round(g.area)})
    res["tiers"].append({"variant": variant, "tiers": tiers})
    walls = unary_union([poly(f) for f in raw["walls"] if use(f)]).simplify(0.05)
    cover = unary_union([poly(f) for f in raw["covers"] if use(f)]).simplify(0.05)
    res["walls"][variant] = path(walls)
    res["cover"][variant] = path(cover)
# ramps (sloped faces): polygon + arrow from low to high end; grouped by object
ramps = {}
for f in raw["floors"]:
    if f["zr"][1] - f["zr"][0] > 0.35:
        ramps.setdefault((f["name"], f["variant"]), []).append(f)
for (name, variant), fs in ramps.items():
    g = unary_union([poly(f) for f in fs]).simplify(0.08)
    pts = [p for f in fs for p in f["pts"]]
    lo = min(pts, key=lambda p: p[2])
    hi = max(pts, key=lambda p: p[2])
    lows = [p for p in pts if p[2] <= lo[2] + 0.3]
    highs = [p for p in pts if p[2] >= hi[2] - 0.3]
    a = (sum(p[0] for p in lows) / len(lows), sum(p[1] for p in lows) / len(lows))
    b = (sum(p[0] for p in highs) / len(highs), sum(p[1] for p in highs) / len(highs))
    res["ramps"].append({"name": name.split(".")[0] + "." + name.split(".")[1] if "." in name else name,
                         "variant": variant, "d": path(g), "from": tx(*a), "to": tx(*b),
                         "z": [round(lo[2], 1), round(hi[2], 1)]})
res["markers"]["plants"] = {k: {"rect": [*tx(v[0], v[3]), round((v[1] - v[0]) * S, 1), round((v[3] - v[2]) * S, 1)],
                                "z": v[4]} for k, v in raw["plants"].items()}
res["markers"]["spawns"] = [{"team": s["team"], "p": tx(*s["xy"]), "z": s["z"]} for s in raw["spawns"]]
res["markers"]["callouts"] = [{"label": c["label"], "p": tx(*c["xy"]), "z": c["z"]} for c in raw["callouts"]]
# measured routes (model lower bounds) for overlay
keep = {"attack_to_A": "Attack → A · Crown (Jib)", "attack_to_A_spiral_only": "Attack → A · Crown (Spiral)",
        "attack_to_B": "Attack → B · Well (Tailrace)", "attack_to_B_no_tailrace": "Attack → B · Well (Hall)",
        "defense_to_A": "Defense → A (Riser)", "defense_to_B": "Defense → B (drop into the trench)",
        "defense_to_B_plunge": "Defense → B (Plunge from +8)",
        "rotate_A_to_B": "Rotate A → B (drop off the north edge)", "rotate_A_to_B_plunge": "Rotate A → B (Plunge from the Crown)",
        "rotate_B_to_A": "Rotate B → A (up the Riser)"}
res["routes"] = []
for k, label in keep.items():
    r = c3["routes"][k]
    res["routes"].append({"key": k, "label": label, "s": r["model_s"], "s08": r["model_s_at_0.8"],
                          "pts": [list(tx(w[0], w[1])) + [w[2]] for w in r["waypoints"]]})
json.dump(res, open(out, "w"))
print("PLAN_OUT", out, "bytes", len(json.dumps(res)), "tiers", [(t["key"], t["area_m2"]) for t in res["tiers"][0]["tiers"]],
      "ramps", len(res["ramps"]))
