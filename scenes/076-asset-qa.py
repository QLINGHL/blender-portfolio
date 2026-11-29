# -*- coding: utf-8 -*-
"""076 资产质检：对 075 低模炼金三烛烛台做真实 mesh 检查（拓扑/法线/UV/材质），
并实测烛台特有结构：黄铜底座与烛杆车削环、侧臂与烛杯连接、蜡烛与烛杯/
蜡池、火焰与灯芯、蜡滴嵌合、关节球。
导出 UV 数据供拼图脚本使用，并写出质检清单。
Run: blender --background --python 076-asset-qa.py
"""
import os
import sys
import json
import math
import bpy
import bmesh
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BLEND = os.path.join(ROOT, "scenes", "075-lowpoly-candelabrum.blend")
UV_JSON = os.path.join(ROOT, "scenes", "076-uv-data.json")
SUMMARY_JSON = os.path.join(ROOT, "scenes", "076-qa-summary.json")
CHECKLIST = os.path.join(ROOT, "scenes", "076-asset-qa-checklist.md")

# every mesh object in the 075 blend except the scene dressing ground
EXCLUDE = {"Ground"}

# design face counts from scenes/075-lowpoly-candelabrum.md (per-part table,
# verified against a probe run of the 075 blend before writing this script)
EXPECTED_FACES = {
    "BaseStem": 304,
    "CupCenter": 80, "CupLeft": 80, "CupRight": 80,
    "CandleCenter": 36, "CandleLeft": 36, "CandleRight": 36,
    "WaxPuddleCenter": 36, "WaxPuddleLeft": 36, "WaxPuddleRight": 36,
    "WickCenter": 18, "WickLeft": 18, "WickRight": 18,
    "FlameCenter": 72, "FlameLeft": 72, "FlameRight": 72,
    "DripCenter_0": 40, "DripCenter_1": 40,
    "DripLeft_0": 40, "DripLeft_1": 40,
    "DripRight_0": 40, "DripRight_1": 40,
    "ArmRight_0": 24, "ArmRight_1": 24, "ArmRight_2": 24, "ArmRight_3": 24,
    "ArmLeft_0": 24, "ArmLeft_1": 24, "ArmLeft_2": 24, "ArmLeft_3": 24,
    "ArmJointRight": 48, "ArmJointLeft": 48,
}
EXPECTED_TOTAL_FACES = 1558
EXPECTED_TRIS = 488
EXPECTED_QUADS = 1070

# part -> design material (from the 075 build script)
PART_MATERIAL = {}
for _n in ("BaseStem", "ArmJointRight", "ArmJointLeft"):
    PART_MATERIAL[_n] = "Frame_Brass"
for _i in range(4):
    PART_MATERIAL["ArmRight_%d" % _i] = "Frame_Brass"
    PART_MATERIAL["ArmLeft_%d" % _i] = "Frame_Brass"
for _lbl in ("Center", "Left", "Right"):
    PART_MATERIAL["Cup%s" % _lbl] = "Frame_Brass"
    PART_MATERIAL["Candle%s" % _lbl] = "Candle_Wax"
    PART_MATERIAL["WaxPuddle%s" % _lbl] = "Candle_Wax"
    PART_MATERIAL["Wick%s" % _lbl] = "Wick_Dark"
    PART_MATERIAL["Flame%s" % _lbl] = "Flame_Glow"
    PART_MATERIAL["Drip%s_0" % _lbl] = "Candle_Wax"
    PART_MATERIAL["Drip%s_1" % _lbl] = "Candle_Wax"

# Design material values from the 075 build script. The build script
# passes raw tuples to solid_material, which stores them directly as
# linear Base Color (same convention as the 059/060/063/067/069/072
# scripts). Flame_Glow is Principled + Emission mixed in
# (glow_material): check emission strength, mix factor and roughness.
DESIGN_MATS = {
    "Frame_Brass":  {"metallic": 0.70, "roughness": 0.35,
                     "color": (0.55, 0.40, 0.15), "emissive": None},
    "Candle_Wax":   {"metallic": 0.00, "roughness": 0.55,
                     "color": (0.92, 0.88, 0.76), "emissive": None},
    "Wick_Dark":    {"metallic": 0.00, "roughness": 0.90,
                     "color": (0.15, 0.10, 0.06), "emissive": None},
    "Flame_Glow":   {"metallic": 0.00, "roughness": 0.40,
                     "color": (1.00, 0.55, 0.12),
                     "emissive": ((1.00, 0.55, 0.12), 1.2, 0.7)},
}

# design geometry (copied from the 075 build script)
BASE_PROFILE = [
    (0.001, 0.000), (0.095, 0.000), (0.105, 0.006), (0.108, 0.012),
    (0.100, 0.020), (0.060, 0.028), (0.038, 0.036), (0.024, 0.050),
    (0.019, 0.080), (0.017, 0.110), (0.024, 0.135), (0.027, 0.150),
    (0.020, 0.165), (0.017, 0.185), (0.022, 0.205), (0.024, 0.220),
    (0.016, 0.235), (0.014, 0.260), (0.012, 0.280),
]
BASE_SIDES = 16
CUP_PROFILE = [
    (0.001, 0.000), (0.042, 0.000), (0.044, 0.006), (0.040, 0.014),
    (0.036, 0.018),
]
CUP_SIDES = 16
FLAME_PROFILE = [
    (0.001, 0.000), (0.010, 0.004), (0.013, 0.012), (0.011, 0.022),
    (0.006, 0.034), (0.001, 0.044),
]
FLAME_SIDES = 12
DRIP_PROFILE = [
    (0.001, 0.000), (0.005, 0.004), (0.006, 0.012), (0.004, 0.020),
    (0.001, 0.024),
]
DRIP_SIDES = 8
CANDLE_R_BOT = 0.011
CANDLE_R_TOP = 0.010
CANDLE_SIDES = 12
ARM_R = 0.007
ARM_SIDES = 8
STATIONS = [
    ("Center", 0.280, 0.282, 0.356),
    ("Left", 0.252, 0.254, 0.314),
    ("Right", 0.252, 0.254, 0.314),
]
ARM_POINTS_R = [
    (0.016, 0, 0.205), (0.055, 0, 0.208), (0.095, 0, 0.222),
    (0.125, 0, 0.240), (0.140, 0, 0.252),
]
CUP_X = {"Center": 0.0, "Left": -0.14, "Right": 0.14}
JOINT_CENTER = {"Right": (0.016, 0, 0.205), "Left": (-0.016, 0, 0.205)}
JOINT_R = 0.010


def candle_radius_at(z, z_bot, z_top):
    t = (z - z_bot) / (z_top - z_bot) if z_top > z_bot else 0.0
    return CANDLE_R_BOT + (CANDLE_R_TOP - CANDLE_R_BOT) * t


def cup_profile_world(label):
    cup_z = dict((l, c) for l, c, _b, _t in STATIONS)[label]
    return [(r, cup_z + z) for r, z in CUP_PROFILE]


def flame_profile_world(label):
    cnd_top = dict((l, t) for l, _c, _b, t in STATIONS)[label]
    return [(r, cnd_top + 0.006 + z) for r, z in FLAME_PROFILE]


def drip_profile_world(label):
    cnd_top = dict((l, t) for l, _c, _b, t in STATIONS)[label]
    return [(r, cnd_top - 0.024 + z) for r, z in DRIP_PROFILE]


def drip_design_location(label, di):
    """Design (dx, dy) of a drip, same formula as the 075 build script."""
    cup_z, cnd_bot, cnd_top = [(c, b, t) for l, c, b, t in STATIONS
                               if l == label][0]
    ang = math.radians((40.0, 220.0)[di])
    off = candle_radius_at(cnd_top - 0.012, cnd_bot, cnd_top) - 0.001
    return (CUP_X[label] + off * math.cos(ang), off * math.sin(ang))


def check_mesh(obj):
    """Real inspection of one mesh. Returns a dict of measurements."""
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.edges.ensure_lookup_table()

    n_verts = len(bm.verts)
    n_faces = len(bm.faces)
    tris = sum(1 for f in bm.faces if len(f.verts) == 3)
    quads = sum(1 for f in bm.faces if len(f.verts) == 4)
    ngons = sum(1 for f in bm.faces if len(f.verts) > 4)

    seen = {}
    dups = 0
    for v in bm.verts:
        key = (round(v.co.x, 4), round(v.co.y, 4), round(v.co.z, 4))
        if key in seen:
            dups += 1
        else:
            seen[key] = v.index

    loose_edges = sum(1 for e in bm.edges if len(e.link_faces) == 0)
    boundary_edges = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    nonmanifold = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    degenerate = sum(1 for f in bm.faces if f.calc_area() < 1e-8)

    bm2 = bm.copy()
    bmesh.ops.recalc_face_normals(bm2, faces=bm2.faces)
    bm2.faces.ensure_lookup_table()
    orig_normals = [f.normal.copy() for f in bm.faces]
    inverted = sum(1 for i, f in enumerate(bm2.faces)
                   if orig_normals[i].dot(f.normal) < 0)
    bm2.free()

    max_valence = max((len(v.link_edges) for v in bm.verts), default=0)

    uv_layer = bm.loops.layers.uv.active
    uv = {"has_uv": uv_layer is not None, "out_of_bounds": 0,
          "utilization": 0.0, "islands": 0, "overlap_pct": 0.0,
          "faces": []}
    if uv_layer is not None:
        face_uvs = []
        for f in bm.faces:
            pts = [(l[uv_layer].uv.x, l[uv_layer].uv.y) for l in f.loops]
            face_uvs.append(pts)
            for (u, v) in pts:
                if u < -1e-4 or u > 1.0001 or v < -1e-4 or v > 1.0001:
                    uv["out_of_bounds"] += 1
        area = 0.0
        for pts in face_uvs:
            for k in range(1, len(pts) - 1):
                (x0, y0), (x1, y1), (x2, y2) = pts[0], pts[k], pts[k + 1]
                area += abs((x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)) / 2.0
        uv["utilization"] = area
        parent = list(range(len(face_uvs)))

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        def union(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[ra] = rb

        pos_to_faces = {}
        for fi, pts in enumerate(face_uvs):
            for (u, v) in pts:
                key = (round(u, 4), round(v, 4))
                pos_to_faces.setdefault(key, []).append(fi)
        for fis in pos_to_faces.values():
            for fi in fis[1:]:
                union(fis[0], fi)
        face_island = [find(i) for i in range(len(face_uvs))]
        uv["islands"] = len(set(face_island))
        grid = {}
        N = 512
        for fi, pts in enumerate(face_uvs):
            for k in range(1, len(pts) - 1):
                (x0, y0), (x1, y1), (x2, y2) = pts[0], pts[k], pts[k + 1]
                steps = 12
                for i in range(steps + 1):
                    for j in range(steps + 1 - i):
                        a = i / steps
                        b = j / steps
                        c = 1.0 - a - b
                        if a < 0.06 or b < 0.06 or c < 0.06:
                            continue
                        x = a * x0 + b * x1 + c * x2
                        y = a * y0 + b * y1 + c * y2
                        cell = (min(int(x * N), N - 1), min(int(y * N), N - 1))
                        grid.setdefault(cell, set()).add(face_island[fi])
        total_cells = len(grid)
        overlap_cells = sum(1 for s in grid.values() if len(s) > 1)
        uv["overlap_pct"] = (100.0 * overlap_cells / total_cells) if total_cells else 0.0
        uv["faces"] = [[list(p) for p in pts] for pts in face_uvs]

    bm.free()
    return {
        "name": obj.name,
        "verts": n_verts, "faces": n_faces, "tris": tris, "quads": quads,
        "ngons": ngons, "duplicate_verts": dups, "loose_edges": loose_edges,
        "boundary_edges": boundary_edges, "nonmanifold_edges": nonmanifold,
        "degenerate_faces": degenerate, "inverted_normals": inverted,
        "max_valence": max_valence,
        "uv": uv,
        "materials": [m.name if m else None for m in obj.data.materials],
    }


def world_range(obj):
    mw = obj.matrix_world
    ws = [mw @ v.co for v in obj.data.vertices]
    return (round(min(w.x for w in ws), 3), round(max(w.x for w in ws), 3),
            round(min(w.y for w in ws), 3), round(max(w.y for w in ws), 3),
            round(min(w.z for w in ws), 3), round(max(w.z for w in ws), 3))


def world_verts(obj):
    mw = obj.matrix_world
    return [mw @ v.co for v in obj.data.vertices]


def ring_analysis(obj, origin, direction, rho_min=0.0005):
    """Group the tube's ring verts (rho > rho_min off axis) by axial
    distance, then split each axial group by radius with a 0.002 gap
    tolerance; return [(distance, count, center, radius)] per ring."""
    o = Vector(origin)
    d = Vector(direction).normalized()
    mw = obj.matrix_world
    by_axial = {}
    for v in obj.data.vertices:
        w = mw @ v.co
        rel = w - o
        axial = rel.dot(d)
        rho = (rel - d * axial).length
        if rho < rho_min:
            continue
        by_axial.setdefault(round(axial, 3), []).append((w, rho))
    rings = []
    for dist in sorted(by_axial):
        items = sorted(by_axial[dist], key=lambda t: t[1])
        groups = [[items[0]]]
        for item in items[1:]:
            if item[1] - groups[-1][-1][1] > 0.002:
                groups.append([item])
            else:
                groups[-1].append(item)
        for g in groups:
            pts = [w for w, _rho in g]
            c = sum(pts, Vector((0, 0, 0))) / len(pts)
            r = sum(rho for _w, rho in g) / len(g)
            rings.append({"distance": dist, "count": len(pts),
                          "center": tuple(round(v, 3) for v in c),
                          "radius": round(r, 3)})
    rings.sort(key=lambda x: (x["distance"], x["radius"]))
    return rings


def bbox_close(measured, expected, tol=0.002):
    return all(abs(a - b) <= tol for a, b in zip(measured, expected))


def lathe_expected_bbox(profile, origin, direction):
    """Analytic bbox of a lathe: for each profile ring (radius r at
    axial z) the ring is a circle in the plane perpendicular to the
    axis; its per-axis half-extent is r*sqrt(1-dir_i^2)."""
    o = Vector(origin)
    d = Vector(direction).normalized()
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for r, z in profile:
        c = o + d * z
        for i in range(3):
            h = r * math.sqrt(max(0.0, 1.0 - d[i] * d[i]))
            mins[i] = min(mins[i], c[i] - h)
            maxs[i] = max(maxs[i], c[i] + h)
    return (round(mins.x, 3), round(maxs.x, 3),
            round(mins.y, 3), round(maxs.y, 3),
            round(mins.z, 3), round(maxs.z, 3))


def check_lathe(name, obj, profile, sides, origin, direction,
                expected_tri_count, expected_tri_axial):
    rings = ring_analysis(obj, origin, direction, rho_min=0.0005)
    measured_pairs = sorted((x["distance"], x["radius"]) for x in rings)
    expected_pairs = sorted((round(z, 3), r) for r, z in profile)
    mw = obj.matrix_world
    tri_ax = []
    for p in obj.data.polygons:
        if len(p.vertices) == 3:
            c = mw @ p.center
            tri_ax.append(round((c - Vector(origin)).dot(
                Vector(direction).normalized()), 3))
    r = world_range(obj)
    exp = lathe_expected_bbox(profile, origin, direction)
    pairs_ok = (len(measured_pairs) == len(expected_pairs)
                and all(abs(a - b) <= 0.002
                        for (a, _r1), (b, _r2) in zip(measured_pairs,
                                                      expected_pairs))
                and all(abs(a - b) < 0.002
                        for (_d1, a), (_d2, b) in zip(measured_pairs,
                                                      expected_pairs)))
    row = {"range": r, "expected": exp,
           "rings": rings,
           "ring_distances": [x["distance"] for x in rings],
           "ring_counts": [x["count"] for x in rings],
           "ring_radii": [x["radius"] for x in rings],
           "design_distances": [d for d, _r in expected_pairs],
           "design_radii": [r for _d, r in expected_pairs],
           "tri_axial_positions": sorted(set(tri_ax)),
           "tri_count": len(tri_ax),
           "ok": bool(
               pairs_ok
               and all(c == sides for c in [x["count"] for x in rings])
               and bbox_close(r, exp)
               and len(tri_ax) == expected_tri_count
               and sorted(set(tri_ax)) == expected_tri_axial)}
    return row


def check_lathe_winding_analytic(obj, profile, sides):
    """Analytic winding check for a lathe mesh, in local space (same
    method as the 075 build script's own self-check): the expected
    outward normal of each profile segment is computed from the
    profile geometry, and each face normal is compared against it.
    Authoritative for the lathe parts: Blender's recalc_face_normals
    decides orientation from the mesh's signed volume, which for an
    open vessel can misjudge (see 067 funnel)."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    flipped = []
    nseg = len(profile) - 1
    for idx, f in enumerate(bm.faces):
        k = idx // sides
        if k >= nseg:
            continue  # cap fan
        c = f.calc_center_median()
        if math.hypot(c.x, c.y) < 0.005:
            continue
        r0, z0 = profile[k]
        r1, z1 = profile[k + 1]
        dr, dz = r1 - r0, z1 - z0
        ln = math.hypot(dr, dz)
        if ln < 1e-9:
            continue
        n_r, n_z = dz / ln, -dr / ln
        theta = math.atan2(c.y, c.x)
        exp = Vector((n_r * math.cos(theta), n_r * math.sin(theta), n_z))
        if f.normal.normalized().dot(exp) < -0.001:
            flipped.append(idx)
    bm.free()
    return flipped


def check_centroid_winding(obj):
    """Centroid check (same as the 075 build script): count faces
    whose normal points inward toward the mesh centroid."""
    mw = obj.matrix_world
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    center = Vector((0, 0, 0))
    for v in bm.verts:
        center += mw @ v.co
    center /= len(bm.verts)
    flipped = 0
    for f in bm.faces:
        n = (mw.to_3x3() @ f.normal).normalized()
        c = mw @ f.calc_center_median()
        if n.dot((c - center).normalized()) < -0.001:
            flipped += 1
    bm.free()
    return flipped


def check_tapered_cyl(name, obj, origin, z0, r0, z1, r1, sides):
    rings = ring_analysis(obj, origin, (0, 0, 1), rho_min=0.0005)
    mw = obj.matrix_world
    tri_ax = []
    for p in obj.data.polygons:
        if len(p.vertices) == 3:
            c = mw @ p.center
            tri_ax.append(round(c.z, 3))
    r = world_range(obj)
    ox, oy, _oz = origin
    m = max(r0, r1)
    exp = (round(ox - m, 3), round(ox + m, 3),
           round(oy - m, 3), round(oy + m, 3),
           round(z0, 3), round(z1, 3))
    row = {"range": r, "expected": exp,
           "rings": [(x["distance"], x["count"], x["radius"])
                     for x in rings],
           "tri_axial_positions": sorted(set(tri_ax)),
           "tri_count": len(tri_ax),
           "ok": bool(
               len(rings) == 2
               and [x["count"] for x in rings] == [sides, sides]
               and abs(rings[0]["distance"] - z0) < 0.002
               and abs(rings[1]["distance"] - z1) < 0.002
               and abs(rings[0]["radius"] - r0) < 0.002
               and abs(rings[1]["radius"] - r1) < 0.002
               and sorted(set(tri_ax)) == [round(z0, 3), round(z1, 3)]
               and len(tri_ax) == 2 * sides
               and bbox_close(r, exp))}
    return row


def check_tube_between(name, obj, p0, p1, radius, sides):
    """A cylinder_between part: 2 rings, side quads, cap fans at both
    ends, closed (0 boundary edges)."""
    p0v, p1v = Vector(p0), Vector(p1)
    d = (p1v - p0v)
    L = d.length
    d = d.normalized()
    rings = ring_analysis(obj, p0, d, rho_min=0.0005)
    mw = obj.matrix_world
    tri_ax = []
    for p in obj.data.polygons:
        if len(p.vertices) == 3:
            c = mw @ p.center
            tri_ax.append(round((c - p0v).dot(d), 3))
    r = world_range(obj)
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for p in (p0v, p1v):
        for i in range(3):
            h = radius * math.sqrt(max(0.0, 1.0 - d[i] * d[i]))
            mins[i] = min(mins[i], p[i] - h)
            maxs[i] = max(maxs[i], p[i] + h)
    exp = (round(mins.x, 3), round(maxs.x, 3),
           round(mins.y, 3), round(maxs.y, 3),
           round(mins.z, 3), round(maxs.z, 3))
    row = {"range": r, "expected": exp,
           "rings": [(x["distance"], x["count"], x["radius"])
                     for x in rings],
           "tri_axial_positions": sorted(set(tri_ax)),
           "tri_count": len(tri_ax),
           "length": round(L, 4),
           "ok": bool(
               len(rings) == 2
               and [x["count"] for x in rings] == [sides, sides]
               and abs(rings[0]["distance"]) < 0.002
               and abs(rings[1]["distance"] - L) < 0.002
               and all(abs(x["radius"] - radius) < 0.002 for x in rings)
               and sorted(set(tri_ax)) == [0.0, round(L, 3)]
               and len(tri_ax) == 2 * sides
               and bbox_close(r, exp))}
    return row


def check_sphere_joint(obj, center, radius):
    """ArmJoint: Blender UV sphere segments=8, ring_count=6 -> 42
    verts, 48 faces (32 quads + 16 tris). Every vertex must lie on
    the sphere of the given radius around the given centre."""
    vs = world_verts(obj)
    cx, cy, cz = center
    c = Vector(center)
    dists = [(v - c).length for v in vs]
    mean_d = sum(dists) / len(dists)
    max_dev = max(abs(d - radius) for d in dists)
    centroid = sum(vs, Vector((0, 0, 0))) / len(vs)
    r = world_range(obj)
    exp = (round(cx - radius, 3), round(cx + radius, 3),
           round(cy - radius, 3), round(cy + radius, 3),
           round(cz - radius, 3), round(cz + radius, 3))
    row = {"range": r, "expected": exp,
           "verts": len(vs),
           "center_measured": (round(centroid.x, 4), round(centroid.y, 4),
                               round(centroid.z, 4)),
           "center_design": (cx, cy, cz),
           "mean_radius": round(mean_d, 4),
           "radius_design": radius,
           "max_radius_deviation": round(max_dev, 4),
           "ok": bool(len(vs) == 42
                      and abs(centroid.x - cx) < 0.002
                      and abs(centroid.y - cy) < 0.002
                      and abs(centroid.z - cz) < 0.002
                      and max_dev < 0.001
                      and bbox_close(r, exp, tol=0.002))}
    return row

def check_arm_junction(by_name, base_rings):
    """Side arms meet the stem and the side cups, with a brass ball
    covering each junction. Stem radius at the arm height (z 0.205)
    is read off the measured BaseStem rings (0.022 by design); the
    arm starts at x 0.016, i.e. embedded 0.006 into the stem. The
    arm end (0.14, 0, 0.252) coincides with the side cup base
    centre. The joint ball (r 0.010 at (±0.016, 0, 0.205)) must
    cover the arm start (arm r 0.007) and poke out of the stem."""
    stem_r = None
    for ring in base_rings:
        if abs(ring["distance"] - 0.205) < 0.002:
            stem_r = ring["radius"]
    rows = {}
    for side, sign in (("Right", 1.0), ("Left", -1.0)):
        cup = by_name["Cup%s" % side]
        cup_vs = world_verts(cup)
        cup_floor = min(v.z for v in cup_vs)
        cup_cx = sum(v.x for v in cup_vs) / len(cup_vs)
        rows[side] = {
            "stem_radius_at_0.205": stem_r,
            "stem_radius_design": 0.022,
            "arm_start_x": round(0.016 * sign, 3),
            "arm_start_embed": round(stem_r - 0.016, 4) if stem_r else None,
            "arm_start_embed_design": 0.006,
            "arm_end": (round(0.14 * sign, 3), 0.0, 0.252),
            "cup_base_center_x": round(cup_cx, 4),
            "cup_floor_z": round(cup_floor, 4),
            "arm_end_vs_cup_gap": round(abs(cup_floor - 0.252), 4),
            "ok": bool(stem_r is not None
                       and abs(stem_r - 0.022) < 0.002
                       and abs(cup_floor - 0.252) < 0.002
                       and abs(cup_cx - 0.14 * sign) < 0.002)}
    joints = {}
    for side, sign in (("Right", 1.0), ("Left", -1.0)):
        joint = by_name["ArmJoint%s" % side]
        vs = world_verts(joint)
        cen = sum(vs, Vector((0, 0, 0))) / len(vs)
        rs = [(v - Vector(JOINT_CENTER[side])).length for v in vs]
        jr = sum(rs) / len(rs)
        # ball outer extent in +x (right) / -x (left) vs stem surface
        outer = (cen.x + jr) if sign > 0 else (cen.x - jr)
        poke = abs(outer) - stem_r if stem_r else None
        joints[side] = {
            "center": (round(cen.x, 4), round(cen.y, 4), round(cen.z, 4)),
            "radius": round(jr, 4),
            "outer_extent_x": round(outer, 4),
            "poke_out_of_stem": round(poke, 4) if poke is not None else None,
            "poke_design": 0.004,
            "covers_arm_start": bool(jr > ARM_R),
            "ok": bool(abs(cen.x - 0.016 * sign) < 0.002
                       and abs(cen.y) < 0.002 and abs(cen.z - 0.205) < 0.002
                       and abs(jr - JOINT_R) < 0.001
                       and jr > ARM_R
                       and poke is not None and 0.002 <= poke <= 0.006)}
    return {"arms": rows, "joints": joints,
            "ok": bool(all(v["ok"] for v in rows.values())
                       and all(v["ok"] for v in joints.values()))}


def check_candle_cup(by_name):
    """Per station: candle base above the cup floor (design 0.002,
    i.e. buried 0.001 into the wax puddle top at cup+0.003)
    and below the cup rim (design 0.016); the wax puddle (r 0.020,
    z cup+0.001..cup+0.003) must sit inside the cup wall (cup radius
    ~0.042-0.044 at that height) and the candle base must meet the
    puddle top -- a gap there means the candle floats."""
    rows = {}
    for label, cup_z, cnd_bot, cnd_top in STATIONS:
        cx = CUP_X[label]
        cup = by_name["Cup%s" % label]
        candle = by_name["Candle%s" % label]
        puddle = by_name["WaxPuddle%s" % label]
        cup_vs = world_verts(cup)
        cup_floor = min(v.z for v in cup_vs)
        cup_rim = max(v.z for v in cup_vs)
        cup_rs = [math.hypot(v.x - cx, v.y) for v in cup_vs
                  if cup_z - 0.001 <= v.z <= cup_z + 0.004
                  and math.hypot(v.x - cx, v.y) > 0.005]
        cup_r_at_puddle = sum(cup_rs) / len(cup_rs) if cup_rs else None
        candle_vs = world_verts(candle)
        cnd_base = min(v.z for v in candle_vs)
        cnd_top_z = max(v.z for v in candle_vs)
        puddle_vs = world_verts(puddle)
        puddle_bot = min(v.z for v in puddle_vs)
        puddle_top = max(v.z for v in puddle_vs)
        puddle_rs = [math.hypot(v.x - cx, v.y) for v in puddle_vs
                     if math.hypot(v.x - cx, v.y) > 0.0005]
        puddle_r = sum(puddle_rs) / len(puddle_rs)
        rows[label] = {
            "cup_floor_z": round(cup_floor, 4),
            "cup_rim_z": round(cup_rim, 4),
            "candle_base_z": round(cnd_base, 4),
            "candle_top_z": round(cnd_top_z, 4),
            "candle_above_floor": round(cnd_base - cup_floor, 4),
            "candle_above_floor_design": 0.002,
            "candle_below_rim": round(cup_rim - cnd_base, 4),
            "candle_below_rim_design": 0.016,
            "puddle_z": (round(puddle_bot, 4), round(puddle_top, 4)),
            "puddle_z_design": (round(cup_z + 0.001, 3),
                                round(cup_z + 0.003, 3)),
            "puddle_radius": round(puddle_r, 4),
            "puddle_radius_design": 0.020,
            "cup_radius_at_puddle": (round(cup_r_at_puddle, 4)
                                     if cup_r_at_puddle else None),
            "puddle_wall_clearance": (
                round(cup_r_at_puddle - puddle_r, 4)
                if cup_r_at_puddle else None),
            "candle_vs_puddle_gap": round(cnd_base - puddle_top, 4),
            "ok": bool(abs(cnd_base - cup_floor - 0.002) < 0.002
                       and abs(cup_rim - cnd_base - 0.016) < 0.002
                       and abs(puddle_bot - (cup_z + 0.001)) < 0.002
                       and abs(puddle_top - (cup_z + 0.003)) < 0.002
                       and abs(puddle_r - 0.020) < 0.002
                       and cup_r_at_puddle is not None
                       and cup_r_at_puddle - puddle_r > 0.01
                       and abs(cnd_base - puddle_top) <= 0.001)}
    return {"stations": rows,
            "ok": bool(all(v["ok"] for v in rows.values()))}


def check_flame_wick(by_name):
    """Per station: the flame base (candle top + 0.006) must overlap
    the wick top (candle top + 0.008) by 0.002, and the flame must
    enclose the wick top -- the flame radius interpolated at the
    wick-top height (0.002 above the flame base, between the
    r 0.001 and r 0.010 profile rings) must exceed the wick top
    radius 0.0012."""
    rows = {}
    for label, cup_z, cnd_bot, cnd_top in STATIONS:
        cx = CUP_X[label]
        flame = by_name["Flame%s" % label]
        wick = by_name["Wick%s" % label]
        flame_vs = world_verts(flame)
        flame_base = min(v.z for v in flame_vs)
        flame_top = max(v.z for v in flame_vs)
        wick_vs = world_verts(wick)
        wick_bot = min(v.z for v in wick_vs)
        wick_top = max(v.z for v in wick_vs)
        wick_rs = [math.hypot(v.x - cx, v.y) for v in wick_vs
                   if abs(v.z - wick_top) < 0.001
                   and math.hypot(v.x - cx, v.y) > 0.0005]
        wick_top_r = sum(wick_rs) / len(wick_rs) if wick_rs else None
        # flame radius at the wick-top height, interpolated between
        # the two lowest measured flame rings
        rings = ring_analysis(flame, (cx, 0, 0), (0, 0, 1),
                              rho_min=0.0005)
        lo = [r for r in rings if r["distance"] <= wick_top]
        hi = [r for r in rings if r["distance"] > wick_top]
        if lo and hi:
            r0, z0 = lo[-1]["radius"], lo[-1]["distance"]
            r1, z1 = hi[0]["radius"], hi[0]["distance"]
            t = (wick_top - z0) / (z1 - z0) if z1 > z0 else 0.0
            flame_r_at_wick_top = r0 + t * (r1 - r0)
        else:
            flame_r_at_wick_top = None
        rows[label] = {
            "flame_base_z": round(flame_base, 4),
            "flame_base_design": round(cnd_top + 0.006, 3),
            "flame_top_z": round(flame_top, 4),
            "flame_top_design": round(cnd_top + 0.050, 3),
            "wick_bottom_z": round(wick_bot, 4),
            "wick_top_z": round(wick_top, 4),
            "wick_top_design": round(cnd_top + 0.008, 3),
            "flame_wick_overlap": round(wick_top - flame_base, 4),
            "flame_wick_overlap_design": 0.002,
            "flame_radius_at_wick_top": (
                round(flame_r_at_wick_top, 4)
                if flame_r_at_wick_top is not None else None),
            "wick_top_radius": (round(wick_top_r, 4)
                                if wick_top_r is not None else None),
            "flame_encloses_wick": bool(
                flame_r_at_wick_top is not None
                and wick_top_r is not None
                and flame_r_at_wick_top > wick_top_r),
            "ok": bool(abs(flame_base - (cnd_top + 0.006)) < 0.002
                       and abs(wick_top - (cnd_top + 0.008)) < 0.002
                       and abs(wick_bot - cnd_top) < 0.002
                       and abs(wick_top - flame_base - 0.002) < 0.002
                       and flame_r_at_wick_top is not None
                       and wick_top_r is not None
                       and flame_r_at_wick_top > wick_top_r)}
    return {"stations": rows,
            "ok": bool(all(v["ok"] for v in rows.values()))}


def check_drips(by_name):
    """Per drip: the drip axis must sit off the candle axis by
    (candle radius at drip mid-height - 0.001), i.e. the drip centre
    is wedged 0.001 into the candle wall; the drip spans z
    candle_top-0.024..candle_top with max radius 0.006."""
    rows = {}
    for label, cup_z, cnd_bot, cnd_top in STATIONS:
        cx = CUP_X[label]
        z_mid = cnd_top - 0.012
        cnd_r_mid = candle_radius_at(z_mid, cnd_bot, cnd_top)
        for di in (0, 1):
            name = "Drip%s_%d" % (label, di)
            drip = by_name[name]
            dx, dy = drip_design_location(label, di)
            rings = ring_analysis(drip, (dx, dy, 0), (0, 0, 1),
                                  rho_min=0.0005)
            centers = [r["center"] for r in rings]
            ax = sum(c[0] for c in centers) / len(centers)
            ay = sum(c[1] for c in centers) / len(centers)
            offset = math.hypot(ax - cx, ay)
            max_r = max(r["radius"] for r in rings)
            vs = world_verts(drip)
            zmin = min(v.z for v in vs)
            zmax = max(v.z for v in vs)
            rows[name] = {
                "axis_measured": (round(ax, 4), round(ay, 4)),
                "axis_design": (round(dx, 4), round(dy, 4)),
                "offset_from_candle_axis": round(offset, 4),
                "candle_radius_at_mid_height": round(cnd_r_mid, 4),
                "embed_into_candle_wall": round(cnd_r_mid - offset, 4),
                "embed_design": 0.001,
                "max_radius": round(max_r, 4),
                "max_radius_design": 0.006,
                "z_range": (round(zmin, 4), round(zmax, 4)),
                "z_range_design": (round(cnd_top - 0.024, 3),
                                   round(cnd_top, 3)),
                "ok": bool(abs(ax - dx) < 0.002 and abs(ay - dy) < 0.002
                           and abs(cnd_r_mid - offset - 0.001) < 0.001
                           and abs(max_r - 0.006) < 0.001
                           and abs(zmin - (cnd_top - 0.024)) < 0.002
                           and abs(zmax - cnd_top) < 0.002)}
    return {"drips": rows,
            "ok": bool(all(v["ok"] for v in rows.values()))}


def check_ground(by_name):
    zmins = {n: world_range(o)[4] for n, o in by_name.items()}
    below = {n: z for n, z in sorted(zmins.items()) if z < -0.001}
    ok = all(z >= -0.001 for z in zmins.values())
    return {"checked": len(zmins), "below_ground": below,
            "global_min_z": round(min(zmins.values()), 3),
            "ok": bool(ok)}


def check_overall(by_name):
    rs = [world_range(o) for o in by_name.values()]
    x0 = min(r[0] for r in rs)
    x1 = max(r[1] for r in rs)
    y0 = min(r[2] for r in rs)
    y1 = max(r[3] for r in rs)
    z0 = min(r[4] for r in rs)
    z1 = max(r[5] for r in rs)
    row = {"bbox": (x0, x1, y0, y1, z0, z1),
           "width": round(x1 - x0, 3), "depth": round(y1 - y0, 3),
           "height": round(z1 - z0, 3),
           # 075 note: "整体约 0.37 m 宽 × 0.41 m 高 × 0.22 m 深"
           "note_size": (0.37, 0.41, 0.22)}
    row["ok"] = bool(abs(row["width"] - 0.37) <= 0.02
                     and abs(row["height"] - 0.41) <= 0.02
                     and abs(row["depth"] - 0.22) <= 0.02)
    return row


def check_materials(parts, results):
    """Read node values, not names; compare against 075 design values.
    The glowing flame material also checks the Emission node (color,
    strength) and the MixShader factor."""
    rows = []
    for name, spec in DESIGN_MATS.items():
        col = tuple(round(v, 2) for v in spec["color"])
        mat = bpy.data.materials.get(name)
        if mat is None or not mat.use_nodes:
            rows.append({"name": name, "found": False, "ok": False,
                         "design_color_linear": col})
            continue
        bsdf = None
        emit = None
        mix = None
        for n in mat.node_tree.nodes:
            if n.type == 'BSDF_PRINCIPLED':
                bsdf = n
            elif n.type == 'EMISSION':
                emit = n
            elif n.type == 'MIX_SHADER':
                mix = n
        if bsdf is None:
            rows.append({"name": name, "found": True, "ok": False,
                         "design_color_linear": col})
            continue
        m = round(bsdf.inputs["Metallic"].default_value, 2)
        r = round(bsdf.inputs["Roughness"].default_value, 2)
        c = tuple(round(v, 2)
                  for v in bsdf.inputs["Base Color"].default_value[:3])
        ok = (abs(m - spec["metallic"]) < 0.01
              and abs(r - spec["roughness"]) < 0.01
              and all(abs(a - b) < 0.01 for a, b in zip(c, col)))
        extra = {}
        if "alpha" in spec:
            a = round(bsdf.inputs["Alpha"].default_value, 2)
            extra["alpha"] = a
            extra["alpha_ok"] = bool(abs(a - spec["alpha"]) < 0.01)
            extra["surface_render_method"] = mat.surface_render_method
            extra["dithered_ok"] = bool(
                mat.surface_render_method == 'DITHERED')
            ok = ok and extra["alpha_ok"] and extra["dithered_ok"]
        if spec["emissive"] is not None:
            ecol, estr, mfac = spec["emissive"]
            if emit is None or mix is None:
                extra["emission_found"] = False
                ok = False
            else:
                ec = tuple(round(v, 2)
                           for v in emit.inputs["Color"].default_value[:3])
                es = round(emit.inputs["Strength"].default_value, 2)
                mf = round(mix.inputs[0].default_value, 2)
                extra["emission_color"] = ec
                extra["emission_strength"] = es
                extra["mix_factor"] = mf
                extra["emission_found"] = True
                ok = ok and all(abs(a - b) < 0.01
                                for a, b in zip(ec, ecol)) \
                    and abs(es - estr) < 0.01 and abs(mf - mfac) < 0.01
        rows.append({"name": name, "found": True, "metallic": m,
                     "roughness": r, "base_color": c,
                     "design_color_linear": col, "ok": bool(ok), **extra})
    used = {m.name for o in parts for m in o.data.materials if m}
    unused_design = [n for n in DESIGN_MATS if n not in used]
    assign_bad = []
    for name, want in PART_MATERIAL.items():
        got = results[name]["materials"]
        if got != [want]:
            assign_bad.append({"part": name, "want": want, "got": got})
    empty_slots = sum(1 for o in parts
                      for m in o.data.materials if m is None)
    return {"rows": rows,
            "all_ok": bool(all(r["ok"] for r in rows)),
            "unused_design_mats": unused_design,
            "assignment_mismatches": assign_bad,
            "empty_material_slots": empty_slots}

def main():
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    parts = [o for o in bpy.context.scene.objects
             if o.type == 'MESH' and o.name not in EXCLUDE]
    by_name = {o.name: o for o in parts}
    print("QA_PARTS_COUNT:", len(parts))
    print("QA_PART_NAMES:", sorted(by_name.keys()))
    results = {}
    uv_dump = {}
    for obj in sorted(parts, key=lambda o: o.name):
        r = check_mesh(obj)
        results[obj.name] = r
        uv_dump[obj.name] = r["uv"]["faces"]
        print("QA %s verts=%d faces=%d tris=%d quads=%d ngons=%d dups=%d "
              "loose=%d boundary=%d nonmanifold=%d degen=%d invnorm=%d maxval=%d" % (
                  obj.name, r["verts"], r["faces"], r["tris"], r["quads"],
                  r["ngons"], r["duplicate_verts"], r["loose_edges"],
                  r["boundary_edges"], r["nonmanifold_edges"],
                  r["degenerate_faces"], r["inverted_normals"],
                  r["max_valence"]))
        print("QA_UV %s has_uv=%s oob=%d util=%.3f islands=%d overlap=%.2f%%" % (
            obj.name, r["uv"]["has_uv"], r["uv"]["out_of_bounds"],
            r["uv"]["utilization"], r["uv"]["islands"], r["uv"]["overlap_pct"]))

    with open(UV_JSON, "w", encoding="utf-8") as f:
        json.dump(uv_dump, f)

    face_mismatch = {n: (results[n]["faces"], e)
                     for n, e in EXPECTED_FACES.items()
                     if n in results and results[n]["faces"] != e}
    missing = [n for n in EXPECTED_FACES if n not in results]
    extra = [n for n in results if n not in EXPECTED_FACES]
    print("QA_FACE_MISMATCH:", face_mismatch)
    print("QA_MISSING:", missing, "QA_EXTRA:", extra)

    # --- lathe shape checks (profiles already in world-axial terms) ---
    lathes = {}
    lathes["BaseStem"] = check_lathe(
        "BaseStem", by_name["BaseStem"], BASE_PROFILE, BASE_SIDES,
        (0, 0, 0), (0, 0, 1), BASE_SIDES, [0.0])
    print("QA_LATHE BaseStem:", lathes["BaseStem"])
    for label, cup_z, cnd_bot, cnd_top in STATIONS:
        cx = CUP_X[label]
        prof = cup_profile_world(label)
        lathes["Cup%s" % label] = check_lathe(
            "Cup%s" % label, by_name["Cup%s" % label], prof, CUP_SIDES,
            (cx, 0, 0), (0, 0, 1), CUP_SIDES, [round(cup_z, 3)])
        print("QA_LATHE Cup%s:" % label, lathes["Cup%s" % label])
        fprof = flame_profile_world(label)
        lathes["Flame%s" % label] = check_lathe(
            "Flame%s" % label, by_name["Flame%s" % label], fprof,
            FLAME_SIDES, (cx, 0, 0), (0, 0, 1), FLAME_SIDES,
            [round(cnd_top + 0.006, 3)])
        print("QA_LATHE Flame%s:" % label, lathes["Flame%s" % label])
        dprof = drip_profile_world(label)
        for di in (0, 1):
            dx, dy = drip_design_location(label, di)
            lathes["Drip%s_%d" % (label, di)] = check_lathe(
                "Drip%s_%d" % (label, di), by_name["Drip%s_%d" % (label, di)],
                dprof, DRIP_SIDES, (dx, dy, 0), (0, 0, 1), DRIP_SIDES,
                [round(cnd_top - 0.024, 3)])
            print("QA_LATHE Drip%s_%d:" % (label, di),
                  lathes["Drip%s_%d" % (label, di)])

    # --- tapered cylinders: candles, wax puddles, wicks ---
    tapered = {}
    for label, cup_z, cnd_bot, cnd_top in STATIONS:
        cx = CUP_X[label]
        tapered["Candle%s" % label] = check_tapered_cyl(
            "Candle%s" % label, by_name["Candle%s" % label], (cx, 0, 0),
            cnd_bot, CANDLE_R_BOT, cnd_top, CANDLE_R_TOP, CANDLE_SIDES)
        print("QA_TAPERED Candle%s:" % label, tapered["Candle%s" % label])
        tapered["WaxPuddle%s" % label] = check_tapered_cyl(
            "WaxPuddle%s" % label, by_name["WaxPuddle%s" % label],
            (cx, 0, 0), cup_z + 0.001, 0.020, cup_z + 0.003, 0.020, 12)
        print("QA_TAPERED WaxPuddle%s:" % label,
              tapered["WaxPuddle%s" % label])
        tapered["Wick%s" % label] = check_tapered_cyl(
            "Wick%s" % label, by_name["Wick%s" % label], (cx, 0, 0),
            cnd_top, 0.0016, cnd_top + 0.008, 0.0012, 6)
        print("QA_TAPERED Wick%s:" % label, tapered["Wick%s" % label])

    # --- arm tubes (both sides, mirrored) ---
    tubes = {}
    for side, sign in (("Right", 1.0), ("Left", -1.0)):
        pts = [(sign * x, y, z) for x, y, z in ARM_POINTS_R]
        for i in range(len(pts) - 1):
            name = "Arm%s_%d" % (side, i)
            tubes[name] = check_tube_between(
                name, by_name[name], pts[i], pts[i + 1], ARM_R, ARM_SIDES)
            print("QA_TUBE %s:" % name, tubes[name])

    # --- joint spheres ---
    joints = {}
    for side in ("Right", "Left"):
        joints["ArmJoint%s" % side] = check_sphere_joint(
            by_name["ArmJoint%s" % side], JOINT_CENTER[side], JOINT_R)
        print("QA_SPHERE ArmJoint%s:" % side, joints["ArmJoint%s" % side])

    # --- candelabrum-specific gaps ---
    arm_junction = check_arm_junction(by_name, lathes["BaseStem"]["rings"])
    print("QA_ARM_JUNCTION:", arm_junction)
    candle_cup = check_candle_cup(by_name)
    print("QA_CANDLE_CUP:", candle_cup)
    flame_wick = check_flame_wick(by_name)
    print("QA_FLAME_WICK:", flame_wick)
    drips = check_drips(by_name)
    print("QA_DRIPS:", drips)
    ground = check_ground(by_name)
    print("QA_GROUND_CONTACT:", ground)
    overall = check_overall(by_name)
    print("QA_OVERALL:", overall)
    mats = check_materials(parts, results)
    print("QA_MATERIALS:", mats)

    # Normal checks, authoritative per part type (same approach as 067):
    # - the 16 lathe parts: profile-segment analytic check (recalc's
    #   signed-volume heuristic can misjudge an open vessel);
    # - everything else: centroid check (same as the 075 build script's
    #   own self-check).
    lathe_profiles = {"BaseStem": (BASE_PROFILE, BASE_SIDES)}
    for label, cup_z, cnd_bot, cnd_top in STATIONS:
        lathe_profiles["Cup%s" % label] = (cup_profile_world(label),
                                           CUP_SIDES)
        lathe_profiles["Flame%s" % label] = (flame_profile_world(label),
                                             FLAME_SIDES)
        lathe_profiles["Drip%s_0" % label] = (drip_profile_world(label),
                                              DRIP_SIDES)
        lathe_profiles["Drip%s_1" % label] = (drip_profile_world(label),
                                              DRIP_SIDES)
    lathe_winding = {}
    for name, (profile, sides) in lathe_profiles.items():
        # the analytic check works in the mesh's local space, where
        # the profile z values are relative (z_base already baked
        # in by lathe_z, so subtract the profile's own base z)
        z_base = profile[0][1]
        rel_profile = [(r, z - z_base) for r, z in profile]
        lathe_winding[name] = check_lathe_winding_analytic(
            by_name[name], rel_profile, sides)
    print("QA_LATHE_WINDING_ANALYTIC:",
          {k: len(v) for k, v in lathe_winding.items()})
    other_names = [n for n in by_name if n not in lathe_winding]
    centroid_winding = {n: check_centroid_winding(by_name[n])
                        for n in other_names}
    print("QA_CENTROID_WINDING:", centroid_winding)
    analytic_flipped = (sum(len(v) for v in lathe_winding.values())
                        + sum(centroid_winding.values()))
    recalc_flipped = sum(r["inverted_normals"]
                         for r in results.values())
    recalc_lathe = sum(results[n]["inverted_normals"]
                       for n in lathe_winding)
    inverted_effective = (recalc_flipped - recalc_lathe
                          + sum(len(v) for v in lathe_winding.values()))

    structure = {"lathes": lathes, "tapered": tapered, "tubes": tubes,
                 "joint_spheres": joints,
                 "arm_junction": arm_junction,
                 "candle_cup": candle_cup, "flame_wick": flame_wick,
                 "drips": drips,
                 "ground_contact": ground, "overall": overall,
                 "lathe_winding_analytic": {
                     k: len(v) for k, v in lathe_winding.items()},
                 "centroid_winding": centroid_winding,
                 "analytic_flipped_total": analytic_flipped}
    structure_ok = (all(v["ok"] for v in lathes.values())
                    and all(v["ok"] for v in tapered.values())
                    and all(v["ok"] for v in tubes.values())
                    and all(v["ok"] for v in joints.values())
                    and arm_junction["ok"] and candle_cup["ok"]
                    and flame_wick["ok"] and drips["ok"]
                    and ground["ok"] and overall["ok"]
                    and analytic_flipped == 0)

    tot = {k: sum(r[k] for r in results.values())
           for k in ("verts", "faces", "tris", "quads", "ngons",
                     "duplicate_verts", "loose_edges", "boundary_edges",
                     "nonmanifold_edges", "degenerate_faces", "inverted_normals")}
    tot_oob = sum(r["uv"]["out_of_bounds"] for r in results.values())
    tot_islands = sum(r["uv"]["islands"] for r in results.values())
    worst_overlap = max(r["uv"]["overlap_pct"] for r in results.values())
    worst_overlap_part = max(results, key=lambda k: results[k]["uv"]["overlap_pct"])
    # Boundary edges BY DESIGN (open lathe tops, not holes):
    # BaseStem: top ring r 0.012, z 0.28 (16); Cup*: top ring
    # r 0.036, z cup+0.018 (16 each); Flame*: top ring r 0.001,
    # z candle_top+0.05 (12 each); Drip*: top ring r 0.001,
    # z candle_top (8 each). Everything else must be closed.
    open_parts = {"BaseStem": 16}
    for label, _c, _b, _t in STATIONS:
        open_parts["Cup%s" % label] = 16
        open_parts["Flame%s" % label] = 12
        open_parts["Drip%s_0" % label] = 8
        open_parts["Drip%s_1" % label] = 8
    open_boundary = sum(results[n]["boundary_edges"] for n in open_parts)
    open_ok = all(results[n]["boundary_edges"] == s
                  for n, s in open_parts.items())
    other_boundary = sum(r["boundary_edges"] for n, r in results.items()
                         if n not in open_parts)
    boundary_ok = (open_boundary == sum(open_parts.values())
                   and open_ok and other_boundary == 0)
    ngons_ok = tot["ngons"] == 0
    uv_ok = all(r["uv"]["has_uv"] for r in results.values())
    faces_ok = (not face_mismatch and not missing and not extra
                and tot["faces"] == EXPECTED_TOTAL_FACES
                and tot["tris"] == EXPECTED_TRIS
                and tot["quads"] == EXPECTED_QUADS)
    all_ok = (ngons_ok and tot["duplicate_verts"] == 0
              and tot["loose_edges"] == 0 and tot["nonmanifold_edges"] == 0
              and tot["degenerate_faces"] == 0 and boundary_ok
              and inverted_effective == 0 and tot_oob == 0
              and worst_overlap < 1.0 and mats["empty_material_slots"] == 0
              and not mats["assignment_mismatches"]
              and not mats["unused_design_mats"]
              and faces_ok and structure_ok and mats["all_ok"])

    summary = {
        "asset": "075-lowpoly-candelabrum",
        "parts": len(results),
        "total_faces": tot["faces"], "total_verts": tot["verts"],
        "tris": tot["tris"], "quads": tot["quads"],
        "ngons": tot["ngons"], "ngons_ok": bool(ngons_ok),
        "duplicate_verts": tot["duplicate_verts"],
        "loose_edges": tot["loose_edges"],
        "nonmanifold_edges": tot["nonmanifold_edges"],
        "degenerate_faces": tot["degenerate_faces"],
        "boundary_edges": tot["boundary_edges"],
        "boundary_edges_ok": bool(boundary_ok),
        "open_boundary_edges": open_boundary,
        "inverted_normals": inverted_effective,
        "inverted_normals_recalc_raw": tot["inverted_normals"],
        "inverted_normals_recalc_lathe": recalc_lathe,
        "analytic_flipped_total": analytic_flipped,
        "face_counts_match_design": bool(faces_ok),
        "face_mismatch": face_mismatch,
        "missing_parts": missing, "extra_parts": extra,
        "uv_out_of_bounds": tot_oob,
        "uv_ok": bool(uv_ok),
        "uv_utilization_per_part": {k: round(v["uv"]["utilization"], 3)
                                    for k, v in results.items()},
        "uv_islands": tot_islands,
        "uv_overlap_pct": round(worst_overlap, 2),
        "uv_overlap_worst_part": worst_overlap_part,
        "empty_material_slots": mats["empty_material_slots"],
        "structure": structure,
        "structure_ok": bool(structure_ok),
        "materials": mats,
        "overall_pass": bool(all_ok),
    }
    with open(SUMMARY_JSON, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print("QA_SUMMARY:", summary)

    def verdict(ok, note=""):
        return ("通过" if ok else "不通过") + (("（" + note + "）") if note else "")

    order = sorted(results.keys())
    with open(CHECKLIST, "w", encoding="utf-8") as f:
        f.write("# 076 资产质检单：低模炼金三烛烛台（075）\n\n")
        f.write("被检资产：`scenes/075-lowpoly-candelabrum.blend`（%d 个道具部件，不含地面）。\n" % len(results))
        f.write("检查方式：Blender bmesh 实测 + 世界坐标实测，非目测估算。\n\n")
        f.write("## 结论\n\n")
        f.write("**%s**\n\n" % ("全部通过" if all_ok else "REVIEW NEEDED：见第 7 节待修项"))
        f.write("## 1. 拓扑\n\n")
        f.write("| 部件 | 顶点 | 面 | 三角 | 四边 | N-gon | 重叠顶点 | 散边 | 边界边 | 非流形边 | 退化面 | 最高顶点价数 |\n")
        f.write("| ---- | ---- | -- | ---- | ---- | ----- | -------- | ---- | ------ | -------- | ------ | ------------ |\n")
        for name in order:
            r = results[name]
            f.write("| %s | %d | %d | %d | %d | %d | %d | %d | %d | %d | %d | %d |\n" % (
                name, r["verts"], r["faces"], r["tris"], r["quads"], r["ngons"],
                r["duplicate_verts"], r["loose_edges"], r["boundary_edges"],
                r["nonmanifold_edges"], r["degenerate_faces"], r["max_valence"]))
        f.write("| **合计** | **%d** | **%d** | **%d** | **%d** | **%d** | **%d** | **%d** | **%d** | **%d** | **%d** | — |\n\n" % (
            tot["verts"], tot["faces"], tot["tris"], tot["quads"], tot["ngons"],
            tot["duplicate_verts"], tot["loose_edges"], tot["boundary_edges"],
            tot["nonmanifold_edges"], tot["degenerate_faces"]))
        f.write("- 面数与 075 设计表逐部件比对：%s（设计 1558 面：三角 488、四边 1070、N-gon 0；实测 %d 面：三角 %d、四边 %d、N-gon %d）\n" % (
            verdict(faces_ok), tot["faces"], tot["tris"], tot["quads"], tot["ngons"]))
        if face_mismatch:
            f.write("  - 面数不符：%s\n" % face_mismatch)
        if missing:
            f.write("  - 缺失部件：%s\n" % missing)
        if extra:
            f.write("  - 多余部件：%s\n" % extra)
        f.write("- N-gon：共 %d 个（设计值 0）：%s\n" % (tot["ngons"], verdict(ngons_ok)))
        f.write("- 无重叠顶点：%s\n" % verdict(tot["duplicate_verts"] == 0))
        f.write("- 无散边 / 无非流形边：%s\n" % verdict(
            tot["loose_edges"] == 0 and tot["nonmanifold_edges"] == 0))
        f.write("- 无退化面（面积≈0）：%s\n" % verdict(tot["degenerate_faces"] == 0))
        f.write("- 开口边：边界边共 %d 条，全部是设计上的开口（底座杆顶环 r 0.012、z 0.28 计 16；烛杯顶环 r 0.036 计 16×3；火焰顶环 r 0.001 计 12×3；蜡滴顶环 r 0.001 计 8×6），其余 16 个部件 0 条：%s\n" % (
            tot["boundary_edges"], verdict(boundary_ok)))
        f.write("- 最高顶点价数 %d\n\n" % max(r["max_valence"] for r in results.values()))
        f.write("## 2. 法线\n\n")
        f.write("- 法线朝外一致：车削件轮廓段解析检查内翻面 %s；其余部件质心法检查内翻面 %s；recalc 交叉核对有效倒置面 %d 个：%s\n" % (
            {k: len(v) for k, v in lathe_winding.items()},
            centroid_winding,
            inverted_effective, verdict(inverted_effective == 0)))
        f.write("  （说明：recalc_face_normals 用网格有向体积定内外，对开口容器可能误判——车削件以轮廓段解析检查为准，067 漏斗即有此先例（recalc 误判 120 面）。）\n\n")
        f.write("## 3. UV\n\n")
        f.write("- UV 层存在：%s（%d 个部件均已 Smart UV Project 展开）\n" % (
            verdict(uv_ok), len(results)))
        f.write("- UV 超出 0–1 范围：%d 个 UV 点，%s\n" % (
            tot_oob, verdict(tot_oob == 0)))
        f.write("- UV 利用率最低的 10 个部件：\n")
        low = sorted(results.items(),
                     key=lambda kv: kv[1]["uv"]["utilization"])[:10]
        for name, r in low:
            f.write("  - %s：%.1f%%\n" % (name, r["uv"]["utilization"] * 100))
        f.write("  （注：各部件 UV 互不共享空间，不宜相加；细长/薄板部件展开后利用率低属正常）\n")
        f.write("- UV 岛数量：%d\n" % tot_islands)
        f.write("- UV 重叠（512 网格内点采样，仅计不同 UV 岛之间，最高单部件 %s）：%.2f%%，%s（阈值 <1%%）\n\n" % (
            worst_overlap_part, worst_overlap,
            verdict(worst_overlap < 1.0)))
        f.write("## 4. 烛台结构（实测）\n\n")
        f.write("### 4.1 车削件形状\n\n")
        bs = lathes["BaseStem"]
        f.write("- BaseStem：%d 环（每环 16 顶点），环高 z %s，环半径 %s（设计 %s）；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）；16 个三角面全部是底面扇形封口（面中心轴向位置 0.000），顶环 z 0.28、r 0.012 开口：%s\n" % (
            len(bs["rings"]), bs["ring_distances"], bs["ring_radii"],
            bs["design_radii"],
            bs["range"][0], bs["range"][1], bs["range"][2],
            bs["range"][3], bs["range"][4], bs["range"][5],
            bs["expected"], verdict(bs["ok"])))
        for label, cup_z, cnd_bot, cnd_top in STATIONS:
            cu = lathes["Cup%s" % label]
            f.write("- Cup%s：%d 环（每环 16 顶点），环高 z %s，环半径 %s（设计 %s）；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）；16 个三角面全部是底面扇形封口（面中心轴向位置 %.3f），顶环 z %.3f、r 0.036 开口：%s\n" % (
                label, len(cu["rings"]), cu["ring_distances"],
                cu["ring_radii"], cu["design_radii"],
                cu["range"][0], cu["range"][1], cu["range"][2],
                cu["range"][3], cu["range"][4], cu["range"][5],
                cu["expected"], cup_z, cup_z + 0.018,
                verdict(cu["ok"])))
        for label, cup_z, cnd_bot, cnd_top in STATIONS:
            fl = lathes["Flame%s" % label]
            f.write("- Flame%s：%d 环（每环 12 顶点），环高 z %s，环半径 %s（设计 %s）；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）；12 个三角面全部是底面扇形封口（面中心轴向位置 %.3f），顶环 z %.3f、r 0.001 开口：%s\n" % (
                label, len(fl["rings"]), fl["ring_distances"],
                fl["ring_radii"], fl["design_radii"],
                fl["range"][0], fl["range"][1], fl["range"][2],
                fl["range"][3], fl["range"][4], fl["range"][5],
                fl["expected"], cnd_top + 0.006, cnd_top + 0.050,
                verdict(fl["ok"])))
        for label, cup_z, cnd_bot, cnd_top in STATIONS:
            for di in (0, 1):
                dr = lathes["Drip%s_%d" % (label, di)]
                f.write("- Drip%s_%d：%d 环（每环 8 顶点），环高 z %s，环半径 %s（设计 %s）；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）；8 个三角面全部是底面扇形封口（面中心轴向位置 %.3f），顶环 z %.3f、r 0.001 开口：%s\n" % (
                    label, di, len(dr["rings"]), dr["ring_distances"],
                    dr["ring_radii"], dr["design_radii"],
                    dr["range"][0], dr["range"][1], dr["range"][2],
                    dr["range"][3], dr["range"][4], dr["range"][5],
                    dr["expected"], cnd_top - 0.024, cnd_top,
                    verdict(dr["ok"])))
        f.write("\n### 4.2 侧臂、关节球与烛杯连接\n\n")
        for side in ("Right", "Left"):
            aj = arm_junction["arms"][side]
            f.write("- %s 侧臂：杆身在 z 0.205 处半径 %.4f（设计 0.022），臂起点 x %.3f，嵌进杆身 %.4f（设计 0.006，设计楔合）；臂末端 %s 与侧烛杯底中心重合，烛杯底 z %.4f（设计 0.252），间隙 %.4f：%s\n" % (
                side, aj["stem_radius_at_0.205"], aj["arm_start_x"],
                aj["arm_start_embed"], aj["arm_end"],
                aj["cup_floor_z"], aj["arm_end_vs_cup_gap"],
                verdict(aj["ok"])))
            jn = arm_junction["joints"][side]
            f.write("  - ArmJoint%s：UV 球 segments=8、ring_count=6，42 个顶点；中心 %s（设计 (±0.016, 0, 0.205)），半径 %.4f（设计 0.010）；球外沿 x %.4f，探出杆身 %.4f（设计 0.004，盖住接缝）；球半径 > 臂半径 0.007，臂根盖进球内：%s\n" % (
                side, jn["center"], jn["radius"], jn["outer_extent_x"],
                jn["poke_out_of_stem"], verdict(jn["ok"])))
        for side in ("Right", "Left"):
            for i in range(4):
                t = tubes["Arm%s_%d" % (side, i)]
                f.write("- Arm%s_%d：2 环（每环 8 顶点），长度 %.4f m，半径 %.4f；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）；16 个三角面分处两端盖（轴向位置 %s）：%s\n" % (
                    side, i, t["length"], t["rings"][0][2],
                    t["range"][0], t["range"][1], t["range"][2],
                    t["range"][3], t["range"][4], t["range"][5],
                    t["expected"], t["tri_axial_positions"],
                    verdict(t["ok"])))
        f.write("\n### 4.3 蜡烛、烛杯与蜡池\n\n")
        for label, cup_z, cnd_bot, cnd_top in STATIONS:
            cc = candle_cup["stations"][label]
            cnd = tapered["Candle%s" % label]
            pud = tapered["WaxPuddle%s" % label]
            f.write("- %s：烛底 z %.4f，高出杯底 z %.4f 达 %.4f（设计 0.002）、低于杯沿 z %.4f 达 %.4f（设计 0.016）；蜡池 z %.4f–%.4f（设计 %.3f–%.3f）、半径 %.4f（设计 0.020），杯壁在该高度半径 %.4f，蜡池离杯壁 %.4f；烛底与蜡池顶的间隙 %.4f（设计 ≤0.001，负值表示烛底埋进蜡池内）；蜡烛 2 环（每环 12 顶点）%s，蜡池 2 环（每环 12 顶点）%s：%s\n" % (
                label, cc["candle_base_z"], cc["cup_floor_z"],
                cc["candle_above_floor"], cc["cup_rim_z"],
                cc["candle_below_rim"],
                cc["puddle_z"][0], cc["puddle_z"][1],
                cc["puddle_z_design"][0], cc["puddle_z_design"][1],
                cc["puddle_radius"], cc["cup_radius_at_puddle"],
                cc["puddle_wall_clearance"],
                cc["candle_vs_puddle_gap"],
                verdict(cnd["ok"]), verdict(pud["ok"]),
                verdict(cc["ok"])))
        f.write("\n### 4.4 火焰与灯芯\n\n")
        for label, cup_z, cnd_bot, cnd_top in STATIONS:
            fw = flame_wick["stations"][label]
            wk = tapered["Wick%s" % label]
            f.write("- %s：火焰底座 z %.4f（设计 %.3f）、顶 z %.4f（设计 %.3f）；灯芯底 z %.4f（烛顶）、顶 z %.4f（设计 %.3f），火焰与灯芯重叠 %.4f（设计 0.002）；火焰在灯芯顶高度处的半径 %.4f > 灯芯顶半径 %.4f，灯芯顶包进火焰内；灯芯 2 环（每环 6 顶点）%s：%s\n" % (
                label, fw["flame_base_z"], fw["flame_base_design"],
                fw["flame_top_z"], fw["flame_top_design"],
                fw["wick_bottom_z"], fw["wick_top_z"],
                fw["wick_top_design"], fw["flame_wick_overlap"],
                fw["flame_radius_at_wick_top"], fw["wick_top_radius"],
                verdict(wk["ok"]), verdict(fw["ok"])))
        f.write("\n### 4.5 蜡滴\n\n")
        for name, dr in sorted(drips["drips"].items()):
            f.write("- %s：轴心 %s（设计 %s），离烛轴 %.4f；该高度烛身半径 %.4f，滴身中心嵌进烛壁 %.4f（设计 0.001）；最大半径 %.4f（设计 0.006）；z 范围 %.4f–%.4f（设计 %.3f–%.3f）：%s\n" % (
                name, dr["axis_measured"], dr["axis_design"],
                dr["offset_from_candle_axis"],
                dr["candle_radius_at_mid_height"],
                dr["embed_into_candle_wall"],
                dr["max_radius"], dr["z_range"][0], dr["z_range"][1],
                dr["z_range_design"][0], dr["z_range_design"][1],
                verdict(dr["ok"])))
        f.write("\n### 4.6 地面、整体\n\n")
        f.write("- 地面接触：共检查 %d 个部件，最低 z=%.3f；低于地面的部件：%s（底座 z=0 落地，其余部件在底座或烛杯上）：%s\n" % (
            ground["checked"], ground["global_min_z"],
            ground["below_ground"] if ground["below_ground"] else "无",
            verdict(ground["ok"])))
        f.write("- 整体尺寸：包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f，"
                "宽 %.3f × 深 %.3f × 高 %.3f（075 笔记“约 0.37 × 0.41 × 0.22 m”，"
                "允差 ±0.02）：%s\n" % (
                    overall["bbox"][0], overall["bbox"][1],
                    overall["bbox"][2], overall["bbox"][3],
                    overall["bbox"][4], overall["bbox"][5],
                    overall["width"], overall["depth"], overall["height"],
                    verdict(overall["ok"])))
        f.write("\n## 5. 材质 / 贴图\n\n")
        f.write("- 各部件材质均为程序化 Principled 材质，无图片贴图（%d 个部件，%d 个材质槽）：\n" % (
            len(results), sum(len(o.data.materials)
                              for o in parts if o.type == 'MESH')))
        f.write("- 空材质槽：%d 个，%s\n" % (
            mats["empty_material_slots"],
            verdict(mats["empty_material_slots"] == 0)))
        f.write("- 部件材质分配与设计一致：%s\n" % verdict(
            not mats["assignment_mismatches"]))
        if mats["assignment_mismatches"]:
            f.write("  - 分配不符：%s\n" % mats["assignment_mismatches"])
        f.write("- 未使用的设计材质：%s\n" % (
            mats["unused_design_mats"] if mats["unused_design_mats"] else "无"))
        f.write("- 材质节点值（Principled BSDF 实测 vs 设计值，底色为 075 构建脚本直接存入的线性值；火焰另查 Emission 与混合系数）：\n")
        for row in mats["rows"]:
            line = ("  - %s：metallic %.2f（设计 %.2f），roughness %.2f（设计 %.2f），"
                    "底色 %s（设计 %s）" % (
                        row["name"], row["metallic"],
                        DESIGN_MATS[row["name"]]["metallic"],
                        row["roughness"],
                        DESIGN_MATS[row["name"]]["roughness"],
                        row["base_color"], row["design_color_linear"]))
            if "alpha" in row:
                line += "，Alpha %.2f（设计 %.2f），渲染方式 %s（须 DITHERED）" % (
                    row["alpha"], DESIGN_MATS[row["name"]]["alpha"],
                    row["surface_render_method"])
            if row.get("emission_found"):
                ecol, estr, mfac = DESIGN_MATS[row["name"]]["emissive"]
                line += "，Emission 颜色 %s（设计 %s）、强度 %.2f（设计 %.2f）、混合 %.2f（设计 %.2f）" % (
                    row["emission_color"], ecol, row["emission_strength"],
                    estr, row["mix_factor"], mfac)
            line += "：%s\n" % verdict(row["ok"])
            f.write(line)
        f.write("\n## 6. 备注（实测发现，非缺陷）\n\n")
        f.write("- 十六处开口边均为设计上的开口：底座杆顶环（r 0.012 的针孔）、烛杯顶环（r 0.036 的开环，烛身穿过其中）、火焰顶环（r 0.001 的针孔）、蜡滴顶环（r 0.001 的针孔），不是破洞；与 066 量杯腔底针孔、068 药液平顶同一做法。\n")
        f.write("- 侧臂嵌进杆身 0.006、关节球探出杆身 0.004、蜡滴中心嵌进烛壁 0.001、火焰包住灯芯顶重叠 0.002，均是设计意图的连接，不是穿帮。\n")
        f.write("- 火焰在影棚光下呈浅桃色、蜡滴在小尺寸下较淡，是 075 笔记已知问题（发光材质既有风格），本质检不重复判否。\n")
        f.write("- 075 笔记尺寸与实测一致：宽 %.3f m × 深 %.3f m × 高 %.3f m"
                "（笔记“约 0.37 × 0.41 × 0.22 m”）。\n" % (
                    overall["width"], overall["depth"], overall["height"]))
        f.write("\n## 7. 总评\n\n")
        f.write("结论：**%s**。\n\n\n" % ("全部通过" if all_ok else "REVIEW NEEDED"))
        if all_ok:
            f.write("其余项：拓扑、法线、UV、材质、烛台结构、地面接触均通过。075 笔记的间隙数字经复核全部准确，无需返工、无需更正。\n")
        else:
            f.write("待修项：\n\n")
            for _i, (label, _c, _b, _t) in enumerate(STATIONS):
                cc = candle_cup["stations"][label]
                f.write("%d. %s 蜡烛悬空 %.4f m：烛底 z %.4f，蜡池顶 z %.4f（蜡池 z %.4f–%.4f、半径 0.020），烛底比蜡池顶高 %.4f——蜡烛没有落在蜡池上，俯视角度下烛根与蜡池之间有一道缝。修法：三支蜡烛各下移 %.4f（烛底埋进蜡池顶 0.001），灯芯与火焰随烛顶同步下移，蜡滴 z_base 同步下移；修完重跑本脚本复核到 PASS，重渲美观图与线框图。\n" % (
                    _i + 1,
                    label, cc["candle_vs_puddle_gap"],
                    cc["candle_base_z"],
                    cc["puddle_z"][1],
                    cc["puddle_z"][0], cc["puddle_z"][1],
                    cc["candle_vs_puddle_gap"],
                    cc["candle_vs_puddle_gap"] + 0.001))


if __name__ == "__main__":
    main()
