"""Export PENSTOCK's play collision for O3DE: one triangulated mesh in a glTF, plus the gameplay markers as JSON.

    blender -b PENSTOCK.blend --python export_o3de.py -- OUT_DIR [3v3|6v6]

Only COLLISION and the chosen VARIANT collection are exported (no dressing): what the checks judged is exactly what the engine
collides with. glTF is Y-up; Blender's exporter converts from Z-up and O3DE's importer converts back.
"""
import json
import os
import sys

import bpy

args = sys.argv[sys.argv.index("--") + 1:]
out = args[0]
variant = args[1] if len(args) > 1 else "3v3"
os.makedirs(out, exist_ok=True)

verts, tris = [], []
n_obj = 0
for cname in ("COLLISION", f"VARIANT_{variant}"):
    for obj in bpy.data.collections[cname].all_objects:
        if obj.type != "MESH":
            continue
        me = obj.data
        me.calc_loop_triangles()
        mw = obj.matrix_world
        base = len(verts)
        verts.extend(tuple(mw @ v.co) for v in me.vertices)
        tris.extend(tuple(base + i for i in t.vertices) for t in me.loop_triangles)
        n_obj += 1
mesh = bpy.data.meshes.new("penstock_collision")
mesh.from_pydata(verts, [], tris)
mesh.update()
for o in list(bpy.context.scene.objects):
    o.select_set(False)
obj = bpy.data.objects.new("penstock_collision", mesh)
bpy.context.scene.collection.objects.link(obj)
obj.select_set(True)
bpy.context.view_layer.objects.active = obj
path = os.path.join(out, "penstock_collision.gltf")
bpy.ops.export_scene.gltf(filepath=path, export_format="GLTF_SEPARATE", use_selection=True, export_yup=True,
                          export_apply=False, export_materials="NONE", export_normals=True, export_texcoords=False)

markers = {"spawns": [], "plants": {}, "callouts": [], "anchors": {}}
for o in bpy.data.collections["GAMEPLAY"].all_objects:
    k = o.get("iris_kind")
    loc = [round(c, 3) for c in o.location]
    if k in ("spawn_attack", "spawn_defense"):
        markers["spawns"].append({"team": k.split("_")[1], "name": o.name, "p": loc})
    elif k == "plant":
        markers["plants"][o["site"]] = list(o["bounds"])
    elif k == "callout":
        markers["callouts"].append({"label": o["label"], "p": loc})
    elif o.name.startswith("Anchor."):
        markers["anchors"][o.name] = loc
json.dump(markers, open(os.path.join(out, "penstock_markers.json"), "w"), indent=1)
print("O3DE_EXPORT", path, "objects", n_obj, "triangles", len(mesh.polygons), "spawns", len(markers["spawns"]))
