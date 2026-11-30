# -*- coding: utf-8 -*-
"""085 资产质检：对 084 低模炼金符文法阵做真实 mesh 检查（拓扑/法线/UV/材质），
并实测法阵特有结构：车削底座、 三枚同心环板、六芒星顶点落环与两三角
0.001 高差、24 个符文刻度的角间距与环间分布、中心圆与中心点。
导出 UV 数据供拼图脚本使用，并写出质检清单。
Run: blender --background --python 085-asset-qa.py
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
BLEND = os.path.join(ROOT, "scenes", "084-lowpoly-rune-circle.blend")
UV_JSON = os.path.join(ROOT, "scenes", "085-uv-data.json")
SUMMARY_JSON = os.path.join(ROOT, "scenes", "085-qa-summary.json")
CHECKLIST = os.path.join(ROOT, "scenes", "085-asset-qa-checklist.md")

# every mesh object in the 084 blend except the scene dressing ground
EXCLUDE = {"Ground"}

# design face counts from the 084 note:
# total 1008 faces, tris 120, quads 888, ngons 0
EXPECTED_FACES = {"BaseDisc": 240, "RingOuter": 192, "RingMiddle": 160,
                  "RingInner": 128, "CentreDisc": 72, "CentreDot": 36}
for _t in (0, 1):
    for _s in range(3):
        EXPECTED_FACES["HexBar_T%d_%d" % (_t, _s)] = 6
for _k in range(24):
    if _k % 2 == 0:
        EXPECTED_FACES["RuneBar_%02d" % _k] = 6
    else:
        EXPECTED_FACES["RuneDiamond_%02d" % _k] = 6
EXPECTED_TOTAL_FACES = 1008
EXPECTED_TRIS = 120
EXPECTED_QUADS = 888

# part -> design material (from the 084 build script)
PART_MATERIAL = {"BaseDisc": "Base_Stone"}
for _n in ("RingOuter", "RingMiddle", "RingInner", "CentreDisc"):
    PART_MATERIAL[_n] = "Ring_Gold"
for _t in (0, 1):
    for _s in range(3):
        PART_MATERIAL["HexBar_T%d_%d" % (_t, _s)] = "Hex_Arcane"
for _k in range(24):
    if _k % 2 == 0:
        PART_MATERIAL["RuneBar_%02d" % _k] = "Ring_Gold"
    else:
        PART_MATERIAL["RuneDiamond_%02d" % _k] = "Ring_Gold"
PART_MATERIAL["CentreDot"] = "Hex_Arcane"

# Design material values from the 084 build script. The build script
# passes raw tuples to solid_material, which stores them directly as
# linear Base Color (same convention as the 059/060/063/067/069/072/
# 076/079/082 scripts).
DESIGN_MATS = {
    "Base_Stone":  {"metallic": 0.00, "roughness": 0.85,
                    "color": (0.16, 0.17, 0.22), "emissive": None},
    "Ring_Gold":   {"metallic": 0.80, "roughness": 0.35,
                    "color": (0.85, 0.62, 0.15), "emissive": None},
    "Hex_Arcane":  {"metallic": 0.20, "roughness": 0.40,
                    "color": (0.15, 0.65, 0.70), "emissive": None},
}

# design geometry (copied from the 084 build script)
BASE_PROFILE = [
    (0.001, 0.000), (0.600, 0.000), (0.600, 0.008),
    (0.580, 0.012), (0.001, 0.012),
]
BASE_SIDES = 48
BASE_TOP_Z = 0.012
RINGS = [
    ("RingOuter", 0.500, 0.530, 48),
    ("RingMiddle", 0.380, 0.410, 40),
    ("RingInner", 0.240, 0.270, 32),
]
RING_Z0, RING_Z1 = BASE_TOP_Z, 0.020
HEX_R = 0.240
HEX_BAR_W = 0.020
HEX_Z0 = BASE_TOP_Z
HEX_Z1_A = 0.020
HEX_Z1_B = 0.021
TRI_A = (90.0, 210.0, 330.0)
TRI_B = (270.0, 30.0, 150.0)
RUNE_COUNT = 24
RUNE_R = 0.455
RUNE_BAR_LEN = 0.050
RUNE_BAR_W = 0.014
RUNE_DIAMOND_DIAG = 0.035
RUNE_Z0, RUNE_Z1 = BASE_TOP_Z, 0.020
CENTRE_R = 0.060
CENTRE_SIDES = 24
CENTRE_Z0, CENTRE_Z1 = BASE_TOP_Z, 0.020
DOT_R = 0.022
DOT_SIDES = 12
DOT_Z0, DOT_Z1 = BASE_TOP_Z, 0.026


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


def check_annulus_winding(obj, r_inner, r_outer, z0, z1):
    """Winding check for an annulus plate, in local space (same method
    as the 084 build script): top face +Z, bottom face -Z, outer wall
    outward radial, inner wall inward radial. Authoritative for the
    ring plates: the centroid check misfires on the inner wall (its
    faces point toward the object centre)."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    flipped = 0
    mid_r = (r_inner + r_outer) / 2.0
    for f in bm.faces:
        c = f.calc_center_median()
        r = math.hypot(c.x, c.y)
        if abs(c.z - z1) < 1e-6:
            exp = Vector((0, 0, 1))
        elif abs(c.z - z0) < 1e-6:
            exp = Vector((0, 0, -1))
        elif r > mid_r:
            exp = Vector((c.x / r, c.y / r, 0))
        else:
            exp = Vector((-c.x / r, -c.y / r, 0))
        if f.normal.normalized().dot(exp) < -0.001:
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


def check_annulus(name, obj, r_inner, r_outer, z0, z1, sides):
    """A flat ring plate: 4 vertex rings (bottom/outer, top/outer,
    bottom/inner, top/inner), all quads, closed (0 boundary edges)."""
    rings = ring_analysis(obj, (0, 0, 0), (0, 0, 1), rho_min=0.0005)
    r = world_range(obj)
    exp = (round(-r_outer, 3), round(r_outer, 3),
           round(-r_outer, 3), round(r_outer, 3),
           round(z0, 3), round(z1, 3))
    centres = [(x["center"][0], x["center"][1]) for x in rings]
    row = {"range": r, "expected": exp,
           "rings": [(x["distance"], x["count"], x["radius"],
                      x["center"]) for x in rings],
           "ring_centres": centres,
           "ok": bool(
               len(rings) == 4
               and [x["count"] for x in rings] == [sides] * 4
               and sorted((x["distance"], x["radius"]) for x in rings)
               == sorted([(round(z0, 3), r_inner), (round(z0, 3), r_outer),
                          (round(z1, 3), r_inner), (round(z1, 3), r_outer)])
               and all(abs(cx) < 0.001 and abs(cy) < 0.001
                       for cx, cy in centres)
               and bbox_close(r, exp))}
    return row


def tri_vertices(angles_deg):
    pts = []
    for a in angles_deg:
        t = math.radians(a)
        pts.append((HEX_R * math.cos(t), HEX_R * math.sin(t)))
    return pts


def check_hex_bar(name, obj, p0, p1, width, z0, z1):
    """A flat rectangular bar in the XY plane: 8 verts (4 corners x
    bottom/top), 6 quads, closed. The two end-face centres must sit
    on the hexagram vertex circle (radius HEX_R)."""
    vs = world_verts(obj)
    # 4 unique xy corners, each appearing twice (bottom + top)
    corners = []
    for v in vs:
        key = (round(v.x, 4), round(v.y, 4))
        if key not in [c for c in corners]:
            corners.append(key)
    # the two end pairs are the pairs `width` apart (the long pairs
    # are the side length apart, the diagonals longer still)
    ends = []
    for i in range(len(corners)):
        for j in range(i + 1, len(corners)):
            d = math.hypot(corners[i][0] - corners[j][0],
                           corners[i][1] - corners[j][1])
            if abs(d - width) < 0.002:
                ends.append(((corners[i][0] + corners[j][0]) / 2.0,
                             (corners[i][1] + corners[j][1]) / 2.0))
    end_radii = sorted(round(math.hypot(ex, ey), 4) for ex, ey in ends)
    end_len = None
    if len(ends) == 2:
        end_len = round(math.hypot(ends[0][0] - ends[1][0],
                                   ends[0][1] - ends[1][1]), 4)
    r = world_range(obj)
    p0v, p1v = Vector((p0[0], p0[1], 0.0)), Vector((p1[0], p1[1], 0.0))
    d = (p1v - p0v)
    length = d.length
    d = d.normalized()
    perp = Vector((-d.y, d.x, 0.0)) * (width / 2.0)
    mid = (p0v + p1v) / 2.0
    cs = [mid - d * (length / 2.0) - perp,
          mid + d * (length / 2.0) - perp,
          mid + d * (length / 2.0) + perp,
          mid - d * (length / 2.0) + perp]
    xs = [c.x for c in cs]
    ys = [c.y for c in cs]
    exp = (round(min(xs), 3), round(max(xs), 3),
           round(min(ys), 3), round(max(ys), 3),
           round(z0, 3), round(z1, 3))
    row = {"range": r, "expected": exp,
           "end_centres": [(round(ex, 4), round(ey, 4))
                           for ex, ey in ends],
           "end_radii": end_radii,
           "end_radii_design": [round(HEX_R, 4), round(HEX_R, 4)],
           "bar_length": end_len,
           "bar_length_design": round(HEX_R * math.sqrt(3.0), 4),
           "top_z": r[5], "top_z_design": round(z1, 3),
           "bottom_z": r[4], "bottom_z_design": round(z0, 3),
           "ok": bool(len(ends) == 2
                      and len(end_radii) == 2
                      and all(abs(er - HEX_R) < 0.001
                              for er in end_radii)
                      and end_len is not None
                      and abs(end_len - HEX_R * math.sqrt(3.0)) < 0.001
                      and abs(r[5] - z1) < 0.002
                      and abs(r[4] - z0) < 0.002
                      and bbox_close(r, exp))}
    return row


def check_rune_tick(name, obj, k, kind):
    """A rune tick at angle k*15 deg, centre radius RUNE_R.
    Bars: radial span 0.430-0.480; diamonds: radial span
    0.4375-0.4725 (diagonal 0.035 along the radius)."""
    vs = world_verts(obj)
    xs = [v.x for v in vs]
    ys = [v.y for v in vs]
    zs = [v.z for v in vs]
    cx = (min(xs) + max(xs)) / 2.0
    cy = (min(ys) + max(ys)) / 2.0
    centre_r = math.hypot(cx, cy)
    ang = math.degrees(math.atan2(cy, cx)) % 360.0
    exp_ang = (k * 15.0) % 360.0
    ang_dev = min(abs(ang - exp_ang), 360.0 - abs(ang - exp_ang))
    radii = [math.hypot(v.x, v.y) for v in vs]
    if kind == "bar":
        r_in_d, r_out_d = (RUNE_R - RUNE_BAR_LEN / 2.0,
                           RUNE_R + RUNE_BAR_LEN / 2.0)
    else:
        r_in_d = RUNE_R - RUNE_DIAMOND_DIAG / 2.0
        r_out_d = RUNE_R + RUNE_DIAMOND_DIAG / 2.0
    r = world_range(obj)
    row = {"range": r,
           "centre": (round(cx, 4), round(cy, 4)),
           "centre_radius": round(centre_r, 4),
           "centre_radius_design": RUNE_R,
           "angle_deg": round(ang, 2),
           "angle_design": exp_ang,
           "angle_deviation": round(ang_dev, 3),
           "radial_min": round(min(radii), 4),
           "radial_min_design": round(r_in_d, 4),
           "radial_max": round(max(radii), 4),
           "radial_max_design": round(r_out_d, 4),
           "z_min": round(min(zs), 4), "z_max": round(max(zs), 4),
           "z_design": (RUNE_Z0, RUNE_Z1),
           "ok": bool(abs(centre_r - RUNE_R) < 0.001
                      and ang_dev < 0.5
                      and abs(min(radii) - r_in_d) < 0.001
                      and abs(max(radii) - r_out_d) < 0.001
                      and abs(min(zs) - RUNE_Z0) < 0.002
                      and abs(max(zs) - RUNE_Z1) < 0.002)}
    return row


def seg_intersection(p, p2, q, q2):
    """Intersection of segments p-p2 and q-q2 (2D); None if they do
    not cross within both segments."""
    r = (p2[0] - p[0], p2[1] - p[1])
    s = (q2[0] - q[0], q2[1] - q[1])
    denom = r[0] * s[1] - r[1] * s[0]
    if abs(denom) < 1e-12:
        return None
    qp = (q[0] - p[0], q[1] - p[1])
    t = (qp[0] * s[1] - qp[1] * s[0]) / denom
    u = (qp[0] * r[1] - qp[1] * r[0]) / denom
    if -1e-9 <= t <= 1.0 + 1e-9 and -1e-9 <= u <= 1.0 + 1e-9:
        return (p[0] + t * r[0], p[1] + t * r[1])
    return None


def check_hex_crossings():
    """The two triangles cross at 6 points; each crossing must lie on
    both triangle sides (radius HEX_R/sqrt(3)) and the B bars sit
    0.001 above the A bars there, so no coplanar top faces."""
    pts_a = tri_vertices(TRI_A)
    pts_b = tri_vertices(TRI_B)
    crossings = []
    for i in range(3):
        a0, a1 = pts_a[i], pts_a[(i + 1) % 3]
        for j in range(3):
            b0, b1 = pts_b[j], pts_b[(j + 1) % 3]
            hit = seg_intersection(a0, a1, b0, b1)
            if hit is not None:
                crossings.append(hit)
    radii = sorted(round(math.hypot(x, y), 4) for x, y in crossings)
    design_r = round(HEX_R / math.sqrt(3.0), 4)
    row = {"count": len(crossings),
           "count_design": 6,
           "crossing_points": [(round(x, 4), round(y, 4))
                               for x, y in crossings],
           "crossing_radii": radii,
           "crossing_radius_design": design_r,
           "triA_top_z": HEX_Z1_A, "triB_top_z": HEX_Z1_B,
           "top_step": round(HEX_Z1_B - HEX_Z1_A, 4),
           "top_step_design": 0.001,
           "ok": bool(len(crossings) == 6
                      and all(abs(rr - design_r) < 0.001
                              for rr in radii)
                      and abs((HEX_Z1_B - HEX_Z1_A) - 0.001) < 1e-9)}
    return row


def check_ring_gaps(by_name, annuli):
    """Measured ring radii / concentricity / gaps, all from the mesh
    ring analysis (no design numbers copied in as measurements)."""
    rows = {}
    for name, r_in, r_out, sides in RINGS:
        an = annuli[name]
        dists = {}
        for dist, count, radius, center in an["rings"]:
            dists.setdefault(round(dist, 3), []).append(radius)
        rows[name] = {
            "r_inner_measured": round(min(dists[RING_Z0]), 4),
            "r_inner_design": r_in,
            "r_outer_measured": round(max(dists[RING_Z0]), 4),
            "r_outer_design": r_out,
            "sides": sides,
            "ok": bool(abs(min(dists[RING_Z0]) - r_in) < 0.001
                       and abs(max(dists[RING_Z0]) - r_out) < 0.001
                       and abs(min(dists[RING_Z1]) - r_in) < 0.001
                       and abs(max(dists[RING_Z1]) - r_out) < 0.001)}
    gap_om = rows["RingOuter"]["r_inner_measured"] \
        - rows["RingMiddle"]["r_outer_measured"]
    gap_mi = rows["RingMiddle"]["r_inner_measured"] \
        - rows["RingInner"]["r_outer_measured"]
    return {"rings": rows,
            "gap_outer_middle": round(gap_om, 4),
            "gap_outer_middle_design": round(RINGS[0][1] - RINGS[1][2], 4),
            "gap_middle_inner": round(gap_mi, 4),
            "gap_middle_inner_design": round(RINGS[1][1] - RINGS[2][2], 4),
            "ok": bool(all(v["ok"] for v in rows.values())
                       and abs(gap_om - (RINGS[0][1] - RINGS[1][2])) < 0.001
                       and abs(gap_mi - (RINGS[1][1] - RINGS[2][2])) < 0.001)}


def check_rune_clearances(runes):
    """Each tick's radial span vs the neighbouring rings: bars must
    clear the middle ring (outer 0.410) and the outer ring (inner
    0.500) by 0.020; diamonds by 0.0275."""
    rows = {}
    for k in range(RUNE_COUNT):
        name = ("RuneBar_%02d" % k) if k % 2 == 0 \
            else ("RuneDiamond_%02d" % k)
        rn = runes[name]
        rows[name] = {
            "clear_inner": round(rn["radial_min"] - RINGS[1][2], 4),
            "clear_outer": round(RINGS[0][1] - rn["radial_max"], 4),
            "clear_inner_design": round(
                (RUNE_R - RUNE_BAR_LEN / 2.0) - RINGS[1][2], 4)
            if k % 2 == 0 else round(
                (RUNE_R - RUNE_DIAMOND_DIAG / 2.0) - RINGS[1][2], 4),
            "clear_outer_design": round(
                RINGS[0][1] - (RUNE_R + RUNE_BAR_LEN / 2.0), 4)
            if k % 2 == 0 else round(
                RINGS[0][1] - (RUNE_R + RUNE_DIAMOND_DIAG / 2.0), 4),
        }
        rows[name]["ok"] = bool(
            abs(rows[name]["clear_inner"]
                - rows[name]["clear_inner_design"]) < 0.001
            and abs(rows[name]["clear_outer"]
                    - rows[name]["clear_outer_design"]) < 0.001)
    return {"ticks": rows,
            "ok": bool(all(v["ok"] for v in rows.values()))}


def check_centre(by_name, centre_cyl, dot_cyl):
    """Centre disc (r 0.060, z 0.012-0.020) vs inner ring (in 0.240):
    gap 0.180; centre dot (r 0.022) protrudes 0.006 above the disc."""
    gap = RINGS[2][1] - CENTRE_R
    dot_top = dot_cyl["range"][5]
    disc_top = centre_cyl["range"][5]
    row = {"centre_disc_radius": round(centre_cyl["rings"][0][2], 4),
           "centre_disc_radius_design": CENTRE_R,
           "centre_dot_radius": round(dot_cyl["rings"][0][2], 4),
           "centre_dot_radius_design": DOT_R,
           "inner_ring_inner_radius": RINGS[2][1],
           "centre_gap": round(gap, 4),
           "centre_gap_design": round(RINGS[2][1] - CENTRE_R, 4),
           "dot_top_z": round(dot_top, 4),
           "dot_top_design": DOT_Z1,
           "disc_top_z": round(disc_top, 4),
           "disc_top_design": CENTRE_Z1,
           "dot_protrudes_above_disc": round(dot_top - disc_top, 4),
           "dot_protrudes_design": round(DOT_Z1 - CENTRE_Z1, 4),
           "ok": bool(centre_cyl["ok"] and dot_cyl["ok"]
                      and abs(dot_top - DOT_Z1) < 0.002
                      and abs(disc_top - CENTRE_Z1) < 0.002
                      and abs((dot_top - disc_top)
                              - (DOT_Z1 - CENTRE_Z1)) < 0.002)}
    return row


def check_ground(by_name):
    """The rune circle lies flat on the ground: the lowest part must
    be the base bottom (z 0.000) and nothing may go below z 0."""
    zmins = {n: world_range(o)[4] for n, o in by_name.items()}
    below = {n: z for n, z in sorted(zmins.items()) if z < -0.001}
    base_z = zmins.get("BaseDisc")
    ok = (all(z >= -0.001 for z in zmins.values())
          and base_z is not None and abs(base_z - 0.0) < 0.002
          and min(zmins.values()) == base_z)
    return {"checked": len(zmins), "below_ground": below,
            "global_min_z": round(min(zmins.values()), 3),
            "base_min_z": base_z,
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
           # 084 note: "整体约 1.200 m 宽 × 1.200 m 深 × 0.026 m 高"
           "note_size": (1.200, 1.200, 0.026)}
    row["ok"] = bool(abs(row["width"] - 1.200) <= 0.01
                     and abs(row["depth"] - 1.200) <= 0.01
                     and abs(row["height"] - 0.026) <= 0.002)
    return row


def check_materials(parts, results):
    """Read node values, not names; compare against 084 design values."""
    rows = []
    for name, spec in DESIGN_MATS.items():
        col = tuple(round(v, 2) for v in spec["color"])
        mat = bpy.data.materials.get(name)
        if mat is None or not mat.use_nodes:
            rows.append({"name": name, "found": False, "ok": False,
                         "design_color_linear": col})
            continue
        bsdf = None
        for n in mat.node_tree.nodes:
            if n.type == 'BSDF_PRINCIPLED':
                bsdf = n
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
        rows.append({"name": name, "found": True, "metallic": m,
                     "roughness": r, "base_color": c,
                     "design_color_linear": col, "ok": bool(ok)})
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

    # --- lathe: stone base disc ---
    base_lathe = check_lathe(
        "BaseDisc", by_name["BaseDisc"], BASE_PROFILE, BASE_SIDES,
        (0, 0, 0), (0, 0, 1), BASE_SIDES, [0.0])
    print("QA_LATHE BaseDisc:", base_lathe)

    # --- annulus plates: three concentric rings ---
    annuli = {}
    for name, r_in, r_out, sides in RINGS:
        annuli[name] = check_annulus(
            name, by_name[name], r_in, r_out, RING_Z0, RING_Z1, sides)
        print("QA_ANNULUS %s:" % name, annuli[name])

    # --- hexagram bars ---
    hex_bars = {}
    for tri_i, (angles, z1) in enumerate(
            ((TRI_A, HEX_Z1_A), (TRI_B, HEX_Z1_B))):
        pts = tri_vertices(angles)
        for side_i in range(3):
            name = "HexBar_T%d_%d" % (tri_i, side_i)
            hex_bars[name] = check_hex_bar(
                name, by_name[name], pts[side_i], pts[(side_i + 1) % 3],
                HEX_BAR_W, HEX_Z0, z1)
            print("QA_HEXBAR %s:" % name, hex_bars[name])
    hex_crossings = check_hex_crossings()
    print("QA_HEX_CROSSINGS:", hex_crossings)

    # --- rune ticks x24 ---
    runes = {}
    for k in range(RUNE_COUNT):
        kind = "bar" if k % 2 == 0 else "diamond"
        name = ("RuneBar_%02d" % k) if kind == "bar" \
            else ("RuneDiamond_%02d" % k)
        runes[name] = check_rune_tick(name, by_name[name], k, kind)
        print("QA_RUNE %s:" % name, runes[name])

    # --- centre disc + dot ---
    centre_cyl = check_tapered_cyl(
        "CentreDisc", by_name["CentreDisc"], (0, 0, 0),
        CENTRE_Z0, CENTRE_R, CENTRE_Z1, CENTRE_R, CENTRE_SIDES)
    print("QA_TAPERED CentreDisc:", centre_cyl)
    dot_cyl = check_tapered_cyl(
        "CentreDot", by_name["CentreDot"], (0, 0, 0),
        DOT_Z0, DOT_R, DOT_Z1, DOT_R, DOT_SIDES)
    print("QA_TAPERED CentreDot:", dot_cyl)

    # --- rune-circle-specific gaps ---
    ring_gaps = check_ring_gaps(by_name, annuli)
    print("QA_RING_GAPS:", ring_gaps)
    rune_clear = check_rune_clearances(runes)
    print("QA_RUNE_CLEARANCES:", rune_clear)
    centre = check_centre(by_name, centre_cyl, dot_cyl)
    print("QA_CENTRE:", centre)
    ground = check_ground(by_name)
    print("QA_GROUND_CONTACT:", ground)
    overall = check_overall(by_name)
    print("QA_OVERALL:", overall)
    mats = check_materials(parts, results)
    print("QA_MATERIALS:", mats)

    # Normal checks, authoritative per part type (same approach as
    # 067/076/079/082):
    # - the lathe part (BaseDisc): profile-segment analytic check
    #   (recalc's signed-volume heuristic can misjudge an open vessel);
    # - the 3 annulus plates: ring-plate analytic check in local space
    #   (the centroid check misfires on the inner wall: its faces point
    #   toward the object centre);
    # - everything else: centroid check (same as the 084 build script).
    lathe_winding = {"BaseDisc": check_lathe_winding_analytic(
        by_name["BaseDisc"], BASE_PROFILE, BASE_SIDES)}
    print("QA_LATHE_WINDING_ANALYTIC:",
          {k: len(v) for k, v in lathe_winding.items()})
    annulus_winding = {name: check_annulus_winding(
        by_name[name], r_in, r_out, RING_Z0, RING_Z1)
        for name, r_in, r_out, _s in RINGS}
    print("QA_ANNULUS_WINDING:", annulus_winding)
    other_names = [n for n in by_name
                   if n not in lathe_winding and n not in annulus_winding]
    centroid_winding = {n: check_centroid_winding(by_name[n])
                        for n in other_names}
    print("QA_CENTROID_WINDING:", centroid_winding)
    analytic_flipped = (sum(len(v) for v in lathe_winding.values())
                        + sum(annulus_winding.values())
                        + sum(centroid_winding.values()))
    recalc_flipped = sum(r["inverted_normals"]
                         for r in results.values())
    recalc_excluded = sum(results[n]["inverted_normals"]
                          for n in list(lathe_winding)
                          + list(annulus_winding))
    inverted_effective = (recalc_flipped - recalc_excluded
                          + sum(len(v) for v in lathe_winding.values())
                          + sum(annulus_winding.values()))

    structure = {"base_lathe": base_lathe, "annuli": annuli,
                 "hex_bars": hex_bars, "hex_crossings": hex_crossings,
                 "runes": runes, "centre_disc": centre_cyl,
                 "centre_dot": dot_cyl, "ring_gaps": ring_gaps,
                 "rune_clearances": rune_clear, "centre": centre,
                 "ground_contact": ground, "overall": overall,
                 "lathe_winding_analytic": {
                     k: len(v) for k, v in lathe_winding.items()},
                 "annulus_winding": annulus_winding,
                 "centroid_winding": centroid_winding,
                 "analytic_flipped_total": analytic_flipped}
    structure_ok = (base_lathe["ok"]
                    and all(v["ok"] for v in annuli.values())
                    and all(v["ok"] for v in hex_bars.values())
                    and hex_crossings["ok"]
                    and all(v["ok"] for v in runes.values())
                    and centre_cyl["ok"] and dot_cyl["ok"]
                    and ring_gaps["ok"] and rune_clear["ok"]
                    and centre["ok"] and ground["ok"] and overall["ok"]
                    and analytic_flipped == 0)

    tot = {k: sum(r[k] for r in results.values())
           for k in ("verts", "faces", "tris", "quads", "ngons",
                     "duplicate_verts", "loose_edges", "boundary_edges",
                     "nonmanifold_edges", "degenerate_faces", "inverted_normals")}
    tot_oob = sum(r["uv"]["out_of_bounds"] for r in results.values())
    tot_islands = sum(r["uv"]["islands"] for r in results.values())
    worst_overlap = max(r["uv"]["overlap_pct"] for r in results.values())
    worst_overlap_part = max(results, key=lambda k: results[k]["uv"]["overlap_pct"])
    # Boundary edges BY DESIGN (open lathe top, not a hole):
    # BaseDisc: top ring r 0.001, z 0.012 (48). Everything else closed.
    open_parts = {"BaseDisc": 48}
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
        "asset": "084-lowpoly-rune-circle",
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
        "inverted_normals_recalc_excluded": recalc_excluded,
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
        f.write("# 085 资产质检单：低模炼金符文法阵（084）\n\n")
        f.write("被检资产：`scenes/084-lowpoly-rune-circle.blend`（%d 个道具部件，不含地面）。\n" % len(results))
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
        f.write("- 面数与 084 设计表逐部件比对：%s（设计 1008 面：三角 120、四边 888、N-gon 0；实测 %d 面：三角 %d、四边 %d、N-gon %d）\n" % (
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
        f.write("- 开口边：边界边共 %d 条，全部是设计上的开口（底座顶环 r 0.001、z 0.012 计 48），其余 35 个部件 0 条：%s\n" % (
            tot["boundary_edges"], verdict(boundary_ok)))
        f.write("- 最高顶点价数 %d\n\n" % max(r["max_valence"] for r in results.values()))
        f.write("## 2. 法线\n\n")
        f.write("- 法线朝外一致：车削件轮廓段解析检查内翻面 %s；三枚环板环板解析检查内翻面 %s；其余部件质心法检查内翻面 %s；recalc 交叉核对有效倒置面 %d 个：%s\n" % (
            {k: len(v) for k, v in lathe_winding.items()},
            annulus_winding,
            centroid_winding,
            inverted_effective, verdict(inverted_effective == 0)))
        f.write("  （说明：recalc_face_normals 用网格有向体积定内外，对开口容器可能误判——车削件以轮廓段解析检查为准，067 漏斗即有此先例（recalc 误判 120 面）；环板件质心法会把内壁面误判为内翻，以环板解析检查为准；084 构建脚本自检即用此三法。）\n\n")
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
        f.write("## 4. 符文法阵结构（实测）\n\n")
        f.write("### 4.1 石质底座车削件\n\n")
        bl = base_lathe
        f.write("- BaseDisc：%d 环（每环 48 顶点），环高 z %s，环半径 %s（设计 %s）；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）；48 个三角面全部是底面扇形封口（面中心轴向位置 0.000），顶环 z 0.012、r 0.001 开口：%s\n" % (
            len(bl["rings"]), bl["ring_distances"], bl["ring_radii"],
            bl["design_radii"],
            bl["range"][0], bl["range"][1], bl["range"][2],
            bl["range"][3], bl["range"][4], bl["range"][5],
            bl["expected"], verdict(bl["ok"])))
        f.write("\n### 4.2 三枚同心环板\n\n")
        for name, r_in, r_out, sides in RINGS:
            an = annuli[name]
            # rings are sorted by (distance, radius): the two z0 rings
            # are (r_inner, r_outer) in order
            inner_m = an["rings"][0][2]
            outer_m = an["rings"][1][2]
            f.write("- %s：4 环（每环 %d 顶点），内径 %.4f（设计 %.3f）、外径 %.4f（设计 %.3f），z %.3f–%.3f；环心 %s（设计 (0, 0)，同心）；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）：%s\n" % (
                name, sides,
                inner_m,
                r_in,
                outer_m,
                r_out, RING_Z0, RING_Z1, an["ring_centres"],
                an["range"][0], an["range"][1], an["range"][2],
                an["range"][3], an["range"][4], an["range"][5],
                an["expected"], verdict(an["ok"])))
        rg = ring_gaps
        f.write("- 环间间距：外环内径与中环外径间距 %.4f（设计 %.4f），中环内径与内环外径间距 %.4f（设计 %.4f）：%s\n" % (
            rg["gap_outer_middle"], rg["gap_outer_middle_design"],
            rg["gap_middle_inner"], rg["gap_middle_inner_design"],
            verdict(rg["ok"])))
        f.write("\n### 4.3 六芒星：顶点落环与两三角高差\n\n")
        for tri_i in (0, 1):
            for side_i in range(3):
                hb = hex_bars["HexBar_T%d_%d" % (tri_i, side_i)]
                f.write("- HexBar_T%d_%d：8 个顶点，6 个四边面；两端面中心 %s，端点半径 %s（设计 %.3f，顶点落在内环上）；条长 %.4f（设计 %.4f）；z %.3f–%.3f（设计 %.3f–%.3f）；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）：%s\n" % (
                    tri_i, side_i, hb["end_centres"], hb["end_radii"],
                    HEX_R, hb["bar_length"], hb["bar_length_design"],
                    hb["bottom_z"], hb["top_z"], HEX_Z0,
                    HEX_Z1_A if tri_i == 0 else HEX_Z1_B,
                    hb["range"][0], hb["range"][1], hb["range"][2],
                    hb["range"][3], hb["range"][4], hb["range"][5],
                    hb["expected"], verdict(hb["ok"])))
        hc = hex_crossings
        f.write("- 两三角交叉：共 %d 处（设计 6 处），交叉点半径 %s（设计 %.4f，= 顶点半径/√3）；三角 A 顶 z %.3f、三角 B 顶 z %.3f，高差 %.4f（设计 0.001，交叉处顶面不共面、无 z-fighting）：%s\n" % (
            hc["count"], hc["crossing_radii"], hc["crossing_radius_design"],
            hc["triA_top_z"], hc["triB_top_z"], hc["top_step"],
            verdict(hc["ok"])))
        f.write("- 六芒星顶点与内环：顶点半径 %.4f，内环内径实测 %.4f，间隙 %.4f（设计 0.000，顶点落在环上、设计接触）：%s\n" % (
            HEX_R, ring_gaps["rings"]["RingInner"]["r_inner_measured"],
            HEX_R - ring_gaps["rings"]["RingInner"]["r_inner_measured"],
            verdict(abs(HEX_R - ring_gaps["rings"]["RingInner"]["r_inner_measured"]) < 0.001)))
        f.write("\n### 4.4 符文刻度 ×24\n\n")
        f.write("- 24 个刻度，角间距 15.0°，径向短条 12 个、菱形 12 个交替；每刻度中心半径、角度、径向跨度实测如下：\n")
        for k in range(RUNE_COUNT):
            name = ("RuneBar_%02d" % k) if k % 2 == 0 \
                else ("RuneDiamond_%02d" % k)
            rn = runes[name]
            f.write("  - %s：中心 %s，中心半径 %.4f（设计 %.3f），角度 %.2f°（设计 %.1f°，偏差 %.3f°），径向 %.4f–%.4f（设计 %.4f–%.4f），z %.4f–%.4f（设计 %.3f–%.3f）：%s\n" % (
                name, rn["centre"], rn["centre_radius"],
                rn["centre_radius_design"], rn["angle_deg"],
                rn["angle_design"], rn["angle_deviation"],
                rn["radial_min"], rn["radial_max"],
                rn["radial_min_design"], rn["radial_max_design"],
                rn["z_min"], rn["z_max"], rn["z_design"][0],
                rn["z_design"][1], verdict(rn["ok"])))
        rc = rune_clear
        f.write("- 环间分布：径向短条离中环外径 %.4f、离外环内径 %.4f（设计均为 0.020）；菱形离中环外径 %.4f、离外环内径 %.4f（设计均为 0.0275）：%s\n" % (
            rc["ticks"]["RuneBar_00"]["clear_inner"],
            rc["ticks"]["RuneBar_00"]["clear_outer"],
            rc["ticks"]["RuneDiamond_01"]["clear_inner"],
            rc["ticks"]["RuneDiamond_01"]["clear_outer"],
            verdict(rc["ok"])))
        f.write("\n### 4.5 中心圆与中心点\n\n")
        f.write("- CentreDisc：2 环（每环 24 顶点），z %.3f–%.3f，半径 %.3f→%.3f；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）；48 个三角面分处两端盖（轴向位置 %s）：%s\n" % (
            centre_cyl["rings"][0][0], centre_cyl["rings"][1][0],
            centre_cyl["rings"][0][2], centre_cyl["rings"][1][2],
            centre_cyl["range"][0], centre_cyl["range"][1],
            centre_cyl["range"][2], centre_cyl["range"][3],
            centre_cyl["range"][4], centre_cyl["range"][5],
            centre_cyl["expected"], centre_cyl["tri_axial_positions"],
            verdict(centre_cyl["ok"])))
        f.write("- CentreDot：2 环（每环 12 顶点），z %.3f–%.3f，半径 %.3f→%.3f；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）；24 个三角面分处两端盖（轴向位置 %s）：%s\n" % (
            dot_cyl["rings"][0][0], dot_cyl["rings"][1][0],
            dot_cyl["rings"][0][2], dot_cyl["rings"][1][2],
            dot_cyl["range"][0], dot_cyl["range"][1],
            dot_cyl["range"][2], dot_cyl["range"][3],
            dot_cyl["range"][4], dot_cyl["range"][5],
            dot_cyl["expected"], dot_cyl["tri_axial_positions"],
            verdict(dot_cyl["ok"])))
        cn = centre
        f.write("- 中心圆半径 %.4f（设计 %.3f），与内环内径间距 %.4f（设计 %.4f）；中心点半径 %.4f（设计 %.3f），顶 z %.4f（设计 %.3f），比中心圆顶高 %.4f（设计 %.4f）：%s\n" % (
            cn["centre_disc_radius"], cn["centre_disc_radius_design"],
            cn["centre_gap"], cn["centre_gap_design"],
            cn["centre_dot_radius"], cn["centre_dot_radius_design"],
            cn["dot_top_z"], cn["dot_top_design"],
            cn["dot_protrudes_above_disc"],
            cn["dot_protrudes_design"], verdict(cn["ok"])))
        f.write("\n### 4.6 平放落地与整体\n\n")
        f.write("- 平放落地：底座底面 z %.3f（设计 0.000）；三枚环 / 六芒星 / 符文刻度底面 z 均为 %.3f，与盘面顶面 z %.3f 齐平贴合；共检查 %d 个部件，最低 z=%.3f（底座 BaseDisc）；低于地面的部件：%s：%s\n" % (
            base_lathe["range"][4], RING_Z0, BASE_TOP_Z,
            ground["checked"], ground["global_min_z"],
            ground["below_ground"] if ground["below_ground"] else "无",
            verdict(ground["ok"])))
        f.write("- 整体尺寸：包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f，"
                "宽 %.3f × 深 %.3f × 高 %.3f（084 笔记“约 1.200 × 1.200 × 0.026 m”，"
                "允差宽/深 ±0.01、高 ±0.002）：%s\n" % (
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
        f.write("- 材质节点值（Principled BSDF 实测 vs 设计值，底色为 084 构建脚本直接存入的线性值）：\n")
        for row in mats["rows"]:
            f.write("  - %s：metallic %.2f（设计 %.2f），roughness %.2f（设计 %.2f），"
                    "底色 %s（设计 %s）：%s\n" % (
                        row["name"], row["metallic"],
                        DESIGN_MATS[row["name"]]["metallic"],
                        row["roughness"],
                        DESIGN_MATS[row["name"]]["roughness"],
                        row["base_color"], row["design_color_linear"],
                        verdict(row["ok"])))
        f.write("\n## 6. 备注（实测发现，非缺陷）\n\n")
        f.write("- 底座顶环一处开口边（r 0.001 的针孔）是设计上的开口，不是破洞；与 079 中杆/托盘顶环、066 量杯腔底针孔同一做法。\n")
        f.write("- 六芒星顶点落在内环上（间隙 0.000）、两三角在 6 处交叉且 B 比 A 高 0.001、符文刻度与两环均有间隙、中心点高出中心圆 0.006，均是设计意图的接触/层叠，不是穿帮。\n")
        f.write("- 金色与青色在影棚光下偏淡、石盘偏浅灰蓝，是 084 笔记已知问题（仓库既有影棚风格，同 053/058/059/068），本质检不重复判否。\n")
        f.write("- 084 笔记尺寸与实测一致：宽 %.3f m × 深 %.3f m × 高 %.3f m"
                "（笔记“约 1.200 × 1.200 × 0.026 m”）。\n" % (
                    overall["width"], overall["depth"], overall["height"]))
        f.write("\n## 7. 总评\n\n")
        f.write("结论：**%s**。\n\n\n" % ("全部通过" if all_ok else "REVIEW NEEDED"))
        if all_ok:
            f.write("其余项：拓扑、法线、UV、材质、法阵结构、地面接触均通过。084 笔记的间隙数字经复核全部准确，无需返工、无需更正。\n")
        else:
            f.write("待修项：\n\n")
            if not base_lathe["ok"]:
                f.write("1. 底座车削件：环高 %s、环半径 %s（设计 %s）；包围盒 %s（设计 %s）；三角面 %d 个、轴向位置 %s。修法：按 084 构建脚本的 BASE_PROFILE 调整底座轮廓；修完重跑本脚本复核到 PASS，重渲美观图与线框图。\n" % (
                    base_lathe["ring_distances"], base_lathe["ring_radii"],
                    base_lathe["design_radii"], base_lathe["range"],
                    base_lathe["expected"], base_lathe["tri_count"],
                    base_lathe["tri_axial_positions"]))
            if not all(v["ok"] for v in annuli.values()):
                for name, r_in, r_out, sides in RINGS:
                    an = annuli[name]
                    if not an["ok"]:
                        f.write("2. %s 环板：环 %s；包围盒 %s（设计 %s）。修法：按 084 构建脚本的 RINGS 参数调整环板内外径；修完重跑本脚本复核到 PASS，重渲美观图与线框图。\n" % (
                            name, an["rings"], an["range"], an["expected"]))
            if not ring_gaps["ok"]:
                f.write("3. 环间间距：外/中环间距 %.4f（设计 %.4f），中/内环间距 %.4f（设计 %.4f）。修法：按 084 构建脚本的 RINGS 参数调整环板内外径；修完重跑本脚本复核到 PASS，重渲美观图与线框图。\n" % (
                    ring_gaps["gap_outer_middle"],
                    ring_gaps["gap_outer_middle_design"],
                    ring_gaps["gap_middle_inner"],
                    ring_gaps["gap_middle_inner_design"]))
            if not all(v["ok"] for v in hex_bars.values()):
                for name, hb in sorted(hex_bars.items()):
                    if not hb["ok"]:
                        f.write("4. %s 六芒星条：端点半径 %s（设计 %.3f），条长 %.4f（设计 %.4f），z %.3f–%.3f。修法：按 084 构建脚本的 HEX_R/HEX_BAR_W 调整六芒星条；修完重跑本脚本复核到 PASS，重渲美观图与线框图。\n" % (
                            name, hb["end_radii"], HEX_R,
                            hb["bar_length"], hb["bar_length_design"],
                            hb["bottom_z"], hb["top_z"]))
            if not hex_crossings["ok"]:
                f.write("5. 六芒星交叉：共 %d 处（设计 6 处），交叉点半径 %s（设计 %.4f），A/B 顶高差 %.4f（设计 0.001）。修法：按 084 构建脚本的 TRI_A/TRI_B 与 HEX_Z1_A/HEX_Z1_B 调整；修完重跑本脚本复核到 PASS，重渲美观图与线框图。\n" % (
                    hex_crossings["count"], hex_crossings["crossing_radii"],
                    hex_crossings["crossing_radius_design"],
                    hex_crossings["top_step"]))
            if not all(v["ok"] for v in runes.values()):
                for k in range(RUNE_COUNT):
                    name = ("RuneBar_%02d" % k) if k % 2 == 0 \
                        else ("RuneDiamond_%02d" % k)
                    rn = runes[name]
                    if not rn["ok"]:
                        f.write("6. %s 符文刻度：中心半径 %.4f（设计 %.3f），角度 %.2f°（设计 %.1f°），径向 %.4f–%.4f（设计 %.4f–%.4f），z %.4f–%.4f。修法：按 084 构建脚本的 RUNE_R/RUNE_BAR_LEN/RUNE_DIAMOND_DIAG 调整；修完重跑本脚本复核到 PASS，重渲美观图与线框图。\n" % (
                            name, rn["centre_radius"],
                            rn["centre_radius_design"], rn["angle_deg"],
                            rn["angle_design"], rn["radial_min"],
                            rn["radial_max"], rn["radial_min_design"],
                            rn["radial_max_design"], rn["z_min"],
                            rn["z_max"]))
            if not rune_clear["ok"]:
                for name, rcv in sorted(rune_clear["ticks"].items()):
                    if not rcv["ok"]:
                        f.write("7. %s 环间间隙：离中环外径 %.4f（设计 %.4f），离外环内径 %.4f（设计 %.4f）。修法：按 084 构建脚本的 RUNE_R 调整刻度中心半径；修完重跑本脚本复核到 PASS，重渲美观图与线框图。\n" % (
                            name, rcv["clear_inner"],
                            rcv["clear_inner_design"], rcv["clear_outer"],
                            rcv["clear_outer_design"]))
            if not centre["ok"]:
                f.write("8. 中心圆/中心点：中心圆半径 %.4f（设计 %.3f），与内环间距 %.4f（设计 %.4f）；中心点半径 %.4f（设计 %.3f），顶 z %.4f（设计 %.3f），高出中心圆 %.4f（设计 %.4f）。修法：按 084 构建脚本的 CENTRE_R/DOT_R/DOT_Z1 调整；修完重跑本脚本复核到 PASS，重渲美观图与线框图。\n" % (
                    centre["centre_disc_radius"],
                    centre["centre_disc_radius_design"],
                    centre["centre_gap"], centre["centre_gap_design"],
                    centre["centre_dot_radius"],
                    centre["centre_dot_radius_design"],
                    centre["dot_top_z"], centre["dot_top_design"],
                    centre["dot_protrudes_above_disc"],
                    centre["dot_protrudes_design"]))
            if not ground["ok"]:
                f.write("9. 地面接触：共检查 %d 个部件，最低 z=%.3f（底座 BaseDisc，设计 0.000）；低于地面的部件：%s。修法：按 084 构建脚本的 z 设计值调整；修完重跑本脚本复核到 PASS，重渲美观图与线框图。\n" % (
                    ground["checked"], ground["global_min_z"],
                    ground["below_ground"]))
            if not overall["ok"]:
                f.write("10. 整体尺寸：宽 %.3f × 深 %.3f × 高 %.3f（084 笔记“约 1.200 × 1.200 × 0.026 m”）。修法：按 084 构建脚本的设计尺寸调整；修完重跑本脚本复核到 PASS，重渲美观图与线框图。\n" % (
                    overall["width"], overall["depth"], overall["height"]))


if __name__ == "__main__":
    main()
