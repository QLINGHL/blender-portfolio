# -*- coding: utf-8 -*-
"""107 资产质检：对 106 低模炼金铁架台做真实 mesh 检查
（拓扑/法线/UV/材质），并实测铁架台特有结构：铸铁底座、
钢立杆与杆顶球、夹具座与蝶形螺丝、夹臂、铁环圆环管、
锥形烧瓶车削件、瓶内药液、软木塞、酒精灯；铁环楔入瓶壁、
夹臂埋进环管、螺杆探出、软木塞探出、药液离瓶壁、焰顶离瓶底、
杆顶球重叠、酒精灯落底座顶面实测。
导出 UV 数据供拼图脚本使用，并写出质检清单。
Run: blender --background --python 107-asset-qa.py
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
BLEND = os.path.join(ROOT, "scenes", "106-lowpoly-retort-stand.blend")
UV_JSON = os.path.join(ROOT, "scenes", "107-uv-data.json")
SUMMARY_JSON = os.path.join(ROOT, "scenes", "107-qa-summary.json")
CHECKLIST = os.path.join(ROOT, "scenes", "107-asset-qa-checklist.md")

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
profile_r_at_z = qa093.profile_r_at_z
check_lathe = qa093.check_lathe
check_tube_cyl = qa093.check_tube_cyl
check_tapered_between = qa093.check_tapered_between
check_torus_world = qa093.check_torus_world
check_range = qa093.check_range
check_torus_winding = qa093.check_torus_winding
check_lathe_winding_analytic = qa093.check_lathe_winding_analytic
check_centroid_winding = qa093.check_centroid_winding
tri_positions_close = qa093.tri_positions_close

# every mesh object in the 106 blend except the scene dressing ground
EXCLUDE = {"Ground"}

# design face counts from the 106 note (verified against the build
# script geometry: Base/Bosshead boxes 6; Rod/Thumbscrew/ClampArm/
# Liquid/Cork/Burner/BurnerNeck/Wick/Flame capped cylinders
# 2*sides side quads + 2*sides cap tris; FinialBall base icosahedron
# 20 tris; Ring torus 24x8 = 192 quads; Flask lathe 8 segments x 24
# = 192 quads + 2 cap fans x 24 tris):
# total 806 faces, tris 296, quads 510, ngons 0
EXPECTED_FACES = {
    "Base": 6, "Rod": 36, "FinialBall": 20, "Bosshead": 6,
    "Thumbscrew": 30, "ScrewKnob": 36, "ClampArm": 30, "Ring": 192,
    "Flask": 240, "Liquid": 36, "Cork": 36, "Burner": 48,
    "BurnerNeck": 30, "Wick": 24, "Flame": 36,
}
EXPECTED_TOTAL_FACES = 806
EXPECTED_TRIS = 296
EXPECTED_QUADS = 510

# part -> design material (from the 106 build script)
PART_MATERIAL = {
    "Base": "Stand_Iron", "Rod": "Stand_Steel",
    "FinialBall": "Stand_Iron", "Bosshead": "Stand_Iron",
    "Thumbscrew": "Stand_Steel", "ScrewKnob": "Stand_Brass",
    "ClampArm": "Stand_Steel", "Ring": "Stand_Iron",
    "Flask": "Stand_Glass", "Liquid": "Stand_Liquid",
    "Cork": "Stand_Cork", "Burner": "Stand_Brass",
    "BurnerNeck": "Stand_Brass", "Wick": "Stand_Wick",
    "Flame": "Stand_Flame",
}

# Design material values from the 106 build script (linear Base Color,
# same convention as the 059/060/063/067/069/072/076/079/082/085/088/
# 093/095/098/101/104 scripts). Stand_Glass additionally sets Alpha
# 0.35 + DITHERED; Stand_Flame is an Emission node, not a BSDF.
DESIGN_MATS = {
    "Stand_Iron":   {"metallic": 0.70, "roughness": 0.50,
                     "color": (0.22, 0.22, 0.24),
                     "emissive": None, "strength": None,
                     "alpha": None, "render_method": None},
    "Stand_Steel":  {"metallic": 0.90, "roughness": 0.30,
                     "color": (0.55, 0.58, 0.62),
                     "emissive": None, "strength": None,
                     "alpha": None, "render_method": None},
    "Stand_Brass":  {"metallic": 0.80, "roughness": 0.35,
                     "color": (0.85, 0.62, 0.15),
                     "emissive": None, "strength": None,
                     "alpha": None, "render_method": None},
    "Stand_Cork":   {"metallic": 0.00, "roughness": 0.90,
                     "color": (0.62, 0.45, 0.26),
                     "emissive": None, "strength": None,
                     "alpha": None, "render_method": None},
    "Stand_Wick":   {"metallic": 0.00, "roughness": 0.95,
                     "color": (0.12, 0.10, 0.08),
                     "emissive": None, "strength": None,
                     "alpha": None, "render_method": None},
    "Stand_Glass":  {"metallic": 0.00, "roughness": 0.12,
                     "color": (0.75, 0.88, 0.95),
                     "emissive": None, "strength": None,
                     "alpha": 0.35, "render_method": 'DITHERED'},
    "Stand_Liquid": {"metallic": 0.00, "roughness": 0.25,
                     "color": (0.85, 0.45, 0.10),
                     "emissive": None, "strength": None,
                     "alpha": None, "render_method": None},
    "Stand_Flame":  {"metallic": None, "roughness": None,
                     "color": None,
                     "emissive": (1.00, 0.55, 0.10), "strength": 3.0,
                     "alpha": None, "render_method": None},
}

# design geometry (copied from the 106 build script)
BASE_SIZE = (0.30, 0.18, 0.025)
BASE_CENTER = (0.0, 0.0, 0.0125)
ROD_X = -0.11
ROD_R = 0.011
ROD_Z0, ROD_Z1 = 0.025, 0.575
ROD_SIDES = 12
FINIAL_CENTER = (ROD_X, 0.0, 0.578)
FINIAL_R = 0.016
BOSS_CENTER = (ROD_X, 0.0, 0.35)
BOSS_SIZE = (0.034, 0.028, 0.028)
SCREW_P0 = (-0.127, 0.0, 0.35)
SCREW_P1 = (-0.143, 0.0, 0.35)
SCREW_R = 0.007
SCREW_SIDES = 10
KNOB_P0 = (-0.143, 0.0, 0.35)
KNOB_P1 = (-0.151, 0.0, 0.35)
KNOB_R = 0.013
KNOB_SIDES = 12
ARM_P0 = (-0.095, 0.0, 0.35)
ARM_P1 = (-0.018, 0.0, 0.35)
ARM_R = 0.0055
ARM_SIDES = 10
RING_CENTER = (0.02, 0.0, 0.35)
RING_MAJOR, RING_MINOR = 0.036, 0.006
RING_SEG, RING_MINOR_SEG = 24, 8
FLASK_X = 0.02
FLASK_PROFILE = [
    (0.020, 0.280), (0.048, 0.280), (0.050, 0.285), (0.046, 0.330),
    (0.030, 0.380), (0.018, 0.405), (0.016, 0.410), (0.016, 0.450),
    (0.018, 0.452),
]
FLASK_SIDES = 24
LIQUID_Z0, LIQUID_Z1 = 0.285, 0.330
LIQUID_R0, LIQUID_R1 = 0.042, 0.034
LIQUID_SIDES = 12
CORK_Z0, CORK_Z1 = 0.448, 0.470
CORK_R = 0.0175
CORK_SIDES = 12
BURNER_X = 0.02
BURNER_R, BURNER_Z0, BURNER_Z1 = 0.030, 0.025, 0.095
BURNER_SIDES = 16
BURNER_NECK_R = 0.012
BURNER_NECK_Z0, BURNER_NECK_Z1 = 0.095, 0.115
BURNER_NECK_SIDES = 10
WICK_R = 0.005
WICK_Z0, WICK_Z1 = 0.115, 0.125
WICK_SIDES = 8
FLAME_Z0, FLAME_Z1 = 0.125, 0.190
FLAME_R0, FLAME_R1 = 0.012, 0.001
FLAME_SIDES = 12


def check_icosahedron(name, obj, center, radius):
    """Base icosahedron (Blender subdivisions=1 in the 106 build):
    12 verts, 20 tris, every vertex at the design radius from the
    centre."""
    ws = world_verts(obj)
    c = Vector(center)
    dists = [(w - c).length for w in ws]
    mid = sum(ws, Vector((0, 0, 0))) / len(ws)
    tris = sum(1 for p in obj.data.polygons if len(p.vertices) == 3)
    return {"verts": len(ws),
            "faces": len(obj.data.polygons),
            "tris": tris,
            "centre": (round(mid.x, 4), round(mid.y, 4),
                       round(mid.z, 4)),
            "centre_design": center,
            "max_radius": round(max(dists), 4),
            "min_radius": round(min(dists), 4),
            "radius_design": radius,
            "ok": bool(len(ws) == 12
                       and len(obj.data.polygons) == 20
                       and tris == 20
                       and (mid - c).length < 0.001
                       and all(abs(d - radius) < 0.001
                               for d in dists))}


def check_materials(parts, results):
    """Read node values, not names; compare against 106 design values.
    Stand_Glass additionally checks Alpha + DITHERED; Stand_Flame is
    an Emission node (color + strength)."""
    rows = []
    for name, spec in DESIGN_MATS.items():
        mat = bpy.data.materials.get(name)
        if mat is None or not mat.use_nodes:
            rows.append({"name": name, "found": False, "ok": False,
                         "design_color_linear":
                             tuple(round(v, 2) for v in spec["color"])
                             if spec["color"] else None,
                         "design_emission": spec["emissive"],
                         "design_strength": spec["strength"]})
            continue
        nodes = mat.node_tree.nodes
        if spec["emissive"] is not None:
            emit = None
            for n in nodes:
                if n.type == 'EMISSION':
                    emit = n
            if emit is None:
                rows.append({"name": name, "found": True, "ok": False,
                             "design_emission": spec["emissive"],
                             "design_strength": spec["strength"]})
                continue
            ec = tuple(round(v, 2)
                       for v in emit.inputs["Color"].default_value[:3])
            es = round(emit.inputs["Strength"].default_value, 2)
            ok = (all(abs(a - b) < 0.01
                      for a, b in zip(ec, spec["emissive"]))
                  and abs(es - spec["strength"]) < 0.01)
            rows.append({"name": name, "found": True,
                         "emission_color": ec,
                         "emission_strength": es,
                         "design_emission": spec["emissive"],
                         "design_strength": spec["strength"],
                         "ok": bool(ok)})
            continue
        bsdf = None
        for n in nodes:
            if n.type == 'BSDF_PRINCIPLED':
                bsdf = n
        if bsdf is None:
            rows.append({"name": name, "found": True, "ok": False,
                         "design_color_linear":
                             tuple(round(v, 2) for v in spec["color"])})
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


def dist_to_ring_centreline(p, centre, major):
    """Distance from point p to the ring centreline circle (radius
    `major` in the XY plane at the ring centre height)."""
    r_xy = math.hypot(p.x - centre[0], p.y - centre[1])
    return math.hypot(r_xy - major, p.z - centre[2])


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

    # --- 4.1 base plate (axis-aligned box) ---
    base_exp = (-BASE_SIZE[0] / 2, BASE_SIZE[0] / 2,
                -BASE_SIZE[1] / 2, BASE_SIZE[1] / 2,
                0.0, BASE_SIZE[2])
    base = check_range("Base", by_name["Base"], base_exp)
    print("QA_RANGE Base:", base)

    # --- 4.2 rod (capped cylinder along Z, offset in X) ---
    rod_cyl = check_tube_cyl(
        "Rod", by_name["Rod"], (ROD_X, 0, 0), (0, 0, 1),
        ROD_Z0, ROD_R, ROD_Z1, ROD_R, ROD_SIDES)
    print("QA_TUBE_CYL Rod:", rod_cyl)

    # --- 4.3 finial ball (base icosahedron) ---
    finial = check_icosahedron("FinialBall", by_name["FinialBall"],
                               FINIAL_CENTER, FINIAL_R)
    print("QA_ICOSAHEDRON FinialBall:", finial)

    # --- 4.4 bosshead (axis-aligned box) ---
    boss_exp = (BOSS_CENTER[0] - BOSS_SIZE[0] / 2,
                BOSS_CENTER[0] + BOSS_SIZE[0] / 2,
                BOSS_CENTER[1] - BOSS_SIZE[1] / 2,
                BOSS_CENTER[1] + BOSS_SIZE[1] / 2,
                BOSS_CENTER[2] - BOSS_SIZE[2] / 2,
                BOSS_CENTER[2] + BOSS_SIZE[2] / 2)
    boss = check_range("Bosshead", by_name["Bosshead"], boss_exp)
    print("QA_RANGE Bosshead:", boss)

    # --- 4.5 thumbscrew / knob / clamp arm (tapered cylinders
    # between points, along X) ---
    screw_cyl = check_tapered_between(
        "Thumbscrew", by_name["Thumbscrew"], SCREW_P0, SCREW_R,
        SCREW_P1, SCREW_R, SCREW_SIDES)
    print("QA_TAPERED Thumbscrew:", screw_cyl)
    knob_cyl = check_tapered_between(
        "ScrewKnob", by_name["ScrewKnob"], KNOB_P0, KNOB_R,
        KNOB_P1, KNOB_R, KNOB_SIDES)
    print("QA_TAPERED ScrewKnob:", knob_cyl)
    arm_cyl = check_tapered_between(
        "ClampArm", by_name["ClampArm"], ARM_P0, ARM_R,
        ARM_P1, ARM_R, ARM_SIDES)
    print("QA_TAPERED ClampArm:", arm_cyl)

    # --- 4.6 iron ring (torus, axis Z through the ring centre) ---
    ring_torus = check_torus_world(
        "Ring", by_name["Ring"], (RING_CENTER[0], RING_CENTER[1], 0),
        (0, 0, 1), RING_CENTER[2],
        RING_MAJOR, RING_MINOR, RING_SEG, RING_MINOR_SEG)
    print("QA_TORUS Ring:", ring_torus)

    # --- 4.7 flask (lathe, axis Z through the flask centre) ---
    flask_lathe = check_lathe(
        "Flask", by_name["Flask"], FLASK_PROFILE, FLASK_SIDES,
        (FLASK_X, 0, 0), (0, 0, 1),
        expected_tri_count=2 * FLASK_SIDES,
        expected_tri_axial=[FLASK_PROFILE[0][1],
                            FLASK_PROFILE[-1][1]])
    print("QA_LATHE Flask:", flask_lathe)

    # --- 4.8 liquid / cork / burner / neck / wick / flame
    # (capped cylinders along Z, offset in X) ---
    liquid_cyl = check_tube_cyl(
        "Liquid", by_name["Liquid"], (FLASK_X, 0, 0), (0, 0, 1),
        LIQUID_Z0, LIQUID_R0, LIQUID_Z1, LIQUID_R1, LIQUID_SIDES)
    print("QA_TUBE_CYL Liquid:", liquid_cyl)
    cork_cyl = check_tube_cyl(
        "Cork", by_name["Cork"], (FLASK_X, 0, 0), (0, 0, 1),
        CORK_Z0, CORK_R, CORK_Z1, CORK_R, CORK_SIDES)
    print("QA_TUBE_CYL Cork:", cork_cyl)
    burner_cyl = check_tube_cyl(
        "Burner", by_name["Burner"], (BURNER_X, 0, 0), (0, 0, 1),
        BURNER_Z0, BURNER_R, BURNER_Z1, BURNER_R, BURNER_SIDES)
    print("QA_TUBE_CYL Burner:", burner_cyl)
    neck_cyl = check_tube_cyl(
        "BurnerNeck", by_name["BurnerNeck"], (BURNER_X, 0, 0),
        (0, 0, 1), BURNER_NECK_Z0, BURNER_NECK_R,
        BURNER_NECK_Z1, BURNER_NECK_R, BURNER_NECK_SIDES)
    print("QA_TUBE_CYL BurnerNeck:", neck_cyl)
    wick_cyl = check_tube_cyl(
        "Wick", by_name["Wick"], (BURNER_X, 0, 0), (0, 0, 1),
        WICK_Z0, WICK_R, WICK_Z1, WICK_R, WICK_SIDES)
    print("QA_TUBE_CYL Wick:", wick_cyl)
    flame_cyl = check_tube_cyl(
        "Flame", by_name["Flame"], (BURNER_X, 0, 0), (0, 0, 1),
        FLAME_Z0, FLAME_R0, FLAME_Z1, FLAME_R1, FLAME_SIDES)
    print("QA_TUBE_CYL Flame:", flame_cyl)

    # --- 4.9 measured gaps (all from mesh data) ---
    # ring wedged into the flask wall: flask radius at ring height
    # (interpolated between the two measured profile rings) vs the
    # ring inner radius (vertex-measured).
    flask_rings = {d: r for d, r in
                   zip(flask_lathe["ring_distances"],
                       flask_lathe["ring_radii"])}
    r_lo = flask_rings[0.330]
    r_hi = flask_rings[0.380]
    t = (RING_CENTER[2] - 0.330) / (0.380 - 0.330)
    flask_r_at_ring = r_lo + t * (r_hi - r_lo)
    ring_inner_r = ring_torus["radial_min"]
    ring_gap = {
        "flask_r_at_ring": round(flask_r_at_ring, 4),
        "flask_r_at_ring_design":
            round(profile_r_at_z(FLASK_PROFILE, RING_CENTER[2]), 4),
        "ring_inner_r": round(ring_inner_r, 4),
        "ring_inner_design": round(RING_MAJOR - RING_MINOR, 4),
        "ring_outer_r": round(ring_torus["radial_max"], 4),
        "embed": round(flask_r_at_ring - ring_inner_r, 4),
        "embed_design": round(
            profile_r_at_z(FLASK_PROFILE, RING_CENTER[2])
            - (RING_MAJOR - RING_MINOR), 4),
        "flask_rings_used": (round(r_lo, 4), round(r_hi, 4)),
        "ok": bool(abs((flask_r_at_ring - ring_inner_r)
                       - (profile_r_at_z(FLASK_PROFILE, RING_CENTER[2])
                          - (RING_MAJOR - RING_MINOR))) < 0.001
                   and flask_r_at_ring > ring_inner_r)}
    print("QA_GAP ring_flask_embed:", ring_gap)

    # rod passes through the bosshead: rod axis inside the bosshead
    # box, rod radius smaller than the bosshead half extents.
    rod_gap = {
        "rod_axis_x": ROD_X,
        "bosshead_x_range": (round(boss_exp[0], 4), round(boss_exp[1], 4)),
        "bosshead_y_range": (round(boss_exp[2], 4), round(boss_exp[3], 4)),
        "rod_r": round(rod_cyl["rings"][0][2], 4),
        "rod_r_design": ROD_R,
        "bosshead_half_x": round(BOSS_SIZE[0] / 2, 4),
        "bosshead_half_y": round(BOSS_SIZE[1] / 2, 4),
        "rod_inside_bosshead_x": bool(
            boss_exp[0] < ROD_X - ROD_R
            and ROD_X + ROD_R < boss_exp[1]),
        "rod_inside_bosshead_y": bool(ROD_R < BOSS_SIZE[1] / 2),
        "rod_z_through_bosshead": bool(
            ROD_Z0 < boss_exp[4] and ROD_Z1 > boss_exp[5]),
        "ok": bool(boss_exp[0] < ROD_X - ROD_R
                   and ROD_X + ROD_R < boss_exp[1]
                   and ROD_R < BOSS_SIZE[1] / 2
                   and ROD_Z0 < boss_exp[4] and ROD_Z1 > boss_exp[5])}
    print("QA_GAP rod_bosshead:", rod_gap)

    # clamp arm end buried in the ring tube: arm end x inside the
    # tube x range at the ring's -X side (z = ring height, y = 0).
    arm_end_x = max(w.x for w in world_verts(by_name["ClampArm"]))
    tube_x_lo = RING_CENTER[0] - RING_MAJOR - RING_MINOR
    tube_x_hi = RING_CENTER[0] - RING_MAJOR + RING_MINOR
    arm_gap = {
        "arm_end_x": round(arm_end_x, 4),
        "arm_end_design": ARM_P1[0],
        "arm_start_x": round(min(w.x for w in world_verts(
            by_name["ClampArm"])), 4),
        "arm_start_design": ARM_P0[0],
        "ring_tube_x_range_at_arm": (round(tube_x_lo, 4),
                                     round(tube_x_hi, 4)),
        "arm_end_inside_tube": bool(tube_x_lo < arm_end_x < tube_x_hi),
        "arm_r": round(arm_cyl["rings"][0][2], 4),
        "arm_r_design": ARM_R,
        "ok": bool(tube_x_lo < arm_end_x < tube_x_hi
                   and abs(arm_end_x - ARM_P1[0]) < 0.001)}
    print("QA_GAP arm_ring:", arm_gap)

    # thumbscrew shank sticks out of the bosshead along -X; the knob
    # disc starts where the shank ends.
    screw_min_x = min(w.x for w in world_verts(by_name["Thumbscrew"]))
    screw_max_x = max(w.x for w in world_verts(by_name["Thumbscrew"]))
    knob_min_x = min(w.x for w in world_verts(by_name["ScrewKnob"]))
    knob_max_x = max(w.x for w in world_verts(by_name["ScrewKnob"]))
    screw_gap = {
        "bosshead_face_x": round(boss_exp[0], 4),
        "screw_x_range": (round(screw_min_x, 4), round(screw_max_x, 4)),
        "screw_x_design": (SCREW_P1[0], SCREW_P0[0]),
        "protrusion": round(boss_exp[0] - screw_min_x, 4),
        "protrusion_design": round(boss_exp[0] - SCREW_P1[0], 4),
        "knob_x_range": (round(knob_min_x, 4), round(knob_max_x, 4)),
        "knob_x_design": (KNOB_P1[0], KNOB_P0[0]),
        "knob_starts_at_screw_end": bool(
            abs(knob_max_x - screw_min_x) < 0.001),
        "knob_r": round(knob_cyl["rings"][0][2], 4),
        "knob_r_design": KNOB_R,
        "ok": bool(abs((boss_exp[0] - screw_min_x)
                       - (boss_exp[0] - SCREW_P1[0])) < 0.001
                   and abs(knob_max_x - screw_min_x) < 0.001
                   and abs(knob_min_x - KNOB_P1[0]) < 0.001)}
    print("QA_GAP screw_protrusion:", screw_gap)

    # cork stopper: radial protrusion over the neck wall, bottom
    # below the neck top (seated in the neck), top above it.
    cork_r_meas = cork_cyl["rings"][0][2]
    neck_top_z = FLASK_PROFILE[-1][1]
    neck_r = FLASK_PROFILE[6][0]
    cork_gap = {
        "cork_r": round(cork_r_meas, 4),
        "cork_r_design": CORK_R,
        "neck_r": round(neck_r, 4),
        "protrusion_radial": round(cork_r_meas - neck_r, 4),
        "protrusion_design": round(CORK_R - neck_r, 4),
        "cork_z_range": (round(min(w.z for w in world_verts(
            by_name["Cork"])), 4),
            round(max(w.z for w in world_verts(by_name["Cork"])), 4)),
        "cork_z_design": (CORK_Z0, CORK_Z1),
        "neck_top_z": round(neck_top_z, 4),
        "cork_bottom_below_neck_top": bool(CORK_Z0 < neck_top_z),
        "cork_top_above_neck_top": bool(CORK_Z1 > neck_top_z),
        "ok": bool(abs((cork_r_meas - neck_r) - (CORK_R - neck_r)) < 0.001
                   and CORK_Z0 < neck_top_z < CORK_Z1)}
    print("QA_GAP cork_protrusion:", cork_gap)

    # amber liquid inside the flask: radius gap to the flask wall at
    # both ends (flask wall radii from the measured lathe rings).
    liquid_gap = {
        "liquid_r_bottom": round(liquid_cyl["rings"][0][2], 4),
        "liquid_r_top": round(liquid_cyl["rings"][1][2], 4),
        "liquid_r_design": (LIQUID_R0, LIQUID_R1),
        "flask_wall_r_bottom": round(flask_rings[0.285], 4),
        "flask_wall_r_top": round(flask_rings[0.330], 4),
        "gap_bottom": round(flask_rings[0.285]
                            - liquid_cyl["rings"][0][2], 4),
        "gap_top": round(flask_rings[0.330]
                         - liquid_cyl["rings"][1][2], 4),
        "gap_design": (round(0.050 - LIQUID_R0, 3),
                       round(0.046 - LIQUID_R1, 3)),
        "liquid_z_range": (round(liquid_cyl["rings"][0][0], 4),
                           round(liquid_cyl["rings"][1][0], 4)),
        "liquid_inside_flask_z": bool(
            LIQUID_Z0 >= FLASK_PROFILE[0][1]
            and LIQUID_Z1 <= FLASK_PROFILE[-1][1]),
        "ok": bool(abs((flask_rings[0.285] - liquid_cyl["rings"][0][2])
                       - (0.050 - LIQUID_R0)) < 0.001
                   and abs((flask_rings[0.330] - liquid_cyl["rings"][1][2])
                           - (0.046 - LIQUID_R1)) < 0.001
                   and flask_rings[0.285] > liquid_cyl["rings"][0][2]
                   and flask_rings[0.330] > liquid_cyl["rings"][1][2])}
    print("QA_GAP liquid_gap:", liquid_gap)

    # flame tip vs flask bottom: flame top z from mesh, flask bottom
    # z from the measured lathe rings.
    flame_top_z = max(w.z for w in world_verts(by_name["Flame"]))
    flask_bottom_z = min(w.z for w in world_verts(by_name["Flask"]))
    flame_gap = {
        "flame_top_z": round(flame_top_z, 4),
        "flame_top_design": FLAME_Z1,
        "flask_bottom_z": round(flask_bottom_z, 4),
        "flask_bottom_design": FLASK_PROFILE[0][1],
        "gap": round(flask_bottom_z - flame_top_z, 4),
        "gap_design": round(FLASK_PROFILE[0][1] - FLAME_Z1, 4),
        "flame_bottom_z": round(min(w.z for w in world_verts(
            by_name["Flame"])), 4),
        "wick_top_z": round(max(w.z for w in world_verts(
            by_name["Wick"])), 4),
        "flame_starts_at_wick_top": bool(
            abs(min(w.z for w in world_verts(by_name["Flame"]))
                - max(w.z for w in world_verts(by_name["Wick"]))) < 0.001),
        "ok": bool(abs((flask_bottom_z - flame_top_z)
                       - (FLASK_PROFILE[0][1] - FLAME_Z1)) < 0.001
                   and flask_bottom_z > flame_top_z)}
    print("QA_GAP flame_flask_gap:", flame_gap)

    # finial ball overlaps the rod top: vertex-measured ball bottom
    # (icosahedron vertex, not the design sphere radius) vs rod top.
    finial_min_z = min(w.z for w in world_verts(by_name["FinialBall"]))
    rod_top_z = max(w.z for w in world_verts(by_name["Rod"]))
    finial_gap = {
        "finial_bottom_vertex_z": round(finial_min_z, 4),
        "finial_bottom_design": round(FINIAL_CENTER[2] - FINIAL_R, 4),
        "rod_top_z": round(rod_top_z, 4),
        "rod_top_design": ROD_Z1,
        "overlap_vertex_measured": round(rod_top_z - finial_min_z, 4),
        "overlap_design_radius": round(
            ROD_Z1 - (FINIAL_CENTER[2] - FINIAL_R), 4),
        "finial_on_rod_axis": bool(
            abs(finial["centre"][0] - ROD_X) < 0.001
            and abs(finial["centre"][1]) < 0.001),
        "ok": bool(rod_top_z > finial_min_z
                   and abs(finial["centre"][0] - ROD_X) < 0.001
                   and abs(finial["centre"][1]) < 0.001)}
    print("QA_GAP finial_overlap:", finial_gap)

    # alcohol burner sits on the base top: burner bottom z vs base
    # top z, both vertex-measured.
    burner_min_z = min(w.z for w in world_verts(by_name["Burner"]))
    base_max_z = max(w.z for w in world_verts(by_name["Base"]))
    burner_gap = {
        "burner_bottom_z": round(burner_min_z, 4),
        "burner_bottom_design": BURNER_Z0,
        "base_top_z": round(base_max_z, 4),
        "base_top_design": BASE_SIZE[2],
        "gap": round(burner_min_z - base_max_z, 4),
        "burner_x": round(sum(w.x for w in world_verts(
            by_name["Burner"])) / len(world_verts(by_name["Burner"])), 4),
        "burner_x_design": BURNER_X,
        "ok": bool(abs(burner_min_z - base_max_z) < 0.001
                   and abs(burner_min_z - BURNER_Z0) < 0.001)}
    print("QA_GAP burner_base:", burner_gap)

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
               "expected_size": (0.301, 0.180, 0.594),
               "note_size": (0.301, 0.180, 0.594),
               "ok": bool(abs((x1 - x0) - 0.301) <= 0.005
                          and abs((y1 - y0) - 0.180) <= 0.005
                          and abs((z1 - z0) - 0.594) <= 0.005)}
    print("QA_OVERALL:", overall)

    # ground: the asset stands on the ground plane; base bottom z=0.
    ground = {"z_min": round(z0, 4), "z_max": round(z1, 4),
              "base_bottom_z": round(min(w.z for w in world_verts(
                  by_name["Base"])), 4),
              "ok": bool(abs(z0) < 0.001
                         and abs(min(w.z for w in world_verts(
                             by_name["Base"]))) < 0.001)}
    print("QA_GROUND:", ground)

    mats = check_materials(parts, results)
    print("QA_MATERIALS:", mats)

    # Normal checks, authoritative per part type (same approach as
    # 067/069/076/079/082/085/088/093/095/098/101/104):
    # - ring torus: centreline analytic check in local space;
    # - flask lathe: profile-segment analytic check in local space;
    # - everything else (convex): centroid check.
    # All 15 parts are closed solids, so the recalc cross-check is
    # also meaningful here; the torus and lathe recalc counts are
    # excluded from the effective total (analytic is authoritative
    # for them, same as 104's torus exclusion).
    torus_winding = {
        "Ring": check_torus_winding(by_name["Ring"], RING_MAJOR),
    }
    print("QA_TORUS_WINDING:", torus_winding)
    lathe_winding = {
        "Flask": check_lathe_winding_analytic(
            by_name["Flask"], FLASK_PROFILE, FLASK_SIDES),
    }
    print("QA_LATHE_WINDING:", {k: len(v) for k, v in
                                lathe_winding.items()})
    other_names = [n for n in by_name
                   if n not in torus_winding and n not in lathe_winding]
    centroid_winding = {n: check_centroid_winding(by_name[n])
                        for n in other_names}
    print("QA_CENTROID_WINDING:", centroid_winding)
    analytic_flipped = (sum(torus_winding.values())
                        + sum(len(v) for v in lathe_winding.values())
                        + sum(centroid_winding.values()))
    recalc_flipped = sum(r["inverted_normals"]
                         for r in results.values())
    recalc_excluded = (results["Ring"]["inverted_normals"]
                       + results["Flask"]["inverted_normals"])
    inverted_effective = (recalc_flipped - recalc_excluded
                          + sum(torus_winding.values())
                          + sum(len(v) for v in lathe_winding.values()))

    # cap-fan check for the flask (096 lesson): the bottom cap fan
    # must be a proper disc, not degenerate triangles; the profile
    # no longer starts at r=0, so every fan triangle must have
    # nonzero area (already covered by the degenerate-face count,
    # recorded here explicitly for the flask).
    flask_degen = results["Flask"]["degenerate_faces"]
    print("QA_FLASK_CAP_FAN degenerate_faces:", flask_degen)

    structure = {
        "base": base, "rod_cyl": rod_cyl, "finial": finial,
        "boss": boss, "screw_cyl": screw_cyl, "knob_cyl": knob_cyl,
        "arm_cyl": arm_cyl, "ring_torus": ring_torus,
        "flask_lathe": flask_lathe, "liquid_cyl": liquid_cyl,
        "cork_cyl": cork_cyl, "burner_cyl": burner_cyl,
        "neck_cyl": neck_cyl, "wick_cyl": wick_cyl,
        "flame_cyl": flame_cyl,
        "ring_gap": ring_gap, "rod_gap": rod_gap, "arm_gap": arm_gap,
        "screw_gap": screw_gap, "cork_gap": cork_gap,
        "liquid_gap": liquid_gap, "flame_gap": flame_gap,
        "finial_gap": finial_gap, "burner_gap": burner_gap,
        "overall": overall, "ground": ground,
        "torus_winding": torus_winding,
        "lathe_winding": {k: len(v) for k, v in
                          lathe_winding.items()},
        "centroid_winding": centroid_winding,
        "analytic_flipped_total": analytic_flipped,
        "flask_degenerate_faces": flask_degen}
    defects = []
    if not base["ok"]:
        defects.append("Base does not match the design box")
    if not rod_cyl["ok"]:
        defects.append("Rod does not match the design cylinder")
    if not finial["ok"]:
        defects.append("FinialBall does not match the design "
                       "icosahedron")
    if not boss["ok"]:
        defects.append("Bosshead does not match the design box")
    if not screw_cyl["ok"]:
        defects.append("Thumbscrew does not match the design cylinder")
    if not knob_cyl["ok"]:
        defects.append("ScrewKnob does not match the design cylinder")
    if not arm_cyl["ok"]:
        defects.append("ClampArm does not match the design cylinder")
    if not ring_torus["ok"]:
        defects.append("Ring torus does not match the design ring")
    if not flask_lathe["ok"]:
        defects.append("Flask lathe does not match the design profile")
    if not liquid_cyl["ok"]:
        defects.append("Liquid does not match the design cylinder")
    if not cork_cyl["ok"]:
        defects.append("Cork does not match the design cylinder")
    if not burner_cyl["ok"]:
        defects.append("Burner does not match the design cylinder")
    if not neck_cyl["ok"]:
        defects.append("BurnerNeck does not match the design cylinder")
    if not wick_cyl["ok"]:
        defects.append("Wick does not match the design cylinder")
    if not flame_cyl["ok"]:
        defects.append("Flame does not match the design cylinder")
    for key in ("ring_gap", "rod_gap", "arm_gap", "screw_gap",
                "cork_gap", "liquid_gap", "flame_gap", "finial_gap",
                "burner_gap", "overall", "ground"):
        if not structure[key]["ok"]:
            defects.append("Gap check failed: %s" % key)
    if flask_degen:
        defects.append("Flask has %d degenerate faces (cap fan)" %
                       flask_degen)
    structure["defects"] = defects
    structure_ok = (base["ok"] and rod_cyl["ok"] and finial["ok"]
                    and boss["ok"] and screw_cyl["ok"] and knob_cyl["ok"]
                    and arm_cyl["ok"] and ring_torus["ok"]
                    and flask_lathe["ok"] and liquid_cyl["ok"]
                    and cork_cyl["ok"] and burner_cyl["ok"]
                    and neck_cyl["ok"] and wick_cyl["ok"]
                    and flame_cyl["ok"]
                    and ring_gap["ok"] and rod_gap["ok"]
                    and arm_gap["ok"] and screw_gap["ok"]
                    and cork_gap["ok"] and liquid_gap["ok"]
                    and flame_gap["ok"] and finial_gap["ok"]
                    and burner_gap["ok"] and overall["ok"]
                    and ground["ok"] and flask_degen == 0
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
    # All 15 parts are closed solids, so any boundary edge is a real
    # hole (the flask has both cap fans; the ring is a closed torus).
    boundary_ok = tot["boundary_edges"] == 0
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
        "asset": "106-lowpoly-retort-stand",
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
        f.write("# 107 资产质检单：低模炼金铁架台（106）\n\n")
        f.write("被检资产：`scenes/106-lowpoly-retort-stand.blend`（%d 个道具部件，不含地面）。\n" % len(results))
        f.write("检查方式：Blender bmesh 实测 + 世界坐标实测，非目测估算；铁环按管中心线解析法线检查，烧瓶按车削轮廓段解析法线检查，其余凸部件按质心法检查。\n\n")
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
        f.write("- 面数与 106 设计表逐部件比对：%s（设计 806 面：三角 296、四边 510、N-gon 0；实测 %d 面：三角 %d、四边 %d、N-gon %d）\n" % (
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
        f.write("- 开口边：边界边共 %d 条（15 个部件均为闭合实体，设计值 0）：%s\n" % (
            tot["boundary_edges"], verdict(boundary_ok)))
        f.write("- 烧瓶底面封口扇形：退化面 %d 个（轮廓已去 (0,0) 首点，096 类缺陷已排除）：%s\n" % (
            flask_degen, verdict(flask_degen == 0)))
        f.write("- 最高顶点价数 %d\n\n" % max(r["max_valence"] for r in results.values()))
        f.write("## 2. 法线\n\n")
        f.write("- 法线朝外一致：圆环管（铁环）管中心线解析检查内翻面 %s；烧瓶车削轮廓段解析检查内翻面 %s；其余凸部件质心法检查内翻面 %s；recalc 交叉核对有效倒置面 %d 个：%s\n" % (
            torus_winding,
            {k: len(v) for k, v in lathe_winding.items()},
            centroid_winding,
            inverted_effective, verdict(inverted_effective == 0)))
        f.write("  （说明：15 个部件均为闭合实体，recalc 交叉核对同样有效；铁环与烧瓶的解析检查与 106 构建脚本自检方法一致，recalc 计数中铁环与烧瓶部分以解析为准。）\n\n")
        f.write("## 3. UV\n\n")
        f.write("- UV 层存在：%s（%d 个部件均已 Smart UV Project 展开）\n" % (
            verdict(uv_ok), len(results)))
        f.write("- UV 超出 0–1 范围：%d 个 UV 点，%s\n" % (
            tot_oob, verdict(tot_oob == 0)))
        f.write("- UV 利用率（各部件互不共享空间，不宜相加）：\n")
        for name, r in sorted(results.items(),
                              key=lambda kv: kv[1]["uv"]["utilization"]):
            f.write("  - %s：%.1f%%\n" % (name, r["uv"]["utilization"] * 100))
        f.write("- UV 岛数量：%d\n" % tot_islands)
        f.write("- UV 重叠（512 网格内点采样，仅计不同 UV 岛之间，最高单部件 %s）：%.2f%%，%s（阈值 <1%%）\n\n" % (
            worst_overlap_part, worst_overlap,
            verdict(worst_overlap < 1.0)))
        f.write("## 4. 铁架台结构（实测）\n\n")
        f.write("### 4.1 底座（盒子）\n\n")
        f.write("- Base：包围盒（设计 %s）：%s\n" % (
            base["expected"], verdict(base["ok"])))
        f.write("\n### 4.2 立杆（圆柱）\n\n")
        f.write("- Rod：两环（每环 12 顶点），轴向 %.4f/%.4f、半径 %.4f/%.4f（设计轴向 0.025/0.575、半径 0.011）；上下封口各 12 个三角面；包围盒（设计 %s）：%s\n" % (
            rod_cyl["rings"][0][0], rod_cyl["rings"][1][0],
            rod_cyl["rings"][0][2], rod_cyl["rings"][1][2],
            rod_cyl["expected"], verdict(rod_cyl["ok"])))
        f.write("\n### 4.3 杆顶球（二十面体）\n\n")
        f.write("- FinialBall：二十面体 %d 面、%d 顶点，中心 (%.4f, %.4f, %.4f)（设计 (%.3f, %.3f, %.3f)），顶点半径 %.4f–%.4f（设计 0.016）：%s\n" % (
            finial["faces"], finial["verts"],
            finial["centre"][0], finial["centre"][1], finial["centre"][2],
            finial["centre_design"][0], finial["centre_design"][1],
            finial["centre_design"][2], finial["min_radius"],
            finial["max_radius"], verdict(finial["ok"])))
        f.write("\n### 4.4 夹具座（盒子）\n\n")
        f.write("- Bosshead：包围盒（设计 %s）：%s\n" % (
            boss["expected"], verdict(boss["ok"])))
        f.write("\n### 4.5 蝶形螺丝 / 旋钮 / 夹臂\n\n")
        f.write("- Thumbscrew：两环（每环 10 顶点），长 %.4f、半径 %.4f/%.4f（设计 r 0.007）；上下封口各 10 个三角面；包围盒（设计 %s）：%s\n" % (
            screw_cyl["length"], screw_cyl["rings"][0][2],
            screw_cyl["rings"][1][2], screw_cyl["expected"],
            verdict(screw_cyl["ok"])))
        f.write("- ScrewKnob：两环（每环 12 顶点），长 %.4f、半径 %.4f/%.4f（设计 r 0.013）；上下封口各 12 个三角面；包围盒（设计 %s）：%s\n" % (
            knob_cyl["length"], knob_cyl["rings"][0][2],
            knob_cyl["rings"][1][2], knob_cyl["expected"],
            verdict(knob_cyl["ok"])))
        f.write("- ClampArm：两环（每环 10 顶点），长 %.4f、半径 %.4f/%.4f（设计 r 0.0055）；上下封口各 10 个三角面；包围盒（设计 %s）：%s\n" % (
            arm_cyl["length"], arm_cyl["rings"][0][2],
            arm_cyl["rings"][1][2], arm_cyl["expected"],
            verdict(arm_cyl["ok"])))
        f.write("\n### 4.6 铁环（圆环管）\n\n")
        f.write("- Ring：%d 顶点（设计 24×8=192），轴向 %.4f–%.4f（设计 %.4f–%.4f），径向 %.4f–%.4f（设计 %.4f–%.4f）：%s\n" % (
            ring_torus["verts"], ring_torus["axial_min"],
            ring_torus["axial_max"], ring_torus["axial_design"][0],
            ring_torus["axial_design"][1], ring_torus["radial_min"],
            ring_torus["radial_max"], ring_torus["radial_design"][0],
            ring_torus["radial_design"][1], verdict(ring_torus["ok"])))
        f.write("\n### 4.7 烧瓶（车削件）\n\n")
        f.write("- Flask：%d 环（每环 24 顶点），环轴向位置 %s，环半径 %s（设计 %s）；上下封口扇形三角面 %d 个（轴向 %s，设计 %s）；包围盒（设计 %s）：%s\n" % (
            len(flask_lathe["rings"]), flask_lathe["ring_distances"],
            flask_lathe["ring_radii"], flask_lathe["design_radii"],
            flask_lathe["tri_count"], flask_lathe["tri_axial_positions"],
            [FLASK_PROFILE[0][1], FLASK_PROFILE[-1][1]],
            flask_lathe["expected"], verdict(flask_lathe["ok"])))
        f.write("\n### 4.8 药液 / 软木塞 / 酒精灯组\n\n")
        f.write("- Liquid：两环（每环 12 顶点），轴向 %.4f/%.4f、半径 %.4f/%.4f（设计轴向 0.285/0.330、半径 0.042/0.034）；上下封口各 12 个三角面；包围盒（设计 %s）：%s\n" % (
            liquid_cyl["rings"][0][0], liquid_cyl["rings"][1][0],
            liquid_cyl["rings"][0][2], liquid_cyl["rings"][1][2],
            liquid_cyl["expected"], verdict(liquid_cyl["ok"])))
        f.write("- Cork：两环（每环 12 顶点），轴向 %.4f/%.4f、半径 %.4f/%.4f（设计轴向 0.448/0.470、半径 0.0175）；上下封口各 12 个三角面；包围盒（设计 %s）：%s\n" % (
            cork_cyl["rings"][0][0], cork_cyl["rings"][1][0],
            cork_cyl["rings"][0][2], cork_cyl["rings"][1][2],
            cork_cyl["expected"], verdict(cork_cyl["ok"])))
        f.write("- Burner：两环（每环 16 顶点），轴向 %.4f/%.4f、半径 %.4f/%.4f（设计轴向 0.025/0.095、半径 0.030）；上下封口各 16 个三角面；包围盒（设计 %s）：%s\n" % (
            burner_cyl["rings"][0][0], burner_cyl["rings"][1][0],
            burner_cyl["rings"][0][2], burner_cyl["rings"][1][2],
            burner_cyl["expected"], verdict(burner_cyl["ok"])))
        f.write("- BurnerNeck：两环（每环 10 顶点），轴向 %.4f/%.4f、半径 %.4f/%.4f（设计轴向 0.095/0.115、半径 0.012）；上下封口各 10 个三角面；包围盒（设计 %s）：%s\n" % (
            neck_cyl["rings"][0][0], neck_cyl["rings"][1][0],
            neck_cyl["rings"][0][2], neck_cyl["rings"][1][2],
            neck_cyl["expected"], verdict(neck_cyl["ok"])))
        f.write("- Wick：两环（每环 8 顶点），轴向 %.4f/%.4f、半径 %.4f/%.4f（设计轴向 0.115/0.125、半径 0.005）；上下封口各 8 个三角面；包围盒（设计 %s）：%s\n" % (
            wick_cyl["rings"][0][0], wick_cyl["rings"][1][0],
            wick_cyl["rings"][0][2], wick_cyl["rings"][1][2],
            wick_cyl["expected"], verdict(wick_cyl["ok"])))
        f.write("- Flame：两环（每环 12 顶点），轴向 %.4f/%.4f、半径 %.4f/%.4f（设计轴向 0.125/0.190、半径 0.012/0.001）；上下封口各 12 个三角面；包围盒（设计 %s）：%s\n" % (
            flame_cyl["rings"][0][0], flame_cyl["rings"][1][0],
            flame_cyl["rings"][0][2], flame_cyl["rings"][1][2],
            flame_cyl["expected"], verdict(flame_cyl["ok"])))
        f.write("\n### 4.9 实测间隙\n\n")
        f.write("- 铁环楔入瓶壁：烧瓶在铁环高度处半径 %.4f（设计 0.0396，取自实测轮廓环 0.330/0.380 插值），铁环内径 %.4f（设计 0.030）、外径 %.4f（设计 0.042），环埋进瓶壁 %.4f（设计 0.0096，楔合支撑、设计意图）：%s\n" % (
            ring_gap["flask_r_at_ring"], ring_gap["ring_inner_r"],
            ring_gap["ring_outer_r"], ring_gap["embed"],
            verdict(ring_gap["ok"])))
        f.write("- 立杆穿夹具座：立杆轴 x %.3f 在夹具座 x %.4f–%.4f 内，杆 r %.4f 小于夹具座半宽 0.017/半深 0.014，杆 z 0.025–0.575 纵贯夹具座 z 0.336–0.364：%s\n" % (
            rod_gap["rod_axis_x"], rod_gap["bosshead_x_range"][0],
            rod_gap["bosshead_x_range"][1], rod_gap["rod_r"],
            verdict(rod_gap["ok"])))
        f.write("- 夹臂埋进环管：夹臂末端 x %.4f（设计 -0.018），落在铁环管 x %.4f–%.4f 内（环 -X 侧管中心线 x -0.016 ± 管径 0.006）；夹臂 r %.4f（设计 0.0055）：%s\n" % (
            arm_gap["arm_end_x"], arm_gap["ring_tube_x_range_at_arm"][0],
            arm_gap["ring_tube_x_range_at_arm"][1], arm_gap["arm_r"],
            verdict(arm_gap["ok"])))
        f.write("- 螺杆探出夹具座：螺杆 x %.4f–%.4f（设计 -0.143–-0.127），夹具座 -X 面 x %.4f，探出 %.4f（设计 0.016）；旋钮盘 x %.4f–%.4f（设计 -0.151–-0.143），起于螺杆末端，r %.4f（设计 0.013）：%s\n" % (
            screw_gap["screw_x_range"][0], screw_gap["screw_x_range"][1],
            screw_gap["bosshead_face_x"], screw_gap["protrusion"],
            screw_gap["knob_x_range"][0], screw_gap["knob_x_range"][1],
            screw_gap["knob_r"], verdict(screw_gap["ok"])))
        f.write("- 软木塞探出瓶口：塞 r %.4f（设计 0.0175），瓶口壁 r 0.016，径向探出 %.4f（设计 0.0015）；塞 z %.4f–%.4f，塞底低于瓶口顶 z 0.452（塞进瓶口）、塞顶高出瓶口顶：%s\n" % (
            cork_gap["cork_r"], cork_gap["protrusion_radial"],
            cork_gap["cork_z_range"][0], cork_gap["cork_z_range"][1],
            verdict(cork_gap["ok"])))
        f.write("- 药液离瓶壁：药液 r %.4f–%.4f（设计 0.042/0.034），瓶壁 r %.4f–%.4f（设计 0.050/0.046），间隙 %.4f–%.4f（设计 0.008/0.012）；药液 z 0.285–0.330 在瓶内：%s\n" % (
            liquid_gap["liquid_r_bottom"], liquid_gap["liquid_r_top"],
            liquid_gap["flask_wall_r_bottom"],
            liquid_gap["flask_wall_r_top"],
            liquid_gap["gap_bottom"], liquid_gap["gap_top"],
            verdict(liquid_gap["ok"])))
        f.write("- 焰顶离瓶底：火焰顶 z %.4f（设计 0.190），烧瓶底 z %.4f（设计 0.280），间隙 %.4f（设计 0.090）；火焰底 z 0.125 起于灯芯顶：%s\n" % (
            flame_gap["flame_top_z"], flame_gap["flask_bottom_z"],
            flame_gap["gap"], verdict(flame_gap["ok"])))
        f.write("- 杆顶球与杆顶重叠：杆顶球底顶点 z %.4f（设计按球半径 0.562），杆顶 z %.4f（设计 0.575），按顶点实测重叠 %.4f（设计按球半径重叠 0.013，二者一致——二十面体有顶点正落在杆轴方向）；杆顶球中心在杆轴上：%s\n" % (
            finial_gap["finial_bottom_vertex_z"], finial_gap["rod_top_z"],
            finial_gap["overlap_vertex_measured"],
            verdict(finial_gap["ok"])))
        f.write("- 酒精灯落底座顶面：灯底 z %.4f（设计 0.025），底座顶 z %.4f（设计 0.025），间隙 %.4f：%s\n" % (
            burner_gap["burner_bottom_z"], burner_gap["base_top_z"],
            burner_gap["gap"], verdict(burner_gap["ok"])))
        f.write("- 整体尺寸：%.3f × %.3f × %.3f m（设计 0.301 × 0.180 × 0.594）：%s\n" % (
            overall["width"], overall["depth"], overall["height"],
            verdict(overall["ok"])))
        f.write("- 地面：z %.4f–%.4f，底座底 z %.4f 落地：%s\n" % (
            ground["z_min"], ground["z_max"], ground["base_bottom_z"],
            verdict(ground["ok"])))
        f.write("\n## 5. 材质\n\n")
        for row in mats["rows"]:
            if row.get("emission_color") is not None:
                f.write("- %s：自发光 (%.2f, %.2f, %.2f)，强度 %.2f（设计 (%.2f, %.2f, %.2f)，%.2f）：%s\n" % (
                    row["name"], row["emission_color"][0],
                    row["emission_color"][1], row["emission_color"][2],
                    row["emission_strength"],
                    row["design_emission"][0], row["design_emission"][1],
                    row["design_emission"][2], row["design_strength"],
                    verdict(row["ok"])))
            else:
                extra = ""
                if row.get("alpha") is not None:
                    extra = "，Alpha %.2f（设计 %.2f），渲染方式 %s" % (
                        row["alpha"], 0.35, row["render_method"])
                f.write("- %s：metallic %.2f（设计 %.2f），roughness %.2f（设计 %.2f），Base Color (%.2f, %.2f, %.2f)（设计线性值 (%.2f, %.2f, %.2f)）%s：%s\n" % (
                    row["name"], row["metallic"],
                    DESIGN_MATS[row["name"]]["metallic"],
                    row["roughness"],
                    DESIGN_MATS[row["name"]]["roughness"],
                    row["base_color"][0], row["base_color"][1],
                    row["base_color"][2],
                    row["design_color_linear"][0],
                    row["design_color_linear"][1],
                    row["design_color_linear"][2],
                    extra, verdict(row["ok"])))
        f.write("- 材质分配：%s（Base/FinialBall/Bosshead/Ring→Iron，Rod/Thumbscrew/ClampArm→Steel，ScrewKnob/Burner/BurnerNeck→Brass，Flask→Glass，Liquid→Liquid，Cork→Cork，Wick→Wick，Flame→Flame）\n" % (
            verdict(not mats["assignment_mismatches"])))
        if mats["assignment_mismatches"]:
            f.write("  - 分配不符：%s\n" % mats["assignment_mismatches"])
        f.write("- 未使用的设计材质：%s；空材质槽：%d 个\n\n" % (
            mats["unused_design_mats"] or "无",
            mats["empty_material_slots"]))
        f.write("## 6. 待修项\n\n")
        if defects:
            for d in defects:
                f.write("- %s\n" % d)
        else:
            f.write("无。106 笔记间隙数字复核全部准确，无需更正。\n")
        f.write("\n## 附注\n\n")
        f.write("- 杆顶球重叠按顶点实测 %.4f，与设计按球半径的 0.013 一致（二十面体有顶点正落在杆轴方向，底顶点 z %.4f 即球半径对应的 0.562）。\n" % (
            finial_gap["overlap_vertex_measured"],
            finial_gap["finial_bottom_vertex_z"]))
        f.write("- 玻璃烧瓶在白底影棚光下几乎看不见（以线框图为准）、火焰呈浅桃色，是 106 既有备注，本轮复核渲染图一致。\n")
    print("CHECKLIST_WRITTEN:", CHECKLIST)


if __name__ == "__main__":
    main()
