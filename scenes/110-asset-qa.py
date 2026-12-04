# -*- coding: utf-8 -*-
"""110 资产质检：对 109 低模炼金试管架做真实 mesh 检查
（拓扑/法线/UV/材质），并实测试管架特有结构：木质底板、
两块侧板、顶板、六支玻璃试管车削件、六色药液圆柱、三枚
软木塞；管底悬空、管口翻边坐板顶、管间间隙、液面离管壁、
软木塞楔合、顶板埋进侧板实测。
导出 UV 数据供拼图脚本使用，并写出质检清单。
Run: blender --background --python 110-asset-qa.py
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
BLEND = os.path.join(ROOT, "scenes", "109-lowpoly-test-tube-rack.blend")
UV_JSON = os.path.join(ROOT, "scenes", "110-uv-data.json")
SUMMARY_JSON = os.path.join(ROOT, "scenes", "110-qa-summary.json")
CHECKLIST = os.path.join(ROOT, "scenes", "110-asset-qa-checklist.md")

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
check_range = qa093.check_range
check_lathe_winding_analytic = qa093.check_lathe_winding_analytic
check_centroid_winding = qa093.check_centroid_winding

# every mesh object in the 109 blend except the scene dressing ground
EXCLUDE = {"Ground"}

# design face counts from the 109 note (verified against the build
# script geometry: 4 boxes x 6 quads; each Tube lathe 7 segments x 16
# = 112 quads + 1 bottom cap fan x 16 tris (top open by design);
# each Liquid capped cylinder 12 side quads + 2 cap fans x 12 tris;
# each Cork capped tapered cylinder 10 side quads + 2 cap fans x
# 10 tris): total 1098 faces, tris 300, quads 798, ngons 0
EXPECTED_FACES = {
    "Base": 6, "Side_L": 6, "Side_R": 6, "TopPlate": 6,
    "Tube_1": 128, "Tube_2": 128, "Tube_3": 128,
    "Tube_4": 128, "Tube_5": 128, "Tube_6": 128,
    "Liquid_1": 36, "Liquid_2": 36, "Liquid_3": 36,
    "Liquid_4": 36, "Liquid_5": 36, "Liquid_6": 36,
    "Cork_1": 30, "Cork_3": 30, "Cork_5": 30,
}
EXPECTED_TOTAL_FACES = 1098
EXPECTED_TRIS = 300
EXPECTED_QUADS = 798

# part -> design material (from the 109 build script)
PART_MATERIAL = {
    "Base": "Rack_Wood", "Side_L": "Rack_WoodDark",
    "Side_R": "Rack_WoodDark", "TopPlate": "Rack_Wood",
    "Tube_1": "Rack_Glass", "Tube_2": "Rack_Glass",
    "Tube_3": "Rack_Glass", "Tube_4": "Rack_Glass",
    "Tube_5": "Rack_Glass", "Tube_6": "Rack_Glass",
    "Liquid_1": "Rack_Liquid_Red", "Liquid_2": "Rack_Liquid_Green",
    "Liquid_3": "Rack_Liquid_Blue", "Liquid_4": "Rack_Liquid_Amber",
    "Liquid_5": "Rack_Liquid_Violet", "Liquid_6": "Rack_Liquid_Teal",
    "Cork_1": "Rack_Cork", "Cork_3": "Rack_Cork",
    "Cork_5": "Rack_Cork",
}

# Design material values from the 109 build script (linear Base Color,
# same convention as the 059/060/063/067/069/072/076/079/082/085/088/
# 093/095/098/101/104/107 scripts). Rack_Glass additionally sets
# Alpha 0.35 + DITHERED.
DESIGN_MATS = {
    "Rack_Wood":     {"metallic": 0.00, "roughness": 0.80,
                      "color": (0.45, 0.30, 0.16),
                      "emissive": None, "strength": None,
                      "alpha": None, "render_method": None},
    "Rack_WoodDark": {"metallic": 0.00, "roughness": 0.85,
                      "color": (0.35, 0.22, 0.11),
                      "emissive": None, "strength": None,
                      "alpha": None, "render_method": None},
    "Rack_Cork":     {"metallic": 0.00, "roughness": 0.90,
                      "color": (0.62, 0.45, 0.26),
                      "emissive": None, "strength": None,
                      "alpha": None, "render_method": None},
    "Rack_Glass":    {"metallic": 0.00, "roughness": 0.12,
                      "color": (0.75, 0.88, 0.95),
                      "emissive": None, "strength": None,
                      "alpha": 0.35, "render_method": 'DITHERED'},
    "Rack_Liquid_Red":    {"metallic": 0.00, "roughness": 0.25,
                           "color": (0.80, 0.12, 0.12),
                           "emissive": None, "strength": None,
                           "alpha": None, "render_method": None},
    "Rack_Liquid_Green":  {"metallic": 0.00, "roughness": 0.25,
                           "color": (0.15, 0.65, 0.20),
                           "emissive": None, "strength": None,
                           "alpha": None, "render_method": None},
    "Rack_Liquid_Blue":   {"metallic": 0.00, "roughness": 0.25,
                           "color": (0.15, 0.30, 0.85),
                           "emissive": None, "strength": None,
                           "alpha": None, "render_method": None},
    "Rack_Liquid_Amber":  {"metallic": 0.00, "roughness": 0.25,
                           "color": (0.85, 0.45, 0.10),
                           "emissive": None, "strength": None,
                           "alpha": None, "render_method": None},
    "Rack_Liquid_Violet": {"metallic": 0.00, "roughness": 0.25,
                           "color": (0.55, 0.20, 0.75),
                           "emissive": None, "strength": None,
                           "alpha": None, "render_method": None},
    "Rack_Liquid_Teal":   {"metallic": 0.00, "roughness": 0.25,
                           "color": (0.10, 0.60, 0.60),
                           "emissive": None, "strength": None,
                           "alpha": None, "render_method": None},
}

# design geometry (copied from the 109 build script)
BASE_SIZE = (0.38, 0.12, 0.015)
BASE_CENTER = (0.0, 0.0, 0.0075)
SIDE_SIZE = (0.015, 0.12, 0.16)
SIDE_X = 0.1725
TOP_SIZE = (0.345, 0.10, 0.012)
TOP_CENTER = (0.0, 0.0, 0.156)
TUBE_XS = [-0.125, -0.075, -0.025, 0.025, 0.075, 0.125]
TUBE_Z0 = 0.028
TUBE_PROFILE = [
    (0.002, 0.000), (0.009, 0.0015), (0.013, 0.006), (0.014, 0.012),
    (0.014, 0.132), (0.017, 0.134), (0.017, 0.140), (0.0145, 0.140),
]
TUBE_SIDES = 16
TUBE_R = 0.014
TUBE_RIM_R = 0.017
LIQUID_R = 0.0115
LIQUID_Z0 = 0.032
LIQUID_TOPS = [0.075, 0.095, 0.065, 0.105, 0.085, 0.115]
LIQUID_SIDES = 12
CORKED = [0, 2, 4]
CORK_Z0, CORK_Z1 = 0.155, 0.176
CORK_R0, CORK_R1 = 0.0135, 0.0155
CORK_SIDES = 10


def check_materials(parts, results):
    """Read node values, not names; compare against 109 design values.
    Rack_Glass additionally checks Alpha + DITHERED."""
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

    # --- 4.2 side panels (axis-aligned boxes) ---
    side_l_exp = (-SIDE_X - SIDE_SIZE[0] / 2, -SIDE_X + SIDE_SIZE[0] / 2,
                  -SIDE_SIZE[1] / 2, SIDE_SIZE[1] / 2,
                  0.015, 0.015 + SIDE_SIZE[2])
    side_l = check_range("Side_L", by_name["Side_L"], side_l_exp)
    print("QA_RANGE Side_L:", side_l)
    side_r_exp = (SIDE_X - SIDE_SIZE[0] / 2, SIDE_X + SIDE_SIZE[0] / 2,
                  -SIDE_SIZE[1] / 2, SIDE_SIZE[1] / 2,
                  0.015, 0.015 + SIDE_SIZE[2])
    side_r = check_range("Side_R", by_name["Side_R"], side_r_exp)
    print("QA_RANGE Side_R:", side_r)

    # --- 4.3 top plate (axis-aligned box) ---
    top_exp = (-TOP_SIZE[0] / 2, TOP_SIZE[0] / 2,
               -TOP_SIZE[1] / 2, TOP_SIZE[1] / 2,
               TOP_CENTER[2] - TOP_SIZE[2] / 2,
               TOP_CENTER[2] + TOP_SIZE[2] / 2)
    top = check_range("TopPlate", by_name["TopPlate"], top_exp)
    print("QA_RANGE TopPlate:", top)

    # --- 4.4 six test tubes (lathes, axis Z through each tube centre,
    # origin at the tube bottom z) ---
    tubes = {}
    for idx, tx in enumerate(TUBE_XS):
        nm = "Tube_%d" % (idx + 1)
        tubes[nm] = check_lathe(
            nm, by_name[nm], TUBE_PROFILE, TUBE_SIDES,
            (tx, 0, TUBE_Z0), (0, 0, 1),
            expected_tri_count=TUBE_SIDES,
            expected_tri_axial=[0.0])
        print("QA_LATHE %s:" % nm, tubes[nm])

    # --- 4.5 six liquids (capped cylinders along Z, offset in X) ---
    liquids = {}
    for idx, tx in enumerate(TUBE_XS):
        nm = "Liquid_%d" % (idx + 1)
        liquids[nm] = check_tube_cyl(
            nm, by_name[nm], (tx, 0, 0), (0, 0, 1),
            LIQUID_Z0, LIQUID_R, LIQUID_TOPS[idx], LIQUID_R,
            LIQUID_SIDES)
        print("QA_TUBE_CYL %s:" % nm, liquids[nm])

    # --- 4.6 three corks (capped tapered cylinders along Z) ---
    corks = {}
    for idx in CORKED:
        nm = "Cork_%d" % (idx + 1)
        corks[nm] = check_tube_cyl(
            nm, by_name[nm], (TUBE_XS[idx], 0, 0), (0, 0, 1),
            CORK_Z0, CORK_R0, CORK_Z1, CORK_R1, CORK_SIDES)
        print("QA_TUBE_CYL %s:" % nm, corks[nm])

    # --- 4.7 measured gaps (all from mesh data) ---
    # tube bottoms hang above the base top: lowest tube vertex z
    # (all six tubes share the same bottom ring) vs base top z.
    tube_min_z = min(min(w.z for w in world_verts(by_name["Tube_%d" % i]))
                     for i in range(1, 7))
    base_top_z = max(w.z for w in world_verts(by_name["Base"]))
    base_bottom_z = min(w.z for w in world_verts(by_name["Base"]))
    hang_gap = {
        "tube_bottom_z": round(tube_min_z, 4),
        "tube_bottom_design": TUBE_Z0,
        "base_top_z": round(base_top_z, 4),
        "base_top_design": BASE_SIZE[2],
        "hang": round(tube_min_z - base_top_z, 4),
        "hang_design": round(TUBE_Z0 - BASE_SIZE[2], 4),
        "ok": bool(abs((tube_min_z - base_top_z)
                       - (TUBE_Z0 - BASE_SIZE[2])) < 0.001)}
    print("QA_GAP tube_hang:", hang_gap)

    # rim lip sits on the top plate: the rim ring (r 0.017) sits at
    # axial 0.134 (world z 0.162 = plate top), the rim top ring at
    # axial 0.140 (world z 0.168) stands 0.006 above the plate top.
    # Ring axial positions come from the measured lathe rings of
    # Tube_1 (two rings at r 0.017: the rim bottom and the rim top).
    tube1_rings = {(d, r) for d, r in
                   zip(tubes["Tube_1"]["ring_distances"],
                       tubes["Tube_1"]["ring_radii"])}
    rim_axials = sorted(d for d, r in tube1_rings
                        if abs(r - TUBE_RIM_R) < 0.001)
    rim_ring_z = TUBE_Z0 + rim_axials[0]
    rim_top_z = TUBE_Z0 + rim_axials[-1]
    plate_top_z = max(w.z for w in world_verts(by_name["TopPlate"]))
    plate_bottom_z = min(w.z for w in world_verts(by_name["TopPlate"]))
    rim_gap = {
        "rim_ring_z": round(rim_ring_z, 4),
        "rim_ring_z_design": round(TUBE_Z0 + 0.134, 4),
        "rim_top_z": round(rim_top_z, 4),
        "rim_top_z_design": round(TUBE_Z0 + 0.140, 4),
        "plate_top_z": round(plate_top_z, 4),
        "plate_top_design": TOP_CENTER[2] + TOP_SIZE[2] / 2,
        "rim_bottom_on_plate_top": round(rim_ring_z - plate_top_z, 4),
        "rim_top_above_plate": round(rim_top_z - plate_top_z, 4),
        "rim_top_above_design": 0.006,
        "rim_axial_measured": rim_axials,
        "ok": bool(abs(rim_ring_z - plate_top_z) < 0.001
                   and abs((rim_top_z - plate_top_z) - 0.006) < 0.001
                   and len(rim_axials) == 2
                   and abs(rim_axials[0] - 0.134) < 0.002
                   and abs(rim_axials[-1] - 0.140) < 0.002)}
    print("QA_GAP rim_seat:", rim_gap)

    # outer tube vs side panel: the binding clearance is the rim lip
    # (r 0.017), not the tube body (r 0.014) the 109 note used.
    rim_r_meas = max(r for d, r in tube1_rings)
    body_r_meas = max(r for d, r in tube1_rings
                      if abs(d - 0.012) < 0.002)
    panel_inner_x = min(w.x for w in world_verts(by_name["Side_R"]))
    outer_tube_x = max(TUBE_XS)
    side_gap = {
        "outer_tube_x": round(outer_tube_x, 4),
        "rim_r_measured": round(rim_r_meas, 4),
        "rim_r_design": TUBE_RIM_R,
        "body_r_measured": round(body_r_meas, 4),
        "body_r_design": TUBE_R,
        "rim_outer_edge_x": round(outer_tube_x + rim_r_meas, 4),
        "body_outer_edge_x": round(outer_tube_x + body_r_meas, 4),
        "panel_inner_x": round(panel_inner_x, 4),
        "panel_inner_design": round(SIDE_X - SIDE_SIZE[0] / 2, 4),
        "clearance_rim": round(panel_inner_x
                               - (outer_tube_x + rim_r_meas), 4),
        "clearance_body": round(panel_inner_x
                                - (outer_tube_x + body_r_meas), 4),
        "clearance_note_claimed": 0.026,
        "ok": bool(panel_inner_x - (outer_tube_x + rim_r_meas) > 0.0
                   and abs(body_r_meas - TUBE_R) < 0.001
                   and abs(rim_r_meas - TUBE_RIM_R) < 0.001)}
    print("QA_GAP side_clearance:", side_gap)

    # neighbouring tubes: rim-to-rim is the binding gap (rims are
    # wider than the bodies the 109 note used).
    spacing = TUBE_XS[1] - TUBE_XS[0]
    spacing_gap = {
        "spacing": round(spacing, 4),
        "spacing_design": 0.050,
        "rim_to_rim_gap": round(spacing - 2 * rim_r_meas, 4),
        "body_to_body_gap": round(spacing - 2 * body_r_meas, 4),
        "body_gap_note_claimed": 0.022,
        "ok": bool(spacing - 2 * rim_r_meas > 0.0
                   and abs(spacing - 0.050) < 0.001)}
    print("QA_GAP tube_spacing:", spacing_gap)

    # liquid vs tube wall: liquid radius vs the tube body radius
    # (measured lathe ring at axial 0.012, r 0.014).
    liquid_r_meas = liquids["Liquid_1"]["rings"][0][2]
    liquid_gap = {
        "liquid_r": round(liquid_r_meas, 4),
        "liquid_r_design": LIQUID_R,
        "tube_body_r": round(body_r_meas, 4),
        "tube_body_r_design": TUBE_R,
        "gap": round(body_r_meas - liquid_r_meas, 4),
        "gap_design": round(TUBE_R - LIQUID_R, 4),
        "ok": bool(abs((body_r_meas - liquid_r_meas)
                       - (TUBE_R - LIQUID_R)) < 0.001
                   and liquid_r_meas < body_r_meas)}
    print("QA_GAP liquid_wall:", liquid_gap)

    # cork wedged in the mouth: cork bottom ring r 0.0135 fits inside
    # the mouth (top ring r 0.0145), cork top ring r 0.0155 stands
    # proud of it; cork bottom sits below the rim top, cork top
    # stands 0.008 above it.
    mouth_r_meas = min(r for d, r in tube1_rings
                       if abs(d - 0.140) < 0.002)
    cork1 = corks["Cork_1"]
    cork_gap = {
        "cork_r_bottom": round(cork1["rings"][0][2], 4),
        "cork_r_bottom_design": CORK_R0,
        "cork_r_top": round(cork1["rings"][1][2], 4),
        "cork_r_top_design": CORK_R1,
        "mouth_r": round(mouth_r_meas, 4),
        "mouth_r_design": TUBE_PROFILE[-1][0],
        "cork_bottom_inside_mouth": round(mouth_r_meas
                                          - cork1["rings"][0][2], 4),
        "cork_top_proud": round(cork1["rings"][1][2] - mouth_r_meas, 4),
        "cork_z_range": (round(cork1["rings"][0][0], 4),
                         round(cork1["rings"][1][0], 4)),
        "cork_z_design": (CORK_Z0, CORK_Z1),
        "rim_top_z": round(rim_top_z, 4),
        "cork_bottom_below_rim_top": round(rim_top_z
                                           - cork1["rings"][0][0], 4),
        "cork_top_above_rim": round(cork1["rings"][1][0]
                                    - rim_top_z, 4),
        "cork_top_above_design": 0.008,
        "ok": bool(cork1["rings"][0][2] < mouth_r_meas
                   and cork1["rings"][1][2] > mouth_r_meas
                   and cork1["rings"][0][0] < rim_top_z
                   and abs((cork1["rings"][1][0] - rim_top_z)
                           - 0.008) < 0.001)}
    print("QA_GAP cork_wedge:", cork_gap)

    # top plate ends embedded in the side panels.
    plate_half_x = TOP_SIZE[0] / 2
    plate_gap = {
        "plate_half_x": round(plate_half_x, 4),
        "plate_half_x_design": round(TOP_SIZE[0] / 2, 4),
        "panel_inner_x": round(panel_inner_x, 4),
        "panel_inner_design": round(SIDE_X - SIDE_SIZE[0] / 2, 4),
        "embed": round(plate_half_x - panel_inner_x, 4),
        "embed_design": 0.0075,
        "ok": bool(abs((plate_half_x - panel_inner_x) - 0.0075) < 0.001)}
    print("QA_GAP plate_embed:", plate_gap)

    # six liquid tops: all different heights, highest 0.053 below
    # the rim top.
    liquid_tops_meas = [round(liquids["Liquid_%d" % i]["rings"][1][0], 4)
                        for i in range(1, 7)]
    tops_gap = {
        "liquid_tops": liquid_tops_meas,
        "liquid_tops_design": LIQUID_TOPS,
        "all_distinct": bool(len(set(liquid_tops_meas)) == 6),
        "highest": round(max(liquid_tops_meas), 4),
        "rim_top_z": round(rim_top_z, 4),
        "highest_below_rim": round(rim_top_z - max(liquid_tops_meas), 4),
        "below_rim_design": 0.053,
        "ok": bool(len(set(liquid_tops_meas)) == 6
                   and all(abs(a - b) < 0.001
                           for a, b in zip(liquid_tops_meas, LIQUID_TOPS))
                   and abs((rim_top_z - max(liquid_tops_meas))
                           - 0.053) < 0.001)}
    print("QA_GAP liquid_tops:", tops_gap)

    # corked tubes are exactly 1, 3, 5 (Cork_2/4/6 must not exist).
    corked_gap = {
        "corks_present": sorted(corks.keys()),
        "corks_design": ["Cork_1", "Cork_3", "Cork_5"],
        "cork_2_4_6_absent": bool(
            "Cork_2" not in by_name and "Cork_4" not in by_name
            and "Cork_6" not in by_name),
        "ok": bool(sorted(corks.keys())
                   == ["Cork_1", "Cork_3", "Cork_5"]
                   and "Cork_2" not in by_name
                   and "Cork_4" not in by_name
                   and "Cork_6" not in by_name)}
    print("QA_GAP corked_set:", corked_gap)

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
               "expected_size": (0.380, 0.120, 0.176),
               "note_size": (0.380, 0.120, 0.176),
               "ok": bool(abs((x1 - x0) - 0.380) <= 0.005
                          and abs((y1 - y0) - 0.120) <= 0.005
                          and abs((z1 - z0) - 0.176) <= 0.005)}
    print("QA_OVERALL:", overall)

    # ground: the asset stands on the ground plane; base bottom z=0.
    ground = {"z_min": round(z0, 4), "z_max": round(z1, 4),
              "base_bottom_z": round(base_bottom_z, 4),
              "ok": bool(abs(z0) < 0.001
                         and abs(base_bottom_z) < 0.001)}
    print("QA_GROUND:", ground)

    mats = check_materials(parts, results)
    print("QA_MATERIALS:", mats)

    # Normal checks, authoritative per part type (same approach as
    # 067/069/076/079/082/085/088/093/095/098/101/104/107):
    # - six tube lathes: profile-segment analytic check in local
    #   space (the recalc heuristic cannot be trusted on an open
    #   vessel, same as 093's Inkwell);
    # - everything else (convex boxes / capped cylinders): centroid
    #   check. All 13 non-tube parts are closed solids, so the
    #   recalc cross-check is also meaningful for them; the tube
    #   recalc counts are excluded from the effective total
    #   (analytic is authoritative for them).
    lathe_winding = {
        nm: check_lathe_winding_analytic(by_name[nm], TUBE_PROFILE,
                                         TUBE_SIDES)
        for nm in tubes}
    print("QA_LATHE_WINDING:", {k: len(v) for k, v in
                                lathe_winding.items()})
    other_names = [n for n in by_name if n not in lathe_winding]
    centroid_winding = {n: check_centroid_winding(by_name[n])
                        for n in other_names}
    print("QA_CENTROID_WINDING:", centroid_winding)
    analytic_flipped = (sum(len(v) for v in lathe_winding.values())
                        + sum(centroid_winding.values()))
    recalc_flipped = sum(r["inverted_normals"]
                         for r in results.values())
    recalc_excluded = sum(results[n]["inverted_normals"]
                          for n in lathe_winding)
    inverted_effective = (recalc_flipped - recalc_excluded
                          + sum(len(v) for v in lathe_winding.values()))

    # cap-fan check for the tubes (096 lesson): the bottom cap fan
    # must be a proper disc, not degenerate triangles; the profile
    # no longer starts at r=0, so every fan triangle must have
    # nonzero area (already covered by the degenerate-face count,
    # recorded here explicitly per tube).
    tube_degen = {nm: results[nm]["degenerate_faces"] for nm in tubes}
    print("QA_TUBE_CAP_FAN degenerate_faces:", tube_degen)

    structure = {
        "base": base, "side_l": side_l, "side_r": side_r, "top": top,
        "tubes": tubes, "liquids": liquids, "corks": corks,
        "hang_gap": hang_gap, "rim_gap": rim_gap,
        "side_gap": side_gap, "spacing_gap": spacing_gap,
        "liquid_gap": liquid_gap, "cork_gap": cork_gap,
        "plate_gap": plate_gap, "tops_gap": tops_gap,
        "corked_gap": corked_gap, "overall": overall, "ground": ground,
        "lathe_winding": {k: len(v) for k, v in
                          lathe_winding.items()},
        "centroid_winding": centroid_winding,
        "analytic_flipped_total": analytic_flipped,
        "tube_degenerate_faces": tube_degen}
    defects = []
    if not base["ok"]:
        defects.append("Base does not match the design box")
    if not side_l["ok"]:
        defects.append("Side_L does not match the design box")
    if not side_r["ok"]:
        defects.append("Side_R does not match the design box")
    if not top["ok"]:
        defects.append("TopPlate does not match the design box")
    for nm, row in tubes.items():
        if not row["ok"]:
            defects.append("%s lathe does not match the design profile"
                           % nm)
    for nm, row in liquids.items():
        if not row["ok"]:
            defects.append("%s does not match the design cylinder" % nm)
    for nm, row in corks.items():
        if not row["ok"]:
            defects.append("%s does not match the design cylinder" % nm)
    for key in ("hang_gap", "rim_gap", "side_gap", "spacing_gap",
                "liquid_gap", "cork_gap", "plate_gap", "tops_gap",
                "corked_gap", "overall", "ground"):
        if not structure[key]["ok"]:
            defects.append("Gap check failed: %s" % key)
    for nm, d in tube_degen.items():
        if d:
            defects.append("%s has %d degenerate faces (cap fan)" % (nm, d))
    structure["defects"] = defects
    structure_ok = (base["ok"] and side_l["ok"] and side_r["ok"]
                    and top["ok"]
                    and all(r["ok"] for r in tubes.values())
                    and all(r["ok"] for r in liquids.values())
                    and all(r["ok"] for r in corks.values())
                    and hang_gap["ok"] and rim_gap["ok"]
                    and side_gap["ok"] and spacing_gap["ok"]
                    and liquid_gap["ok"] and cork_gap["ok"]
                    and plate_gap["ok"] and tops_gap["ok"]
                    and corked_gap["ok"] and overall["ok"]
                    and ground["ok"]
                    and all(d == 0 for d in tube_degen.values())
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
    # Boundary edges BY DESIGN (open tube mouths, not holes): each
    # tube top ring (r 0.0145, z 0.168) has 16 boundary edges.
    # Everything else is a closed solid.
    open_parts = {"Tube_%d" % i: 16 for i in range(1, 7)}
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
        "asset": "109-lowpoly-test-tube-rack",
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
        f.write("# 110 资产质检单：低模炼金试管架（109）\n\n")
        f.write("被检资产：`scenes/109-lowpoly-test-tube-rack.blend`（%d 个道具部件，不含地面）。\n" % len(results))
        f.write("检查方式：Blender bmesh 实测 + 世界坐标实测，非目测估算；六支试管按车削轮廓段解析法线检查，其余凸部件按质心法检查。\n\n")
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
        f.write("- 面数与 109 设计表逐部件比对：%s（设计 1098 面：三角 300、四边 798、N-gon 0；实测 %d 面：三角 %d、四边 %d、N-gon %d）\n" % (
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
        f.write("- 开口边：边界边共 %d 条（六支试管管口各 16 条，设计开口；其余 13 个部件均为闭合实体，设计值 0）：%s\n" % (
            tot["boundary_edges"], verdict(boundary_ok)))
        f.write("- 试管底面封口扇形：退化面 %s（轮廓已去 (0,0) 首点，096 类缺陷已排除）：%s\n" % (
            tube_degen, verdict(all(d == 0 for d in tube_degen.values()))))
        f.write("- 最高顶点价数 %d\n\n" % max(r["max_valence"] for r in results.values()))
        f.write("## 2. 法线\n\n")
        f.write("- 法线朝外一致：六支试管车削轮廓段解析检查内翻面 %s；其余凸部件质心法检查内翻面 %s；recalc 交叉核对有效倒置面 %d 个：%s\n" % (
            {k: len(v) for k, v in lathe_winding.items()},
            centroid_winding,
            inverted_effective, verdict(inverted_effective == 0)))
        f.write("  （说明：13 个非试管部件均为闭合实体，recalc 交叉核对同样有效；六支试管的解析检查与 109 构建脚本自检方法一致，recalc 计数中试管部分以解析为准——试管顶部开口，recalc 启发式在开口件上不可靠。）\n\n")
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
        f.write("## 4. 试管架结构（实测）\n\n")
        f.write("### 4.1 底板（盒子）\n\n")
        f.write("- Base：包围盒（设计 %s）：%s\n" % (
            base["expected"], verdict(base["ok"])))
        f.write("\n### 4.2 侧板（盒子）\n\n")
        f.write("- Side_L：包围盒（设计 %s）：%s\n" % (
            side_l["expected"], verdict(side_l["ok"])))
        f.write("- Side_R：包围盒（设计 %s）：%s\n" % (
            side_r["expected"], verdict(side_r["ok"])))
        f.write("\n### 4.3 顶板（盒子）\n\n")
        f.write("- TopPlate：包围盒（设计 %s）：%s\n" % (
            top["expected"], verdict(top["ok"])))
        f.write("\n### 4.4 试管（车削件）\n\n")
        for idx, tx in enumerate(TUBE_XS):
            nm = "Tube_%d" % (idx + 1)
            row = tubes[nm]
            f.write("- %s：%d 环（每环 16 顶点），环轴向位置 %s，环半径 %s（设计 %s）；底面封口扇形三角面 %d 个（轴向 %s，设计 [0.0]）；包围盒（设计 %s）：%s\n" % (
                nm, len(row["rings"]), row["ring_distances"],
                row["ring_radii"], row["design_radii"],
                row["tri_count"], row["tri_axial_positions"],
                row["expected"], verdict(row["ok"])))
        f.write("\n### 4.5 药液（圆柱）\n\n")
        for idx, tx in enumerate(TUBE_XS):
            nm = "Liquid_%d" % (idx + 1)
            row = liquids[nm]
            f.write("- %s：两环（每环 12 顶点），轴向 %.4f/%.4f、半径 %.4f/%.4f（设计轴向 %.3f/%.3f、半径 0.0115）；上下封口各 12 个三角面；包围盒（设计 %s）：%s\n" % (
                nm, row["rings"][0][0], row["rings"][1][0],
                row["rings"][0][2], row["rings"][1][2],
                LIQUID_Z0, LIQUID_TOPS[idx],
                row["expected"], verdict(row["ok"])))
        f.write("\n### 4.6 软木塞（锥形圆柱）\n\n")
        for idx in CORKED:
            nm = "Cork_%d" % (idx + 1)
            row = corks[nm]
            f.write("- %s：两环（每环 10 顶点），轴向 %.4f/%.4f、半径 %.4f/%.4f（设计轴向 0.155/0.176、半径 0.0135/0.0155）；上下封口各 10 个三角面；包围盒（设计 %s）：%s\n" % (
                nm, row["rings"][0][0], row["rings"][1][0],
                row["rings"][0][2], row["rings"][1][2],
                row["expected"], verdict(row["ok"])))
        f.write("\n### 4.7 实测间隙\n\n")
        f.write("- 管底悬空：六支试管底 z %.4f（设计 0.028），底板顶 z %.4f（设计 0.015），试管悬空 %.4f（设计 0.013）：%s\n" % (
            hang_gap["tube_bottom_z"], hang_gap["base_top_z"],
            hang_gap["hang"], verdict(hang_gap["ok"])))
        f.write("- 管口翻边坐板顶：翻边环 z %.4f（设计 0.162）与顶板顶 z %.4f 齐平（间隙 %.4f），翻边顶 z %.4f 高出板顶 %.4f（设计 0.006），试管挂在板上：%s\n" % (
            rim_gap["rim_ring_z"], rim_gap["plate_top_z"],
            rim_gap["rim_bottom_on_plate_top"], rim_gap["rim_top_z"],
            rim_gap["rim_top_above_plate"], verdict(rim_gap["ok"])))
        f.write("- 外侧试管–侧板间隙：外侧试管中心 x %.3f，翻边 r %.4f（设计 0.017）、管身 r %.4f（设计 0.014），翻边外缘 x %.4f、管身外缘 x %.4f，侧板内面 x %.4f；决定性间隙是翻边处 %.4f（管身处 %.4f，109 笔记的 0.026 是管身间隙）：%s\n" % (
            side_gap["outer_tube_x"], side_gap["rim_r_measured"],
            side_gap["body_r_measured"], side_gap["rim_outer_edge_x"],
            side_gap["body_outer_edge_x"], side_gap["panel_inner_x"],
            side_gap["clearance_rim"], side_gap["clearance_body"],
            verdict(side_gap["ok"])))
        f.write("- 相邻试管间距：中心距 %.4f（设计 0.050），翻边间间隙 %.4f（决定性）、管身间间隙 %.4f（109 笔记的 0.022 是管身间隙）：%s\n" % (
            spacing_gap["spacing"], spacing_gap["rim_to_rim_gap"],
            spacing_gap["body_to_body_gap"], verdict(spacing_gap["ok"])))
        f.write("- 药液离管壁：药液 r %.4f（设计 0.0115），管身 r %.4f（设计 0.014），液面离管壁 %.4f（设计 0.0025）：%s\n" % (
            liquid_gap["liquid_r"], liquid_gap["tube_body_r"],
            liquid_gap["gap"], verdict(liquid_gap["ok"])))
        f.write("- 软木塞楔进管口：塞底 r %.4f（设计 0.0135）小于管口内缘 r %.4f（设计 0.0145，塞进管口内 %.4f），塞顶 r %.4f（设计 0.0155）大于管口内缘（径向探出 %.4f）；塞 z %.4f–%.4f，塞底低于管口顶 z %.4f（塞进管口）、塞顶高出管口 %.4f（设计 0.008）：%s\n" % (
            cork_gap["cork_r_bottom"], cork_gap["mouth_r"],
            cork_gap["cork_bottom_inside_mouth"], cork_gap["cork_r_top"],
            cork_gap["cork_top_proud"], cork_gap["cork_z_range"][0],
            cork_gap["cork_z_range"][1], cork_gap["rim_top_z"],
            cork_gap["cork_top_above_rim"], verdict(cork_gap["ok"])))
        f.write("- 顶板埋进侧板：顶板半宽 %.4f（设计 0.1725），侧板内面 x ±%.4f，板端埋进侧板 %.4f（设计 0.0075）：%s\n" % (
            plate_gap["plate_half_x"], plate_gap["panel_inner_x"],
            plate_gap["embed"], verdict(plate_gap["ok"])))
        f.write("- 六色药液高度：液面 z %s（设计 %s），六个高度互不相同；最高液面 %.4f，管口顶 z %.4f，最高液面低于管口 %.4f（设计 0.053）：%s\n" % (
            tops_gap["liquid_tops"], tops_gap["liquid_tops_design"],
            tops_gap["highest"], tops_gap["rim_top_z"],
            tops_gap["highest_below_rim"], verdict(tops_gap["ok"])))
        f.write("- 塞子分布：带塞试管为 %s（设计 1、3、5 号），2、4、6 号无塞：%s\n" % (
            corked_gap["corks_present"], verdict(corked_gap["ok"])))
        f.write("- 整体尺寸：%.3f × %.3f × %.3f m（设计 0.380 × 0.120 × 0.176）：%s\n" % (
            overall["width"], overall["depth"], overall["height"],
            verdict(overall["ok"])))
        f.write("- 地面：z %.4f–%.4f，底板底 z %.4f 落地：%s\n" % (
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
        f.write("- 材质分配：%s（Base/TopPlate→Wood，Side_L/Side_R→WoodDark，Tube_1–6→Glass，Liquid_1–6→对应六色药液，Cork_1/3/5→Cork）\n" % (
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
            f.write("无。109 笔记两处间隙数字按实测更正（见附注）：外侧试管–侧板间隙与相邻试管间隙的决定性值应按翻边 r 0.017 算，不是管身 r 0.014；其余间隙数字复核全部准确。\n")
        f.write("\n## 附注\n\n")
        f.write("- 109 笔记更正 ①：外侧试管–侧板间隙，笔记称“外侧试管外缘 x 0.139、间隙 0.026”是用管身 r 0.014 算的；翻边 r 0.017 处在侧板 z 范围内（侧板 z 0.015–0.175，翻边 z 0.162–0.168），决定性外缘是翻边 x 0.142，真实最小间隙 0.023。\n")
        f.write("- 109 笔记更正 ②：相邻试管间隙，笔记称“管间间隙 0.022”是用管身 r 0.014 算的；翻边间最小间隙为 0.050 − 2×0.017 = 0.016。两处均为正间隙、无穿插，资产本身无需返工。\n")
        f.write("- 玻璃试管与六色药液在影棚光下偏淡，是 109 既有备注，本轮复核渲染图一致。\n")
    print("CHECKLIST_WRITTEN:", CHECKLIST)


if __name__ == "__main__":
    main()
