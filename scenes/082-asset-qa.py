# -*- coding: utf-8 -*-
"""082 资产质检：对 081 低模炼金星盘 / 占星仪做真实 mesh 检查（拓扑/法线/UV/材质），
并实测星盘特有结构：木底座车削环、地球仪与三块大陆贴片、四枚圆环与环间
铆接、极轴插进短柱、托架立柱与枢轴球、顶球与指针。
导出 UV 数据供拼图脚本使用，并写出质检清单。
Run: blender --background --python 082-asset-qa.py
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
BLEND = os.path.join(ROOT, "scenes", "081-lowpoly-armillary.blend")
UV_JSON = os.path.join(ROOT, "scenes", "082-uv-data.json")
SUMMARY_JSON = os.path.join(ROOT, "scenes", "082-qa-summary.json")
CHECKLIST = os.path.join(ROOT, "scenes", "082-asset-qa-checklist.md")

# every mesh object in the 081 blend except the scene dressing ground
EXCLUDE = {"Ground"}

# design face counts from the 081 note:
# total 1324 faces, tris 240, quads 1084, ngons 0
EXPECTED_FACES = {
    "Base": 168, "Stem": 36, "Globe": 192,
    "Continent0": 48, "Continent1": 48, "Continent2": 48,
    "AxisRod": 24, "FinialBall": 48, "Pointer": 24,
    "EquatorRing": 128, "MeridianRing": 128, "EclipticRing": 128,
    "CradleRing": 160,
    "CradlePost0": 24, "CradlePost1": 24,
    "PivotBall0": 48, "PivotBall1": 48,
}
EXPECTED_TOTAL_FACES = 1324
EXPECTED_TRIS = 240
EXPECTED_QUADS = 1084

# part -> design material (from the 081 build script)
PART_MATERIAL = {
    "Base": "Base_Wood",
    "Globe": "Globe_Blue",
    "Continent0": "Continent_Tan",
    "Continent1": "Continent_Tan",
    "Continent2": "Continent_Tan",
}
for _n in ("Stem", "AxisRod", "FinialBall", "Pointer",
           "EquatorRing", "MeridianRing", "EclipticRing", "CradleRing",
           "CradlePost0", "CradlePost1", "PivotBall0", "PivotBall1"):
    PART_MATERIAL[_n] = "Frame_Brass"

# Design material values from the 081 build script. The build script
# passes raw tuples to solid_material, which stores them directly as
# linear Base Color (same convention as the 059/060/063/067/069/072/
# 076/079 scripts).
DESIGN_MATS = {
    "Frame_Brass":  {"metallic": 0.70, "roughness": 0.35,
                     "color": (0.55, 0.40, 0.15), "emissive": None},
    "Base_Wood":    {"metallic": 0.00, "roughness": 0.80,
                     "color": (0.25, 0.16, 0.09), "emissive": None},
    "Globe_Blue":   {"metallic": 0.00, "roughness": 0.50,
                     "color": (0.16, 0.32, 0.58), "emissive": None},
    "Continent_Tan": {"metallic": 0.00, "roughness": 0.70,
                      "color": (0.55, 0.60, 0.30), "emissive": None},
}

# design geometry (copied from the 081 build script)
BASE_PROFILE = [
    (0.001, 0.000), (0.155, 0.000), (0.165, 0.012), (0.165, 0.028),
    (0.150, 0.042), (0.145, 0.052), (0.001, 0.052),
]
BASE_SIDES = 24
STEM_Z0, STEM_Z1 = 0.052, 0.140
STEM_R0, STEM_R1 = 0.018, 0.012
STEM_SIDES = 12
GLOBE_CENTER = (0.0, 0.0, 0.280)
GLOBE_R = 0.090
GLOBE_SEG, GLOBE_RINGS = 16, 12
CONTINENTS = [
    ((-0.40, -0.85, 0.34), 0.026),
    ((0.50, -0.78, -0.28), 0.022),
    ((0.10, -0.88, 0.46), 0.020),
]
CONTINENT_EMBED = 0.004
CONTINENT_FLAT = 0.35
CONTINENT_SEG, CONTINENT_RINGS = 8, 6
AXIS_Z0, AXIS_Z1 = 0.120, 0.440
AXIS_R = 0.006
AXIS_SIDES = 8
FINIAL_R = 0.010
POINTER_Z0, POINTER_Z1 = 0.440, 0.470
POINTER_R0, POINTER_R1 = 0.008, 0.001
POINTER_SIDES = 8
RING_MAJOR = 0.105
RING_MINOR = 0.005
RING_SEG, RING_MINOR_SEG = 16, 8
ECLIPTIC_TILT = 23.5
CRADLE_MAJOR = 0.135
CRADLE_MINOR = 0.006
CRADLE_SEG = 20
POST_R0, POST_R1 = 0.008, 0.006
POST_SIDES = 8
POST_Z0, POST_Z1 = 0.050, 0.280
PIVOT_R = 0.009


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
    plane perpendicular to `axis`, centred at `center`). Also returns
    the measured centre-circle radius (mean radial distance)."""
    vs = world_verts(obj)
    c = Vector(center)
    a = Vector(axis).normalized()
    devs = []
    rhos = []
    for v in vs:
        rel = v - c
        axial = rel.dot(a)
        radial = (rel - a * axial).length
        rhos.append(radial)
        devs.append(abs(math.hypot(radial - major, axial) - minor))
    max_dev = max(devs)
    mean_major = sum(rhos) / len(rhos)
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
           "measured_major_radius": round(mean_major, 4),
           "major_radius_design": major,
           "ok": bool(len(vs) == major_seg * minor_seg
                      and max_dev < 0.001
                      and abs(mean_major - major) < 0.001
                      and bbox_close(r, exp, tol=0.002))}
    return row


def check_continent_patch(name, obj, direction, radius):
    """A flattened UV sphere on the globe: poles on the patch axis give
    the dome top / buried bottom; the equator ring (z=0 local, radius
    r, verified by the probe: ring_count=6 puts a ring at cos 90 deg)
    gives the rim burial. Axial offsets measured from the globe centre
    along the patch direction."""
    d = Vector(direction).normalized()
    c_globe = Vector(GLOBE_CENTER)
    vs = world_verts(obj)
    centre = Vector(GLOBE_CENTER) + d * (GLOBE_R - CONTINENT_EMBED)
    centroid = sum(vs, Vector((0, 0, 0))) / len(vs)
    axials = [(v - c_globe).dot(d) for v in vs]
    max_ax = max(axials)
    min_ax = min(axials)
    perps = [((v - centre) - d * ((v - centre).dot(d))).length
             for v in vs]
    max_perp = max(perps)
    # equator-ring verts: local axial offset ~0 from the patch centre
    rim_vs = [v for v in vs if abs((v - centre).dot(d)) < 0.0005]
    rim_dists = [(v - c_globe).length for v in rim_vs]
    rim_dist = (sum(rim_dists) / len(rim_dists)) if rim_dists else None
    rim_dist_design = math.sqrt((GLOBE_R - CONTINENT_EMBED) ** 2
                                + radius ** 2)
    r = world_range(obj)
    exp = []
    for i in range(3):
        h = math.sqrt(radius ** 2 * (1.0 - d[i] * d[i])
                      + (radius * CONTINENT_FLAT) ** 2 * d[i] * d[i])
        exp.append(round(centre[i] - h, 3))
        exp.append(round(centre[i] + h, 3))
    exp = (exp[0], exp[1], exp[2], exp[3], exp[4], exp[5])
    row = {"range": r, "expected": exp,
           "verts": len(vs),
           "center_measured": (round(centroid.x, 4), round(centroid.y, 4),
                               round(centroid.z, 4)),
           "center_design": (round(centre.x, 4), round(centre.y, 4),
                             round(centre.z, 4)),
           "dome_top_axial": round(max_ax, 4),
           "dome_top_design": round(GLOBE_R - CONTINENT_EMBED
                                    + radius * CONTINENT_FLAT, 4),
           "bottom_axial": round(min_ax, 4),
           "bottom_design": round(GLOBE_R - CONTINENT_EMBED
                                  - radius * CONTINENT_FLAT, 4),
           "dome_protrudes": round(max_ax - GLOBE_R, 4),
           "dome_protrudes_design": round(radius * CONTINENT_FLAT
                                          - CONTINENT_EMBED, 4),
           "max_perp_radius": round(max_perp, 4),
           "max_perp_design": radius,
           "rim_verts": len(rim_vs),
           "rim_distance_from_globe_center": (
               round(rim_dist, 4) if rim_dist is not None else None),
           "rim_distance_design": round(rim_dist_design, 4),
           "rim_buried": (round(GLOBE_R - rim_dist, 4)
                          if rim_dist is not None else None),
           "rim_buried_design": round(GLOBE_R - rim_dist_design, 4),
           # NOTE: the bbox is the continuous ellipsoid's; the mesh
           # samples 8 angles per ring, so a discrete vertex can sit
           # up to (1-cos 22.5 deg)*r ~= 0.002 inside the continuous
           # extent on a plane axis -- tolerance 0.003 covers it.
           "ok": bool(len(vs) == CONTINENT_SEG * (CONTINENT_RINGS - 1) + 2
                      and abs(centroid.x - centre.x) < 0.002
                      and abs(centroid.y - centre.y) < 0.002
                      and abs(centroid.z - centre.z) < 0.002
                      and abs(max_ax - (GLOBE_R - CONTINENT_EMBED
                                        + radius * CONTINENT_FLAT)) < 0.001
                      and abs(min_ax - (GLOBE_R - CONTINENT_EMBED
                                        - radius * CONTINENT_FLAT)) < 0.001
                      and abs(max_perp - radius) < 0.001
                      and rim_dist is not None
                      and abs(rim_dist - rim_dist_design) < 0.001
                      and bbox_close(r, exp, tol=0.003))}
    return row


def sample_circle(center, axis, radius, n=720):
    """Dense sample of a centre circle (radius `radius`, in the plane
    perpendicular to `axis`, centred at `center`)."""
    c = Vector(center)
    a = Vector(axis).normalized()
    ref = Vector((0, 0, 1)) if abs(a.z) < 0.9 else Vector((1, 0, 0))
    u = a.cross(ref).normalized()
    v = a.cross(u)
    pts = []
    for k in range(n):
        t = 2.0 * math.pi * k / n
        pts.append(c + radius * (math.cos(t) * u + math.sin(t) * v))
    return pts


def min_circle_distance(pts_a, pts_b):
    """Brute-force min distance between two sampled point sets."""
    best = 1e9
    best_pair = None
    for pa in pts_a:
        for pb in pts_b:
            d = (pa - pb).length
            if d < best:
                best = d
                best_pair = (pa, pb)
    return best, best_pair


def min_point_circle_distance(point, pts):
    best = 1e9
    best_pt = None
    for p in pts:
        d = (point - p).length
        if d < best:
            best = d
            best_pt = p
    return best, best_pt


def check_globe_ring_gaps(by_name, globe_mean_radius):
    """Each ring's tube must clear the globe: the closest tube vertex
    sits on the ring's inner edge (tube angle 180 deg), so the gap is
    min |v - globe centre| - globe radius."""
    c = Vector(GLOBE_CENTER)
    rows = {}
    for name in ("EquatorRing", "MeridianRing", "EclipticRing",
                 "CradleRing"):
        vs = world_verts(by_name[name])
        dists = [(v - c).length for v in vs]
        inner = min(dists)
        rows[name] = {
            "inner_edge_distance": round(inner, 4),
            "globe_radius_measured": round(globe_mean_radius, 4),
            "gap": round(inner - globe_mean_radius, 4),
            "gap_design": round(
                (CRADLE_MAJOR if name == "CradleRing" else RING_MAJOR)
                - (CRADLE_MINOR if name == "CradleRing" else RING_MINOR)
                - GLOBE_R, 4),
            "ok": bool(abs(inner - globe_mean_radius
                           - ((CRADLE_MAJOR if name == "CradleRing"
                              else RING_MAJOR)
                              - (CRADLE_MINOR if name == "CradleRing"
                                 else RING_MINOR) - GLOBE_R)) < 0.002)}
    return {"rings": rows,
            "ok": bool(all(v["ok"] for v in rows.values()))}


def check_ring_pairs(by_name, tori):
    """Meridian vs cradle (concentric, same YZ plane): centreline gap
    from the measured major radii; equator vs cradle closest centreline
    approach by dense sampling (design 0.030); ring crossings: the
    three inner rings intersect pairwise (riveted joints by design) --
    min centreline distance must be ~0 at the design points."""
    c = Vector(GLOBE_CENTER)
    mer_major = tori["MeridianRing"]["measured_major_radius"]
    cra_major = tori["CradleRing"]["measured_major_radius"]
    centreline_gap = cra_major - mer_major
    tube_gap = centreline_gap - RING_MINOR - CRADLE_MINOR
    eq_pts = sample_circle(c, (0, 0, 1), RING_MAJOR)
    cra_pts = sample_circle(c, (1, 0, 0), CRADLE_MAJOR)
    eq_cra, eq_cra_pair = min_circle_distance(eq_pts, cra_pts)
    ecl_axis = (0, -math.sin(math.radians(ECLIPTIC_TILT)),
                math.cos(math.radians(ECLIPTIC_TILT)))
    ecl_pts = sample_circle(c, ecl_axis, RING_MAJOR)
    mer_pts = sample_circle(c, (1, 0, 0), RING_MAJOR)
    eq_ecl, eq_ecl_pair = min_circle_distance(eq_pts, ecl_pts)
    mer_ecl, mer_ecl_pair = min_circle_distance(mer_pts, ecl_pts)
    eq_mer, eq_mer_pair = min_circle_distance(eq_pts, mer_pts)
    row = {
        "meridian_major_measured": round(mer_major, 4),
        "cradle_major_measured": round(cra_major, 4),
        "meridian_cradle_centreline_gap": round(centreline_gap, 4),
        "meridian_cradle_centreline_design": round(
            CRADLE_MAJOR - RING_MAJOR, 4),
        "meridian_cradle_tube_gap": round(tube_gap, 4),
        "meridian_cradle_tube_gap_design": round(
            CRADLE_MAJOR - RING_MAJOR - RING_MINOR - CRADLE_MINOR, 4),
        "equator_cradle_closest_centreline": round(eq_cra, 4),
        "equator_cradle_closest_design": 0.030,
        "equator_cradle_closest_points": (
            tuple(round(v, 4) for v in eq_cra_pair[0]),
            tuple(round(v, 4) for v in eq_cra_pair[1])),
        "equator_ecliptic_min_centreline": round(eq_ecl, 4),
        "equator_ecliptic_crossing": (
            tuple(round(v, 4) for v in eq_ecl_pair[0]),
            tuple(round(v, 4) for v in eq_ecl_pair[1])),
        "meridian_ecliptic_min_centreline": round(mer_ecl, 4),
        "meridian_ecliptic_crossing": (
            tuple(round(v, 4) for v in mer_ecl_pair[0]),
            tuple(round(v, 4) for v in mer_ecl_pair[1])),
        "equator_meridian_min_centreline": round(eq_mer, 4),
        "equator_meridian_crossing": (
            tuple(round(v, 4) for v in eq_mer_pair[0]),
            tuple(round(v, 4) for v in eq_mer_pair[1])),
        "ok": bool(abs(centreline_gap - (CRADLE_MAJOR - RING_MAJOR))
                   < 0.002
                   and abs(tube_gap - (CRADLE_MAJOR - RING_MAJOR
                                       - RING_MINOR - CRADLE_MINOR))
                   < 0.002
                   and abs(eq_cra - 0.030) < 0.002
                   and eq_ecl < 0.001 and mer_ecl < 0.001
                   and eq_mer < 0.001)}
    return row


def check_axis_socket(by_name, stem_rings, axis_range):
    """The polar axis bottom (z 0.120) must sit inside the brass stem
    (top z 0.140): socket overlap 0.020, and the stem radius at the
    axis bottom (interpolated from the measured stem rings) must
    exceed the axis radius 0.006."""
    axis_bottom_z = axis_range[4]
    # NOTE: tapered-cylinder rings are (distance, count, radius) tuples
    stem_top_z = max(r[0] for r in stem_rings)
    below = [r for r in stem_rings if r[0] < AXIS_Z0]
    above = [r for r in stem_rings if r[0] > AXIS_Z0]
    stem_r = None
    if below and above:
        r0, z0 = below[-1][2], below[-1][0]
        r1, z1 = above[0][2], above[0][0]
        t = (AXIS_Z0 - z0) / (z1 - z0)
        stem_r = r0 + t * (r1 - r0)
    t_design = (AXIS_Z0 - STEM_Z0) / (STEM_Z1 - STEM_Z0)
    stem_r_design = STEM_R0 + (STEM_R1 - STEM_R0) * t_design
    row = {
        "axis_bottom_z": round(axis_bottom_z, 4),
        "axis_bottom_design": AXIS_Z0,
        "stem_top_z": round(stem_top_z, 4),
        "stem_top_design": STEM_Z1,
        "socket_overlap": round(stem_top_z - axis_bottom_z, 4),
        "socket_overlap_design": round(STEM_Z1 - AXIS_Z0, 4),
        "stem_radius_at_axis_bottom": (round(stem_r, 4)
                                       if stem_r is not None else None),
        "stem_radius_at_axis_bottom_design": round(stem_r_design, 4),
        "axis_radius": AXIS_R,
        "axis_inside_stem": bool(stem_r is not None
                                 and stem_r > AXIS_R),
        "ok": bool(abs(axis_bottom_z - AXIS_Z0) < 0.002
                   and abs(stem_top_z - STEM_Z1) < 0.002
                   and abs((stem_top_z - axis_bottom_z)
                           - (STEM_Z1 - AXIS_Z0)) < 0.002
                   and stem_r is not None
                   and abs(stem_r - stem_r_design) < 0.002
                   and stem_r > AXIS_R)}
    return row


def check_axis_crossings(by_name):
    """The axis rod must pass through the meridian ring (z 0.175 /
    0.385) and the cradle ring (z 0.145 / 0.415): the ring centre
    circles pass through those points on the axis, and the rod's
    z-range must cover them."""
    c = Vector(GLOBE_CENTER)
    mer_pts = sample_circle(c, (1, 0, 0), RING_MAJOR)
    cra_pts = sample_circle(c, (1, 0, 0), CRADLE_MAJOR)
    axis = by_name["AxisRod"]
    vs = world_verts(axis)
    axis_z0 = min(v.z for v in vs)
    axis_z1 = max(v.z for v in vs)
    rows = {}
    for label, pt, pts in (
            ("meridian_low", (0, 0, 0.175), mer_pts),
            ("meridian_high", (0, 0, 0.385), mer_pts),
            ("cradle_low", (0, 0, 0.145), cra_pts),
            ("cradle_high", (0, 0, 0.415), cra_pts)):
        d, nearest = min_point_circle_distance(Vector(pt), pts)
        rows[label] = {
            "point": pt,
            "min_distance_to_ring_centreline": round(d, 4),
            "nearest_circle_point": tuple(round(v, 4) for v in nearest),
            "covered_by_axis": bool(axis_z0 - 0.002 <= pt[2]
                                    <= axis_z1 + 0.002),
        }
    row = {"axis_z_range": (round(axis_z0, 4), round(axis_z1, 4)),
           "axis_z_design": (AXIS_Z0, AXIS_Z1),
           "crossings": rows,
           "ok": bool(abs(axis_z0 - AXIS_Z0) < 0.002
                      and abs(axis_z1 - AXIS_Z1) < 0.002
                      and all(v["min_distance_to_ring_centreline"] < 0.001
                              and v["covered_by_axis"]
                              for v in rows.values()))}
    return row


def check_posts_pivots(by_name):
    """Cradle posts: bottom z 0.050 embedded 0.002 into the base top
    (z 0.052); top z 0.280 at the cradle ring centre height, top
    radius 0.006 flush with the ring tube (minor 0.006). Pivot balls:
    centres on the cradle centre circle (radius 0.135 from the globe
    centre in the YZ plane), radius 0.009 > tube minor 0.006, so they
    poke 0.003 out of the tube and cover the post/ring joint."""
    c = Vector(GLOBE_CENTER)
    base = by_name["Base"]
    base_vs = world_verts(base)
    base_top_z = max(v.z for v in base_vs
                     if math.hypot(v.x, v.y) > 0.10)
    rows = {}
    for si, sy in enumerate((CRADLE_MAJOR, -CRADLE_MAJOR)):
        post = by_name["CradlePost%d" % si]
        vs = world_verts(post)
        post_bot = min(v.z for v in vs)
        post_top = max(v.z for v in vs)
        top_vs = [v for v in vs if abs(v.z - post_top) < 0.001
                  and math.hypot(v.x, v.y - sy) > 0.0005]
        # NOTE: exclude the cap-fan centre vertex (rho 0) from the
        # ring-radius mean, or the mean understates the radius.
        top_r = sum(math.hypot(v.x, v.y - sy) for v in top_vs) / len(top_vs)
        pivot = by_name["PivotBall%d" % si]
        pvs = world_verts(pivot)
        pcen = sum(pvs, Vector((0, 0, 0))) / len(pvs)
        prs = [(v - pcen).length for v in pvs]
        pmean = sum(prs) / len(prs)
        # distance from the globe centre to the pivot centre, in the
        # YZ plane (x must be ~0): this is the cradle centre-circle
        # radius at the pivot
        pdist = math.hypot(pcen.y, pcen.z - GLOBE_CENTER[2])
        rows[si] = {
            "post_bottom_z": round(post_bot, 4),
            "post_bottom_design": POST_Z0,
            "base_top_z": round(base_top_z, 4),
            "base_top_design": BASE_PROFILE[-2][1],
            "post_embed_into_base": round(base_top_z - post_bot, 4),
            "post_embed_design": round(BASE_PROFILE[-2][1] - POST_Z0, 4),
            "post_top_z": round(post_top, 4),
            "post_top_design": POST_Z1,
            "post_top_radius": round(top_r, 4),
            "post_top_radius_design": POST_R1,
            "cradle_tube_minor": CRADLE_MINOR,
            "pivot_center": (round(pcen.x, 4), round(pcen.y, 4),
                             round(pcen.z, 4)),
            "pivot_center_design": (0.0, round(sy, 3), POST_Z1),
            "pivot_centre_circle_radius": round(pdist, 4),
            "pivot_centre_circle_design": CRADLE_MAJOR,
            "pivot_radius": round(pmean, 4),
            "pivot_radius_design": PIVOT_R,
            "pivot_poke_out_of_tube": round(pmean - CRADLE_MINOR, 4),
            "pivot_poke_design": round(PIVOT_R - CRADLE_MINOR, 4),
            "ok": bool(abs(post_bot - POST_Z0) < 0.002
                       and abs(base_top_z - BASE_PROFILE[-2][1]) < 0.002
                       and abs((base_top_z - post_bot)
                               - (BASE_PROFILE[-2][1] - POST_Z0)) < 0.002
                       and abs(post_top - POST_Z1) < 0.002
                       and abs(top_r - POST_R1) < 0.001
                       and abs(pcen.x) < 0.002
                       and abs(pcen.y - sy) < 0.002
                       and abs(pcen.z - POST_Z1) < 0.002
                       and abs(pdist - CRADLE_MAJOR) < 0.002
                       and abs(pmean - PIVOT_R) < 0.001
                       and pmean > CRADLE_MINOR)}
    return {"posts": rows,
            "ok": bool(all(v["ok"] for v in rows.values()))}


def check_finial_pointer(by_name, finial_sphere):
    """Finial ball centre = axis top (0, 0, 0.440); the pointer base
    ring (r 0.008 at z 0.440) must lie inside the finial ball
    (r 0.010), and the pointer tip (z 0.470) is the overall top."""
    pointer = by_name["Pointer"]
    vs = world_verts(pointer)
    # NOTE: exclude the cap-fan centre vertex (rho 0) from the
    # base-ring radius mean, or the mean understates the radius.
    bot_vs = [v for v in vs if abs(v.z - POINTER_Z0) < 0.001
              and math.hypot(v.x, v.y) > 0.0005]
    bot_r = sum(math.hypot(v.x, v.y) for v in bot_vs) / len(bot_vs)
    finial_c = Vector(finial_sphere["center_measured"])
    bot_dist = max((v - finial_c).length for v in bot_vs)
    row = {
        "finial_center": finial_sphere["center_measured"],
        "finial_center_design": (0.0, 0.0, AXIS_Z1),
        "finial_radius": finial_sphere["mean_radius"],
        "finial_radius_design": FINIAL_R,
        "pointer_bottom_z": round(min(v.z for v in vs), 4),
        "pointer_bottom_design": POINTER_Z0,
        "pointer_top_z": round(max(v.z for v in vs), 4),
        "pointer_top_design": POINTER_Z1,
        "pointer_base_radius": round(bot_r, 4),
        "pointer_base_radius_design": POINTER_R0,
        "pointer_base_max_dist_from_finial_center": round(bot_dist, 4),
        "pointer_base_inside_finial": bool(
            bot_dist < finial_sphere["mean_radius"]),
        "ok": bool(abs(finial_c.x) < 0.002 and abs(finial_c.y) < 0.002
                   and abs(finial_c.z - AXIS_Z1) < 0.002
                   and abs(finial_sphere["mean_radius"] - FINIAL_R) < 0.001
                   and abs(min(v.z for v in vs) - POINTER_Z0) < 0.002
                   and abs(max(v.z for v in vs) - POINTER_Z1) < 0.002
                   and abs(bot_r - POINTER_R0) < 0.001
                   and bot_dist < finial_sphere["mean_radius"])}
    return row


def check_ground(by_name):
    """The armillary stands on its base: the lowest part must be the
    base bottom (z 0.000) and nothing may go below z 0."""
    zmins = {n: world_range(o)[4] for n, o in by_name.items()}
    below = {n: z for n, z in sorted(zmins.items()) if z < -0.001}
    base_z = zmins.get("Base")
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
           # 081 note: "整体约 0.330 m 宽 × 0.470 m 高 × 0.330 m 深"
           "note_size": (0.330, 0.470, 0.330)}
    row["ok"] = bool(abs(row["width"] - 0.330) <= 0.01
                     and abs(row["height"] - 0.470) <= 0.01
                     and abs(row["depth"] - 0.330) <= 0.01)
    return row


def check_materials(parts, results):
    """Read node values, not names; compare against 081 design values."""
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

    # --- lathe: wooden base ---
    base_lathe = check_lathe(
        "Base", by_name["Base"], BASE_PROFILE, BASE_SIDES,
        (0, 0, 0), (0, 0, 1), BASE_SIDES, [0.0])
    print("QA_LATHE Base:", base_lathe)

    # --- tapered cylinders: stem, pointer, cradle posts ---
    tapered = {}
    tapered["Stem"] = check_tapered_cyl(
        "Stem", by_name["Stem"], (0, 0, 0),
        STEM_Z0, STEM_R0, STEM_Z1, STEM_R1, STEM_SIDES)
    print("QA_TAPERED Stem:", tapered["Stem"])
    tapered["Pointer"] = check_tapered_cyl(
        "Pointer", by_name["Pointer"], (0, 0, 0),
        POINTER_Z0, POINTER_R0, POINTER_Z1, POINTER_R1, POINTER_SIDES)
    print("QA_TAPERED Pointer:", tapered["Pointer"])
    for si, sy in enumerate((CRADLE_MAJOR, -CRADLE_MAJOR)):
        tapered["CradlePost%d" % si] = check_tapered_cyl(
            "CradlePost%d" % si, by_name["CradlePost%d" % si],
            (0, sy, 0), POST_Z0, POST_R0, POST_Z1, POST_R1, POST_SIDES)
        print("QA_TAPERED CradlePost%d:" % si,
              tapered["CradlePost%d" % si])

    # --- axis rod tube ---
    axis = check_tube_between(
        "AxisRod", by_name["AxisRod"], (0, 0, AXIS_Z0), (0, 0, AXIS_Z1),
        AXIS_R, AXIS_SIDES)
    print("QA_TUBE AxisRod:", axis)

    # --- spheres: globe, finial, pivots ---
    spheres = {}
    spheres["Globe"] = check_sphere(
        by_name["Globe"], GLOBE_CENTER, GLOBE_R,
        GLOBE_SEG * (GLOBE_RINGS - 1) + 2)
    print("QA_SPHERE Globe:", spheres["Globe"])
    spheres["FinialBall"] = check_sphere(
        by_name["FinialBall"], (0, 0, AXIS_Z1), FINIAL_R, 42)
    print("QA_SPHERE FinialBall:", spheres["FinialBall"])
    for si, sy in enumerate((CRADLE_MAJOR, -CRADLE_MAJOR)):
        spheres["PivotBall%d" % si] = check_sphere(
            by_name["PivotBall%d" % si], (0, sy, POST_Z1), PIVOT_R, 42)
        print("QA_SPHERE PivotBall%d:" % si,
              spheres["PivotBall%d" % si])

    # --- tori: four rings ---
    tori = {}
    tori["EquatorRing"] = check_torus(
        "EquatorRing", by_name["EquatorRing"], GLOBE_CENTER,
        (0, 0, 1), RING_MAJOR, RING_MINOR, RING_SEG, RING_MINOR_SEG)
    print("QA_TORUS EquatorRing:", tori["EquatorRing"])
    tori["MeridianRing"] = check_torus(
        "MeridianRing", by_name["MeridianRing"], GLOBE_CENTER,
        (1, 0, 0), RING_MAJOR, RING_MINOR, RING_SEG, RING_MINOR_SEG)
    print("QA_TORUS MeridianRing:", tori["MeridianRing"])
    ecl_axis = (0, -math.sin(math.radians(ECLIPTIC_TILT)),
                math.cos(math.radians(ECLIPTIC_TILT)))
    tori["EclipticRing"] = check_torus(
        "EclipticRing", by_name["EclipticRing"], GLOBE_CENTER,
        ecl_axis, RING_MAJOR, RING_MINOR, RING_SEG, RING_MINOR_SEG)
    print("QA_TORUS EclipticRing:", tori["EclipticRing"])
    tori["CradleRing"] = check_torus(
        "CradleRing", by_name["CradleRing"], GLOBE_CENTER,
        (1, 0, 0), CRADLE_MAJOR, CRADLE_MINOR, CRADLE_SEG,
        RING_MINOR_SEG)
    print("QA_TORUS CradleRing:", tori["CradleRing"])

    # --- continent patches ---
    continents = {}
    for ci, (raw_dir, r) in enumerate(CONTINENTS):
        d = Vector(raw_dir).normalized()
        continents["Continent%d" % ci] = check_continent_patch(
            "Continent%d" % ci, by_name["Continent%d" % ci], d, r)
        print("QA_CONTINENT Continent%d:" % ci,
              continents["Continent%d" % ci])

    # --- armillary-specific gaps ---
    globe_ring = check_globe_ring_gaps(
        by_name, spheres["Globe"]["mean_radius"])
    print("QA_GLOBE_RING_GAPS:", globe_ring)
    ring_pairs = check_ring_pairs(by_name, tori)
    print("QA_RING_PAIRS:", ring_pairs)
    axis_socket = check_axis_socket(
        by_name, tapered["Stem"]["rings"], axis["range"])
    print("QA_AXIS_SOCKET:", axis_socket)
    axis_crossings = check_axis_crossings(by_name)
    print("QA_AXIS_CROSSINGS:", axis_crossings)
    posts_pivots = check_posts_pivots(by_name)
    print("QA_POSTS_PIVOTS:", posts_pivots)
    finial_pointer = check_finial_pointer(by_name, spheres["FinialBall"])
    print("QA_FINIAL_POINTER:", finial_pointer)
    ground = check_ground(by_name)
    print("QA_GROUND_CONTACT:", ground)
    overall = check_overall(by_name)
    print("QA_OVERALL:", overall)
    mats = check_materials(parts, results)
    print("QA_MATERIALS:", mats)

    # Normal checks, authoritative per part type (same approach as 067/076/079):
    # - the lathe part (Base): profile-segment analytic check (recalc's
    #   signed-volume heuristic can misjudge an open vessel);
    # - the 4 torus parts: centre-circle check in local space (the
    #   centroid check misfires on a torus: hole-side faces point
    #   toward the object centre);
    # - everything else: centroid check (same as the 081 build script).
    lathe_winding = {"Base": check_lathe_winding_analytic(
        by_name["Base"], BASE_PROFILE, BASE_SIDES)}
    print("QA_LATHE_WINDING_ANALYTIC:",
          {k: len(v) for k, v in lathe_winding.items()})
    torus_majors = {"EquatorRing": RING_MAJOR, "MeridianRing": RING_MAJOR,
                    "EclipticRing": RING_MAJOR, "CradleRing": CRADLE_MAJOR}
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

    structure = {"base_lathe": base_lathe, "tapered": tapered,
                 "axis_tube": axis, "spheres": spheres, "tori": tori,
                 "continents": continents,
                 "globe_ring_gaps": globe_ring,
                 "ring_pairs": ring_pairs,
                 "axis_socket": axis_socket,
                 "axis_crossings": axis_crossings,
                 "posts_pivots": posts_pivots,
                 "finial_pointer": finial_pointer,
                 "ground_contact": ground, "overall": overall,
                 "lathe_winding_analytic": {
                     k: len(v) for k, v in lathe_winding.items()},
                 "torus_winding": torus_winding,
                 "centroid_winding": centroid_winding,
                 "analytic_flipped_total": analytic_flipped}
    structure_ok = (base_lathe["ok"]
                    and all(v["ok"] for v in tapered.values())
                    and axis["ok"]
                    and all(v["ok"] for v in spheres.values())
                    and all(v["ok"] for v in tori.values())
                    and all(v["ok"] for v in continents.values())
                    and globe_ring["ok"] and ring_pairs["ok"]
                    and axis_socket["ok"] and axis_crossings["ok"]
                    and posts_pivots["ok"] and finial_pointer["ok"]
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
    # Boundary edges BY DESIGN (open lathe top, not a hole):
    # Base: top ring r 0.001, z 0.052 (24). Everything else closed.
    open_parts = {"Base": 24}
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
        "asset": "081-lowpoly-armillary",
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
        f.write("# 082 资产质检单：低模炼金星盘 / 占星仪（081）\n\n")
        f.write("被检资产：`scenes/081-lowpoly-armillary.blend`（%d 个道具部件，不含地面）。\n" % len(results))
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
        f.write("- 面数与 081 设计表逐部件比对：%s（设计 1324 面：三角 240、四边 1084、N-gon 0；实测 %d 面：三角 %d、四边 %d、N-gon %d）\n" % (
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
        f.write("- 开口边：边界边共 %d 条，全部是设计上的开口（底座顶环 r 0.001、z 0.052 计 24），其余 16 个部件 0 条：%s\n" % (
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
        f.write("## 4. 星盘结构（实测）\n\n")
        f.write("### 4.1 木底座车削件\n\n")
        bl = base_lathe
        f.write("- Base：%d 环（每环 24 顶点），环高 z %s，环半径 %s（设计 %s）；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）；24 个三角面全部是底面扇形封口（面中心轴向位置 0.000），顶环 z 0.052、r 0.001 开口：%s\n" % (
            len(bl["rings"]), bl["ring_distances"], bl["ring_radii"],
            bl["design_radii"],
            bl["range"][0], bl["range"][1], bl["range"][2],
            bl["range"][3], bl["range"][4], bl["range"][5],
            bl["expected"], verdict(bl["ok"])))
        f.write("\n### 4.2 短柱、指针与托架立柱\n\n")
        for name in ("Stem", "Pointer", "CradlePost0", "CradlePost1"):
            tp = tapered[name]
            f.write("- %s：2 环（每环 %d 顶点），z %.3f–%.3f，半径 %.3f→%.3f；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）；%d 个三角面分处两端盖（轴向位置 %s）：%s\n" % (
                name, tp["rings"][0][1],
                tp["rings"][0][0], tp["rings"][1][0],
                tp["rings"][0][2], tp["rings"][1][2],
                tp["range"][0], tp["range"][1], tp["range"][2],
                tp["range"][3], tp["range"][4], tp["range"][5],
                tp["expected"], tp["tri_count"],
                tp["tri_axial_positions"], verdict(tp["ok"])))
        f.write("\n### 4.3 极轴\n\n")
        f.write("- AxisRod：2 环（每环 8 顶点），长度 %.4f m，半径 %.4f；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）；16 个三角面分处两端盖（轴向位置 %s）：%s\n" % (
            axis["length"], axis["rings"][0][2],
            axis["range"][0], axis["range"][1], axis["range"][2],
            axis["range"][3], axis["range"][4], axis["range"][5],
            axis["expected"], axis["tri_axial_positions"],
            verdict(axis["ok"])))
        f.write("\n### 4.4 地球仪、顶球与枢轴球\n\n")
        for name in ("Globe", "FinialBall", "PivotBall0", "PivotBall1"):
            sp = spheres[name]
            f.write("- %s：%d 个顶点；中心 %s（设计 %s），半径 %.4f（设计 %.3f，最大偏差 %.4f）；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）：%s\n" % (
                name, sp["verts"], sp["center_measured"],
                sp["center_design"], sp["mean_radius"],
                sp["radius_design"], sp["max_radius_deviation"],
                sp["range"][0], sp["range"][1], sp["range"][2],
                sp["range"][3], sp["range"][4], sp["range"][5],
                sp["expected"], verdict(sp["ok"])))
        f.write("\n### 4.5 四枚圆环\n\n")
        for name, to in sorted(tori.items()):
            f.write("- %s：%d 个顶点，管心距偏差最大 %.4f（设计管径 %.3f），中心圆半径实测 %.4f（设计 %.3f）；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）：%s\n" % (
                name, to["verts"], to["max_tube_distance_deviation"],
                to["tube_distance_design"], to["measured_major_radius"],
                to["major_radius_design"],
                to["range"][0], to["range"][1], to["range"][2],
                to["range"][3], to["range"][4], to["range"][5],
                to["expected"], verdict(to["ok"])))
        f.write("\n### 4.6 大陆贴片\n\n")
        for ci in range(3):
            cn = continents["Continent%d" % ci]
            raw_dir, r = CONTINENTS[ci]
            f.write("- Continent%d：%d 个顶点；中心 %s（设计 %s），方向 %s、半径 %.3f；圆顶沿贴片方向轴向最高 %.4f（设计 %.4f，探出球面 %.4f，设计 %.4f）、最低 %.4f（设计 %.4f）；最大横向半径 %.4f（设计 %.3f）；赤道环 %d 个顶点，环面离球心 %.4f（设计 %.4f），边缘埋进球内 %.4f（设计 %.4f）；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s，允差 0.003）：%s\n" % (
                ci, cn["verts"], cn["center_measured"],
                cn["center_design"], raw_dir, r,
                cn["dome_top_axial"], cn["dome_top_design"],
                cn["dome_protrudes"], cn["dome_protrudes_design"],
                cn["bottom_axial"], cn["bottom_design"],
                cn["max_perp_radius"], cn["max_perp_design"],
                cn["rim_verts"], cn["rim_distance_from_globe_center"],
                cn["rim_distance_design"], cn["rim_buried"],
                cn["rim_buried_design"],
                cn["range"][0], cn["range"][1], cn["range"][2],
                cn["range"][3], cn["range"][4], cn["range"][5],
                cn["expected"], verdict(cn["ok"])))
        f.write("\n### 4.7 地球仪与圆环间隙\n\n")
        for name, gr in sorted(globe_ring["rings"].items()):
            f.write("- %s：环内缘离球心 %.4f，地球仪半径实测 %.4f，间隙 %.4f（设计 %.4f）：%s\n" % (
                name, gr["inner_edge_distance"],
                gr["globe_radius_measured"], gr["gap"],
                gr["gap_design"], verdict(gr["ok"])))
        f.write("\n### 4.8 环与环：同心、最近处与铆接点\n\n")
        rp = ring_pairs
        f.write("- 子午环与托架环：同心共面，子午环中心圆半径实测 %.4f、托架环 %.4f，中心线间距 %.4f（设计 %.4f），管壁间隙 %.4f（设计 %.4f）：%s\n" % (
            rp["meridian_major_measured"], rp["cradle_major_measured"],
            rp["meridian_cradle_centreline_gap"],
            rp["meridian_cradle_centreline_design"],
            rp["meridian_cradle_tube_gap"],
            rp["meridian_cradle_tube_gap_design"],
            verdict(abs(rp["meridian_cradle_centreline_gap"]
                        - rp["meridian_cradle_centreline_design"]) < 0.002
                    and abs(rp["meridian_cradle_tube_gap"]
                            - rp["meridian_cradle_tube_gap_design"]) < 0.002)))
        f.write("- 赤道环与托架环：中心线最近处 %.4f（设计 0.030），最近点 %s / %s：%s\n" % (
            rp["equator_cradle_closest_centreline"],
            rp["equator_cradle_closest_points"][0],
            rp["equator_cradle_closest_points"][1],
            verdict(abs(rp["equator_cradle_closest_centreline"] - 0.030) < 0.002)))
        f.write("- 赤道环 × 黄道环：中心线最小距离 %.4f（设计 0，相交铆接），交点附近 %s / %s：%s\n" % (
            rp["equator_ecliptic_min_centreline"],
            rp["equator_ecliptic_crossing"][0],
            rp["equator_ecliptic_crossing"][1],
            verdict(rp["equator_ecliptic_min_centreline"] < 0.001)))
        f.write("- 子午环 × 黄道环：中心线最小距离 %.4f（设计 0，相交铆接），交点附近 %s / %s：%s\n" % (
            rp["meridian_ecliptic_min_centreline"],
            rp["meridian_ecliptic_crossing"][0],
            rp["meridian_ecliptic_crossing"][1],
            verdict(rp["meridian_ecliptic_min_centreline"] < 0.001)))
        f.write("- 赤道环 × 子午环：中心线最小距离 %.4f（设计 0，相交铆接），交点附近 %s / %s：%s\n" % (
            rp["equator_meridian_min_centreline"],
            rp["equator_meridian_crossing"][0],
            rp["equator_meridian_crossing"][1],
            verdict(rp["equator_meridian_min_centreline"] < 0.001)))
        f.write("\n### 4.9 极轴：插进短柱与穿环\n\n")
        sk = axis_socket
        f.write("- 极轴下端 z %.4f（设计 %.3f），短柱顶 z %.4f（设计 %.3f），插进短柱重叠 %.4f（设计 %.4f）；短柱在极轴下端高度半径 %.4f（设计 %.4f）> 极轴半径 %.3f，极轴下端在短柱内：%s\n" % (
            sk["axis_bottom_z"], sk["axis_bottom_design"],
            sk["stem_top_z"], sk["stem_top_design"],
            sk["socket_overlap"], sk["socket_overlap_design"],
            sk["stem_radius_at_axis_bottom"],
            sk["stem_radius_at_axis_bottom_design"],
            sk["axis_radius"], verdict(sk["ok"])))
        for label, cr in axis_crossings["crossings"].items():
            f.write("- 极轴穿 %s：环中心线过点 %s，最近距离 %.4f（设计 0），在极轴 z 范围 %s 内：%s\n" % (
                label, cr["point"],
                cr["min_distance_to_ring_centreline"],
                axis_crossings["axis_z_range"],
                verdict(cr["min_distance_to_ring_centreline"] < 0.001
                        and cr["covered_by_axis"])))
        f.write("\n### 4.10 托架立柱、枢轴球、顶球与指针\n\n")
        for si in range(2):
            pp = posts_pivots["posts"][si]
            f.write("- CradlePost%d：底 z %.4f（设计 %.3f），落在底座顶面 z %.4f（设计 %.3f），埋入 %.4f（设计 %.4f）；顶 z %.4f（设计 %.3f）与托架环中心同高，顶半径 %.4f（设计 %.3f）与环管壁半厚 %.3f 齐平；PivotBall%d：中心 %s（设计 %s），在托架环中心圆上半径 %.4f（设计 %.3f），球半径 %.4f（设计 %.3f），探出环管 %.4f（设计 %.4f，盖住立柱/环接缝）：%s\n" % (
                si, pp["post_bottom_z"], pp["post_bottom_design"],
                pp["base_top_z"], pp["base_top_design"],
                pp["post_embed_into_base"], pp["post_embed_design"],
                pp["post_top_z"], pp["post_top_design"],
                pp["post_top_radius"], pp["post_top_radius_design"],
                pp["cradle_tube_minor"],
                si, pp["pivot_center"], pp["pivot_center_design"],
                pp["pivot_centre_circle_radius"],
                pp["pivot_centre_circle_design"],
                pp["pivot_radius"], pp["pivot_radius_design"],
                pp["pivot_poke_out_of_tube"], pp["pivot_poke_design"],
                verdict(pp["ok"])))
        fp = finial_pointer
        f.write("- 顶球：中心 %s（设计 %s），半径 %.4f（设计 %.3f），与极轴顶端 z %.3f 重合；指针：底 z %.4f（设计 %.3f）、顶 z %.4f（设计 %.3f），底环半径 %.4f（设计 %.3f），底环顶点离顶球中心最远 %.4f < 顶球半径 %.4f，指针底环埋进顶球内：%s\n" % (
            fp["finial_center"], fp["finial_center_design"],
            fp["finial_radius"], fp["finial_radius_design"], AXIS_Z1,
            fp["pointer_bottom_z"], fp["pointer_bottom_design"],
            fp["pointer_top_z"], fp["pointer_top_design"],
            fp["pointer_base_radius"], fp["pointer_base_radius_design"],
            fp["pointer_base_max_dist_from_finial_center"],
            fp["finial_radius"], verdict(fp["ok"])))
        f.write("\n### 4.11 地面、整体\n\n")
        f.write("- 地面接触：星盘立于底座上；共检查 %d 个部件，最低 z=%.3f（底座 Base，设计 0.000）；低于地面的部件：%s：%s\n" % (
            ground["checked"], ground["global_min_z"],
            ground["below_ground"] if ground["below_ground"] else "无",
            verdict(ground["ok"])))
        f.write("- 整体尺寸：包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f，"
                "宽 %.3f × 深 %.3f × 高 %.3f（081 笔记“约 0.330 × 0.470 × 0.330 m”，"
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
        f.write("- 材质节点值（Principled BSDF 实测 vs 设计值，底色为 081 构建脚本直接存入的线性值）：\n")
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
        f.write("- 极轴穿过子午环/托架环、环与环相交（赤道×黄道、子午×黄道、赤道×子午）、立柱顶与托架环齐平、指针底环埋进顶球、枢轴球探出环管，均是设计意图的连接（铆接/托持/盖缝），不是穿帮。\n")
        f.write("- 黄铜与地球仪在影棚光下偏淡，是 081 笔记已知问题（仓库既有影棚风格，同 053/058/068），本质检不重复判否。\n")
        f.write("- 081 笔记尺寸与实测一致：宽 %.3f m × 深 %.3f m × 高 %.3f m"
                "（笔记“约 0.330 × 0.470 × 0.330 m”）。\n" % (
                    overall["width"], overall["depth"], overall["height"]))
        f.write("\n## 7. 总评\n\n")
        f.write("结论：**%s**。\n\n\n" % ("全部通过" if all_ok else "REVIEW NEEDED"))
        if all_ok:
            f.write("其余项：拓扑、法线、UV、材质、星盘结构、地面接触均通过。081 笔记的间隙数字经复核全部准确，无需返工、无需更正。\n")
        else:
            f.write("待修项：\n\n")
            if not base_lathe["ok"]:
                f.write("1. 底座车削件：环高 %s、环半径 %s（设计 %s）；包围盒 %s（设计 %s）；三角面 %d 个、轴向位置 %s。修法：按 081 构建脚本的 BASE_PROFILE 调整底座轮廓；修完重跑本脚本复核到 PASS，重渲美观图与线框图。\n" % (
                    base_lathe["ring_distances"], base_lathe["ring_radii"],
                    base_lathe["design_radii"], base_lathe["range"],
                    base_lathe["expected"], base_lathe["tri_count"],
                    base_lathe["tri_axial_positions"]))
            if not all(v["ok"] for v in continents.values()):
                for ci in range(3):
                    cn = continents["Continent%d" % ci]
                    if not cn["ok"]:
                        f.write("2. Continent%d 大陆贴片：圆顶探出 %.4f（设计 %.4f）、边缘埋入 %.4f（设计 %.4f）、最大横向半径 %.4f（设计 %.3f）。修法：按 081 构建脚本的 CONTINENTS 参数调整贴片方向/半径/压扁；修完重跑本脚本复核到 PASS，重渲美观图与线框图。\n" % (
                            ci, cn["dome_protrudes"],
                            cn["dome_protrudes_design"], cn["rim_buried"],
                            cn["rim_buried_design"], cn["max_perp_radius"],
                            cn["max_perp_design"]))
            if not globe_ring["ok"]:
                for name, gr in sorted(globe_ring["rings"].items()):
                    if not gr["ok"]:
                        f.write("3. %s 与地球仪间隙：环内缘离球心 %.4f，间隙 %.4f（设计 %.4f）。修法：按 081 构建脚本的设计值调整环 major/minor 或地球仪半径；修完重跑本脚本复核到 PASS，重渲美观图与线框图。\n" % (
                            name, gr["inner_edge_distance"], gr["gap"],
                            gr["gap_design"]))
            if not ring_pairs["ok"]:
                f.write("4. 环与环：子午/托架中心线间距 %.4f（设计 %.4f）、管壁间隙 %.4f（设计 %.4f）；赤道/托架最近处 %.4f（设计 0.030）；赤道×黄道 %.4f、子午×黄道 %.4f、赤道×子午 %.4f（设计均为 0）。修法：按 081 构建脚本的设计值调整环 major/minor 或黄道倾角；修完重跑本脚本复核到 PASS，重渲美观图与线框图。\n" % (
                    ring_pairs["meridian_cradle_centreline_gap"],
                    ring_pairs["meridian_cradle_centreline_design"],
                    ring_pairs["meridian_cradle_tube_gap"],
                    ring_pairs["meridian_cradle_tube_gap_design"],
                    ring_pairs["equator_cradle_closest_centreline"],
                    ring_pairs["equator_ecliptic_min_centreline"],
                    ring_pairs["meridian_ecliptic_min_centreline"],
                    ring_pairs["equator_meridian_min_centreline"]))
            if not axis_socket["ok"]:
                f.write("5. 极轴插进短柱：极轴下端 z %.4f（设计 %.3f）、短柱顶 z %.4f（设计 %.3f）、重叠 %.4f（设计 %.4f）、短柱在该高度半径 %.4f（设计 %.4f）。修法：按 081 构建脚本的设计值调整极轴下端或短柱高度；修完重跑本脚本复核到 PASS，重渲美观图与线框图。\n" % (
                    axis_socket["axis_bottom_z"],
                    axis_socket["axis_bottom_design"],
                    axis_socket["stem_top_z"],
                    axis_socket["stem_top_design"],
                    axis_socket["socket_overlap"],
                    axis_socket["socket_overlap_design"],
                    axis_socket["stem_radius_at_axis_bottom"],
                    axis_socket["stem_radius_at_axis_bottom_design"]))
            if not axis_crossings["ok"]:
                for label, cr in axis_crossings["crossings"].items():
                    if not (cr["min_distance_to_ring_centreline"] < 0.001
                            and cr["covered_by_axis"]):
                        f.write("6. 极轴穿环 %s：环中心线过点 %s 最近距离 %.4f（设计 0），在极轴 z 范围 %s 内：%s。修法：按 081 构建脚本的设计值调整极轴长度或环半径；修完重跑本脚本复核到 PASS，重渲美观图与线框图。\n" % (
                            label, cr["point"],
                            cr["min_distance_to_ring_centreline"],
                            axis_crossings["axis_z_range"],
                            cr["covered_by_axis"]))
            if not posts_pivots["ok"]:
                for si in range(2):
                    pp = posts_pivots["posts"][si]
                    if not pp["ok"]:
                        f.write("7. CradlePost%d/枢轴球：立柱底 z %.4f（设计 %.3f）、埋入 %.4f（设计 %.4f）、顶 z %.4f（设计 %.3f）、顶半径 %.4f（设计 %.3f）；枢轴球中心 %s（设计 %s）、半径 %.4f（设计 %.3f）、探出环管 %.4f（设计 %.4f）。修法：按 081 构建脚本的设计值调整立柱或枢轴球；修完重跑本脚本复核到 PASS，重渲美观图与线框图。\n" % (
                            si, pp["post_bottom_z"],
                            pp["post_bottom_design"],
                            pp["post_embed_into_base"],
                            pp["post_embed_design"],
                            pp["post_top_z"], pp["post_top_design"],
                            pp["post_top_radius"],
                            pp["post_top_radius_design"],
                            pp["pivot_center"], pp["pivot_center_design"],
                            pp["pivot_radius"], pp["pivot_radius_design"],
                            pp["pivot_poke_out_of_tube"],
                            pp["pivot_poke_design"]))
            if not finial_pointer["ok"]:
                f.write("8. 顶球与指针：顶球中心 %s（设计 %s）、半径 %.4f（设计 %.3f）；指针底 z %.4f（设计 %.3f）、顶 z %.4f（设计 %.3f）、底环半径 %.4f（设计 %.3f）、底环顶点离顶球中心最远 %.4f（须 < 顶球半径 %.4f）。修法：按 081 构建脚本的设计值调整顶球或指针；修完重跑本脚本复核到 PASS，重渲美观图与线框图。\n" % (
                    finial_pointer["finial_center"],
                    finial_pointer["finial_center_design"],
                    finial_pointer["finial_radius"],
                    finial_pointer["finial_radius_design"],
                    finial_pointer["pointer_bottom_z"],
                    finial_pointer["pointer_bottom_design"],
                    finial_pointer["pointer_top_z"],
                    finial_pointer["pointer_top_design"],
                    finial_pointer["pointer_base_radius"],
                    finial_pointer["pointer_base_radius_design"],
                    finial_pointer["pointer_base_max_dist_from_finial_center"],
                    finial_pointer["finial_radius"]))


if __name__ == "__main__":
    main()
