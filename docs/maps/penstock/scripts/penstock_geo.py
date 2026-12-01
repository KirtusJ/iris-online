"""PENSTOCK geometry helpers (Blender 4.5 LTS, bpy + bmesh).

Every object is created from explicit coordinates; nothing is random. Collision objects carry the custom
property `iris_kind` (floor, wall, rail, cover, ceiling) so the checks can explain what blocked a ray.
Units are metres; +X east, +Y north, +Z up.
"""
import math

import bmesh
import bpy

COLLECTIONS = {}


def collection(name, parent=None):
    if name in COLLECTIONS:
        return COLLECTIONS[name]
    col = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(col)
    COLLECTIONS[name] = col
    return col


def material(name, color, emission=None, strength=0.0, roughness=0.6, metallic=0.0, alpha=1.0):
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = strength
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        mat.blend_method = "BLEND" if hasattr(mat, "blend_method") else None
    mat.diffuse_color = (*color, alpha)
    return mat


def _object(name, bm, col, mat, kind, props=None):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    if mat:
        obj.data.materials.append(mat)
    if kind:
        obj["iris_kind"] = kind
    for k, v in (props or {}).items():
        obj[k] = v
    return obj


def _hull(bm, verts):
    vs = [bm.verts.new(v) for v in verts]
    bmesh.ops.convex_hull(bm, input=vs)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def box(name, x0, x1, y0, y1, z0, z1, col, mat, kind="wall", props=None):
    assert x1 > x0 and y1 > y0 and z1 > z0, name
    bm = bmesh.new()
    _hull(bm, [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)])
    return _object(name, bm, col, mat, kind, props)


def ramp(name, x0, x1, y0, y1, axis, z_from, z_to, col, mat, thickness=0.6, props=None, base=None):
    """Inclined slab. Its top surface rises from z_from at the low coordinate of `axis` to z_to at the high one.

    With `base`, the ramp is a solid wedge down to that height (no pocket underneath).
    """
    bm = bmesh.new()
    pts = []
    for x in (x0, x1):
        for y in (y0, y1):
            t = (x - x0) / (x1 - x0) if axis == "x" else (y - y0) / (y1 - y0)
            zt = z_from + (z_to - z_from) * t
            pts += [(x, y, zt), (x, y, (base if base is not None else zt - thickness))]
    _hull(bm, pts)
    obj = _object(name, bm, col, mat, "floor", props)
    run = (x1 - x0) if axis == "x" else (y1 - y0)
    obj["iris_slope_deg"] = math.degrees(math.atan2(abs(z_to - z_from), run))
    return obj


def floor(name, x0, x1, y0, y1, z, col, mat, thickness=0.6, props=None):
    return box(name, x0, x1, y0, y1, z - thickness, z, col, mat, "floor", props)


def wall(name, axis, c0, c1, a0, a1, z0, z1, col, mat, holes=(), kind="wall"):
    """A wall slab spanning a0..a1 along `axis` ('x' or 'y'), thickness c0..c1 on the other axis.

    holes: list of (h0, h1, hz0, hz1) openings. The wall is decomposed into boxes around them.
    """
    cuts = sorted({a0, a1, *[max(a0, min(a1, h[0])) for h in holes], *[max(a0, min(a1, h[1])) for h in holes]})
    objs = []
    for i, (s0, s1) in enumerate(zip(cuts, cuts[1:])):
        if s1 - s0 < 1e-6:
            continue
        mid = (s0 + s1) / 2
        blocked = sorted((h[2], h[3]) for h in holes if h[0] <= mid <= h[1])
        z = z0
        spans = []
        for hz0, hz1 in blocked:
            if hz0 > z:
                spans.append((z, min(hz0, z1)))
            z = max(z, hz1)
        if z < z1:
            spans.append((z, z1))
        for j, (za, zb) in enumerate(spans):
            if zb - za < 1e-6:
                continue
            # a segment directly under an opening is a sill: its top is floor
            k = "floor" if any(abs(zb - hz0) < 1e-6 for hz0, _hz1 in blocked) else kind
            if axis == "x":
                objs.append(box(f"{name}.{i}.{j}", s0, s1, c0, c1, za, zb, col, mat, k))
            else:
                objs.append(box(f"{name}.{i}.{j}", c0, c1, s0, s1, za, zb, col, mat, k))
    return objs


def cylinder(name, cx, cy, r, z0, z1, col, mat, kind="cover", segments=32, props=None):
    bm = bmesh.new()
    pts = []
    for i in range(segments):
        a = 2 * math.pi * i / segments
        for z in (z0, z1):
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a), z))
    _hull(bm, pts)
    return _object(name, bm, col, mat, kind, props)


def sector_cell(bm, cx, cy, r0, r1, a0, a1, z_top_a0, z_top_a1, thickness, steps):
    """Append a curved slab cell (annular sector) whose top goes linearly from z_top_a0 to z_top_a1."""
    ring = []
    for k in range(steps + 1):
        t = k / steps
        a = a0 + (a1 - a0) * t
        zt = z_top_a0 + (z_top_a1 - z_top_a0) * t
        ring.append([(cx + r * math.cos(a), cy + r * math.sin(a), z) for r in (r0, r1) for z in (zt, zt - thickness)])
    for k in range(steps):
        a_, b_ = ring[k], ring[k + 1]
        vs = [bm.verts.new(v) for v in a_ + b_]
        bmesh.ops.convex_hull(bm, input=vs)


def annulus(name, cx, cy, r0, r1, a0_deg, a1_deg, z_from, z_to, col, mat, kind="floor", thickness=0.6,
            seg_deg=6.0, props=None):
    """Flat or helical annular slab from angle a0 to a1 (degrees, CCW). Built from convex cells."""
    bm = bmesh.new()
    span = a1_deg - a0_deg
    n = max(1, int(math.ceil(abs(span) / seg_deg)))
    for i in range(n):
        a0 = math.radians(a0_deg + span * i / n)
        a1 = math.radians(a0_deg + span * (i + 1) / n)
        za = z_from + (z_to - z_from) * i / n
        zb = z_from + (z_to - z_from) * (i + 1) / n
        sector_cell(bm, cx, cy, r0, r1, a0, a1, za, zb, thickness, 1)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = _object(name, bm, col, mat, kind, props)
    if z_to != z_from:
        rm = (r0 + r1) / 2
        obj["iris_slope_deg"] = math.degrees(math.atan2(abs(z_to - z_from), math.radians(abs(span)) * rm))
    return obj


def ring_wall(name, cx, cy, r0, r1, z0, z1, col, mat, openings=(), seg_deg=7.5, kind="wall"):
    """A cylindrical wall from r0 to r1 with angular openings [(a0_deg, a1_deg, oz0, oz1), ...]."""
    objs = []
    n = int(round(360 / seg_deg))
    for i in range(n):
        a0d, a1d = i * seg_deg, (i + 1) * seg_deg
        mid = (a0d + a1d) / 2
        blocked = []
        for (o0, o1, oz0, oz1) in openings:
            if _angle_in(mid, o0, o1):
                blocked.append((oz0, oz1))
        z = z0
        spans = []
        for hz0, hz1 in sorted(blocked):
            if hz0 > z:
                spans.append((z, min(hz0, z1)))
            z = max(z, hz1)
        if z < z1:
            spans.append((z, z1))
        for j, (za, zb) in enumerate(spans):
            if zb - za < 1e-6:
                continue
            bm = bmesh.new()
            sector_cell(bm, cx, cy, r0, r1, math.radians(a0d), math.radians(a1d), zb, zb, zb - za, 1)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            k = "floor" if any(abs(zb - hz0) < 1e-6 for hz0, _hz1 in blocked) else kind
            objs.append(_object(f"{name}.{i}.{j}", bm, col, mat, k))
    return objs


def _angle_in(a, a0, a1):
    a, a0, a1 = a % 360, a0 % 360, a1 % 360
    return a0 <= a <= a1 if a0 <= a1 else (a >= a0 or a <= a1)


def polar_platform(name, cx, cy, r_max, z, col, mat, holes, r_step=0.75, a_step=7.5, thickness=0.6):
    """A disc built from polar cells, skipping cells whose centre is inside any hole.

    holes: callables (x, y) -> bool.
    """
    bm = bmesh.new()
    nr = int(math.ceil(r_max / r_step))
    for ir in range(nr):
        r0, r1 = ir * r_step, min(r_max, (ir + 1) * r_step)
        na = max(4, int(round(360 / a_step)))
        for ia in range(na):
            a0, a1 = 2 * math.pi * ia / na, 2 * math.pi * (ia + 1) / na
            rm, am = (r0 + r1) / 2, (a0 + a1) / 2
            x, y = cx + rm * math.cos(am), cy + rm * math.sin(am)
            if any(h(x, y) for h in holes):
                continue
            if r0 == 0:
                vs = [bm.verts.new((cx, cy, zz)) for zz in (z, z - thickness)]
                vs += [bm.verts.new((cx + r1 * math.cos(a), cy + r1 * math.sin(a), zz))
                       for a in (a0, a1) for zz in (z, z - thickness)]
                bmesh.ops.convex_hull(bm, input=vs)
            else:
                sector_cell(bm, cx, cy, r0, r1, a0, a1, z, z, thickness, 1)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _object(name, bm, col, mat, "floor")


def marker(name, loc, col, kind, size=0.4, props=None):
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_type = "SPHERE"
    obj.empty_display_size = size
    obj.location = loc
    col.objects.link(obj)
    obj["iris_kind"] = kind
    for k, v in (props or {}).items():
        obj[k] = v
    return obj


def volume(name, x0, x1, y0, y1, z0, z1, col, kind, props=None):
    """A gameplay volume (plant volume, region): an empty box with its bounds stored as properties."""
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_type = "CUBE"
    obj.location = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    obj.scale = ((x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2)
    col.objects.link(obj)
    obj["iris_kind"] = kind
    obj["bounds"] = [x0, x1, y0, y1, z0, z1]
    for k, v in (props or {}).items():
        obj[k] = v
    return obj
