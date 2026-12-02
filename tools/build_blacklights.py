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
# Keep the original bridge/flight survey origin. The enlarged shell extends
# 24 metres west/east and 17 north/south beyond the first 48 x 34 m study.
X_MIN, X_MAX, Y_MIN, Y_MAX = -24, 72, -17, 51
TOWERS = (("J1",-18.5,-11.5,("east","south")),
          ("J2",-18.5,45.5,("east","north")),
          ("J3",66.5,45.5,("west","north")))
CLEAVES = [
    (-9,-5,8,19),(-11,-7,17,24), (14,27,-7,-4),(24,32,-5,-2),
    (48,52,12,25),(50,56,23,26), (11,22,37,40),(20,28,39,42),
]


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
    ys = sorted({Y_MIN+1, Y_MAX-1, *(y for _, _, a, b in holes for y in (a, b))})
    for ya, yb in zip(ys, ys[1:]):
        cuts = sorted((a, b) for a, b, c, d in holes if c < yb and d > ya)
        free = []
        left = X_MIN+1
        for lo, hi in cuts + [(X_MAX-1, X_MAX-1)]:
            if left < lo:
                free.append((left, lo))
            left = max(left, hi)
        for span in list(pending):
            if span not in free:
                yield (*span, pending.pop(span), ya)
        for span in free:
            pending.setdefault(span, ya)
    for span, start in pending.items():
        yield (*span, start, Y_MAX-1)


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
        self.rect("Labyrinth foundation", X_MIN,X_MAX,Y_MIN,Y_MAX,-.55,0,"blacklights_lower")
        self.rect("Upper darkness", X_MIN,X_MAX,Y_MIN,Y_MAX,13.5,13.75,"graphite")
        for name,x0,x1,y0,y1 in (("north",-24,72,-17,-16),("south",-24,72,50,51),
                                  ("west",-24,-23,-16,50),("east",71,72,-16,50)):
            self.rect(name+" perimeter",x0,x1,y0,y1,0,13.5,"graphite")
        # Recessed-looking acoustic fins give the black perimeter parallax.
        # Bands stop above eye height and the stone faces remain traversable.
        for side, wall_y in (("North",-15.982),("South",49.982)):
            for i in range(24):
                x=-21.6+i*3.9
                self.box(f"{side} acoustic panel {i+1}",x,wall_y,7.6,3.62,.045,5.05,
                         "blacklights_wall",solid=False)
                if i%3==1:
                    self.box(f"{side} register {i}",x,wall_y+(.033 if side=="North" else -.033),
                             7.0,.74,.025,.055,"cobalt",solid=False)
        for x in (-22.97,70.97):
            for i in range(14):
                self.box(f"Wing panel {x} {i}",x,-13+i*4.6,7.3,.055,4.29,4.4,
                         "blacklights_wall",solid=False)
        holes = [(11,37,7,27),(-12,-9,-4,-1),(25,28,30.5,33),(61,69,-13,-5),
                 (15,18,5.5,7),(37,38.5,22,24.5),(34,36,27,29),(10,11,22,24.5),
                 *CLEAVES, *((x-1.45,x+1.45,y-1.45,y+1.45) for _,x,y,_ in TOWERS)]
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
        self.switchback("Northwest stairs",-12,-4,3)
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
            x, y = 65+2.75*math.cos(t), -9+2.75*math.sin(t)
            top = 5*(i+1)/29
            self.box(f"Spiral tread {i+1:02}",x,y,top-.11,1.4,.72,.22,
                     "blacklights_deck" if i%4 else "slate",[0,0,-math.degrees(t)])
        self.rect("Spiral exit landing",66.3,69.05,-13,-10.81,4.75,5,"blacklights_deck")
        for label,x,y,doors in TOWERS:
            self.tower(label,x,y,doors)
        self.galleries()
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

    def tower(self, label, x, y, doors):
        radius, flat, thick = 3.2, 2.32, .38
        def face(side, a, b, bot, top, part, mat="blacklights_wall", solid=True):
            along_y=side in ("west","east")
            side_offset=radius*(-1 if side in ("north","west") else 1)
            mid=(a+b)/2
            self.box(f"{label} {part} {side}",x+(side_offset if along_y else mid),
                     y+(mid if along_y else side_offset),(bot+top)/2,
                     thick if along_y else b-a,b-a if along_y else thick,top-bot,mat,solid=solid)
        for side in ("north","east","south","west"):
            for level,base,top,openings,width,height in (
                    ("lower",0,4.72,doors,1.55,2.18),("upper",4.70,7.62,doors[:1],1.85,2.19)):
                if side not in openings:
                    face(side,-flat,flat,base,top,level+" shell")
                    continue
                center=.38 if side in ("east","north") else -.38
                a,b=center-width/2,center+width/2
                face(side,-flat,a,base,top,level+" jamb A")
                face(side,b,flat,base,top,level+" jamb B")
                face(side,a,b,base+height,top,level+" lintel")
                # A short light inside the intrados marks the opening from both directions.
                face(side,a+.12,b-.12,base+height-.021,base+height,level+" portal light",
                     "blacklights_uv" if level=="lower" else "ice",False)
        for sx in (-1,1):
            for sy in (-1,1):
                self.box(f"{label} chamfer {sx} {sy}",x+sx*(radius+flat)/2,y+sy*(radius+flat)/2,3.81,
                         (radius-flat)*math.sqrt(2)+.22,thick,7.62,"ink",[0,0,45*sx*sy])
        self.box(label+" descent shelf",x-.98,y+.35,2.45,.75,1.32,.20,"slate")
        self.box(label+" shaft lip",x,y+1.48,4.97,2.72,.07,.11,"cobalt",solid=False)

    def galleries(self):
        # Centre-lines, in metres. Each hall ends or bends before the next cross
        # passage. Different wall layouts on the two floors give a drop tactical value.
        upper = {
            "North cleave": [(-13,-8),(-3,-8),(-3,-3),(7,-3),(7,1)],
            "North nave": [(2,-12),(15,-12),(15,-10),(25,-10)],
            "Upper return": [(33,-12),(40,-12),(40,-6),(48,-6),(48,-2)],
            "North soundlock": [(49,-12),(55,-12),(55,-8),(59,-8)],
            "North apron": [(4,4),(11,4),(11,1),(20,1)],
            "Tuning fork": [(30,4),(39,4),(39,.5),(46,.5)],
            "West outer": [(-19,-5),(-19,3),(-15,3),(-15,12)],
            "West cleave": [(-17,17),(-17,25),(-13,25),(-13,31),(-6,31)],
            "West inner": [(2,2),(2,9),(-2,9),(-2,15)],
            "West elbow": [(3,20),(3,27),(7,27),(7,34)],
            "East fold": [(56,0),(56,7),(60,7),(60,15)],
            "East cleave": [(42,7),(47,7),(47,13)],
            "East outer": [(64,19),(64,29),(58,29),(58,35)],
            "East nave": [(43,28),(48,28),(48,33),(54,33)],
            "South organ": [(-12,38),(-3,38),(-3,43),(5,43)],
            "South gallery": [(6,46),(16,46),(16,43)],
            "South seam": [(30,44),(39,44),(39,39),(45,39)],
            "South hall": [(49,46),(58,46),(58,41),(63,41)],
            "South entry": [(30,34),(37,34),(37,31)],
        }
        lower = {
            "J1 receiving": [(-14,-14),(-6,-14),(-6,-10),(0,-10)],
            "North switch": [(-16,-6),(-16,1),(-12,1)],
            "North booths": [(-7,-6),(0,-6),(0,-2),(4,-2)],
            "Backline west": [(4,-13),(13,-13),(13,-10),(19,-10)],
            "Chorus": [(5,-6),(12,-6),(12,-2),(17,-2)],
            "North cut": [(21,-13),(27,-13),(27,-9),(33,-9)],
            "North inner": [(22,-5),(28,-5),(28,-1),(34,-1)],
            "North service": [(36,-13),(44,-13),(44,-8),(48,-8)],
            "North stacks": [(39,-4),(46,-4),(46,1),(51,1)],
            "Spiral wings": [(51,-14),(57,-14),(57,-9),(60,-9)],
            "Spiral approach": [(58,-3),(64,-3),(64,2),(68,2)],
            "West booth one": [(-20,6),(-16,6),(-16,12),(-12,12)],
            "West booth two": [(-8,3),(-3,3),(-3,7),(3,7)],
            "Bass passage": [(-20,16),(-20,23),(-15,23),(-15,28)],
            "Bass blind": [(-8,13),(-8,18),(-3,18),(-3,22)],
            "Bass return": [(3,12),(5,12),(5,18),(8,18)],
            "J2 approach": [(-20,31),(-16,31),(-16,37),(-12,37)],
            "West pocket": [(-9,26),(-6,26),(-6,32),(1,32)],
            "Stage return": [(0,23),(4,23),(4,28),(7,28)],
            "South greenrooms": [(-12,42),(-7,42),(-7,46),(0,46)],
            "South bank": [(-4,37),(3,37),(3,41),(9,41)],
            "South fold": [(9,46),(17,46),(17,42),(21,42)],
            "South inner": [(12,35),(19,35),(19,38),(25,38)],
            "South returns": [(26,47),(33,47),(33,43),(39,43)],
            "South service": [(31,34),(35,34),(35,38),(42,38)],
            "J3 lobby": [(44,46),(52,46),(52,41),(59,41)],
            "East pocket": [(47,33),(53,33),(53,37),(57,37)],
            "East link": [(61,31),(65,31),(65,37),(68,37)],
            "East aisle": [(42,25),(46,25),(46,29),(50,29)],
            "East racks": [(53,20),(58,20),(58,25),(63,25)],
            "East bend": [(63,10),(68,10),(68,18),(64,18)],
            "East fork": [(43,12),(47,12),(47,17),(51,17)],
            "East wash": [(51,4),(55,4),(55,10),(60,10)],
            "North court entry": [(13,3),(18,3),(18,5)],
            "Northeast booth": [(31,1),(35,1),(35,5)],
            "Southwest booth": [(7,32),(10,32),(10,35)],
        }
        for floor,paths,base in (("Overgrid",upper,5),("Labyrinth",lower,0)):
            for i,(name,points) in enumerate(paths.items()):
                h=(2.25,2.65,2.8)[i%3] if base else (2.30,3.25,2.7,2.45)[i%4]
                for j,((x1,y1),(x2,y2)) in enumerate(zip(points,points[1:])):
                    thick=.42 if base else .49
                    is_x=y1==y2
                    width=abs(x2-x1)+(0 if is_x else thick)
                    depth=abs(y2-y1)+(thick if is_x else 0)
                    cx,cy=(x1+x2)/2,(y1+y2)/2
                    label=f"{floor} {name} {j+1}"
                    self.box(label,cx,cy,base+h/2,width,depth,h,"blacklights_wall")
                    if j==1 or (not base and j==0):
                        self.box(label+" inlay",cx,cy,base+(.88 if base else .63),
                                 width+.014,depth+.014,.042,"cobalt" if base else "blacklights_uv",solid=False)
        # Short, roofed hallways framed by long approaches and alternative exits.
        for name,x0,x1,y0,y1,z in (("Overgrid north soundlock",50,55,-11.8,-8,7.65),
                ("Overgrid west portico",-18.8,-15,3.3,8,7.82),
                ("Overgrid south arcade",40,45,40,43.8,7.7),
                ("Lower bass soffit",-19.8,-16,18,22.7,3.18),
                ("Lower service soffit",36,41,-12.8,-9,3.06)):
            self.rect(name,x0,x1,y0,y1,z,z+.27,"graphite")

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

