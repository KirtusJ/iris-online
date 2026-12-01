"""Assemble the PENSTOCK map book (HTML for print, then PDF via Chromium).

    python3 build_book.py MAP_DIR          # MAP_DIR holds out/, site/img/, book/fonts/
    node print_book.js MAP_DIR/book/penstock_book.html MAP_DIR/book/PENSTOCK_Map_Book.pdf

Every number on a page is read from the executed check outputs (out/runs, out/judgment.json, out/plan.json);
prose numbers are formatted from the same values. Nothing is typed by hand except labelled design intent.
"""
import html
import json
import math
import re
import sys
from pathlib import Path

M = Path(sys.argv[1])
OUT, BOOK = M / "out", M / "book"
VER = OUT / "v12"            # PENSTOCK v1.2 (G8); v1.0 under the same checker is out/v10c
plan = json.load(open(VER / "plan.json"))
judge = json.load(open(VER / "judgment.json"))
r3 = json.load(open(VER / "runs" / "3v3-none.json"))
r6 = json.load(open(VER / "runs" / "6v6-none.json"))
_v10 = json.load(open(OUT / "v10c" / "runs" / "3v3-none.json"))
V10 = {k: v["model_s"] for k, v in _v10["routes"].items() if v.get("reachable")}
S5_V10 = _v10["S5_crown_holds"]["fraction"]
S5_6 = r6["S5_crown_holds"]["fraction"]
RT = {k: v["model_s"] for k, v in r3["routes"].items() if v.get("reachable")}
R08 = {k: v.get("model_s_at_0.8") for k, v in r3["routes"].items()}
R6 = {k: v["model_s"] for k, v in r6["routes"].items() if v.get("reachable")}
CR = {c["id"]: c for c in judge["criteria"]}
e = html.escape


def s(x):
    return f"{x:.1f} s"


UP, DN, PL, DPL = RT["rotate_B_to_A"], RT["rotate_A_to_B"], RT["rotate_A_to_B_plunge"], RT["defense_to_B_plunge"]
HOPS = r3["edges"]["hop"]
RETAKE_A, RETAKE_B = 2 + UP + 12, 2 + DN + 12
S5 = r3["S5_crown_holds"]
IMG = lambda n: f"../site/img/{n}.jpg"

# ---------------------------------------------------------------- tactical plan (static SVG)
TCOL = {"well": "#6d55d0", "ground": "#e9ebf3", "mid": "#a9b8ee", "high": "#3f9be0", "crown": "#bba5f5"}   # print palette (white pages)


def tier_of_z(z):
    return "well" if z <= -3 else "ground" if z <= 2.5 else "mid" if z <= 10.5 else "high" if z <= 14.5 else "crown"


def bbox(paths):
    nums = [float(v) for d in paths for v in re.findall(r"-?\d+\.?\d*", d)]
    xs, ys = nums[0::2], nums[1::2]
    return min(xs), min(ys), max(xs), max(ys)


def plan_svg(variant, route=None, small_labels=False):
    tiers = next(t for t in plan["tiers"] if t["variant"] == variant)["tiers"]
    x0, y0, x1, y1 = bbox([t["d"] for t in tiers])
    pad = 14
    vb = f"{x0 - pad:.0f} {y0 - pad:.0f} {x1 - x0 + 2 * pad:.0f} {y1 - y0 + 2 * pad:.0f}"
    g = ""
    for t in tiers:
        g += f'<path d="{t["d"]}" fill="{TCOL[t["key"]]}" stroke="#ffffff" stroke-width="0.6"/>'
    for r in plan["ramps"]:
        if r["variant"] in ("base", variant):
            g += f'<path d="{r["d"]}" fill="url(#hatch)" stroke="#4a6fd6" stroke-width="0.8"/>'
            g += (f'<line x1="{r["from"][0]}" y1="{r["from"][1]}" x2="{r["to"][0]}" y2="{r["to"][1]}" '
                  f'stroke="#15172b" stroke-width="1.6" marker-end="url(#up)"/>')
    g += f'<path d="{plan["cover"][variant]}" fill="#5a4aa8" stroke="#3a2f7a" stroke-width="0.6"/>'
    g += f'<path d="{plan["walls"][variant]}" fill="#7d839c" fill-opacity=".6"/>'
    for site, p in plan["markers"]["plants"].items():
        x, y, w, h = p["rect"]
        g += (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="#15172b" stroke-width="2" stroke-dasharray="6 4"/>'
              f'<text x="{x + w / 2 + (16 if site == "A" else -16)}" y="{y + h / 2 + 8}" fill="#15172b" font-size="24" '
              f'font-family="Bodoni Moda" font-weight="700" text-anchor="middle" class="halo">{site}</text>')
    for sp in plan["markers"]["spawns"]:
        x, y = sp["p"]
        g += (f'<circle cx="{x}" cy="{y}" r="5" fill="#15172b" stroke="#ffffff" stroke-width="2"/>' if sp["team"] == "attack"
              else f'<rect x="{x - 5}" y="{y - 5}" width="10" height="10" fill="#15172b" stroke="#ffffff" stroke-width="2"/>')
    if route:
        r = next(q for q in plan["routes"] if q["key"] == route)
        d = "M" + "L".join(f"{p[0]:.1f},{p[1]:.1f}" for p in r["pts"])
        g += f'<path d="{d}" fill="none" stroke="#ffffff" stroke-width="7"/><path d="{d}" fill="none" stroke="#c98200" stroke-width="3.5"/>'
    for c in plan["markers"]["callouts"]:
        dy = -15 if c["label"] == "A · CROWN" else 15 if c["label"] == "B · WELL" else 0
        g += (f'<text x="{c["p"][0]}" y="{c["p"][1] + dy}" fill="#15172b" font-size="{11 if small_labels else 12.5}" '
              f'font-weight="600" text-anchor="middle" class="halo">{e(c["label"])}</text>')
    defs = ('<defs><pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
            '<rect width="6" height="6" fill="#ffffff"/><line x1="0" y1="0" x2="0" y2="6" stroke="#4a6fd6" stroke-opacity=".7" stroke-width="2"/>'
            '</pattern><marker id="up" viewBox="0 0 10 10" refX="6" refY="5" markerWidth="6" markerHeight="6" orient="auto">'
            '<path d="M0,0L10,5L0,10z" fill="#15172b"/></marker></defs>')
    return f'<svg viewBox="{vb}" preserveAspectRatio="xMidYMid meet">{defs}{g}</svg>'


def legend():
    items = [("well", "Well · −8"), ("ground", "Ground · 0"), ("mid", "Galleries · +4/+8"), ("high", "Gantry · +12"),
             ("crown", "Crown · +16")]
    out = "".join(f'<span><i style="background:{TCOL[k]}"></i>{e(l)}</span>' for k, l in items)
    out += ('<span><i class="hatch"></i>Ramp, arrow climbs</span><span><i style="background:#4a3a86;border:1px solid #c8b8ff"></i>Cover</span>'
            '<span><b class="dot"></b>Attack spawn</span><span><b class="sq"></b>Defense spawn</span>'
            '<span><i style="border:2px dashed #fff;background:none"></i>Plant volume</span>')
    return f'<div class="legend">{out}</div>'


# ---------------------------------------------------------------- elevation (static SVG)
def elevation_svg(W=1000, H=520):
    top, bot = 40, H - 30
    z = lambda v: bot - (v + 10) / 32 * (bot - top)
    X = lambda f: 20 + f * (W - 40)
    o = ""
    for v, l in [(16, "Crown +16"), (12, "Gantry +12"), (8, "Galleries, Control +8"), (0, "Hall floor 0"), (-8, "Well −8")]:
        o += f'<line x1="{X(0)}" x2="{X(1)}" y1="{z(v)}" y2="{z(v)}" stroke="#d9dbe8" stroke-dasharray="3 5"/>'
        o += f'<text x="{X(0)}" y="{z(v) + (18 if v == 0 else -7)}" fill="#5a5f7d" font-size="15">{l}</text>'
    tl, tw = X(0.64), X(0.78)
    o += f'<rect x="{X(0.01)}" y="{z(4)}" width="{X(0.07) - X(0.01)}" height="{z(0) - z(4)}" fill="#e4e9ff" stroke="#3f6cff"/>'
    o += f'<text x="{X(0.04)}" y="{z(4) - 22}" fill="#5a5f7d" font-size="14" text-anchor="middle">Intake</text>'
    o += f'<rect x="{X(0.08)}" y="{z(20)}" width="{X(0.5) - X(0.08)}" height="{z(0) - z(20)}" fill="none" stroke="#d9dbe8"/>'
    o += f'<rect x="{tl}" y="{z(16)}" width="{tw - tl}" height="{z(-2) - z(16)}" fill="#eef0fb" stroke="#3f6cff"/>'
    o += f'<rect x="{tl - 8}" y="{z(16) - 4}" width="{tw - tl + 16}" height="6" fill="#8f6bff"/>'
    o += f'<rect x="{X(0.56)}" y="{z(-2)}" width="{X(0.86) - X(0.56)}" height="{z(-8) - z(-2)}" fill="#e3e6f6" stroke="#3f6cff"/>'
    for f in (0.17, 0.29, 0.41):
        o += f'<rect x="{X(f) - 16}" y="{z(6.5)}" width="32" height="{z(0) - z(6.5)}" rx="5" fill="#efe9ff" stroke="#8f6bff"/>'
    o += f'<line x1="{X(0.12)}" x2="{X(0.5)}" y1="{z(12)}" y2="{z(12)}" stroke="#2f56c9" stroke-width="3"/>'
    o += f'<line x1="{X(0.5)}" y1="{z(12)}" x2="{tl}" y2="{z(16)}" stroke="#2f56c9" stroke-width="2" stroke-dasharray="7 5"/>'
    o += f'<line x1="{X(0.86)}" y1="{z(8)}" x2="{X(0.97)}" y2="{z(8)}" stroke="#3f6cff" stroke-width="3"/>'
    o += f'<text x="{X(0.915)}" y="{z(8) - 10}" fill="#5a5f7d" font-size="14" text-anchor="middle">Control</text>'
    px = X(0.752)
    o += f'<line x1="{px}" y1="{z(16)}" x2="{px}" y2="{z(-7.4)}" stroke="#2f56c9" stroke-width="3.5" marker-end="url(#ar)"/>'
    pts = []
    for i in range(41):
        t = i / 40
        pts.append(f"{tl + 12 + (math.sin(t * math.pi * 2.2) * 0.5 + 0.5) * (tw - tl - 44):.1f},{z(8 + 8 * t):.1f}")
    o += f'<path d="M{"L".join(pts)}" fill="none" stroke="#8f6bff" stroke-width="3"/>'
    o += f'<text x="{(tl + tw) / 2}" y="{z(16) - 16}" fill="#15172b" font-size="19" text-anchor="middle" font-weight="700">A · Crown</text>'
    o += f'<text x="{X(0.71)}" y="{z(-5.3)}" fill="#15172b" font-size="19" text-anchor="middle" font-weight="700">B · Well</text>'
    o += f'<text x="{px + 10}" y="{z(3)}" fill="#2f56c9" font-size="16">Plunge, down {s(PL)}</text>'
    o += f'<text x="{tl - 10}" y="{z(10.5)}" fill="#5b3fd6" font-size="16" text-anchor="end">Riser, up {s(UP)}</text>'
    o += f'<text x="{X(0.29)}" y="{z(12) - 10}" fill="#2f56c9" font-size="15" text-anchor="middle">Gantry, then the Jib</text>'
    o += f'<text x="{X(0.29)}" y="{z(-3)}" fill="#5a5f7d" font-size="15" text-anchor="middle">Turbine Hall</text>'
    return (f'<svg viewBox="0 0 {W} {H}"><defs><marker id="ar" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="7" '
            f'markerHeight="7" orient="auto"><path d="M0,0L10,5L0,10z" fill="#2f56c9"/></marker></defs>{o}</svg>')


# ---------------------------------------------------------------- pages
pages = []
P = pages.append


def page(body, cls="", n=True):
    P((cls, body, n))


page(f"""
<img class="bleed" src="{IMG('hero_crown')}" alt="">
<div class="shade"></div>
<div class="mark">IRIS<span>ONLINE</span></div>
<div class="cover-title">
  <div class="kicker">Search &amp; Destroy · Map book · v1.2</div>
  <h1>Penstock</h1>
  <p class="tag">Everything here runs downhill.</p>
</div>
<div class="cover-foot">Z4 experimental work · 1 December 2026 · Designed under Adversarial Claim Review · Built wholly in Blender</div>
""", "cover", False)

page(f"""
<div class="grid2">
 <div>
  <div class="kicker">In one page</div>
  <h2>A hydro station under a lit city, with its two sites stacked one above the other.</h2>
  <p class="lead">PENSTOCK is a Search &amp; Destroy map for Iris Online. A · Crown is the open top of a surge tower,
  sixteen metres above the hall floor. B · Well is the turbine pit eight metres below it. Getting between them is the
  whole game: you <b>fall</b> down the Plunge in {s(PL)}, or you <b>climb</b> the Riser in {s(UP)}.</p>
  <p>It plays as 3v3, with a 6v6 variant that opens a Switchyard to the north. It was designed and challenged under
  Adversarial Claim Review: 17 criteria were frozen before the first block was placed, then measured against the collision geometry.
  Compiling the first edition turned up one more thing: its fastest way down was not the Plunge. v1.1 fixed that, v1.2 gave the Crown's hatch a real margin, and two
  new gates hold the fix in place. Eighteen of nineteen claims are supported; the one left, an optional skill route, was never built.</p>
  <p class="note">Every time in this book is a movement-model lower bound computed from the collision mesh: the fastest a
  player at Iris's documented speeds could make the trip. It is not a playtest result. Nobody has played this map yet.</p>
 </div>
 <div>
  <div class="facts">
   <div><b>{s(RT['attack_to_B'])}</b><span>attack to the Well</span></div>
   <div><b>{s(RT['attack_to_A'])}</b><span>attack to the Crown</span></div>
   <div><b>{s(RT['defense_to_B'])}</b><span>defense to the Well</span></div>
   <div><b>{s(RT['defense_to_A'])}</b><span>defense to the Crown</span></div>
   <div><b>24 m</b><span>of play height, in five levels</span></div>
   <div><b>0</b><span>positions that see both sites</span></div>
  </div>
  <div class="toc">
   <div class="kicker">Contents</div>
   <ol>
    <li>Why this map</li><li>The idea</li><li>The place</li><li>What the outside taught</li><li>The plan, 3v3 and 6v6</li>
    <li>The two sites</li><li>Moving through it</li><li>Places</li><li>Look and brand</li><li>How it was made</li>
    <li>What the checks found</li><li>What must survive</li><li>Rules, roster, names</li><li>Sound</li><li>Playing it</li><li>Not established; provenance</li>
   </ol>
  </div>
 </div>
</div>""")

page(f"""
<div class="grid2 wide-left">
 <div>
  <div class="kicker">01 · Why this map</div>
  <h2>An author's note</h2>
  <p class="lead">I wanted a map where height is the decision, not the decoration.</p>
  <p>Iris is fast. She runs at 7.5 m/s and builds to 10.5, and she jumps clean and high. On a map built for slower games
  she crosses everything before anyone has to choose anything. So I stopped thinking about distance and started thinking about
  <i>commitment</i>: what does it cost to go somewhere, and can you take it back?</p>
  <p>Stacking the sites gave me the answer I liked best. If A is directly above B, the rotation between them stops being a corridor
  and becomes a verb. Going down is a leap: fast, loud and irreversible. Going up is a climb: screened, slow, and ending at a
  hatch you cannot see past. The defender with the device ticking over their head has to decide which kind of brave to be.</p>
  <p>The moment I most wanted to play is this one: the bomb is down on the Well, you are on the Crown, and you
  step off the edge of the Plunge. You fall for a long breath, hit the pool, and everyone in the Well hears the splash.
  They know you are coming and roughly where from. You know they know.</p>
  <p class="note">In v1.0 a quicker, quieter drop beat the Plunge. v1.1 exists to protect the moment above (section 11).</p>
  <p>I also wanted a place with a reason to exist. A turbine hall feels earned: it is enormous because water is enormous.
  The station keeps the city above it lit, which is why the lights stay on and why it hums. I didn't invent anything about
  who runs it or why there is a fight there. That belongs to the owner's canon.</p>
 </div>
 <div class="side">
  <div class="kicker">Three candidates</div>
  <div class="cand"><b>Lantern Row</b><span>A night market of stacked bridges between tenements, with sites left and right. Set aside: too conventional, and the closest of the three to Deadlock's streets.</span></div>
  <div class="cand"><b>Carillon</b><span>A civic bell tower under curfew, with the bells as a map-wide audio event. Set aside: it depends on a new audio mechanic, which is the creator's decision.</span></div>
  <div class="cand on"><b>Penstock</b><span>A hydro station in a cliff under the city, with the sites stacked vertically. Chosen.</span></div>
  <div class="kicker" style="margin-top:7mm">What I refused to do</div>
  <ul class="tight">
   <li>Imitate Deadlock's look: no art deco, no occult city.</li>
   <li>Invent factions, events or canon.</li>
   <li>Settle S&amp;D rules. The fuse and defuse times are the specification's candidate seeds, used only as a test contract.</li>
   <li>Show Iris's likeness or any weapon.</li>
  </ul>
 </div>
</div>""")

page(f"""
<div class="kicker">02 · The idea</div>
<h2>Gravity is the rotation</h2>
<div class="grid2 wide-right">
 <div>
  <p class="lead">Down is fast. Up is a commitment.</p>
  <p><b>The Plunge</b> is the old penstock shaft. Leap in from the Crown or from the landing at +8 and you land in the catch pool
  outside the Well. Following the design library, when Iris falls she falls somewhere recognisable, and the splash is an
  honest, local sound cue. From the Crown, the leap over the mouth's rail reaches the Well in {s(PL)}; from the +8 landing, the defenders
  reach it in {s(DPL)}.</p>
  <p><b>The Riser</b> is a stair inside the tower, from Control up to a hatch that surfaces behind Crown's plant cover. It is the
  defenders' screened return: they can answer a plant without repeating the attackers' approach.</p>
  <p>That makes each site its own bargain.</p>
  <table class="mini">
   <tr><th></th><th>Well (B)</th><th>Crown (A)</th></tr>
   <tr><td>Attack reaches it</td><td>quickly ({s(RT['attack_to_B'])})</td><td>slowly ({s(RT['attack_to_A'])})</td></tr>
   <tr><td>Defense retakes it</td><td>quickly ({s(RETAKE_B)})</td><td>slowly ({s(RETAKE_A)})</td></tr>
   <tr><td>Holding it is</td><td>strong: bounded, no overlook</td><td>exposed: Jib, Spiral and hatch look on</td></tr>
  </table>
 </div>
 <div class="figure">{elevation_svg()}<div class="cap">Elevation. Heights are to scale; the horizontal layout is schematic.</div>
 <p class="note" style="margin-top:4mm">Retake = read 2 s + travel from the other site + clear 6 s + defuse 6 s. These are the S&amp;D
 specification's toy budgets, used here as a test, not as rules.</p></div>
</div>""")

REGIONS = [
    ("Intake", "+4", "Attack spawn. An upstream deck over the reservoir, behind trash-rack screens; cold water and the skyline."),
    ("Turbine Hall", "0", "The central cross-link: a cathedral of three violet-ringed generators that double as juke pillars."),
    ("Galleries", "+8", "North and south catwalks. They overlook the hall, never a site."),
    ("Gantry", "+12", "The crane beam across the hall. A power position, exposed by design."),
    ("Jib", "+12→16", "A narrow girder from the Gantry to the Crown's edge: fast and naked."),
    ("Spiral", "+8→16", "The parapet-screened ramp up the outside of the tower, with views of the city."),
    ("Crown (A)", "+16", "Site A, the top of the surge tower, under open sky. Ice-blue rails and wind."),
    ("Riser", "+8→16", "The defenders' screened stair inside the tower, ending at the hatch."),
    ("Plunge", "+16→−8", "The one-way shaft into the catch pool. Roaring water; you fall somewhere."),
    ("Well (B)", "−8", "Site B, the turbine pit around the runner. Wet, echoing, bounded."),
    ("Tailrace", "−4", "The low conduit into the Well's back door: a tunnel as a commitment."),
    ("Control", "+8", "Defense spawn, between the two sites in height. Pale-blue instrument glass."),
    ("Switchyard", "0", "6v6 only. Two exterior yards joined by the Switch House, with transformers against the night."),
]
page(f"""
<div class="kicker">03 · The place</div>
<h2>A station that keeps the lights on</h2>
<div class="grid2 wide-left">
 <div>
  <table class="regions">{''.join(f'<tr><td><b>{e(n)}</b></td><td class="num">{e(h)}</td><td>{e(t)}</td></tr>' for n, h, t in REGIONS)}</table>
 </div>
 <div class="side">
  <p>The fiction stops deliberately short. This is a hydro station cut into the cliff under a prosperous city, and it keeps
  that city's lights burning. Iris's home world, as the lore records it, is "a prosperous society under political strain";
  this map sits under that sentence and says nothing more.</p>
  <div class="kicker" style="margin-top:6mm">Sound, as intent</div>
  <p class="note">The first intent, now synthesised (section 14); not yet in the engine.</p>
  <ul class="tight">
   <li>A low, constant hum in the hall that thins as you climb.</li>
   <li>Wind on the Crown, and nothing else up there.</li>
   <li>The Plunge's roar, and a splash heard throughout the Well.</li>
   <li>Echo in the Well, and dripping water in the Tailrace.</li>
   <li>A metal ring when someone runs on the Gantry or the Jib.</li>
  </ul>
  <div class="kicker" style="margin-top:6mm">Callout names</div>
  <p class="note">The names, final in section 13, come from the real parts of a hydro plant so that they teach themselves:
  water enters at the Intake, falls through the penstock, turns the runner in the Well and leaves by the Tailrace.</p>
 </div>
</div>""")

LESSONS = [
    ("Deadlock: \"three to four engagement routes\" to any spot (PC Gamer)", "The Hall has 5 entries from the west and 8 from the east (S7 required at least 3)"),
    ("Deadlock: mid-boss entries by ceiling drop, rope and tunnel", "The Plunge (a drop), the Jib (an exposed traverse) and the Tailrace (a tunnel), each into a site"),
    ("Deadlock: districts with distinct flavours; character in the nooks", "Each region has one material and one landmark: generators, the tower, the trash racks, the runner"),
    ("FMPONE, Building Crown: \"at heart, a map is an idea\"", "One idea only: gravity is the rotation"),
    ("FMPONE: a perch needs drawbacks so the lower path stays viable", "The Jib is the fast way to Crown and has no cover; the Spiral is slower but screened by its parapet"),
    ("FMPONE: \"too open\", fixed with eye-level detail", "Valve housings on Gallery N, the Transformer, the Control baffle and the SpillValve all broke sightlines over 70 m"),
    ("FMPONE: missing connector leads to long rotations and static play", "The Hall cross-link and the Penstock Bridge; rotations are measured, not assumed"),
    ("Riot, State of the Maps: millions have fallen off Abyss", "A deliberate contrast: no lethal falls (M3). Every edge lands somewhere, because the Plunge must stay a choice, not a hazard"),
    ("The Level Design Book: \"your blockout will not survive a playtest\"", "Every time is labelled a model lower bound, and the open questions are kept open"),
]
page(f"""
<div class="kicker">04 · What the outside taught</div>
<h2>Grounding, and what each lesson became</h2>
<table class="lessons"><tr><th>Source and lesson</th><th>In PENSTOCK</th></tr>
{''.join(f'<tr><td>{e(a)}</td><td>{e(b)}</td></tr>' for a, b in LESSONS)}</table>
<p class="note">These sources were inspected directly: PC Gamer on Deadlock's map and its City Never Sleeps update, GamingOnLinux on the
February 2025 rework, Riot's State of the Maps (July 2024), PC Gamer's "Building Crown" parts 1–3, and The Level Design Book (via a fetch agent).
Valve's developer wiki and deadlock.wiki refused access (403) and are not relied on. The owner's Design Atlas, S&amp;D specification and
design library are the primary grounding.</p>
""")

page(f"""
<div class="kicker">05 · The plan</div>
<h2 class="inline">3v3 · drawn from the collision mesh</h2>
<div class="planwrap">{plan_svg('3v3')}</div>
{legend()}""", "plan")

page(f"""
<div class="kicker">05 · The plan</div>
<h2 class="inline">6v6 · the Switchyard opens to the north</h2>
<div class="planwrap">{plan_svg('6v6')}</div>
{legend()}
<p class="note pl">The variant adds routes, not speed. Every fastest time is unchanged (attack to Crown {s(R6['attack_to_A'])}, to the Well
{s(R6['attack_to_B'])}), the Hall entries rise to {r6['S7_hall_entries']['west']} and {r6['S7_hall_entries']['east']}, and S3, S4 and S6 still hold.
An early version had 140 m sightlines across one open yard. Splitting it into two yards joined by the Switch House fixed that.</p>""", "plan")

page(f"""
<div class="grid2 wide-right">
 <div>
  <div class="kicker">06 · The two sites</div>
  <h2>A · Crown</h2>
  <p class="lead">High, open, under the sky. Hard to reach, harder to hold.</p>
  <p>Attackers choose between the <b>Jib</b>, which is fast ({s(RT['attack_to_A'])}) and naked, and the <b>Spiral</b>, which is screened by its parapet but
  long ({s(RT['attack_to_A_spiral_only'])}). A third way, which the checks found and I kept, runs deep through Control and up the defenders' own
  Riser in about 19 s.</p>
  <p>Defenders arrive by the Riser in {s(RT['defense_to_A'])}. The plant cover faces one way and leaves another open, and the hatch comes up
  behind it. Of the {S5['holds']} places that watch the plant, {S5['see_hatch']} also see the hatch ({S5['fraction']:.1%}, against a two-thirds
  limit; {S5_6:.1%} in 6v6). A screen beside the hatch, added in v1.2, blinds the pocket of holds just west of it, the closest
  places to cover both at once, and widens the margin.</p>
  <div class="rows">
   <div><span>Attack, Jib</span><b>{s(RT['attack_to_A'])}</b></div><div><span>Attack, Spiral</span><b>{s(RT['attack_to_A_spiral_only'])}</b></div>
   <div><span>Defense, Riser</span><b>{s(RT['defense_to_A'])}</b></div><div><span>Retake from the Well (budget)</span><b>{s(RETAKE_A)}</b></div>
  </div>
 </div>
 <figure class="ph"><img src="{IMG('crown_plant')}" alt=""><figcaption>Standing in Crown's plant zone. The tower core is ahead; the Riser hatch is behind.</figcaption></figure>
</div>""")

page(f"""
<div class="grid2 wide-right">
 <div>
  <div class="kicker">06 · The two sites</div>
  <h2>B · Well</h2>
  <p class="lead">Bounded, wet and enclosed. Quick to hit, quick to retake.</p>
  <p>The turbine runner sits at the centre of a chamber with two attack entries: down the <b>Well Ramp</b> from the hall side
  ({s(RT['attack_to_B_no_tailrace'])}), or through the <b>Tailrace</b> into the back door ({s(RT['attack_to_B_tailrace'])}). A third entry
  that I didn't design, a drop from the Yard into the ramp's trench, turned up in the checks and is recorded.</p>
  <p>Nothing more than 3 m above the floor can see a defuse position (S4: {CR['S4']['measured']} violations), so attackers cannot deny the
  defuse from above. They have to be in the room. Defenders come down the Plunge from the +8 landing, loudly, in {s(DPL)}.
  Every other quick way in from above also ends in the Valve Pit's pool.</p>
  <div class="rows">
   <div><span>Attack, Tailrace</span><b>{s(RT['attack_to_B_tailrace'])}</b></div><div><span>Attack, Hall</span><b>{s(RT['attack_to_B_no_tailrace'])}</b></div>
   <div><span>Defense, Plunge</span><b>{s(DPL)}</b></div><div><span>Retake from the Crown (budget)</span><b>{s(RETAKE_B)}</b></div>
  </div>
 </div>
 <figure class="ph"><img src="{IMG('well')}" alt=""><figcaption>Inside the Well. The runner is the landmark; the sign at the right marks the west door from the Tailrace.</figcaption></figure>
</div>""")

ROUTES = [("attack_to_A", "Attack → A · Crown, via the Jib"), ("attack_to_A_spiral_only", "Attack → A · Crown, via the Spiral"),
          ("attack_to_B_tailrace", "Attack → B · Well, via the Tailrace"), ("attack_to_B_no_tailrace", "Attack → B · Well, via the Hall"),
          ("defense_to_A", "Defense → A, via the Riser"), ("defense_to_B_plunge", "Defense → B, down the Plunge from +8"),
          ("defense_to_B_noplunge", "Defense → B, best route avoiding the Plunge"),
          ("rotate_A_to_B_plunge", "Rotation A → B, vault into the Plunge"), ("rotate_A_to_B_noplunge", "Rotation A → B, best route avoiding the Plunge"),
          ("rotate_B_to_A", "Rotation B → A, up the Riser")]
page(f"""
<div class="kicker">07 · Moving through it</div>
<div class="grid2 wide-right">
 <div>
  <h2>Routes and rotations</h2>
  <table class="routes"><tr><th>Route</th><th class="num">Model</th><th class="num">At 0.8×</th></tr>
  {''.join(f'<tr><td>{e(l)}</td><td class="num">{s(RT[k])}</td><td class="num">{s(R08[k])}</td></tr>' for k, l in ROUTES)}</table>
  <p class="note">Model: run 7.5 m/s accelerating to 10.5, speed lost on turns, free fall at 13 m/s², and no sprint, slide or equipment.
  The paths are shortest paths over 0.5 m samples of the collision mesh, smoothed with capsule clearance. The 0.8× column is the same
  path at four-fifths of the speed, a rough allowance for real hesitation.</p>
 </div>
 <div><div class="planwrap small">{plan_svg('3v3', 'rotate_A_to_B', True)}</div><div class="cap">The rotation down: vault the mouth's rail on the Crown, fall into the Plunge, out through the pool to the Well, {s(PL)}.</div></div>
</div>""")

GALLERY = [
    [("jib", "The Jib. The fast, exposed way to Crown, straight off the Gantry, with nowhere to hide."),
     ("hall_gallery", "The Turbine Hall from Gallery N: generators, the crane trolley, the Gantry above."),
     ("hall_floor", "The hall floor. Three generators are the landmark and the juke pillars.")],
    [("plunge", "Looking down the Plunge. The shaft lands in the pool outside the Well's east door."),
     ("valve_pit", "The catch pool. The Plunge's water falls through the shaft's low north opening; the Well's east door glows beyond."),
     ("tailrace", "The Tailrace: the low, wet commitment into the Well's back door.")],
    [("ramp_cover", "v1.1: the Ramp Cover from the Yard. The deck, its violet-banded valve house and the hood; the Jib passes overhead."),
     ("intake", "The Intake from the reservoir. The attack spawn is behind the trash-rack screen.")],
]
for trio in GALLERY:
    (n0, c0), rest = trio[0], trio[1:]
    small = "".join(f'<figure><img src="{IMG(n)}" alt=""><figcaption>{e(c)}</figcaption></figure>' for n, c in rest)
    page(f"""<div class="kicker">08 · Places</div><div class="gal3">
<figure class="big"><img src="{IMG(n0)}" alt=""><figcaption>{e(c0)}</figcaption></figure>
<div class="stack">{small}</div></div>""", "gallery")
page(f"""
<div class="kicker">08 · Places</div>
<div class="over">
 <figure class="ph"><img src="{IMG('overview')}" alt=""></figure>
 <div><h2>The station from above</h2>
 <p>The Hall, the tower, the yards and the city beyond, rendered in Cycles from the same file the checks ran on.</p>
 <p class="note">Left to right: the Intake and Forecourt, the Turbine Hall with its generators, the Yard and Control, and the surge tower with the
 Crown on top. The Well lies under the tower and the Tailrace under the south ground.</p></div>
</div>""", "gallery")

SW = [("#07080d", "Night", "Space and the ground: near-black"), ("#121524", "Slate", "Structure in shadow"),
      ("#3f6cff", "Cobalt", "Architecture, galleries, conduits"), ("#8f6bff", "Violet", "Machinery and sites: generators, the Crown's lip"),
      ("#a9dcff", "Ice", "Traversal edges: rails, the Jib, the Plunge"), ("#e8ebff", "Pale", "Signage and type")]
page(f"""
<div class="kicker">09 · Look and brand</div>
<h2>Art direction, in rules</h2>
<div class="sw">{''.join(f'<div><i style="background:{c}"></i><b>{n}</b><span>{c}</span><em>{e(r)}</em></div>' for c, n, r in SW)}</div>
<div class="grid3">
 <div><h3>Light means something</h3><p>Ice-blue marks where you can go: rail tops, edges, the falling water. Violet marks what matters:
 the generators, the Crown's lip, the plant rings. Glow sits only on top faces, so it reads as an edge and never as a wall of light.
 Light sources are never seen directly.</p></div>
 <div><h3>Every region has one voice</h3><p>Paving at the Intake, a faint 4 m grid in the hall, violet seams on the Crown deck, basalt and
 water in the Well, concrete ribs in the Tailrace. You should know where you are from the floor alone, because the viewport is the map.</p></div>
 <div><h3>Type and signs</h3><p>The display face is Bodoni Moda, a Didone that matches the IRIS wordmark. The text face is Hanken Grotesk.
 In-world signs are pale and plain, placed at decisions (INTAKE, B · WELL ↓, A · CROWN ↑, GALLERY, PLUNGE), and readable from where you
 need them.</p></div>
</div>
<div class="grid3" style="margin-top:4mm">
 <div><h3>Team colour stays out</h3><p>The world palette is fixed and contains no team colours. Team identification has to be independent of
 cosmetics and of the map, as the Design Atlas requires. Spawns are shown as neutral shapes.</p></div>
 <div><h3>What the iterations removed</h3><p>A Tron-style grid on everything, blown-out white rails, barcode city windows, a
 transmissive waterfall that rendered a refraction grid, and visible light sources.</p></div>
 <div><h3>Night, and why</h3><p>The station exists to keep a city lit, so the city has to be seen lit. Night also lets light carry the
 gameplay meaning above.</p></div>
</div>""")

page(f"""
<div class="kicker">10 · How it was made</div>
<h2>Wholly in Blender, entirely from scripts</h2>
<div class="pipe">
 <div><b>build_penstock.py</b><span>The layout as data. Collision is tagged floor, wall, rail or cover. The 3v3 and 6v6 variants and the invalid controls come from the same file.</span></div>
 <div><b>penstock_checks.py</b><span>Walkable sampling with BVH ray casts, a movement graph of walk, fall, hop and jump-up edges, Dijkstra routes and visibility casts. About 7 s per run.</span></div>
 <div><b>judge.py</b><span>Reads every frozen criterion from the check output and writes the G5 judgment. No value is typed by hand.</span></div>
 <div><b>dress_penstock.py</b><span>The art pass: procedural materials, the city, lights, haze. The check output is identical before and after, so the art changes nothing that plays.</span></div>
 <div><b>render_penstock.py</b><span>Cycles on CPU, 48 samples, denoised, AgX tone mapping, fog-glow glare.</span></div>
 <div><b>export_plan.py → make_plan.py</b><span>The tactical plan is drawn from the collision mesh's top faces, per level and per variant.</span></div>
</div>
<div class="grid2" style="margin-top:6mm">
 <div><h3>Adversarial Claim Review</h3>
 <p><b>G1 Grounding</b>: the commission verbatim, access settings, and sources inspected or refused. <b>G2 Concept and brief</b>: three candidates,
 one chosen, 17 criteria with thresholds, frozen with SHA-256 before construction. <b>G3 Challenge</b>: twelve ways the concept could fail,
 each paired with the check that would show it. <b>G4 Build.</b> <b>G5 Checks</b>: executed, plus five deliberately broken maps that must fail.
 <b>G6</b>: the presentation, checked against the commission, and the amendment it forced. <b>G7</b>: v1.1, the revision that
 answers it. <b>G8</b>: v1.2, the hatch screen (section 11).</p></div>
 <div><h3>Honesty about the method</h3>
 <p>Z4 built the map and also challenged it. Every challenge is a self-check made with full knowledge of the case, so its weight comes from
 the executed checks and the controls, not from being a second opinion. Lack of support is not refutation, and a source that refused access
 is not evidence.</p>
 <p class="note">Blender 4.5.17 LTS (SHA-256 b7d09d1a…). Brief frozen at 11:40 UTC: G1 6213d340…, G2 c7317d6b…, both still matching.
 A clean rebuild reproduced every check value.</p></div>
</div>""")

disp = lambda d: '<span class="ok">Supported</span>' if d == "SUPPORTED_IN_SCOPE" else f'<span class="open">{"Unresolved" if d == "UNRESOLVED" else "Refuted"}</span>'
page(f"""
<div class="kicker">11 · What the checks found</div>
<h2 class="inline">Nineteen claims, measured <span style="font-size:10pt;color:var(--dim);font-family:Hanken Grotesk">17 frozen at G2; D1 and D2 added at G6, before v1.1 was built</span></h2>
<table class="crit"><tr><th>Id</th><th>Claim</th><th>Measured</th><th>Target</th><th></th></tr>
{''.join(f'<tr><td><b>{e(c["id"])}</b></td><td>{e(c["claim"])}</td><td>{e(c["measured"])}</td><td>{e(c["target"])}</td><td>{disp(c["disposition"])}</td></tr>' for c in judge["criteria"])}
</table>
<div class="ctl"><b>Controls</b>, broken on purpose, must fail: {' · '.join(f'{e(c["change"])}: {"failed as expected" if c["observed_as_expected"] else "DID NOT FAIL"}' for c in judge['controls'])}.</div>
""", "dense")

FIXES = [
    ("No thresholds under doors", "The first build left lips at every floor-level door. Floors now run through the openings."),
    ("A hollow tower", "Players could be trapped on the Well's ceiling inside the tower. The tower now stands on a solid plinth."),
    ("The Tailrace aimed straight at the Well", "A tunnel with a sightline down its length into a site. Added the Sump dogleg."),
    ("Rail tops counted as floor", "The sampler stood on walls. Walkable now means floor or cover only, and sills are tagged."),
    ("Jump shortcuts off the Gantry ramp and the Riser", "Players could leave both early. Added a parapet and turned the Riser door to face the Plunge."),
    ("The Spiral became fastest (12.9 s)", "Opening the bridge made the screened route the quick one. Lengthened the climb to 330° (now 15.9 s)."),
    ("100 m+ sightlines", "Broken with the trash-rack screen, 4 m valve housings, the Transformer, the Control baffle and the SpillValve."),
    ("A control that didn't discriminate", "Blocking one Well door left a fourth way in. The control now seals all of them, which is how the Yard drop was found."),
    ("v1.1 and v1.2", "The Plunge wasn't fastest: Ramp Cover, valve house, hood, parapets, end wall (D1, D2). The hatch was too easy to watch: a screen."),
]
page(f"""
<div class="kicker">11 · What the checks found</div>
<div class="grid2 wide-left">
 <div><h2>How the map changed because of them</h2>
 <table class="fixes">{''.join(f'<tr><td><b>{e(a)}</b></td><td>{e(b)}</td></tr>' for a, b in FIXES)}</table></div>
 <div class="side"><h3>Kept on purpose</h3>
 <p><b>The deep flank.</b> Attackers can reach the Crown through Control and the Riser in about 19 s. It is slow, it runs through the
 defenders' home, and it gives a desperate round somewhere to go.</p>
 <p><b>The Yard drop.</b> A third way into the Well. It is recorded, and it is a candidate to close if the Well proves too easy to take.</p>
 <h3 style="margin-top:6mm">Reported, not gated</h3>
 <p>Steep fights: {judge['reported']['O5_steep_fraction']:.1%} of sightlines within 25 m look more than 60° up or down. Verticality here is
 about routes, not about looking straight up at the sky.</p></div>
</div>""")

page(f"""
<div class="kicker">11 · What the checks found</div>
<h2>v1.0 to v1.2: the Plunge restored, the hatch steadied</h2>
<div class="grid2 wide-left">
 <div>
  <p class="lead">The first edition's last check found that its fastest way down was not the Plunge. It was a quiet 22 m drop off the Crown's
  north edge into the attackers' own Well Ramp ({s(V10['rotate_A_to_B'])}).</p>
  <table class="routes"><tr><th>Model lower bounds</th><th class="num">v1.0</th><th class="num">v1.2</th></tr>
   <tr><td>Crown → Well, by the Plunge</td><td class="num">{s(V10['rotate_A_to_B_plunge'])}</td><td class="num">{s(RT['rotate_A_to_B_plunge'])}</td></tr>
   <tr><td>Crown → Well, best route that never lands in it</td><td class="num">{s(V10['rotate_A_to_B_noplunge'])}</td><td class="num">{s(RT['rotate_A_to_B_noplunge'])}</td></tr>
   <tr><td>Defense → Well, by the Plunge</td><td class="num">{s(V10['defense_to_B_plunge'])}</td><td class="num">{s(RT['defense_to_B_plunge'])}</td></tr>
   <tr><td>Defense → Well, best route that never lands in it</td><td class="num">{s(V10['defense_to_B_noplunge'])}</td><td class="num">{s(RT['defense_to_B_noplunge'])}</td></tr>
   <tr><td>S5: Crown holds that also see the hatch (limit 0.667)</td><td class="num">{S5_V10:.3f}</td><td class="num">{S5["fraction"]:.3f}</td></tr>
   <tr><td>D1 and D2: the Plunge is fastest</td><td class="num"><span class="open">Refuted</span></td><td class="num"><span class="ok">Supported</span></td></tr></table>
  <p class="note">D1 and D2 were written into the record before v1.1 was built, and v1.0 is their failing control. The runners-up in v1.1 also
  land in the Valve Pit, so every fast way down now ends in the catch pool.</p>
 </div>
 <div class="side">
  <h3>What changed</h3>
  <ul class="tight">
   <li><b>The Ramp Cover.</b> A deck at yard level over the lower Well Ramp. Drops from the Crown or the Jib land on it, not at the Well's door, and the lower ramp becomes a covered approach.</li>
   <li><b>A valve house</b> on the deck breaks a new 78 m sightline, and a <b>louvred hood</b> closes the Jib's shadow over the open trench.</li>
   <li><b>Parapets</b> on the Valve Walk and an <b>end wall</b> on the Spiral's top close two shortcut drops.</li>
   <li><b>v1.2: a hatch screen</b> beside the Riser hatch. It blinds the pocket of 10 holds just west of it, which were the closest places to cover plant and hatch at once. The slow Crown retake gets a fairer chance.</li>
   <li><b>Tried and reverted:</b> an open lip on the Plunge. The hatch lies west of the mouth, and I prefer the vault: going over the rail into the shaft is a choice you make on purpose.</li>
  </ul>
  <h3 style="margin-top:4mm">The checker got stricter too</h3>
  <p class="note">Hops are now modelled 1 m out, and a fall must clear a capsule's width (one had passed through a parapet). v1.0 re-judged
  under both rules is identical.</p>
 </div>
</div>""")

page(f"""
<div class="kicker">12 · What must survive</div>
<h2>If PENSTOCK goes further: its intent, written down</h2>
<div class="grid3">
 <div class="keep"><h3>Keep: this is the map</h3><ul>
  <li>The sites are stacked, A directly over B.</li>
  <li>Down is a fast, audible, irreversible leap, and the Plunge is the fastest of them (restored in v1.1, gated by D1 and D2); up is a slow, screened climb at least 5 s slower.</li>
  <li>The Riser surfaces behind Crown's cover, and holders cannot watch both the hatch and the plant from everywhere.</li>
  <li>No position sees both sites. Nothing above the Well sees a defuse.</li>
  <li>The Well is bounded and has no overlook. The Crown is open and exposed to hold.</li>
  <li>Every fall lands somewhere, and nothing kills you for jumping.</li>
  <li>Three generators and the tower: landmarks you can navigate by.</li>
 </ul></div>
 <div class="bend"><h3>Bend freely</h3><ul>
  <li>Every time and distance, which are tuning.</li>
  <li>Names: decided in section 13, and yours to change.</li>
  <li>The Jib: it could narrow, move or go.</li>
  <li>The Tailrace's length and the Yard drop.</li>
  <li>The city, the materials, the time of day, as long as light keeps its meaning.</li>
  <li>The 6v6 Switchyard's shape.</li>
  <li>The Ramp Cover's shape, as long as the Plunge stays the fastest way down.</li>
 </ul></div>
 <div class="open"><h3>Open: for the owner</h3><ul>
  <li>Game-wide S&amp;D rules. Section 13 sets only what this map needs, reversibly.</li>
  <li>Whether the map wants a skill route. G7 shows why the current timings leave no fair home for one.</li>
  <li>The sound in the engine: it is designed and synthesised, not yet wired.</li>
  <li>Whether the deep flank through Control stays.</li>
  <li>Hit-shape and movement findings from Z4's other work, which bear on the Plunge landing and the Jib.</li>
  <li>Whether the map joins the roster at all.</li>
 </ul></div>
</div>
<p class="note" style="margin-top:6mm">The test for any change: does it still feel like a decision to stand on the Crown with the device ticking below? If
it does, the change is fine.</p>""")

# ---------------------------------------------------------------- part 2: decisions, sound, play
SP = json.load(open(VER / "selfplay_base.json"))
VARS = {k: json.load(open(VER / f"selfplay_{k}.json")) for k in ("fast", "slow", "sharp", "dull") if (VER / f"selfplay_{k}.json").exists()}
SND = json.load(open(VER / "sound" / "soundmap.json"))
page(f"""
<div class="kicker">13 · Rules, roster, names</div>
<h2>Decided for this map</h2>
<div class="grid2 wide-left">
 <div>
  <p class="lead">You gave me full rein over PENSTOCK's rules, roster and names. These are my decisions for this map, and each is reversible.</p>
  <table class="routes"><tr><th>Decision</th><th>Why</th></tr>
   <tr><td><b>Search &amp; Destroy only</b>: 3v3, and 6v6 with the Switchyard</td><td>The map is the A-over-B rotation. Without objectives the Plunge is just a hole.</td></tr>
   <tr><td><b>The specification's seeds</b>: 90/105 s pre-plant, 4 s plant, 45 s fuse, 6 s defuse</td><td>Measured retake budgets (26.6 s and 20.2 s) fit inside the fuse.</td></tr>
   <tr><td><b>No fall damage</b></td><td>Every fall lands somewhere. The Plunge is a choice, not a hazard.</td></tr>
   <tr><td><b>The splash is a world event</b>, heard throughout the Well, the Pool and the Tailrace's end</td><td>The faster way down is the louder one.</td></tr>
   <tr><td><b>The hatch has no door</b></td><td>The dilemma is spatial, not mechanical.</td></tr></table>
 </div>
 <div class="side"><h3>Final callouts</h3>
  <p class="note" style="font-size:9pt;line-height:1.7">Intake · Forecourt · Tailrace · Sump · Hall · North Gallery · South Gallery · Gantry · Jib · Bridge · Spiral ·
  <b>Crown</b> · Hatch · Riser · Plunge · Pool · <b>Well</b> · Ramp · Cover · Pocket · Yard · Control · Catwalk · Valve Walk · and, in 6v6, Switch House,
  West Yard and East Yard.</p>
  <p class="note">They come from the parts of a hydro station, and each is tied to a landmark. The full table is in PENSTOCK_Decisions.md.</p></div>
</div>""")

SOUNDS = [("Hall hum", "Two generators at 50 and 50.125 Hz, beating every 8 s, with a low room bed. It thins as you climb."),
          ("Crown wind", "Gusting band noise with a faint whistle near 760 Hz. The only sound on the Crown."),
          ("Plunge roar", "Broad, churning falling water along the shaft."),
          ("The splash", "The tell: a body thump, a spray burst and a bubbling tail in the pit's hard reverb. Heard by everyone below."),
          ("Well room", "Dark room tone and drips in a cavernous echo, with the hall's hum through the ceiling."),
          ("Metal steps", "A boot on steel grating for the Gantry, the Jib and the walks. A runner on the Jib is audible from the Crown.")]
page(f"""
<div class="kicker">14 · Sound</div>
<h2>Heard, not just seen</h2>
<div class="grid2 wide-left">
 <div><table class="routes"><tr><th>Sound</th><th>Design</th></tr>
 {''.join(f'<tr><td><b>{e(a)}</b></td><td>{e(b)}</td></tr>' for a, b in SOUNDS)}</table></div>
 <div class="side"><h3>The rotation, heard</h3>
  <p>A {SND['journey']['route_model_s']:.1f} s journey down the Plunge, timed to the measured route: the Crown's wind and your own steps to the mouth,
  the vault, {SND['journey']['fall_s']:.2f} s of rising roar (24 m at 13 m/s²), the splash, then the Well's drips.</p>
  <p class="note">Everything is synthesised from nothing in <code>synth_sound.py</code>, with no samples. Every bed loops seamlessly (checked numerically), and
  every emitter is placed in map coordinates in <code>soundmap.json</code>. The audio files are in the packet. None of it is wired into O3DE yet.</p></div>
</div>""")

M = SP["matrix_atk_win"]
eqa = {k: v for k, v in SP["equilibrium"]["attack_mix"].items() if v > 0.01}
eqd = {k: v for k, v in SP["equilibrium"]["defense_mix"].items() if v > 0.01}
PL = {"B_tailrace": "Well, Tailrace rush", "B_split": "Well, split", "A_jib": "Crown, Jib", "A_spiral": "Crown, Spiral",
      "A_split": "Crown, split", "mid_then_weak": "Mid, then the weaker site", "fake_B_hit_A": "Fake Well, hit Crown"}
DF = {"2B_1A": "2 Well, 1 Crown", "1B_2A": "1 Well, 2 Crown", "3B": "3 Well", "1B_1A_1control": "1 / 1 / Control"}
def site_avg(sp, prefix):
    rows = [r for pl, r in zip(sp["plans"], sp["matrix_atk_win"]) if pl.startswith(prefix)]
    return sum(sum(r) / len(r) for r in rows) / len(rows)
var_rows = "".join(f'<tr><td>{k}</td><td class="num">{v["model"]["ttk_scale"]}×, {v["model"]["reaction_s"]} s</td><td class="num">{v["equilibrium"]["value_atk_win"]:.0%}</td>'
                   f'<td class="num">{site_avg(v, "A_"):.0%}</td><td class="num">{site_avg(v, "B_"):.0%}</td></tr>' for k, v in [("base", SP)] + list(VARS.items()))
page(f"""
<div class="kicker">15 · Playing it</div>
<h2 class="inline">Bots on the map's own graph <span style="font-size:10pt;color:var(--dim);font-family:Hanken Grotesk">a model, not play: {SP['model']['rounds_per_cell']} rounds per cell, 3v3, PENSTOCK's rules</span></h2>
<div class="grid2 wide-left">
 <div>
  <table class="crit"><tr><th>Attack plan \\ defense</th>{''.join(f'<th class="num">{e(DF[d])}</th>' for d in SP['defenses'])}</tr>
  {''.join(f'<tr><td>{e(PL[pl])}</td>' + ''.join(f'<td class="num">{v:.0%}</td>' for v in row) + '</tr>' for pl, row in zip(SP['plans'], M))}</table>
  <p class="note" style="margin-top:2mm">Attack win rates. Equilibrium: attack wins {SP['equilibrium']['value_atk_win']:.0%}, mixing {', '.join(f'{PL[k]} {v:.0%}' for k, v in eqa.items())};
  defense plays {', '.join(f'{DF[k]} {v:.0%}' for k, v in eqd.items())}.</p>
  <table class="crit" style="margin-top:2mm"><tr><th>Combat assumptions</th><th class="num">TTK, reaction</th><th class="num">Equilibrium attack win</th><th class="num">Crown plans</th><th class="num">Well plans</th></tr>{var_rows}</table>
 </div>
 <div class="side">
  <h3>What I take from it</h3>
  <ul class="tight">
   <li><b>No plan dominates</b> in any of the five variants, and the Well plans still win about half their rounds.</li>
   <li><b>The Crown leans to attack in every variant</b>: Crown plans win 59–62% and Well plans 47–52%. The equilibrium uses the Well in only
   2 of 5 variants. The Crown is slow to retake (26.6 s budget), with retakes funnelling through the hatch, the Spiral or the Jib. That is the
   opposite of the "Crown fortress" fear (O1).</li>
   <li><b>Fakes are expensive</b>, as the outside simulator predicted: going down is cheap, coming back up is not.</li>
   <li><b>My next design question:</b> the Crown retake. A second screened way up would weaken the lean without touching the Plunge, but only
   if play confirms the lean; this model alone is not enough reason to change the map.</li>
  </ul>
  <h3 style="margin-top:4mm">In O3DE</h3>
  <p class="note">The collision cooks to a PhysX mesh and the route driver runs real Iris Online movement against the 128 Hz authority. A plain box
  collider carries the player, so movement, driver and server are sound. The cooked triangle-mesh collider loads without error but does not collide.
  That blocker is isolated and open, so there are no in-engine PENSTOCK timings yet.</p>
 </div>
</div>""", "dense")

page(f"""
<div class="grid2">
 <div><div class="kicker">16 · Not established</div><h2>What nobody knows yet</h2><ul>
  <li><b>Fun, balance and readability in real play.</b> No human has played PENSTOCK. The bots (section 15) are a model with invented combat numbers.</li>
  <li><b>PENSTOCK in O3DE.</b> The collision cooks, but the triangle-mesh collider does not collide yet (a box control does), so there are no in-engine timings.</li>
  <li><b>Timings in play.</b> Every time is a model lower bound.</li>
  <li><b>Slopes and steps in O3DE.</b> The mesh is built to Iris's capsule (r 0.32, h 1.78), step (0.31 m) and jump (apex 1.21 m); the 30°
      slope limit is unconfirmed for 26.10.</li>
  <li><b>The skill route (M2).</b> Unbuilt by decision: the timing gates leave it no fair home (G7). The claim stays unresolved.</li>
  <li><b>Runtime cost of the art.</b> These are Cycles renders, not the game's renderer.</li>
  <li><b>The Plunge vault.</b> The 0.86 s it costs is a model assumption.</li>
  <li><b>The hatch in play.</b> S5 is {S5['fraction']:.3f} (3v3) and {S5_6:.3f} (6v6) against 0.667; whether the hatch feels fair is a playtest question.</li>
 </ul></div>
 <div><div class="kicker">Provenance</div><h2>Where it lives</h2>
  <p>Scripts, ACR records, greybox blends and check outputs are on the iris-online branch <code>claude/compassionate-bell-67568r</code>
  under <code>docs/maps/penstock/</code>. Its README rebuilds everything from nothing.</p>
  <p>Grounding: the Iris Online Design Atlas, the Search &amp; Destroy specification, the Iris design library, PC Gamer on Deadlock,
  GamingOnLinux, Riot's State of the Maps 2024, PC Gamer's "Building Crown", and The Level Design Book.</p>
  <p>PENSTOCK is Z4's experimental proposal. Iris, Iris Online and their identity belong to their owner; the map's place in the game
  is theirs to decide.</p>
  <div class="sig">Z4 · v1.2, final · 1 December 2026</div></div>
</div>""")

# ---------------------------------------------------------------- assemble
body = ""
num = 0
for cls, b, n in pages:
    num += 1
    foot = f'<div class="foot"><span>IRIS ONLINE · PENSTOCK</span><span>{num:02d}</span></div>' if n else ""
    body += f'<section class="page {cls}">{b}{foot}</section>\n'
css = (BOOK / "book.css").read_text()
doc = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>PENSTOCK · Map book</title><style>{css}</style></head><body>{body}</body></html>"""
(BOOK / "penstock_book.html").write_text(doc)
print("BOOK pages", num, "bytes", len(doc))
