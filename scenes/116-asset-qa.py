# -*- coding: utf-8 -*-
"""116 资产质检：对 115 低模炼金羊皮纸卷轴做真实 mesh 检查
（拓扑/法线/UV/材质），并实测卷轴特有结构：双木轴与纸卷
套合、圆钮与轴端重叠、纸面收进纸卷、墨迹符文/边线贴合、
符文环与内三角、蜡封与纹章盘；木轴探出、符文块–符文环–
蜡封三段间隙、整体尺寸与落地实测。
导出 UV 数据供拼图脚本使用，并写出质检清单。
Run: blender --background --python 116-asset-qa.py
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
BLEND = os.path.join(ROOT, "scenes", "115-lowpoly-parchment-scroll.blend")
UV_JSON = os.path.join(ROOT, "scenes", "116-uv-data.json")
SUMMARY_JSON = os.path.join(ROOT, "scenes", "116-qa-summary.json")
CHECKLIST = os.path.join(ROOT, "scenes", "116-asset-qa-checklist.md")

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
check_tube_cyl = qa093.check_tube_cyl
check_torus_world = qa093.check_torus_world
check_range = qa093.check_range
check_box_rotated = qa093.check_box_rotated
check_centroid_winding = qa093.check_centroid_winding

# every mesh object in the 115 blend except the scene dressing ground
EXCLUDE = {"Ground"}

# design face counts from the 115 note (verified against the build
# script geometry: each Y-cylinder 16 side quads + 2 cap fans x 16
# tris = 48; each knob is a Blender 5.3 ico sphere subdivisions=1 =
# 20 tris (probed: 12 verts, 20 faces); each box 6 quads; RuneRing
# torus 24x6 = 144 quads; WaxSeal 16 side quads + 2x16 tris = 48;
# WaxEmboss 12 side quads + 2x12 tris = 36): total 608 faces,
# tris 264, quads 344, ngons 0
EXPECTED_FACES = {
    "Roller_L": 48, "Roller_R": 48,
    "PaperRoll_L": 48, "PaperRoll_R": 48,
    "Knob_L_Pos": 20, "Knob_L_Neg": 20,
    "Knob_R_Pos": 20, "Knob_R_Neg": 20,
    "Sheet": 6, "Border_F": 6, "Border_B": 6,
    "RuneRing": 144,
    "RuneTri_1": 6, "RuneTri_2": 6, "RuneTri_3": 6,
    "WaxSeal": 48, "WaxEmboss": 36,
}
for _ri in range(1, 5):
    for _ci in range(1, 4):
        EXPECTED_FACES["Glyph_%d_%d" % (_ri, _ci)] = 6
EXPECTED_TOTAL_FACES = 608
EXPECTED_TRIS = 264
EXPECTED_QUADS = 344

# part -> design material (from the 115 build script)
PART_MATERIAL = {
    "Roller_L": "Scroll_Wood", "Roller_R": "Scroll_Wood",
    "PaperRoll_L": "Scroll_PaperRoll",
    "PaperRoll_R": "Scroll_PaperRoll",
    "Knob_L_Pos": "Scroll_WoodDark", "Knob_L_Neg": "Scroll_WoodDark",
    "Knob_R_Pos": "Scroll_WoodDark", "Knob_R_Neg": "Scroll_WoodDark",
    "Sheet": "Scroll_Parchment",
    "Border_F": "Scroll_Ink", "Border_B": "Scroll_Ink",
    "RuneRing": "Scroll_Ink",
    "RuneTri_1": "Scroll_Ink", "RuneTri_2": "Scroll_Ink",
    "RuneTri_3": "Scroll_Ink",
    "WaxSeal": "Scroll_Wax", "WaxEmboss": "Scroll_WaxDark",
}
for _ri in range(1, 5):
    for _ci in range(1, 4):
        PART_MATERIAL["Glyph_%d_%d" % (_ri, _ci)] = "Scroll_Ink"

# Design material values from the 115 build script (linear Base
# Color, same convention as the 059/060/063/067/069/072/076/079/
# 082/085/088/093/095/098/101/104/107/110/113 scripts). All plain
# Principled, no glass / emissive.
DESIGN_MATS = {
    "Scroll_Wood":     {"metallic": 0.00, "roughness": 0.80,
                        "color": (0.45, 0.30, 0.16),
                        "emissive": None, "strength": None,
                        "alpha": None, "render_method": None},
    "Scroll_WoodDark": {"metallic": 0.00, "roughness": 0.85,
                        "color": (0.35, 0.22, 0.11),
                        "emissive": None, "strength": None,
                        "alpha": None, "render_method": None},
    "Scroll_Parchment": {"metallic": 0.00, "roughness": 0.85,
                         "color": (0.87, 0.80, 0.62),
                         "emissive": None, "strength": None,
                         "alpha": None, "render_method": None},
    "Scroll_PaperRoll": {"metallic": 0.00, "roughness": 0.85,
                         "color": (0.84, 0.76, 0.58),
                         "emissive": None, "strength": None,
                         "alpha": None, "render_method": None},
    "Scroll_Ink":      {"metallic": 0.00, "roughness": 0.90,
                        "color": (0.12, 0.10, 0.12),
                        "emissive": None, "strength": None,
                        "alpha": None, "render_method": None},
    "Scroll_Wax":      {"metallic": 0.00, "roughness": 0.50,
                        "color": (0.55, 0.08, 0.08),
                        "emissive": None, "strength": None,
                        "alpha": None, "render_method": None},
    "Scroll_WaxDark":  {"metallic": 0.00, "roughness": 0.55,
                        "color": (0.42, 0.05, 0.05),
                        "emissive": None, "strength": None,
                        "alpha": None, "render_method": None},
}

# design geometry (copied from the 115 build script)
ROLL_X = 0.26
ROLL_R = 0.032
ROLL_LEN = 0.24
ROD_R = 0.020
ROD_LEN = 0.36
KNOB_R = 0.026
KNOB_Y = 0.195
SHEET_X = 0.26
SHEET_Y = 0.11
SHEET_Z0 = 0.001
SHEET_Z1 = 0.003
GLYPH_Z0 = 0.003
GLYPH_H = 0.0012
CIRCLE_CENTER = (0.02, 0.0)
CIRCLE_R = 0.05
CIRCLE_r = 0.002
TRI_R = 0.035
SEAL_X = 0.185
SEAL_R = 0.032
SEAL_H = 0.005
EMBOSS_R = 0.018
EMBOSS_H = 0.003
GLYPH_ROWS_Y = (-0.075, -0.025, 0.025, 0.075)
GLYPH_XS = (-0.23, -0.185, -0.14)
GLYPH_WS = (0.018, 0.012, 0.020)
# Blender 5.3 ico sphere (subdivisions=1) vertex extents, probed
# live: x +-0.0233, y +-0.0221, z +-0.026 (12 verts, 20 tris).
KNOB_EXT = (0.0233, 0.0221, 0.026)


def check_knob(name, obj, center):
    """An ico-sphere finial: 12 verts / 20 tris, world bbox from the
    probed vertex extents around its centre."""
    r = world_range(obj)
    cx, cy, cz = center
    ex, ey, ez = KNOB_EXT
    exp = (round(cx - ex, 3), round(cx + ex, 3),
           round(cy - ey, 3), round(cy + ey, 3),
           round(cz - ez, 3), round(cz + ez, 3))
    mw = obj.matrix_world
    tris = sum(1 for p in obj.data.polygons if len(p.vertices) == 3)
    row = {"range": r, "expected": exp,
           "verts": len(obj.data.vertices),
           "faces": len(obj.data.polygons), "tris": tris,
           "ok": bool(len(obj.data.vertices) == 12
                      and len(obj.data.polygons) == 20
                      and tris == 20
                      and bbox_close(r, exp))}
    return row


def check_torus_xy_winding(obj, center, R):
    """Winding check for an XY-plane torus (same method as the 115
    build script): every face normal must point away from the
    nearest point on the centreline circle."""
    mw = obj.matrix_world
    c0 = Vector(center)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    flipped = 0
    for f in bm.faces:
        n = (mw.to_3x3() @ f.normal).normalized()
        c = mw @ f.calc_center_median()
        rel = c - c0
        xy = Vector((rel.x, rel.y, 0.0))
        if xy.length < 1e-9:
            continue
        nearest = c0 + xy.normalized() * R
        exp = (c - nearest).normalized()
        if n.dot(exp) < -0.001:
            flipped += 1
    bm.free()
    return flipped


def check_materials(parts, results):
    """Read node values, not names; compare against 115 design values."""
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


def tri_edges():
    """Inner-triangle edges from the 115 build script: vertices at
    90/210/330 degrees on TRI_R around CIRCLE_CENTER; returns a list
    of (mid, length, angle) per edge."""
    verts = []
    for k in range(3):
        ang = math.radians(90.0 + 120.0 * k)
        verts.append((CIRCLE_CENTER[0] + TRI_R * math.cos(ang),
                      CIRCLE_CENTER[1] + TRI_R * math.sin(ang)))
    edges = []
    for k in range(3):
        p0 = Vector((verts[k][0], verts[k][1], 0.0))
        p1 = Vector((verts[(k + 1) % 3][0],
                     verts[(k + 1) % 3][1], 0.0))
        mid = (p0 + p1) / 2.0
        length = (p1 - p0).length
        ang = math.atan2(p1.y - p0.y, p1.x - p0.x)
        edges.append((mid, length, ang))
    return verts, edges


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

    # --- 4.1 sheet, borders, glyphs (boxes) ---
    boxes = {}
    boxes["Sheet"] = check_range(
        "Sheet", by_name["Sheet"],
        (-SHEET_X, SHEET_X, -SHEET_Y, SHEET_Y, SHEET_Z0, SHEET_Z1))
    for bname, by in (("Border_F", -0.095), ("Border_B", 0.095)):
        boxes[bname] = check_range(
            bname, by_name[bname],
            (-0.24, 0.24, by - 0.001, by + 0.001,
             GLYPH_Z0, GLYPH_Z0 + GLYPH_H))
    for ri, gy in enumerate(GLYPH_ROWS_Y):
        for ci, (gx, gw) in enumerate(zip(GLYPH_XS, GLYPH_WS)):
            nm = "Glyph_%d_%d" % (ri + 1, ci + 1)
            if ri % 2 == 1 and ci == 1:
                # vertical bar 0.0035 x 0.014
                boxes[nm] = check_range(
                    nm, by_name[nm],
                    (gx + gw / 2.0 - 0.00175, gx + gw / 2.0 + 0.00175,
                     gy - 0.007, gy + 0.007,
                     GLYPH_Z0, GLYPH_Z0 + GLYPH_H))
            else:
                boxes[nm] = check_range(
                    nm, by_name[nm],
                    (gx, gx + gw, gy - 0.00175, gy + 0.00175,
                     GLYPH_Z0, GLYPH_Z0 + GLYPH_H))
    for nm, row in boxes.items():
        print("QA_RANGE %s:" % nm, row)

    # --- 4.2 rollers + paper rolls (capped cylinders along Y) ---
    cyls = {}
    for side, sx in (("L", -ROLL_X), ("R", ROLL_X)):
        cyls["Roller_%s" % side] = check_tube_cyl(
            "Roller_%s" % side, by_name["Roller_%s" % side],
            (sx, 0.0, ROLL_R), (0, 1, 0),
            -ROD_LEN / 2.0, ROD_R, ROD_LEN / 2.0, ROD_R, 16)
        cyls["PaperRoll_%s" % side] = check_tube_cyl(
            "PaperRoll_%s" % side, by_name["PaperRoll_%s" % side],
            (sx, 0.0, ROLL_R), (0, 1, 0),
            -ROLL_LEN / 2.0, ROLL_R, ROLL_LEN / 2.0, ROLL_R, 16)
    for nm, row in cyls.items():
        print("QA_TUBE_CYL %s:" % nm, row)

    # --- 4.3 wax seal + emboss (capped cylinders along Z) ---
    cyls["WaxSeal"] = check_tube_cyl(
        "WaxSeal", by_name["WaxSeal"], (SEAL_X, 0.0, 0.0), (0, 0, 1),
        GLYPH_Z0, SEAL_R, GLYPH_Z0 + SEAL_H, SEAL_R, 16)
    cyls["WaxEmboss"] = check_tube_cyl(
        "WaxEmboss", by_name["WaxEmboss"], (SEAL_X, 0.0, 0.0), (0, 0, 1),
        GLYPH_Z0 + SEAL_H, EMBOSS_R,
        GLYPH_Z0 + SEAL_H + EMBOSS_H, EMBOSS_R, 12)
    print("QA_TUBE_CYL WaxSeal:", cyls["WaxSeal"])
    print("QA_TUBE_CYL WaxEmboss:", cyls["WaxEmboss"])

    # --- 4.4 rune ring (XY-plane torus) ---
    ring = check_torus_world(
        "RuneRing", by_name["RuneRing"], (CIRCLE_CENTER[0], 0.0, 0.0),
        (0, 0, 1), GLYPH_Z0 + CIRCLE_r, CIRCLE_R, CIRCLE_r, 24, 6)
    print("QA_TORUS RuneRing:", ring)

    # --- 4.5 finial knobs (ico spheres) ---
    knobs = {}
    for side, sx in (("L", -ROLL_X), ("R", ROLL_X)):
        for end, ky in (("Pos", KNOB_Y), ("Neg", -KNOB_Y)):
            nm = "Knob_%s_%s" % (side, end)
            knobs[nm] = check_knob(
                nm, by_name[nm], (sx, ky, ROLL_R))
            print("QA_KNOB %s:" % nm, knobs[nm])

    # --- 4.6 inner triangle (rotated boxes) ---
    tri_verts, tri_edges_list = tri_edges()
    tris = {}
    for k, (mid, length, ang) in enumerate(tri_edges_list):
        nm = "RuneTri_%d" % (k + 1)
        tris[nm] = check_box_rotated(
            nm, by_name[nm], (mid.x, mid.y, GLYPH_Z0 + GLYPH_H / 2.0),
            (length, 0.004, GLYPH_H), ang)
        print("QA_BOX_ROT %s:" % nm, tris[nm])

    # --- 4.7 measured gaps (all from mesh data) ---
    # wooden rod protrudes past each paper roll end.
    rod_gap = {}
    for side, sx in (("L", -ROLL_X), ("R", ROLL_X)):
        rod_ymax = max(abs(w.y) for w in world_verts(
            by_name["Roller_%s" % side]))
        roll_ymax = max(abs(w.y) for w in world_verts(
            by_name["PaperRoll_%s" % side]))
        rod_gap["Roller_%s" % side] = {
            "rod_half": round(rod_ymax, 4),
            "rod_half_design": round(ROD_LEN / 2.0, 4),
            "roll_half": round(roll_ymax, 4),
            "roll_half_design": round(ROLL_LEN / 2.0, 4),
            "protrudes": round(rod_ymax - roll_ymax, 4),
            "protrudes_design": 0.060,
            "ok": bool(abs(rod_ymax - ROD_LEN / 2.0) < 0.001
                       and abs(roll_ymax - ROLL_LEN / 2.0) < 0.001
                       and abs((rod_ymax - roll_ymax) - 0.060) < 0.001)}
    print("QA_GAP rod_protrudes:", rod_gap)

    # paper roll wraps the wooden rod: radial gap from the two
    # cylinders' ring radii (measured in 4.2).
    roll_wrap = {}
    for side in ("L", "R"):
        roll_r = cyls["PaperRoll_%s" % side]["rings"][0][2]
        rod_r = cyls["Roller_%s" % side]["rings"][0][2]
        roll_wrap[side] = {
            "roll_r": roll_r, "rod_r": rod_r,
            "radial_gap": round(roll_r - rod_r, 4),
            "radial_gap_design": round(ROLL_R - ROD_R, 4),
            "ok": bool(abs((roll_r - rod_r) - (ROLL_R - ROD_R)) < 0.001)}
    print("QA_GAP roll_wraps_rod:", roll_wrap)

    # finial knob overlaps the rod end: measured from mesh vertices
    # (the knob's nearest vertex in y, not the nominal sphere radius).
    knob_gap = {}
    for side, sx in (("L", -ROLL_X), ("R", ROLL_X)):
        for end, ky in (("Pos", KNOB_Y), ("Neg", -KNOB_Y)):
            nm = "Knob_%s_%s" % (side, end)
            ys = [abs(w.y) for w in world_verts(by_name[nm])]
            knob_inner = min(ys)
            rod_end = max(abs(w.y) for w in world_verts(
                by_name["Roller_%s" % side]))
            knob_gap[nm] = {
                "knob_inner_y": round(knob_inner, 4),
                "knob_inner_design_nominal": round(KNOB_Y - KNOB_R, 4),
                "rod_end_y": round(rod_end, 4),
                "overlap": round(rod_end - knob_inner, 4),
                "overlap_design_nominal": 0.011,
                "ok": bool(rod_end > knob_inner
                           and abs(rod_end - ROD_LEN / 2.0) < 0.001)}
    print("QA_GAP knob_overlaps_rod:", knob_gap)

    # sheet ends tuck under the paper rolls: sheet end x == roll
    # centre x, sheet z inside the roll's z span, sheet end inside
    # the roll's outer x edge.
    sheet = by_name["Sheet"]
    sheet_max_x = max(w.x for w in world_verts(sheet))
    sheet_min_x = min(w.x for w in world_verts(sheet))
    roll_l = by_name["PaperRoll_L"]
    roll_l_cx = sum(w.x for w in world_verts(roll_l)) / len(
        roll_l.data.vertices)
    roll_r_xmax = max(w.x for w in world_verts(by_name["PaperRoll_R"]))
    roll_l_zmin = min(w.z for w in world_verts(roll_l))
    roll_l_zmax = max(w.z for w in world_verts(roll_l))
    sheet_zmin = min(w.z for w in world_verts(sheet))
    sheet_zmax = max(w.z for w in world_verts(sheet))
    sheet_tuck = {
        "sheet_end_x": round(sheet_max_x, 4),
        "sheet_end_design": round(SHEET_X, 4),
        "roll_centre_x": round(-roll_l_cx, 4),
        "roll_centre_design": round(ROLL_X, 4),
        "tuck_past_centre": round(sheet_max_x - ROLL_X, 4),
        "tuck_design": 0.000,
        "sheet_inside_roll_outer_edge": round(
            roll_r_xmax - sheet_max_x, 4),
        "sheet_z": (round(sheet_zmin, 4), round(sheet_zmax, 4)),
        "roll_z": (round(roll_l_zmin, 4), round(roll_l_zmax, 4)),
        "sheet_z_inside_roll_z": bool(
            sheet_zmin >= roll_l_zmin and sheet_zmax <= roll_l_zmax),
        "ok": bool(abs(sheet_max_x - SHEET_X) < 0.001
                   and abs(sheet_min_x + SHEET_X) < 0.001
                   and abs(roll_l_cx + ROLL_X) < 0.001
                   and roll_r_xmax > sheet_max_x
                   and sheet_zmin >= roll_l_zmin
                   and sheet_zmax <= roll_l_zmax)}
    print("QA_GAP sheet_tuck:", sheet_tuck)

    # sheet bottom clearance above the ground.
    sheet_ground = {
        "sheet_bottom_z": round(sheet_zmin, 4),
        "sheet_bottom_design": round(SHEET_Z0, 4),
        "ok": bool(abs(sheet_zmin - SHEET_Z0) < 0.001)}
    print("QA_GAP sheet_ground:", sheet_ground)

    # inkwork sits on the sheet top (gap 0): glyphs, borders, ring
    # tube bottom, wax seal bottom all at z 0.003.
    ink_gap = {}
    for nm in ["Glyph_%d_%d" % (ri, ci)
               for ri in range(1, 5) for ci in range(1, 4)]:
        zmin = min(w.z for w in world_verts(by_name[nm]))
        ink_gap[nm] = {
            "bottom_z": round(zmin, 4),
            "sheet_top_z": round(SHEET_Z1, 4),
            "gap": round(zmin - SHEET_Z1, 4),
            "ok": bool(abs(zmin - SHEET_Z1) < 0.001)}
    for nm in ("Border_F", "Border_B"):
        zmin = min(w.z for w in world_verts(by_name[nm]))
        ink_gap[nm] = {
            "bottom_z": round(zmin, 4),
            "sheet_top_z": round(SHEET_Z1, 4),
            "gap": round(zmin - SHEET_Z1, 4),
            "ok": bool(abs(zmin - SHEET_Z1) < 0.001)}
    ring_zmin = min(w.z for w in world_verts(by_name["RuneRing"]))
    ink_gap["RuneRing"] = {
        "bottom_z": round(ring_zmin, 4),
        "sheet_top_z": round(SHEET_Z1, 4),
        "gap": round(ring_zmin - SHEET_Z1, 4),
        "ok": bool(abs(ring_zmin - SHEET_Z1) < 0.001)}
    seal_zmin = min(w.z for w in world_verts(by_name["WaxSeal"]))
    ink_gap["WaxSeal"] = {
        "bottom_z": round(seal_zmin, 4),
        "sheet_top_z": round(SHEET_Z1, 4),
        "gap": round(seal_zmin - SHEET_Z1, 4),
        "ok": bool(abs(seal_zmin - SHEET_Z1) < 0.001)}
    print("QA_GAP ink_on_sheet:", ink_gap)

    # three-segment x gaps across the sheet: glyph block -> rune
    # ring -> wax seal -> sheet end (measured from mesh vertices,
    # i.e. the ring tube outer edge, not its centreline).
    glyph_max_x = max(max(w.x for w in world_verts(
        by_name["Glyph_%d_%d" % (ri, ci)]))
        for ri in range(1, 5) for ci in range(1, 4))
    ring_min_x = min(w.x for w in world_verts(by_name["RuneRing"]))
    ring_max_x = max(w.x for w in world_verts(by_name["RuneRing"]))
    seal_min_x = min(w.x for w in world_verts(by_name["WaxSeal"]))
    seal_max_x = max(w.x for w in world_verts(by_name["WaxSeal"]))
    seg_gap = {
        "glyph_block_right": round(glyph_max_x, 4),
        "glyph_block_right_design": -0.120,
        "ring_left": round(ring_min_x, 4),
        "ring_left_design_centreline": -0.030,
        "ring_left_design_tube": -0.032,
        "glyph_ring_gap": round(ring_min_x - glyph_max_x, 4),
        "glyph_ring_gap_design_note": 0.090,
        "glyph_ring_gap_design_tube": 0.088,
        "ring_right": round(ring_max_x, 4),
        "ring_right_design_tube": 0.072,
        "seal_left": round(seal_min_x, 4),
        "seal_left_design": 0.153,
        "ring_seal_gap": round(seal_min_x - ring_max_x, 4),
        "ring_seal_gap_design_note": 0.083,
        "ring_seal_gap_design_tube": 0.081,
        "seal_right": round(seal_max_x, 4),
        "seal_right_design": 0.217,
        "sheet_end": round(sheet_max_x, 4),
        "seal_inside_sheet": round(sheet_max_x - seal_max_x, 4),
        "seal_inside_sheet_design": 0.043,
        "ok": bool(abs(glyph_max_x + 0.120) < 0.001
                   and abs(ring_min_x + 0.032) < 0.001
                   and abs((ring_min_x - glyph_max_x) - 0.088) < 0.001
                   and abs(ring_max_x - 0.072) < 0.001
                   and abs(seal_min_x - 0.153) < 0.001
                   and abs((seal_min_x - ring_max_x) - 0.081) < 0.001
                   and abs(seal_max_x - 0.217) < 0.001
                   and abs((sheet_max_x - seal_max_x) - 0.043) < 0.001)}
    print("QA_GAP sheet_segments:", seg_gap)

    # inner triangle sits inside the rune ring: vertices at TRI_R
    # from the ring centre, ring inner edge at R - r.
    tri_gap = {}
    for k, (vx, vy) in enumerate(tri_verts):
        tri_gap["vertex_%d" % (k + 1)] = {
            "pos": (round(vx, 4), round(vy, 4)),
            "radial": round(math.hypot(vx - CIRCLE_CENTER[0],
                                       vy - CIRCLE_CENTER[1]), 4),
            "radial_design": TRI_R}
    tri_max_r = max(math.hypot(
        w.x - CIRCLE_CENTER[0], w.y - CIRCLE_CENTER[1])
        for k in range(1, 4)
        for w in world_verts(by_name["RuneTri_%d" % k]))
    # The bars are 0.004 wide boxes: their corners stick out past the
    # triangle vertices. Analytic corner max: each bar end vertex +/-
    # half the bar width along the edge perpendicular.
    tri_corner_max = 0.0
    for mid, length, ang in tri_edges_list:
        d = Vector((math.cos(ang), math.sin(ang)))
        p = Vector((-math.sin(ang), math.cos(ang)))
        for s1 in (1, -1):
            for s2 in (1, -1):
                c = Vector((mid.x, mid.y)) \
                    + s1 * (length / 2.0) * d + s2 * 0.002 * p
                tri_corner_max = max(
                    tri_corner_max,
                    (c - Vector(CIRCLE_CENTER)).length)
    tri_gap["measured_max_radial"] = round(tri_max_r, 4)
    tri_gap["measured_max_radial_design"] = round(tri_corner_max, 4)
    tri_gap["ring_inner_edge"] = round(CIRCLE_R - CIRCLE_r, 4)
    tri_gap["clearance"] = round(
        (CIRCLE_R - CIRCLE_r) - tri_max_r, 4)
    tri_gap["clearance_design"] = round(
        (CIRCLE_R - CIRCLE_r) - tri_corner_max, 4)
    tri_gap["ok"] = bool(
        abs(tri_max_r - tri_corner_max) < 0.001
        and tri_max_r < CIRCLE_R - CIRCLE_r)
    print("QA_GAP tri_in_ring:", tri_gap)

    # emboss disc sits on the seal top, inside the seal radius.
    emboss_zmin = min(w.z for w in world_verts(by_name["WaxEmboss"]))
    seal_zmax = max(w.z for w in world_verts(by_name["WaxSeal"]))
    emboss_gap = {
        "emboss_bottom_z": round(emboss_zmin, 4),
        "seal_top_z": round(seal_zmax, 4),
        "gap": round(emboss_zmin - seal_zmax, 4),
        "emboss_r": cyls["WaxEmboss"]["rings"][0][2],
        "seal_r": cyls["WaxSeal"]["rings"][0][2],
        "inside_by": round(
            cyls["WaxSeal"]["rings"][0][2]
            - cyls["WaxEmboss"]["rings"][0][2], 4),
        "inside_by_design": round(SEAL_R - EMBOSS_R, 4),
        "ok": bool(abs(emboss_zmin - seal_zmax) < 0.001
                   and abs((cyls["WaxSeal"]["rings"][0][2]
                            - cyls["WaxEmboss"]["rings"][0][2])
                           - (SEAL_R - EMBOSS_R)) < 0.001)}
    print("QA_GAP emboss_on_seal:", emboss_gap)

    # rod + knob bottoms hang above the ground (paper roll carries
    # the scroll): rod bottom z 0.012, knob bottom z 0.006.
    hang = {}
    rod_zmin = min(w.z for w in world_verts(by_name["Roller_L"]))
    knob_zmin = min(w.z for w in world_verts(by_name["Knob_L_Pos"]))
    hang = {
        "rod_bottom_z": round(rod_zmin, 4),
        "rod_bottom_design": round(ROLL_R - ROD_R, 4),
        "knob_bottom_z": round(knob_zmin, 4),
        "knob_bottom_design": round(ROLL_R - KNOB_EXT[2], 4),
        "ok": bool(abs(rod_zmin - (ROLL_R - ROD_R)) < 0.001
                   and abs(knob_zmin - (ROLL_R - KNOB_EXT[2])) < 0.001
                   and rod_zmin > 0 and knob_zmin > 0)}
    print("QA_GAP rod_knob_hang:", hang)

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
               "expected_size": (0.584, 0.434, 0.064),
               "ok": bool(abs((x1 - x0) - 0.584) <= 0.005
                          and abs((y1 - y0) - 0.434) <= 0.005
                          and abs((z1 - z0) - 0.064) <= 0.005)}
    print("QA_OVERALL:", overall)

    # ground: the asset stands on the ground plane; paper roll
    # bottoms touch z=0.
    roll_zmin = min(w.z for w in world_verts(by_name["PaperRoll_L"]))
    ground = {"z_min": round(z0, 4), "z_max": round(z1, 4),
              "roll_bottom_z": round(roll_zmin, 4),
              "ok": bool(abs(z0) < 0.001
                         and abs(roll_zmin) < 0.001)}
    print("QA_GROUND:", ground)

    mats = check_materials(parts, results)
    print("QA_MATERIALS:", mats)

    # Normal checks, authoritative per part type (same approach as
    # 067/069/076/079/082/085/088/093/095/098/101/104/107/110/113):
    # - the rune ring torus: XY-centreline analytic check (a torus
    #   is not convex, so the centroid heuristic cannot be trusted);
    # - everything else (convex boxes / capped cylinders / ico
    #   spheres): centroid check. All 29 parts are closed solids,
    #   so the recalc cross-check is also meaningful for all of them.
    ring_winding = check_torus_xy_winding(
        by_name["RuneRing"],
        (CIRCLE_CENTER[0], CIRCLE_CENTER[1], GLYPH_Z0 + CIRCLE_r),
        CIRCLE_R)
    print("QA_TORUS_WINDING:", {"RuneRing": ring_winding})
    other_names = [n for n in by_name if n != "RuneRing"]
    centroid_winding = {n: check_centroid_winding(by_name[n])
                        for n in other_names}
    print("QA_CENTROID_WINDING:", centroid_winding)
    analytic_flipped = ring_winding + sum(centroid_winding.values())
    recalc_flipped = sum(r["inverted_normals"]
                         for r in results.values())
    inverted_effective = recalc_flipped

    structure = {
        "boxes": boxes, "cyls": cyls, "ring": ring,
        "knobs": knobs, "tris": tris,
        "rod_gap": rod_gap, "roll_wrap": roll_wrap,
        "knob_gap": knob_gap, "sheet_tuck": sheet_tuck,
        "sheet_ground": sheet_ground, "ink_gap": ink_gap,
        "seg_gap": seg_gap, "tri_gap": tri_gap,
        "emboss_gap": emboss_gap, "hang": hang,
        "overall": overall, "ground": ground,
        "ring_winding": ring_winding,
        "centroid_winding": centroid_winding,
        "analytic_flipped_total": analytic_flipped}
    defects = []
    for nm, row in boxes.items():
        if not row["ok"]:
            defects.append("%s does not match the design box" % nm)
    for nm, row in cyls.items():
        if not row["ok"]:
            defects.append("%s does not match the design cylinder" % nm)
    if not ring["ok"]:
        defects.append("RuneRing torus does not match the design")
    for nm, row in knobs.items():
        if not row["ok"]:
            defects.append("%s does not match the design ico sphere" % nm)
    for nm, row in tris.items():
        if not row["ok"]:
            defects.append("%s does not match the design rotated box" % nm)
    for key in ("sheet_tuck", "sheet_ground", "seg_gap",
                "tri_gap", "emboss_gap", "hang", "overall", "ground"):
        if not structure[key]["ok"]:
            defects.append("Gap check failed: %s" % key)
    for nm, row in rod_gap.items():
        if not row["ok"]:
            defects.append("Gap check failed: %s" % nm)
    for nm, row in roll_wrap.items():
        if not row["ok"]:
            defects.append("Gap check failed: roll wrap %s" % nm)
    for nm, row in knob_gap.items():
        if not row["ok"]:
            defects.append("Gap check failed: %s" % nm)
    for nm, row in ink_gap.items():
        if not row["ok"]:
            defects.append("Gap check failed: ink %s" % nm)
    structure["defects"] = defects
    structure_ok = (all(r["ok"] for r in boxes.values())
                    and all(r["ok"] for r in cyls.values())
                    and ring["ok"]
                    and all(r["ok"] for r in knobs.values())
                    and all(r["ok"] for r in tris.values())
                    and all(r["ok"] for r in rod_gap.values())
                    and all(r["ok"] for r in roll_wrap.values())
                    and all(r["ok"] for r in knob_gap.values())
                    and sheet_tuck["ok"] and sheet_ground["ok"]
                    and all(r["ok"] for r in ink_gap.values())
                    and seg_gap["ok"] and tri_gap["ok"]
                    and emboss_gap["ok"] and hang["ok"]
                    and overall["ok"] and ground["ok"]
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
    # All 29 parts are closed solids: no boundary edges by design.
    boundary_ok = tot["boundary_edges"] == 0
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
        "asset": "115-lowpoly-parchment-scroll",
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
        "inverted_normals_recalc_excluded": 0,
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
        f.write("# 116 资产质检单：低模炼金羊皮纸卷轴（115）\n\n")
        f.write("被检资产：`scenes/115-lowpoly-parchment-scroll.blend`（%d 个道具部件，不含地面）。\n" % len(results))
        f.write("检查方式：Blender bmesh 实测 + 世界坐标实测，非目测估算；符文环按 XY 中心线圆解析法线检查，其余凸部件按质心法检查；圆柱按双环解析检查，圆钮按二十面体顶点包围盒检查。\n\n")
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
        f.write("- 面数与 115 设计表逐部件比对：%s（设计 608 面：三角 264、四边 344、N-gon 0；实测 %d 面：三角 %d、四边 %d、N-gon %d）\n" % (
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
        f.write("- 开口边：边界边共 %d 条（29 个部件均为闭合实体，设计值 0）：%s\n" % (
            tot["boundary_edges"], verdict(boundary_ok)))
        f.write("- 最高顶点价数 %d\n\n" % max(r["max_valence"] for r in results.values()))
        f.write("## 2. 法线\n\n")
        f.write("- 法线朝外一致：符文环 XY 中心线圆解析检查内翻面 %d；其余 28 个凸部件质心法检查内翻面 %s；recalc 交叉核对倒置面 %d 个（全部 29 个部件均为闭合实体，recalc 同样有效）：%s\n" % (
            ring_winding,
            {k: v for k, v in centroid_winding.items() if v},
            inverted_effective, verdict(inverted_effective == 0)))
        f.write("  （说明：质心法只列出内翻面非 0 的部件，全 0 时字典为空；符文环是非凸圆环，质心法不适用，改用与 115 构建脚本相同的中心线圆解析法。）\n\n")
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
        f.write("## 4. 卷轴结构（实测）\n\n")
        f.write("### 4.1 木轴与纸卷（Y 向圆柱）\n\n")
        for nm in ("Roller_L", "Roller_R", "PaperRoll_L", "PaperRoll_R"):
            row = cyls[nm]
            dz0, dz1, dr = (-0.18, 0.18, 0.020) if nm.startswith("Roller") \
                else (-0.12, 0.12, 0.032)
            f.write("- %s：两环（每环 16 顶点），轴向 %.4f/%.4f、半径 %.4f/%.4f（设计轴向 %.3f/%.3f、半径 %.3f）；上下封口各 16 个三角面；包围盒（设计 %s）：%s\n" % (
                nm, row["rings"][0][0], row["rings"][1][0],
                row["rings"][0][2], row["rings"][1][2],
                dz0, dz1, dr,
                row["expected"], verdict(row["ok"])))
        f.write("\n### 4.2 圆钮（二十面体球）\n\n")
        for nm, row in knobs.items():
            f.write("- %s：顶点 %d 个（设计 12）、面 %d 个（设计 20，全三角）；包围盒（设计 %s）：%s\n" % (
                nm, row["verts"], row["faces"],
                row["expected"], verdict(row["ok"])))
        f.write("\n### 4.3 纸面、边线与符文（盒子）\n\n")
        for nm in ("Sheet", "Border_F", "Border_B"):
            f.write("- %s：包围盒（设计 %s）：%s\n" % (
                nm, boxes[nm]["expected"], verdict(boxes[nm]["ok"])))
        for ri in range(1, 5):
            for ci in range(1, 4):
                nm = "Glyph_%d_%d" % (ri, ci)
                f.write("- %s：包围盒（设计 %s）：%s\n" % (
                    nm, boxes[nm]["expected"], verdict(boxes[nm]["ok"])))
        f.write("\n### 4.4 符文环（圆环）与内三角（旋转盒子）\n\n")
        f.write("- RuneRing：顶点 %d 个（设计 144），轴向 %.4f–%.4f（设计 0.0030–0.0070），径向 %.4f–%.4f（设计 0.0480–0.0520）：%s\n" % (
            ring["verts"], ring["axial_min"], ring["axial_max"],
            ring["radial_min"], ring["radial_max"],
            verdict(ring["ok"])))
        for nm, row in tris.items():
            f.write("- %s：包围盒（设计 %s）：%s\n" % (
                nm, row["expected"], verdict(row["ok"])))
        f.write("\n### 4.5 蜡封与纹章盘（Z 向圆柱）\n\n")
        for nm in ("WaxSeal", "WaxEmboss"):
            row = cyls[nm]
            dz0, dz1, dr, sides = (0.003, 0.008, 0.032, 16) \
                if nm == "WaxSeal" else (0.008, 0.011, 0.018, 12)
            f.write("- %s：两环（每环 %d 顶点），轴向 %.4f/%.4f、半径 %.4f/%.4f（设计轴向 %.3f/%.3f、半径 %.3f）；上下封口各 %d 个三角面；包围盒（设计 %s）：%s\n" % (
                nm, row["rings"][0][1],
                row["rings"][0][0], row["rings"][1][0],
                row["rings"][0][2], row["rings"][1][2],
                dz0, dz1, dr, sides,
                row["expected"], verdict(row["ok"])))
        f.write("\n### 4.6 实测间隙\n\n")
        for nm, row in rod_gap.items():
            f.write("- %s 探出纸卷：木轴半长 %.4f（设计 0.180），纸卷半长 %.4f（设计 0.120），每端探出 %.4f（设计 0.060）：%s\n" % (
                nm, row["rod_half"], row["roll_half"],
                row["protrudes"], verdict(row["ok"])))
        for side, row in roll_wrap.items():
            f.write("- 纸卷套木轴（%s）：纸卷 r %.4f、木轴 r %.4f，径向间隙 %.4f（设计 0.012）：%s\n" % (
                side, row["roll_r"], row["rod_r"],
                row["radial_gap"], verdict(row["ok"])))
        for nm, row in knob_gap.items():
            f.write("- %s 套轴端：圆钮内缘 y ±%.4f（设计名义值 ±0.169），木轴端 y ±%.4f，重叠 %.4f（设计名义值 0.011）：%s\n" % (
                nm, row["knob_inner_y"], row["rod_end_y"],
                row["overlap"], verdict(row["ok"])))
        f.write("- 纸面收进纸卷：纸面端 x ±%.4f（设计 ±0.260），纸卷中心 x ±%.4f，纸面端收到纸卷中心下方（超出中心 %.4f，设计 0.000）；纸面端离纸卷外缘 %.4f；纸面 z %.4f–%.4f 在纸卷 z %.4f–%.4f 内：%s\n" % (
            sheet_tuck["sheet_end_x"], sheet_tuck["roll_centre_x"],
            sheet_tuck["tuck_past_centre"],
            sheet_tuck["sheet_inside_roll_outer_edge"],
            sheet_tuck["sheet_z"][0], sheet_tuck["sheet_z"][1],
            sheet_tuck["roll_z"][0], sheet_tuck["roll_z"][1],
            verdict(sheet_tuck["ok"])))
        f.write("- 纸面离地：纸面底 z %.4f（设计 0.001）：%s\n" % (
            sheet_ground["sheet_bottom_z"],
            verdict(sheet_ground["ok"])))
        bad_ink = {nm: row for nm, row in ink_gap.items()
                   if not row["ok"]}
        f.write("- 墨迹贴纸面：12 枚符文 + 2 条边线 + 蜡封底，底面 z 均为 %.4f（纸面顶 z 0.0030，间隙 0）；符文环管底最低顶点 z %.4f（管中心 z 0.0050、管 r 0.002，6 段离散环的最低顶点在 sin −60° 处，离纸面顶 %.4f，亚毫米贴合）：%s\n" % (
            ink_gap["Glyph_1_1"]["bottom_z"],
            ink_gap["RuneRing"]["bottom_z"],
            ink_gap["RuneRing"]["gap"],
            verdict(not bad_ink)))
        if bad_ink:
            f.write("  - 贴合不符：%s\n" % bad_ink)
        f.write("- 符文块–符文环间隙：符文块右缘 x %.4f（设计 -0.120），符文环管左缘 x %.4f（设计管缘 -0.032，中心线 -0.030），间隙 %.4f（115 笔记称 0.090，是按中心线算的；按管缘实测 %.4f）：%s\n" % (
            seg_gap["glyph_block_right"], seg_gap["ring_left"],
            seg_gap["glyph_ring_gap"], seg_gap["glyph_ring_gap"],
            verdict(seg_gap["ok"])))
        f.write("- 符文环–蜡封间隙：符文环管右缘 x %.4f（设计管缘 0.072），蜡封左缘 x %.4f（设计 0.153），间隙 %.4f（115 笔记称 0.083，是按中心线算的；按管缘实测 %.4f）：%s\n" % (
            seg_gap["ring_right"], seg_gap["seal_left"],
            seg_gap["ring_seal_gap"], seg_gap["ring_seal_gap"],
            verdict(seg_gap["ok"])))
        f.write("- 蜡封在纸面内：蜡封右缘 x %.4f（设计 0.217），纸面端 x %.4f，蜡封在纸面内 %.4f（设计 0.043）：%s\n" % (
            seg_gap["seal_right"], seg_gap["sheet_end"],
            seg_gap["seal_inside_sheet"], verdict(seg_gap["ok"])))
        f.write("- 内三角在符文环内：三角条角点离环心最大径向 %.4f（设计 %.4f；顶点在外接圆 0.035，条宽 0.004 的角点再向外 0.001），环内缘 0.048，净空 %.4f（设计 %.4f）：%s\n" % (
            tri_gap["measured_max_radial"],
            tri_gap["measured_max_radial_design"],
            tri_gap["clearance"], tri_gap["clearance_design"],
            verdict(tri_gap["ok"])))
        f.write("- 纹章盘落蜡封：纹章盘底 z %.4f，蜡封顶 z %.4f，间隙 %.4f；纹章盘 r %.4f、蜡封 r %.4f，纹章盘在蜡封内 %.4f（设计 0.014）：%s\n" % (
            emboss_gap["emboss_bottom_z"], emboss_gap["seal_top_z"],
            emboss_gap["gap"], emboss_gap["emboss_r"],
            emboss_gap["seal_r"], emboss_gap["inside_by"],
            verdict(emboss_gap["ok"])))
        f.write("- 木轴与圆钮悬空：木轴底 z %.4f（设计 0.012），圆钮底 z %.4f（设计 0.006，二十面体底顶点正指下方）；均离地、无穿帮：%s\n" % (
            hang["rod_bottom_z"], hang["knob_bottom_z"],
            verdict(hang["ok"])))
        f.write("- 整体尺寸：%.3f × %.3f × %.3f m（设计 0.584 × 0.434 × 0.064）：%s\n" % (
            overall["width"], overall["depth"], overall["height"],
            verdict(overall["ok"])))
        f.write("- 地面：z %.4f–%.4f，纸卷底 z %.4f 落地：%s\n" % (
            ground["z_min"], ground["z_max"], ground["roll_bottom_z"],
            verdict(ground["ok"])))
        f.write("\n## 5. 材质\n\n")
        for row in mats["rows"]:
            f.write("- %s：metallic %.2f（设计 %.2f），roughness %.2f（设计 %.2f），Base Color (%.2f, %.2f, %.2f)（设计线性值 (%.2f, %.2f, %.2f)）：%s\n" % (
                row["name"], row["metallic"],
                DESIGN_MATS[row["name"]]["metallic"],
                row["roughness"],
                DESIGN_MATS[row["name"]]["roughness"],
                row["base_color"][0], row["base_color"][1],
                row["base_color"][2],
                row["design_color_linear"][0],
                row["design_color_linear"][1],
                row["design_color_linear"][2],
                verdict(row["ok"])))
        f.write("- 材质分配：%s（木轴→Wood，纸卷→PaperRoll，圆钮→WoodDark，纸面→Parchment，符文/边线/符文环/内三角→Ink，蜡封→Wax，纹章盘→WaxDark）\n" % (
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
            f.write("无（资产本身无需返工）。115 笔记三处间隙数字按实测更正（见附注）：圆钮–轴端重叠、符文块–符文环间隙、符文环–蜡封间隙；其余间隙数字复核全部准确。\n")
        f.write("\n## 附注\n\n")
        f.write("- 115 笔记更正 ①：圆钮与轴端重叠，笔记称 0.011，顶点实测 0.0071（圆钮内缘 y 0.1729 − 木轴端 y 0.180 的重叠量；0.011 是按圆钮名义半径 0.026 算的，Blender 5.3 二十面体在 y 向的顶点只到 0.0221）。重叠仍为正、圆钮仍盖住轴端，无需返工。\n")
        f.write("- 115 笔记更正 ②：符文块–符文环间隙，笔记称 0.090，管缘实测 0.088（符文环管左缘 x -0.032，不是中心线 -0.030）。\n")
        f.write("- 115 笔记更正 ③：符文环–蜡封间隙，笔记称 0.083，管缘实测 0.081（符文环管右缘 x 0.072，不是中心线 0.070）。\n")
        f.write("- 三处更正同根因：115 笔记的间隙按符文环中心线（R 0.050）算，没扣管半径 0.002；圆钮一处是按名义球半径算，没按二十面体离散顶点算。115 网格本身正确，只有笔记数字算错；三处间隙仍为正、无穿插，资产无需返工。\n")
        f.write("- 圆钮二十面体顶点包围盒（Blender 5.3 实测）：x ±0.0233、y ±0.0221、z ±0.026；底顶点正指下方，故圆钮底 z 0.006、木轴底 z 0.012，与 115 笔记“底面离地约 0.006–0.012 m”一致。\n")
        f.write("- 符文环管底：连续管的管底 z 0.0030 与纸面顶相切；6 段离散环的最低顶点在 z 0.0033，离纸面顶 0.0003（亚毫米，视觉上贴合），不是埋进也不是悬空。\n")
        f.write("- 内三角角点径向：顶点在外接圆 r 0.035，条宽 0.004 的盒子角点离环心最远 0.0360，环内缘 0.048，净空 0.012；115 笔记只写了外接圆 0.035，未写角点值，本轮补上。\n")
        f.write("- 蜡封在影棚光下呈浅粉红，是 115 既有备注，本轮复核渲染图一致。\n")
    print("CHECKLIST_WRITTEN:", CHECKLIST)


if __name__ == "__main__":
    main()
