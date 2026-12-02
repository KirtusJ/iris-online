"""Build the native O3DE Blacklights greyroom in the Map Book's NW-origin metres."""
import argparse
import base64
import copy
import hashlib
import json
import math
from pathlib import Path
import struct
import uuid
import zlib

ROOT = Path(__file__).resolve().parents[1]
LEVEL = ROOT / "Levels/Blacklights/Blacklights.prefab"
PLAYER = ROOT / "Prefabs/Blacklights/Player.prefab"


def target_model():
    """Two concentric outlines in glTF's X/Y plane. Y becomes engine height."""
    pos, normals, uv, indices = [], [], [], []
    for h, outer, thickness in ((1.58,.15,.026),(1.12,.20,.033)):
        start = len(pos)
        for i in range(32):
            a = 2*math.pi*i/32
            for radius in (outer,outer-thickness):
                pos.append((radius*math.cos(a),h+radius*math.sin(a),0))
                normals.append((0,0,1))
                uv.append((.5+.5*math.cos(a),.5+.5*math.sin(a)))
            a, b = start+2*i, start+2*((i+1)%32)
            indices.extend((a,b,a+1,b,b+1,a+1))
    data = bytearray()
    views, accessors = [], []
    for rows, fmt, kind, component in ((pos,"3f","VEC3",5126),(normals,"3f","VEC3",5126),
                                        (uv,"2f","VEC2",5126),([(i,) for i in indices],"H","SCALAR",5123)):
        begin = len(data)
        for row in rows:
            data.extend(struct.pack("<"+fmt,*row))
        views.append({"buffer":0,"byteOffset":begin,"byteLength":len(data)-begin})
        acc={"bufferView":len(views)-1,"componentType":component,"count":len(rows),"type":kind}
        if rows is pos:
            acc.update(min=[min(v[i] for v in rows) for i in range(3)],max=[max(v[i] for v in rows) for i in range(3)])
        accessors.append(acc)
    return {"asset":{"version":"2.0"},"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"name":"TuneTargets","mesh":0}],
            "meshes":[{"name":"tunetargets","primitives":[{"attributes":{"POSITION":0,"NORMAL":1,"TEXCOORD_0":2},"indices":3,"material":0}]}],
            "materials":[{"name":"Tune","doubleSided":True}],"buffers":[{"byteLength":len(data),
                "uri":"data:application/octet-stream;base64,"+base64.b64encode(data).decode()}],
            "bufferViews":views,"accessors":accessors}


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
        self.presentation(camera)
        self.rect("Labyrinth foundation", 0,48,0,34,-.55,0,"blacklights_lower")
        self.rect("Upper darkness", 0,48,0,34,13.5,13.75,"graphite")
        for name,x0,x1,y0,y1 in (("north",0,48,0,1),("south",0,48,33,34),
                                  ("west",0,1,1,33),("east",47,48,1,33)):
            self.rect(name+" perimeter",x0,x1,y0,y1,0,13.5,"graphite")
        # Recessed-looking acoustic fins give the black perimeter parallax.
        # Bands stop above eye height and the stone faces remain traversable.
        for side, wall_y in (("North",1.018),("South",32.982)):
            for i in range(12):
                x=2.9+i*3.8
                self.box(f"{side} acoustic panel {i+1}",x,wall_y,7.6,3.62,.045,5.05,
                         "blacklights_wall",solid=False)
                if i%3==1:
                    self.box(f"{side} register {i}",x,wall_y+(.033 if side=="North" else -.033),
                             7.0,.74,.025,.055,"cobalt",solid=False)
        for x in (1.03,46.97):
            for i in range(7):
                self.box(f"Wing panel {x} {i}",x,3.3+i*4.5,7.3,.055,4.29,4.4,
                         "blacklights_wall",solid=False)
        holes = [(11,37,7,27),(1.3,4.3,1.3,4.3),(1.3,4.3,29.7,32.7),
                 (43.7,46.7,29.7,32.7),(3,6,7,10),(25,28,30.5,33),(39,47,1,9),
                 (15,18,5.5,7),(37,38.5,22,24.5),(34,36,27,29),(10,11,22,24.5)]
        for i, span in enumerate(subtract_deck(holes), 1):
            self.rect(f"Overgrid deck {i:02}", *span,4.70,5,"blacklights_deck")
        self.rect("Open bridge",29,32,7,27,4.70,5,"ink")
        for y in (7.12,26.88):
            for x in (29.47,31.53):
                self.box(f"Bridge threshold {x} {y}",x,y,5.011,.53,.08,.016,"ice",solid=False)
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
        for i in range(5):
            self.box(f"North ascent recessed ledge {i+1}",16.5+(.5 if i%2 else -.5),
                     10.4-i*.9,.74+i*.87-.12,1.45,.88,.24,"slate")
        slope = math.atan2(3.75,5.7)
        self.box("South inclined foundation",35,23.55,1.875-.14*math.cos(slope),1.65,
                 math.hypot(3.75,5.7),.28,"blacklights_wall",[-math.degrees(slope),0,0])
        self.box("South catch",35,27.35,4.40,1.72,1.05,.22,"slate")
        self.box("East grapple landing",37.65,23.5,4.12,1.45,2.1,.25,"ink")
        self.box("East anchor sill",38.55,23.3,5.55,.35,1.3,.26,"cobalt")
        self.box("West underledge transfer",10.7,23.2,3.55,1.25,1.75,.28,"slate")
        self.box("West anchor sill",10.1,23.8,3.28,.36,1.0,.23,"cobalt")
        self.rect("Catwalk north wall",14.5,24.4,30.1,30.38,0,3.15,"blacklights_wall")
        self.rect("Catwalk south wall",14.5,24.4,32.62,32.9,0,3.15,"blacklights_wall")
        self.rect("Catwalk soffit",14.5,24.4,30.1,32.9,3.15,3.34,"graphite")
        for i in range(5):
            self.box(f"Catwalk strip {i+1}",15.2+2*i,30.39,1.04,.57,.023,.042,
                     "blacklights_uv" if i<4 else "signal",solid=False)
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

    def presentation(self, camera):
        # One camera and a pool of depth-tested peer markers per local renderer.
        anchor = self.copy(9001,"Tune hand")
        transform = anchor["Components"]["Component_[1]"]
        transform["Parent Entity"] = "Entity_[9004]"
        transform["Transform Data"] = {"Translate":[.082,.19,-.0728],"Rotate":[-8,4,-12],"UniformScale":.4}
        camera["Component_[12]"] = {"$type":"EditorEntitySortComponent","Id":12,"Child Entity Order":[anchor["Id"]]}
        parts = []
        for name,xyz,size,mat in (
                ("Cuff",(0,-.10,-.033),(.104,.18,.10),"blacklights_wall"),
                ("Band",(0,-.024,-.02),(.112,.035,.104),"ink"),
                ("Hand",(0,.034,0),(.088,.105,.067),"gunmetal"),
                ("Forefinger",(-.023,.109,.012),(.030,.073,.033),"slate"),
                ("Folded fingers",(.023,.087,-.008),(.049,.050,.042),"gunmetal")):
            self.box("Tune "+name,24,17,0,*size,mat,solid=False)
            part=self.level["Entities"][f"Entity_[{self.next_id-1}]"]
            t=part["Components"]["Component_[1]"]
            t["Parent Entity"],t["Transform Data"] = anchor["Id"],{"Translate":list(xyz)}
            parts.append(part["Id"])
        anchor["Components"]["Component_[2]"]={"$type":"EditorEntitySortComponent","Id":2,"Child Entity Order":parts}
        camera["Component_[2]"]["Controller"]["Configuration"]["Near Clip Plane Distance"] = .035
        self.box("Aim reference",24,17,0,.0014,.0004,.0014,"ice",solid=False)
        mark=self.level["Entities"][f"Entity_[{self.next_id-1}]"]
        aim=mark["Components"]["Component_[1]"]
        aim["Parent Entity"],aim["Transform Data"]="Entity_[9004]",{"Translate":[0,.23,0]}
        camera["Component_[12]"]["Child Entity Order"].append(mark["Id"])
        for i in range(1,6):
            mesh = self.copy(14005,f"Tune marker {i}")
            comps = mesh["Components"]
            comps["Component_[1]"]["Transform Data"]={"Translate":[0,0,-100]}
            comps["Component_[2]"]["NonUniformScale"]=[1,1,1]
            model = reference("objects/tunetargets.gltf","objects/tunetargets.gltf.azmodel")
            model["assetId"]["subId"]=0x10000000 | (zlib.crc32(b"tunetargets") & 0xffffff)
            comps["Component_[3]"]["Controller"]["Configuration"]["ModelAsset"]=model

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
    manifest={"values":[{"$type":"{07B356B7-3635-40B5-878A-FAC4EFD5AD86} MeshGroup",
        "name":"tunetargets","id":"{2E1A9E40-61AE-49AD-B838-A1338286B7FE}",
        "nodeSelectionList":{"selectedNodes":["TuneTargets"]}}]}
    return [(LEVEL,scene.level),(PLAYER,player),(ROOT/"Objects/tunetargets.gltf",target_model()),
            (ROOT/"Objects/tunetargets.gltf.assetinfo",manifest)]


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

