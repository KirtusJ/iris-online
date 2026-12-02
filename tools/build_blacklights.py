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

import blacklights_architecture as architecture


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
    return [round(x - 48, 5), round(34 - y, 5), round(z, 5)]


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
        for key, start in ((9001, (59.35,57,architecture.DECK+.10)), (9002, (45,46,0.10)),
                           (9004, (59.35,57,architecture.DECK+1.70))):
            entities[f"Entity_[{key}]"]["Components"]["Component_[1]"]["Transform Data"]["Translate"] = position(*start)
        spawn = entities["Entity_[9003]"]["Components"]["Component_[2]"]["m_template"]["PlayerSpawnable"]
        asset = reference("prefabs/blacklights/player.prefab", "prefabs/blacklights/player.network.spawnable")
        asset["assetId"]["subId"] = spawn["Spawnable"]["assetId"]["subId"]
        spawn["Spawnable"] = asset
        for key in (8500, 8510, 8511, 8512, 8520, 8521, 8522):
            self.copy(key, self.templates[f"Entity_[{key}]"]["Name"], key)
        self.presentation(camera)
        architecture.build(self)
        order = self.level["ContainerEntity"]["Components"]["Component_[3]"]
        order["Child Entity Order"] = [key for key,item in entities.items()
            if item["Components"]["Component_[1]"]["Parent Entity"] == "ContainerEntity"]

    def tower(self, label, x, y, doors):
        radius, flat, thick = architecture.TOWER_RADIUS, 3.18, .38
        def face(side, a, b, bot, top, part, mat="blacklights_wall", solid=True):
            along_y=side in ("west","east")
            side_offset=radius*(-1 if side in ("north","west") else 1)
            mid=(a+b)/2
            self.box(f"{label} {part} {side}",x+(side_offset if along_y else mid),
                     y+(mid if along_y else side_offset),(bot+top)/2,
                     thick if along_y else b-a,b-a if along_y else thick,top-bot,mat,solid=solid)
        for side in ("north","east","south","west"):
            for level,base,floor,top in (("lower",0,0,architecture.DECK-architecture.SLAB),
                                         ("upper",architecture.DECK-architecture.SLAB,architecture.DECK,architecture.DECK+4.65)):
                width=architecture.HALL_WIDTH
                if side not in doors:
                    face(side,-flat,flat,base,top,level+" shell")
                    continue
                center=.38 if side in ("east","north") else -.38
                a,b=center-width/2,center+width/2
                face(side,-flat,a,base,top,level+" jamb A")
                face(side,b,flat,base,top,level+" jamb B")
                soffit=floor+architecture.HOP_HEADROOM
                face(side,a,b,soffit,top,level+" lintel")
                # A short light inside the intrados marks the opening from both directions.
                face(side,a+.12,b-.12,soffit-.021,soffit,level+" portal light",
                     "blacklights_uv" if level=="lower" else "ice",False)
        for sx in (-1,1):
            for sy in (-1,1):
                self.box(f"{label} chamfer {sx} {sy}",x+sx*(radius+flat)/2,y+sy*(radius+flat)/2,(architecture.DECK+4.65)/2,
                         (radius-flat)*math.sqrt(2)+.22,thick,architecture.DECK+4.65,"ink",[0,0,45*sx*sy])
        cx,cy=architecture.shaft_center(x,y,doors)
        self.box(label+" descent shelf",cx-.98,cy+.35,architecture.DECK*.49,.75,1.32,.20,"slate")
        self.box(label+" shaft lip",cx,cy+1.48,architecture.DECK-.03,2.72,.07,.11,"cobalt",solid=False)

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
        # The free arm counterbalances the Tune hand through a stride or landing.
        free=self.copy(9001,"Runner arm")
        tr=free["Components"]["Component_[1]"]
        tr["Parent Entity"],tr["Transform Data"]=anchor["Components"]["Component_[1]"]["Parent Entity"],{"Translate":[-.11,.16,-.14],"UniformScale":.4}
        children=[]
        for name,xyz,size,mat in (
                ("sleeve",(0,-.105,-.05),(.105,.22,.096),"blacklights_wall"),
                ("wrist",(0,-.02,-.012),(.095,.045,.079),"gunmetal"),
                ("palm",(0,.026,0),(.088,.096,.058),"slate"),
                ("fingers",(.009,.074,-.01),(.071,.051,.045),"slate"),
                ("thumb",(.045,.035,-.02),(.024,.058,.036),"gunmetal")):
            self.box("Runner "+name,24,17,0,*size,mat,solid=False)
            part=self.level["Entities"][f"Entity_[{self.next_id-1}]"]
            t=part["Components"]["Component_[1]"]
            t["Parent Entity"],t["Transform Data"]=free["Id"],{"Translate":list(xyz)}
            children.append(part["Id"])
        free["Components"]["Component_[2]"]={"$type":"EditorEntitySortComponent","Id":2,"Child Entity Order":children}
        camera["Component_[12]"]["Child Entity Order"].append(free["Id"])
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

    def switchback(self,name,span):
        x0,x1,y0,y1=span
        width=(x1-x0)/2
        count=20
        run=(y1-y0-1.6)/count
        rise=architecture.DECK/(2*count)
        for flight in range(2):
            for i in range(count):
                cy=y0+(i+.5 if flight==0 else count-i-.5)*run
                top=(flight*count+i+1)*rise
                self.box(f"{name} flight {flight+1} tread {i+1:02}",x0+(flight+.5)*width,
                         cy,top-.12,width,run+.001,.24,"slate" if i%5==0 else "blacklights_deck")
        self.rect(name+" half landing",x0,x1,y1-1.6,y1,architecture.DECK/2-.24,architecture.DECK/2,"ink")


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

