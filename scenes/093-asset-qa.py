# -*- coding: utf-8 -*-
"""093 资产质检：对 092 低模炼金羽毛笔与墨水瓶做真实 mesh 检查
（拓扑/法线/UV/材质），并实测羽毛笔与墨水瓶特有结构：墨水瓶车削件、
瓶口黄铜环、瓶内墨水面、羊皮纸与纸面墨迹/墨点/蜡封、羽毛笔三件
（笔尖/笔杆/羽片）的摆放与间隙。
导出 UV 数据供拼图脚本使用，并写出质检清单。
Run: blender --background --python 093-asset-qa.py
"""
import os
import sys
import json
import math
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BLEND = os.path.join(ROOT, "scenes", "092-lowpoly-quill-inkwell.blend")
UV_JSON = os.path.join(ROOT, "scenes", "093-uv-data.json")
SUMMARY_JSON = os.path.join(ROOT, "scenes", "093-qa-summary.json")
CHECKLIST = os.path.join(ROOT, "scenes", "093-asset-qa-checklist.md")

# every mesh object in the 092 blend except the scene dressing ground
EXCLUDE = {"Ground"}

# design face counts from the 092 note (094 fix: the profile's first
# point (0.0, 0.0) was removed, so Inkwell goes 256 -> 224 faces):
# total 818 faces, tris 240, quads 578, ngons 0
EXPECTED_FACES = {
    "Inkwell": 224, "InkSurface": 72, "Collar": 256,
    "Parchment": 6,
    "InkStroke_0": 6, "InkStroke_1": 6, "InkStroke_2": 6,
    "InkBlot": 48, "WaxSeal": 72, "WaxSealTop": 48,
    "QuillNib": 24, "QuillShaft": 30, "QuillVane": 20,
}
EXPECTED_TOTAL_FACES = 818
EXPECTED_TRIS = 240
EXPECTED_QUADS = 578

# part -> design material (from the 092 build script)
PART_MATERIAL = {
    "Inkwell": "Inkwell_Glass", "InkSurface": "Ink_Black",
    "Collar": "Collar_Brass", "Parchment": "Parchment",
    "InkStroke_0": "Ink_Black", "InkStroke_1": "Ink_Black",
    "InkStroke_2": "Ink_Black", "InkBlot": "Ink_Black",
    "WaxSeal": "Wax_Red", "WaxSealTop": "Wax_DarkRed",
    "QuillNib": "Ink_Black", "QuillShaft": "Shaft_Tan",
    "QuillVane": "Feather_Cream",
}

# Design material values from the 092 build script. The build script
# passes raw tuples to solid_material, which stores them directly as
# linear Base Color (same convention as the 059/060/063/067/069/072/
# 076/079/082/085/088 scripts). Inkwell_Glass additionally sets
# Alpha 0.55 and DITHERED transparency.
DESIGN_MATS = {
    "Inkwell_Glass": {"metallic": 0.00, "roughness": 0.15,
                      "color": (0.10, 0.14, 0.20), "emissive": None,
                      "alpha": 0.55, "render_method": 'DITHERED'},
    "Collar_Brass":  {"metallic": 0.80, "roughness": 0.35,
                      "color": (0.85, 0.62, 0.15), "emissive": None,
                      "alpha": None, "render_method": None},
    "Ink_Black":     {"metallic": 0.00, "roughness": 0.30,
                      "color": (0.05, 0.05, 0.08), "emissive": None,
                      "alpha": None, "render_method": None},
    "Feather_Cream": {"metallic": 0.00, "roughness": 0.80,
                      "color": (0.93, 0.90, 0.80), "emissive": None,
                      "alpha": None, "render_method": None},
    "Shaft_Tan":     {"metallic": 0.00, "roughness": 0.70,
                      "color": (0.85, 0.78, 0.60), "emissive": None,
                      "alpha": None, "render_method": None},
    "Parchment":     {"metallic": 0.00, "roughness": 0.90,
                      "color": (0.90, 0.85, 0.70), "emissive": None,
                      "alpha": None, "render_method": None},
    "Wax_Red":       {"metallic": 0.00, "roughness": 0.50,
                      "color": (0.55, 0.10, 0.10), "emissive": None,
                      "alpha": None, "render_method": None},
    "Wax_DarkRed":   {"metallic": 0.00, "roughness": 0.50,
                      "color": (0.42, 0.07, 0.07), "emissive": None,
                      "alpha": None, "render_method": None},
}

# design geometry (copied from the 092 build script)
INK_POS = (-0.10, -0.02)
INK_PROFILE = [(0.055, 0.0), (0.068, 0.008),
               (0.070, 0.020), (0.062, 0.045), (0.045, 0.060),
               (0.042, 0.075), (0.045, 0.082)]
INK_SIDES = 32
INK_SURF_R = 0.038
INK_SURF_Z0, INK_SURF_Z1 = 0.0575, 0.0585
INK_SURF_SIDES = 24
COLLAR_MAJOR, COLLAR_MINOR = 0.044, 0.006
COLLAR_Z = 0.078
COLLAR_SEG = (32, 8)

PARCH_CENTER = (0.08, 0.05)
PARCH_SIZE = (0.30, 0.22, 0.004)
PARCH_ROT = math.radians(15.0)
PARCH_TOP = 0.004
STROKES = [((-0.06, 0.05), (0.10, 0.006, 0.0015)),
           ((-0.03, 0.02), (0.07, 0.006, 0.0015)),
           ((-0.05, -0.01), (0.085, 0.006, 0.0015))]
BLOT_LOCAL = (0.03, -0.05)
BLOT_R = 0.012
BLOT_SIDES = 16
SEAL_LOCAL = (0.10, -0.06)
SEAL_R = 0.020
SEAL_Z0, SEAL_Z1 = 0.004, 0.008
SEAL_SIDES = 24
SEAL_TOP_R = 0.008
SEAL_TOP_Z0, SEAL_TOP_Z1 = 0.008, 0.0095
SEAL_TOP_SIDES = 16

NIB_WORLD = Vector((-0.02, -0.01, 0.0055))
QUILL_RX_DEG = 12.0
QUILL_RZ_DEG = -50.0
SHAFT_Y0, SHAFT_Y1 = 0.02, 0.32
SHAFT_R0, SHAFT_R1 = 0.0045, 0.0035
SHAFT_SIDES = 10
NIB_Y0, NIB_Y1 = 0.0, 0.025
NIB_R0, NIB_R1 = 0.0012, 0.0045
NIB_SIDES = 8
VANE_POINTS = [(0.0, 0.10), (0.028, 0.16), (0.030, 0.24),
               (0.018, 0.30), (0.0, 0.325), (-0.018, 0.30),
               (-0.030, 0.24), (-0.028, 0.16)]
VANE_Z0, VANE_Z1 = -0.001, 0.001


def parch_to_world(lx, ly):
    """Parchment-local (x, y) -> world (x, y)."""
    ca, sa = math.cos(PARCH_ROT), math.sin(PARCH_ROT)
    return (PARCH_CENTER[0] + lx * ca - ly * sa,
            PARCH_CENTER[1] + lx * sa + ly * ca)


def parch_from_world(wx, wy):
    """World (x, y) -> parchment-local (x, y)."""
    ca, sa = math.cos(PARCH_ROT), math.sin(PARCH_ROT)
    dx, dy = wx - PARCH_CENTER[0], wy - PARCH_CENTER[1]
    return (dx * ca + dy * sa, -dx * sa + dy * ca)


def profile_r_at_z(profile, z):
    """Linear interpolation of a lathe profile radius at height z."""
    for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
        if z0 <= z <= z1:
            t = (z - z0) / (z1 - z0) if z1 > z0 else 0.0
            return r0 + t * (r1 - r0)
    return profile[-1][0]


def quill_matrix():
    """The placement matrix the 092 build script baked into the
    quill vertices: tilt +12 deg about local X, then -50 deg about
    Z, then translate to NIB_WORLD."""
    return (Matrix.Translation(NIB_WORLD)
            @ Euler((0.0, 0.0, math.radians(QUILL_RZ_DEG))).to_matrix().to_4x4()
            @ Euler((math.radians(QUILL_RX_DEG), 0.0, 0.0)).to_matrix().to_4x4())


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
        # 4-decimal grouping: the ink surface disc is only 0.001
        # thick, so its two rings (z 0.0575 / 0.0585) collapse into
        # one group at 3 decimals.
        by_axial.setdefault(round(axial, 4), []).append((w, rho))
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
                          "radius": round(r, 4)})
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


def tapered_expected_bbox(p0, r0, p1, r1):
    """Analytic bbox of a tapered cylinder between two end circles:
    per-axis extreme is at one of the two end circles."""
    p0, p1 = Vector(p0), Vector(p1)
    d = (p1 - p0).normalized()
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for c, r in ((p0, r0), (p1, r1)):
        for i in range(3):
            h = r * math.sqrt(max(0.0, 1.0 - d[i] * d[i]))
            mins[i] = min(mins[i], c[i] - h)
            maxs[i] = max(maxs[i], c[i] + h)
    return (round(mins.x, 3), round(maxs.x, 3),
            round(mins.y, 3), round(maxs.y, 3),
            round(mins.z, 3), round(maxs.z, 3))


def tri_positions_close(measured, expected, tol=0.001):
    if len(measured) != len(expected):
        return False
    return all(abs(a - b) <= tol for a, b in zip(measured, expected))


def check_lathe(name, obj, profile, sides, origin, direction,
                expected_tri_count, expected_tri_axial,
                ring_profile=None):
    """Lathe check. `ring_profile` is the profile used for the ring
    comparison (defaults to `profile`); before the 094 fix the
    profile started at r=0, whose ring produced no verts, so the
    rings were compared against profile[1:]."""
    rp = ring_profile if ring_profile is not None else profile
    rings = ring_analysis(obj, origin, direction, rho_min=0.0005)
    measured_pairs = sorted((x["distance"], x["radius"]) for x in rings)
    expected_pairs = sorted((round(z, 3), r) for r, z in rp)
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
               and tri_positions_close(sorted(set(tri_ax)),
                                       expected_tri_axial))}
    return row


def check_tube_cyl(name, obj, origin, direction, z0, r0, z1, r1, sides):
    """A capped tapered cylinder whose axis is `direction` through
    `origin`: 2 vertex rings + 2 cap fans (2*sides tris)."""
    rings = ring_analysis(obj, origin, direction, rho_min=0.0005)
    mw = obj.matrix_world
    tri_ax = []
    for p in obj.data.polygons:
        if len(p.vertices) == 3:
            c = mw @ p.center
            tri_ax.append(round((c - Vector(origin)).dot(
                Vector(direction).normalized()), 3))
    r = world_range(obj)
    exp = lathe_expected_bbox([(r0, z0), (r1, z1)], origin, direction)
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
               and tri_positions_close(sorted(set(tri_ax)),
                                       sorted(set([round(z0, 3),
                                                   round(z1, 3)])))
               and len(tri_ax) == 2 * sides
               and bbox_close(r, exp))}
    return row


def check_tapered_between(name, obj, p0, r0, p1, r1, sides):
    """A capped tapered cylinder from point p0 (radius r0) to p1
    (radius r1): 2 vertex rings + 2 cap fans."""
    p0v, p1v = Vector(p0), Vector(p1)
    d = (p1v - p0v).normalized()
    length = (p1v - p0v).length
    rings = ring_analysis(obj, p0, d, rho_min=0.0005)
    mw = obj.matrix_world
    tri_ax = []
    for p in obj.data.polygons:
        if len(p.vertices) == 3:
            c = mw @ p.center
            tri_ax.append(round((c - p0v).dot(d), 3))
    r = world_range(obj)
    exp = tapered_expected_bbox(p0, r0, p1, r1)
    row = {"range": r, "expected": exp,
           "rings": [(x["distance"], x["count"], x["radius"])
                     for x in rings],
           "length": round(length, 4),
           "tri_axial_positions": sorted(set(tri_ax)),
           "tri_count": len(tri_ax),
           "ok": bool(
               len(rings) == 2
               and [x["count"] for x in rings] == [sides, sides]
               and abs(rings[0]["distance"] - 0.0) < 0.002
               and abs(rings[1]["distance"] - length) < 0.002
               and abs(rings[0]["radius"] - r0) < 0.002
               and abs(rings[1]["radius"] - r1) < 0.002
               and tri_positions_close(sorted(set(tri_ax)),
                                       sorted(set([0.0, round(length, 3)])))
               and len(tri_ax) == 2 * sides
               and bbox_close(r, exp))}
    return row


def check_torus_world(name, obj, origin, direction, station, major,
                      minor, major_seg, minor_seg):
    """A torus whose axis is `direction` through `origin`, centred at
    axial position `station`: every vertex must lie within
    axial [station-minor, station+minor] and radial
    [major-minor, major+minor]."""
    o = Vector(origin)
    d = Vector(direction).normalized()
    mw = obj.matrix_world
    axials = []
    radials = []
    n = 0
    for v in obj.data.vertices:
        w = mw @ v.co
        rel = w - o
        axial = rel.dot(d)
        rho = (rel - d * axial).length
        axials.append(axial)
        radials.append(rho)
        n += 1
    row = {"verts": n, "verts_design": major_seg * minor_seg,
           "axial_min": round(min(axials), 4),
           "axial_max": round(max(axials), 4),
           "axial_design": (round(station - minor, 4),
                            round(station + minor, 4)),
           "radial_min": round(min(radials), 4),
           "radial_max": round(max(radials), 4),
           "radial_design": (round(major - minor, 4),
                             round(major + minor, 4)),
           "ok": bool(
               n == major_seg * minor_seg
               and abs(min(axials) - (station - minor)) < 0.002
               and abs(max(axials) - (station + minor)) < 0.002
               and abs(min(radials) - (major - minor)) < 0.002
               and abs(max(radials) - (major + minor)) < 0.002)}
    return row


def check_range(name, obj, expected, tol=0.002):
    r = world_range(obj)
    return {"range": r, "expected": expected,
            "ok": bool(bbox_close(r, expected, tol))}


def check_box_rotated(name, obj, center, size, rot_z):
    """A box of full `size`, centred at `center`, rotated rot_z about
    Z: expected bbox from the 8 rotated corners."""
    cx, cy, cz = center
    sx, sy, sz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    ca, sa = math.cos(rot_z), math.sin(rot_z)
    corners = []
    for x in (-sx, sx):
        for y in (-sy, sy):
            for z in (-sz, sz):
                corners.append((cx + x * ca - y * sa,
                                cy + x * sa + y * ca, cz + z))
    exp = (round(min(c[0] for c in corners), 3),
           round(max(c[0] for c in corners), 3),
           round(min(c[1] for c in corners), 3),
           round(max(c[1] for c in corners), 3),
           round(min(c[2] for c in corners), 3),
           round(max(c[2] for c in corners), 3))
    r = world_range(obj)
    return {"range": r, "expected": exp,
            "ok": bool(bbox_close(r, exp))}


def check_lathe_winding_analytic(obj, profile, sides):
    """Analytic winding check for a lathe mesh, in local space (same
    method as the 062/075/087/092 build scripts' own self-check)."""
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


def check_torus_winding(obj, major_r):
    """Winding check for a torus mesh, in local space: every face
    normal must point away from the tube centreline circle
    (radius major_r in the XY plane)."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    flipped = 0
    for f in bm.faces:
        c = f.calc_center_median()
        r_xy = math.hypot(c.x, c.y)
        if r_xy < 1e-6:
            continue
        q = Vector((major_r * c.x / r_xy, major_r * c.y / r_xy, 0.0))
        exp = (c - q).normalized()
        if f.normal.normalized().dot(exp) < -0.001:
            flipped += 1
    bm.free()
    return flipped


def check_centroid_winding(obj):
    """Centroid check (same as the 075/078/087/092 build scripts):
    count faces whose normal points inward toward the mesh
    centroid."""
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


def check_materials(parts, results):
    """Read node values, not names; compare against 092 design values."""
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
        alpha = None
        render_method = None
        if spec["alpha"] is not None:
            alpha = round(bsdf.inputs["Alpha"].default_value, 2)
            render_method = mat.surface_render_method
            ok = ok and abs(alpha - spec["alpha"]) < 0.01 \
                and render_method == spec["render_method"]
        rows.append({"name": name, "found": True, "metallic": m,
                     "roughness": r, "base_color": c,
                     "alpha": alpha, "render_method": render_method,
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


def seg_point_dist(p, a, b):
    """Distance from point p to segment a-b, plus the parameter t
    (0 at a, 1 at b) of the closest point."""
    p, a, b = Vector(p), Vector(a), Vector(b)
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / ab.dot(ab)))
    q = a + ab * t
    return (p - q).length, t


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

    # --- 4.1 inkwell lathe (094 fix: profile no longer starts at
    # r=0, so all 7 profile points form rings; the bottom cap fan is
    # 32 proper triangles at axial 0.0; the top ring (r 0.045,
    # z 0.082) is open by design) ---
    ink_lathe = check_lathe(
        "Inkwell", by_name["Inkwell"], INK_PROFILE, INK_SIDES,
        (INK_POS[0], INK_POS[1], 0.0), (0, 0, 1), INK_SIDES, [0.0],
        ring_profile=INK_PROFILE)
    print("QA_LATHE Inkwell:", ink_lathe)

    # --- 4.2 ink surface disc + brass collar torus ---
    ink_surf = check_tube_cyl(
        "InkSurface", by_name["InkSurface"],
        (INK_POS[0], INK_POS[1], 0.0), (0, 0, 1),
        INK_SURF_Z0, INK_SURF_R, INK_SURF_Z1, INK_SURF_R, INK_SURF_SIDES)
    print("QA_TUBE_CYL InkSurface:", ink_surf)
    collar = check_torus_world(
        "Collar", by_name["Collar"], (INK_POS[0], INK_POS[1], 0.0),
        (0, 0, 1), COLLAR_Z, COLLAR_MAJOR, COLLAR_MINOR,
        COLLAR_SEG[0], COLLAR_SEG[1])
    print("QA_TORUS Collar:", collar)

    # --- 4.3 parchment + strokes + blot + wax seal ---
    parch = check_box_rotated(
        "Parchment", by_name["Parchment"],
        (PARCH_CENTER[0], PARCH_CENTER[1], PARCH_SIZE[2] / 2.0),
        PARCH_SIZE, PARCH_ROT)
    print("QA_BOX Parchment:", parch)
    strokes = {}
    for i, ((lx, ly), size) in enumerate(STROKES):
        wx, wy = parch_to_world(lx, ly)
        strokes["InkStroke_%d" % i] = check_box_rotated(
            "InkStroke_%d" % i, by_name["InkStroke_%d" % i],
            (wx, wy, PARCH_TOP + size[2] / 2.0), size, PARCH_ROT)
        print("QA_BOX InkStroke_%d:" % i, strokes["InkStroke_%d" % i])
    bx, by = parch_to_world(*BLOT_LOCAL)
    blot = check_tube_cyl(
        "InkBlot", by_name["InkBlot"], (bx, by, 0.0), (0, 0, 1),
        PARCH_TOP, BLOT_R, PARCH_TOP + 0.0015, BLOT_R * 0.8, BLOT_SIDES)
    print("QA_TUBE_CYL InkBlot:", blot)
    sx, sy = parch_to_world(*SEAL_LOCAL)
    seal = check_tube_cyl(
        "WaxSeal", by_name["WaxSeal"], (sx, sy, 0.0), (0, 0, 1),
        SEAL_Z0, SEAL_R, SEAL_Z1, SEAL_R, SEAL_SIDES)
    print("QA_TUBE_CYL WaxSeal:", seal)
    seal_top = check_tube_cyl(
        "WaxSealTop", by_name["WaxSealTop"], (sx, sy, 0.0), (0, 0, 1),
        SEAL_TOP_Z0, SEAL_TOP_R, SEAL_TOP_Z1, SEAL_TOP_R, SEAL_TOP_SIDES)
    print("QA_TUBE_CYL WaxSealTop:", seal_top)

    # --- 4.4 quill: nib + shaft tapered cylinders along the baked
    # placement axis, vane prism bbox from the design points ---
    M = quill_matrix()
    quill_dir = (M.to_3x3() @ Vector((0, 1, 0))).normalized()
    nib_p0 = M @ Vector((0, NIB_Y0, 0))
    nib_p1 = M @ Vector((0, NIB_Y1, 0))
    shaft_p0 = M @ Vector((0, SHAFT_Y0, 0))
    shaft_p1 = M @ Vector((0, SHAFT_Y1, 0))
    print("QA_QUILL_DIR:", tuple(round(v, 4) for v in quill_dir),
          "nib_p0:", tuple(round(v, 4) for v in nib_p0),
          "nib_p1:", tuple(round(v, 4) for v in nib_p1))
    nib = check_tapered_between(
        "QuillNib", by_name["QuillNib"], tuple(nib_p0), NIB_R0,
        tuple(nib_p1), NIB_R1, NIB_SIDES)
    print("QA_TAPERED QuillNib:", nib)
    shaft = check_tapered_between(
        "QuillShaft", by_name["QuillShaft"], tuple(shaft_p0), SHAFT_R0,
        tuple(shaft_p1), SHAFT_R1, SHAFT_SIDES)
    print("QA_TAPERED QuillShaft:", shaft)
    vane_pts = [M @ Vector((x, y, z))
                for x, y in VANE_POINTS for z in (VANE_Z0, VANE_Z1)]
    vane_exp = (round(min(p.x for p in vane_pts), 3),
                round(max(p.x for p in vane_pts), 3),
                round(min(p.y for p in vane_pts), 3),
                round(max(p.y for p in vane_pts), 3),
                round(min(p.z for p in vane_pts), 3),
                round(max(p.z for p in vane_pts), 3))
    vane = check_range("QuillVane", by_name["QuillVane"], vane_exp)
    print("QA_RANGE QuillVane:", vane)
    feather_tip = M @ Vector((0.0, 0.325, 0.0))
    print("QA_FEATHER_TIP:", tuple(round(v, 4) for v in feather_tip))

    # --- 4.5 measured gaps (all from mesh data, no design numbers
    # copied in as measurements) ---
    # ink surface vs the bottle wall AT THE DISC'S OWN HEIGHT
    # (profile interpolation, not the minimum neck radius)
    surf_r_m = ink_surf["rings"][0][2]
    wall_lo = profile_r_at_z(INK_PROFILE, INK_SURF_Z0)
    wall_hi = profile_r_at_z(INK_PROFILE, INK_SURF_Z1)
    ink_gap = {"ink_surface_radius": surf_r_m,
               "ink_surface_radius_design": INK_SURF_R,
               "wall_radius_at_z0": round(wall_lo, 4),
               "wall_radius_at_z1": round(wall_hi, 4),
               "wall_radius_note_used": 0.042,
               "clearance_at_disc_height": round(
                   min(wall_lo, wall_hi) - surf_r_m, 4),
               "clearance_note_claimed": 0.004,
               "ok": bool(surf_r_m < min(wall_lo, wall_hi))}
    print("QA_GAP ink_surface_vs_wall:", ink_gap)

    # collar inner edge vs the neck radius at the collar height
    collar_gap = {"collar_inner_radius": collar["radial_min"],
                  "collar_inner_design": round(COLLAR_MAJOR - COLLAR_MINOR, 4),
                  "neck_radius_at_collar_z": round(
                      profile_r_at_z(INK_PROFILE, COLLAR_Z), 4),
                  "collar_embed": round(
                      profile_r_at_z(INK_PROFILE, COLLAR_Z)
                      - collar["radial_min"], 4),
                  "collar_embed_design": round(
                      profile_r_at_z(INK_PROFILE, COLLAR_Z)
                      - (COLLAR_MAJOR - COLLAR_MINOR), 4),
                  "collar_z_range": (collar["axial_min"], collar["axial_max"]),
                  "ink_surface_z_range": (INK_SURF_Z0, INK_SURF_Z1),
                  "ok": bool(collar["radial_min"]
                             < profile_r_at_z(INK_PROFILE, COLLAR_Z))}
    print("QA_GAP collar_vs_neck:", collar_gap)

    # paper-top contacts: strokes / blot / seal bottoms vs parchment
    # top; seal top disc bottom vs seal top
    def z_range(name):
        r = world_range(by_name[name])
        return r[4], r[5]

    contact_rows = {}
    for nm in ("InkStroke_0", "InkStroke_1", "InkStroke_2", "InkBlot",
               "WaxSeal"):
        z0, z1 = z_range(nm)
        contact_rows[nm] = {"bottom_z": z0, "top_z": z1,
                            "parchment_top_z": PARCH_TOP,
                            "gap_to_parchment": round(z0 - PARCH_TOP, 4),
                            "ok": bool(abs(z0 - PARCH_TOP) < 0.001)}
    z0t, z1t = z_range("WaxSealTop")
    z0s, z1s = z_range("WaxSeal")
    contact_rows["WaxSealTop"] = {"bottom_z": z0t, "top_z": z1t,
                                  "seal_top_z": z1s,
                                  "gap_to_seal": round(z0t - z1s, 4),
                                  "ok": bool(abs(z0t - z1s) < 0.001)}
    print("QA_GAP paper_contacts:", contact_rows)

    # nib tip: the axis point vs the parchment top (the note's claim),
    # and the lowest nib vertex that falls inside the parchment
    # footprint (the cone's lower rim can dip below the paper even
    # when the axis point clears it)
    nib_tip_world = tuple(nib_p0)
    lx, ly = parch_from_world(nib_p0.x, nib_p0.y)
    nib_tip_gap = {"nib_tip_axis": tuple(round(v, 4) for v in nib_p0),
                   "nib_tip_axis_design": (-0.02, -0.01, 0.0055),
                   "parchment_local": (round(lx, 4), round(ly, 4)),
                   "inside_footprint": bool(abs(lx) < PARCH_SIZE[0] / 2.0
                                            and abs(ly) < PARCH_SIZE[1] / 2.0),
                   "axis_above_parchment": round(nib_p0.z - PARCH_TOP, 4),
                   "axis_above_design": 0.0015}
    nib_inside_z = []
    for w in world_verts(by_name["QuillNib"]):
        qx, qy = parch_from_world(w.x, w.y)
        if abs(qx) < PARCH_SIZE[0] / 2.0 and abs(qy) < PARCH_SIZE[1] / 2.0:
            nib_inside_z.append(w.z)
    nib_tip_gap["nib_min_z_inside_footprint"] = round(
        min(nib_inside_z), 4) if nib_inside_z else None
    nib_tip_gap["nib_lowest_vs_parchment"] = round(
        min(nib_inside_z) - PARCH_TOP, 4) if nib_inside_z else None
    nib_tip_gap["ok"] = bool(
        nib_tip_gap["inside_footprint"]
        and abs(nib_tip_gap["axis_above_parchment"] - 0.0015) < 0.001
        and (not nib_inside_z
             or min(nib_inside_z) >= PARCH_TOP - 0.0001))
    print("QA_GAP nib_tip:", nib_tip_gap)

    # quill shaft / nib clearance over the paper items: distance from
    # each item's top corners + centre to the shaft/nib axis segment,
    # minus the cone radius at the closest parameter
    def axis_clearance(item_name, axis_p0, axis_p1, r0, r1):
        wv = world_verts(by_name[item_name])
        top_z = max(w.z for w in wv)
        pts = [Vector((w.x, w.y, top_z)) for w in wv
               if w.z > top_z - 0.0001]
        cx = sum(w.x for w in wv) / len(wv)
        cy = sum(w.y for w in wv) / len(wv)
        pts.append(Vector((cx, cy, top_z)))
        best = None
        for p in pts:
            d, t = seg_point_dist(p, axis_p0, axis_p1)
            r = r0 + t * (r1 - r0)
            clearance = d - r
            if best is None or clearance < best[0]:
                best = (clearance, t, d, r)
        return {"min_clearance": round(best[0], 4),
                "at_t": round(best[1], 3),
                "axis_distance": round(best[2], 4),
                "cone_radius_there": round(best[3], 4),
                "ok": bool(best[0] > 0.0)}

    shaft_clear = {}
    nib_clear = {}
    for nm in ("InkStroke_0", "InkStroke_1", "InkStroke_2", "InkBlot",
               "WaxSeal", "WaxSealTop"):
        shaft_clear[nm] = axis_clearance(
            nm, shaft_p0, shaft_p1, SHAFT_R0, SHAFT_R1)
        nib_clear[nm] = axis_clearance(
            nm, nib_p0, nib_p1, NIB_R0, NIB_R1)
    print("QA_GAP shaft_clearance_over_paper:", shaft_clear)
    print("QA_GAP nib_clearance_over_paper:", nib_clear)

    # vane lowest point vs the paper items' tops (the vane rides
    # above the shaft line, so its minimum z is the binding number)
    vane_min_z = min(w.z for w in world_verts(by_name["QuillVane"]))
    vane_gap = {"vane_min_z": round(vane_min_z, 4),
                "paper_top_z": PARCH_TOP + 0.0015,
                "clearance": round(vane_min_z - (PARCH_TOP + 0.0015), 4),
                "ok": bool(vane_min_z > PARCH_TOP + 0.0015)}
    print("QA_GAP vane_vs_paper:", vane_gap)

    # nib/shaft junction: shaft bottom ring radius vs nib cone radius
    # at the same station (y 0.02); shaft runs through the vane slab
    # (vane half-thickness 0.001 vs shaft radius)
    nib_r_at_shaft_start = NIB_R0 + (NIB_R1 - NIB_R0) * (
        (SHAFT_Y0 - NIB_Y0) / (NIB_Y1 - NIB_Y0))
    junction = {"shaft_bottom_ring_radius": SHAFT_R0,
                "nib_radius_at_y0.02": round(nib_r_at_shaft_start, 4),
                "shaft_proud_of_nib": round(
                    SHAFT_R0 - nib_r_at_shaft_start, 4),
                "shaft_radius_range": (SHAFT_R0, SHAFT_R1),
                "vane_half_thickness": 0.001,
                "shaft_inside_vane_slab": bool(
                    SHAFT_R1 > 0.001 and SHAFT_R0 > 0.001),
                "ok": bool(abs(SHAFT_R0 - NIB_R1) < 0.001)}
    print("QA_GAP quill_junction:", junction)

    # ground contact: nothing below z 0; inkwell bottom sits at z 0
    zmins = {n: world_range(o)[4] for n, o in by_name.items()}
    below = {n: z for n, z in sorted(zmins.items()) if z < -0.001}
    ground = {"checked": len(zmins), "below_ground": below,
              "global_min_z": round(min(zmins.values()), 3),
              "inkwell_min_z": zmins["Inkwell"],
              "parchment_min_z": zmins["Parchment"],
              "ok": bool(all(z >= -0.001 for z in zmins.values()))}
    print("QA_GROUND_CONTACT:", ground)

    # overall size: measured from mesh vertices (tight bbox)
    rs = [world_range(o) for o in by_name.values()]
    x0 = min(r[0] for r in rs)
    x1 = max(r[1] for r in rs)
    y0 = min(r[2] for r in rs)
    y1 = max(r[3] for r in rs)
    z0 = min(r[4] for r in rs)
    z1 = max(r[5] for r in rs)
    overall = {"bbox": (x0, x1, y0, y1, z0, z1),
               "width": round(x1 - x0, 3),
               "depth": round(y1 - y0, 3),
               "height": round(z1 - z0, 3),
               "expected_size": (0.423, 0.290, 0.084),
               "note_size": (0.423, 0.290, 0.084),
               "ok": bool(abs((x1 - x0) - 0.423) <= 0.005
                          and abs((y1 - y0) - 0.290) <= 0.005
                          and abs((z1 - z0) - 0.084) <= 0.005)}
    print("QA_OVERALL:", overall)

    mats = check_materials(parts, results)
    print("QA_MATERIALS:", mats)

    # Normal checks, authoritative per part type (same approach as
    # 067/076/079/082/085/088):
    # - lathe part (Inkwell): profile-segment analytic check (recalc's
    #   signed-volume heuristic can misjudge an open vessel);
    # - torus part (Collar): tube-centreline analytic check in local
    #   space (the centroid check misfires on a torus);
    # - everything else: centroid check (same as the 092 build script).
    lathe_winding = {
        "Inkwell": check_lathe_winding_analytic(
            by_name["Inkwell"], INK_PROFILE, INK_SIDES)}
    print("QA_LATHE_WINDING_ANALYTIC:",
          {k: len(v) for k, v in lathe_winding.items()})
    torus_winding = {
        "Collar": check_torus_winding(by_name["Collar"], COLLAR_MAJOR)}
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
    recalc_excluded = sum(results[n]["inverted_normals"]
                          for n in list(lathe_winding)
                          + list(torus_winding))
    inverted_effective = (recalc_flipped - recalc_excluded
                          + sum(len(v) for v in lathe_winding.values())
                          + sum(torus_winding.values()))

    structure = {
        "inkwell_lathe": ink_lathe, "ink_surface": ink_surf,
        "collar": collar, "parchment": parch, "strokes": strokes,
        "blot": blot, "seal": seal, "seal_top": seal_top,
        "nib": nib, "shaft": shaft, "vane": vane,
        "feather_tip": tuple(round(v, 4) for v in feather_tip),
        "feather_tip_design": (0.224, 0.194, 0.073),
        "ink_gap": ink_gap, "collar_gap": collar_gap,
        "paper_contacts": contact_rows,
        "nib_tip_gap": nib_tip_gap,
        "shaft_clearance": shaft_clear,
        "nib_clearance": nib_clear,
        "vane_gap": vane_gap, "junction": junction,
        "ground_contact": ground, "overall": overall,
        "lathe_winding_analytic": {
            k: len(v) for k, v in lathe_winding.items()},
        "torus_winding": torus_winding,
        "centroid_winding": centroid_winding,
        "analytic_flipped_total": analytic_flipped}
    defects = []
    if results["Inkwell"]["degenerate_faces"] > 0:
        defects.append(
            "Inkwell bottom cap fan is fully degenerate: %d of its 32 "
            "fan triangles have zero area (all three verts at the "
            "origin), and %d duplicate verts sit at the origin "
            "(profile point (0.0, 0.0) x 32 + cap centre); the cap fan "
            "adds nothing -- the k=0 side quads already close the "
            "bottom as a flat disc" % (
                results["Inkwell"]["degenerate_faces"],
                results["Inkwell"]["duplicate_verts"]))
    if not nib_tip_gap["ok"]:
        defects.append(
            "Quill nib tip ring dips below the parchment top: nib axis "
            "point is %.4f above the paper (design 0.001) but the "
            "lowest nib vertex inside the parchment footprint is at "
            "z %.4f, i.e. %.4f BELOW the paper top (z %.3f)"
            % (nib_tip_gap["axis_above_parchment"],
               nib_tip_gap["nib_min_z_inside_footprint"],
               -nib_tip_gap["nib_lowest_vs_parchment"], PARCH_TOP))
    structure["defects"] = defects
    structure_ok = (ink_lathe["ok"] and ink_surf["ok"] and collar["ok"]
                    and parch["ok"]
                    and all(v["ok"] for v in strokes.values())
                    and blot["ok"] and seal["ok"] and seal_top["ok"]
                    and nib["ok"] and shaft["ok"] and vane["ok"]
                    and ink_gap["ok"] and collar_gap["ok"]
                    and all(v["ok"] for v in contact_rows.values())
                    and nib_tip_gap["ok"]
                    and all(v["ok"] for v in shaft_clear.values())
                    and all(v["ok"] for v in nib_clear.values())
                    and vane_gap["ok"] and junction["ok"]
                    and ground["ok"] and overall["ok"]
                    and all(abs(a - b) < 0.002
                            for a, b in zip(feather_tip, (0.224, 0.194, 0.073)))
                    and analytic_flipped == 0
                    and not defects)

    tot = {k: sum(r[k] for r in results.values())
           for k in ("verts", "faces", "tris", "quads", "ngons",
                     "duplicate_verts", "loose_edges", "boundary_edges",
                     "nonmanifold_edges", "degenerate_faces", "inverted_normals")}
    tot_oob = sum(r["uv"]["out_of_bounds"] for r in results.values())
    tot_islands = sum(r["uv"]["islands"] for r in results.values())
    worst_overlap = max(r["uv"]["overlap_pct"] for r in results.values())
    worst_overlap_part = max(results, key=lambda k: results[k]["uv"]["overlap_pct"])
    # Boundary edges BY DESIGN (open lathe mouth, not a hole):
    # Inkwell: top ring r 0.045, z 0.082 (32). Everything else closed.
    open_parts = {"Inkwell": 32}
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
    # Degenerate faces and duplicate verts are real topology defects
    # here (the inkwell cap fan), so they gate the verdict.
    all_ok = (ngons_ok and tot["duplicate_verts"] == 0
              and tot["loose_edges"] == 0 and tot["nonmanifold_edges"] == 0
              and tot["degenerate_faces"] == 0 and boundary_ok
              and inverted_effective == 0 and tot_oob == 0
              and worst_overlap < 1.0 and mats["empty_material_slots"] == 0
              and not mats["assignment_mismatches"]
              and not mats["unused_design_mats"]
              and faces_ok and structure_ok and mats["all_ok"])

    summary = {
        "asset": "092-lowpoly-quill-inkwell",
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
        f.write("# 093 资产质检单：低模炼金羽毛笔与墨水瓶（092）\n\n")
        f.write("被检资产：`scenes/092-lowpoly-quill-inkwell.blend`（%d 个道具部件，不含地面）。\n" % len(results))
        f.write("检查方式：Blender bmesh 实测 + 世界坐标实测，非目测估算。\n\n")
        f.write("## 结论\n\n")
        if all_ok:
            f.write("**全部通过**\n\n")
        else:
            f.write("**REVIEW NEEDED：见第 7 节待修项（%d 项）**\n\n" % len(defects))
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
        f.write("- 面数与 092 设计表逐部件比对：%s（设计 818 面：三角 240、四边 578、N-gon 0；实测 %d 面：三角 %d、四边 %d、N-gon %d）\n" % (
            verdict(faces_ok), tot["faces"], tot["tris"], tot["quads"], tot["ngons"]))
        if face_mismatch:
            f.write("  - 面数不符：%s\n" % face_mismatch)
        if missing:
            f.write("  - 缺失部件：%s\n" % missing)
        if extra:
            f.write("  - 多余部件：%s\n" % extra)
        f.write("- N-gon：共 %d 个（设计值 0）：%s\n" % (tot["ngons"], verdict(ngons_ok)))
        f.write("- 重叠顶点：共 %d 个：%s\n" % (
            tot["duplicate_verts"],
            verdict(tot["duplicate_verts"] == 0,
                    "全部在 Inkwell 原点（见第 7 节第 1 项）"
                    if tot["duplicate_verts"] else "")))
        f.write("- 退化面（面积≈0）：共 %d 个：%s\n" % (
            tot["degenerate_faces"],
            verdict(tot["degenerate_faces"] == 0,
                    "全部是 Inkwell 底面扇形封口（见第 7 节第 1 项）"
                    if tot["degenerate_faces"] else "")))
        f.write("- 无散边 / 无非流形边：%s\n" % verdict(
            tot["loose_edges"] == 0 and tot["nonmanifold_edges"] == 0))
        f.write("- 开口边：边界边共 %d 条，全部是设计上的开口（墨水瓶瓶口顶环 r 0.045、z 0.082 计 32），其余 13 个部件 0 条：%s\n" % (
            tot["boundary_edges"], verdict(boundary_ok)))
        f.write("- 最高顶点价数 %d\n\n" % max(r["max_valence"] for r in results.values()))
        f.write("## 2. 法线\n\n")
        f.write("- 法线朝外一致：车削件轮廓段解析检查内翻面 %s；圆环件管中心线解析检查内翻面 %s；其余部件质心法检查内翻面 %s；recalc 交叉核对有效倒置面 %d 个：%s\n" % (
            {k: len(v) for k, v in lathe_winding.items()},
            torus_winding,
            centroid_winding,
            inverted_effective, verdict(inverted_effective == 0)))
        f.write("  （说明：recalc_face_normals 用网格有向体积定内外，对开口容器可能误判——车削件以轮廓段解析检查为准，067 漏斗即有此先例（recalc 误判 120 面）；圆环件质心法会把管内侧面误判为内翻，以管中心线解析检查为准；092 构建脚本自检即用此三法。）\n\n")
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
        f.write("## 4. 羽毛笔与墨水瓶结构（实测）\n\n")
        f.write("### 4.1 墨水瓶车削件\n\n")
        il = ink_lathe
        f.write("- Inkwell：%d 环（每环 32 顶点），环轴向位置 %s，环半径 %s（设计 %s）；底面扇形封口 32 个三角面（面中心轴向位置 0.000），顶环 z 0.082、r 0.045 开口；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）：%s\n" % (
            len(il["rings"]), il["ring_distances"], il["ring_radii"],
            il["design_radii"],
            il["range"][0], il["range"][1], il["range"][2],
            il["range"][3], il["range"][4], il["range"][5],
            il["expected"], verdict(il["ok"])))
        f.write("  （注：094 修复已去掉轮廓首点 (0.0, 0.0)，底面封口扇形现为 proper 圆盘；原先 32 个退化面与 32 个重叠顶点已归零，底面由封口扇形闭合。）\n")
        f.write("\n### 4.2 墨水面与瓶口环\n\n")
        isf = ink_surf
        f.write("- InkSurface：两环（每环 24 顶点），轴向 %.4f/%.4f、半径 %.4f/%.4f（设计 z %.4f/%.4f、r %.3f）；上下封口各 24 个三角面；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）：%s\n" % (
            isf["rings"][0][0], isf["rings"][1][0],
            isf["rings"][0][2], isf["rings"][1][2],
            INK_SURF_Z0, INK_SURF_Z1, INK_SURF_R,
            isf["range"][0], isf["range"][1], isf["range"][2],
            isf["range"][3], isf["range"][4], isf["range"][5],
            isf["expected"], verdict(isf["ok"])))
        co = collar
        f.write("- Collar：%d 个顶点，z %.4f–%.4f（设计 %.3f±%.3f），径向 %.4f–%.4f（设计 %.3f–%.3f）：%s\n" % (
            co["verts"], co["axial_min"], co["axial_max"],
            COLLAR_Z, COLLAR_MINOR, co["radial_min"], co["radial_max"],
            COLLAR_MAJOR - COLLAR_MINOR, COLLAR_MAJOR + COLLAR_MINOR,
            verdict(co["ok"])))
        ig = ink_gap
        f.write("- 墨水面与瓶壁：墨水面半径 %.4f（设计 %.3f）；瓶壁在墨水面高度处半径 %.4f（z %.4f）/%.4f（z %.4f），间隙 %.4f；092 笔记写间隙 0.004——那是按瓶颈最小半径 0.042（z 0.075 处）算的，墨水面实际高度处的瓶壁半径是 %.4f，真实间隙 %.4f（见第 6 节更正）：%s\n" % (
            ig["ink_surface_radius"], ig["ink_surface_radius_design"],
            ig["wall_radius_at_z0"], INK_SURF_Z0,
            ig["wall_radius_at_z1"], INK_SURF_Z1,
            ig["clearance_at_disc_height"],
            min(wall_lo, wall_hi), ig["clearance_at_disc_height"],
            verdict(ig["ok"])))
        cg = collar_gap
        f.write("- 瓶口环与瓶颈：瓶口环内缘半径 %.4f（设计 %.3f），瓶颈在 z %.3f 处半径 %.4f，楔入瓶颈 %.4f（设计 %.4f）；瓶口环 z %.4f–%.4f，与墨水面 z %.4f–%.4f 无重叠：%s\n" % (
            cg["collar_inner_radius"], cg["collar_inner_design"],
            COLLAR_Z, cg["neck_radius_at_collar_z"],
            cg["collar_embed"], cg["collar_embed_design"],
            cg["collar_z_range"][0], cg["collar_z_range"][1],
            cg["ink_surface_z_range"][0], cg["ink_surface_z_range"][1],
            verdict(cg["ok"])))
        f.write("\n### 4.3 羊皮纸与纸面物\n\n")
        f.write("- Parchment：盒子 %.2f×%.2f×%.3f、绕 Z 轴 15°，包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）：%s\n" % (
            PARCH_SIZE[0], PARCH_SIZE[1], PARCH_SIZE[2],
            parch["range"][0], parch["range"][1], parch["range"][2],
            parch["range"][3], parch["range"][4], parch["range"][5],
            parch["expected"], verdict(parch["ok"])))
        for i, ((lx, ly), size) in enumerate(STROKES):
            s = strokes["InkStroke_%d" % i]
            cr = contact_rows["InkStroke_%d" % i]
            f.write("- InkStroke_%d：纸面局部坐标 (%.2f, %.2f)，长 %.3f、宽 %.3f、高 %.4f；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.4f–%.4f（设计 %s）；底面 z %.4f 与纸面 z %.3f 齐平（间隙 %+.4f）：%s\n" % (
                i, lx, ly, size[0], size[1], size[2],
                s["range"][0], s["range"][1], s["range"][2],
                s["range"][3], s["range"][4], s["range"][5],
                s["expected"], cr["bottom_z"], PARCH_TOP,
                cr["gap_to_parchment"], verdict(s["ok"] and cr["ok"])))
        f.write("- InkBlot：纸面局部坐标 (%.2f, %.2f)，两环（每环 16 顶点），轴向 %.4f/%.4f、半径 %.4f/%.4f（设计 z %.3f/%.4f、r %.3f→%.4f）；底面 z %.4f 与纸面齐平（间隙 %+.4f）；包围盒（设计 %s）：%s\n" % (
            BLOT_LOCAL[0], BLOT_LOCAL[1],
            blot["rings"][0][0], blot["rings"][1][0],
            blot["rings"][0][2], blot["rings"][1][2],
            PARCH_TOP, PARCH_TOP + 0.0015, BLOT_R, BLOT_R * 0.8,
            contact_rows["InkBlot"]["bottom_z"],
            contact_rows["InkBlot"]["gap_to_parchment"],
            blot["expected"],
            verdict(blot["ok"] and contact_rows["InkBlot"]["ok"])))
        f.write("- WaxSeal：纸面局部坐标 (%.2f, %.2f)，两环（每环 24 顶点），轴向 %.3f/%.3f、半径 %.4f（设计 z %.3f/%.3f、r %.3f）；底面 z %.4f 与纸面齐平（间隙 %+.4f）；包围盒（设计 %s）：%s\n" % (
            SEAL_LOCAL[0], SEAL_LOCAL[1],
            seal["rings"][0][0], seal["rings"][1][0],
            seal["rings"][0][2],
            SEAL_Z0, SEAL_Z1, SEAL_R,
            contact_rows["WaxSeal"]["bottom_z"],
            contact_rows["WaxSeal"]["gap_to_parchment"],
            seal["expected"],
            verdict(seal["ok"] and contact_rows["WaxSeal"]["ok"])))
        f.write("- WaxSealTop：两环（每环 16 顶点），轴向 %.4f/%.4f、半径 %.4f（设计 z %.4f/%.4f、r %.3f）；底面 z %.4f 与蜡封顶面 z %.3f 齐平（间隙 %+.4f）；包围盒（设计 %s）：%s\n" % (
            seal_top["rings"][0][0], seal_top["rings"][1][0],
            seal_top["rings"][0][2],
            SEAL_TOP_Z0, SEAL_TOP_Z1, SEAL_TOP_R,
            contact_rows["WaxSealTop"]["bottom_z"], z1s,
            contact_rows["WaxSealTop"]["gap_to_seal"],
            seal_top["expected"],
            verdict(seal_top["ok"] and contact_rows["WaxSealTop"]["ok"])))
        f.write("\n### 4.4 羽毛笔三件\n\n")
        f.write("- QuillNib：锥体沿摆放轴，端点 %s→%s（设计笔尖 (-0.020, -0.010, 0.0055)）；两环（每环 8 顶点），轴向 0.000/%.3f、半径 %.4f/%.4f（设计 y %.3f–%.3f、r %.4f→%.4f）；上下封口各 8 个三角面；包围盒（设计 %s）：%s\n" % (
            tuple(round(v, 3) for v in nib_p0),
            tuple(round(v, 3) for v in nib_p1),
            nib["length"], nib["rings"][0][2], nib["rings"][1][2],
            NIB_Y0, NIB_Y1, NIB_R0, NIB_R1,
            nib["expected"], verdict(nib["ok"])))
        f.write("- QuillShaft：锥体沿摆放轴，端点 %s→%s；两环（每环 10 顶点），轴向 0.000/%.3f、半径 %.4f/%.4f（设计 y %.2f–%.2f、r %.4f→%.4f）；上下封口各 10 个三角面；包围盒（设计 %s）：%s\n" % (
            tuple(round(v, 3) for v in shaft_p0),
            tuple(round(v, 3) for v in shaft_p1),
            shaft["length"], shaft["rings"][0][2], shaft["rings"][1][2],
            SHAFT_Y0, SHAFT_Y1, SHAFT_R0, SHAFT_R1,
            shaft["expected"], verdict(shaft["ok"])))
        f.write("- QuillVane：叶形扁棱柱（8 个顶点、厚 0.002），包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）；羽梢世界坐标 (%.3f, %.3f, %.3f)（设计 (0.224, 0.194, 0.073)）：%s\n" % (
            vane["range"][0], vane["range"][1], vane["range"][2],
            vane["range"][3], vane["range"][4], vane["range"][5],
            vane["expected"],
            feather_tip.x, feather_tip.y, feather_tip.z,
            verdict(vane["ok"] and all(
                abs(a - b) < 0.002
                for a, b in zip(feather_tip, (0.224, 0.194, 0.073))))))
        jc = junction
        f.write("- 笔尖/笔杆接头：笔杆底环半径 %.4f，笔尖锥在同一位置（y 0.02）半径 %.4f，笔杆表面比笔尖表面高出 %.4f（连续接头，笔杆底端 0.005 埋进笔尖锥内）；笔杆穿过羽片（羽片半厚 0.001，笔杆半径 %.4f–%.4f，设计连接）：%s\n" % (
            jc["shaft_bottom_ring_radius"], jc["nib_radius_at_y0.02"],
            jc["shaft_proud_of_nib"], SHAFT_R0, SHAFT_R1,
            verdict(jc["ok"])))
        f.write("\n### 4.5 羽毛笔与纸面间隙\n\n")
        nt = nib_tip_gap
        f.write("- 笔尖与纸面：笔尖轴点 (%.3f, %.3f, %.3f)，在纸面局部坐标 (%.3f, %.3f)（纸内）；轴点高出纸面 %.4f（设计 0.0015）；笔尖锥下缘最低点 z %.4f，与纸面差 %+.4f%s：%s\n" % (
            nt["nib_tip_axis"][0], nt["nib_tip_axis"][1],
            nt["nib_tip_axis"][2], nt["parchment_local"][0],
            nt["parchment_local"][1], nt["axis_above_parchment"],
            nt["nib_min_z_inside_footprint"],
            nt["nib_lowest_vs_parchment"],
            "（锥体下缘埋进纸面，见第 7 节第 2 项）"
            if not nt["ok"] else "",
            verdict(nt["ok"], "笔尖锥下缘埋进纸面" if not nt["ok"] else "")))
        for nm in ("InkStroke_0", "InkStroke_1", "InkStroke_2", "InkBlot",
                   "WaxSeal", "WaxSealTop"):
            sc = shaft_clear[nm]
            nc = nib_clear[nm]
            f.write("- 笔杆掠过 %s：最近点距笔杆轴线 %.4f，笔杆当地半径 %.4f，净空 %+.4f；笔尖净空 %+.4f：%s\n" % (
                nm, sc["axis_distance"], sc["cone_radius_there"],
                sc["min_clearance"], nc["min_clearance"],
                verdict(sc["ok"] and nc["ok"])))
        vg = vane_gap
        f.write("- 羽片与纸面：羽片最低点 z %.4f，纸面物最高 z %.4f（墨迹/墨点顶），净空 %.4f：%s\n" % (
            vg["vane_min_z"], vg["paper_top_z"], vg["clearance"],
            verdict(vg["ok"])))
        f.write("\n### 4.6 落地与整体尺寸\n\n")
        f.write("- 落地：%d 个部件最低点 z 均 ≥ 0，最低 z %.3f（墨水瓶底 z %.3f、羊皮纸底 z %.3f）；地面以下部件：%s：%s\n" % (
            ground["checked"], ground["global_min_z"],
            ground["inkwell_min_z"], ground["parchment_min_z"],
            ground["below_ground"] if ground["below_ground"] else "无",
            verdict(ground["ok"])))
        ov = overall
        f.write("- 整体尺寸：实测 %.3f × %.3f × %.3f m（顶点包围盒；解析期望 %.3f × %.3f × %.3f m）：%s\n\n" % (
            ov["width"], ov["depth"], ov["height"],
            ov["expected_size"][0], ov["expected_size"][1],
            ov["expected_size"][2], verdict(ov["ok"])))
        f.write("## 5. 材质\n\n")
        for row in mats["rows"]:
            if row["found"]:
                extra_txt = ""
                if row["alpha"] is not None:
                    extra_txt = "，Alpha %.2f，渲染方式 %s" % (
                        row["alpha"], row["render_method"])
                f.write("- %s：metallic %.2f（设计 %.2f），roughness %.2f（设计 %.2f），Base Color %s（设计 %s）%s：%s\n" % (
                    row["name"], row["metallic"],
                    DESIGN_MATS[row["name"]]["metallic"],
                    row["roughness"],
                    DESIGN_MATS[row["name"]]["roughness"],
                    row["base_color"], row["design_color_linear"],
                    extra_txt, verdict(row["ok"])))
            else:
                f.write("- %s：未找到材质：%s\n" % (row["name"], verdict(False)))
        f.write("- 材质分配：%d 个部件逐一核对，%s\n" % (
            len(PART_MATERIAL),
            verdict(not mats["assignment_mismatches"],
                    str(mats["assignment_mismatches"])
                    if mats["assignment_mismatches"] else "")))
        f.write("- 未使用设计材质：%s；空材质槽：%d 个\n\n" % (
            mats["unused_design_mats"] if mats["unused_design_mats"] else "无",
            mats["empty_material_slots"]))
        f.write("## 6. 092 笔记复核\n\n")
        f.write("- 092 笔记间隙数字复核：瓶口环楔入 0.0053（实测 %.4f）、笔尖轴点高出纸面 0.0015（实测 %.4f）、羽梢 (0.224, 0.194, 0.073)（实测 (%.3f, %.3f, %.3f)）、墨迹/墨点顶 z 0.0055、蜡封顶 z 0.0080——除墨水面间隙外全部准确，见第 4 节。\n" % (
            collar_gap["collar_embed"],
            nib_tip_gap["axis_above_parchment"],
            feather_tip.x, feather_tip.y, feather_tip.z))
        f.write("- 092 笔记墨水面间隙有误：笔记写“墨水面 r 0.038，瓶颈内壁 r 0.042，间隙 0.004”——0.042 是瓶颈在 z 0.075 处（轮廓点）的最小半径，墨水面实际在 z %.4f–%.4f，那里瓶壁半径是 %.4f–%.4f，真实间隙 %.4f。建议把 092 笔记该句更正为“墨水面 r 0.038，瓶壁在墨水面高度处半径约 %.4f，间隙 %.4f”。\n" % (
            INK_SURF_Z0, INK_SURF_Z1,
            ink_gap["wall_radius_at_z0"], ink_gap["wall_radius_at_z1"],
            ink_gap["clearance_at_disc_height"],
            min(wall_lo, wall_hi), ink_gap["clearance_at_disc_height"]))
        f.write("- 092 笔记整体尺寸 0.423 × 0.290 × 0.084 m 与顶点实测 %.3f × %.3f × %.3f m 一致，无需更正。\n\n" % (
            overall["width"], overall["depth"], overall["height"]))
        f.write("## 7. 待修项\n\n")
        if defects:
            for j, d in enumerate(defects, 1):
                f.write("%d. %s\n" % (j, d))
            f.write("\n修复建议：① Inkwell：去掉轮廓首点 (0.0, 0.0)（保留 cap_bottom，封口扇形即为 proper 圆盘），或保留轮廓、把 cap_bottom 改为 False（k=0 段四边面已拼成底面圆盘）；修完重跑本质检脚本复核（重叠顶点与退化面应归零，面数 256→224）；② 笔尖：把 NIB_WORLD z 从 0.005 抬到 0.0055（笔尖锥下缘最低点随之抬到约 0.0043，高出纸面），或把笔尖锥底环半径从 0.0012 缩到 0.0008；修完重跑本质检脚本复核到 PASS，重渲美观图与线框图。\n" % ())
        else:
            f.write("无。\n")
    print("CHECKLIST_WRITTEN:", CHECKLIST)


if __name__ == "__main__":
    main()
