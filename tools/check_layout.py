"""Check the authored O3DE prefab, including its actual collision and asset references."""
import argparse
import base64
import hashlib
import json
import math
import struct
from pathlib import Path
import uuid
import zlib
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(path.read_text())


def components(entity):
    return entity["Components"].values()


def one(entity, suffix):
    match, = (c for c in components(entity) if c["$type"].endswith(suffix))
    return match


def source_reference(reference, source, sub_id=0):
    digest = hashlib.sha1(source.lower().encode()).digest()[:16]
    assert uuid.UUID(reference["assetId"]["guid"]) == uuid.UUID(bytes=digest, version=5)
    assert reference["assetId"].get("subId", 0) == sub_id
    assert (ROOT / (source[0].upper() + source[1:])).is_file(), source


def compiled_bounds(model):
    """Read the two named Vector3 fields of the O3DE 26.10 ModelAsset AABB."""
    vector3 = uuid.UUID("8379eb7d-01fa-4538-b64b-a6543b4be73d").bytes
    bounds = []
    for field in (b"min", b"max"):
        header = struct.pack(">I", zlib.crc32(field)) + vector3 + bytes([12])
        assert model.count(header) == 1, field
        bounds.append(struct.unpack_from(">3f", model, model.index(header) + len(header)))
    return bounds


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", choices=["pc", "linux"], help="also check the processed asset products")
    args = parser.parse_args()
    avatar, = read(ROOT / "Prefabs/Player.prefab")["Entities"].values()
    capsule = one(avatar, "EditorCharacterControllerComponent")["ShapeConfig"]["Capsule"]
    group = one(avatar, "EditorCharacterControllerComponent")["Configuration"]["CollisionGroupId"]["GroupId"]
    config = read(ROOT / "Registry/iris_collision.setreg")["Amazon"]["Gems"]["PhysX5"]["PhysXSystemConfiguration"]["CollisionConfig"]
    movement, = (preset for preset in config["Groups"]["GroupPresets"] if preset.get("Id", {}).get("GroupId") == group)
    assert movement["Group"]["Mask"] & 1 and not (movement["Group"]["Mask"] & 2)
    peer = one(avatar, "EditorMeshComponent")["Controller"]["Configuration"]["ModelAsset"]
    source_reference(peer, "objects/courtpeer.gltf", 275130420)
    marker = read(ROOT / "Objects/courtpeer.gltf")
    buffer = base64.b64decode(marker["buffers"][0]["uri"].split(",", 1)[1])
    radius, height = capsule["Radius"], capsule["Height"]
    assert len(marker["meshes"]) == 2
    for mesh in marker["meshes"]:
        for part in mesh["primitives"]:
            positions = marker["accessors"][part["attributes"]["POSITION"]]
            view = marker["bufferViews"][positions["bufferView"]]
            # Both render LODs must fit the same foot-origin, Y-up capsule.
            assert positions["min"][1] < 0.06 and height - positions["max"][1] < 0.06
            for x, y, z in struct.iter_unpack("<3f", buffer[view["byteOffset"]:][:view["byteLength"]]):
                cap_distance = max(radius - y, y - (height - radius), 0)
                assert x*x + z*z + cap_distance**2 <= radius**2
    path = ROOT / "Levels/Crosscourt/Crosscourt.prefab"
    prefab = read(path)
    tree = prefab["Entities"]
    court = read(ROOT / "Levels/CourtSession/CourtSession.prefab")["Entities"]
    equipment = {entry["Name"]: entry for entry in court.values()}
    for side in ("North", "South"):
        for face in ("side", "back"):
            wall = equipment[f"{side} {face} wall"]
            surface = equipment[wall["Name"] + " mesh"]
            band = equipment[wall["Name"] + " distance band"]
            assert one(band, " TransformComponent")["Parent Entity"] == wall["Id"]
            assert not any("Collider" in c["$type"] for c in components(band))
            surface_material = one(surface, "EditorMaterialComponent")["Controller"]["Configuration"]["materials"]
            band_material = one(band, "EditorMaterialComponent")["Controller"]["Configuration"]["materials"]
            assert surface_material["{}"]["MaterialAsset"] != band_material["{}"]["MaterialAsset"]
    camera = equipment["Court observer"]["Id"]
    rig = equipment["Iris body"]
    rest = one(rig, " TransformComponent")
    assert rest["Parent Entity"] == "ContainerEntity" and rest["Transform Data"]["Translate"][2] < -10
    for side in ("Left", "Right"):
        joint = rig
        for name in ("hip", "knee", "boot"):
            child = equipment[f"{side} {name}"]
            assert one(child, " TransformComponent")["Parent Entity"] == joint["Id"]
            assert one(child, "EditorMeshComponent")
            assert not any("Collider" in c["$type"] for c in components(child))
            joint = child
    for side in ("East", "West"):
        for index in range(1, 9):
            tick, cap = (equipment[f"{side} distance {part} {index}"] for part in ("tick", "cap"))
            def edge(entity, sign):
                z = one(entity, " TransformComponent")["Transform Data"]["Translate"][2]
                height = one(entity, " EditorNonUniformScaleComponent")["NonUniformScale"][2]
                return z + sign * height / 2
            assert math.isclose(edge(tick, 1), edge(cap, -1), abs_tol=1e-5)
    mount = equipment["First-person equipment"]["Id"]
    assert one(equipment["First-person equipment"], " TransformComponent")["Transform Data"]["Translate"][1] < -1
    for side, x in (("West", -3.12), ("East", 3.12)):
        shelf = equipment[side + " rack shelf"]
        assert one(shelf, " TransformComponent")["Transform Data"]["Translate"] == [x, -7.08, 0.8]
        assert one(equipment[side + " display heavy line breech"], " TransformComponent")["Parent Entity"] == equipment[side + " railgun display"]["Id"]
    for side, x in (("West", -4.5), ("East", 4.5)):
        suit = equipment[side + " field suit"]
        assert one(suit, " TransformComponent")["Transform Data"]["Translate"] == [x, -9, 0.02]
        source_reference(one(suit, "ScriptEditorComponent")["ScriptAsset"], "scripts/courtsuit.lua", 1)
        descendants = [suit]
        for node in descendants:
            descendants.extend(e for e in court.values() if one(e, " TransformComponent")["Parent Entity"] == node["Id"])
        regions = {e["Name"] for e in descendants for c in components(e) if c["$type"] == "EditorColliderComponent"
                   and c["ColliderConfiguration"]["InSceneQueries"] and not c["ColliderConfiguration"]["Simulated"]}
        assert regions == {"Helmet", "Cuirass", "Waist"} | {f"{limb} {part}" for limb in ("Left", "Right")
                         for part in ("upper arm", "lower arm", "suit thigh", "suit shin", "suit boot")}
    assert [e["Id"] for e in court.values() if one(e, " TransformComponent")["Parent Entity"] == camera] == [mount]
    for part in ("Heavy line breech", "Heavy line inner runner", "Heavy line outer runner", "Armored forearm"):
        item = equipment[part]
        assert one(item, " TransformComponent")["Parent Entity"] == mount
        assert one(item, "EditorMeshComponent")
        assert not any("Collider" in c["$type"] for c in components(item))
    assert "LoadLevel" not in (ROOT / "autoexec.cfg").read_text()
    names = {entry["Name"]: entry for entry in tree.values()}
    assert len(names) == len(tree)
    parent = lambda e: one(e, " TransformComponent")["Parent Entity"]
    position = lambda e: one(e, " TransformComponent")["Transform Data"]["Translate"]
    for key, entry in tree.items():
        assert key == entry["Id"]
        assert parent(entry) in tree or parent(entry) == prefab["ContainerEntity"]["Id"]
    assert parent(names["Eye"]) == names["Player"]["Id"]
    assert one(names["Eye"], " EditorCameraComponent")["Controller"]["Configuration"]["MakeActiveViewOnActivation"]
    source_reference(one(names["Eye"], "ScriptEditorComponent")["ScriptAsset"], "scripts/walk.lua", 1)
    input_ref = one(names["Eye"], "GenericComponentWrapper")["m_template"]["Input Event Bindings"]
    source_reference(input_ref, "input/walk.inputbindings")
    bindings = ElementTree.parse(ROOT / "Input/walk.inputbindings")
    actions = {item.get("value") for item in bindings.findall(".//*[@field='Event Name']")}
    assert {"Forward", "Back", "Left", "Right", "Jump", "Reset", "MouseX", "MouseY"} <= actions
    brake = next(group for group in bindings.findall(".//Class[@name='InputEventGroup']")
                 if group.find("Class[@field='Event Name']").get("value") == "Brake")
    assert brake.find(".//Class[@field='Input Name']").get("value") == "keyboard_key_modifier_shift_l"
    boxes = {}
    for name, entry in names.items():
        if not any(c["$type"] == "EditorColliderComponent" for c in components(entry)):
            continue
        shape = one(entry, "EditorColliderComponent")["ShapeConfiguration"]["Box"]["Configuration"]
        assert all(length > 0 for length in shape)
        mesh = names[name + " mesh"]
        assert parent(mesh) == entry["Id"] and position(mesh) == [0, 0, 0]
        assert one(mesh, " EditorNonUniformScaleComponent")["NonUniformScale"] == shape
        material = one(mesh, "EditorMaterialComponent")["Controller"]["Configuration"]["materials"]["{}"]["MaterialAsset"]
        source_reference(material, material["assetHint"].replace(".azmaterial", ".material"))
        boxes[name] = (*position(entry), *shape)

    def top(name):
        _, _, z, _, _, h = boxes[name]
        return round(z + h/2, 4)

    def treads(prefix, count):
        heights = [top(f"{prefix} {i:02}") for i in range(1, count+1)]
        assert all(math.isclose(h-prev, 0.24, abs_tol=1e-4) for h, prev in zip(heights, [0]+heights))
        return heights[-1]

    if path.stem == "Spillway":
        departure, landing = boxes["Departure deck"], boxes["Receiving ledge"]
        gap = (landing[1]-landing[4]/2) - (departure[1]+departure[4]/2)
        assert math.isclose(gap, 2.0) and top("Departure deck") == top("Receiving ledge")
        assert top("Lower channel") < top("Departure deck")
        assert treads("Recovery tread", 10) == top("Recovery landing") == top("Receiving ledge")
        assert math.isclose(position(names["Player"])[2] - top("Departure deck"), 0.05)
    else:
        assert path.stem == "Crosscourt" and "SwapEnd" in actions
        for name, (x, y, z, w, d, h) in boxes.items():
            if name.startswith("North "):
                assert boxes["South " + name[6:]] == (-x, -y, z, w, d, h)
        assert treads("North gallery tread", 6) == top("North outer gallery")
        assert math.isclose(position(names["Player"])[2] - top("Court floor"), 0.05)
    if args.cache:
        cache = ROOT / "Cache" / args.cache
        level = path.stem.lower()
        products = [f"levels/{level}/{level}.spawnable", "scripts/walk.luac", "input/walk.inputbindings",
                    "autoexec.cfg", "game.cfg",
                    "passes/lowendrenderpipeline.azasset"]
        products.extend(f"materials/{p.stem}.azmaterial" for p in (ROOT / "Materials").glob("*.material"))
        products.extend(f"objects/courtpeer_lod{i}.gltf.azlod" for i in range(2))
        # PrimitiveAssets is part of the SDK. Resolve the mesh using the same
        # asset id as the launcher because product names can change across SDKs.
        import sqlite3
        model = one(names[next(iter(boxes)) + " mesh"], "EditorMeshComponent")["Controller"]["Configuration"]["ModelAsset"]["assetId"]
        with sqlite3.connect((ROOT / "Cache/assetdb.sqlite").as_uri() + "?mode=ro", uri=True) as db:
            peer_product = db.execute(
                "SELECT p.ProductName FROM Products p JOIN Jobs j ON j.JobID=p.JobPK "
                "JOIN Sources s ON s.SourceID=j.SourcePK WHERE hex(s.SourceGuid)=? AND p.SubID=? AND j.Platform=?",
                (uuid.UUID(peer["assetId"]["guid"]).hex.upper(), peer["assetId"]["subId"], args.cache)
            ).fetchall()
            assert peer_product == [(args.cache + "/" + peer["assetHint"],)], peer_product
            low, high = compiled_bounds((cache / peer["assetHint"]).read_bytes())
            assert 0 <= low[2] < 0.06 and height - 0.06 < high[2] <= height, (low, high)
            assert all(-radius <= low[i] < 0 < high[i] <= radius for i in (0, 1)), (low, high)
            matches = db.execute(
                "SELECT p.ProductName FROM Products p JOIN Jobs j ON j.JobID=p.JobPK "
                "JOIN Sources s ON s.SourceID=j.SourcePK WHERE hex(s.SourceGuid)=? AND p.SubID=?",
                (uuid.UUID(model["guid"]).hex.upper(), model["subId"])
            ).fetchall()
            if not matches:
                built = db.execute("SELECT ProductName, SubID FROM Products WHERE ProductName LIKE '%box_1x1%'").fetchall()
                raise ValueError(f"Prefab cube {model} missing from build. Related products: {built}")
        assert any((ROOT / "Cache" / name).is_file() and name.startswith(args.cache + "/") for name, in matches), matches
        products.extend(["levels/courtsession/courtsession.spawnable", "prefabs/player.network.spawnable", "scripts/participant.luac",
                         "scripts/courtcombat.luac", "scripts/courtsuit.luac", "objects/irisbody/fieldshell.gltf.azmodel"])
        products.append("scripts/irisbody.luac")
        for part in ("torso", "thigh", "shin", "boot"):
            stem = f"objects/irisbody/{part}block"
            products.extend([stem + ".gltf.azmodel", stem + "_lod0_uv0.gltf.azbuffer", stem + "_lod0_uv1.gltf.azbuffer"])
        heel, toe = compiled_bounds((cache / "objects/irisbody/bootblock.gltf.azmodel").read_bytes())
        assert -0.10 < heel[1] < 0 and toe[1] > 0.18
        network_player = (cache / "prefabs/player.network.spawnable").read_bytes()
        assert uuid.UUID(peer["assetId"]["guid"]).bytes in network_player
        # O3DE AzAutoGen.CreateHashGuid derives this component UUID from its name.
        import hashlib
        component_id = hashlib.md5(b"CourtInputComponent").digest()
        assert component_id in network_player, "CourtInputComponent missing from compiled player"
        court = (cache / "levels/courtsession/courtsession.spawnable").read_bytes()
        assert uuid.UUID("86D42602-2F41-4089-98E0-D83A22877612").bytes in court, "CourtSpawner missing from compiled level"
        for product in products:
            assert (cache / product).stat().st_size > 0, product
    print(f"{path.stem}: {len(boxes)} matching meshes and colliders; checked controls, assets and routes")


if __name__ == "__main__":
    main()
