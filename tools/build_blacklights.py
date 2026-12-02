"""Build the native O3DE Blacklights greyroom in the Map Book's NW-origin metres."""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import uuid

ROOT = Path(__file__).resolve().parents[1]
LEVEL = ROOT / "Levels/Blacklights/Blacklights.prefab"
PLAYER = ROOT / "Prefabs/Blacklights/Player.prefab"


def reference(path, product):
    guid = uuid.UUID(bytes=hashlib.sha1(path.lower().encode()).digest()[:16], version=5)
    return {"assetId": {"guid": "{" + str(guid).upper() + "}"}, "assetHint": product}


def position(x, y, z):
    return [round(x - 24, 5), round(17 - y, 5), round(z, 5)]


def subtract_deck(holes):
    """Merge identical free spans in adjacent strips. Shafts stay physically open."""
    pending = {}
    ys = sorted({1, 33, *(y for _, _, a, b in holes for y in (a, b))})
    for ya, yb in zip(ys, ys[1:]):
        cuts = sorted((a, b) for a, b, c, d in holes if c < yb and d > ya)
        free = []
        left = 1
        for lo, hi in cuts + [(47, 47)]:
            if left < lo:
                free.append((left, lo))
            left = max(left, hi)
        for span in list(pending):
            if span not in free:
                yield (*span, pending.pop(span), ya)
        for span in free:
            pending.setdefault(span, ya)
    for span, start in pending.items():
        yield (*span, start, 33)


class Level:
    def __init__(self, court):
        self.templates = court["Entities"]
        self.level = {"ContainerEntity": copy.deepcopy(court["ContainerEntity"]), "Entities": {}}
        self.level["ContainerEntity"]["Name"] = "Blacklights"
        self.next_id = 30000

    def copy(self, template, name, key=None):
        item = copy.deepcopy(self.templates[f"Entity_[{template}]"])
        key = key or self.next_id
        self.next_id = max(key + 1, self.next_id)
        item["Id"], item["Name"] = f"Entity_[{key}]", name
        self.level["Entities"][item["Id"]] = item
        return item

    def box(self, name, x, y, z, width, depth, height, material, rotate=None, solid=True):
        dims = [round(k, 5) for k in (width, depth, height)]
        assert min(dims) > 0, name
        transform = {"Translate": position(x, y, z)}
        if rotate:
            transform["Rotate"] = rotate
        if solid:
            parent = self.copy(1005, name)
            components = parent["Components"]
            components["Component_[1]"]["Transform Data"] = transform
            components["Component_[3]"]["ShapeConfiguration"]["Box"]["Configuration"] = dims
            mesh = self.copy(1006, name + " surface")
            components["Component_[4]"]["Child Entity Order"] = [mesh["Id"]]
            mesh["Components"]["Component_[1]"]["Parent Entity"] = parent["Id"]
        else:
            mesh = self.copy(14005, name)
            mesh["Components"]["Component_[1]"]["Transform Data"] = transform
        mesh["Components"]["Component_[2]"]["NonUniformScale"] = dims
        mats = mesh["Components"]["Component_[4]"]["Controller"]["Configuration"]["materials"]
        mats["{}"]["MaterialAsset"] = reference(f"materials/{material}.material", f"materials/{material}.azmaterial")

    def rect(self, name, x0, x1, y0, y1, bottom, top, material, **kwargs):
        self.box(name, (x0+x1)/2, (y0+y1)/2, (bottom+top)/2,
                 x1-x0, y1-y0, top-bottom, material, **kwargs)

    def fit_out(self):
        for key, name in ((1001, "Key light"), (1002, "Ambient fill"), (14001, "Starless sky"),
                          (9004, "Blacklights camera"), (9003, "Arcade spawner"),
                          (9001, "Overgrid arrival"), (9002, "Labyrinth arrival")):
            self.copy(key, name, key)
        entities = self.level["Entities"]
        camera = entities["Entity_[9004]"]["Components"]
        del camera["Component_[12]"]
        for key, start in ((9001, (30.5,31,5.10)), (9002, (21,25,0.10)),
                           (9004, (30.5,31,6.7))):
            entities[f"Entity_[{key}]"]["Components"]["Component_[1]"]["Transform Data"]["Translate"] = position(*start)
        spawn = entities["Entity_[9003]"]["Components"]["Component_[2]"]["m_template"]["PlayerSpawnable"]
        asset = reference("prefabs/blacklights/player.prefab", "prefabs/blacklights/player.network.spawnable")
        asset["assetId"]["subId"] = spawn["Spawnable"]["assetId"]["subId"]
        spawn["Spawnable"] = asset
        for key in (8500, 8510, 8511, 8512, 8520, 8521, 8522):
            self.copy(key, self.templates[f"Entity_[{key}]"]["Name"], key)
        self.rect("Labyrinth foundation", 0,48,0,34,-.55,0,"blacklights_lower")
        self.rect("Upper darkness", 0,48,0,34,13.5,13.75,"graphite")
        for name,x0,x1,y0,y1 in (("north",0,48,0,1),("south",0,48,33,34),
                                  ("west",0,1,1,33),("east",47,48,1,33)):
            self.rect(name+" perimeter",x0,x1,y0,y1,0,13.5,"graphite")
        holes = [(11,37,7,27),(1.3,4.3,1.3,4.3),(1.3,4.3,29.7,32.7),
                 (43.7,46.7,29.7,32.7),(3,6,7,10),(25,28,30.5,33),(39,47,1,9),
                 (15,18,5.5,7),(37,38.5,22,24.5),(34,36,27,29),(10,11,22,24.5)]
        for i, span in enumerate(subtract_deck(holes), 1):
            self.rect(f"Overgrid deck {i:02}", *span,4.70,5,"blacklights_deck")
        self.rect("Open bridge",29,32,7,27,4.70,5,"ink")
        for x in (29.08,31.92):
            self.rect(f"Bridge edge {x}",x-.03,x+.03,7,27,5.002,5.008,"ice",solid=False)
        self.rect("High bridge",18,32,10.35,11.65,8.70,9,"slate")
        for side, y in (("north",10.27),("south",11.73)):
            self.box(side+" bridge sill",25,y,9.73,14,.16,1.46,"ink")
            self.box(side+" bridge header",25,y,11.0,14,.16,.26,"graphite")
            for x in (18.08,22.7,27.3,31.92):
                self.box(f"{side} mullion {x}",x,y,10.65,.09,.16,.46,"ink")
        self.rect("Bridge canopy",18,32,10.19,11.81,11.06,11.28,"graphite")
        for side, x, angle in (("West",12,-1),("East",38,1)):
            # Angle is about world Y. At both ends the top face meets deck height.
            theta = math.atan2(4,12)
            self.box(side+" bridge approach",x-angle*.12*math.sin(theta),11,7-.12*math.cos(theta),
                     math.hypot(12,4),1.30,.24,"slate",[0,angle*math.degrees(theta),0])
        walls = [("N1",11.5,14.5,6.55,7,2.4),("N2",20,25.5,6.55,7,2.8),
                 ("S1",13,18,27,27.45,2.2),("S2",23.5,27,27,27.45,2.8),
                 ("W1",10.55,11,12.8,15,2.5),("E1",37,37.45,13,15,2.5)]
        for label,x0,x1,y0,y1,h in walls:
            self.rect("Overgrid "+label,x0,x1,y0,y1,5,5+h,"blacklights_wall")
            self.rect(label+" headcap",x0-.012,x1+.012,y0-.012,y1+.012,5+h-.06,5+h+.005,"slate",solid=False)
        for label,x0,x1,y0,y1 in [
            ("north booths",9,16,6.6,7),("north bar",22.5,28,6.6,7),
            ("east return",36.8,37.2,7,13),("east booths",36.8,37.2,20,25.5),
            ("south greenroom",7,15,27,27.4),("catwalk blind",23,30,29,29.4),
            ("west return",10.8,11.2,9,14),("west booths",10.8,11.2,19,23),
            ("court north fin",17,17.45,8.5,13),("court east fin",28.7,33.2,19,19.45),
            ("court west fin",14,18.3,20.5,20.95),("court south fin",25.5,26,21.5,25)]:
            self.rect(label,x0,x1,y0,y1,0,2.25,"blacklights_wall")
            self.rect(label+" ultraviolet seam",x0-.014,x1+.014,y0-.014,y1+.014,
                      .62,.665,"blacklights_uv",solid=False)
        self.switchback("Northwest stairs",3,7,3)
        self.switchback("Catwalk stairs",25,30.5,2.5)
        for i in range(29):
            t = i * (1.75*math.pi/28)
            x, y = 43+2.75*math.cos(t), 5+2.75*math.sin(t)
            top = 5*(i+1)/29
            self.box(f"Spiral tread {i+1:02}",x,y,top-.11,1.4,.72,.22,
                     "blacklights_deck" if i%4 else "slate",[0,0,-math.degrees(t)])
        self.rect("Spiral exit landing",44.3,47.05,1,3.19,4.75,5,"blacklights_deck")
        for label,x,y in (("J1",2.8,2.8),("J2",2.8,31.2),("J3",45.2,31.2)):
            self.box(label+" shaft lip",x,y+1.44,4.72,2.6,.08,.16,"cobalt",solid=False)
            self.box(label+" shaft catch",x-.95,y+.45,2.45,.73,1.15,.20,"slate")
        # Landmarks are walkable; traversal abilities are introduced independently.
        for name,x,y,z,mat in (("Gate threshold",24,17,0,"violet"),("Gate return",22,30,5,"violet"),
                                ("Faith plate",8,17,5,"ice"),("Leap receiver",40,17,5,"ice"),
                                ("Catwalk Band",24,31.5,0,"signal")):
            self.box(name,x,y,z+.012,1.55,1.55,.024,mat,[0,0,45],False)
        for i in range(8):
            x=12.6+i*3.3
            self.box(f"North deck pulse {i+1}",x,2.2,5.012,.68,.06,.02,"cobalt",solid=False)
        for i, (x,y) in enumerate(((3,17),(8,4),(18,30),(42,26),(44,17),(32,4))):
            self.box(f"Lower path lamp {i+1}",x,y,.012,1.3,.08,.018,"blacklights_uv",solid=False)
        order = self.level["ContainerEntity"]["Components"]["Component_[3]"]
        order["Child Entity Order"] = [key for key,item in entities.items()
            if item["Components"]["Component_[1]"]["Parent Entity"] == "ContainerEntity"]

    def switchback(self, name, x, y, depth):
        # Two flights. Clear approach at the near end of the first flight and
        # an upper landing at the near end of the second. Tracks meet on a landing.
        for i in range(10):
            for flight in range(2):
                run = (depth-.72)/10
                cy = y + (i+.5 if flight == 0 else 9.5-i)*run
                top = (flight*10 + i + 1)*.25
                self.box(f"{name} flight {flight+1} tread {i+1:02}",x+.75+flight*1.5,
                         cy,top-.13,1.50,run,.26,"slate" if i%3==2 else "blacklights_deck")
        self.rect(name+" half landing",x,x+3,y+depth-.72,y+depth,2.24,2.5,"ink")


def products():
    court = json.loads((ROOT/"Levels/CourtSession/CourtSession.prefab").read_text())
    scene = Level(court)
    scene.fit_out()
    player = json.loads((ROOT/"Prefabs/Player.prefab").read_text())
    avatar, = player["Entities"].values()
    avatar["Name"] = "Blacklights participant"
    script = avatar["Components"]["Component_[10]"]
    asset = reference("scripts/blacklights.lua","scripts/blacklights.luac")
    asset["assetId"]["subId"] = 1
    script["ScriptComponent"]["Script"] = script["ScriptAsset"] = asset
    return [(LEVEL,scene.level),(PLAYER,player)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify the committed native prefabs")
    args = parser.parse_args()
    for path, obj in products():
        if args.check:
            if json.loads(path.read_text()) != obj:
                raise SystemExit(f"Regenerate {path}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(obj,indent=2)+"\n",encoding="utf-8")

