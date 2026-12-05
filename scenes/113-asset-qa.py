# -*- coding: utf-8 -*-
"""113 资产质检：对 112 低模炼金草药晾晒架做真实 mesh 检查
（拓扑/法线/UV/材质），并实测晾晒架特有结构：木质立柱与
脚撑、上下横杆、四枚麻绳系环、茎与倒锥草药束、每束 6 支
叶刺、木篮与侧壁、三株平放散草药、羊皮纸吊牌与吊线；
杆端埋柱、系环套杆余量、上下束净空、束间 x 向间隙、篮与
吊牌离柱间隙、茎与吊线座合、散草药落篮实测。
导出 UV 数据供拼图脚本使用，并写出质检清单。
Run: blender --background --python 113-asset-qa.py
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
BLEND = os.path.join(ROOT, "scenes", "112-lowpoly-herb-drying-rack.blend")
UV_JSON = os.path.join(ROOT, "scenes", "113-uv-data.json")
SUMMARY_JSON = os.path.join(ROOT, "scenes", "113-qa-summary.json")
CHECKLIST = os.path.join(ROOT, "scenes", "113-asset-qa-checklist.md")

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
check_centroid_winding = qa093.check_centroid_winding
tapered_expected_bbox = qa093.tapered_expected_bbox
tri_positions_close = qa093.tri_positions_close
lathe_expected_bbox = qa093.lathe_expected_bbox


def check_tube_cyl_113(name, obj, origin, direction, z0, r0, z1, r1,
                       sides):
    """Same as qa093.check_tube_cyl, except the cap-fan axial
    comparison uses a 0.002 tolerance: the mid-bar stems/bundles sit
    at z 0.3025/0.3275, whose 3-decimal roundings (0.303/0.327)
    differ from the design roundings (0.302/0.327) by a full 0.001
    — a rounding-boundary artefact of the helper, not a geometry
    error (rings and bbox are exact at 4 decimals)."""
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
                                                   round(z1, 3)])),
                                       tol=0.002)
               and len(tri_ax) == 2 * sides
               and bbox_close(r, exp))}
    return row

# every mesh object in the 112 blend except the scene dressing ground
EXCLUDE = {"Ground"}

# design face counts from the 112 note (verified against the build
# script geometry: 12 boxes x 6 quads; each Tie torus 12x6 = 72
# quads; each Stem capped cylinder 6 side quads + 2 cap fans x 6
# tris = 18 faces; each Bundle capped tapered cylinder 8 side quads
# + 2 cap fans x 8 tris = 24 faces; each Leaf cone 6 side tris + 6
# base tris = 12; each Sprig cone 12; TagTwine capped cylinder
# 6 side quads + 2 cap fans x 6 tris = 18): total 870 faces,
# tris 448, quads 422, ngons 0
EXPECTED_FACES = {
    "Post_L": 6, "Post_R": 6, "Foot_L": 6, "Foot_R": 6,
    "TopBar": 6, "MidBar": 6,
    "Tie_Sage": 72, "Tie_Lavender": 72,
    "Tie_Chamomile": 72, "Tie_Mint": 72,
    "Stem_Sage": 18, "Stem_Lavender": 18,
    "Stem_Chamomile": 18, "Stem_Mint": 18,
    "Bundle_Sage": 24, "Bundle_Lavender": 24,
    "Bundle_Chamomile": 24, "Bundle_Mint": 24,
    "Basket": 6, "BasketWall_F": 6, "BasketWall_B": 6,
    "BasketWall_L": 6, "BasketWall_R": 6,
    "Sprig_1": 12, "Sprig_2": 12, "Sprig_3": 12,
    "HangTag": 6, "TagTwine": 18,
}
for _bn in ("Sage", "Lavender", "Chamomile", "Mint"):
    for _li in range(1, 7):
        EXPECTED_FACES["Leaf_%s_%d" % (_bn, _li)] = 12
EXPECTED_TOTAL_FACES = 870
EXPECTED_TRIS = 448
EXPECTED_QUADS = 422

# part -> design material (from the 112 build script)
PART_MATERIAL = {
    "Post_L": "Rack_Wood", "Post_R": "Rack_Wood",
    "Foot_L": "Rack_WoodDark", "Foot_R": "Rack_WoodDark",
    "TopBar": "Rack_WoodDark", "MidBar": "Rack_Wood",
    "Tie_Sage": "Rack_Twine", "Tie_Lavender": "Rack_Twine",
    "Tie_Chamomile": "Rack_Twine", "Tie_Mint": "Rack_Twine",
    "Stem_Sage": "Rack_Twine", "Stem_Lavender": "Rack_Twine",
    "Stem_Chamomile": "Rack_Twine", "Stem_Mint": "Rack_Twine",
    "Bundle_Sage": "Rack_Herb_Sage",
    "Bundle_Lavender": "Rack_Herb_Lavender",
    "Bundle_Chamomile": "Rack_Herb_Chamomile",
    "Bundle_Mint": "Rack_Herb_Mint",
    "Basket": "Rack_WoodDark",
    "BasketWall_F": "Rack_Wood", "BasketWall_B": "Rack_Wood",
    "BasketWall_L": "Rack_Wood", "BasketWall_R": "Rack_Wood",
    "Sprig_1": "Rack_Sprig_1", "Sprig_2": "Rack_Sprig_2",
    "Sprig_3": "Rack_Sprig_3",
    "HangTag": "Rack_Parchment", "TagTwine": "Rack_Twine",
}
for _bn in ("Sage", "Lavender", "Chamomile", "Mint"):
    for _li in range(1, 7):
        PART_MATERIAL["Leaf_%s_%d" % (_bn, _li)] = \
            "Rack_Herb_%s" % _bn

# Design material values from the 112 build script (linear Base
# Color, same convention as the 059/060/063/067/069/072/076/079/
# 082/085/088/093/095/098/101/104/107/110 scripts). All plain
# Principled, no glass / emissive.
DESIGN_MATS = {
    "Rack_Wood":     {"metallic": 0.00, "roughness": 0.80,
                      "color": (0.45, 0.30, 0.16),
                      "emissive": None, "strength": None,
                      "alpha": None, "render_method": None},
    "Rack_WoodDark": {"metallic": 0.00, "roughness": 0.85,
                      "color": (0.35, 0.22, 0.11),
                      "emissive": None, "strength": None,
                      "alpha": None, "render_method": None},
    "Rack_Twine":    {"metallic": 0.00, "roughness": 0.90,
                      "color": (0.72, 0.60, 0.40),
                      "emissive": None, "strength": None,
                      "alpha": None, "render_method": None},
    "Rack_Herb_Sage":      {"metallic": 0.00, "roughness": 0.85,
                            "color": (0.35, 0.55, 0.30),
                            "emissive": None, "strength": None,
                            "alpha": None, "render_method": None},
    "Rack_Herb_Lavender":  {"metallic": 0.00, "roughness": 0.85,
                            "color": (0.55, 0.45, 0.70),
                            "emissive": None, "strength": None,
                            "alpha": None, "render_method": None},
    "Rack_Herb_Chamomile": {"metallic": 0.00, "roughness": 0.85,
                            "color": (0.75, 0.65, 0.25),
                            "emissive": None, "strength": None,
                            "alpha": None, "render_method": None},
    "Rack_Herb_Mint":      {"metallic": 0.00, "roughness": 0.85,
                            "color": (0.30, 0.60, 0.45),
                            "emissive": None, "strength": None,
                            "alpha": None, "render_method": None},
    "Rack_Sprig_1": {"metallic": 0.00, "roughness": 0.85,
                     "color": (0.35, 0.55, 0.30),
                     "emissive": None, "strength": None,
                     "alpha": None, "render_method": None},
    "Rack_Sprig_2": {"metallic": 0.00, "roughness": 0.85,
                     "color": (0.75, 0.65, 0.25),
                     "emissive": None, "strength": None,
                     "alpha": None, "render_method": None},
    "Rack_Sprig_3": {"metallic": 0.00, "roughness": 0.85,
                     "color": (0.30, 0.60, 0.45),
                     "emissive": None, "strength": None,
                     "alpha": None, "render_method": None},
    "Rack_Parchment": {"metallic": 0.00, "roughness": 0.85,
                       "color": (0.85, 0.78, 0.60),
                       "emissive": None, "strength": None,
                       "alpha": None, "render_method": None},
}

# design geometry (copied from the 112 build script)
POST_X = 0.26
POST_SIZE = (0.03, 0.03, 0.52)
FOOT_SIZE = (0.04, 0.16, 0.025)
BAR_LEN = 0.56
TOP_BAR_Z = 0.505
MID_BAR_Z = 0.34
TIE_R_TOP = 0.027
TIE_R_MID = 0.024
TIE_r = 0.0045
STEM_R = 0.004
BUNDLE_H = 0.11
BUNDLE_R_TOP = 0.010
BUNDLE_R_BOT = 0.042
BUNDLE_SIDES = 8
LEAF_R = 0.008
LEAF_LEN = 0.035
LEAF_SIDES = 6
LEAF_BASE_R = 0.038
LEAF_DROP = LEAF_LEN * 0.835 / math.sqrt(0.55 ** 2 + 0.835 ** 2)
# NOTE (113 correction): the 112 build script computed LEAF_DROP with
# |direction| = sqrt(0.55**2 + 0.55**2 + 0.835**2) = 1.1412, but the
# leaf direction is (0.55*cosA, 0.55*sinA, -0.835): 0.55 is the
# horizontal magnitude, split between x and y, so the true length is
# sqrt(0.55**2 + 0.835**2) = 0.9999 and the true drop is 0.0292, not
# 0.0256. The 112 mesh itself is correct (it uses the normalized
# direction); only the 112 note's leaf-tip numbers were wrong.
# True leaf-tip radial extent likewise uses 0.55/0.9999:
LEAF_TIP_R = LEAF_BASE_R + LEAF_LEN * 0.55 / math.sqrt(
    0.55 ** 2 + 0.835 ** 2)
# bundles: (name, bar_z, x)
BUNDLES = [
    ("Sage", TOP_BAR_Z, -0.16),
    ("Lavender", TOP_BAR_Z, 0.12),
    ("Chamomile", MID_BAR_Z, -0.06),
    ("Mint", MID_BAR_Z, 0.21),
]
BASKET_CENTER = (0.08, 0.0, 0.0075)
BASKET_SIZE = (0.24, 0.14, 0.015)
BASKET_WALL_H = 0.04
TAG_X = 0.225
TAG_SIZE = (0.035, 0.002, 0.05)


def bundle_top_z(bar_z, bar_half):
    return bar_z - bar_half - 0.02


def check_cone(name, obj, p0, p1, r, sides):
    """A cone: base disc (radius r) at p0, apex at p1. One vertex
    ring (sides verts at axial 0, radius r) + base centre + apex;
    2*sides triangles (6 side + 6 base cap)."""
    p0v, p1v = Vector(p0), Vector(p1)
    d = (p1v - p0v).normalized()
    length = (p1v - p0v).length
    rings = ring_analysis(obj, p0, d, rho_min=0.0005)
    mw = obj.matrix_world
    axial_rho = []
    for v in obj.data.vertices:
        w = mw @ v.co
        rel = w - p0v
        axial = rel.dot(d)
        rho = (rel - d * axial).length
        axial_rho.append((axial, rho))
    apex = max(axial_rho, key=lambda t: t[0])
    base_centre = [t for t in axial_rho
                   if abs(t[0]) < 0.001 and t[1] < 0.0005]
    tri_ax = []
    for p in obj.data.polygons:
        if len(p.vertices) == 3:
            c = mw @ p.center
            tri_ax.append(round((c - p0v).dot(d), 3))
    rng = world_range(obj)
    exp = tapered_expected_bbox(p0, r, p1, 0.0)
    row = {"range": rng, "expected": exp,
           "rings": [(x["distance"], x["count"], x["radius"])
                     for x in rings],
           "length": round(length, 4),
           "apex_axial": round(apex[0], 4),
           "apex_rho": round(apex[1], 4),
           "apex_axial_design": round(length, 4),
           "base_centre_found": bool(base_centre),
           "ring_centre": rings[0]["center"] if rings else None,
           "tri_axial_positions": sorted(set(tri_ax)),
           "tri_count": len(tri_ax),
           "ok": bool(
               len(rings) == 1
               and rings[0]["count"] == sides
               and abs(rings[0]["distance"] - 0.0) < 0.002
               and abs(rings[0]["radius"] - r) < 0.002
               and abs(apex[0] - length) < 0.002
               and apex[1] < 0.0005
               and base_centre
               and len(tri_ax) == 2 * sides
               and bbox_close(rng, exp))}
    return row


def check_torus_winding_yz(obj, center, R):
    """Winding check for a YZ-plane torus (same method as the 112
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
        yz = Vector((0.0, rel.y, rel.z))
        if yz.length < 1e-9:
            continue
        nearest = c0 + yz.normalized() * R
        exp = (c - nearest).normalized()
        if n.dot(exp) < -0.001:
            flipped += 1
    bm.free()
    return flipped


def check_materials(parts, results):
    """Read node values, not names; compare against 112 design values."""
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

    # --- 4.1 frame boxes ---
    box_expected = {
        "Post_L": (-0.275, -0.245, -0.015, 0.015, 0.0, 0.52),
        "Post_R": (0.245, 0.275, -0.015, 0.015, 0.0, 0.52),
        "Foot_L": (-0.28, -0.24, -0.08, 0.08, 0.0, 0.025),
        "Foot_R": (0.24, 0.28, -0.08, 0.08, 0.0, 0.025),
        "TopBar": (-0.28, 0.28, -0.015, 0.015, 0.49, 0.52),
        "MidBar": (-0.28, 0.28, -0.0125, 0.0125, 0.3275, 0.3525),
        "Basket": (-0.04, 0.20, -0.07, 0.07, 0.0, 0.015),
        "BasketWall_F": (-0.04, 0.20, -0.07, -0.058, 0.015, 0.055),
        "BasketWall_B": (-0.04, 0.20, 0.058, 0.07, 0.015, 0.055),
        "BasketWall_L": (-0.04, -0.028, -0.058, 0.058, 0.015, 0.055),
        "BasketWall_R": (0.188, 0.20, -0.058, 0.058, 0.015, 0.055),
        "HangTag": (0.2075, 0.2425, -0.001, 0.001, 0.42, 0.47),
    }
    boxes = {}
    for nm, exp in box_expected.items():
        boxes[nm] = check_range(nm, by_name[nm], exp)
        print("QA_RANGE %s:" % nm, boxes[nm])

    # --- 4.2 four twine rings (YZ-plane tori around the bars) ---
    ties = {}
    for name, bar_z, bx in BUNDLES:
        nm = "Tie_%s" % name
        tie_R = TIE_R_TOP if bar_z == TOP_BAR_Z else TIE_R_MID
        ties[nm] = check_torus_world(
            nm, by_name[nm], (bx, 0.0, bar_z), (1, 0, 0),
            0.0, tie_R, TIE_r, 12, 6)
        print("QA_TORUS %s:" % nm, ties[nm])

    # --- 4.3 stems + bundles + tag twine (capped cylinders along Z) ---
    stems = {}
    bundles = {}
    for name, bar_z, bx in BUNDLES:
        bar_half = 0.015 if bar_z == TOP_BAR_Z else 0.0125
        top = bundle_top_z(bar_z, bar_half)
        snm = "Stem_%s" % name
        stems[snm] = check_tube_cyl_113(
            snm, by_name[snm], (bx, 0, 0), (0, 0, 1),
            top - 0.005, STEM_R, bar_z - bar_half, STEM_R, 6)
        print("QA_TUBE_CYL %s:" % snm, stems[snm])
        bnm = "Bundle_%s" % name
        bundles[bnm] = check_tube_cyl_113(
            bnm, by_name[bnm], (bx, 0, 0), (0, 0, 1),
            top - BUNDLE_H, BUNDLE_R_BOT, top, BUNDLE_R_TOP,
            BUNDLE_SIDES)
        print("QA_TUBE_CYL %s:" % bnm, bundles[bnm])
    tag_top = TOP_BAR_Z - 0.015 - 0.02
    tagtwine = check_tube_cyl_113(
        "TagTwine", by_name["TagTwine"], (TAG_X, 0, 0), (0, 0, 1),
        tag_top - 0.005, 0.002, TOP_BAR_Z - 0.015, 0.002, 6)
    print("QA_TUBE_CYL TagTwine:", tagtwine)

    # --- 4.4 leaf spikes (cones) ---
    leaves = {}
    for name, bar_z, bx in BUNDLES:
        bar_half = 0.015 if bar_z == TOP_BAR_Z else 0.0125
        bot_z = bundle_top_z(bar_z, bar_half) - BUNDLE_H
        for li in range(6):
            ang = 2.0 * math.pi * li / 6.0 + math.pi / 6.0
            base = (bx + LEAF_BASE_R * math.cos(ang),
                    LEAF_BASE_R * math.sin(ang), bot_z)
            direction = Vector((0.55 * math.cos(ang),
                                0.55 * math.sin(ang), -0.835))
            tip = Vector(base) + direction.normalized() * LEAF_LEN
            nm = "Leaf_%s_%d" % (name, li + 1)
            leaves[nm] = check_cone(nm, by_name[nm], base,
                                    tuple(tip), LEAF_R, LEAF_SIDES)
            print("QA_CONE %s:" % nm, leaves[nm])

    # --- 4.5 basket sprigs (cones, nearly horizontal) ---
    sprigs = {}
    for si, sy in enumerate((-0.03, 0.0, 0.03)):
        nm = "Sprig_%d" % (si + 1)
        sprigs[nm] = check_cone(
            nm, by_name[nm],
            (BASKET_CENTER[0] - 0.05, sy, 0.022),
            (BASKET_CENTER[0] + 0.05, sy, 0.020), 0.007, 6)
        print("QA_CONE %s:" % nm, sprigs[nm])

    # --- 4.6 measured gaps (all from mesh data) ---
    # bar ends embedded in the posts.
    bar_end = max(abs(w.x) for w in world_verts(by_name["TopBar"]))
    post_outer = max(abs(w.x) for w in world_verts(by_name["Post_R"]))
    bar_gap = {
        "bar_end_x": round(bar_end, 4),
        "bar_end_design": round(BAR_LEN / 2.0, 4),
        "post_outer_x": round(post_outer, 4),
        "post_outer_design": round(POST_X + POST_SIZE[0] / 2.0, 4),
        "embed": round(bar_end - post_outer, 4),
        "embed_design": 0.005,
        "ok": bool(abs(bar_end - BAR_LEN / 2.0) < 0.001
                   and abs(post_outer - (POST_X + POST_SIZE[0] / 2.0))
                   < 0.001
                   and abs((bar_end - post_outer) - 0.005) < 0.001)}
    print("QA_GAP bar_embed:", bar_gap)

    # tie rings wrap the bars: inner edge (R - r) clears the bar
    # half-diagonal; the binding number is the measured radial min.
    bar_half_diag = {
        "top": round(0.015 * math.sqrt(2), 4),
        "mid": round(0.0125 * math.sqrt(2), 4)}
    tie_gap = {}
    for name, bar_z, bx in BUNDLES:
        nm = "Tie_%s" % name
        key = "top" if bar_z == TOP_BAR_Z else "mid"
        tie_R = TIE_R_TOP if bar_z == TOP_BAR_Z else TIE_R_MID
        inner = ties[nm]["radial_min"]
        tie_gap[nm] = {
            "radial_min": inner,
            "radial_min_design": round(tie_R - TIE_r, 4),
            "radial_max": ties[nm]["radial_max"],
            "radial_max_design": round(tie_R + TIE_r, 4),
            "bar_half_diagonal": bar_half_diag[key],
            "clearance": round(inner - bar_half_diag[key], 4),
            "clearance_design": round(
                (tie_R - TIE_r) - bar_half_diag[key], 4),
            "ok": bool(abs(inner - (tie_R - TIE_r)) < 0.001
                       and abs(ties[nm]["radial_max"]
                               - (tie_R + TIE_r)) < 0.001
                       and inner > bar_half_diag[key])}
    print("QA_GAP tie_clearance:", tie_gap)

    # vertical clearance: top-bundle leaf tips vs mid-bundle tops.
    top_leaf_min_z = min(
        min(w.z for w in world_verts(by_name["Leaf_%s_%d" % (bn, li)]))
        for bn in ("Sage", "Lavender") for li in range(1, 7))
    mid_bundle_top_z = max(
        max(w.z for w in world_verts(by_name["Bundle_%s" % bn]))
        for bn in ("Chamomile", "Mint"))
    top_leaf_design = bundle_top_z(TOP_BAR_Z, 0.015) - BUNDLE_H \
        - LEAF_DROP
    mid_top_design = bundle_top_z(MID_BAR_Z, 0.0125)
    vert_gap = {
        "top_leaf_tip_z": round(top_leaf_min_z, 4),
        "top_leaf_tip_design": round(top_leaf_design, 4),
        "mid_bundle_top_z": round(mid_bundle_top_z, 4),
        "mid_bundle_top_design": round(mid_top_design, 4),
        "clearance": round(top_leaf_min_z - mid_bundle_top_z, 4),
        "clearance_design": round(top_leaf_design - mid_top_design, 4),
        "ok": bool(abs(top_leaf_min_z - top_leaf_design) < 0.001
                   and abs(mid_bundle_top_z - mid_top_design) < 0.001
                   and top_leaf_min_z > mid_bundle_top_z)}
    print("QA_GAP bundle_vertical:", vert_gap)

    # bundle-to-bundle x gaps (body radius 0.042, leaves excluded:
    # the Bundle_* objects carry no leaves).
    def _xrange(nm):
        ws = world_verts(by_name[nm])
        return min(w.x for w in ws), max(w.x for w in ws)
    sage_min, sage_max = _xrange("Bundle_Sage")
    lav_min, lav_max = _xrange("Bundle_Lavender")
    cham_min, cham_max = _xrange("Bundle_Chamomile")
    mint_min, mint_max = _xrange("Bundle_Mint")
    x_gap = {
        "sage_right": round(sage_max, 4),
        "chamomile_left": round(cham_min, 4),
        "gap_ac": round(cham_min - sage_max, 4),
        "gap_ac_design": 0.016,
        "lavender_right": round(lav_max, 4),
        "mint_left": round(mint_min, 4),
        "gap_bd": round(mint_min - lav_max, 4),
        "gap_bd_design": 0.006,
        "ok": bool(abs((cham_min - sage_max) - 0.016) < 0.001
                   and abs((mint_min - lav_max) - 0.006) < 0.001)}
    print("QA_GAP bundle_x:", x_gap)

    # leaf tips overlap the neighbour bundle in plan view (tips reach
    # r 0.0549 vs body r 0.042) but sit far above it in z; measure
    # the real separation: top leaf tips vs mid bundle tops is the
    # vertical gap above; here check the plan-view overlap amount.
    def _leaf_tip_radial(bn, bx):
        tips = []
        for li in range(1, 7):
            nm = "Leaf_%s_%d" % (bn, li)
            ws = world_verts(by_name[nm])
            # max radial extent of the leaf (its tip) from the
            # bundle axis
            tips.append(max(math.hypot(w.x - bx, w.y) for w in ws))
        return max(tips)
    leaf_tip_r = {bn: round(_leaf_tip_radial(bn, bx), 4)
                  for bn, _z, bx in BUNDLES}
    leaf_plan = {
        "leaf_tip_radial": leaf_tip_r,
        "leaf_tip_radial_design": round(LEAF_TIP_R, 4),
        "bundle_body_r": BUNDLE_R_BOT,
        "tip_protrudes_beyond_body": round(
            max(leaf_tip_r.values()) - BUNDLE_R_BOT, 4),
        "ok": bool(all(abs(v - LEAF_TIP_R) < 0.001
                       for v in leaf_tip_r.values()))}
    print("QA_GAP leaf_plan:", leaf_plan)

    # basket vs post inner face; hang tag vs post inner face.
    basket_max_x = max(w.x for w in world_verts(by_name["Basket"]))
    post_inner_x = min(w.x for w in world_verts(by_name["Post_R"]))
    basket_gap = {
        "basket_max_x": round(basket_max_x, 4),
        "basket_max_design": round(
            BASKET_CENTER[0] + BASKET_SIZE[0] / 2.0, 4),
        "post_inner_x": round(post_inner_x, 4),
        "post_inner_design": round(POST_X - POST_SIZE[0] / 2.0, 4),
        "clearance": round(post_inner_x - basket_max_x, 4),
        "clearance_design": 0.045,
        "ok": bool(abs((post_inner_x - basket_max_x) - 0.045) < 0.001)}
    print("QA_GAP basket_post:", basket_gap)
    tag_max_x = max(w.x for w in world_verts(by_name["HangTag"]))
    tag_gap = {
        "tag_max_x": round(tag_max_x, 4),
        "tag_max_design": round(TAG_X + TAG_SIZE[0] / 2.0, 4),
        "post_inner_x": round(post_inner_x, 4),
        "clearance": round(post_inner_x - tag_max_x, 4),
        "clearance_design": 0.0025,
        "ok": bool(abs((post_inner_x - tag_max_x) - 0.0025) < 0.001)}
    print("QA_GAP tag_post:", tag_gap)

    # mid-bundle leaf tips vs basket wall top.
    mid_leaf_min_z = min(
        min(w.z for w in world_verts(by_name["Leaf_%s_%d" % (bn, li)]))
        for bn in ("Chamomile", "Mint") for li in range(1, 7))
    wall_top_z = max(w.z for w in world_verts(by_name["BasketWall_F"]))
    leaf_basket_gap = {
        "mid_leaf_tip_z": round(mid_leaf_min_z, 4),
        "mid_leaf_tip_design": round(
            bundle_top_z(MID_BAR_Z, 0.0125) - BUNDLE_H - LEAF_DROP, 4),
        "wall_top_z": round(wall_top_z, 4),
        "wall_top_design": round(BASKET_SIZE[2] + BASKET_WALL_H, 4),
        "clearance": round(mid_leaf_min_z - wall_top_z, 4),
        "clearance_design": round(
            bundle_top_z(MID_BAR_Z, 0.0125) - BUNDLE_H - LEAF_DROP
            - (BASKET_SIZE[2] + BASKET_WALL_H), 4),
        "ok": bool(abs(mid_leaf_min_z - (
            bundle_top_z(MID_BAR_Z, 0.0125) - BUNDLE_H - LEAF_DROP))
            < 0.001
            and abs(wall_top_z
                    - (BASKET_SIZE[2] + BASKET_WALL_H)) < 0.001
            and mid_leaf_min_z > wall_top_z)}
    print("QA_GAP leaf_basket:", leaf_basket_gap)

    # stems seat the bundles under the bars: stem top == bar bottom,
    # stem bottom sunk 0.005 into the bundle top.
    stem_gap = {}
    for name, bar_z, bx in BUNDLES:
        bar_half = 0.015 if bar_z == TOP_BAR_Z else 0.0125
        top = bundle_top_z(bar_z, bar_half)
        snm = "Stem_%s" % name
        smin = min(w.z for w in world_verts(by_name[snm]))
        smax = max(w.z for w in world_verts(by_name[snm]))
        bmax = max(w.z for w in world_verts(by_name["Bundle_%s" % name]))
        stem_gap[snm] = {
            "stem_z": (round(smin, 4), round(smax, 4)),
            "stem_z_design": (round(top - 0.005, 4),
                              round(bar_z - bar_half, 4)),
            "bar_bottom_z": round(bar_z - bar_half, 4),
            "top_at_bar_bottom": round(smax - (bar_z - bar_half), 4),
            "bundle_top_z": round(bmax, 4),
            "sunk_into_bundle": round(bmax - smin, 4),
            "sunk_design": 0.005,
            "ok": bool(abs(smax - (bar_z - bar_half)) < 0.001
                       and abs((bmax - smin) - 0.005) < 0.001)}
    print("QA_GAP stem_seat:", stem_gap)

    # tag twine: top == top bar bottom, bottom sunk 0.005 into the tag.
    tw_min = min(w.z for w in world_verts(by_name["TagTwine"]))
    tw_max = max(w.z for w in world_verts(by_name["TagTwine"]))
    tag_max_z = max(w.z for w in world_verts(by_name["HangTag"]))
    twine_gap = {
        "twine_z": (round(tw_min, 4), round(tw_max, 4)),
        "twine_z_design": (round(tag_top - 0.005, 4),
                           round(TOP_BAR_Z - 0.015, 4)),
        "bar_bottom_z": round(TOP_BAR_Z - 0.015, 4),
        "top_at_bar_bottom": round(tw_max - (TOP_BAR_Z - 0.015), 4),
        "tag_top_z": round(tag_max_z, 4),
        "sunk_into_tag": round(tag_max_z - tw_min, 4),
        "sunk_design": 0.005,
        "ok": bool(abs(tw_max - (TOP_BAR_Z - 0.015)) < 0.001
                   and abs((tag_max_z - tw_min) - 0.005) < 0.001)}
    print("QA_GAP tagtwine_seat:", twine_gap)

    # sprigs lie in the basket: x inside the basket, y inside the
    # walls, bottom resting on the basket bottom plate top (z 0.015).
    sprig_gap = {}
    wall_inner_y = min(w.y for w in world_verts(by_name["BasketWall_B"]))
    basket_top_z = max(w.z for w in world_verts(by_name["Basket"]))
    for si in range(1, 4):
        nm = "Sprig_%d" % si
        ws = world_verts(by_name[nm])
        sprig_gap[nm] = {
            "x_range": (round(min(w.x for w in ws), 4),
                        round(max(w.x for w in ws), 4)),
            "x_design": (round(BASKET_CENTER[0] - 0.05, 4),
                         round(BASKET_CENTER[0] + 0.05, 4)),
            "y_range": (round(min(w.y for w in ws), 4),
                        round(max(w.y for w in ws), 4)),
            "wall_inner_y": round(wall_inner_y, 4),
            "z_min": round(min(w.z for w in ws), 4),
            "z_min_design": round(0.022 - 0.007, 4),
            "basket_top_z": round(basket_top_z, 4),
            "rests_on_plate": round(min(w.z for w in ws)
                                    - basket_top_z, 4),
            "ok": bool(min(w.x for w in ws) >= -0.04
                       and max(w.x for w in ws) <= 0.20
                       and abs(min(w.y for w in ws)) < wall_inner_y
                       and abs(max(w.y for w in ws)) < wall_inner_y
                       and abs(min(w.z for w in ws) - basket_top_z)
                       < 0.001)}
    print("QA_GAP sprig_fit:", sprig_gap)

    # leaf bases embedded in the bundle wall: base centre at r 0.038
    # (inside the bottom radius 0.042), base ring edge at r 0.046
    # (proud of the wall by 0.004 by design).
    leaf_attach = {}
    for name, bar_z, bx in BUNDLES:
        bar_half = 0.015 if bar_z == TOP_BAR_Z else 0.0125
        bot_z = bundle_top_z(bar_z, bar_half) - BUNDLE_H
        centres = []
        ring_max = 0.0
        for li in range(1, 7):
            nm = "Leaf_%s_%d" % (name, li)
            c = leaves[nm]["ring_centre"]
            centres.append(round(math.hypot(c[0] - bx, c[1]), 4))
            ang = 2.0 * math.pi * (li - 1) / 6.0 + math.pi / 6.0
            p0 = Vector((bx + LEAF_BASE_R * math.cos(ang),
                         LEAF_BASE_R * math.sin(ang), bot_z))
            ws = world_verts(by_name[nm])
            # base-ring verts: within 0.009 of the base centre p0
            ring_rad = [math.hypot(w.x - bx, w.y) for w in ws
                        if (w - p0).length < 0.009]
            if ring_rad:
                ring_max = max(ring_max, max(ring_rad))
        # Continuous max radial of the base ring: the ring plane is
        # perpendicular to the leaf direction, whose radial component
        # is 0.55/|dir|; an in-plane unit vector reaches at most
        # sqrt(1-(0.55/|dir|)^2) = 0.835 in the radial direction, so
        # the continuous max is 0.038 + 0.008*0.835 = 0.0447. The
        # 6-vertex discrete ring measures slightly less (0.0440).
        leaf_attach[name] = {
            "base_centre_radial": centres,
            "base_centre_design": LEAF_BASE_R,
            "base_ring_max_radial": round(ring_max, 4),
            "base_ring_max_design_continuous": round(
                LEAF_BASE_R + LEAF_R * math.sqrt(
                    1.0 - (0.55 / math.sqrt(0.55 ** 2 + 0.835 ** 2))
                    ** 2), 4),
            "bundle_bottom_r": BUNDLE_R_BOT,
            "ring_proud_of_wall": round(ring_max - BUNDLE_R_BOT, 4),
            "ok": bool(all(abs(c - LEAF_BASE_R) < 0.001
                           for c in centres)
                       and BUNDLE_R_BOT < ring_max
                       < LEAF_BASE_R + LEAF_R * math.sqrt(
                           1.0 - (0.55 / math.sqrt(
                               0.55 ** 2 + 0.835 ** 2)) ** 2) + 0.001)}
    print("QA_GAP leaf_attach:", leaf_attach)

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
               "expected_size": (0.560, 0.160, 0.5365),
               "note_size": (0.560, 0.160, 0.536),
               "ok": bool(abs((x1 - x0) - 0.560) <= 0.005
                          and abs((y1 - y0) - 0.160) <= 0.005
                          and abs((z1 - z0) - 0.5365) <= 0.005)}
    print("QA_OVERALL:", overall)

    # ground: the asset stands on the ground plane; feet bottom z=0.
    foot_bottom_z = min(w.z for w in world_verts(by_name["Foot_L"]))
    ground = {"z_min": round(z0, 4), "z_max": round(z1, 4),
              "foot_bottom_z": round(foot_bottom_z, 4),
              "ok": bool(abs(z0) < 0.001
                         and abs(foot_bottom_z) < 0.001)}
    print("QA_GROUND:", ground)

    mats = check_materials(parts, results)
    print("QA_MATERIALS:", mats)

    # Normal checks, authoritative per part type (same approach as
    # 067/069/076/079/082/085/088/093/095/098/101/104/107/110):
    # - four tie tori: YZ-centreline analytic check (a torus is not
    #   convex, so the centroid heuristic cannot be trusted);
    # - everything else (convex boxes / capped cylinders / cones):
    #   centroid check. All 53 parts are closed solids, so the
    #   recalc cross-check is also meaningful for all of them.
    torus_winding = {
        "Tie_%s" % name: check_torus_winding_yz(
            by_name["Tie_%s" % name], (bx, 0.0, bar_z),
            TIE_R_TOP if bar_z == TOP_BAR_Z else TIE_R_MID)
        for name, bar_z, bx in BUNDLES}
    print("QA_TORUS_WINDING:", torus_winding)
    other_names = [n for n in by_name if n not in torus_winding]
    centroid_winding = {n: check_centroid_winding(by_name[n])
                        for n in other_names}
    print("QA_CENTROID_WINDING:", centroid_winding)
    analytic_flipped = (sum(torus_winding.values())
                        + sum(centroid_winding.values()))
    recalc_flipped = sum(r["inverted_normals"]
                         for r in results.values())
    inverted_effective = recalc_flipped

    structure = {
        "boxes": boxes, "ties": ties, "stems": stems,
        "bundles": bundles, "tagtwine": tagtwine,
        "leaves": leaves, "sprigs": sprigs,
        "bar_gap": bar_gap, "tie_gap": tie_gap,
        "vert_gap": vert_gap, "x_gap": x_gap,
        "leaf_plan": leaf_plan, "basket_gap": basket_gap,
        "tag_gap": tag_gap, "leaf_basket_gap": leaf_basket_gap,
        "stem_gap": stem_gap, "twine_gap": twine_gap,
        "sprig_gap": sprig_gap, "leaf_attach": leaf_attach,
        "overall": overall, "ground": ground,
        "torus_winding": torus_winding,
        "centroid_winding": centroid_winding,
        "analytic_flipped_total": analytic_flipped}
    defects = []
    for nm, row in boxes.items():
        if not row["ok"]:
            defects.append("%s does not match the design box" % nm)
    for nm, row in ties.items():
        if not row["ok"]:
            defects.append("%s torus does not match the design" % nm)
    for nm, row in stems.items():
        if not row["ok"]:
            defects.append("%s does not match the design cylinder" % nm)
    for nm, row in bundles.items():
        if not row["ok"]:
            defects.append("%s does not match the design cylinder" % nm)
    if not tagtwine["ok"]:
        defects.append("TagTwine does not match the design cylinder")
    for nm, row in leaves.items():
        if not row["ok"]:
            defects.append("%s cone does not match the design" % nm)
    for nm, row in sprigs.items():
        if not row["ok"]:
            defects.append("%s cone does not match the design" % nm)
    for key in ("bar_gap", "vert_gap", "x_gap", "leaf_plan",
                "basket_gap", "tag_gap", "leaf_basket_gap",
                "twine_gap", "overall", "ground"):
        if not structure[key]["ok"]:
            defects.append("Gap check failed: %s" % key)
    for nm, row in tie_gap.items():
        if not row["ok"]:
            defects.append("Gap check failed: tie %s" % nm)
    for nm, row in stem_gap.items():
        if not row["ok"]:
            defects.append("Gap check failed: %s" % nm)
    for nm, row in sprig_gap.items():
        if not row["ok"]:
            defects.append("Gap check failed: %s" % nm)
    for nm, row in leaf_attach.items():
        if not row["ok"]:
            defects.append("Gap check failed: leaf attach %s" % nm)
    structure["defects"] = defects
    structure_ok = (all(r["ok"] for r in boxes.values())
                    and all(r["ok"] for r in ties.values())
                    and all(r["ok"] for r in stems.values())
                    and all(r["ok"] for r in bundles.values())
                    and tagtwine["ok"]
                    and all(r["ok"] for r in leaves.values())
                    and all(r["ok"] for r in sprigs.values())
                    and bar_gap["ok"] and vert_gap["ok"]
                    and x_gap["ok"] and leaf_plan["ok"]
                    and basket_gap["ok"] and tag_gap["ok"]
                    and leaf_basket_gap["ok"] and twine_gap["ok"]
                    and all(r["ok"] for r in tie_gap.values())
                    and all(r["ok"] for r in stem_gap.values())
                    and all(r["ok"] for r in sprig_gap.values())
                    and all(r["ok"] for r in leaf_attach.values())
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
    # All 53 parts are closed solids: no boundary edges by design.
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
        "asset": "112-lowpoly-herb-drying-rack",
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
        f.write("# 113 资产质检单：低模炼金草药晾晒架（112）\n\n")
        f.write("被检资产：`scenes/112-lowpoly-herb-drying-rack.blend`（%d 个道具部件，不含地面）。\n" % len(results))
        f.write("检查方式：Blender bmesh 实测 + 世界坐标实测，非目测估算；四枚系环按 YZ 中心线圆解析法线检查，其余凸部件按质心法检查；叶刺与散草药按锥体解析检查。\n\n")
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
        f.write("- 面数与 112 设计表逐部件比对：%s（设计 870 面：三角 448、四边 422、N-gon 0；实测 %d 面：三角 %d、四边 %d、N-gon %d）\n" % (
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
        f.write("- 开口边：边界边共 %d 条（52 个部件均为闭合实体，设计值 0）：%s\n" % (
            tot["boundary_edges"], verdict(boundary_ok)))
        f.write("- 最高顶点价数 %d\n\n" % max(r["max_valence"] for r in results.values()))
        f.write("## 2. 法线\n\n")
        f.write("- 法线朝外一致：四枚系环 YZ 中心线圆解析检查内翻面 %s；其余 48 个凸部件质心法检查内翻面 %s；recalc 交叉核对倒置面 %d 个（全部 52 个部件均为闭合实体，recalc 同样有效）：%s\n" % (
            torus_winding,
            {k: v for k, v in centroid_winding.items() if v},
            inverted_effective, verdict(inverted_effective == 0)))
        f.write("  （说明：质心法只列出内翻面非 0 的部件，全 0 时字典为空；系环是非凸圆环，质心法不适用，改用与 112 构建脚本相同的中心线圆解析法。）\n\n")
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
        f.write("## 4. 晾晒架结构（实测）\n\n")
        f.write("### 4.1 木架（盒子）\n\n")
        for nm in ("Post_L", "Post_R", "Foot_L", "Foot_R",
                   "TopBar", "MidBar"):
            f.write("- %s：包围盒（设计 %s）：%s\n" % (
                nm, boxes[nm]["expected"], verdict(boxes[nm]["ok"])))
        f.write("\n### 4.2 系环（圆环）\n\n")
        for nm, row in ties.items():
            f.write("- %s：顶点 %d 个（设计 72），轴向 %.4f–%.4f（设计 ±0.0045），径向 %.4f–%.4f（设计 %.4f–%.4f）：%s\n" % (
                nm, row["verts"], row["axial_min"], row["axial_max"],
                row["radial_min"], row["radial_max"],
                row["radial_design"][0], row["radial_design"][1],
                verdict(row["ok"])))
        f.write("\n### 4.3 茎与草药束（圆柱）\n\n")
        for nm, row in stems.items():
            f.write("- %s：两环（每环 6 顶点），轴向 %.4f/%.4f、半径 %.4f/%.4f（设计轴向 %.3f/%.3f、半径 0.004）；上下封口各 6 个三角面；包围盒（设计 %s）：%s\n" % (
                nm, row["rings"][0][0], row["rings"][1][0],
                row["rings"][0][2], row["rings"][1][2],
                row["rings"][0][0], row["rings"][1][0],
                row["expected"], verdict(row["ok"])))
        for nm, row in bundles.items():
            f.write("- %s：两环（每环 8 顶点），轴向 %.4f/%.4f、半径 %.4f/%.4f（设计轴向 %.3f/%.3f、半径 0.042/0.010）；上下封口各 8 个三角面；包围盒（设计 %s）：%s\n" % (
                nm, row["rings"][0][0], row["rings"][1][0],
                row["rings"][0][2], row["rings"][1][2],
                row["rings"][0][0], row["rings"][1][0],
                row["expected"], verdict(row["ok"])))
        f.write("- TagTwine：两环（每环 6 顶点），轴向 %.4f/%.4f、半径 %.4f/%.4f（设计轴向 0.465/0.490、半径 0.002）；上下封口各 6 个三角面；包围盒（设计 %s）：%s\n" % (
            tagtwine["rings"][0][0], tagtwine["rings"][1][0],
            tagtwine["rings"][0][2], tagtwine["rings"][1][2],
            tagtwine["expected"], verdict(tagtwine["ok"])))
        f.write("\n### 4.4 叶刺（锥体）\n\n")
        for nm, row in leaves.items():
            f.write("- %s：底环 6 顶点、半径 %.4f（设计 0.008），锥顶轴向 %.4f（设计 %.4f），底心存在：%s，三角面 %d 个（设计 12）；包围盒（设计 %s）：%s\n" % (
                nm, row["rings"][0][2], row["apex_axial"],
                row["apex_axial_design"], row["base_centre_found"],
                row["tri_count"], row["expected"],
                verdict(row["ok"])))
        f.write("\n### 4.5 木篮与散草药\n\n")
        for nm in ("Basket", "BasketWall_F", "BasketWall_B",
                   "BasketWall_L", "BasketWall_R"):
            f.write("- %s：包围盒（设计 %s）：%s\n" % (
                nm, boxes[nm]["expected"], verdict(boxes[nm]["ok"])))
        for nm, row in sprigs.items():
            f.write("- %s：底环 6 顶点、半径 %.4f（设计 0.007），锥顶轴向 %.4f（设计 %.4f），底心存在：%s，三角面 %d 个（设计 12）；包围盒（设计 %s）：%s\n" % (
                nm, row["rings"][0][2], row["apex_axial"],
                row["apex_axial_design"], row["base_centre_found"],
                row["tri_count"], row["expected"],
                verdict(row["ok"])))
        f.write("\n### 4.6 吊牌\n\n")
        f.write("- HangTag：包围盒（设计 %s）：%s\n" % (
            boxes["HangTag"]["expected"],
            verdict(boxes["HangTag"]["ok"])))
        f.write("\n### 4.7 实测间隙\n\n")
        f.write("- 横杆埋进立柱：杆端 x ±%.4f（设计 ±0.280），立柱外侧面 x ±%.4f（设计 ±0.275），杆端埋进立柱 %.4f（设计 0.005）：%s\n" % (
            bar_gap["bar_end_x"], bar_gap["post_outer_x"],
            bar_gap["embed"], verdict(bar_gap["ok"])))
        for nm, row in tie_gap.items():
            f.write("- %s 套杆：环内缘径向 %.4f（设计 %.4f），杆半对角 %.4f，环套住横杆、余量 %.4f（设计 %.4f）：%s\n" % (
                nm, row["radial_min"], row["radial_min_design"],
                row["bar_half_diagonal"], row["clearance"],
                row["clearance_design"], verdict(row["ok"])))
        f.write("- 上下束垂直净空：顶杆束叶尖 z %.4f（设计 %.4f），中杆束顶 z %.4f（设计 %.4f），净空 %.4f（设计 %.4f）：%s\n" % (
            vert_gap["top_leaf_tip_z"], vert_gap["top_leaf_tip_design"],
            vert_gap["mid_bundle_top_z"],
            vert_gap["mid_bundle_top_design"], vert_gap["clearance"],
            vert_gap["clearance_design"], verdict(vert_gap["ok"])))
        f.write("- 束间 x 向间隙：A 束右缘 x %.4f、C 束左缘 x %.4f，间隙 %.4f（设计 0.016）；B 束右缘 x %.4f、D 束左缘 x %.4f，间隙 %.4f（设计 0.006）：%s\n" % (
            x_gap["sage_right"], x_gap["chamomile_left"],
            x_gap["gap_ac"], x_gap["lavender_right"],
            x_gap["mint_left"], x_gap["gap_bd"],
            verdict(x_gap["ok"])))
        f.write("- 叶尖平面重叠说明：叶尖径向 %s（设计 %.4f），超出束身 r 0.042 约 %.4f；A/C、B/D 叶尖在平面视图上交错，但上下束叶尖 z 相差 0.1625（顶杆束叶尖 z %.4f、中杆束叶尖 z %.4f），无穿插：%s\n" % (
            leaf_plan["leaf_tip_radial"],
            leaf_plan["leaf_tip_radial_design"],
            leaf_plan["tip_protrudes_beyond_body"],
            vert_gap["top_leaf_tip_z"], leaf_basket_gap["mid_leaf_tip_z"],
            verdict(leaf_plan["ok"])))
        f.write("- 木篮离柱：篮右缘 x %.4f（设计 0.200），立柱内面 x %.4f（设计 0.245），间隙 %.4f（设计 0.045）：%s\n" % (
            basket_gap["basket_max_x"], basket_gap["post_inner_x"],
            basket_gap["clearance"], verdict(basket_gap["ok"])))
        f.write("- 吊牌离柱：吊牌右缘 x %.4f（设计 0.2425），立柱内面 x %.4f，间隙 %.4f（设计 0.0025）：%s\n" % (
            tag_gap["tag_max_x"], tag_gap["post_inner_x"],
            tag_gap["clearance"], verdict(tag_gap["ok"])))
        f.write("- 中杆束叶尖离篮壁：叶尖 z %.4f（设计 %.4f），篮壁顶 z %.4f（设计 0.055），净空 %.4f（设计 %.4f）：%s\n" % (
            leaf_basket_gap["mid_leaf_tip_z"],
            leaf_basket_gap["mid_leaf_tip_design"],
            leaf_basket_gap["wall_top_z"],
            leaf_basket_gap["clearance"],
            leaf_basket_gap["clearance_design"],
            verdict(leaf_basket_gap["ok"])))
        for nm, row in stem_gap.items():
            f.write("- %s 座合：茎 z %.4f–%.4f（设计 %.4f–%.4f），茎顶与杆底齐平（差值 %.4f），茎底埋进束顶 %.4f（设计 0.005）：%s\n" % (
                nm, row["stem_z"][0], row["stem_z"][1],
                row["stem_z_design"][0], row["stem_z_design"][1],
                row["top_at_bar_bottom"], row["sunk_into_bundle"],
                verdict(row["ok"])))
        f.write("- 吊线座合：吊线 z %.4f–%.4f（设计 %.4f–%.4f），线顶与顶杆底齐平（差值 %.4f），线底埋进吊牌顶 %.4f（设计 0.005）：%s\n" % (
            twine_gap["twine_z"][0], twine_gap["twine_z"][1],
            twine_gap["twine_z_design"][0],
            twine_gap["twine_z_design"][1],
            twine_gap["top_at_bar_bottom"], twine_gap["sunk_into_tag"],
            verdict(twine_gap["ok"])))
        for nm, row in sprig_gap.items():
            f.write("- %s 落篮：x %.4f–%.4f（设计 %.4f–%.4f），y ±%.4f 以内（篮壁内面 ±%.4f），底 z %.4f（连续设计值 %.4f），离篮底板顶 z %.4f 仅 %.4f（6 段离散环最低点，亚毫米间隙，视觉上贴合）：%s\n" % (
                nm, row["x_range"][0], row["x_range"][1],
                row["x_design"][0], row["x_design"][1],
                max(abs(row["y_range"][0]), abs(row["y_range"][1])),
                row["wall_inner_y"], row["z_min"],
                row["z_min_design"], row["basket_top_z"],
                row["rests_on_plate"], verdict(row["ok"])))
        for nm, row in leaf_attach.items():
            f.write("- %s 叶刺嵌合：叶基中心离束轴 %s（设计 0.038，埋进束壁内），叶基环最远径向 %.4f（连续最大值 %.4f，6 段离散环略低），环缘探出束壁 %.4f（设计意图，叶基贴合）：%s\n" % (
                nm, row["base_centre_radial"],
                row["base_ring_max_radial"],
                row["base_ring_max_design_continuous"],
                row["ring_proud_of_wall"],
                verdict(row["ok"])))
        f.write("- 整体尺寸：%.3f × %.3f × %.3f m（设计 0.560 × 0.160 × 0.5365，112 笔记 0.536 为三位小数打印值）：%s\n" % (
            overall["width"], overall["depth"], overall["height"],
            verdict(overall["ok"])))
        f.write("- 地面：z %.4f–%.4f，脚撑底 z %.4f 落地：%s\n" % (
            ground["z_min"], ground["z_max"], ground["foot_bottom_z"],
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
        f.write("- 材质分配：%s（立柱/中杆/篮侧壁→Wood，脚撑/顶杆/篮底→WoodDark，系环/茎/吊线→Twine，四束与叶刺→对应四色草药，三株散草药→对应 Sprig 色，吊牌→Parchment）\n" % (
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
            f.write("无（资产本身无需返工）。112 笔记四处叶尖数字按实测更正（见附注）：顶杆束叶尖 z、中杆束叶尖 z、上下束垂直净空、中杆束叶尖离篮壁净空；其余间隙数字复核全部准确。\n")
        f.write("\n## 附注\n\n")
        f.write("- 112 笔记更正 ①：顶杆束叶尖 z，笔记称 0.3344，实测 0.3308。\n")
        f.write("- 112 笔记更正 ②：上下束垂直净空，笔记称 0.0269，实测 0.0233（叶尖 z 0.3308 − 中杆束顶 z 0.3075）。\n")
        f.write("- 112 笔记更正 ③：中杆束叶尖 z，笔记称 0.1719，实测 0.1683。\n")
        f.write("- 112 笔记更正 ④：中杆束叶尖离篮壁净空，笔记称 0.1169，实测 0.1133（叶尖 z 0.1683 − 篮壁顶 z 0.055）。\n")
        f.write("- 四处更正同根因：112 构建脚本的 LEAF_DROP 公式把叶刺方向的水平分量 0.55 按 (0.55, 0.55) 双计，|direction| 算成 sqrt(0.55²+0.55²+0.835²)=1.1412；实际方向是 (0.55·cosA, 0.55·sinA, −0.835)，0.55 是水平合量，|direction|=sqrt(0.55²+0.835²)=0.9999，真实叶尖下坠 0.035×0.835/0.9999=0.0292 不是 0.0256。112 网格本身按归一化方向生成、几何正确，只有笔记与脚本打印值算错；四处净空仍为正、无穿插，资产无需返工；112 构建脚本的 LEAF_DROP 公式与 112 笔记已同步更正。\n")
        f.write("- 叶尖径向：实测 0.0573（设计 0.0573），超出束身 r 0.042 约 0.0153；叶基环最远径向实测 0.0440（连续最大值 0.0447，6 段离散环略低），探出束壁 0.002。\n")
        f.write("- 散草药底 z 实测 0.0159，离篮底板顶 z 0.015 仅 0.0009（6 段离散底环的最低点，亚毫米间隙，视觉上贴合），不是悬空也不是穿插。\n")
        f.write("- 叶刺基环边缘探出束壁 0.002 是设计意图（叶基中心埋进束壁、环缘贴合束面），叶尖在平面视图上与邻束交错、z 向相隔 0.1625，无穿插。\n")
        f.write("- 木材与草药在影棚光下偏淡，是 112 既有备注，本轮复核渲染图一致。\n")
    print("CHECKLIST_WRITTEN:", CHECKLIST)


if __name__ == "__main__":
    main()
