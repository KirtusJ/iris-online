"""Export PENSTOCK's plan (top faces of collision geometry) for the tactical map.

    blender -b FILE.blend --python export_plan.py -- OUT.json

Floors and cover: upward faces (normal z > 0.9) with their height. Walls and rails: footprints (all faces
projected). Gameplay markers: plant volumes, spawns, callouts, anchors.
"""
import json
import sys

import bpy

out = sys.argv[sys.argv.index("--") + 1]
scene = bpy.context.scene
data = {"floors": [], "walls": [], "covers": [], "plants": {}, "spawns": [], "callouts": [], "variant_6v6": []}


def faces(obj, upward_only):
    mw = obj.matrix_world
    res = []
    for p in obj.data.polygons:
        n = (mw.to_3x3() @ p.normal).normalized()
        if upward_only and n.z < 0.9:
            continue
        pts = [mw @ obj.data.vertices[i].co for i in p.vertices]
        z = sum(v.z for v in pts) / len(pts)
        res.append({"z": round(z, 2), "zr": [round(min(v.z for v in pts), 2), round(max(v.z for v in pts), 2)],
                    "pts": [[round(v.x, 2), round(v.y, 2), round(v.z, 2)] for v in pts]})
    return res


for cname, tag in (("COLLISION", "base"), ("VARIANT_3v3", "3v3"), ("VARIANT_6v6", "6v6")):
    for obj in bpy.data.collections[cname].all_objects:
        if obj.type != "MESH":
            continue
        kind = obj.get("iris_kind", "wall")
        entry_up = faces(obj, True)
        for f in entry_up:
            f["name"] = obj.name
            f["variant"] = tag
            if kind == "floor":
                data["floors"].append(f)
            elif kind == "cover":
                data["covers"].append(f)
            elif kind in ("wall", "rail"):
                f["kind"] = kind
                data["walls"].append(f)
for o in bpy.data.collections["GAMEPLAY"].all_objects:
    k = o.get("iris_kind")
    if k == "plant":
        data["plants"][o["site"]] = list(o["bounds"])
    elif k in ("spawn_attack", "spawn_defense"):
        data["spawns"].append({"team": k.split("_")[1], "xy": [round(o.location.x, 2), round(o.location.y, 2)],
                               "z": round(o.location.z, 2)})
    elif k == "callout":
        data["callouts"].append({"label": o["label"], "xy": [round(o.location.x, 2), round(o.location.y, 2)],
                                 "z": round(o.location.z, 2)})
with open(out, "w") as fh:
    json.dump(data, fh)
print("PLAN", out, {k: len(v) for k, v in data.items()})
