"""Turn a scratch project's CourtSession level into PENSTOCK: remove the court's colliders and meshes, add one static
PhysX triangle-mesh collider cooked from penstock_collision.gltf, and move the spawns onto the map.

    python3 o3de_level.py PROJECT SUBID [MARKERS_JSON]

SUBID is the product sub-id of the cooked PhysX mesh (read from the Asset Processor database after a first pass).
Scratch projects only; the repository's level is never touched.
"""
import hashlib
import json
import sys
import uuid
from pathlib import Path

project, subid = Path(sys.argv[1]), int(sys.argv[2])
markers = json.load(open(sys.argv[3])) if len(sys.argv) > 3 else None
path = project / "Levels/CourtSession/CourtSession.prefab"
p = json.loads(path.read_text())
ents = p["Entities"]


def parent(e):
    for c in e["Components"].values():
        if "TransformComponent" in c.get("$type", ""):
            return c.get("Parent Entity")


def has(e, t):
    return any(t in c.get("$type", "") for c in e["Components"].values())


doomed = {k for k, e in ents.items() if has(e, "EditorColliderComponent") or has(e, "EditorStaticRigidBodyComponent")}
changed = True
while changed:
    changed = False
    for k, e in ents.items():
        if k not in doomed and parent(e) in doomed:
            doomed.add(k)
            changed = True
for k in doomed:
    del ents[k]
source = "objects/penstock/penstock_collision.gltf"
guid = uuid.UUID(bytes=hashlib.sha1(source.lower().encode()).digest()[:16], version=5)
ents["Entity_[7001]"] = {
    "Id": "Entity_[7001]", "Name": "PENSTOCK collision",
    "Components": {
        "Component_[1]": {"$type": "{27F1E1A1-8D9D-4C3B-BD3A-AFB9762449C0} TransformComponent", "Id": 1,
                          "Parent Entity": "ContainerEntity", "Transform Data": {"Translate": [0, 0, 0]}},
        "Component_[2]": {"$type": "EditorStaticRigidBodyComponent", "Id": 2},
        "Component_[3]": {"$type": "EditorMeshColliderComponent", "Id": 3,
                          "ShapeConfiguration": {"PhysicsAsset": {"Asset": {
                              "assetId": {"guid": "{" + str(guid).upper() + "}", "subId": subid},
                              "assetHint": "objects/penstock/penstock_collision.gltf.pxmesh"}}}},
    }}
order = p["ContainerEntity"]["Components"]
for c in order.values():
    if c.get("$type") == "EditorEntitySortComponent":
        c["Child Entity Order"] = [x for x in c.get("Child Entity Order", []) if x not in doomed] + ["Entity_[7001]"]
if markers:
    atk = next(s["p"] for s in markers["spawns"] if s["team"] == "attack")
    dfn = next(s["p"] for s in markers["spawns"] if s["team"] == "defense")
    for k, e in ents.items():
        if e["Name"] in ("West spawn", "East spawn"):
            pt = atk if e["Name"] == "West spawn" else dfn
            for c in e["Components"].values():
                if "TransformComponent" in c.get("$type", ""):
                    c.setdefault("Transform Data", {})["Translate"] = [pt[0], pt[1], pt[2] + 0.1]
path.write_text(json.dumps(p, indent=4))
print("LEVEL", path, "removed", len(doomed), "entities; collider guid", guid, "subId", subid)
