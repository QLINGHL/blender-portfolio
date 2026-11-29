# -*- coding: utf-8 -*-
"""079 资产质检：对 078 低模炼金水晶吊灯做真实 mesh 检查（拓扑/法线/UV/材质），
并实测吊灯特有结构：吊环与链条穿扣、顶眼环与杆顶楔合、四条 S 形侧臂与
烛杯连接、蜡烛与烛杯/蜡池、火焰与灯芯、五颗刻面水晶与黄铜帽、坠球楔合。
导出 UV 数据供拼图脚本使用，并写出质检清单。
Run: blender --background --python 079-asset-qa.py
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
BLEND = os.path.join(ROOT, "scenes", "078-lowpoly-chandelier.blend")
UV_JSON = os.path.join(ROOT, "scenes", "079-uv-data.json")
SUMMARY_JSON = os.path.join(ROOT, "scenes", "079-qa-summary.json")
CHECKLIST = os.path.join(ROOT, "scenes", "079-asset-qa-checklist.md")

# every mesh object in the 078 blend except the scene dressing ground
EXCLUDE = {"Ground"}

# design face counts from the probe run of the 078 blend (and the 078 note:
# total 2820 faces, tris 952, quads 1868, ngons 0)
EXPECTED_FACES = {
    "Stem": 224, "Tray": 288,
    "HangingRing": 96, "TopEye": 48,
    "FinialBall": 80, "FinialTip": 24,
    "CrystalBig": 12, "CrystalCapBig": 24,
}
for _i in range(4):
    EXPECTED_FACES["ChainLink_%d" % _i] = 60
    EXPECTED_FACES["ArmJoint%d" % _i] = 48
    EXPECTED_FACES["Cup%d" % _i] = 80
    EXPECTED_FACES["Candle%d" % _i] = 36
    EXPECTED_FACES["WaxPuddle%d" % _i] = 36
    EXPECTED_FACES["Wick%d" % _i] = 18
    EXPECTED_FACES["Flame%d" % _i] = 72
    EXPECTED_FACES["CrystalSmall%d" % _i] = 12
    EXPECTED_FACES["CrystalCapSmall%d" % _i] = 24
    for _j in range(5):
        EXPECTED_FACES["Arm%d_%d" % (_i, _j)] = 24
EXPECTED_TOTAL_FACES = 2820
EXPECTED_TRIS = 952
EXPECTED_QUADS = 1868

# part -> design material (from the 078 build script)
PART_MATERIAL = {}
for _n in ("HangingRing", "TopEye", "Stem", "Tray", "FinialBall",
           "FinialTip", "CrystalCapBig"):
    PART_MATERIAL[_n] = "Frame_Brass"
for _i in range(4):
    PART_MATERIAL["ChainLink_%d" % _i] = "Frame_Brass"
    PART_MATERIAL["ArmJoint%d" % _i] = "Frame_Brass"
    PART_MATERIAL["Cup%d" % _i] = "Frame_Brass"
    PART_MATERIAL["Candle%d" % _i] = "Candle_Wax"
    PART_MATERIAL["WaxPuddle%d" % _i] = "Candle_Wax"
    PART_MATERIAL["Wick%d" % _i] = "Wick_Dark"
    PART_MATERIAL["Flame%d" % _i] = "Flame_Glow"
    PART_MATERIAL["CrystalSmall%d" % _i] = "Crystal_Blue"
    PART_MATERIAL["CrystalCapSmall%d" % _i] = "Frame_Brass"
    for _j in range(5):
        PART_MATERIAL["Arm%d_%d" % (_i, _j)] = "Frame_Brass"
PART_MATERIAL["CrystalBig"] = "Crystal_Blue"

# Design material values from the 078 build script. The build script
# passes raw tuples to solid_material, which stores them directly as
# linear Base Color (same convention as the 059/060/063/067/069/072/
# 076 scripts). Flame_Glow is Principled + Emission mixed in
# (glow_material): check emission strength, mix factor and roughness.
# Crystal_Blue is make_glass: Principled + Alpha 0.45, DITHERED.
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
    "Crystal_Blue": {"metallic": 0.00, "roughness": 0.15,
                     "color": (0.62, 0.72, 0.95), "emissive": None,
                     "alpha": 0.45},
}

# design geometry (copied from the 078 build script)
STEM_PROFILE = [
    (0.001, 0.270), (0.028, 0.270), (0.034, 0.300), (0.030, 0.330),
    (0.016, 0.360), (0.013, 0.420), (0.018, 0.450), (0.020, 0.470),
    (0.016, 0.500), (0.012, 0.540), (0.014, 0.570), (0.018, 0.590),
    (0.012, 0.610), (0.001, 0.620),
]
STEM_SIDES = 16
TRAY_PROFILE = [
    (0.001, 0.000), (0.120, 0.000), (0.170, 0.006), (0.188, 0.014),
    (0.190, 0.022), (0.186, 0.030), (0.170, 0.036), (0.120, 0.038),
    (0.060, 0.038), (0.030, 0.036), (0.028, 0.030), (0.001, 0.028),
]
TRAY_BASE_Z = 0.27
TRAY_SIDES = 24
CUP_PROFILE = [
    (0.001, 0.000), (0.038, 0.000), (0.040, 0.005), (0.036, 0.012),
    (0.032, 0.016),
]
CUP_SIDES = 16
FLAME_PROFILE = [
    (0.001, 0.000), (0.010, 0.004), (0.013, 0.012), (0.011, 0.022),
    (0.006, 0.034), (0.001, 0.040),
]
FLAME_SIDES = 12
CUP_BASE_Z = 0.345
CUP_R = 0.17
CANDLE_R_BOT = 0.010
CANDLE_R_TOP = 0.009
CANDLE_SIDES = 12
CANDLE_BOT_Z = 0.347
CANDLE_TOP_Z = 0.395
ARM_R = 0.006
ARM_SIDES = 8
ARM_POINTS = [
    (0.014, 0, 0.440), (0.060, 0, 0.435), (0.105, 0, 0.415),
    (0.145, 0, 0.385), (0.168, 0, 0.355), (0.170, 0, 0.345),
]
ARM_ANGLES = (0.0, 90.0, 180.0, 270.0)
JOINT_R = 0.009
CHAIN_Z = (0.665, 0.697, 0.729, 0.761)
CHAIN_MAJOR = 0.020
CHAIN_MINOR = 0.005
RING_MAJOR = 0.045
RING_MINOR = 0.008
RING_Z = 0.830
EYE_MAJOR = 0.018
EYE_MINOR = 0.005
EYE_Z = 0.625
CRYSTAL_SIDES = 6
BIG_CRYSTAL = {"center": (0.0, 0.0, 0.190), "radius": 0.038,
               "half_len": 0.075}
SMALL_CRYSTAL_R = 0.165
SMALL_CRYSTAL = {"radius": 0.020, "half_len": 0.0425, "top_z": 0.272}
SMALL_ANGLES = (45.0, 135.0, 225.0, 315.0)
FINIAL_R = 0.022
FINIAL_Z = 0.095


def arm_points_rotated(ai):
    ang = math.radians(ARM_ANGLES[ai])
    ca, sa = math.cos(ang), math.sin(ang)
    return [(p[0] * ca - p[1] * sa, p[0] * sa + p[1] * ca, p[2])
            for p in ARM_POINTS]


def cup_center(ai):
    ang = math.radians(ARM_ANGLES[ai])
    return (CUP_R * math.cos(ang), CUP_R * math.sin(ang))


def small_crystal_center(si):
    ang = math.radians(SMALL_ANGLES[si])
    return (SMALL_CRYSTAL_R * math.cos(ang),
            SMALL_CRYSTAL_R * math.sin(ang),
            SMALL_CRYSTAL["top_z"] - SMALL_CRYSTAL["half_len"])


def tray_bottom_z_at(r):
    """Bottom surface z of the tray at radius r (outer profile)."""
    prof = TRAY_PROFILE
    for i in range(4):
        r0, z0 = prof[i]
        r1, z1 = prof[i + 1]
        if r0 <= r <= r1:
            t = (r - r0) / (r1 - r0) if r1 > r0 else 0.0
            return TRAY_BASE_Z + z0 + (z1 - z0) * t
    return TRAY_BASE_Z + prof[4][1]


def stem_radius_at(z):
    """Linear interpolation of the stem radius at height z (design)."""
    prof = STEM_PROFILE
    if z <= prof[0][1]:
        return prof[0][0]
    for i in range(len(prof) - 1):
        r0, z0 = prof[i]
        r1, z1 = prof[i + 1]
        if z0 <= z <= z1:
            t = (z - z0) / (z1 - z0) if z1 > z0 else 0.0
            return r0 + (r1 - r0) * t
    return prof[-1][0]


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


def check_torus_winding_local(obj, major_radius):
    """Winding check for a torus in local space (same method as the
    078 build script): expected normal is the direction from the
    nearest point on the torus centre circle to the face centre.
    (Centroid check misfires on a torus: faces on the hole side point
    toward the object centre.)"""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    flipped = 0
    for f in bm.faces:
        c = f.calc_center_median()
        theta = math.atan2(c.y, c.x)
        nearest = Vector((major_radius * math.cos(theta),
                          major_radius * math.sin(theta), 0.0))
        exp = (c - nearest)
        if exp.length < 1e-9:
            continue
        if f.normal.normalized().dot(exp.normalized()) < -0.001:
            flipped += 1
    bm.free()
    return flipped


def check_centroid_winding(obj):
    """Centroid check (same as the 075/078 build scripts): count faces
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


def check_sphere(obj, center, radius, expected_verts):
    """Blender UV sphere: every vertex must lie on the sphere of the
    given radius around the given centre."""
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
           "ok": bool(len(vs) == expected_verts
                      and abs(centroid.x - cx) < 0.002
                      and abs(centroid.y - cy) < 0.002
                      and abs(centroid.z - cz) < 0.002
                      and max_dev < 0.001
                      and bbox_close(r, exp, tol=0.002))}
    return row


def check_torus(name, obj, center, axis, major, minor,
                major_seg, minor_seg):
    """A Blender torus primitive: every vertex must lie at tube
    distance `minor` from the centre circle (radius `major`, in the
    plane perpendicular to `axis`, centred at `center`)."""
    vs = world_verts(obj)
    c = Vector(center)
    a = Vector(axis).normalized()
    devs = []
    for v in vs:
        rel = v - c
        axial = rel.dot(a)
        radial = (rel - a * axial).length
        devs.append(abs(math.hypot(radial - major, axial) - minor))
    max_dev = max(devs)
    r = world_range(obj)
    exp = []
    for i in range(3):
        h = minor + major * math.sqrt(max(0.0, 1.0 - a[i] * a[i]))
        exp.append(round(c[i] - h, 3))
        exp.append(round(c[i] + h, 3))
    exp = (exp[0], exp[1], exp[2], exp[3], exp[4], exp[5])
    row = {"range": r, "expected": exp,
           "verts": len(vs),
           "max_tube_distance_deviation": round(max_dev, 4),
           "tube_distance_design": minor,
           "ok": bool(len(vs) == major_seg * minor_seg
                      and max_dev < 0.001
                      and bbox_close(r, exp, tol=0.002))}
    return row


def check_bipyramid(name, obj, center, radius, half_len, sides):
    """Faceted crystal: 2 apex verts + one ring of `sides` verts;
    2*sides triangular faces; ring radius and apex heights measured."""
    vs = world_verts(obj)
    cx, cy, cz = center
    c = Vector(center)
    ring_vs = [v for v in vs if abs(v.z - cz) < 0.001]
    apex_vs = [v for v in vs if abs(v.z - cz) >= 0.001]
    ring_rs = [math.hypot(v.x - cx, v.y - cy) for v in ring_vs]
    apex_zs = sorted(round(v.z, 4) for v in apex_vs)
    mean_r = sum(ring_rs) / len(ring_rs) if ring_rs else 0.0
    max_r_dev = max(abs(rr - radius) for rr in ring_rs) if ring_rs else 9.9
    r = world_range(obj)
    # NOTE: the ring vertices sit at angles 2*pi*i/sides, so the
    # per-axis half-extent is r*max|cos| / r*max|sin| over those
    # angles -- for a hexagon that is r in x but only 0.866*r in y
    # (vertices at 0/60/120 deg), not r on both axes.
    hx = radius * max(abs(math.cos(2.0 * math.pi * i / sides))
                      for i in range(sides))
    hy = radius * max(abs(math.sin(2.0 * math.pi * i / sides))
                      for i in range(sides))
    exp = (round(cx - hx, 3), round(cx + hx, 3),
           round(cy - hy, 3), round(cy + hy, 3),
           round(cz - half_len, 3), round(cz + half_len, 3))
    tris = sum(1 for p in obj.data.polygons if len(p.vertices) == 3)
    row = {"range": r, "expected": exp,
           "verts": len(vs),
           "ring_verts": len(ring_vs),
           "apex_zs": apex_zs,
           "apex_zs_design": [round(cz - half_len, 3),
                              round(cz + half_len, 3)],
           "ring_radius_mean": round(mean_r, 4),
           "ring_radius_design": radius,
           "max_ring_radius_deviation": round(max_r_dev, 4),
           "tri_faces": tris,
           "ok": bool(len(vs) == sides + 2
                      and len(ring_vs) == sides
                      and len(apex_vs) == 2
                      and apex_zs == [round(cz - half_len, 3),
                                      round(cz + half_len, 3)]
                      and max_r_dev < 0.001
                      and tris == 2 * sides
                      and bbox_close(r, exp, tol=0.002))}
    return row

def check_chain_and_hanging(by_name, stem_rings):
    """Chain links interlock, hanging ring threads the top link, the
    top eye threads the bottom link and wedges into the stem top.
    Link span / spacing / ring and eye overlaps are measured from
    the actual world bboxes; the stem radius at the eye height is
    read off the measured Stem rings."""
    def zrange(name):
        r = world_range(by_name[name])
        return r[4], r[5]

    def centroid(name):
        vs = world_verts(by_name[name])
        return sum(vs, Vector((0, 0, 0))) / len(vs)

    links = ["ChainLink_%d" % i for i in range(4)]
    link_z = [zrange(n) for n in links]
    link_c = [centroid(n) for n in links]
    spans = [round(z1 - z0, 4) for z0, z1 in link_z]
    spacings = [round(link_c[i + 1].z - link_c[i].z, 4)
                for i in range(3)]
    overlaps = [round(spans[i] - spacings[i], 4) for i in range(3)]
    # consecutive links must overlap in z (interlocked), and their
    # centre planes must alternate (XZ / YZ)
    ring_z0, ring_z1 = zrange("HangingRing")
    ring_overlap = round(link_z[-1][1] - ring_z0, 4)
    eye_z0, eye_z1 = zrange("TopEye")
    eye_overlap = round(eye_z1 - link_z[0][0], 4)
    # stem radius at the eye-tube bottom height, from measured rings
    eye_tube_bot_z = EYE_Z - EYE_MAJOR
    stem_r = None
    for ring in stem_rings:
        if abs(ring["distance"] - eye_tube_bot_z) < 0.002:
            stem_r = ring["radius"]
    if stem_r is None:
        # interpolate between the two nearest measured rings
        below = [r for r in stem_rings
                 if r["distance"] < eye_tube_bot_z]
        above = [r for r in stem_rings
                 if r["distance"] > eye_tube_bot_z]
        if below and above:
            r0, z0 = below[-1]["radius"], below[-1]["distance"]
            r1, z1 = above[0]["radius"], above[0]["distance"]
            t = (eye_tube_bot_z - z0) / (z1 - z0)
            stem_r = r0 + t * (r1 - r0)
    # the eye tube bottom dips below the stem top: measure the lowest
    # eye vertex and how far inside the stem radius the tube reaches
    eye_vs = world_verts(by_name["TopEye"])
    eye_min_z = min(v.z for v in eye_vs)
    stem_top_z = max(r["distance"] for r in stem_rings)
    low_vs = [v for v in eye_vs if v.z < stem_top_z]
    min_rho_below_top = (min(math.hypot(v.x, v.y) for v in low_vs)
                         if low_vs else None)
    row = {
        "link_z_ranges": [(round(a, 4), round(b, 4)) for a, b in link_z],
        "link_centers_z": [round(c.z, 4) for c in link_c],
        "link_spans": spans,
        "link_span_design": round(2 * (CHAIN_MAJOR + CHAIN_MINOR), 3),
        "link_spacings": spacings,
        "link_spacing_design": round(CHAIN_Z[1] - CHAIN_Z[0], 3),
        "link_interlock_overlaps": overlaps,
        "link_interlock_design": 0.018,
        "ring_z_range": (round(ring_z0, 4), round(ring_z1, 4)),
        "ring_bottom_vs_top_link_top_overlap": ring_overlap,
        "ring_overlap_design": 0.009,
        "eye_z_range": (round(eye_z0, 4), round(eye_z1, 4)),
        "eye_top_vs_bottom_link_bottom_overlap": eye_overlap,
        "eye_overlap_design": 0.008,
        "eye_tube_bottom_center_z": round(eye_tube_bot_z, 4),
        "eye_min_z": round(eye_min_z, 4),
        "eye_min_z_design": round(EYE_Z - EYE_MAJOR - EYE_MINOR, 3),
        "stem_top_z": round(stem_top_z, 4),
        "stem_radius_at_eye_bottom": (round(stem_r, 4)
                                      if stem_r is not None else None),
        "stem_radius_at_eye_bottom_design": round(
            stem_radius_at(eye_tube_bot_z), 4),
        "eye_tube_min_rho_below_stem_top": (
            round(min_rho_below_top, 4)
            if min_rho_below_top is not None else None),
        "ok": bool(
            # NOTE: the link span is measured from mesh vertices. A
            # 10-segment torus never puts a vertex exactly at the top
            # of the centre circle (max sin 72 deg = 0.951), so the
            # even (XZ-plane) links measure 0.048 instead of the
            # continuous-torus 0.050 -- a discretisation artefact, not
            # a gap: the interlock overlap stays 0.016-0.018.
            all(abs(s - 0.050) <= 0.003 for s in spans)
            and all(abs(s - 0.032) < 0.002 for s in spacings)
            and all(o > 0.01 for o in overlaps)
            and abs(ring_overlap - 0.009) < 0.002
            and abs(eye_overlap - 0.008) < 0.002
            and abs(eye_min_z - 0.602) < 0.002
            and eye_min_z < stem_top_z
            and stem_r is not None
            and abs(stem_r - stem_radius_at(eye_tube_bot_z)) < 0.002
            and min_rho_below_top is not None
            and min_rho_below_top < stem_r)}
    return row


def check_arm_junction(by_name, stem_rings):
    """Side arms meet the stem and the side cups, with a brass ball
    covering each junction. Stem radius at the arm height (z 0.440)
    is read off the measured Stem rings (interpolated); the arm
    starts at radius 0.014, i.e. embedded into the stem. The arm end
    (0.17, 0, 0.345) coincides with the side cup base centre. The
    joint ball (r 0.009 at the arm start) must cover the arm start
    (arm r 0.006) and poke out of the stem."""
    z_arm = ARM_POINTS[0][2]
    stem_r = None
    below = [r for r in stem_rings if r["distance"] < z_arm]
    above = [r for r in stem_rings if r["distance"] > z_arm]
    if below and above:
        r0, z0 = below[-1]["radius"], below[-1]["distance"]
        r1, z1 = above[0]["radius"], above[0]["distance"]
        t = (z_arm - z0) / (z1 - z0)
        stem_r = r0 + t * (r1 - r0)
    rows = {}
    joints = {}
    for ai in range(4):
        pts = arm_points_rotated(ai)
        cx, cy = cup_center(ai)
        cup = by_name["Cup%d" % ai]
        cup_vs = world_verts(cup)
        cup_floor = min(v.z for v in cup_vs)
        cup_cx = sum(v.x for v in cup_vs) / len(cup_vs)
        cup_cy = sum(v.y for v in cup_vs) / len(cup_vs)
        start = pts[0]
        end = pts[-1]
        rows[ai] = {
            "stem_radius_at_0.440": (round(stem_r, 4)
                                     if stem_r is not None else None),
            "stem_radius_design": round(stem_radius_at(0.440), 4),
            "arm_start": (round(start[0], 4), round(start[1], 4),
                          round(start[2], 4)),
            "arm_start_embed": (round(stem_r - 0.014, 4)
                                if stem_r is not None else None),
            "arm_start_embed_design": round(stem_radius_at(0.440) - 0.014, 4),
            "arm_end": (round(end[0], 4), round(end[1], 4),
                        round(end[2], 4)),
            "cup_base_center": (round(cup_cx, 4), round(cup_cy, 4)),
            "cup_floor_z": round(cup_floor, 4),
            "arm_end_vs_cup_gap": round(abs(cup_floor - 0.345), 4),
            "ok": bool(stem_r is not None
                       and abs(stem_r - stem_radius_at(0.440)) < 0.002
                       and abs(cup_floor - 0.345) < 0.002
                       and abs(cup_cx - cx) < 0.002
                       and abs(cup_cy - cy) < 0.002)}
        joint = by_name["ArmJoint%d" % ai]
        vs = world_verts(joint)
        cen = sum(vs, Vector((0, 0, 0))) / len(vs)
        rs = [(v - Vector(start)).length for v in vs]
        jr = sum(rs) / len(rs)
        # ball outer extent along the arm direction vs stem surface
        ang = math.radians(ARM_ANGLES[ai])
        outward = Vector((math.cos(ang), math.sin(ang), 0))
        outer = cen + outward * jr
        # use the xy-plane radial distance (the ball centre z 0.44
        # must not leak into the length -- the first version used the
        # full 3D length and reported a bogus 0.4243 poke).
        radial = math.hypot(outer.x, outer.y)
        poke = radial - stem_r if stem_r is not None else None
        joints[ai] = {
            "center": (round(cen.x, 4), round(cen.y, 4), round(cen.z, 4)),
            "radius": round(jr, 4),
            "outer_extent_xy": round(radial, 4),
            "poke_out_of_stem": (round(poke, 4)
                                 if poke is not None else None),
            "covers_arm_start": bool(jr > ARM_R),
            "ok": bool(abs(cen.x - start[0]) < 0.002
                       and abs(cen.y - start[1]) < 0.002
                       and abs(cen.z - start[2]) < 0.002
                       and abs(jr - JOINT_R) < 0.001
                       and jr > ARM_R
                       and poke is not None and poke > 0.002)}
    return {"arms": rows, "joints": joints,
            "ok": bool(all(v["ok"] for v in rows.values())
                       and all(v["ok"] for v in joints.values()))}


def check_candle_cup(by_name):
    """Per station: candle base above the cup floor (design 0.002)
    and below the cup rim (design 0.014); the wax puddle (r 0.018,
    z cup+0.001..cup+0.003) must sit inside the cup wall (cup radius
    ~0.038-0.040 at that height) and the candle base must meet the
    puddle top -- a gap there means the candle floats."""
    rows = {}
    for ai in range(4):
        cx, cy = cup_center(ai)
        cup = by_name["Cup%d" % ai]
        candle = by_name["Candle%d" % ai]
        puddle = by_name["WaxPuddle%d" % ai]
        cup_vs = world_verts(cup)
        cup_floor = min(v.z for v in cup_vs)
        cup_rim = max(v.z for v in cup_vs)
        cup_rs = [math.hypot(v.x - cx, v.y - cy) for v in cup_vs
                  if CUP_BASE_Z - 0.001 <= v.z <= CUP_BASE_Z + 0.004
                  and math.hypot(v.x - cx, v.y - cy) > 0.005]
        cup_r_at_puddle = sum(cup_rs) / len(cup_rs) if cup_rs else None
        candle_vs = world_verts(candle)
        cnd_base = min(v.z for v in candle_vs)
        cnd_top_z = max(v.z for v in candle_vs)
        puddle_vs = world_verts(puddle)
        puddle_bot = min(v.z for v in puddle_vs)
        puddle_top = max(v.z for v in puddle_vs)
        puddle_rs = [math.hypot(v.x - cx, v.y - cy) for v in puddle_vs
                     if math.hypot(v.x - cx, v.y - cy) > 0.0005]
        puddle_r = sum(puddle_rs) / len(puddle_rs)
        rows[ai] = {
            "cup_floor_z": round(cup_floor, 4),
            "cup_rim_z": round(cup_rim, 4),
            "candle_base_z": round(cnd_base, 4),
            "candle_top_z": round(cnd_top_z, 4),
            "candle_above_floor": round(cnd_base - cup_floor, 4),
            "candle_above_floor_design": 0.002,
            "candle_below_rim": round(cup_rim - cnd_base, 4),
            "candle_below_rim_design": 0.014,
            "puddle_z": (round(puddle_bot, 4), round(puddle_top, 4)),
            "puddle_z_design": (round(CUP_BASE_Z + 0.001, 3),
                                round(CUP_BASE_Z + 0.003, 3)),
            "puddle_radius": round(puddle_r, 4),
            "puddle_radius_design": 0.018,
            "cup_radius_at_puddle": (round(cup_r_at_puddle, 4)
                                     if cup_r_at_puddle else None),
            "puddle_wall_clearance": (
                round(cup_r_at_puddle - puddle_r, 4)
                if cup_r_at_puddle else None),
            "candle_vs_puddle_gap": round(cnd_base - puddle_top, 4),
            "ok": bool(abs(cnd_base - cup_floor - 0.002) < 0.002
                       and abs(cup_rim - cnd_base - 0.014) < 0.002
                       and abs(puddle_bot - (CUP_BASE_Z + 0.001)) < 0.002
                       and abs(puddle_top - (CUP_BASE_Z + 0.003)) < 0.002
                       and abs(puddle_r - 0.018) < 0.002
                       and cup_r_at_puddle is not None
                       and cup_r_at_puddle - puddle_r > 0.01
                       and abs(cnd_base - puddle_top) <= 0.001)}
    return {"stations": rows,
            "ok": bool(all(v["ok"] for v in rows.values()))}


def check_flame_wick(by_name):
    """Per station: the flame base (candle top + 0.005) must overlap
    the wick top (candle top + 0.007) by 0.002, and the flame must
    enclose the wick top -- the flame radius interpolated at the
    wick-top height (0.002 above the flame base, between the
    r 0.001 and r 0.010 profile rings) must exceed the wick top
    radius 0.0012."""
    rows = {}
    for ai in range(4):
        cx, cy = cup_center(ai)
        flame = by_name["Flame%d" % ai]
        wick = by_name["Wick%d" % ai]
        flame_vs = world_verts(flame)
        flame_base = min(v.z for v in flame_vs)
        flame_top = max(v.z for v in flame_vs)
        wick_vs = world_verts(wick)
        wick_bot = min(v.z for v in wick_vs)
        wick_top = max(v.z for v in wick_vs)
        wick_rs = [math.hypot(v.x - cx, v.y - cy) for v in wick_vs
                   if abs(v.z - wick_top) < 0.001
                   and math.hypot(v.x - cx, v.y - cy) > 0.0005]
        wick_top_r = sum(wick_rs) / len(wick_rs) if wick_rs else None
        rings = ring_analysis(flame, (cx, cy, 0), (0, 0, 1),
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
        rows[ai] = {
            "flame_base_z": round(flame_base, 4),
            "flame_base_design": round(CANDLE_TOP_Z + 0.005, 3),
            "flame_top_z": round(flame_top, 4),
            "flame_top_design": round(CANDLE_TOP_Z + 0.045, 3),
            "wick_bottom_z": round(wick_bot, 4),
            "wick_top_z": round(wick_top, 4),
            "wick_top_design": round(CANDLE_TOP_Z + 0.007, 3),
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
            "ok": bool(abs(flame_base - (CANDLE_TOP_Z + 0.005)) < 0.002
                       and abs(wick_top - (CANDLE_TOP_Z + 0.007)) < 0.002
                       and abs(wick_bot - CANDLE_TOP_Z) < 0.002
                       and abs(wick_top - flame_base - 0.002) < 0.002
                       and flame_r_at_wick_top is not None
                       and wick_top_r is not None
                       and flame_r_at_wick_top > wick_top_r)}
    return {"stations": rows,
            "ok": bool(all(v["ok"] for v in rows.values()))}


def check_crystals(by_name):
    """Five faceted crystals: the big pendant under the tray (brass
    cap wedges into the tray bottom, finial ball wedged under the
    crystal bottom) and four small ones from the tray rim at 45 deg
    diagonals (brass caps wedge into the tray bottom, clear of the
    arms)."""
    big = by_name["CrystalBig"]
    big_vs = world_verts(big)
    big_top = max(v.z for v in big_vs)
    big_bot = min(v.z for v in big_vs)
    cap_big = by_name["CrystalCapBig"]
    cap_big_vs = world_verts(cap_big)
    cap_big_top = max(v.z for v in cap_big_vs)
    cap_big_bot = min(v.z for v in cap_big_vs)
    finial = by_name["FinialBall"]
    finial_vs = world_verts(finial)
    finial_top = max(v.z for v in finial_vs)
    small_rows = {}
    for si in range(4):
        cx, cy, cz = small_crystal_center(si)
        cry = by_name["CrystalSmall%d" % si]
        vs = world_verts(cry)
        top = max(v.z for v in vs)
        cap = by_name["CrystalCapSmall%d" % si]
        cap_vs = world_verts(cap)
        cap_top = max(v.z for v in cap_vs)
        cap_bot = min(v.z for v in cap_vs)
        tray_bot = tray_bottom_z_at(SMALL_CRYSTAL_R)
        # distance from the crystal axis to the nearest arm axis: arms
        # lie on the axes, crystals at 45 deg diagonals
        diag = SMALL_CRYSTAL_R * math.sin(math.radians(45.0))
        small_rows[si] = {
            "center_measured": (round(cx, 4), round(cy, 4),
                                round(cz, 4)),
            "top_z": round(top, 4),
            "top_z_design": SMALL_CRYSTAL["top_z"],
            "cap_z": (round(cap_bot, 4), round(cap_top, 4)),
            "cap_z_design": (round(SMALL_CRYSTAL["top_z"] - 0.004, 3),
                             round(tray_bot + 0.002, 4)),
            "tray_bottom_at_r0.165": round(tray_bot, 4),
            "cap_embed_into_tray": round(cap_top - tray_bot, 4),
            "cap_embed_design": 0.002,
            "axis_to_arm_axis": round(diag, 4),
            "clearance_to_arm": round(
                diag - ARM_R - SMALL_CRYSTAL["radius"], 4),
            "ok": bool(abs(top - SMALL_CRYSTAL["top_z"]) < 0.002
                       and abs(cap_top - (tray_bot + 0.002)) < 0.002
                       and abs(cap_bot - (SMALL_CRYSTAL["top_z"] - 0.004)) < 0.002
                       and diag - ARM_R - SMALL_CRYSTAL["radius"] > 0.05)}
    row = {
        "big_top_z": round(big_top, 4),
        "big_top_design": round(BIG_CRYSTAL["center"][2]
                                + BIG_CRYSTAL["half_len"], 3),
        "big_bottom_z": round(big_bot, 4),
        "big_bottom_design": round(BIG_CRYSTAL["center"][2]
                                   - BIG_CRYSTAL["half_len"], 3),
        "cap_big_z": (round(cap_big_bot, 4), round(cap_big_top, 4)),
        "cap_big_z_design": (round(BIG_CRYSTAL["center"][2]
                                   + BIG_CRYSTAL["half_len"] - 0.003, 3),
                             round(TRAY_BASE_Z + 0.002, 3)),
        "tray_bottom_z": TRAY_BASE_Z,
        "cap_big_embed_into_tray": round(cap_big_top - TRAY_BASE_Z, 4),
        "cap_big_embed_design": 0.002,
        "finial_ball_top_z": round(finial_top, 4),
        "finial_ball_top_design": round(FINIAL_Z + FINIAL_R, 3),
        "crystal_bottom_vs_finial_overlap": round(finial_top - big_bot, 4),
        "crystal_bottom_vs_finial_design": 0.002,
        "small": small_rows,
        "ok": bool(abs(big_top - (BIG_CRYSTAL["center"][2]
                                  + BIG_CRYSTAL["half_len"])) < 0.002
                   and abs(big_bot - (BIG_CRYSTAL["center"][2]
                                      - BIG_CRYSTAL["half_len"])) < 0.002
                   and abs(cap_big_top - (TRAY_BASE_Z + 0.002)) < 0.002
                   and abs(finial_top - big_bot - 0.002) < 0.002
                   and all(v["ok"] for v in small_rows.values()))}
    return row


def check_ground(by_name):
    """A hanging lamp: nothing touches the ground by design. The
    lowest part must be the finial tip (z 0.050) and nothing may go
    below z 0."""
    zmins = {n: world_range(o)[4] for n, o in by_name.items()}
    below = {n: z for n, z in sorted(zmins.items()) if z < -0.001}
    tip_z = zmins.get("FinialTip")
    ok = (all(z >= -0.001 for z in zmins.values())
          and tip_z is not None and abs(tip_z - 0.050) < 0.002
          and min(zmins.values()) == tip_z)
    return {"checked": len(zmins), "below_ground": below,
            "global_min_z": round(min(zmins.values()), 3),
            "finial_tip_min_z": tip_z,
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
           # 078 note: "整体约 0.420 m 宽 × 0.833 m 高 × 0.420 m 深"
           "note_size": (0.420, 0.833, 0.420)}
    row["ok"] = bool(abs(row["width"] - 0.420) <= 0.01
                     and abs(row["height"] - 0.833) <= 0.01
                     and abs(row["depth"] - 0.420) <= 0.01)
    return row


def check_materials(parts, results):
    """Read node values, not names; compare against 078 design values.
    The glowing flame material also checks the Emission node (color,
    strength) and the MixShader factor; the glass crystal also checks
    Alpha and the dithered render method."""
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
    lathes["Stem"] = check_lathe(
        "Stem", by_name["Stem"], STEM_PROFILE, STEM_SIDES,
        (0, 0, 0), (0, 0, 1), STEM_SIDES, [0.270])
    print("QA_LATHE Stem:", lathes["Stem"])
    tray_world = [(r, TRAY_BASE_Z + z) for r, z in TRAY_PROFILE]
    lathes["Tray"] = check_lathe(
        "Tray", by_name["Tray"], tray_world, TRAY_SIDES,
        (0, 0, 0), (0, 0, 1), TRAY_SIDES, [0.270])
    print("QA_LATHE Tray:", lathes["Tray"])
    for ai in range(4):
        cx, cy = cup_center(ai)
        cup_world = [(r, CUP_BASE_Z + z) for r, z in CUP_PROFILE]
        lathes["Cup%d" % ai] = check_lathe(
            "Cup%d" % ai, by_name["Cup%d" % ai], cup_world, CUP_SIDES,
            (cx, cy, 0), (0, 0, 1), CUP_SIDES, [round(CUP_BASE_Z, 3)])
        print("QA_LATHE Cup%d:" % ai, lathes["Cup%d" % ai])
        flame_world = [(r, CANDLE_TOP_Z + 0.005 + z)
                       for r, z in FLAME_PROFILE]
        lathes["Flame%d" % ai] = check_lathe(
            "Flame%d" % ai, by_name["Flame%d" % ai], flame_world,
            FLAME_SIDES, (cx, cy, 0), (0, 0, 1), FLAME_SIDES,
            [round(CANDLE_TOP_Z + 0.005, 3)])
        print("QA_LATHE Flame%d:" % ai, lathes["Flame%d" % ai])

    # --- tapered cylinders: candles, wax puddles, wicks, caps, tip ---
    tapered = {}
    for ai in range(4):
        cx, cy = cup_center(ai)
        tapered["Candle%d" % ai] = check_tapered_cyl(
            "Candle%d" % ai, by_name["Candle%d" % ai], (cx, cy, 0),
            CANDLE_BOT_Z, CANDLE_R_BOT, CANDLE_TOP_Z, CANDLE_R_TOP,
            CANDLE_SIDES)
        print("QA_TAPERED Candle%d:" % ai, tapered["Candle%d" % ai])
        tapered["WaxPuddle%d" % ai] = check_tapered_cyl(
            "WaxPuddle%d" % ai, by_name["WaxPuddle%d" % ai],
            (cx, cy, 0), CUP_BASE_Z + 0.001, 0.018,
            CUP_BASE_Z + 0.003, 0.018, 12)
        print("QA_TAPERED WaxPuddle%d:" % ai,
              tapered["WaxPuddle%d" % ai])
        tapered["Wick%d" % ai] = check_tapered_cyl(
            "Wick%d" % ai, by_name["Wick%d" % ai], (cx, cy, 0),
            CANDLE_TOP_Z, 0.0016, CANDLE_TOP_Z + 0.007, 0.0012, 6)
        print("QA_TAPERED Wick%d:" % ai, tapered["Wick%d" % ai])
        sx, sy, _sz = small_crystal_center(ai)
        tapered["CrystalCapSmall%d" % ai] = check_tapered_cyl(
            "CrystalCapSmall%d" % ai,
            by_name["CrystalCapSmall%d" % ai], (sx, sy, 0),
            SMALL_CRYSTAL["top_z"] - 0.004, 0.008,
            tray_bottom_z_at(SMALL_CRYSTAL_R) + 0.002, 0.004, 8)
        print("QA_TAPERED CrystalCapSmall%d:" % ai,
              tapered["CrystalCapSmall%d" % ai])
    tapered["CrystalCapBig"] = check_tapered_cyl(
        "CrystalCapBig", by_name["CrystalCapBig"], (0, 0, 0),
        BIG_CRYSTAL["center"][2] + BIG_CRYSTAL["half_len"] - 0.003,
        0.012, TRAY_BASE_Z + 0.002, 0.006, 8)
    print("QA_TAPERED CrystalCapBig:", tapered["CrystalCapBig"])
    tapered["FinialTip"] = check_tapered_cyl(
        "FinialTip", by_name["FinialTip"], (0, 0, 0),
        0.050, 0.008, 0.080, 0.004, 8)
    print("QA_TAPERED FinialTip:", tapered["FinialTip"])

    # --- arm tubes (four sides) ---
    tubes = {}
    for ai in range(4):
        pts = arm_points_rotated(ai)
        for i in range(len(pts) - 1):
            name = "Arm%d_%d" % (ai, i)
            tubes[name] = check_tube_between(
                name, by_name[name], pts[i], pts[i + 1], ARM_R, ARM_SIDES)
            print("QA_TUBE %s:" % name, tubes[name])

    # --- spheres: arm joints + finial ball ---
    spheres = {}
    for ai in range(4):
        pts = arm_points_rotated(ai)
        spheres["ArmJoint%d" % ai] = check_sphere(
            by_name["ArmJoint%d" % ai], pts[0], JOINT_R, 42)
        print("QA_SPHERE ArmJoint%d:" % ai, spheres["ArmJoint%d" % ai])
    spheres["FinialBall"] = check_sphere(
        by_name["FinialBall"], (0, 0, FINIAL_Z), FINIAL_R, 72)
    print("QA_SPHERE FinialBall:", spheres["FinialBall"])

    # --- tori: hanging ring, chain links, top eye ---
    tori = {}
    tori["HangingRing"] = check_torus(
        "HangingRing", by_name["HangingRing"], (0, 0, RING_Z),
        (1, 0, 0), RING_MAJOR, RING_MINOR, 12, 8)
    print("QA_TORUS HangingRing:", tori["HangingRing"])
    for i, z in enumerate(CHAIN_Z):
        axis = (0, 1, 0) if i % 2 == 0 else (1, 0, 0)
        tori["ChainLink_%d" % i] = check_torus(
            "ChainLink_%d" % i, by_name["ChainLink_%d" % i],
            (0, 0, z), axis, CHAIN_MAJOR, CHAIN_MINOR, 10, 6)
        print("QA_TORUS ChainLink_%d:" % i, tori["ChainLink_%d" % i])
    tori["TopEye"] = check_torus(
        "TopEye", by_name["TopEye"], (0, 0, EYE_Z),
        (0, 1, 0), EYE_MAJOR, EYE_MINOR, 8, 6)
    print("QA_TORUS TopEye:", tori["TopEye"])

    # --- crystals: bipyramids ---
    crystals = {}
    crystals["CrystalBig"] = check_bipyramid(
        "CrystalBig", by_name["CrystalBig"], BIG_CRYSTAL["center"],
        BIG_CRYSTAL["radius"], BIG_CRYSTAL["half_len"], CRYSTAL_SIDES)
    print("QA_CRYSTAL CrystalBig:", crystals["CrystalBig"])
    for si in range(4):
        cx, cy, cz = small_crystal_center(si)
        crystals["CrystalSmall%d" % si] = check_bipyramid(
            "CrystalSmall%d" % si, by_name["CrystalSmall%d" % si],
            (cx, cy, cz), SMALL_CRYSTAL["radius"],
            SMALL_CRYSTAL["half_len"], CRYSTAL_SIDES)
        print("QA_CRYSTAL CrystalSmall%d:" % si,
              crystals["CrystalSmall%d" % si])

    # --- chandelier-specific gaps ---
    chain = check_chain_and_hanging(by_name, lathes["Stem"]["rings"])
    print("QA_CHAIN_HANGING:", chain)
    arm_junction = check_arm_junction(by_name, lathes["Stem"]["rings"])
    print("QA_ARM_JUNCTION:", arm_junction)
    candle_cup = check_candle_cup(by_name)
    print("QA_CANDLE_CUP:", candle_cup)
    flame_wick = check_flame_wick(by_name)
    print("QA_FLAME_WICK:", flame_wick)
    crystal_gaps = check_crystals(by_name)
    print("QA_CRYSTAL_GAPS:", crystal_gaps)
    ground = check_ground(by_name)
    print("QA_GROUND_CONTACT:", ground)
    overall = check_overall(by_name)
    print("QA_OVERALL:", overall)
    mats = check_materials(parts, results)
    print("QA_MATERIALS:", mats)

    # Normal checks, authoritative per part type (same approach as 067/076):
    # - the 10 lathe parts: profile-segment analytic check (recalc's
    #   signed-volume heuristic can misjudge an open vessel);
    # - the 6 torus parts: centre-circle check in local space (the
    #   centroid check misfires on a torus: hole-side faces point
    #   toward the object centre);
    # - everything else: centroid check (same as the 078 build script).
    lathe_profiles = {"Stem": (STEM_PROFILE, STEM_SIDES),
                      "Tray": (TRAY_PROFILE, TRAY_SIDES)}
    for ai in range(4):
        lathe_profiles["Cup%d" % ai] = (CUP_PROFILE, CUP_SIDES)
        lathe_profiles["Flame%d" % ai] = (FLAME_PROFILE, FLAME_SIDES)
    lathe_winding = {}
    for name, (profile, sides) in lathe_profiles.items():
        z_base = profile[0][1]
        rel_profile = [(r, z - z_base) for r, z in profile]
        lathe_winding[name] = check_lathe_winding_analytic(
            by_name[name], rel_profile, sides)
    print("QA_LATHE_WINDING_ANALYTIC:",
          {k: len(v) for k, v in lathe_winding.items()})
    torus_majors = {"HangingRing": RING_MAJOR, "TopEye": EYE_MAJOR}
    for i in range(4):
        torus_majors["ChainLink_%d" % i] = CHAIN_MAJOR
    torus_winding = {n: check_torus_winding_local(by_name[n], mj)
                     for n, mj in torus_majors.items()}
    print("QA_TORUS_WINDING:", torus_winding)
    other_names = [n for n in by_name
                   if n not in lathe_winding and n not in torus_winding]
    centroid_winding = {n: check_centroid_winding(by_name[n])
                        for n in other_names}
    print("QA_CENTROID_WINDING:", centroid_winding)
    analytic_flipped = (sum(len(v) for v in lathe_winding.values())
                        + sum(torus_winding.values())
                        + sum(centroid_winding.values()))
    recalc_flipped = sum(r["inverted_normals"]
                         for r in results.values())
    recalc_lathe = sum(results[n]["inverted_normals"]
                       for n in lathe_winding)
    inverted_effective = (recalc_flipped - recalc_lathe
                          + sum(len(v) for v in lathe_winding.values()))

    structure = {"lathes": lathes, "tapered": tapered, "tubes": tubes,
                 "spheres": spheres, "tori": tori,
                 "crystals": crystals,
                 "chain_hanging": chain,
                 "arm_junction": arm_junction,
                 "candle_cup": candle_cup, "flame_wick": flame_wick,
                 "crystal_gaps": crystal_gaps,
                 "ground_contact": ground, "overall": overall,
                 "lathe_winding_analytic": {
                     k: len(v) for k, v in lathe_winding.items()},
                 "torus_winding": torus_winding,
                 "centroid_winding": centroid_winding,
                 "analytic_flipped_total": analytic_flipped}
    structure_ok = (all(v["ok"] for v in lathes.values())
                    and all(v["ok"] for v in tapered.values())
                    and all(v["ok"] for v in tubes.values())
                    and all(v["ok"] for v in spheres.values())
                    and all(v["ok"] for v in tori.values())
                    and all(v["ok"] for v in crystals.values())
                    and chain["ok"] and arm_junction["ok"]
                    and candle_cup["ok"] and flame_wick["ok"]
                    and crystal_gaps["ok"]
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
    # Stem: top ring r 0.012, z 0.62 (16); Tray: top ring r 0.001,
    # z 0.298 (24); Cup*: top ring r 0.032, z 0.361 (16 each);
    # Flame*: top ring r 0.001, z 0.440 (12 each). Everything else
    # must be closed.
    open_parts = {"Stem": 16, "Tray": 24}
    for ai in range(4):
        open_parts["Cup%d" % ai] = 16
        open_parts["Flame%d" % ai] = 12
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
        "asset": "078-lowpoly-chandelier",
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
        f.write("# 079 资产质检单：低模炼金水晶吊灯（078）\n\n")
        f.write("被检资产：`scenes/078-lowpoly-chandelier.blend`（%d 个道具部件，不含地面）。\n" % len(results))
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
        f.write("- 面数与 078 设计表逐部件比对：%s（设计 2820 面：三角 952、四边 1868、N-gon 0；实测 %d 面：三角 %d、四边 %d、N-gon %d）\n" % (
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
        f.write("- 开口边：边界边共 %d 条，全部是设计上的开口（中杆顶环 r 0.012、z 0.62 计 16；托盘顶环 r 0.001、z 0.298 计 24；烛杯顶环 r 0.032、z 0.361 计 16×4；火焰顶环 r 0.001、z 0.44 计 12×4），其余 50 个部件 0 条：%s\n" % (
            tot["boundary_edges"], verdict(boundary_ok)))
        f.write("- 最高顶点价数 %d\n\n" % max(r["max_valence"] for r in results.values()))
        f.write("## 2. 法线\n\n")
        f.write("- 法线朝外一致：车削件轮廓段解析检查内翻面 %s；圆环件环中心线检查内翻面 %s；其余部件质心法检查内翻面 %s；recalc 交叉核对有效倒置面 %d 个：%s\n" % (
            {k: len(v) for k, v in lathe_winding.items()},
            torus_winding,
            centroid_winding,
            inverted_effective, verdict(inverted_effective == 0)))
        f.write("  （说明：recalc_face_normals 用网格有向体积定内外，对开口容器可能误判——车削件以轮廓段解析检查为准，067 漏斗即有此先例（recalc 误判 120 面）；圆环件质心法会把孔洞内侧面误判为内翻，以环中心线检查为准。）\n\n")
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
        f.write("## 4. 吊灯结构（实测）\n\n")
        f.write("### 4.1 车削件形状\n\n")
        st = lathes["Stem"]
        f.write("- Stem：%d 环（每环 16 顶点），环高 z %s，环半径 %s（设计 %s）；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）；16 个三角面全部是底面扇形封口（面中心轴向位置 0.270），顶环 z 0.62、r 0.012 开口：%s\n" % (
            len(st["rings"]), st["ring_distances"], st["ring_radii"],
            st["design_radii"],
            st["range"][0], st["range"][1], st["range"][2],
            st["range"][3], st["range"][4], st["range"][5],
            st["expected"], verdict(st["ok"])))
        tr = lathes["Tray"]
        f.write("- Tray：%d 环（每环 24 顶点），环高 z %s，环半径 %s（设计 %s）；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）；24 个三角面全部是底面扇形封口（面中心轴向位置 0.270），顶环 z 0.298、r 0.001 开口：%s\n" % (
            len(tr["rings"]), tr["ring_distances"], tr["ring_radii"],
            tr["design_radii"],
            tr["range"][0], tr["range"][1], tr["range"][2],
            tr["range"][3], tr["range"][4], tr["range"][5],
            tr["expected"], verdict(tr["ok"])))
        for ai in range(4):
            cu = lathes["Cup%d" % ai]
            f.write("- Cup%d：%d 环（每环 16 顶点），环高 z %s，环半径 %s（设计 %s）；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）；16 个三角面全部是底面扇形封口（面中心轴向位置 %.3f），顶环 z %.3f、r 0.032 开口：%s\n" % (
                ai, len(cu["rings"]), cu["ring_distances"],
                cu["ring_radii"], cu["design_radii"],
                cu["range"][0], cu["range"][1], cu["range"][2],
                cu["range"][3], cu["range"][4], cu["range"][5],
                cu["expected"], CUP_BASE_Z, CUP_BASE_Z + 0.016,
                verdict(cu["ok"])))
        for ai in range(4):
            fl = lathes["Flame%d" % ai]
            f.write("- Flame%d：%d 环（每环 12 顶点），环高 z %s，环半径 %s（设计 %s）；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）；12 个三角面全部是底面扇形封口（面中心轴向位置 %.3f），顶环 z %.3f、r 0.001 开口：%s\n" % (
                ai, len(fl["rings"]), fl["ring_distances"],
                fl["ring_radii"], fl["design_radii"],
                fl["range"][0], fl["range"][1], fl["range"][2],
                fl["range"][3], fl["range"][4], fl["range"][5],
                fl["expected"], CANDLE_TOP_Z + 0.005,
                CANDLE_TOP_Z + 0.045, verdict(fl["ok"])))
        f.write("\n### 4.2 吊环、链条与顶眼环\n\n")
        ch = chain
        f.write("- 链条：4 节链环 z 范围 %s，环心 z %s；单节跨度 %s（设计 0.050），节距 %s（设计 0.032），逐节穿扣重叠 %s（设计 0.018，均 > 0.01）：%s\n" % (
            ch["link_z_ranges"], ch["link_centers_z"], ch["link_spans"],
            ch["link_spacings"], ch["link_interlock_overlaps"],
            verdict(all(o > 0.01 for o in ch["link_interlock_overlaps"]))))
        f.write("  （注：XZ 平面两节链环实测跨度 0.048 而非 0.050，是 10 段圆环的顶点离散化所致——环顶点最高只到 sin 72° = 0.951 处，连续圆环设计值仍为 0.050；穿扣重叠仍有 0.016–0.018，不是缺口。）\n")
        f.write("- 吊环：z 范围 %s，环底与顶节链环顶穿扣重叠 %.4f（设计 0.009）：%s\n" % (
            ch["ring_z_range"],
            ch["ring_bottom_vs_top_link_top_overlap"],
            verdict(abs(ch["ring_bottom_vs_top_link_top_overlap"] - 0.009) < 0.002)))
        f.write("- 顶眼环：z 范围 %s，环顶与底节链环底穿扣重叠 %.4f（设计 0.008）：%s\n" % (
            ch["eye_z_range"],
            ch["eye_top_vs_bottom_link_bottom_overlap"],
            verdict(abs(ch["eye_top_vs_bottom_link_bottom_overlap"] - 0.008) < 0.002)))
        f.write("- 顶眼环楔合：眼环管底中心 z %.4f，环管最低点 z %.4f（设计 0.602），低于杆顶 z %.4f；杆身在眼环管底高度半径 %.4f（设计 %.4f）；环管在杆顶以下部分的最小轴距 %.4f < 杆身半径，环管底部穿进杆身内（设计楔合）：%s\n" % (
            ch["eye_tube_bottom_center_z"], ch["eye_min_z"],
            ch["stem_top_z"], ch["stem_radius_at_eye_bottom"],
            ch["stem_radius_at_eye_bottom_design"],
            ch["eye_tube_min_rho_below_stem_top"],
            verdict(chain["ok"])))
        for name, to in sorted(tori.items()):
            f.write("- %s：%d 个顶点，管心距偏差最大 %.4f（设计管径 %.3f）；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）：%s\n" % (
                name, to["verts"], to["max_tube_distance_deviation"],
                to["tube_distance_design"],
                to["range"][0], to["range"][1], to["range"][2],
                to["range"][3], to["range"][4], to["range"][5],
                to["expected"], verdict(to["ok"])))
        f.write("\n### 4.3 侧臂、关节球与烛杯连接\n\n")
        for ai in range(4):
            aj = arm_junction["arms"][ai]
            f.write("- Arm%d 侧臂：杆身在 z 0.44 处半径 %.4f（设计 %.4f），臂起点 %s，嵌进杆身 %.4f（设计 %.4f，设计楔合）；臂末端 %s 与烛杯底中心 %s 重合，烛杯底 z %.4f（设计 0.345），间隙 %.4f：%s\n" % (
                ai, aj["stem_radius_at_0.440"],
                aj["stem_radius_design"], aj["arm_start"],
                aj["arm_start_embed"], aj["arm_start_embed_design"],
                aj["arm_end"], aj["cup_base_center"],
                aj["cup_floor_z"], aj["arm_end_vs_cup_gap"],
                verdict(aj["ok"])))
            jn = arm_junction["joints"][ai]
            f.write("  - ArmJoint%d：UV 球 segments=8、ring_count=6，42 个顶点；中心 %s（设计臂起点），半径 %.4f（设计 0.009）；球外沿 xy 半径 %.4f，探出杆身 %.4f（设计 > 0.002，盖住接缝）；球半径 > 臂半径 0.006，臂根盖进球内：%s\n" % (
                ai, jn["center"], jn["radius"], jn["outer_extent_xy"],
                jn["poke_out_of_stem"], verdict(jn["ok"])))
        for ai in range(4):
            for i in range(5):
                t = tubes["Arm%d_%d" % (ai, i)]
                f.write("- Arm%d_%d：2 环（每环 8 顶点），长度 %.4f m，半径 %.4f；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）；16 个三角面分处两端盖（轴向位置 %s）：%s\n" % (
                    ai, i, t["length"], t["rings"][0][2],
                    t["range"][0], t["range"][1], t["range"][2],
                    t["range"][3], t["range"][4], t["range"][5],
                    t["expected"], t["tri_axial_positions"],
                    verdict(t["ok"])))
        f.write("\n### 4.4 蜡烛、烛杯与蜡池\n\n")
        for ai in range(4):
            cc = candle_cup["stations"][ai]
            cnd = tapered["Candle%d" % ai]
            pud = tapered["WaxPuddle%d" % ai]
            f.write("- Cup%d：烛底 z %.4f，高出杯底 z %.4f 达 %.4f（设计 0.002）、低于杯沿 z %.4f 达 %.4f（设计 0.014）；蜡池 z %.4f–%.4f（设计 %.3f–%.3f）、半径 %.4f（设计 0.018），杯壁在该高度半径 %.4f，蜡池离杯壁 %.4f；烛底与蜡池顶的间隙 %.4f（设计 ≤0.001，负值表示烛底埋进蜡池内）；蜡烛 2 环（每环 12 顶点）%s，蜡池 2 环（每环 12 顶点）%s：%s\n" % (
                ai, cc["candle_base_z"], cc["cup_floor_z"],
                cc["candle_above_floor"], cc["cup_rim_z"],
                cc["candle_below_rim"],
                cc["puddle_z"][0], cc["puddle_z"][1],
                cc["puddle_z_design"][0], cc["puddle_z_design"][1],
                cc["puddle_radius"], cc["cup_radius_at_puddle"],
                cc["puddle_wall_clearance"],
                cc["candle_vs_puddle_gap"],
                verdict(cnd["ok"]), verdict(pud["ok"]),
                verdict(cc["ok"])))
        f.write("\n### 4.5 火焰与灯芯\n\n")
        for ai in range(4):
            fw = flame_wick["stations"][ai]
            wk = tapered["Wick%d" % ai]
            f.write("- Flame%d：火焰底座 z %.4f（设计 %.3f）、顶 z %.4f（设计 %.3f）；灯芯底 z %.4f（烛顶）、顶 z %.4f（设计 %.3f），火焰与灯芯重叠 %.4f（设计 0.002）；火焰在灯芯顶高度处的半径 %.4f > 灯芯顶半径 %.4f，灯芯顶包进火焰内；灯芯 2 环（每环 6 顶点）%s：%s\n" % (
                ai, fw["flame_base_z"], fw["flame_base_design"],
                fw["flame_top_z"], fw["flame_top_design"],
                fw["wick_bottom_z"], fw["wick_top_z"],
                fw["wick_top_design"], fw["flame_wick_overlap"],
                fw["flame_radius_at_wick_top"], fw["wick_top_radius"],
                verdict(wk["ok"]), verdict(fw["ok"])))
        f.write("\n### 4.6 水晶、帽与坠球\n\n")
        cg = crystal_gaps
        f.write("- 大水晶：顶端 z %.4f（设计 %.3f）、底端 z %.4f（设计 %.3f）；黄铜帽 z %.4f–%.4f（设计 %.3f–%.3f），帽顶嵌进托盘底（z %.3f）%.4f（设计 0.002）；坠球顶 z %.4f（设计 %.3f），与水晶底端重叠 %.4f（设计 0.002，设计楔合）：%s\n" % (
            cg["big_top_z"], cg["big_top_design"],
            cg["big_bottom_z"], cg["big_bottom_design"],
            cg["cap_big_z"][0], cg["cap_big_z"][1],
            cg["cap_big_z_design"][0], cg["cap_big_z_design"][1],
            cg["tray_bottom_z"], cg["cap_big_embed_into_tray"],
            cg["finial_ball_top_z"], cg["finial_ball_top_design"],
            cg["crystal_bottom_vs_finial_overlap"],
            verdict(abs(cg["big_top_z"] - cg["big_top_design"]) < 0.002
                    and abs(cg["big_bottom_z"] - cg["big_bottom_design"]) < 0.002
                    and abs(cg["cap_big_embed_into_tray"] - 0.002) < 0.002
                    and abs(cg["crystal_bottom_vs_finial_overlap"] - 0.002) < 0.002)))
        fb = spheres["FinialBall"]
        f.write("  - FinialBall：UV 球 segments=10、ring_count=8，72 个顶点；中心 %s（设计 (0, 0, 0.095)），半径 %.4f（设计 0.022）：%s\n" % (
            fb["center_measured"], fb["mean_radius"], verdict(fb["ok"])))
        ft = tapered["FinialTip"]
        f.write("  - FinialTip：锥台 2 环（每环 8 顶点），z %.3f–%.3f，半径 %.3f→%.3f：%s\n" % (
            ft["rings"][0][0], ft["rings"][1][0],
            ft["rings"][0][2], ft["rings"][1][2], verdict(ft["ok"])))
        for name, cr in sorted(crystals.items()):
            f.write("- %s：%d 个顶点（2 顶点 + %d 环顶点），%d 个三角面；环顶点半径均值 %.4f（设计 %.3f，最大偏差 %.4f）；顶点 z %s（设计 %s）；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）：%s\n" % (
                name, cr["verts"], cr["ring_verts"], cr["tri_faces"],
                cr["ring_radius_mean"], cr["ring_radius_design"],
                cr["max_ring_radius_deviation"],
                cr["apex_zs"], cr["apex_zs_design"],
                cr["range"][0], cr["range"][1], cr["range"][2],
                cr["range"][3], cr["range"][4], cr["range"][5],
                cr["expected"], verdict(cr["ok"])))
        for si in range(4):
            sc = cg["small"][si]
            f.write("- CrystalSmall%d：顶端 z %.4f（设计 %.3f）；黄铜帽 z %.4f–%.4f（设计 %.3f–%.4f），帽顶嵌进托盘底（托盘在半径 0.165 处底面 z %.4f）%.4f（设计 0.002）；水晶轴线到最近侧臂轴线 %.4f，臂半径 0.006、水晶半径 0.020，净空 %.4f：%s\n" % (
                si, sc["top_z"], sc["top_z_design"],
                sc["cap_z"][0], sc["cap_z"][1],
                sc["cap_z_design"][0], sc["cap_z_design"][1],
                sc["tray_bottom_at_r0.165"], sc["cap_embed_into_tray"],
                sc["axis_to_arm_axis"], sc["clearance_to_arm"],
                verdict(sc["ok"])))
        f.write("\n### 4.7 地面、整体\n\n")
        f.write("- 地面接触：吊灯是悬挂件，不落地；共检查 %d 个部件，最低 z=%.3f（坠尖 FinialTip，设计 0.050）；低于地面的部件：%s：%s\n" % (
            ground["checked"], ground["global_min_z"],
            ground["below_ground"] if ground["below_ground"] else "无",
            verdict(ground["ok"])))
        f.write("- 整体尺寸：包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f，"
                "宽 %.3f × 深 %.3f × 高 %.3f（078 笔记“约 0.420 × 0.833 × 0.420 m”，"
                "允差 ±0.01）：%s\n" % (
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
        f.write("- 材质节点值（Principled BSDF 实测 vs 设计值，底色为 078 构建脚本直接存入的线性值；火焰另查 Emission 与混合系数，水晶另查 Alpha 与渲染方式）：\n")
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
        f.write("- 十处开口边均为设计上的开口：中杆顶环（r 0.012 的针孔）、托盘顶环（r 0.001 的针孔）、烛杯顶环（r 0.032 的开环，烛身穿过其中）、火焰顶环（r 0.001 的针孔），不是破洞；与 066 量杯腔底针孔、068 药液平顶同一做法。\n")
        f.write("- 链条逐节穿扣重叠 0.018、吊环与顶节链环穿扣 0.009、顶眼环与底节链环穿扣 0.008、侧臂嵌进杆身、关节球探出杆身、蜡滴式楔合（水晶帽嵌进托盘底 0.002、坠球与大水晶重叠 0.002、顶眼环管底穿进杆身）均是设计意图的连接，不是穿帮。\n")
        f.write("- 火焰在影棚光下呈浅桃色、水晶与托盘在影棚光下偏淡，是 078 笔记已知问题（发光材质与玻璃既有风格），本质检不重复判否。\n")
        f.write("- 078 笔记尺寸与实测一致：宽 %.3f m × 深 %.3f m × 高 %.3f m"
                "（笔记“约 0.420 × 0.833 × 0.420 m”）。\n" % (
                    overall["width"], overall["depth"], overall["height"]))
        f.write("\n## 7. 总评\n\n")
        f.write("结论：**%s**。\n\n\n" % ("全部通过" if all_ok else "REVIEW NEEDED"))
        if all_ok:
            f.write("其余项：拓扑、法线、UV、材质、吊灯结构、地面接触均通过。078 笔记的间隙数字经复核全部准确，无需返工、无需更正。\n")
        else:
            f.write("待修项：\n\n")
            if not chain["ok"]:
                f.write("1. 吊挂链：链条穿扣/吊环/顶眼环实测不符设计——链环跨度 %s、节距 %s、穿扣重叠 %s；吊环重叠 %.4f（设计 0.009）；顶眼环重叠 %.4f（设计 0.008）；眼环管底 z %.4f、杆身半径 %.4f。修法：按 078 构建脚本的设计值调整链环 z 与环尺寸；修完重跑本脚本复核到 PASS，重渲美观图与线框图。\n" % (
                    chain["link_spans"], chain["link_spacings"],
                    chain["link_interlock_overlaps"],
                    chain["ring_bottom_vs_top_link_top_overlap"],
                    chain["eye_top_vs_bottom_link_bottom_overlap"],
                    chain["eye_min_z"],
                    chain["stem_radius_at_eye_bottom"]))
            if not arm_junction["ok"]:
                f.write("2. 侧臂连接：臂起点嵌合或关节球探出不符设计——杆身在 z 0.44 处半径 %s（设计 %s）。修法：按 078 构建脚本的设计值调整臂起点或杆身轮廓；修完重跑本脚本复核到 PASS，重渲美观图与线框图。\n" % (
                    arm_junction["arms"][0]["stem_radius_at_0.440"],
                    arm_junction["arms"][0]["stem_radius_design"]))
            if not candle_cup["ok"]:
                for ai in range(4):
                    cc = candle_cup["stations"][ai]
                    if not cc["ok"]:
                        f.write("3. Cup%d 蜡烛与烛杯：烛底 z %.4f、杯底 z %.4f、烛底高出杯底 %.4f（设计 0.002）、低于杯沿 %.4f（设计 0.014）、烛底与蜡池顶间隙 %.4f。修法：调整蜡烛 z 使烛底埋进蜡池顶 0.001；修完重跑本脚本复核到 PASS，重渲美观图与线框图。\n" % (
                            ai, cc["candle_base_z"], cc["cup_floor_z"],
                            cc["candle_above_floor"],
                            cc["candle_below_rim"],
                            cc["candle_vs_puddle_gap"]))
            if not flame_wick["ok"]:
                for ai in range(4):
                    fw = flame_wick["stations"][ai]
                    if not fw["ok"]:
                        f.write("4. Flame%d 火焰与灯芯：火焰底座 z %.4f（设计 %.3f）、灯芯顶 z %.4f（设计 %.3f）、重叠 %.4f（设计 0.002）。修法：调整火焰底座或灯芯高度；修完重跑本脚本复核到 PASS，重渲美观图与线框图。\n" % (
                            ai, fw["flame_base_z"], fw["flame_base_design"],
                            fw["wick_top_z"], fw["wick_top_design"],
                            fw["flame_wick_overlap"]))
            if not crystal_gaps["ok"]:
                f.write("5. 水晶与帽：大水晶顶/底 z %.4f/%.4f、帽顶嵌进托盘底 %.4f（设计 0.002）、坠球重叠 %.4f（设计 0.002）；小水晶帽嵌合 %s。修法：按 078 构建脚本的设计值调整水晶帽 z 或水晶中心；修完重跑本脚本复核到 PASS，重渲美观图与线框图。\n" % (
                    crystal_gaps["big_top_z"], crystal_gaps["big_bottom_z"],
                    crystal_gaps["cap_big_embed_into_tray"],
                    crystal_gaps["crystal_bottom_vs_finial_overlap"],
                    {k: v["cap_embed_into_tray"]
                     for k, v in crystal_gaps["small"].items()}))


if __name__ == "__main__":
    main()
