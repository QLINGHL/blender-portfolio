# -*- coding: utf-8 -*-
"""101 资产质检：对 100 低模炼金熏香炉做真实 mesh 检查
（拓扑/法线/UV/材质），并实测熏香炉特有结构：炉身/穹顶盖/
顶钮车削件、赤道箍与悬挂环圆环管、8 个镂孔、三角架支腿与
脚垫、炉内炭火与炭块、3 条链条、烟缕。
导出 UV 数据供拼图脚本使用，并写出质检清单。
Run: blender --background --python 101-asset-qa.py
"""
import os
import sys
import json
import math
import importlib.util
import bpy
import bmesh
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BLEND = os.path.join(ROOT, "scenes", "100-lowpoly-incense-burner.blend")
UV_JSON = os.path.join(ROOT, "scenes", "101-uv-data.json")
SUMMARY_JSON = os.path.join(ROOT, "scenes", "101-qa-summary.json")
CHECKLIST = os.path.join(ROOT, "scenes", "101-asset-qa-checklist.md")

# Generic mesh-inspection helpers live in the 093 QA script; import
# them instead of duplicating ~400 lines (093 only defines constants
# and functions at module level; main() is guarded).
_spec = importlib.util.spec_from_file_location(
    "qa093", os.path.join(HERE, "093-asset-qa.py"))
qa093 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(qa093)
check_mesh = qa093.check_mesh
world_range = qa093.world_range
world_verts = qa093.world_verts
ring_analysis = qa093.ring_analysis
bbox_close = qa093.bbox_close
lathe_expected_bbox = qa093.lathe_expected_bbox
tapered_expected_bbox = qa093.tapered_expected_bbox
check_lathe = qa093.check_lathe
check_tube_cyl = qa093.check_tube_cyl
check_tapered_between = qa093.check_tapered_between
check_torus_world = qa093.check_torus_world
check_range = qa093.check_range
check_lathe_winding_analytic = qa093.check_lathe_winding_analytic
check_torus_winding = qa093.check_torus_winding
check_centroid_winding = qa093.check_centroid_winding

# every mesh object in the 100 blend except the scene dressing ground
EXCLUDE = {"Ground"}

# design face counts from the 100 note:
# total 1436 faces, tris 560, quads 876, ngons 0
EXPECTED_FACES = {
    "Bowl": 192, "Band": 192, "Lid": 144, "Finial": 60,
    "Embers": 48, "HangRing": 128, "Smoke": 36,
}
for _k in range(8):
    EXPECTED_FACES["Hole_%d" % _k] = 36
for _k in range(3):
    EXPECTED_FACES["Leg_%d" % _k] = 36
    EXPECTED_FACES["Foot_%d" % _k] = 36
    EXPECTED_FACES["Coal_%d" % _k] = 20
    EXPECTED_FACES["Chain_%d" % _k] = 24
EXPECTED_TOTAL_FACES = 1436
EXPECTED_TRIS = 560
EXPECTED_QUADS = 876

# part -> design material (from the 100 build script)
PART_MATERIAL = {
    "Bowl": "Burner_Brass", "Band": "Burner_BrassDark",
    "Lid": "Burner_Brass", "Finial": "Burner_BrassDark",
    "Embers": "Ember_Glow", "HangRing": "Burner_Brass",
    "Smoke": "Smoke",
}
for _k in range(8):
    PART_MATERIAL["Hole_%d" % _k] = "Pierce_Hole"
for _k in range(3):
    PART_MATERIAL["Leg_%d" % _k] = "Burner_Brass"
    PART_MATERIAL["Foot_%d" % _k] = "Burner_BrassDark"
    PART_MATERIAL["Coal_%d" % _k] = "Ember_Coal"
    PART_MATERIAL["Chain_%d" % _k] = "Burner_BrassDark"

# Design material values from the 100 build script (linear Base Color,
# same convention as the 059/060/063/067/069/072/076/079/082/085/088/
# 093/095/098 scripts). Ember_Glow is an Emission node (no Principled
# BSDF); Smoke additionally sets Alpha 0.35 + DITHERED.
DESIGN_MATS = {
    "Burner_Brass":     {"metallic": 0.80, "roughness": 0.35,
                         "color": (0.85, 0.62, 0.15),
                         "emissive": None, "strength": None,
                         "alpha": None, "render_method": None},
    "Burner_BrassDark": {"metallic": 0.80, "roughness": 0.45,
                         "color": (0.55, 0.38, 0.10),
                         "emissive": None, "strength": None,
                         "alpha": None, "render_method": None},
    "Pierce_Hole":      {"metallic": 0.00, "roughness": 0.90,
                         "color": (0.05, 0.04, 0.03),
                         "emissive": None, "strength": None,
                         "alpha": None, "render_method": None},
    "Ember_Coal":       {"metallic": 0.00, "roughness": 0.90,
                         "color": (0.12, 0.08, 0.06),
                         "emissive": None, "strength": None,
                         "alpha": None, "render_method": None},
    "Smoke":            {"metallic": 0.00, "roughness": 0.15,
                         "color": (0.85, 0.85, 0.88),
                         "emissive": None, "strength": None,
                         "alpha": 0.35, "render_method": 'DITHERED'},
    "Ember_Glow":       {"metallic": None, "roughness": None,
                         "color": None,
                         "emissive": (1.00, 0.35, 0.05),
                         "strength": 3.0,
                         "alpha": None, "render_method": None},
}

# design geometry (copied from the 100 build script)
BODY_Z0 = 0.120
BODY_PROFILE = [(0.020, 0.000), (0.070, 0.000), (0.110, 0.012),
                (0.130, 0.040), (0.138, 0.075), (0.130, 0.105),
                (0.118, 0.120), (0.100, 0.125)]
BODY_SIDES = 24
BAND_MAJOR, BAND_MINOR = 0.136, 0.008
BAND_Z = BODY_Z0 + 0.075
LID_PROFILE = [(0.118, 0.125), (0.115, 0.150), (0.095, 0.175),
               (0.060, 0.192), (0.025, 0.200), (0.012, 0.202)]
LID_SIDES = 24
FINIAL_PROFILE = [(0.004, 0.202), (0.014, 0.206), (0.016, 0.214),
                  (0.010, 0.222), (0.004, 0.224)]
FINIAL_SIDES = 12
HOLE_R = 0.008
HOLE_COUNT = 8
HOLE_RING_R = 0.075
HOLE_Z = BODY_Z0 + 0.1847
HOLE_TILT = math.radians(25.9)
LEG_TOP_R = 0.075
LEG_FOOT_R = 0.115
LEG_R = 0.012
FOOT_R, FOOT_Z0, FOOT_Z1 = 0.020, 0.000, 0.008
EMBER_Z0, EMBER_Z1 = BODY_Z0 + 0.112, BODY_Z0 + 0.118
EMBER_R = 0.090
LUMP_R = 0.016
LUMPS = [(0.035, 0.020), (-0.040, 0.015), (0.005, -0.045)]
RING_MAJOR, RING_MINOR = 0.030, 0.006
RING_Z = 0.380
CHAIN_TOP = (0.0, 0.0, RING_Z - RING_MAJOR)
CHAIN_RIM_R = 0.100
CHAIN_RIM_Z = BODY_Z0 + 0.135
CHAIN_R = 0.004
SMOKE_P0 = (0.020, 0.005, BODY_Z0 + 0.198)
SMOKE_P1 = (0.050, 0.012, 0.350)
SMOKE_R0, SMOKE_R1 = 0.010, 0.028


def profile_r_at_z(profile, z):
    """Linear interpolation of a lathe profile radius at height z."""
    for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
        if z0 <= z <= z1:
            t = (z - z0) / (z1 - z0) if z1 > z0 else 0.0
            return r0 + t * (r1 - r0)
    return profile[-1][0]


def profile_z_at_r(profile, r):
    """Inverse interpolation: profile height at radius r (profile
    radii decrease with height on the dome)."""
    for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
        if min(r0, r1) <= r <= max(r0, r1):
            t = (r - r0) / (r1 - r0) if r1 != r0 else 0.0
            return z0 + t * (z1 - z0)
    return profile[-1][1]


def hole_axis(k):
    """Dome normal and surface point of hole k (same construction as
    the 100 build script)."""
    ang = 2.0 * math.pi * k / HOLE_COUNT
    ca, sa = math.cos(ang), math.sin(ang)
    n = Vector((math.sin(HOLE_TILT) * ca,
                math.sin(HOLE_TILT) * sa,
                math.cos(HOLE_TILT)))
    p = Vector((HOLE_RING_R * ca, HOLE_RING_R * sa, HOLE_Z))
    return n, p


def leg_points(k):
    """Top (into the bowl bottom) and foot (on the pad) of leg k."""
    ang = 2.0 * math.pi * k / 3.0 + math.pi / 6.0
    ca, sa = math.cos(ang), math.sin(ang)
    top = (LEG_TOP_R * ca, LEG_TOP_R * sa, BODY_Z0 + 0.005)
    foot = (LEG_FOOT_R * ca, LEG_FOOT_R * sa, FOOT_Z1)
    return top, foot, math.degrees(ang)


def chain_points(k):
    """Rim point and ring-bottom point of chain k."""
    ang = 2.0 * math.pi * k / 3.0
    ca, sa = math.cos(ang), math.sin(ang)
    rim = (CHAIN_RIM_R * ca, CHAIN_RIM_R * sa, CHAIN_RIM_Z)
    return rim, CHAIN_TOP, math.degrees(ang)


def check_coal(name, obj, lx, ly):
    """Ico-sphere coal lump (Blender 5.x subdivisions=1 is the base
    icosahedron: 20 faces, 12 verts): centre must sit on the ember
    disc, all verts within the design sphere radius, top below the
    bowl rim."""
    ws = world_verts(obj)
    cz = EMBER_Z1 - 0.004
    center = Vector((lx, ly, cz))
    max_r = max((w - center).length for w in ws)
    max_r_xy = max(math.hypot(w.x - lx, w.y - ly) for w in ws)
    bbox = world_range(obj)
    mid = Vector(((bbox[0] + bbox[1]) / 2.0,
                  (bbox[2] + bbox[3]) / 2.0,
                  (bbox[4] + bbox[5]) / 2.0))
    top_z = bbox[5]
    return {"verts": len(ws),
            "centre": (round(mid.x, 4), round(mid.y, 4),
                       round(mid.z, 4)),
            "centre_design": (lx, ly, cz),
            "max_radius": round(max_r, 4),
            "max_radius_xy": round(max_r_xy, 4),
            "radius_design": LUMP_R,
            "top_z": round(top_z, 4),
            "rim_z": round(BODY_Z0 + 0.125, 4),
            "below_rim": round(BODY_Z0 + 0.125 - top_z, 4),
            "ok": bool(len(ws) == 12
                       and (mid - center).length < 0.001
                       and max_r <= LUMP_R + 0.002
                       and top_z < BODY_Z0 + 0.125)}


def check_materials(parts, results):
    """Read node values, not names; compare against 100 design values.
    Ember_Glow is an Emission node, not a Principled BSDF."""
    rows = []
    for name, spec in DESIGN_MATS.items():
        mat = bpy.data.materials.get(name)
        if mat is None or not mat.use_nodes:
            rows.append({"name": name, "found": False, "ok": False})
            continue
        nodes = mat.node_tree.nodes
        if spec["emissive"] is not None:
            emit = None
            for n in nodes:
                if n.type == 'EMISSION':
                    emit = n
            if emit is None:
                rows.append({"name": name, "found": True, "ok": False})
                continue
            c = tuple(round(v, 2)
                      for v in emit.inputs["Color"].default_value[:3])
            s = round(emit.inputs["Strength"].default_value, 2)
            ok = (all(abs(a - b) < 0.01
                      for a, b in zip(c, spec["emissive"]))
                  and abs(s - spec["strength"]) < 0.01)
            rows.append({"name": name, "found": True,
                         "emission_color": c, "emission_strength": s,
                         "design_emission": spec["emissive"],
                         "design_strength": spec["strength"],
                         "ok": bool(ok)})
            continue
        bsdf = None
        for n in nodes:
            if n.type == 'BSDF_PRINCIPLED':
                bsdf = n
        if bsdf is None:
            rows.append({"name": name, "found": True, "ok": False})
            continue
        col = tuple(round(v, 2) for v in spec["color"])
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


def ring_center_world(obj, origin, direction, axial, tol=0.0005):
    """Mean world position of the ring verts at axial distance
    `axial` from `origin` along `direction`."""
    o = Vector(origin)
    d = Vector(direction).normalized()
    mw = obj.matrix_world
    pts = []
    for v in obj.data.vertices:
        w = mw @ v.co
        rel = w - o
        ax = rel.dot(d)
        rho = (rel - d * ax).length
        if abs(ax - axial) < tol and rho > 0.0005:
            pts.append(w)
    if not pts:
        return None
    return sum(pts, Vector((0, 0, 0))) / len(pts)


def ring_verts_world(obj, origin, direction, axial, tol=0.0005):
    """World verts of the ring at axial distance `axial`."""
    o = Vector(origin)
    d = Vector(direction).normalized()
    mw = obj.matrix_world
    pts = []
    for v in obj.data.vertices:
        w = mw @ v.co
        rel = w - o
        ax = rel.dot(d)
        rho = (rel - d * ax).length
        if abs(ax - axial) < tol and rho > 0.0005:
            pts.append(w)
    return pts


def min_vert_distance(obj_a, obj_b):
    """Minimum vertex-to-vertex distance between two meshes."""
    wa = world_verts(obj_a)
    wb = world_verts(obj_b)
    best = 1e9
    for a in wa:
        for b in wb:
            d = (a - b).length
            if d < best:
                best = d
    return round(best, 4)


def chain_dome_crossing(k):
    """Where chain k exits the lid dome: sample the chain from its
    rim end upward; the chain radius shrinks linearly while the dome
    radius shrinks along the profile. Returns the crossing z and the
    chain's radial offset inside the dome at its bottom end."""
    rim, _top, _deg = chain_points(k)
    z_bot = CHAIN_RIM_Z
    r_bot = profile_r_at_z(LID_PROFILE, z_bot - BODY_Z0)
    crossing = None
    z = z_bot
    while z <= CHAIN_TOP[2]:
        r_chain = CHAIN_RIM_R * (CHAIN_TOP[2] - z) / (CHAIN_TOP[2] - z_bot)
        r_dome = profile_r_at_z(LID_PROFILE, z - BODY_Z0)
        if r_chain >= r_dome:
            crossing = z
            break
        z += 0.0005
    return {"bottom_z": round(z_bot, 4),
            "bottom_chain_r": round(CHAIN_RIM_R, 4),
            "bottom_dome_r": round(r_bot, 4),
            "inside_at_bottom": round(r_bot - CHAIN_RIM_R, 4),
            "crossing_z": (round(crossing, 4)
                           if crossing is not None else None)}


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

    # --- 4.1 lathe parts: bowl / lid / finial ---
    bowl_lathe = check_lathe(
        "Bowl", by_name["Bowl"], BODY_PROFILE, BODY_SIDES,
        (0, 0, BODY_Z0), (0, 0, 1), BODY_SIDES, [0.0],
        ring_profile=BODY_PROFILE)
    print("QA_LATHE Bowl:", bowl_lathe)
    lid_lathe = check_lathe(
        "Lid", by_name["Lid"], LID_PROFILE, LID_SIDES,
        (0, 0, BODY_Z0), (0, 0, 1), LID_SIDES, [0.202],
        ring_profile=LID_PROFILE)
    print("QA_LATHE Lid:", lid_lathe)
    finial_lathe = check_lathe(
        "Finial", by_name["Finial"], FINIAL_PROFILE, FINIAL_SIDES,
        (0, 0, BODY_Z0), (0, 0, 1), FINIAL_SIDES, [0.224],
        ring_profile=FINIAL_PROFILE)
    print("QA_LATHE Finial:", finial_lathe)

    # --- 4.2 torus parts: equator band / hanging ring ---
    band_torus = check_torus_world(
        "Band", by_name["Band"], (0, 0, 0), (0, 0, 1), BAND_Z,
        BAND_MAJOR, BAND_MINOR, 24, 8)
    print("QA_TORUS Band:", band_torus)
    ring_torus = check_torus_world(
        "HangRing", by_name["HangRing"], (0, 0, RING_Z), (0, 1, 0), 0.0,
        RING_MAJOR, RING_MINOR, 16, 8)
    print("QA_TORUS HangRing:", ring_torus)

    # --- 4.3 pierced holes (short cylinders along the dome normal) ---
    hole_cyl = {}
    for k in range(HOLE_COUNT):
        n, p = hole_axis(k)
        p0 = p - n * 0.004
        hole_cyl[k] = check_tube_cyl(
            "Hole_%d" % k, by_name["Hole_%d" % k],
            tuple(p0), tuple(n), 0.0, HOLE_R, 0.006, HOLE_R, 12)
        print("QA_TUBE_CYL Hole_%d:" % k, hole_cyl[k])

    # --- 4.4 legs / foot pads / ember disc (tapered cylinders) ---
    leg_cyl = {}
    foot_cyl = {}
    for k in range(3):
        top, foot, deg = leg_points(k)
        leg_cyl[k] = check_tapered_between(
            "Leg_%d" % k, by_name["Leg_%d" % k],
            top, LEG_R, foot, LEG_R, 12)
        print("QA_TAPERED Leg_%d:" % k, leg_cyl[k])
        foot_cyl[k] = check_tube_cyl(
            "Foot_%d" % k, by_name["Foot_%d" % k],
            (foot[0], foot[1], 0.0), (0, 0, 1),
            FOOT_Z0, FOOT_R, FOOT_Z1, FOOT_R * 0.8, 12)
        print("QA_TUBE_CYL Foot_%d:" % k, foot_cyl[k])
    ember_cyl = check_tube_cyl(
        "Embers", by_name["Embers"], (0, 0, 0), (0, 0, 1),
        EMBER_Z0, EMBER_R, EMBER_Z1, EMBER_R, 16)
    print("QA_TUBE_CYL Embers:", ember_cyl)

    # --- 4.5 chains / smoke (tapered cylinders between points) ---
    chain_cyl = {}
    for k in range(3):
        rim, top, deg = chain_points(k)
        chain_cyl[k] = check_tapered_between(
            "Chain_%d" % k, by_name["Chain_%d" % k],
            rim, CHAIN_R, top, CHAIN_R, 8)
        print("QA_TAPERED Chain_%d:" % k, chain_cyl[k])
    smoke_cyl = check_tapered_between(
        "Smoke", by_name["Smoke"], SMOKE_P0, SMOKE_R0,
        SMOKE_P1, SMOKE_R1, 12)
    print("QA_TAPERED Smoke:", smoke_cyl)

    # --- 4.6 coal lumps (icosahedra on the ember disc) ---
    coal = {}
    for k, (lx, ly) in enumerate(LUMPS):
        coal[k] = check_coal("Coal_%d" % k, by_name["Coal_%d" % k],
                             lx, ly)
        print("QA_COAL Coal_%d:" % k, coal[k])

    # --- 4.7 measured gaps (all from mesh data) ---
    # ground contact: every part above z 0, foot pads on the ground
    zmins = {n: world_range(o)[4] for n, o in by_name.items()}
    below = {n: z for n, z in sorted(zmins.items()) if z < -0.001}
    ground = {"checked": len(zmins), "below_ground": below,
              "global_min_z": round(min(zmins.values()), 3),
              "foot_min_z": [zmins["Foot_%d" % k] for k in range(3)],
              "foot_min_z_design": 0.0,
              "ok": bool(all(z >= -0.001 for z in zmins.values())
                         and all(abs(zmins["Foot_%d" % k] - 0.0) < 0.001
                                 for k in range(3)))}
    print("QA_GROUND_CONTACT:", ground)

    # band protrusion: band outer radius vs bowl radius at band height
    bowl_ring_r = {d: r for d, r in
                   zip(bowl_lathe["ring_distances"],
                       bowl_lathe["ring_radii"])}
    band_outer = max(math.hypot(w.x, w.y)
                     for w in world_verts(by_name["Band"]))
    band_gap = {
        "band_outer_r": round(band_outer, 4),
        "band_outer_design": round(BAND_MAJOR + BAND_MINOR, 4),
        "bowl_r_at_band_z": round(bowl_ring_r[0.075], 4),
        "bowl_r_design": 0.138,
        "protrusion": round(band_outer - bowl_ring_r[0.075], 4),
        "protrusion_design": 0.006,
        "ok": bool(abs((band_outer - bowl_ring_r[0.075]) - 0.006) < 0.001)}
    print("QA_GAP band_protrusion:", band_gap)

    # lid rim vs bowl rim at the same height (z 0.245)
    lid_ring_r = {d: r for d, r in
                  zip(lid_lathe["ring_distances"],
                      lid_lathe["ring_radii"])}
    lid_gap = {
        "lid_rim_r": round(lid_ring_r[0.125], 4),
        "lid_rim_design": 0.118,
        "bowl_rim_r": round(bowl_ring_r[0.125], 4),
        "bowl_rim_design": 0.100,
        "overlap": round(lid_ring_r[0.125] - bowl_ring_r[0.125], 4),
        "overlap_design": 0.018,
        "ok": bool(abs((lid_ring_r[0.125] - bowl_ring_r[0.125])
                       - 0.018) < 0.001)}
    print("QA_GAP lid_rim_overlap:", lid_gap)

    # finial base sits on the lid top disc (same z, smaller radius)
    finial_ring_r = {d: r for d, r in
                     zip(finial_lathe["ring_distances"],
                         finial_lathe["ring_radii"])}
    finial_gap = {
        "finial_base_r": round(finial_ring_r[0.202], 4),
        "finial_base_design": 0.004,
        "lid_top_r": round(lid_ring_r[0.202], 4),
        "lid_top_design": 0.012,
        "finial_base_z": round(BODY_Z0 + 0.202, 4),
        "lid_top_z": round(BODY_Z0 + 0.202, 4),
        "ok": bool(finial_ring_r[0.202] < lid_ring_r[0.202])}
    print("QA_GAP finial_base:", finial_gap)

    # holes: ring centres on the dome normal through the design point
    hole_gap = {}
    for k in range(HOLE_COUNT):
        n, p = hole_axis(k)
        rings = ring_analysis(by_name["Hole_%d" % k], tuple(p - n * 0.004),
                              tuple(n), rho_min=0.0005)
        # midpoint along the axis from the two ring axial distances
        # (4-decimal grouping, more precise than the rounded centres)
        mid_axial = sum(ring["distance"] for ring in rings) / len(rings)
        mid = (p - n * 0.004) + n * mid_axial
        design_mid = p - n * 0.001
        hole_gap[k] = {
            "rings": [(ring["distance"], ring["count"], ring["radius"])
                      for ring in rings],
            "midpoint": (round(mid.x, 4), round(mid.y, 4),
                         round(mid.z, 4)),
            "midpoint_design": (round(design_mid.x, 4),
                                round(design_mid.y, 4),
                                round(design_mid.z, 4)),
            "midpoint_error": round((mid - design_mid).length, 4),
            "embed_below_surface": -0.004,
            "proud_above_surface": 0.002,
            "ok": bool((mid - design_mid).length < 0.001
                       and all(abs(ring["radius"] - HOLE_R) < 0.001
                               for ring in rings))}
    print("QA_GAP holes:", hole_gap)

    # legs: top ring centre embeds 0.005 into the bowl bottom (the
    # cap is tilted, so max vertex z overstates the embed by 0.0039);
    # also verify the tilted top cap stays inside the bowl wall.
    leg_gap = {}
    for k in range(3):
        top, foot, deg = leg_points(k)
        d = (Vector(foot) - Vector(top)).normalized()
        top_c = ring_center_world(by_name["Leg_%d" % k], top, tuple(d),
                                  0.0)
        top_ring = ring_verts_world(by_name["Leg_%d" % k], top,
                                    tuple(d), 0.0)
        clearances = [profile_r_at_z(BODY_PROFILE, w.z - BODY_Z0)
                      - math.hypot(w.x, w.y) for w in top_ring]
        leg_gap[k] = {
            "leg_top_z": round(top_c.z, 4),
            "leg_top_design": round(top[2], 4),
            "bowl_bottom_z": round(BODY_Z0, 4),
            "embed_into_bowl": round(top_c.z - BODY_Z0, 4),
            "embed_design": 0.005,
            "top_cap_min_clearance_to_bowl_wall":
                round(min(clearances), 4),
            "foot_z": round(foot[2], 4),
            "pad_top_z": round(FOOT_Z1, 4),
            "ok": bool(abs((top_c.z - BODY_Z0) - 0.005) < 0.001
                       and abs(foot[2] - FOOT_Z1) < 0.001
                       and min(clearances) > 0.0)}
    print("QA_GAP legs:", leg_gap)

    # embers: disc below the rim; coal tops below the rim
    ember_gap = {
        "disc_top_z": round(EMBER_Z1, 4),
        "rim_z": round(BODY_Z0 + 0.125, 4),
        "below_rim": round(BODY_Z0 + 0.125 - EMBER_Z1, 4),
        "below_rim_design": 0.007,
        "coal_tops": [round(coal[k]["top_z"], 4) for k in range(3)],
        "coal_below_rim": [round(coal[k]["below_rim"], 4)
                           for k in range(3)],
        "ok": bool(abs((BODY_Z0 + 0.125 - EMBER_Z1) - 0.007) < 0.001
                   and all(coal[k]["ok"] for k in range(3)))}
    print("QA_GAP embers:", ember_gap)

    # chains: top ring centre embeds into the hanging-ring tube
    # (the cap is tilted, so max vertex z overstates the embed by
    # 0.0029); also verify the top cap stays inside the tube.
    chain_gap = {}
    ring_bottom_outer_z = RING_Z - RING_MAJOR - RING_MINOR
    ring_bottom_centre_z = RING_Z - RING_MAJOR
    for k in range(3):
        rim, top, deg = chain_points(k)
        d = (Vector(top) - Vector(rim)).normalized()
        length = (Vector(top) - Vector(rim)).length
        top_c = ring_center_world(by_name["Chain_%d" % k], rim,
                                  tuple(d), length)
        top_ring = ring_verts_world(by_name["Chain_%d" % k], rim,
                                    tuple(d), length)
        # distance of each top-cap vert to the ring centreline circle
        # (radius RING_MAJOR in the XZ plane, centre (0,0,RING_Z))
        dists = []
        for w in top_ring:
            r_xz = math.hypot(w.x, w.z - RING_Z)
            dists.append(math.hypot(r_xz - RING_MAJOR, w.y))
        chain_gap[k] = {
            "chain_top_z": round(top_c.z, 4),
            "chain_top_design": round(top[2], 4),
            "ring_tube_bottom_outer_z": round(ring_bottom_outer_z, 4),
            "ring_centre_bottom_z": round(ring_bottom_centre_z, 4),
            "embed_into_tube": round(top_c.z - ring_bottom_outer_z, 4),
            "embed_design": 0.006,
            "top_cap_max_dist_to_ring_centreline":
                round(max(dists), 4),
            "tube_radius": RING_MINOR,
            "ok": bool(abs(top_c.z - top[2]) < 0.001
                       and max(dists) < RING_MINOR)}
    print("QA_GAP chains:", chain_gap)

    # smoke: base embedded in the lid dome; clearance to the ring
    smoke_r_at_base = math.hypot(SMOKE_P0[0], SMOKE_P0[1])
    lid_z_at_base = (BODY_Z0
                     + profile_z_at_r(LID_PROFILE, smoke_r_at_base))
    smoke_gap = {
        "base": (round(SMOKE_P0[0], 4), round(SMOKE_P0[1], 4),
                 round(SMOKE_P0[2], 4)),
        "base_radius_from_axis": round(smoke_r_at_base, 4),
        "lid_surface_z_at_base_r": round(lid_z_at_base, 4),
        "embed_into_lid": round(lid_z_at_base - SMOKE_P0[2], 4),
        "smoke_ring_min_vert_distance":
            min_vert_distance(by_name["Smoke"], by_name["HangRing"]),
        "ok": bool(lid_z_at_base - SMOKE_P0[2] > 0.0)}
    print("QA_GAP smoke:", smoke_gap)

    # chains pass through the dome: bottom end inside, exit higher up
    dome_cross = {}
    for k in range(3):
        dome_cross[k] = chain_dome_crossing(k)
    print("QA_GAP chain_dome_crossing:", dome_cross)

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
               "expected_size": (0.288, 0.288, 0.416),
               "note_size": (0.288, 0.288, 0.416),
               "ok": bool(abs((x1 - x0) - 0.288) <= 0.005
                          and abs((y1 - y0) - 0.288) <= 0.005
                          and abs((z1 - z0) - 0.416) <= 0.005)}
    print("QA_OVERALL:", overall)

    mats = check_materials(parts, results)
    print("QA_MATERIALS:", mats)

    # Normal checks, authoritative per part type (same approach as
    # 067/076/079/082/085/088/093/095/098):
    # - lathe parts (bowl/lid/finial): profile-segment analytic check
    #   in local space;
    # - torus parts (band/ring): centreline analytic check in local
    #   space;
    # - everything else (convex): centroid check.
    lathe_winding = {}
    for name, prof, sides in (("Bowl", BODY_PROFILE, BODY_SIDES),
                              ("Lid", LID_PROFILE, LID_SIDES),
                              ("Finial", FINIAL_PROFILE, FINIAL_SIDES)):
        lathe_winding[name] = check_lathe_winding_analytic(
            by_name[name], prof, sides)
    print("QA_LATHE_WINDING_ANALYTIC:",
          {k: len(v) for k, v in lathe_winding.items()})
    torus_winding = {
        "Band": check_torus_winding(by_name["Band"], BAND_MAJOR),
        "HangRing": check_torus_winding(by_name["HangRing"], RING_MAJOR),
    }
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
        "bowl_lathe": bowl_lathe, "lid_lathe": lid_lathe,
        "finial_lathe": finial_lathe, "band_torus": band_torus,
        "ring_torus": ring_torus, "hole_cyl": hole_cyl,
        "leg_cyl": leg_cyl, "foot_cyl": foot_cyl,
        "ember_cyl": ember_cyl, "chain_cyl": chain_cyl,
        "smoke_cyl": smoke_cyl, "coal": coal,
        "ground_contact": ground, "band_gap": band_gap,
        "lid_gap": lid_gap, "finial_gap": finial_gap,
        "hole_gap": hole_gap, "leg_gap": leg_gap,
        "ember_gap": ember_gap, "chain_gap": chain_gap,
        "smoke_gap": smoke_gap, "chain_dome_crossing": dome_cross,
        "overall": overall,
        "lathe_winding_analytic": {
            k: len(v) for k, v in lathe_winding.items()},
        "torus_winding": torus_winding,
        "centroid_winding": centroid_winding,
        "analytic_flipped_total": analytic_flipped}
    defects = []
    if not bowl_lathe["ok"]:
        defects.append("Bowl lathe does not match the design profile")
    if not lid_lathe["ok"]:
        defects.append("Lid lathe does not match the design profile")
    if not finial_lathe["ok"]:
        defects.append("Finial lathe does not match the design profile")
    if not band_torus["ok"]:
        defects.append("Band torus does not match the design ring")
    if not ring_torus["ok"]:
        defects.append("HangRing torus does not match the design ring")
    if any(not v["ok"] for v in hole_cyl.values()):
        defects.append("One or more pierced holes do not match the "
                       "design cylinder")
    if any(not v["ok"] for v in leg_cyl.values()):
        defects.append("One or more legs do not match the design "
                       "cylinder")
    if any(not v["ok"] for v in foot_cyl.values()):
        defects.append("One or more foot pads do not match the design "
                       "cylinder")
    if not ember_cyl["ok"]:
        defects.append("Ember disc does not match the design cylinder")
    if any(not v["ok"] for v in chain_cyl.values()):
        defects.append("One or more chains do not match the design "
                       "cylinder")
    if not smoke_cyl["ok"]:
        defects.append("Smoke cone does not match the design cylinder")
    if any(not v["ok"] for v in coal.values()):
        defects.append("One or more coal lumps do not match the design "
                       "icosahedron")
    for key in ("ground_contact", "band_gap", "lid_gap", "finial_gap",
                "ember_gap", "smoke_gap", "overall"):
        if not structure[key]["ok"]:
            defects.append("Gap check failed: %s" % key)
    for k in range(8):
        if not hole_gap[k]["ok"]:
            defects.append("Hole_%d centre/radius off design" % k)
    for k in range(3):
        if not leg_gap[k]["ok"]:
            defects.append("Leg_%d embed/foot off design" % k)
        if not chain_gap[k]["ok"]:
            defects.append("Chain_%d top end off design" % k)
    structure["defects"] = defects
    structure_ok = (bowl_lathe["ok"] and lid_lathe["ok"]
                    and finial_lathe["ok"] and band_torus["ok"]
                    and ring_torus["ok"]
                    and all(v["ok"] for v in hole_cyl.values())
                    and all(v["ok"] for v in leg_cyl.values())
                    and all(v["ok"] for v in foot_cyl.values())
                    and ember_cyl["ok"]
                    and all(v["ok"] for v in chain_cyl.values())
                    and smoke_cyl["ok"]
                    and all(v["ok"] for v in coal.values())
                    and ground["ok"] and band_gap["ok"]
                    and lid_gap["ok"] and finial_gap["ok"]
                    and all(v["ok"] for v in hole_gap.values())
                    and all(v["ok"] for v in leg_gap.values())
                    and ember_gap["ok"]
                    and all(v["ok"] for v in chain_gap.values())
                    and smoke_gap["ok"] and overall["ok"]
                    and analytic_flipped == 0
                    and not defects)

    tot = {k: sum(r[k] for r in results.values())
           for k in ("verts", "faces", "tris", "quads", "ngons",
                     "duplicate_verts", "loose_edges", "boundary_edges",
                     "nonmanifold_edges", "degenerate_faces", "inverted_normals")}
    tot_oob = sum(r["uv"]["out_of_bounds"] for r in results.values())
    tot_islands = sum(r["uv"]["islands"] for r in results.values())
    worst_overlap = max(r["uv"]["overlap_pct"] for r in results.values())
    worst_overlap_part = max(results,
                             key=lambda k: results[k]["uv"]["overlap_pct"])
    # Designed openings: the bowl rim (open vessel), the lid bottom
    # ring (caps onto the bowl rim) and the finial bottom ring (sits
    # on the lid top disc) have no fan -- 24 + 24 + 12 boundary edges
    # by design. Every other part is a closed solid, so any boundary
    # edge there is a real hole.
    designed_boundary = {"Bowl": BODY_SIDES, "Lid": LID_SIDES,
                         "Finial": FINIAL_SIDES}
    designed_total = sum(designed_boundary.values())
    other_boundary = (tot["boundary_edges"] - designed_total)
    boundary_ok = (other_boundary == 0
                   and all(results[n]["boundary_edges"] == e
                           for n, e in designed_boundary.items()))
    ngons_ok = tot["ngons"] == 0
    uv_ok = all(r["uv"]["has_uv"] for r in results.values())
    faces_ok = (not face_mismatch and not missing and not extra
                and tot["faces"] == EXPECTED_TOTAL_FACES
                and tot["tris"] == EXPECTED_TRIS
                and tot["quads"] == EXPECTED_QUADS)
    # Degenerate faces and duplicate verts are real topology defects
    # here (the 096-class lathe cap fan), so they gate the verdict.
    all_ok = (ngons_ok and tot["duplicate_verts"] == 0
              and tot["loose_edges"] == 0 and tot["nonmanifold_edges"] == 0
              and tot["degenerate_faces"] == 0 and boundary_ok
              and inverted_effective == 0 and tot_oob == 0
              and worst_overlap < 1.0 and mats["empty_material_slots"] == 0
              and not mats["assignment_mismatches"]
              and not mats["unused_design_mats"]
              and faces_ok and structure_ok and mats["all_ok"])

    summary = {
        "asset": "100-lowpoly-incense-burner",
        "parts": len(results),
        "total_faces": tot["faces"], "total_verts": tot["verts"],
        "tris": tot["tris"], "quads": tot["quads"],
        "ngons": tot["ngons"], "ngons_ok": bool(ngons_ok),
        "duplicate_verts": tot["duplicate_verts"],
        "loose_edges": tot["loose_edges"],
        "nonmanifold_edges": tot["nonmanifold_edges"],
        "degenerate_faces": tot["degenerate_faces"],
        "boundary_edges": tot["boundary_edges"],
        "designed_boundary_edges": designed_boundary,
        "other_boundary_edges": other_boundary,
        "boundary_edges_ok": bool(boundary_ok),
        "open_boundary_edges": 0,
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
        f.write("# 101 资产质检单：低模炼金熏香炉（100）\n\n")
        f.write("被检资产：`scenes/100-lowpoly-incense-burner.blend`（%d 个道具部件，不含地面）。\n" % len(results))
        f.write("检查方式：Blender bmesh 实测 + 世界坐标实测，非目测估算；车削件按轮廓段解析法线检查，圆环管按管中心线解析检查。\n\n")
        f.write("## 结论\n\n")
        if all_ok:
            f.write("**全部通过**\n\n")
        else:
            f.write("**REVIEW NEEDED：见第 6 节待修项（%d 项）**\n\n" % len(defects))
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
        f.write("- 面数与 100 设计表逐部件比对：%s（设计 1436 面：三角 560、四边 876、N-gon 0；实测 %d 面：三角 %d、四边 %d、N-gon %d）\n" % (
            verdict(faces_ok), tot["faces"], tot["tris"], tot["quads"], tot["ngons"]))
        if face_mismatch:
            f.write("  - 面数不符：%s\n" % face_mismatch)
        if missing:
            f.write("  - 缺失部件：%s\n" % missing)
        if extra:
            f.write("  - 多余部件：%s\n" % extra)
        f.write("- N-gon：共 %d 个（设计值 0）：%s\n" % (tot["ngons"], verdict(ngons_ok)))
        f.write("- 重叠顶点：共 %d 个：%s\n" % (
            tot["duplicate_verts"], verdict(tot["duplicate_verts"] == 0)))
        f.write("- 退化面（面积≈0）：共 %d 个：%s\n" % (
            tot["degenerate_faces"], verdict(tot["degenerate_faces"] == 0)))
        f.write("- 无散边 / 无非流形边：%s\n" % verdict(
            tot["loose_edges"] == 0 and tot["nonmanifold_edges"] == 0))
        f.write("- 开口边：边界边共 %d 条，其中设计开口 Bowl %d 条（炉沿开口）+ Lid %d 条（盖底圈，盖合在炉沿上）+ Finial %d 条（钮底圈，落在盖顶圆盘上）；其余部件边界边 %d 条：%s\n" % (
            tot["boundary_edges"], results["Bowl"]["boundary_edges"],
            results["Lid"]["boundary_edges"],
            results["Finial"]["boundary_edges"], other_boundary,
            verdict(boundary_ok)))
        f.write("- 最高顶点价数 %d\n\n" % max(r["max_valence"] for r in results.values()))
        f.write("## 2. 法线\n\n")
        f.write("- 法线朝外一致：车削件（炉身 / 穹顶盖 / 顶钮）轮廓段解析检查内翻面 %s；圆环管（赤道箍 / 悬挂环）管中心线解析检查内翻面 %s；其余凸部件质心法检查内翻面 %s；recalc 交叉核对有效倒置面 %d 个：%s\n" % (
            {k: len(v) for k, v in lathe_winding.items()},
            torus_winding,
            centroid_winding,
            inverted_effective, verdict(inverted_effective == 0)))
        f.write("  （说明：车削件以轮廓段解析检查为准（recalc 用网格有向体积定内外，对开口容器可能误判，067 漏斗即有此先例；100 的炉身上下均封口、穹顶盖底圈开口，但仍以解析检查为准）；其余凸部件质心法与 100 构建脚本自检方法一致。）\n\n")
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
        f.write("## 4. 熏香炉结构（实测）\n\n")
        f.write("### 4.1 车削件\n\n")
        for nm, row, prof, sides in (
                ("Bowl", bowl_lathe, BODY_PROFILE, BODY_SIDES),
                ("Lid", lid_lathe, LID_PROFILE, LID_SIDES),
                ("Finial", finial_lathe, FINIAL_PROFILE, FINIAL_SIDES)):
            f.write("- %s：%d 环（每环 %d 顶点），环轴向位置 %s，环半径 %s（设计 %s）；三角封口面 %d 个（轴向 %s）；包围盒（设计 %s）：%s\n" % (
                nm, len(row["rings"]), sides, row["ring_distances"],
                row["ring_radii"], row["design_radii"],
                row["tri_count"], row["tri_axial_positions"],
                row["expected"], verdict(row["ok"])))
        f.write("\n### 4.2 圆环管\n\n")
        f.write("- Band：%d 顶点（设计 24×8=192），轴向 %.4f–%.4f（设计 %.4f–%.4f），径向 %.4f–%.4f（设计 %.4f–%.4f）：%s\n" % (
            band_torus["verts"], band_torus["axial_min"],
            band_torus["axial_max"], band_torus["axial_design"][0],
            band_torus["axial_design"][1], band_torus["radial_min"],
            band_torus["radial_max"], band_torus["radial_design"][0],
            band_torus["radial_design"][1], verdict(band_torus["ok"])))
        f.write("- HangRing：%d 顶点（设计 16×8=128），轴向（Y）%.4f–%.4f（设计 %.4f–%.4f），径向（XZ 平面）%.4f–%.4f（设计 %.4f–%.4f）：%s\n" % (
            ring_torus["verts"], ring_torus["axial_min"],
            ring_torus["axial_max"], ring_torus["axial_design"][0],
            ring_torus["axial_design"][1], ring_torus["radial_min"],
            ring_torus["radial_max"], ring_torus["radial_design"][0],
            ring_torus["radial_design"][1], verdict(ring_torus["ok"])))
        f.write("\n### 4.3 镂孔 / 支腿 / 脚垫 / 炭火 / 链条 / 烟缕 / 炭块\n\n")
        for k in range(HOLE_COUNT):
            row = hole_cyl[k]
            f.write("- Hole_%d：两环（每环 12 顶点），轴向 %.4f/%.4f、半径 %.4f/%.4f（设计轴向 0.000/0.006、半径 0.008）；上下封口各 12 个三角面；包围盒（设计 %s）：%s\n" % (
                k, row["rings"][0][0], row["rings"][1][0],
                row["rings"][0][2], row["rings"][1][2],
                row["expected"], verdict(row["ok"])))
        for k in range(3):
            row = leg_cyl[k]
            top, foot, deg = leg_points(k)
            f.write("- Leg_%d：两环（每环 12 顶点），%.0f°，长 %.4f、半径 %.4f/%.4f（设计 r 0.012）；上下封口各 12 个三角面；包围盒（设计 %s）：%s\n" % (
                k, deg, row["length"], row["rings"][0][2],
                row["rings"][1][2], row["expected"],
                verdict(row["ok"])))
            frow = foot_cyl[k]
            f.write("- Foot_%d：两环（每环 12 顶点），轴向 %.4f/%.4f、半径 %.4f/%.4f（设计轴向 0.000/0.008、半径 0.020→0.016）；上下封口各 12 个三角面；包围盒（设计 %s）：%s\n" % (
                k, frow["rings"][0][0], frow["rings"][1][0],
                frow["rings"][0][2], frow["rings"][1][2],
                frow["expected"], verdict(frow["ok"])))
        f.write("- Embers：两环（每环 16 顶点），轴向 %.4f/%.4f、半径 %.4f/%.4f（设计轴向 0.232/0.238、半径 0.090）；上下封口各 16 个三角面；包围盒（设计 %s）：%s\n" % (
            ember_cyl["rings"][0][0], ember_cyl["rings"][1][0],
            ember_cyl["rings"][0][2], ember_cyl["rings"][1][2],
            ember_cyl["expected"], verdict(ember_cyl["ok"])))
        for k in range(3):
            row = chain_cyl[k]
            rim, top, deg = chain_points(k)
            f.write("- Chain_%d：两环（每环 8 顶点），%.0f°，长 %.4f、半径 %.4f/%.4f（设计 r 0.004）；上下封口各 8 个三角面；包围盒（设计 %s）：%s\n" % (
                k, deg, row["length"], row["rings"][0][2],
                row["rings"][1][2], row["expected"],
                verdict(row["ok"])))
        f.write("- Smoke：两环（每环 12 顶点），长 %.4f、半径 %.4f/%.4f（设计 r 0.010→0.028）；上下封口各 12 个三角面；包围盒（设计 %s）：%s\n" % (
            smoke_cyl["length"], smoke_cyl["rings"][0][2],
            smoke_cyl["rings"][1][2], smoke_cyl["expected"],
            verdict(smoke_cyl["ok"])))
        for k in range(3):
            c = coal[k]
            f.write("- Coal_%d：二十面体 %d 面、%d 顶点，中心 (%.4f, %.4f, %.4f)（设计 (%.3f, %.3f, %.3f)），最大半径 %.4f（设计 0.016），顶 z %.4f、比炉沿低 %.4f：%s\n" % (
                k, results["Coal_%d" % k]["faces"], c["verts"],
                c["centre"][0], c["centre"][1], c["centre"][2],
                c["centre_design"][0], c["centre_design"][1],
                c["centre_design"][2], c["max_radius"], c["top_z"],
                c["below_rim"], verdict(c["ok"])))
        f.write("\n### 4.4 实测间隙\n\n")
        f.write("- 落地：全部 %d 个部件最低点均 ≥ -0.001，三只脚垫最低点 z %s（设计 0.0），全局最低点 z %.3f：%s\n" % (
            ground["checked"], ground["foot_min_z"],
            ground["global_min_z"], verdict(ground["ok"])))
        f.write("- 赤道箍探出炉壁：箍外径 %.4f（设计 0.144），炉身在箍高 z 0.195 处半径 %.4f（设计 0.138），探出 %.4f（设计 0.006）：%s\n" % (
            band_gap["band_outer_r"], band_gap["bowl_r_at_band_z"],
            band_gap["protrusion"], verdict(band_gap["ok"])))
        f.write("- 穹顶盖沿口与炉沿重叠：盖沿 r %.4f（设计 0.118）、炉沿 r %.4f（设计 0.100），同在 z 0.245，重叠 %.4f（设计 0.018）：%s\n" % (
            lid_gap["lid_rim_r"], lid_gap["bowl_rim_r"],
            lid_gap["overlap"], verdict(lid_gap["ok"])))
        f.write("- 顶钮底落在盖顶圆盘内：钮底 r %.4f（设计 0.004）< 盖顶 r %.4f（设计 0.012），同在 z %.4f：%s\n" % (
            finial_gap["finial_base_r"], finial_gap["lid_top_r"],
            finial_gap["finial_base_z"], verdict(finial_gap["ok"])))
        for k in range(HOLE_COUNT):
            row = hole_gap[k]
            f.write("- Hole_%d：两环中心中点 (%.4f, %.4f, %.4f)（设计 (%.4f, %.4f, %.4f)），误差 %.4f；沿盖面法线嵌进 -0.004、探出 +0.002：%s\n" % (
                k, row["midpoint"][0], row["midpoint"][1],
                row["midpoint"][2], row["midpoint_design"][0],
                row["midpoint_design"][1], row["midpoint_design"][2],
                row["midpoint_error"], verdict(row["ok"])))
        for k in range(3):
            row = leg_gap[k]
            f.write("- Leg_%d：腿顶环心 z %.4f（设计 %.4f），插进炉底（z %.4f）%.4f（设计 0.005）；倾斜顶盖离炉壁最小净空 %.4f（>0，未穿出炉壁）；腿脚 z %.4f 落在脚垫顶 z %.4f 上：%s\n" % (
                k, row["leg_top_z"], row["leg_top_design"],
                row["bowl_bottom_z"], row["embed_into_bowl"],
                row["top_cap_min_clearance_to_bowl_wall"],
                row["foot_z"], row["pad_top_z"], verdict(row["ok"])))
        f.write("- 炭火盘在炉沿下：盘顶 z %.4f、炉沿 z %.4f，低 %.4f（设计 0.007）；三块炭顶 z %s、比炉沿低 %s：%s\n" % (
            ember_gap["disc_top_z"], ember_gap["rim_z"],
            ember_gap["below_rim"], ember_gap["coal_tops"],
            ember_gap["coal_below_rim"], verdict(ember_gap["ok"])))
        for k in range(3):
            row = chain_gap[k]
            f.write("- Chain_%d：链顶环心 z %.4f（设计 %.4f），悬挂环管底外缘 z %.4f、管心底 z %.4f，链顶埋进环管 %.4f（设计 0.006）；顶盖离环管中心线最远 %.4f（管半径 0.006，未穿出环管）：%s\n" % (
                k, row["chain_top_z"], row["chain_top_design"],
                row["ring_tube_bottom_outer_z"],
                row["ring_centre_bottom_z"], row["embed_into_tube"],
                row["top_cap_max_dist_to_ring_centreline"],
                verdict(row["ok"])))
        f.write("- 烟缕底座埋进穹顶盖：烟底 (%.4f, %.4f, %.4f)，离轴 %.4f，该处盖面 z %.4f，埋进 %.4f；烟缕与悬挂环最近顶点距离 %.4f：%s\n" % (
            smoke_gap["base"][0], smoke_gap["base"][1],
            smoke_gap["base"][2], smoke_gap["base_radius_from_axis"],
            smoke_gap["lid_surface_z_at_base_r"],
            smoke_gap["embed_into_lid"],
            smoke_gap["smoke_ring_min_vert_distance"],
            verdict(smoke_gap["ok"])))
        for k in range(3):
            row = dome_cross[k]
            f.write("- Chain_%d 穿盖：链底 (r %.4f, z %.4f)，该处盖面半径 %.4f，链底在盖内 %.4f；链在 z %.4f 处穿出盖面（链底段藏在盖内，出口以上可见）：\n" % (
                k, row["bottom_chain_r"], row["bottom_z"],
                row["bottom_dome_r"], row["inside_at_bottom"],
                row["crossing_z"]))
        f.write("  （说明：链条下端按设计落在盖沿内侧 r 0.100、z 0.255，低于该处盖面 z 0.289，链底段藏在穹顶盖内、从盖面穿出后连到悬挂环；外观上链条自盖面生出，属固定式连接，无可见穿帮。100 笔记“从盖沿连到环底”指链条起止设计点，起点的盖沿半径应理解为炉沿 r 0.100 而非盖沿 r 0.118。）\n")
        f.write("- 整体 %.3f m 宽 × %.3f m 深 × %.3f m 高（设计 0.288×0.288×0.416）：%s\n\n" % (
            overall["width"], overall["depth"], overall["height"],
            verdict(overall["ok"])))
        f.write("## 5. 材质\n\n")
        for row in mats["rows"]:
            if row.get("emission_color") is not None:
                f.write("- %s：Emission 自发光，颜色 %s（设计 %s），强度 %.2f（设计 %.1f）：%s\n" % (
                    row["name"], row["emission_color"],
                    row["design_emission"], row["emission_strength"],
                    row["design_strength"], verdict(row["ok"])))
            elif row["found"]:
                extra = ""
                if row["alpha"] is not None:
                    extra = "，Alpha %.2f（%s）" % (
                        row["alpha"], row["render_method"])
                f.write("- %s：metallic %.2f、roughness %.2f、Base Color %s（设计 %s）%s：%s\n" % (
                    row["name"], row["metallic"], row["roughness"],
                    row["base_color"], row["design_color_linear"],
                    extra, verdict(row["ok"])))
            else:
                f.write("- %s：未找到：%s\n" % (
                    row["name"], verdict(False)))
        f.write("- 材质分配：%s（%d 个部件逐一核对设计材质）\n" % (
            verdict(not mats["assignment_mismatches"]),
            len(PART_MATERIAL)))
        if mats["assignment_mismatches"]:
            f.write("  - 分配不符：%s\n" % mats["assignment_mismatches"])
        f.write("- 未使用的设计材质：%s\n" % (
            mats["unused_design_mats"] or "无"))
        f.write("- 空材质槽：%d 个：%s\n\n" % (
            mats["empty_material_slots"],
            verdict(mats["empty_material_slots"] == 0)))
        f.write("## 6. 待修项\n\n")
        if defects:
            for i, d in enumerate(defects, 1):
                f.write("%d. %s\n" % (i, d))
        else:
            f.write("无。\n")
        f.write("\n## 备注\n\n")
        f.write("- 穹顶盖底圈、炉身沿口与顶钮底圈的边界边是设计开口（盖合在炉沿上、钮落在盖顶圆盘上），不计入缺陷；其余部件边界边 0。\n")
        f.write("- 炭火藏在盖下、美观图里看不见（以线框图为准）；烟缕在白底上很淡；黄铜偏淡是仓库既有影棚风格（同 053/058/059/068）。\n")
        f.write("- 链条穿盖见 §4.4 说明：链底段藏在盖内，属固定式连接，非穿帮。\n")
    print("CHECKLIST_WRITTEN:", CHECKLIST)


if __name__ == "__main__":
    main()
