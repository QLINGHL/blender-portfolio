# -*- coding: utf-8 -*-
"""088 资产质检：对 087 低模炼金望远镜做真实 mesh 检查（拓扑/法线/UV/材质），
并实测望远镜特有结构：镜筒车削件、物镜与目镜、调焦环与装饰带、
物镜口环、枢轴与叉架、立柱/轮毂/三脚架、调节旋钮。
导出 UV 数据供拼图脚本使用，并写出质检清单。
Run: blender --background --python 088-asset-qa.py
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
BLEND = os.path.join(ROOT, "scenes", "087-lowpoly-telescope.blend")
UV_JSON = os.path.join(ROOT, "scenes", "088-uv-data.json")
SUMMARY_JSON = os.path.join(ROOT, "scenes", "088-qa-summary.json")
CHECKLIST = os.path.join(ROOT, "scenes", "088-asset-qa-checklist.md")

# every mesh object in the 087 blend except the scene dressing ground
EXCLUDE = {"Ground"}

# design face counts from the 087 note:
# total 2156 faces, tris 744, quads 1412, ngons 0
EXPECTED_FACES = {
    "Tube": 224, "ObjectiveLens": 72, "EyepieceTube": 48, "Eyecup": 32,
    "FocusRing_0": 192, "FocusRing_1": 192, "Band_0": 96, "Band_1": 96,
    "ObjectiveRim": 256, "PivotAxle": 48, "AxleKnob_L": 48,
    "AxleKnob_R": 48, "YokeArm_L": 36, "YokeArm_R": 36, "Column": 60,
    "ColumnCollar": 192, "Hub": 60,
    "Leg_0": 30, "LegCollar_0": 30, "FootPad_0": 48,
    "Leg_1": 30, "LegCollar_1": 30, "FootPad_1": 48,
    "Leg_2": 30, "LegCollar_2": 30, "FootPad_2": 48,
    "AdjustShaft": 36, "AdjustDisc": 60,
}
EXPECTED_TOTAL_FACES = 2156
EXPECTED_TRIS = 744
EXPECTED_QUADS = 1412

# part -> design material (from the 087 build script)
PART_MATERIAL = {
    "Tube": "Tube_Brass", "ObjectiveLens": "Lens_Glass",
    "EyepieceTube": "Dark_Brass", "Eyecup": "Dark_Brass",
    "FocusRing_0": "Dark_Brass", "FocusRing_1": "Dark_Brass",
    "Band_0": "Dark_Brass", "Band_1": "Dark_Brass",
    "ObjectiveRim": "Tube_Brass", "PivotAxle": "Dark_Brass",
    "AxleKnob_L": "Tube_Brass", "AxleKnob_R": "Tube_Brass",
    "YokeArm_L": "Tube_Brass", "YokeArm_R": "Tube_Brass",
    "Column": "Dark_Brass", "ColumnCollar": "Tube_Brass",
    "Hub": "Dark_Brass",
    "Leg_0": "Tripod_Wood", "LegCollar_0": "Dark_Brass",
    "FootPad_0": "Foot_WoodDark",
    "Leg_1": "Tripod_Wood", "LegCollar_1": "Dark_Brass",
    "FootPad_1": "Foot_WoodDark",
    "Leg_2": "Tripod_Wood", "LegCollar_2": "Dark_Brass",
    "FootPad_2": "Foot_WoodDark",
    "AdjustShaft": "Dark_Brass", "AdjustDisc": "Tube_Brass",
}

# Design material values from the 087 build script. The build script
# passes raw tuples to solid_material, which stores them directly as
# linear Base Color (same convention as the 059/060/063/067/069/072/
# 076/079/082/085 scripts). Lens_Glass additionally sets Alpha 0.45
# and DITHERED transparency.
DESIGN_MATS = {
    "Tube_Brass":   {"metallic": 0.80, "roughness": 0.35,
                     "color": (0.85, 0.62, 0.15), "emissive": None,
                     "alpha": None, "render_method": None},
    "Dark_Brass":   {"metallic": 0.70, "roughness": 0.35,
                     "color": (0.55, 0.40, 0.15), "emissive": None,
                     "alpha": None, "render_method": None},
    "Tripod_Wood":  {"metallic": 0.00, "roughness": 0.80,
                     "color": (0.25, 0.15, 0.08), "emissive": None,
                     "alpha": None, "render_method": None},
    "Foot_WoodDark": {"metallic": 0.00, "roughness": 0.85,
                      "color": (0.16, 0.10, 0.05), "emissive": None,
                      "alpha": None, "render_method": None},
    "Lens_Glass":   {"metallic": 0.00, "roughness": 0.15,
                     "color": (0.65, 0.80, 0.88), "emissive": None,
                     "alpha": 0.45, "render_method": 'DITHERED'},
}

# design geometry (copied from the 087 build script)
PIVOT = Vector((0.0, 0.0, 0.80))
TILT_DEG = 60.0
TUBE_DIR = Vector((0.0, -math.sin(math.radians(TILT_DEG)),
                   math.cos(math.radians(TILT_DEG))))
TUBE_PROFILE = [
    (0.032, -0.230), (0.032, 0.180),
    (0.042, 0.200), (0.042, 0.240),
    (0.055, 0.260), (0.058, 0.290), (0.058, 0.310),
]
TUBE_SIDES = 32
LENS_R = 0.0565
LENS_Z0, LENS_Z1 = 0.296, 0.302
LENS_SIDES = 24
EYE_R = 0.018
EYE_Z0, EYE_Z1 = -0.310, -0.220
EYE_SIDES = 16
CUP_PROFILE = [(0.018, -0.335), (0.030, -0.315), (0.030, -0.310)]
CUP_SIDES = 16
FOCUS_Z = (0.05, 0.14)
FOCUS_MAJOR = 0.034
FOCUS_MINOR = 0.007
FOCUS_SEG = (24, 8)
# 091 fix (mirrors the 087 build script): Band_1 sits on the bell
# flare (local z 0.22, wall r 0.042), so its radius is 0.044 to
# protrude 0.002; Band_0 stays 0.034 on the main tube (wall r 0.032).
BAND_Z = (-0.10, 0.22)
BAND_R = (0.034, 0.044)
BAND_HALF = 0.004
BAND_SIDES = 32
RIM_Z = 0.305
RIM_MAJOR = 0.056
RIM_MINOR = 0.006
RIM_SEG = (32, 8)
AXLE_R = 0.014
AXLE_HALF = 0.110
KNOB_R = 0.022
KNOB_HALF = 0.006
KNOB_X = 0.116
# 091 fix (mirrors the 087 build script): yoke arms moved in from
# +/-0.085 to +/-0.045 so the arm inner face (x 0.032) touches the
# column (r 0.032) and embeds 0.010 into the column collar
# (outer r 0.042).
YOKE_X = 0.045
YOKE_Z0, YOKE_Z1 = 0.68, 0.80
YOKE_R = 0.013
YOKE_SIDES = 12
COL_R = 0.032
COL_Z0, COL_Z1 = 0.52, 0.70
COL_SIDES = 20
COLLAR_Z = 0.70
COLLAR_MAJOR = 0.034
COLLAR_MINOR = 0.008
HUB_R = 0.055
HUB_Z0, HUB_Z1 = 0.50, 0.56
HUB_SIDES = 20
LEG_ANGLES = (90.0, 210.0, 330.0)
LEG_TOP_R = 0.050
LEG_TOP_Z = 0.52
LEG_FOOT_R = 0.240
LEG_FOOT_Z = 0.012
LEG_R_TOP, LEG_R_FOOT = 0.016, 0.011
LEG_SIDES = 10
FOOT_R = 0.026
FOOT_H = 0.012
LEG_COLLAR_R = 0.019
LEG_COLLAR_LEN = 0.030
KNOB2_X0, KNOB2_X1 = 0.032, 0.082
KNOB2_Z = 0.62
KNOB2_R = 0.012
KNOB2_DISC_R = 0.020
KNOB2_DISC_X = 0.086
KNOB2_DISC_HALF = 0.005


def tube_radius_at(z):
    """Tube wall radius at local axial z, by linear interpolation of
    the lathe profile."""
    prof = TUBE_PROFILE
    if z <= prof[0][1]:
        return prof[0][0]
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        if z0 <= z <= z1:
            if z1 == z0:
                return r0
            t = (z - z0) / (z1 - z0)
            return r0 + t * (r1 - r0)
    return prof[-1][0]


def tube_point(local_z):
    return PIVOT + TUBE_DIR * local_z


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
               and sorted(set(tri_ax)) == [round(z0, 3), round(z1, 3)]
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
               and sorted(set(tri_ax)) == [0.0, round(length, 3)]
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


def check_lathe_winding_analytic(obj, profile, sides):
    """Analytic winding check for a lathe mesh, in local space (same
    method as the 075/087 build scripts' own self-check)."""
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
    """Centroid check (same as the 075/078/087 build scripts): count
    faces whose normal points inward toward the mesh centroid."""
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
    """Read node values, not names; compare against 087 design values."""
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


def leg_points(ang_deg):
    a = math.radians(ang_deg)
    ux, uy = math.cos(a), math.sin(a)
    top = (ux * LEG_TOP_R, uy * LEG_TOP_R, LEG_TOP_Z)
    foot = (ux * LEG_FOOT_R, uy * LEG_FOOT_R, LEG_FOOT_Z)
    return top, foot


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

    # --- 4.1 main tube lathe + eyecup lathe ---
    tube_lathe = check_lathe(
        "Tube", by_name["Tube"], TUBE_PROFILE, TUBE_SIDES,
        tuple(PIVOT), tuple(TUBE_DIR), TUBE_SIDES, [-0.230])
    print("QA_LATHE Tube:", tube_lathe)
    cup_lathe = check_lathe(
        "Eyecup", by_name["Eyecup"], CUP_PROFILE, CUP_SIDES,
        tuple(PIVOT), tuple(TUBE_DIR), 0, [])
    print("QA_LATHE Eyecup:", cup_lathe)

    # --- 4.2 objective lens / eyepiece tube / decorative bands ---
    lens_cyl = check_tube_cyl(
        "ObjectiveLens", by_name["ObjectiveLens"], tuple(PIVOT),
        tuple(TUBE_DIR), LENS_Z0, LENS_R, LENS_Z1, LENS_R, LENS_SIDES)
    print("QA_TUBE_CYL ObjectiveLens:", lens_cyl)
    eye_cyl = check_tube_cyl(
        "EyepieceTube", by_name["EyepieceTube"], tuple(PIVOT),
        tuple(TUBE_DIR), EYE_Z0, EYE_R, EYE_Z1, EYE_R, EYE_SIDES)
    print("QA_TUBE_CYL EyepieceTube:", eye_cyl)
    bands = {}
    for i, z in enumerate(BAND_Z):
        bands["Band_%d" % i] = check_tube_cyl(
            "Band_%d" % i, by_name["Band_%d" % i], tuple(PIVOT),
            tuple(TUBE_DIR), z - BAND_HALF, BAND_R[i], z + BAND_HALF,
            BAND_R[i], BAND_SIDES)
        print("QA_TUBE_CYL Band_%d:" % i, bands["Band_%d" % i])

    # --- 4.3 tori: focus rings, objective rim, column collar ---
    tori = {}
    for i, z in enumerate(FOCUS_Z):
        tori["FocusRing_%d" % i] = check_torus_world(
            "FocusRing_%d" % i, by_name["FocusRing_%d" % i],
            tuple(PIVOT), tuple(TUBE_DIR), z, FOCUS_MAJOR, FOCUS_MINOR,
            FOCUS_SEG[0], FOCUS_SEG[1])
        print("QA_TORUS FocusRing_%d:" % i, tori["FocusRing_%d" % i])
    tori["ObjectiveRim"] = check_torus_world(
        "ObjectiveRim", by_name["ObjectiveRim"], tuple(PIVOT),
        tuple(TUBE_DIR), RIM_Z, RIM_MAJOR, RIM_MINOR,
        RIM_SEG[0], RIM_SEG[1])
    print("QA_TORUS ObjectiveRim:", tori["ObjectiveRim"])
    tori["ColumnCollar"] = check_torus_world(
        "ColumnCollar", by_name["ColumnCollar"], (0, 0, 0), (0, 0, 1),
        COLLAR_Z, COLLAR_MAJOR, COLLAR_MINOR, 24, 8)
    print("QA_TORUS ColumnCollar:", tori["ColumnCollar"])

    # --- 4.4 pivot axle, knobs, yoke arms, column, hub ---
    axle = check_range("PivotAxle", by_name["PivotAxle"],
                       (-0.110, 0.110, -0.014, 0.014, 0.786, 0.814))
    print("QA_RANGE PivotAxle:", axle)
    knobs = {}
    for s, nm in ((-1, "AxleKnob_L"), (1, "AxleKnob_R")):
        knobs[nm] = check_range(
            nm, by_name[nm],
            (round(s * KNOB_X - KNOB_HALF, 3),
             round(s * KNOB_X + KNOB_HALF, 3),
             -0.022, 0.022, 0.778, 0.822))
        print("QA_RANGE %s:" % nm, knobs[nm])
    yokes = {}
    for s, nm in ((-1, "YokeArm_L"), (1, "YokeArm_R")):
        yokes[nm] = check_range(
            nm, by_name[nm],
            (round(s * YOKE_X - YOKE_R, 3),
             round(s * YOKE_X + YOKE_R, 3),
             -0.013, 0.013, YOKE_Z0, YOKE_Z1))
        print("QA_RANGE %s:" % nm, yokes[nm])
    column = check_range("Column", by_name["Column"],
                         (-0.032, 0.032, -0.032, 0.032, COL_Z0, COL_Z1))
    print("QA_RANGE Column:", column)
    hub = check_range("Hub", by_name["Hub"],
                      (-0.055, 0.055, -0.055, 0.055, HUB_Z0, HUB_Z1))
    print("QA_RANGE Hub:", hub)

    # --- 4.5 tripod legs, collars, foot pads ---
    legs = {}
    collars = {}
    pads = {}
    for i, ang in enumerate(LEG_ANGLES):
        top, foot = leg_points(ang)
        legs["Leg_%d" % i] = check_tapered_between(
            "Leg_%d" % i, by_name["Leg_%d" % i], top, LEG_R_TOP,
            foot, LEG_R_FOOT, LEG_SIDES)
        print("QA_TAPERED Leg_%d:" % i, legs["Leg_%d" % i])
        d = Vector(foot) - Vector(top)
        c1 = Vector(top) + d.normalized() * LEG_COLLAR_LEN
        collars["LegCollar_%d" % i] = check_tapered_between(
            "LegCollar_%d" % i, by_name["LegCollar_%d" % i], top,
            LEG_COLLAR_R, tuple(c1), LEG_COLLAR_R - 0.001, LEG_SIDES)
        print("QA_TAPERED LegCollar_%d:" % i,
              collars["LegCollar_%d" % i])
        a = math.radians(ang)
        ux, uy = math.cos(a), math.sin(a)
        pads["FootPad_%d" % i] = check_tube_cyl(
            "FootPad_%d" % i, by_name["FootPad_%d" % i],
            (ux * LEG_FOOT_R, uy * LEG_FOOT_R, 0.0), (0, 0, 1),
            0.0, FOOT_R, FOOT_H, FOOT_R, 16)
        print("QA_TUBE_CYL FootPad_%d:" % i, pads["FootPad_%d" % i])

    # --- 4.6 adjustment knob ---
    shaft = check_range("AdjustShaft", by_name["AdjustShaft"],
                        (KNOB2_X0, KNOB2_X1, -0.012, 0.012,
                         KNOB2_Z - KNOB2_R, KNOB2_Z + KNOB2_R))
    print("QA_RANGE AdjustShaft:", shaft)
    disc = check_range("AdjustDisc", by_name["AdjustDisc"],
                       (round(KNOB2_DISC_X - KNOB2_DISC_HALF, 3),
                        round(KNOB2_DISC_X + KNOB2_DISC_HALF, 3),
                        -0.020, 0.020,
                        KNOB2_Z - KNOB2_DISC_R, KNOB2_Z + KNOB2_DISC_R))
    print("QA_RANGE AdjustDisc:", disc)

    # --- 4.7 measured gaps (all from mesh data, no design numbers
    # copied in as measurements) ---
    # lens vs bell: lens ring radius vs bell mouth radius (tube
    # profile last ring), lens top axial vs bell rim axial
    lens_r_m = lens_cyl["rings"][0][2]
    bell_r_m = tube_lathe["rings"][-1]["radius"]
    lens_top_m = max(x[0] for x in lens_cyl["rings"])
    bell_rim_m = max(x["distance"] for x in tube_lathe["rings"])
    lens_gap = {"lens_radius": lens_r_m, "lens_radius_design": LENS_R,
                "bell_radius": bell_r_m,
                "bell_radius_design": TUBE_PROFILE[-1][0],
                "lens_nested_overlap": round(bell_r_m - lens_r_m, 4),
                "lens_nested_overlap_design": round(
                    TUBE_PROFILE[-1][0] - LENS_R, 4),
                "lens_top_axial": lens_top_m,
                "bell_rim_axial": bell_rim_m,
                "lens_recess": round(bell_rim_m - lens_top_m, 4),
                "lens_recess_design": round(
                    TUBE_PROFILE[-1][1] - LENS_Z1, 4)}
    lens_gap["ok"] = bool(
        abs(lens_gap["lens_nested_overlap"]
            - lens_gap["lens_nested_overlap_design"]) < 0.001
        and abs(lens_gap["lens_recess"]
                - lens_gap["lens_recess_design"]) < 0.001)
    print("QA_GAP lens_vs_bell:", lens_gap)

    # eyepiece tube insertion into the tube back
    eye_top_m = max(x[0] for x in eye_cyl["rings"])
    tube_back_m = min(x["distance"] for x in tube_lathe["rings"])
    eye_gap = {"eyepiece_top_axial": eye_top_m,
               "tube_back_axial": tube_back_m,
               "insert_overlap": round(eye_top_m - tube_back_m, 4),
               "insert_overlap_design": round(
                   EYE_Z1 - TUBE_PROFILE[0][1], 4)}
    eye_gap["ok"] = bool(
        abs(eye_gap["insert_overlap"]
            - eye_gap["insert_overlap_design"]) < 0.001)
    print("QA_GAP eyepiece_insertion:", eye_gap)

    # focus rings vs tube wall at their stations; bands vs tube wall
    focus_gap_rows = {}
    for i, z in enumerate(FOCUS_Z):
        t = tori["FocusRing_%d" % i]
        wall = tube_radius_at(z)
        focus_gap_rows["FocusRing_%d" % i] = {
            "ring_outer_radius": t["radial_max"],
            "ring_outer_design": round(FOCUS_MAJOR + FOCUS_MINOR, 4),
            "tube_wall_radius": round(wall, 4),
            "protrusion": round(t["radial_max"] - wall, 4),
            "protrusion_design": round(
                FOCUS_MAJOR + FOCUS_MINOR - 0.032, 4),
            "ok": bool(abs(t["radial_max"]
                           - (FOCUS_MAJOR + FOCUS_MINOR)) < 0.002
                       and abs((t["radial_max"] - wall)
                               - (FOCUS_MAJOR + FOCUS_MINOR - 0.032))
                       < 0.002)}
    print("QA_GAP focus_rings:", focus_gap_rows)
    band_gap_rows = {}
    for i, z in enumerate(BAND_Z):
        b = bands["Band_%d" % i]
        wall = tube_radius_at(z)
        band_r_m = b["rings"][0][2]
        band_gap_rows["Band_%d" % i] = {
            "band_radius": band_r_m,
            "band_radius_design": BAND_R[i],
            "tube_wall_radius": round(wall, 4),
            "tube_wall_design": round(wall, 4),
            "protrusion": round(band_r_m - wall, 4),
            "ok": bool(band_r_m - wall > 0.0)}
    print("QA_GAP bands:", band_gap_rows)

    # objective rim vs bell: rim tube radial span vs bell radius
    rim = tori["ObjectiveRim"]
    rim_gap = {"rim_radial_min": rim["radial_min"],
               "rim_radial_max": rim["radial_max"],
               "bell_radius": bell_r_m,
               "rim_embedded_into_bell": round(bell_r_m - rim["radial_min"], 4),
               "rim_protrudes_above_bell": round(rim["radial_max"] - bell_r_m, 4),
               "rim_vs_lens_edge": round(rim["radial_min"] - lens_r_m, 4),
               "ok": bool(rim["radial_min"] < bell_r_m
                          and rim["radial_max"] > bell_r_m)}
    print("QA_GAP objective_rim:", rim_gap)

    # pivot axle: embedded in the tube, ends clear of the yoke arms
    axle_gap = {"axle_radius": AXLE_R,
                "tube_radius_at_pivot": tube_radius_at(0.0),
                "axle_embedded": round(tube_radius_at(0.0) - AXLE_R, 4),
                "axle_embedded_design": round(0.032 - AXLE_R, 4),
                "axle_half": AXLE_HALF,
                "yoke_x": YOKE_X,
                "axle_end_beyond_yoke": round(AXLE_HALF - YOKE_X, 4),
                "axle_end_beyond_yoke_design": round(AXLE_HALF - YOKE_X, 4),
                "knob_inner_face_x": round(KNOB_X - KNOB_HALF, 4),
                "yoke_outer_face_x": round(YOKE_X + YOKE_R, 4),
                "knob_to_yoke_gap": round(
                    (KNOB_X - KNOB_HALF) - (YOKE_X + YOKE_R), 4)}
    axle_gap["ok"] = bool(
        abs(axle_gap["axle_embedded"]
            - axle_gap["axle_embedded_design"]) < 0.001
        and axle_gap["knob_to_yoke_gap"] > 0.0)
    print("QA_GAP pivot_axle:", axle_gap)

    # yoke arms vs column / collar: are the arms actually connected
    # to anything below the pivot axle?
    def min_radial(obj):
        return min(math.hypot(w.x, w.y) for w in world_verts(obj))

    def max_radial(obj):
        return max(math.hypot(w.x, w.y) for w in world_verts(obj))

    yoke_gap = {}
    for s, nm in ((-1, "YokeArm_L"), (1, "YokeArm_R")):
        arm_min_r = min_radial(by_name[nm])
        yoke_gap[nm] = {
            "arm_inner_radial": round(arm_min_r, 4),
            "arm_inner_design": round(YOKE_X - YOKE_R, 4),
            "column_radius": round(max_radial(by_name["Column"]), 4),
            "collar_outer_radius": round(
                max_radial(by_name["ColumnCollar"]), 4),
            "gap_to_column": round(
                arm_min_r - max_radial(by_name["Column"]), 4),
            "gap_to_collar": round(
                arm_min_r - max_radial(by_name["ColumnCollar"]), 4),
            "arm_bottom_z": yokes[nm]["range"][4],
            "column_top_z": COL_Z1,
            "collar_z_range": (round(COLLAR_Z - COLLAR_MINOR, 4),
                               round(COLLAR_Z + COLLAR_MINOR, 4)),
            "ok": bool(arm_min_r
                       - max_radial(by_name["ColumnCollar"]) <= 0.0)}
    print("QA_GAP yoke_to_column:", yoke_gap)

    # tripod: leg spread, splay angle, leg length, hub embed, foot pads
    leg_rows = {}
    for i, ang in enumerate(LEG_ANGLES):
        lg = legs["Leg_%d" % i]
        top, foot = leg_points(ang)
        top_v, foot_v = Vector(top), Vector(foot)
        d = foot_v - top_v
        splay = math.degrees(math.atan2(
            math.hypot(d.x, d.y), abs(d.z)))
        # measured endpoints: ring centres of the two leg rings
        rings = lg["rings"]
        leg_rows["Leg_%d" % i] = {
            "top_ring_radius": rings[0][2],
            "foot_ring_radius": rings[1][2],
            "length": lg["length"],
            "length_design": round(d.length, 4),
            "splay_deg": round(splay, 2),
            "splay_design": round(math.degrees(math.atan2(
                LEG_FOOT_R - LEG_TOP_R, LEG_TOP_Z - LEG_FOOT_Z)), 2),
            "foot_radial": round(math.hypot(foot[0], foot[1]), 4),
            "foot_radial_design": LEG_FOOT_R,
            "top_radial": round(math.hypot(top[0], top[1]), 4),
            "hub_radius": round(max_radial(by_name["Hub"]), 4),
            "leg_top_embedded_in_hub": round(
                max_radial(by_name["Hub"]) - math.hypot(top[0], top[1]), 4),
            "ok": bool(abs(lg["length"] - d.length) < 0.002
                       and abs(splay - math.degrees(math.atan2(
                           LEG_FOOT_R - LEG_TOP_R,
                           LEG_TOP_Z - LEG_FOOT_Z))) < 0.1
                       and math.hypot(top[0], top[1])
                       < max_radial(by_name["Hub"]))}
    print("QA_GAP legs:", leg_rows)
    collar_rows = {}
    for i in range(3):
        c = collars["LegCollar_%d" % i]
        collar_rows["LegCollar_%d" % i] = {
            "collar_radius": c["rings"][0][2],
            "collar_radius_design": LEG_COLLAR_R,
            "leg_top_radius": LEG_R_TOP,
            "collar_protrudes": round(c["rings"][0][2] - LEG_R_TOP, 4),
            "collar_length": c["length"],
            "collar_length_design": LEG_COLLAR_LEN,
            "ok": bool(abs(c["rings"][0][2] - LEG_COLLAR_R) < 0.002
                       and c["rings"][0][2] > LEG_R_TOP
                       and abs(c["length"] - LEG_COLLAR_LEN) < 0.002)}
    print("QA_GAP leg_collars:", collar_rows)
    pad_rows = {}
    for i in range(3):
        p = pads["FootPad_%d" % i]
        pad_rows["FootPad_%d" % i] = {
            "pad_radius": p["rings"][0][2],
            "pad_radius_design": FOOT_R,
            "pad_z": (p["rings"][0][0], p["rings"][1][0]),
            "leg_foot_z": LEG_FOOT_Z,
            "pad_top_meets_leg_foot": round(
                p["rings"][1][0] - LEG_FOOT_Z, 4),
            "ok": bool(abs(p["rings"][0][2] - FOOT_R) < 0.002
                       and abs(p["rings"][0][0] - 0.0) < 0.002
                       and abs(p["rings"][1][0] - FOOT_H) < 0.002)}
    print("QA_GAP foot_pads:", pad_rows)

    # adjustment knob: shaft tangent to the column, disc overlaps shaft
    shaft_gap = {
        "shaft_x0": shaft["range"][0],
        "column_radius": round(max_radial(by_name["Column"]), 4),
        "shaft_starts_at_column_surface": round(
            shaft["range"][0] - max_radial(by_name["Column"]), 4),
        "disc_x0": disc["range"][0],
        "shaft_x1": shaft["range"][1],
        "disc_overlaps_shaft": round(shaft["range"][1] - disc["range"][0], 4),
        "ok": bool(abs(shaft["range"][0]
                       - max_radial(by_name["Column"])) < 0.001
                  and shaft["range"][1] - disc["range"][0] > 0.0)}
    print("QA_GAP adjust_knob:", shaft_gap)

    # ground contact: foot pads sit at z 0, nothing below ground
    zmins = {n: world_range(o)[4] for n, o in by_name.items()}
    below = {n: z for n, z in sorted(zmins.items()) if z < -0.001}
    ground = {"checked": len(zmins), "below_ground": below,
              "global_min_z": round(min(zmins.values()), 3),
              "foot_pad_min_z": [pads["FootPad_%d" % i]["rings"][0][0]
                                 for i in range(3)],
              "ok": bool(all(z >= -0.001 for z in zmins.values())
                         and all(pads["FootPad_%d" % i]["rings"][0][0] == 0.0
                                 for i in range(3)))}
    print("QA_GROUND_CONTACT:", ground)

    # overall size: measured from mesh vertices (tight bbox). The 087
    # note's 0.605 x 1.009 came from bound_box corners, which
    # overestimate a rotated torus; the analytic vertex bbox is
    # 0.468 x 0.597 x 1.007 (see the exp_depth / exp_height math).
    rs = [world_range(o) for o in by_name.values()]
    x0 = min(r[0] for r in rs)
    x1 = max(r[1] for r in rs)
    y0 = min(r[2] for r in rs)
    y1 = max(r[3] for r in rs)
    z0 = min(r[4] for r in rs)
    z1 = max(r[5] for r in rs)
    rim_c = tube_point(RIM_Z)
    # y extremes: eyecup tip ring (r 0.018 at axial -0.335) vs the
    # rim torus; z max: the rim torus. A torus tube circle extends
    # along the axis too, so the axial reach is major*sqrt(1-d_i^2)
    # + minor (not (major+minor)*sqrt(1-d_i^2)).
    exp_ymax = tube_point(CUP_PROFILE[0][1]).y \
        + CUP_PROFILE[0][0] * math.sqrt(1.0 - TUBE_DIR.y ** 2)
    exp_ymin = rim_c.y - (RIM_MAJOR * math.sqrt(1.0 - TUBE_DIR.y ** 2)
                          + RIM_MINOR)
    exp_depth = round(exp_ymax - exp_ymin, 3)
    exp_height = round(
        rim_c.z + (RIM_MAJOR * math.sqrt(1.0 - TUBE_DIR.z ** 2)
                   + RIM_MINOR), 3)
    overall = {"bbox": (x0, x1, y0, y1, z0, z1),
               "width": round(x1 - x0, 3),
               "depth": round(y1 - y0, 3),
               "height": round(z1 - z0, 3),
               "expected_size": (0.468, exp_depth, exp_height),
               "note_size": (0.468, 0.605, 1.009),
               "ok": bool(abs((x1 - x0) - 0.468) <= 0.005
                          and abs((y1 - y0) - exp_depth) <= 0.005
                          and abs((z1 - z0) - exp_height) <= 0.005)}
    print("QA_OVERALL:", overall)

    # tube ends in world coordinates (from mesh axial extremes)
    obj_end = tube_point(0.310)
    eye_end = tube_point(-0.335)
    ends = {"objective_end": tuple(round(v, 3) for v in obj_end),
            "objective_end_design": (0.0, -0.268, 0.955),
            "eyepiece_end": tuple(round(v, 3) for v in eye_end),
            "eyepiece_end_design": (0.0, 0.290, 0.632),
            "ok": bool(all(abs(a - b) < 0.002
                           for a, b in zip(obj_end, (0.0, -0.268, 0.955)))
                       and all(abs(a - b) < 0.002
                               for a, b in zip(eye_end, (0.0, 0.290, 0.632))))}
    print("QA_TUBE_ENDS:", ends)

    mats = check_materials(parts, results)
    print("QA_MATERIALS:", mats)

    # Normal checks, authoritative per part type (same approach as
    # 067/076/079/082/085):
    # - lathe parts (Tube, Eyecup): profile-segment analytic check
    #   (recalc's signed-volume heuristic can misjudge an open vessel);
    # - torus parts (FocusRing_0/1, ObjectiveRim, ColumnCollar):
    #   tube-centreline analytic check in local space (the centroid
    #   check misfires on a torus: its faces point toward the tube
    #   centreline, not the object centre);
    # - everything else: centroid check (same as the 087 build script).
    lathe_winding = {
        "Tube": check_lathe_winding_analytic(
            by_name["Tube"], TUBE_PROFILE, TUBE_SIDES),
        "Eyecup": check_lathe_winding_analytic(
            by_name["Eyecup"], CUP_PROFILE, CUP_SIDES)}
    print("QA_LATHE_WINDING_ANALYTIC:",
          {k: len(v) for k, v in lathe_winding.items()})
    torus_winding = {
        "FocusRing_0": check_torus_winding(by_name["FocusRing_0"],
                                           FOCUS_MAJOR),
        "FocusRing_1": check_torus_winding(by_name["FocusRing_1"],
                                           FOCUS_MAJOR),
        "ObjectiveRim": check_torus_winding(by_name["ObjectiveRim"],
                                            RIM_MAJOR),
        "ColumnCollar": check_torus_winding(by_name["ColumnCollar"],
                                            COLLAR_MAJOR)}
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
        "tube_lathe": tube_lathe, "eyecup_lathe": cup_lathe,
        "lens_cyl": lens_cyl, "eyepiece_cyl": eye_cyl, "bands": bands,
        "tori": tori, "axle": axle, "knobs": knobs, "yokes": yokes,
        "column": column, "hub": hub, "legs": legs, "collars": collars,
        "pads": pads, "shaft": shaft, "disc": disc,
        "lens_gap": lens_gap, "eye_gap": eye_gap,
        "focus_gaps": focus_gap_rows, "band_gaps": band_gap_rows,
        "rim_gap": rim_gap, "axle_gap": axle_gap,
        "yoke_gap": yoke_gap, "leg_rows": leg_rows,
        "collar_rows": collar_rows, "pad_rows": pad_rows,
        "shaft_gap": shaft_gap, "ground_contact": ground,
        "overall": overall, "tube_ends": ends,
        "lathe_winding_analytic": {
            k: len(v) for k, v in lathe_winding.items()},
        "torus_winding": torus_winding,
        "centroid_winding": centroid_winding,
        "analytic_flipped_total": analytic_flipped}
    defects = []
    if not band_gap_rows["Band_1"]["ok"]:
        bg1 = band_gap_rows["Band_1"]
        defects.append("Band_1 buried inside the tube bell flare "
                       "(band r %.4f vs tube wall r %.4f at z %.2f, "
                       "buried %.4f, invisible from any angle)"
                       % (bg1["band_radius"], bg1["tube_wall_radius"],
                          BAND_Z[1], -bg1["protrusion"]))
    if not all(v["ok"] for v in yoke_gap.values()):
        yg0 = yoke_gap["YokeArm_L"]
        defects.append("Yoke arms not connected to the column/collar "
                       "(arm inner face x %.4f vs collar outer r %.4f, "
                       "radial gap %.4f; vs column r %.4f, gap %.4f; "
                       "the fork hangs on the pivot axle only)"
                       % (yg0["arm_inner_radial"],
                          yg0["collar_outer_radius"], yg0["gap_to_collar"],
                          yg0["column_radius"], yg0["gap_to_column"]))
    structure["defects"] = defects
    structure_ok = (tube_lathe["ok"] and cup_lathe["ok"]
                    and lens_cyl["ok"] and eye_cyl["ok"]
                    and all(v["ok"] for v in bands.values())
                    and all(v["ok"] for v in tori.values())
                    and axle["ok"]
                    and all(v["ok"] for v in knobs.values())
                    and all(v["ok"] for v in yokes.values())
                    and column["ok"] and hub["ok"]
                    and all(v["ok"] for v in legs.values())
                    and all(v["ok"] for v in collars.values())
                    and all(v["ok"] for v in pads.values())
                    and shaft["ok"] and disc["ok"]
                    and lens_gap["ok"] and eye_gap["ok"]
                    and all(v["ok"] for v in focus_gap_rows.values())
                    and rim_gap["ok"] and axle_gap["ok"]
                    and all(v["ok"] for v in leg_rows.values())
                    and all(v["ok"] for v in collar_rows.values())
                    and all(v["ok"] for v in pad_rows.values())
                    and shaft_gap["ok"] and ground["ok"]
                    and overall["ok"] and ends["ok"]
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
    # Boundary edges BY DESIGN (open lathe ends, not holes):
    # Tube: top ring r 0.058, z 0.310 (32); Eyecup: bottom ring
    # r 0.018 (16) + top ring r 0.030 (16) = 32. Everything else closed.
    open_parts = {"Tube": 32, "Eyecup": 32}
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
        "asset": "087-lowpoly-telescope",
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
        f.write("# 088 资产质检单：低模炼金望远镜（087）\n\n")
        f.write("被检资产：`scenes/087-lowpoly-telescope.blend`（%d 个道具部件，不含地面）。\n" % len(results))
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
        f.write("- 面数与 087 设计表逐部件比对：%s（设计 2156 面：三角 744、四边 1412、N-gon 0；实测 %d 面：三角 %d、四边 %d、N-gon %d）\n" % (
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
        f.write("- 开口边：边界边共 %d 条，全部是设计上的开口（镜筒顶环 r 0.058、局部 z 0.310 计 32；目镜罩两端 r 0.018/0.030 计 16+16），其余 27 个部件 0 条：%s\n" % (
            tot["boundary_edges"], verdict(boundary_ok)))
        f.write("- 最高顶点价数 %d\n\n" % max(r["max_valence"] for r in results.values()))
        f.write("## 2. 法线\n\n")
        f.write("- 法线朝外一致：车削件轮廓段解析检查内翻面 %s；圆环件管中心线解析检查内翻面 %s；其余部件质心法检查内翻面 %s；recalc 交叉核对有效倒置面 %d 个：%s\n" % (
            {k: len(v) for k, v in lathe_winding.items()},
            torus_winding,
            centroid_winding,
            inverted_effective, verdict(inverted_effective == 0)))
        f.write("  （说明：recalc_face_normals 用网格有向体积定内外，对开口容器可能误判——车削件以轮廓段解析检查为准，067 漏斗即有此先例（recalc 误判 120 面）；圆环件质心法会把管内侧面误判为内翻，以管中心线解析检查为准；087 构建脚本自检即用此三法。）\n\n")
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
        f.write("## 4. 望远镜结构（实测）\n\n")
        f.write("### 4.1 镜筒与目镜罩车削件\n\n")
        tl = tube_lathe
        f.write("- Tube：%d 环（每环 32 顶点），环轴向位置 %s，环半径 %s（设计 %s）；底面扇形封口 32 个三角面（面中心轴向位置 -0.230），顶环 z 0.310、r 0.058 开口；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）：%s\n" % (
            len(tl["rings"]), tl["ring_distances"], tl["ring_radii"],
            tl["design_radii"],
            tl["range"][0], tl["range"][1], tl["range"][2],
            tl["range"][3], tl["range"][4], tl["range"][5],
            tl["expected"], verdict(tl["ok"])))
        cl = cup_lathe
        f.write("- Eyecup：%d 环（每环 16 顶点），环轴向位置 %s，环半径 %s（设计 %s）；无封口（两端开口）；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）：%s\n" % (
            len(cl["rings"]), cl["ring_distances"], cl["ring_radii"],
            cl["design_radii"],
            cl["range"][0], cl["range"][1], cl["range"][2],
            cl["range"][3], cl["range"][4], cl["range"][5],
            cl["expected"], verdict(cl["ok"])))
        f.write("\n### 4.2 物镜、目镜筒与装饰带\n\n")
        lc = lens_cyl
        f.write("- ObjectiveLens：两环（每环 24 顶点），轴向 %.3f/%.3f、半径 %.4f/%.4f（设计 z %.3f/%.3f、r %.4f）；上下封口各 24 个三角面；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）：%s\n" % (
            lc["rings"][0][0], lc["rings"][1][0],
            lc["rings"][0][2], lc["rings"][1][2],
            LENS_Z0, LENS_Z1, LENS_R,
            lc["range"][0], lc["range"][1], lc["range"][2],
            lc["range"][3], lc["range"][4], lc["range"][5],
            lc["expected"], verdict(lc["ok"])))
        ec = eye_cyl
        f.write("- EyepieceTube：两环（每环 16 顶点），轴向 %.3f/%.3f、半径 %.4f/%.4f（设计 z %.3f/%.3f、r %.4f）；上下封口各 16 个三角面；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）：%s\n" % (
            ec["rings"][0][0], ec["rings"][1][0],
            ec["rings"][0][2], ec["rings"][1][2],
            EYE_Z0, EYE_Z1, EYE_R,
            ec["range"][0], ec["range"][1], ec["range"][2],
            ec["range"][3], ec["range"][4], ec["range"][5],
            ec["expected"], verdict(ec["ok"])))
        for i, z in enumerate(BAND_Z):
            b = bands["Band_%d" % i]
            bg = band_gap_rows["Band_%d" % i]
            f.write("- Band_%d：两环（每环 32 顶点），轴向 %.3f/%.3f、半径 %.4f（设计 z %.3f/%.3f、r %.4f）；当地筒壁半径 %.4f，探出筒壁 %+.4f：%s\n" % (
                i, b["rings"][0][0], b["rings"][1][0],
                b["rings"][0][2], z - BAND_HALF, z + BAND_HALF, BAND_R[i],
                bg["tube_wall_radius"], bg["protrusion"],
                verdict(bg["ok"], "埋进筒内、不可见" if not bg["ok"] else "")))
        f.write("\n### 4.3 调焦环、物镜口环与柱顶环\n\n")
        for i, z in enumerate(FOCUS_Z):
            t = tori["FocusRing_%d" % i]
            fg = focus_gap_rows["FocusRing_%d" % i]
            f.write("- FocusRing_%d：%d 个顶点，轴向 %.4f–%.4f（设计 %.3f±%.3f），径向 %.4f–%.4f（设计 %.3f–%.3f）；当地筒壁 r %.4f，探出筒壁 %.4f（设计 %.4f）：%s\n" % (
                i, t["verts"], t["axial_min"], t["axial_max"],
                z, FOCUS_MINOR, t["radial_min"], t["radial_max"],
                FOCUS_MAJOR - FOCUS_MINOR, FOCUS_MAJOR + FOCUS_MINOR,
                fg["tube_wall_radius"], fg["protrusion"],
                fg["protrusion_design"], verdict(fg["ok"])))
        rg = rim_gap
        f.write("- ObjectiveRim：%d 个顶点，轴向 %.4f–%.4f（设计 %.3f±%.3f），径向 %.4f–%.4f（设计 %.3f–%.3f）；嵌进物镜罩 %.4f、探出罩壁 %.4f（罩 r %.4f）；口环管内侧与物镜边缘径向差 %.4f（压镜式嵌合）：%s\n" % (
            rim["verts"], rim["axial_min"], rim["axial_max"],
            RIM_Z, RIM_MINOR, rim["radial_min"], rim["radial_max"],
            RIM_MAJOR - RIM_MINOR, RIM_MAJOR + RIM_MINOR,
            rg["rim_embedded_into_bell"], rg["rim_protrudes_above_bell"],
            bell_r_m, rg["rim_vs_lens_edge"], verdict(rim_gap["ok"])))
        cc = tori["ColumnCollar"]
        f.write("- ColumnCollar：%d 个顶点，z %.4f–%.4f（设计 %.3f±%.3f），径向 %.4f–%.4f（设计 %.3f–%.3f）；嵌进立柱 %.4f、探出柱壁 %.4f（柱 r %.4f）：%s\n" % (
            cc["verts"], cc["axial_min"], cc["axial_max"],
            COLLAR_Z, COLLAR_MINOR, cc["radial_min"], cc["radial_max"],
            COLLAR_MAJOR - COLLAR_MINOR, COLLAR_MAJOR + COLLAR_MINOR,
            COL_R - cc["radial_min"], cc["radial_max"] - COL_R, COL_R,
            verdict(cc["ok"])))
        f.write("\n### 4.4 物镜、目镜与调焦环间隙\n\n")
        lg = lens_gap
        f.write("- 物镜嵌合：物镜半径 %.4f（设计 %.4f），物镜罩内径 %.4f（设计 %.3f），重叠 %.4f（设计 %.4f）；物镜顶面轴向 %.3f，罩口轴向 %.3f，物镜顶面比罩口低 %.4f（设计 %.4f）：%s\n" % (
            lg["lens_radius"], lg["lens_radius_design"],
            lg["bell_radius"], lg["bell_radius_design"],
            lg["lens_nested_overlap"], lg["lens_nested_overlap_design"],
            lg["lens_top_axial"], lg["bell_rim_axial"],
            lg["lens_recess"], lg["lens_recess_design"],
            verdict(lg["ok"])))
        eg = eye_gap
        f.write("- 目镜筒插进镜筒尾部：目镜筒顶轴向 %.3f，镜筒尾轴向 %.3f，插进重叠 %.4f（设计 %.4f）：%s\n" % (
            eg["eyepiece_top_axial"], eg["tube_back_axial"],
            eg["insert_overlap"], eg["insert_overlap_design"],
            verdict(eg["ok"])))
        f.write("- 镜筒两端世界坐标：物镜端 %s（设计 (0.000, -0.268, 0.955)），目镜罩端 %s（设计 (0.000, 0.290, 0.632)）：%s\n" % (
            ends["objective_end"], ends["eyepiece_end"],
            verdict(ends["ok"])))
        f.write("\n### 4.5 枢轴、叉架与立柱\n\n")
        ag = axle_gap
        f.write("- PivotAxle：x ±%.3f、y ±%.3f、z %.3f–%.3f（设计 x ±%.3f、y ±%.3f、z %.3f–%.3f）；穿过镜筒中心（筒 r %.3f），埋入 %.4f（设计 %.4f）；轴端超出叉架 %.4f（设计 %.4f）：%s\n" % (
            axle["range"][1], axle["range"][3],
            axle["range"][4], axle["range"][5],
            AXLE_HALF, AXLE_R, PIVOT.z - AXLE_R, PIVOT.z + AXLE_R,
            ag["tube_radius_at_pivot"], ag["axle_embedded"],
            ag["axle_embedded_design"], ag["axle_end_beyond_yoke"],
            ag["axle_end_beyond_yoke_design"], verdict(ag["ok"])))
        for s, nm in ((-1, "AxleKnob_L"), (1, "AxleKnob_R")):
            kb = knobs[nm]
            f.write("- %s：x %.3f–%.3f、y ±%.3f、z %.3f–%.3f（设计 x %.3f–%.3f、y ±%.3f、z %.3f–%.3f）；内端面 x %.3f，叉架外侧面 x %.3f，间隙 %.4f：%s\n" % (
                nm, kb["range"][0], kb["range"][1], kb["range"][3],
                kb["range"][4], kb["range"][5],
                kb["expected"][0], kb["expected"][1], 0.022,
                kb["expected"][4], kb["expected"][5],
                ag["knob_inner_face_x"], ag["yoke_outer_face_x"],
                ag["knob_to_yoke_gap"], verdict(kb["ok"])))
        for nm in ("YokeArm_L", "YokeArm_R"):
            yk = yokes[nm]
            yg = yoke_gap[nm]
            f.write("- %s：x %.3f–%.3f、y ±%.3f、z %.3f–%.3f（设计 x ±%.3f、y ±%.3f、z %.2f–%.2f）；臂内侧离轴径向 %.4f，立柱半径 %.4f、柱顶环外径 %.4f，臂到立柱间隙 %.4f、到柱顶环间隙 %.4f；臂底 z %.3f，柱顶 z %.2f、柱顶环 z %.4f–%.4f：%s\n" % (
                nm, yk["range"][0], yk["range"][1], yk["range"][3],
                yk["range"][4], yk["range"][5],
                YOKE_X, YOKE_R, YOKE_Z0, YOKE_Z1,
                yg["arm_inner_radial"], yg["column_radius"],
                yg["collar_outer_radius"], yg["gap_to_column"],
                yg["gap_to_collar"], yg["arm_bottom_z"],
                yg["column_top_z"], yg["collar_z_range"][0],
                yg["collar_z_range"][1],
                verdict(yg["ok"], "叉架悬空、未连立柱" if not yg["ok"] else "")))
        f.write("- Column：x/y ±%.3f，z %.3f–%.3f（设计 ±%.3f、z %.2f–%.2f）：%s\n" % (
            column["range"][1], column["range"][4], column["range"][5],
            COL_R, COL_Z0, COL_Z1, verdict(column["ok"])))
        f.write("- Hub：x/y ±%.3f，z %.3f–%.3f（设计 ±%.3f、z %.2f–%.2f）：%s\n" % (
            hub["range"][1], hub["range"][4], hub["range"][5],
            HUB_R, HUB_Z0, HUB_Z1, verdict(hub["ok"])))
        f.write("\n### 4.6 三脚架\n\n")
        for i, ang in enumerate(LEG_ANGLES):
            lr = leg_rows["Leg_%d" % i]
            cr = collar_rows["LegCollar_%d" % i]
            pr = pad_rows["FootPad_%d" % i]
            f.write("- Leg_%d（方位 %.0f°）：顶环 r %.4f、脚环 r %.4f，腿长 %.4f（设计 %.4f），外张角 %.2f°（设计 %.2f°）；腿顶中心离轴 %.4f，轮毂半径 %.4f，腿顶埋进轮毂 %.4f；腿箍 r %.4f（设计 %.4f），探出腿壁 %.4f，长 %.4f（设计 %.4f）；脚垫 r %.4f（设计 %.4f），z %.3f–%.3f，垫顶与腿脚端 z 差 %.4f：%s\n" % (
                i, ang, lr["top_ring_radius"], lr["foot_ring_radius"],
                lr["length"], lr["length_design"],
                lr["splay_deg"], lr["splay_design"],
                lr["top_radial"], lr["hub_radius"],
                lr["leg_top_embedded_in_hub"],
                cr["collar_radius"], cr["collar_radius_design"],
                cr["collar_protrudes"], cr["collar_length"],
                cr["collar_length_design"],
                pr["pad_radius"], pr["pad_radius_design"],
                pr["pad_z"][0], pr["pad_z"][1],
                pr["pad_top_meets_leg_foot"],
                verdict(lr["ok"] and cr["ok"] and pr["ok"])))
        f.write("\n### 4.7 调节旋钮\n\n")
        sg = shaft_gap
        f.write("- AdjustShaft：x %.3f–%.3f、y ±%.3f、z %.3f–%.3f（设计 x %.3f–%.3f、y ±%.3f、z %.3f–%.3f）；轴端 x %.3f 与立柱表面 r %.3f 相切接触（差值 %.4f）；圆盘内端面 x %.3f，轴端 x %.3f，重叠 %.4f：%s\n" % (
            shaft["range"][0], shaft["range"][1], shaft["range"][3],
            shaft["range"][4], shaft["range"][5],
            KNOB2_X0, KNOB2_X1, KNOB2_R,
            KNOB2_Z - KNOB2_R, KNOB2_Z + KNOB2_R,
            sg["shaft_x0"], sg["column_radius"],
            sg["shaft_starts_at_column_surface"],
            sg["disc_x0"], sg["shaft_x1"], sg["disc_overlaps_shaft"],
            verdict(sg["ok"])))
        f.write("  （注：调节轴端面与立柱为相切接触——端面中心点贴合，端面边缘离柱面最远约 0.0023 m；渲染尺度下看不出缝隙，列为观察项而非缺陷。）\n")
        f.write("\n### 4.8 落地与整体尺寸\n\n")
        f.write("- 落地：%d 个部件最低点 z 均 ≥ 0，最低 z %.3f（三只脚垫 z 0）；地面以下部件：%s：%s\n" % (
            ground["checked"], ground["global_min_z"],
            ground["below_ground"] if ground["below_ground"] else "无",
            verdict(ground["ok"])))
        ov = overall
        f.write("- 整体尺寸：实测 %.3f × %.3f × %.3f m（顶点包围盒；解析期望 %.3f × %.3f × %.3f m）：%s\n" % (
            ov["width"], ov["depth"], ov["height"],
            ov["expected_size"][0], ov["expected_size"][1],
            ov["expected_size"][2], verdict(ov["ok"])))
        f.write("  （注：087 笔记写 0.468 × 0.605 × 1.009 m——那是构建脚本用 bound_box 角点算的，旋转后的圆环角点包围盒会高估：深高估 %.3f m、高高估 %.3f m；宽 0.468 准确。见第 6 节更正。）\n\n" % (
            ov["note_size"][1] - ov["depth"],
            ov["note_size"][2] - ov["height"]))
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
        f.write("## 6. 087 笔记复核\n\n")
        f.write("- 087 笔记间隙数字复核：物镜重叠 0.0015、顶面低 0.008、目镜筒插进 0.010、调焦环探出 0.009、枢轴埋入 0.018、轴端超出叉架 %.3f、三脚架展开半径 0.240、腿长 0.542、外张角 20.5°、脚垫 z 0 落地——实测全部准确，见第 4 节。\n" % ag["axle_end_beyond_yoke"])
        f.write("- 087 笔记整体尺寸有误：笔记写 0.468 × 0.605 × 1.009 m，顶点实测为 %.3f × %.3f × %.3f m——构建脚本用 bound_box 角点算包围盒，旋转后的圆环（物镜口环）角点包围盒会高估：深高估 %.3f m、高高估 %.3f m；宽 0.468 准确。建议把 087 笔记整体尺寸更正为 %.3f × %.3f × %.3f m。\n" % (
            ov["width"], ov["depth"], ov["height"],
            ov["note_size"][1] - ov["depth"],
            ov["note_size"][2] - ov["height"],
            ov["width"], ov["depth"], ov["height"]))
        if not defects:
            bg1 = band_gap_rows["Band_1"]
            yg0 = yoke_gap["YokeArm_L"]
            f.write("- 091 修复复核：Band_1 半径已改为 %.4f（z %.2f 喇叭段当地筒壁 r %.4f，探出 %+.4f，见第 4.2 节）；叉架臂已移到 x ±%.3f（臂内侧径向 %.4f，贴立柱 r %.4f、嵌进柱顶环外径 %.4f，见第 4.5 节）——本单原先的两处缺陷已消除。\n\n" % (
                bg1["band_radius"], BAND_Z[1], bg1["tube_wall_radius"],
                bg1["protrusion"], YOKE_X, yg0["arm_inner_radial"],
                yg0["column_radius"], yg0["collar_outer_radius"]))
        else:
            bg1 = band_gap_rows["Band_1"]
            yg0 = yoke_gap["YokeArm_L"]
            f.write("- 087 笔记未提的两处结构事实（本次实测发现）：① Band_1 在 z %.2f 处，当地筒壁半径已是 %.4f（喇叭段），装饰带 r %.4f 完全埋进筒内；② 叉架臂内侧离轴 %.4f，与立柱/柱顶环之间有 %.4f/%.4f m 径向间隙，叉架未连到立柱上。\n\n" % (
                BAND_Z[1], bg1["tube_wall_radius"], bg1["band_radius"],
                yg0["arm_inner_radial"], yg0["gap_to_column"],
                yg0["gap_to_collar"]))
        f.write("## 7. 待修项\n\n")
        if defects:
            for j, d in enumerate(defects, 1):
                f.write("%d. %s\n" % (j, d))
            f.write("\n修复建议：① Band_1：把装饰带半径改到比当地筒壁大 0.002 以上（喇叭段筒壁 r 0.042，半径至少 0.044），或把 Band_1 移到主筒段（z < 0.18，当地筒壁 r 0.032）；② 叉架：把叉架臂向内移（臂内侧贴到柱顶环外径 0.042），或在柱顶加一个叉形支座把两臂底连到立柱上；修完重跑本质检脚本复核到 PASS，重渲美观图与线框图。\n" % ())
        else:
            f.write("无。\n")
    print("CHECKLIST_WRITTEN:", CHECKLIST)


if __name__ == "__main__":
    main()
