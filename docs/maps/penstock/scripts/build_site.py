"""Assemble the PENSTOCK presentation page from the template, the plan, the judgment and the renders.

    python3 build_site.py OUT_DIR/out SITE_DIR
"""
import json
import subprocess
import sys
from pathlib import Path

out, site = Path(sys.argv[1]), Path(sys.argv[2])
here = Path(__file__).parent
(site / "img").mkdir(parents=True, exist_ok=True)
SHOTS = [
    ("hero_crown", "The surge tower at night: Crown on top, the Spiral winding up its side, the city on the cliffs.",
     "The surge tower. A · Crown sits on top; the Spiral winds up its outside."),
    ("crown_plant", "Standing in Crown's plant zone looking across the deck to the tower core and the city.",
     "A · Crown. The plant zone looks across open deck to the core; the Riser hatch is behind it."),
    ("jib", "Out on the Jib, a narrow girder running from the Gantry to the Crown's north edge.",
     "The Jib: the fast, exposed way to Crown, straight off the Gantry."),
    ("hall_gallery", "The Turbine Hall from the north gallery: generators ringed in violet, the Gantry ramp overhead.",
     "Turbine Hall from Gallery N. The Gantry ramp is a deliberate there-and-back."),
    ("hall_floor", "The Turbine Hall floor beside the south ramp, generators to the left.",
     "Hall floor. Three generators are the landmark and the juke pillars."),
    ("well", "B · Well: the turbine runner in a dim, wet, enclosed chamber.",
     "B · Well. Two attack entries, no overlook, the runner at its heart."),
    ("plunge", "Looking straight down the Plunge shaft to the pool, streaks of falling water converging.",
     "The Plunge. Leap from the Crown or the +8 landing; land in the pool outside the Well."),
    ("tailrace", "The Tailrace conduit, lit along its ceiling, puddles on the floor.",
     "The Tailrace: the low commitment route into the Well's back door."),
    ("intake", "From the reservoir: the Intake deck's trash racks, the hall behind and the tower's glow.",
     "The Intake: attack spawns behind the trash-rack screen."),
    ("overview", "The station from above: the hall, the tower and the yards, the city beyond.",
     "The station from above."),
    ("valve_pit", "The Valve Pit: falling water through the shaft's low opening into the catch pool, the Well's east door beyond.",
     "The catch pool. Every fast way down ends here."),
    ("ramp_cover", "From the Yard: the Ramp Cover deck with its valve house, the hood beyond, the Jib overhead.",
     "v1.1: the Ramp Cover. Drops from the Crown and the Jib land here, not at the Well's door."),
]
shots = []
for name, alt, cap in SHOTS:
    src = out / "final" / f"{name}.png"
    if not src.exists():
        print("MISSING", src)
        continue
    dst = site / "img" / f"{name}.jpg"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-q:v", "3", str(dst)], check=True)
    shots.append({"file": f"{name}.jpg", "alt": alt, "caption": cap})
html = (here / "site_template.html").read_text()
plan = (out / "plan.json").read_text()
judge = (out / "judgment.json").read_text()
for key, val in (("__PLAN__", plan), ("__JUDGE__", judge), ("__SHOTS__", json.dumps(shots))):
    html = html.replace(key, val.replace("</", "<\\/"))
(site / "index.html").write_text(html)
book = site.parent / "book" / "PENSTOCK_Map_Book.pdf"
if book.exists():
    (site / book.name).write_bytes(book.read_bytes())
print("SITE", site / "index.html", "bytes", len(html), "images", len(shots))
