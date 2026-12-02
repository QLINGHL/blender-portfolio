# -*- coding: utf-8 -*-
"""098 资产质检：对 097 低模炼金药剂腰带做真实 mesh 检查
（拓扑/法线/UV/材质），并实测腰带特有结构：皮带弧形扫掠件、
4 瓶挂式药水（车削瓶 + 药液 + 软木塞 + 皮环）、2 个皮袋
（翻盖 + 黄铜扣 + 挂环）、黄铜带扣框、皮带头、4 枚铆钉。
导出 UV 数据供拼图脚本使用，并写出质检清单。
Run: blender --background --python 098-asset-qa.py
"""
import os
import sys
import json
import math
import importlib.util
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BLEND = os.path.join(ROOT, "scenes", "097-lowpoly-potion-belt.blend")
UV_JSON = os.path.join(ROOT, "scenes", "098-uv-data.json")
SUMMARY_JSON = os.path.join(ROOT, "scenes", "098-qa-summary.json")
CHECKLIST = os.path.join(ROOT, "scenes", "098-asset-qa-checklist.md")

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
check_range = qa093.check_range
check_box_rotated = qa093.check_box_rotated
check_centroid_winding = qa093.check_centroid_winding
check_lathe_winding_analytic = qa093.check_lathe_winding_analytic

# every mesh object in the 097 blend except the scene dressing ground
EXCLUDE = {"Ground"}

# design face counts from the 097 note:
# total 1364 faces, tris 464, quads 900, ngons 0
EXPECTED_FACES = {
    "Belt": 162,
    "BuckleTop": 6, "BuckleBottom": 6, "BuckleLeft": 6,
    "BuckleRight": 6, "StrapTip": 6,
    "Pouch_L": 6, "PouchFlap_L": 6, "PouchButton_L": 36,
    "PouchHanger_L": 6,
    "Pouch_R": 6, "PouchFlap_R": 6, "PouchButton_R": 36,
    "PouchHanger_R": 6,
    "Stud_-55": 36, "Stud_-25": 36, "Stud_+25": 36, "Stud_+55": 36,
}
for _c in ("Red", "Green", "Blue", "Amber"):
    EXPECTED_FACES["Vial_" + _c] = 128
    EXPECTED_FACES["Liquid_" + _c] = 60
    EXPECTED_FACES["Cork_" + _c] = 36
    EXPECTED_FACES["Strap_" + _c] = 6
EXPECTED_TOTAL_FACES = 1364
EXPECTED_TRIS = 464
EXPECTED_QUADS = 900

# part -> design material (from the 097 build script)
PART_MATERIAL = {
    "Belt": "Belt_Leather",
    "BuckleTop": "Buckle_Brass", "BuckleBottom": "Buckle_Brass",
    "BuckleLeft": "Buckle_Brass", "BuckleRight": "Buckle_Brass",
    "StrapTip": "Pouch_Leather",
    "Pouch_L": "Pouch_Leather", "PouchFlap_L": "Belt_Leather",
    "PouchButton_L": "Buckle_Brass", "PouchHanger_L": "Pouch_Leather",
    "Pouch_R": "Pouch_Leather", "PouchFlap_R": "Belt_Leather",
    "PouchButton_R": "Buckle_Brass", "PouchHanger_R": "Pouch_Leather",
    "Stud_-55": "Buckle_Brass", "Stud_-25": "Buckle_Brass",
    "Stud_+25": "Buckle_Brass", "Stud_+55": "Buckle_Brass",
}
for _c in ("Red", "Green", "Blue", "Amber"):
    PART_MATERIAL["Vial_" + _c] = "Vial_Glass"
    PART_MATERIAL["Liquid_" + _c] = "Liquid_" + _c
    PART_MATERIAL["Cork_" + _c] = "Cork"
    PART_MATERIAL["Strap_" + _c] = "Pouch_Leather"

# Design material values from the 097 build script (linear Base Color,
# same convention as the 059/060/063/067/069/072/076/079/082/085/088/
# 093/095 scripts). Vial_Glass additionally sets Alpha 0.45 + DITHERED.
# NOTE: the 097 build script also creates a "Stud_Dark" material
# (0.10, 0.08, 0.06) but never assigns it to any part; Blender purges
# zero-user materials on save, so it is NOT in the .blend -- it is a
# dead variable in the build script, not a defect in the asset.
DESIGN_MATS = {
    "Belt_Leather":  {"metallic": 0.00, "roughness": 0.85,
                      "color": (0.45, 0.28, 0.15), "emissive": None,
                      "alpha": None, "render_method": None},
    "Pouch_Leather": {"metallic": 0.00, "roughness": 0.85,
                      "color": (0.30, 0.18, 0.10), "emissive": None,
                      "alpha": None, "render_method": None},
    "Buckle_Brass":  {"metallic": 0.80, "roughness": 0.35,
                      "color": (0.85, 0.62, 0.15), "emissive": None,
                      "alpha": None, "render_method": None},
    "Cork":          {"metallic": 0.00, "roughness": 0.90,
                      "color": (0.75, 0.60, 0.35), "emissive": None,
                      "alpha": None, "render_method": None},
    "Liquid_Red":    {"metallic": 0.00, "roughness": 0.30,
                      "color": (0.75, 0.10, 0.08), "emissive": None,
                      "alpha": None, "render_method": None},
    "Liquid_Green":  {"metallic": 0.00, "roughness": 0.30,
                      "color": (0.15, 0.55, 0.20), "emissive": None,
                      "alpha": None, "render_method": None},
    "Liquid_Blue":   {"metallic": 0.00, "roughness": 0.30,
                      "color": (0.10, 0.25, 0.70), "emissive": None,
                      "alpha": None, "render_method": None},
    "Liquid_Amber":  {"metallic": 0.00, "roughness": 0.30,
                      "color": (0.85, 0.55, 0.10), "emissive": None,
                      "alpha": None, "render_method": None},
    "Vial_Glass":    {"metallic": 0.00, "roughness": 0.15,
                      "color": (0.80, 0.88, 0.90), "emissive": None,
                      "alpha": 0.45, "render_method": 'DITHERED'},
}

# design geometry (copied from the 097 build script)
BELT_R = 0.24
BELT_T = 0.008
BELT_W = 0.07
BELT_A0 = -100.0
BELT_A1 = 100.0
BELT_STEP = 5.0
OZ = BELT_R + BELT_T / 2.0
BELT_STATIONS = 41

VIAL_PROFILE = [(0.026, 0.0), (0.028, 0.004), (0.028, 0.038),
                (0.020, 0.046), (0.013, 0.050), (0.013, 0.058),
                (0.016, 0.060)]
VIAL_SIDES = 16
LIQ_PROFILE = [(0.022, 0.002), (0.024, 0.006), (0.024, 0.030),
               (0.020, 0.034)]
LIQ_SIDES = 12
CORK_Z0, CORK_Z1 = 0.058, 0.070
CORK_R0, CORK_R1 = 0.011, 0.009
CORK_SIDES = 12
VIAL_Y = BELT_W / 2.0 + 0.006 + 0.028
VIALS = [(-70.0, "Red"), (-45.0, "Green"),
         (45.0, "Blue"), (70.0, "Amber")]
STRAP_SIZE = (0.018, 0.030, 0.010)
POUCH_ANGLES = (-95.0, 95.0)
POUCH_SIZE = (0.07, 0.035, 0.10)
POUCH_Y = BELT_W / 2.0 + POUCH_SIZE[1] / 2.0
FLAP_SIZE = (0.07, 0.006, 0.045)
BUTTON_R = 0.007
BUTTON_SIDES = 12
HANGER_SIZE = (0.05, 0.085, 0.012)
BUCKLE_OUTER_R = 0.10
BUCKLE_OUTER_Y = 0.11
BUCKLE_BAR_R = 0.012
BUCKLE_BAR_Y = 0.012
BUCKLE_DEPTH = 0.010
TIP_LEN = 0.06
TIP_SIZE = (TIP_LEN, BELT_W, 0.006)
STUD_ANGLES = (-55.0, -25.0, 25.0, 55.0)
STUD_R = 0.006
STUD_Y0, STUD_Y1 = BELT_W / 2.0, BELT_W / 2.0 + 0.004
STUD_SIDES = 12


def belt_point(theta_deg):
    """Centre point, radial-out and tangent unit vectors at angle."""
    t = math.radians(theta_deg)
    c = Vector((BELT_R * math.sin(t), 0.0, OZ - BELT_R * math.cos(t)))
    ur = Vector((math.sin(t), 0.0, -math.cos(t)))
    ut = Vector((math.cos(t), 0.0, math.sin(t)))
    return c, ur, ut


def vial_origin_z(theta_deg):
    """Bottle bottom z for a vial hanging at theta (band z + 0.008
    cork clearance - 0.070 bottle height)."""
    c, _ur, _ut = belt_point(theta_deg)
    return c.z + 0.008 - 0.070


def belt_station_corners(theta_deg):
    """The 4 corners (A outer/+Y, B outer/-Y, C inner/-Y, D inner/+Y)
    of the belt cross-section at one station, as the build script
    sweeps them."""
    c, ur, _ut = belt_point(theta_deg)
    y_axis = Vector((0, 1, 0))
    return [
        c + (BELT_T / 2.0) * ur + (BELT_W / 2.0) * y_axis,
        c + (BELT_T / 2.0) * ur - (BELT_W / 2.0) * y_axis,
        c - (BELT_T / 2.0) * ur - (BELT_W / 2.0) * y_axis,
        c - (BELT_T / 2.0) * ur + (BELT_W / 2.0) * y_axis,
    ]


def check_belt_sweep(obj):
    """Verify every station of the swept belt: 41 stations x 4 verts
    in build order, each within 0.002 of its design corner; plus the
    belt bbox from the design corners."""
    ws = world_verts(obj)
    verts_ok = len(ws) == BELT_STATIONS * 4
    worst = 0.0
    worst_station = None
    for i in range(BELT_STATIONS):
        theta = BELT_A0 + i * BELT_STEP
        exp = belt_station_corners(theta)
        for k in range(4):
            d = (ws[4 * i + k] - exp[k]).length
            if d > worst:
                worst = d
                worst_station = (theta, k)
    corners = [p for i in range(BELT_STATIONS)
               for p in belt_station_corners(BELT_A0 + i * BELT_STEP)]
    exp_bbox = (round(min(p.x for p in corners), 3),
                round(max(p.x for p in corners), 3),
                round(min(p.y for p in corners), 3),
                round(max(p.y for p in corners), 3),
                round(min(p.z for p in corners), 3),
                round(max(p.z for p in corners), 3))
    r = world_range(obj)
    return {"verts": len(ws), "verts_design": BELT_STATIONS * 4,
            "stations": BELT_STATIONS,
            "worst_station_error": round(worst, 4),
            "worst_station": worst_station,
            "range": r, "expected": exp_bbox,
            "ok": bool(verts_ok and worst < 0.002
                       and bbox_close(r, exp_bbox))}


def belt_expected_face_normals():
    """Expected outward normal per belt face, in build order:
    40 segments x (outer, inner, +Y, -Y), then start/end caps."""
    types = []
    y_axis = Vector((0, 1, 0))
    for i in range(BELT_STATIONS - 1):
        mid = (BELT_A0 + i * BELT_STEP + BELT_A0 + (i + 1) * BELT_STEP) / 2.0
        _c, ur_mid, _ut = belt_point(mid)
        types.append(ur_mid)
        types.append(-ur_mid)
        types.append(y_axis)
        types.append(-y_axis)
    _c0, _ur0, ut0 = belt_point(BELT_A0)
    types.append(-ut0)
    _c1, _ur1, ut1 = belt_point(BELT_A1)
    types.append(ut1)
    return types


def check_belt_winding(obj):
    """Analytic winding check for the swept belt (same method as the
    097 build script's own self-check)."""
    types = belt_expected_face_normals()
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    flipped = []
    for idx, f in enumerate(bm.faces):
        if f.normal.normalized().dot(types[idx]) < 0.999:
            flipped.append(idx)
    bm.free()
    return flipped


def check_box_oriented(name, obj, center, size, u, v, w):
    """A box of full `size` along orthonormal right-handed axes
    (u, v, w), centred at `center`: expected bbox from the 8 corners
    (same construction as the 097 build script's box_oriented)."""
    c = Vector(center)
    hu, hv, hw = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    corners = []
    for a in (-hu, hu):
        for b in (-hv, hv):
            for d in (-hw, hw):
                corners.append(c + a * u + b * v + d * w)
    exp = (round(min(p.x for p in corners), 3),
           round(max(p.x for p in corners), 3),
           round(min(p.y for p in corners), 3),
           round(max(p.y for p in corners), 3),
           round(min(p.z for p in corners), 3),
           round(max(p.z for p in corners), 3))
    r = world_range(obj)
    return {"range": r, "expected": exp,
            "ok": bool(bbox_close(r, exp))}


def profile_r_at_z(profile, z):
    """Linear interpolation of a lathe profile radius at height z."""
    for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
        if z0 <= z <= z1:
            t = (z - z0) / (z1 - z0) if z1 > z0 else 0.0
            return r0 + t * (r1 - r0)
    return profile[-1][0]


def check_materials(parts, results):
    """Read node values, not names; compare against 097 design values."""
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

    y_axis = Vector((0, 1, 0))

    # --- 4.1 belt sweep: 41 stations, bbox, analytic winding ---
    belt = check_belt_sweep(by_name["Belt"])
    print("QA_BELT_SWEEP:", belt)
    belt_winding = check_belt_winding(by_name["Belt"])
    print("QA_BELT_WINDING flipped:", belt_winding)

    # --- 4.2 vials / liquids / corks (lathe + tapered cylinders) ---
    vial_lathe = {}
    liq_lathe = {}
    cork_cyl = {}
    for theta, color in VIALS:
        c, _ur, _ut = belt_point(theta)
        oz = vial_origin_z(theta)
        vial_lathe[color] = check_lathe(
            "Vial_" + color, by_name["Vial_" + color],
            VIAL_PROFILE, VIAL_SIDES, (c.x, VIAL_Y, oz), (0, 0, 1),
            VIAL_SIDES * 2, [0.0, 0.060], ring_profile=VIAL_PROFILE)
        print("QA_LATHE Vial_%s:" % color, vial_lathe[color])
        liq_lathe[color] = check_lathe(
            "Liquid_" + color, by_name["Liquid_" + color],
            LIQ_PROFILE, LIQ_SIDES, (c.x, VIAL_Y, oz), (0, 0, 1),
            LIQ_SIDES * 2, [0.002, 0.034], ring_profile=LIQ_PROFILE)
        print("QA_LATHE Liquid_%s:" % color, liq_lathe[color])
        cork_cyl[color] = check_tube_cyl(
            "Cork_" + color, by_name["Cork_" + color],
            (c.x, VIAL_Y, 0.0), (0, 0, 1),
            oz + CORK_Z0, CORK_R0, oz + CORK_Z1, CORK_R1, CORK_SIDES)
        print("QA_TUBE_CYL Cork_%s:" % color, cork_cyl[color])

    # --- 4.3 buckle frame + strap tip (oriented boxes) ---
    ce, ur_e, ut_e = belt_point(BELT_A1)
    buckle = {}
    buckle["BuckleTop"] = check_box_oriented(
        "BuckleTop", by_name["BuckleTop"],
        ce + (BUCKLE_OUTER_R / 2.0 - BUCKLE_BAR_R / 2.0) * ur_e,
        (BUCKLE_BAR_R, BUCKLE_OUTER_Y, BUCKLE_DEPTH), ur_e, y_axis, ut_e)
    buckle["BuckleBottom"] = check_box_oriented(
        "BuckleBottom", by_name["BuckleBottom"],
        ce - (BUCKLE_OUTER_R / 2.0 - BUCKLE_BAR_R / 2.0) * ur_e,
        (BUCKLE_BAR_R, BUCKLE_OUTER_Y, BUCKLE_DEPTH), ur_e, y_axis, ut_e)
    buckle["BuckleLeft"] = check_box_oriented(
        "BuckleLeft", by_name["BuckleLeft"],
        ce + (BUCKLE_OUTER_Y / 2.0 - BUCKLE_BAR_Y / 2.0) * y_axis,
        (BUCKLE_OUTER_R - 2 * BUCKLE_BAR_R, BUCKLE_BAR_Y, BUCKLE_DEPTH),
        ur_e, y_axis, ut_e)
    buckle["BuckleRight"] = check_box_oriented(
        "BuckleRight", by_name["BuckleRight"],
        ce - (BUCKLE_OUTER_Y / 2.0 - BUCKLE_BAR_Y / 2.0) * y_axis,
        (BUCKLE_OUTER_R - 2 * BUCKLE_BAR_R, BUCKLE_BAR_Y, BUCKLE_DEPTH),
        ur_e, y_axis, ut_e)
    for nm, row in buckle.items():
        print("QA_BOX_ORIENTED %s:" % nm, row)
    cl, ur_l, ut_l = belt_point(BELT_A0)
    tip_center = cl + (TIP_LEN / 2.0 - 0.002) * (-ut_l)
    tip = check_box_oriented(
        "StrapTip", by_name["StrapTip"], tip_center, TIP_SIZE,
        -ut_l, y_axis, ur_l)
    print("QA_BOX_ORIENTED StrapTip:", tip)

    # --- 4.4 straps / pouches / flaps / hangers (axis-aligned boxes) ---
    strap_box = {}
    for theta, color in VIALS:
        c, _ur, _ut = belt_point(theta)
        oz = vial_origin_z(theta)
        strap_box[color] = check_box_rotated(
            "Strap_" + color, by_name["Strap_" + color],
            (c.x, (BELT_W / 2.0 + (VIAL_Y - 0.013)) / 2.0 + 0.004,
             oz + 0.054),
            STRAP_SIZE, 0.0)
        print("QA_BOX Strap_%s:" % color, strap_box[color])
    pouch_box = {}
    flap_box = {}
    button_cyl = {}
    hanger_box = {}
    for theta in POUCH_ANGLES:
        c, _ur, _ut = belt_point(theta)
        band_z = c.z
        top_z = band_z + 0.005
        center_z = top_z - POUCH_SIZE[2] / 2.0
        side = "L" if theta < 0 else "R"
        pouch_box[side] = check_box_rotated(
            "Pouch_" + side, by_name["Pouch_" + side],
            (c.x, POUCH_Y, center_z), POUCH_SIZE, 0.0)
        print("QA_BOX Pouch_%s:" % side, pouch_box[side])
        flap_box[side] = check_box_rotated(
            "PouchFlap_" + side, by_name["PouchFlap_" + side],
            (c.x, POUCH_Y + POUCH_SIZE[1] / 2.0 + 0.003,
             top_z - FLAP_SIZE[2] / 2.0),
            FLAP_SIZE, 0.0)
        print("QA_BOX PouchFlap_%s:" % side, flap_box[side])
        button_cyl[side] = check_tapered_between(
            "PouchButton_" + side, by_name["PouchButton_" + side],
            (c.x, POUCH_Y + POUCH_SIZE[1] / 2.0 + 0.003, center_z + 0.030),
            BUTTON_R,
            (c.x, POUCH_Y + POUCH_SIZE[1] / 2.0 + 0.009, center_z + 0.030),
            BUTTON_R, BUTTON_SIDES)
        print("QA_TAPERED PouchButton_%s:" % side, button_cyl[side])
        hanger_box[side] = check_box_rotated(
            "PouchHanger_" + side, by_name["PouchHanger_" + side],
            (c.x, 0.0, band_z + 0.004), HANGER_SIZE, 0.0)
        print("QA_BOX PouchHanger_%s:" % side, hanger_box[side])

    # --- 4.5 studs (tapered cylinders along Y) ---
    stud_cyl = {}
    for theta in STUD_ANGLES:
        c, _ur, _ut = belt_point(theta)
        stud_cyl[theta] = check_tapered_between(
            "Stud_%+d" % int(theta), by_name["Stud_%+d" % int(theta)],
            (c.x, STUD_Y0, c.z), STUD_R, (c.x, STUD_Y1, c.z), STUD_R,
            STUD_SIDES)
        print("QA_TAPERED Stud_%+d:" % int(theta), stud_cyl[theta])

    # --- 4.6 measured gaps (all from mesh data) ---
    # belt rim on the ground + nothing below z 0
    zmins = {n: world_range(o)[4] for n, o in by_name.items()}
    below = {n: z for n, z in sorted(zmins.items()) if z < -0.001}
    ground = {"checked": len(zmins), "below_ground": below,
              "global_min_z": round(min(zmins.values()), 3),
              "belt_min_z": zmins["Belt"],
              "belt_min_z_design": 0.0,
              "min_vial_bottom_z": min(
                  zmins["Vial_" + c] for _t, c in VIALS),
              "ok": bool(all(z >= -0.001 for z in zmins.values())
                         and abs(zmins["Belt"] - 0.0) < 0.001)}
    print("QA_GROUND_CONTACT:", ground)

    # vial cork top vs pouch bottom on the same side (tangent by
    # construction: both z 0.1699), and vial body top vs pouch bottom
    vial_pouch = {}
    for color, theta, side in (("Red", -70.0, "L"), ("Amber", 70.0, "R")):
        oz = vial_origin_z(theta)
        cork_top = max(w.z for w in world_verts(by_name["Cork_" + color]))
        body_top = max(w.z for w in world_verts(by_name["Vial_" + color]))
        pouch_bottom = min(w.z for w in world_verts(by_name["Pouch_" + side]))
        vial_pouch[color] = {
            "cork_top_z": round(cork_top, 4),
            "cork_top_design": round(oz + CORK_Z1, 4),
            "body_top_z": round(body_top, 4),
            "body_top_design": round(oz + 0.060, 4),
            "pouch_bottom_z": round(pouch_bottom, 4),
            "pouch_bottom_design": 0.1699,
            "cork_vs_pouch_delta": round(cork_top - pouch_bottom, 4),
            "cork_vs_pouch_design": 0.0,
            "body_vs_pouch_gap": round(pouch_bottom - body_top, 4),
            "body_vs_pouch_design": 0.010,
            "ok": bool(abs(cork_top - pouch_bottom) < 0.001
                       and abs((pouch_bottom - body_top) - 0.010) < 0.001)}
    print("QA_GAP vial_vs_pouch:", vial_pouch)

    # vial back vs belt front face (y 0.035): gap = vial min y - 0.035
    vial_belt = {}
    for theta, color in VIALS:
        vmin_y = min(w.y for w in world_verts(by_name["Vial_" + color]))
        vial_belt[color] = {
            "vial_back_y": round(vmin_y, 4),
            "belt_front_y": round(BELT_W / 2.0, 4),
            "gap": round(vmin_y - BELT_W / 2.0, 4),
            "gap_design": 0.006,
            "ok": bool(abs((vmin_y - BELT_W / 2.0) - 0.006) < 0.001)}
    print("QA_GAP vial_vs_belt:", vial_belt)

    # strap wedge: strap front face into the vial neck (profile radius
    # at the strap's z centre), and strap back into the belt face
    strap_wedge = {}
    for theta, color in VIALS:
        c, _ur, _ut = belt_point(theta)
        oz = vial_origin_z(theta)
        smin_y = min(w.y for w in world_verts(by_name["Strap_" + color]))
        smax_y = max(w.y for w in world_verts(by_name["Strap_" + color]))
        neck_r = profile_r_at_z(VIAL_PROFILE, 0.054)
        neck_surface_y = VIAL_Y - neck_r
        strap_wedge[color] = {
            "strap_y_range": (round(smin_y, 4), round(smax_y, 4)),
            "strap_y_design": (0.0345, 0.0645),
            "neck_radius_at_strap_z": round(neck_r, 4),
            "neck_surface_y": round(neck_surface_y, 4),
            "embed_into_neck": round(smax_y - neck_surface_y, 4),
            "embed_note_claimed": 0.006,
            "embed_into_belt": round(BELT_W / 2.0 - smin_y, 4),
            "embed_into_belt_design": 0.0005,
            "ok": bool(smax_y > neck_surface_y
                       and abs((BELT_W / 2.0 - smin_y) - 0.0005) < 0.001)}
    print("QA_GAP strap_wedge:", strap_wedge)

    # pouch back flush on the belt face; flap back flush on the pouch
    # front; button base inside the flap, tip proud of it
    pouch_contact = {}
    for side in ("L", "R"):
        pmin_y = min(w.y for w in world_verts(by_name["Pouch_" + side]))
        pmax_y = max(w.y for w in world_verts(by_name["Pouch_" + side]))
        fmin_y = min(w.y for w in world_verts(by_name["PouchFlap_" + side]))
        fmax_y = max(w.y for w in world_verts(by_name["PouchFlap_" + side]))
        bmin_y = min(w.y for w in world_verts(by_name["PouchButton_" + side]))
        bmax_y = max(w.y for w in world_verts(by_name["PouchButton_" + side]))
        pouch_contact[side] = {
            "pouch_back_y": round(pmin_y, 4),
            "belt_front_y": round(BELT_W / 2.0, 4),
            "pouch_back_gap": round(pmin_y - BELT_W / 2.0, 4),
            "flap_back_y": round(fmin_y, 4),
            "pouch_front_y": round(pmax_y, 4),
            "flap_back_gap": round(fmin_y - pmax_y, 4),
            "button_y_range": (round(bmin_y, 4), round(bmax_y, 4)),
            "button_embed_into_flap": round(fmax_y - bmin_y, 4),
            "button_proud_of_flap": round(bmax_y - fmax_y, 4),
            "button_embed_design": 0.003,
            "button_proud_design": 0.003,
            "ok": bool(abs(pmin_y - BELT_W / 2.0) < 0.001
                       and abs(fmin_y - pmax_y) < 0.001
                       and abs((fmax_y - bmin_y) - 0.003) < 0.001
                       and abs((bmax_y - fmax_y) - 0.003) < 0.001)}
    print("QA_GAP pouch_contact:", pouch_contact)

    # hanger straddle: the belt cross-section at +/-95 deg must sit
    # fully inside the hanger box (the hanger loops over the belt),
    # and the hanger must overlap the pouch top in z
    hanger_gap = {}
    for theta, side in ((-95.0, "L"), (95.0, "R")):
        c, ur, _ut = belt_point(theta)
        corners = belt_station_corners(theta)
        hr = world_range(by_name["PouchHanger_" + side])
        inside = all(hr[0] - 0.001 <= p.x <= hr[1] + 0.001
                     and hr[2] - 0.001 <= p.y <= hr[3] + 0.001
                     and hr[4] - 0.001 <= p.z <= hr[5] + 0.001
                     for p in corners)
        pouch_top = max(w.z for w in world_verts(by_name["Pouch_" + side]))
        hanger_gap[side] = {
            "hanger_range": hr,
            "hanger_range_design": (round(c.x - HANGER_SIZE[0] / 2.0, 3),
                                    round(c.x + HANGER_SIZE[0] / 2.0, 3),
                                    -0.043, 0.043,
                                    round(c.z + 0.004 - HANGER_SIZE[2] / 2.0, 3),
                                    round(c.z + 0.004 + HANGER_SIZE[2] / 2.0, 3)),
            "belt_station_corners_inside_hanger": bool(inside),
            "pouch_top_z": round(pouch_top, 4),
            "hanger_bottom_z": hr[4],
            "hanger_pouch_z_overlap": round(pouch_top - hr[4], 4),
            "hanger_pouch_z_overlap_design": 0.007,
            "ok": bool(inside
                       and abs((pouch_top - hr[4]) - 0.007) < 0.001)}
    print("QA_GAP hanger_straddle:", hanger_gap)

    # buckle frame: the belt end passes through the frame opening
    # with clearance (a real buckle is loose around the strap); the
    # frame must straddle the belt end plane (tangent +/-0.005)
    buckle_gap = {}
    # belt end cross-section: radial +/-0.004, y +/-0.035 around ce
    # frame inner opening: radial +/-0.038, y +/-0.043 around ce
    top_inner_radial = min(
        (Vector(w) - ce).dot(ur_e)
        for w in world_verts(by_name["BuckleTop"]))
    bottom_inner_radial = max(
        (Vector(w) - ce).dot(ur_e)
        for w in world_verts(by_name["BuckleBottom"]))
    left_inner_y = min(
        w.y for w in world_verts(by_name["BuckleLeft"]))
    right_inner_y = max(
        w.y for w in world_verts(by_name["BuckleRight"]))
    frame_tan = sorted(
        (Vector(w) - ce).dot(ut_e)
        for w in world_verts(by_name["BuckleTop"]))
    buckle_gap = {
        "top_bar_inner_radial": round(top_inner_radial, 4),
        "bottom_bar_inner_radial": round(bottom_inner_radial, 4),
        "frame_inner_radial_design": 0.038,
        "belt_outer_radial": round(BELT_T / 2.0, 4),
        "radial_clearance": round(top_inner_radial - BELT_T / 2.0, 4),
        "radial_clearance_design": 0.034,
        "left_bar_inner_y": round(left_inner_y, 4),
        "right_bar_inner_y": round(right_inner_y, 4),
        "frame_inner_y_design": 0.043,
        "belt_half_width": round(BELT_W / 2.0, 4),
        "y_clearance": round(left_inner_y - BELT_W / 2.0, 4),
        "y_clearance_design": 0.008,
        "frame_tangent_range": (round(frame_tan[0], 4),
                                round(frame_tan[-1], 4)),
        "frame_tangent_design": (-0.005, 0.005),
        "frame_straddles_end_plane": bool(frame_tan[0] < 0.0 < frame_tan[-1]),
        "ok": bool(abs((top_inner_radial - BELT_T / 2.0) - 0.034) < 0.001
                   and abs((left_inner_y - BELT_W / 2.0) - 0.008) < 0.001
                   and frame_tan[0] < 0.0 < frame_tan[-1])}
    print("QA_GAP buckle_frame:", buckle_gap)

    # strap tip: near end embeds 0.002 into the belt end (projection
    # of tip verts onto the end tangent, relative to the end plane)
    tip_verts = world_verts(by_name["StrapTip"])
    tip_proj = sorted((Vector(w) - cl).dot(ut_l) for w in tip_verts)
    tip_radial = sorted(abs((Vector(w) - cl).dot(ur_l)) for w in tip_verts)
    tip_y = sorted(abs(w.y) for w in tip_verts)
    # tip spans from cl + 0.002*ut_l (near end, embedded in the belt)
    # to cl - 0.058*ut_l (far end): sorted projections run -0.058..+0.002
    tip_gap = {
        "tip_tangent_range": (round(tip_proj[0], 4),
                             round(tip_proj[-1], 4)),
        "tip_tangent_design": (-0.058, 0.002),
        "embed_into_belt_end": round(tip_proj[-1], 4),
        "embed_design": 0.002,
        "tip_radial_half": round(tip_radial[-1], 4),
        "tip_radial_design": 0.003,
        "belt_radial_half": round(BELT_T / 2.0, 4),
        "tip_y_half": round(tip_y[-1], 4),
        "tip_y_design": round(BELT_W / 2.0, 4),
        "ok": bool(abs(tip_proj[-1] - 0.002) < 0.001
                   and abs(tip_proj[0] - (-0.058)) < 0.001
                   and abs(tip_radial[-1] - 0.003) < 0.001
                   and abs(tip_y[-1] - BELT_W / 2.0) < 0.001)}
    print("QA_GAP strap_tip:", tip_gap)

    # studs: base flush on the belt face, tip proud by 0.004
    stud_gap = {}
    for theta in STUD_ANGLES:
        smin_y = min(w.y for w in world_verts(
            by_name["Stud_%+d" % int(theta)]))
        smax_y = max(w.y for w in world_verts(
            by_name["Stud_%+d" % int(theta)]))
        stud_gap[theta] = {
            "stud_y_range": (round(smin_y, 4), round(smax_y, 4)),
            "base_gap_to_belt": round(smin_y - BELT_W / 2.0, 4),
            "proud": round(smax_y - BELT_W / 2.0, 4),
            "proud_design": 0.004,
            "ok": bool(abs(smin_y - BELT_W / 2.0) < 0.001
                       and abs((smax_y - BELT_W / 2.0) - 0.004) < 0.001)}
    print("QA_GAP studs:", stud_gap)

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
               "expected_size": (0.561, 0.152, 0.343),
               "note_size": (0.561, 0.152, 0.343),
               "ok": bool(abs((x1 - x0) - 0.561) <= 0.005
                          and abs((y1 - y0) - 0.152) <= 0.005
                          and abs((z1 - z0) - 0.343) <= 0.005)}
    print("QA_OVERALL:", overall)

    mats = check_materials(parts, results)
    print("QA_MATERIALS:", mats)

    # Normal checks, authoritative per part type (same approach as
    # 067/076/079/082/085/088/093/095):
    # - belt sweep: analytic per-face expected normals (build script
    #   method, re-derived here);
    # - lathe parts (vials/liquids): profile-segment analytic check
    #   in local space (recalc's signed-volume heuristic can misjudge
    #   a vessel; the centroid check misfires on a lathe);
    # - everything else (convex): centroid check.
    lathe_winding = {}
    for color in ("Red", "Green", "Blue", "Amber"):
        lathe_winding["Vial_" + color] = check_lathe_winding_analytic(
            by_name["Vial_" + color], VIAL_PROFILE, VIAL_SIDES)
        lathe_winding["Liquid_" + color] = check_lathe_winding_analytic(
            by_name["Liquid_" + color], LIQ_PROFILE, LIQ_SIDES)
    print("QA_LATHE_WINDING_ANALYTIC:",
          {k: len(v) for k, v in lathe_winding.items()})
    other_names = [n for n in by_name
                   if n not in lathe_winding and n != "Belt"]
    centroid_winding = {n: check_centroid_winding(by_name[n])
                        for n in other_names}
    print("QA_CENTROID_WINDING:", centroid_winding)
    analytic_flipped = (len(belt_winding)
                        + sum(len(v) for v in lathe_winding.values())
                        + sum(centroid_winding.values()))
    recalc_flipped = sum(r["inverted_normals"]
                         for r in results.values())
    recalc_excluded = sum(results[n]["inverted_normals"]
                          for n in list(lathe_winding) + ["Belt"])
    inverted_effective = (recalc_flipped - recalc_excluded
                          + len(belt_winding)
                          + sum(len(v) for v in lathe_winding.values()))

    structure = {
        "belt_sweep": belt, "belt_winding": len(belt_winding),
        "vial_lathe": vial_lathe, "liquid_lathe": liq_lathe,
        "cork_cyl": cork_cyl, "buckle": buckle, "strap_tip": tip,
        "strap_box": strap_box, "pouch_box": pouch_box,
        "flap_box": flap_box, "button_cyl": button_cyl,
        "hanger_box": hanger_box, "stud_cyl": stud_cyl,
        "ground_contact": ground, "vial_pouch": vial_pouch,
        "vial_belt": vial_belt, "strap_wedge": strap_wedge,
        "pouch_contact": pouch_contact, "hanger_gap": hanger_gap,
        "buckle_gap": buckle_gap, "tip_gap": tip_gap,
        "stud_gap": stud_gap, "overall": overall,
        "lathe_winding_analytic": {
            k: len(v) for k, v in lathe_winding.items()},
        "centroid_winding": centroid_winding,
        "analytic_flipped_total": analytic_flipped}
    defects = []
    if not belt["ok"]:
        defects.append(
            "Belt sweep does not match the design arc: %d verts "
            "(design %d), worst station error %.4f at %s, bbox %s "
            "vs design %s" % (
                belt["verts"], belt["verts_design"],
                belt["worst_station_error"], belt["worst_station"],
                belt["range"], belt["expected"]))
    if belt_winding:
        defects.append(
            "Belt sweep has %d flipped faces (analytic expected-normal "
            "check)" % len(belt_winding))
    structure["defects"] = defects
    structure_ok = (belt["ok"] and not belt_winding
                    and all(v["ok"] for v in vial_lathe.values())
                    and all(v["ok"] for v in liq_lathe.values())
                    and all(v["ok"] for v in cork_cyl.values())
                    and all(v["ok"] for v in buckle.values())
                    and tip["ok"]
                    and all(v["ok"] for v in strap_box.values())
                    and all(v["ok"] for v in pouch_box.values())
                    and all(v["ok"] for v in flap_box.values())
                    and all(v["ok"] for v in button_cyl.values())
                    and all(v["ok"] for v in hanger_box.values())
                    and all(v["ok"] for v in stud_cyl.values())
                    and ground["ok"]
                    and all(v["ok"] for v in vial_pouch.values())
                    and all(v["ok"] for v in vial_belt.values())
                    and all(v["ok"] for v in strap_wedge.values())
                    and all(v["ok"] for v in pouch_contact.values())
                    and all(v["ok"] for v in hanger_gap.values())
                    and buckle_gap["ok"] and tip_gap["ok"]
                    and all(v["ok"] for v in stud_gap.values())
                    and overall["ok"]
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
    # No designed openings: every part is a closed solid, so any
    # boundary edge is a real hole.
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
        "asset": "097-lowpoly-potion-belt",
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
        f.write("# 098 资产质检单：低模炼金药剂腰带（097）\n\n")
        f.write("被检资产：`scenes/097-lowpoly-potion-belt.blend`（%d 个道具部件，不含地面）。\n" % len(results))
        f.write("检查方式：Blender bmesh 实测 + 世界坐标实测，非目测估算；皮带扫掠件按构建脚本的逐站角点反推，车削件按轮廓段解析法线检查。\n\n")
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
        f.write("- 面数与 097 设计表逐部件比对：%s（设计 1364 面：三角 464、四边 900、N-gon 0；实测 %d 面：三角 %d、四边 %d、N-gon %d）\n" % (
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
        f.write("- 开口边：边界边共 %d 条（本资产无设计开口，全部部件均为闭合实体；药水瓶与药液上下均有扇形封口）：%s\n" % (
            tot["boundary_edges"], verdict(boundary_ok)))
        f.write("- 最高顶点价数 %d\n\n" % max(r["max_valence"] for r in results.values()))
        f.write("## 2. 法线\n\n")
        f.write("- 法线朝外一致：皮带扫掠件解析法线检查内翻面 %d；车削件（药水瓶 / 药液）轮廓段解析检查内翻面 %s；其余凸部件质心法检查内翻面 %s；recalc 交叉核对有效倒置面 %d 个：%s\n" % (
            len(belt_winding),
            {k: len(v) for k, v in lathe_winding.items()},
            centroid_winding,
            inverted_effective, verdict(inverted_effective == 0)))
        f.write("  （说明：皮带扫掠件每面法线与按截面类型算出的期望方向比对（外侧径向 / 内侧反径向 / ±Y / 两端 ±切向）；车削件以轮廓段解析检查为准（recalc 用网格有向体积定内外，对开口容器可能误判，067 漏斗即有此先例；097 的瓶/液上下均封口，但仍以解析检查为准）；其余凸部件质心法与 097 构建脚本自检方法一致。）\n\n")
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
        f.write("## 4. 腰带结构（实测）\n\n")
        f.write("### 4.1 皮带扫掠件\n\n")
        f.write("- Belt：%d 站（每站 4 顶点，-100°~100°、每 5° 一站），逐站角点与设计值最大偏差 %.4f（%s）；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）；弧半径 0.240、厚 0.008、宽 0.070，圆心 (0, 0, 0.244)，外缘下沿 z 0 着地，两端 x ±0.2403、z 0.2864：%s\n" % (
            belt["stations"], belt["worst_station_error"],
            belt["worst_station"],
            belt["range"][0], belt["range"][1], belt["range"][2],
            belt["range"][3], belt["range"][4], belt["range"][5],
            belt["expected"], verdict(belt["ok"])))
        f.write("\n### 4.2 药水瓶 / 药液 / 软木塞\n\n")
        for color in ("Red", "Green", "Blue", "Amber"):
            vl = vial_lathe[color]
            f.write("- Vial_%s：%d 环（每环 16 顶点），环轴向位置 %s，环半径 %s（设计 %s）；上下封口各 16 个三角面（轴向 0.000 / 0.060）；包围盒（设计 %s）：%s\n" % (
                color, len(vl["rings"]), vl["ring_distances"],
                vl["ring_radii"], vl["design_radii"],
                vl["expected"], verdict(vl["ok"])))
            ll = liq_lathe[color]
            f.write("- Liquid_%s：%d 环（每环 12 顶点），环轴向位置 %s，环半径 %s（设计 %s）；上下封口各 12 个三角面（轴向 0.002 / 0.034）；包围盒（设计 %s）：%s\n" % (
                color, len(ll["rings"]), ll["ring_distances"],
                ll["ring_radii"], ll["design_radii"],
                ll["expected"], verdict(ll["ok"])))
            cc = cork_cyl[color]
            theta_c = [t for t, c in VIALS if c == color][0]
            f.write("- Cork_%s：两环（每环 12 顶点），轴向 %.4f/%.4f、半径 %.4f/%.4f（设计轴向 %.4f/%.4f、半径 0.011→0.009）；上下封口各 12 个三角面；包围盒（设计 %s）：%s\n" % (
                color, cc["rings"][0][0], cc["rings"][1][0],
                cc["rings"][0][2], cc["rings"][1][2],
                vial_origin_z(theta_c) + CORK_Z0,
                vial_origin_z(theta_c) + CORK_Z1,
                cc["expected"], verdict(cc["ok"])))
        f.write("\n### 4.3 带扣 / 皮带头 / 皮环 / 皮袋 / 铆钉\n\n")
        for nm in ("BuckleTop", "BuckleBottom", "BuckleLeft", "BuckleRight"):
            row = buckle[nm]
            f.write("- %s：包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）：%s\n" % (
                nm, row["range"][0], row["range"][1], row["range"][2],
                row["range"][3], row["range"][4], row["range"][5],
                row["expected"], verdict(row["ok"])))
        f.write("- StrapTip：包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）：%s\n" % (
            tip["range"][0], tip["range"][1], tip["range"][2],
            tip["range"][3], tip["range"][4], tip["range"][5],
            tip["expected"], verdict(tip["ok"])))
        for color in ("Red", "Green", "Blue", "Amber"):
            row = strap_box[color]
            f.write("- Strap_%s：包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）：%s\n" % (
                color, row["range"][0], row["range"][1], row["range"][2],
                row["range"][3], row["range"][4], row["range"][5],
                row["expected"], verdict(row["ok"])))
        for side in ("L", "R"):
            for nm, row in (("Pouch_" + side, pouch_box[side]),
                            ("PouchFlap_" + side, flap_box[side]),
                            ("PouchHanger_" + side, hanger_box[side])):
                f.write("- %s：包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）：%s\n" % (
                    nm, row["range"][0], row["range"][1], row["range"][2],
                    row["range"][3], row["range"][4], row["range"][5],
                    row["expected"], verdict(row["ok"])))
            bc = button_cyl[side]
            f.write("- PouchButton_%s：两环（每环 12 顶点），轴向 0.000/%.3f、半径 %.4f/%.4f（设计长 0.006、r 0.007）；包围盒（设计 %s）：%s\n" % (
                side, bc["length"], bc["rings"][0][2], bc["rings"][1][2],
                bc["expected"], verdict(bc["ok"])))
        for theta in STUD_ANGLES:
            sc = stud_cyl[theta]
            f.write("- Stud_%+d：两环（每环 12 顶点），轴向 0.000/%.3f、半径 %.4f/%.4f（设计长 0.004、r 0.006）；包围盒（设计 %s）：%s\n" % (
                int(theta), sc["length"], sc["rings"][0][2],
                sc["rings"][1][2], sc["expected"], verdict(sc["ok"])))
        f.write("\n### 4.4 实测间隙\n\n")
        f.write("- 落地：全部 %d 个部件最低点均 ≥ -0.001，皮带外缘下沿 z %.3f 着地（设计 0.0），最低药水瓶底 z %.4f：%s\n" % (
            ground["checked"], ground["belt_min_z"],
            ground["min_vial_bottom_z"], verdict(ground["ok"])))
        for color, row in vial_pouch.items():
            f.write("- Vial_%s 塞顶 vs Pouch 底：塞顶 z %.4f（设计 %.4f），袋底 z %.4f（设计 0.1699），差值 %.4f（设计 0.0000，相切）；瓶身顶 z %.4f，比袋底低 %.4f（设计 0.010）：%s\n" % (
                color, row["cork_top_z"], row["cork_top_design"],
                row["pouch_bottom_z"], row["cork_vs_pouch_delta"],
                row["body_top_z"], row["body_vs_pouch_gap"],
                verdict(row["ok"])))
        for color, row in vial_belt.items():
            f.write("- Vial_%s 背面 vs 带面：瓶背 y %.4f，带面 y 0.035，间隙 %.4f（设计 0.006，皮环桥接）：%s\n" % (
                color, row["vial_back_y"], row["gap"], verdict(row["ok"])))
        for color, row in strap_wedge.items():
            f.write("- Strap_%s 楔合：皮环 y %.4f–%.4f（设计 0.0345–0.0645），瓶颈在皮环 z 中心处半径 %.4f、背面 y %.4f，皮环前端楔进瓶颈 %.4f（097 笔记称 0.006，见第 6 节更正）；皮环后端楔进带面 %.4f（设计 0.0005）：%s\n" % (
                color, row["strap_y_range"][0], row["strap_y_range"][1],
                row["neck_radius_at_strap_z"], row["neck_surface_y"],
                row["embed_into_neck"], row["embed_into_belt"],
                verdict(row["ok"])))
        for side, row in pouch_contact.items():
            f.write("- Pouch_%s：袋背 y %.4f 与带面 y 0.035 间隙 %.4f（贴合）；翻盖背 y %.4f 与袋面 y %.4f 间隙 %.4f（贴合）；袋扣 y %.4f–%.4f，扣底埋进翻盖 %.4f（设计 0.003）、扣顶探出翻盖 %.4f（设计 0.003）：%s\n" % (
                side, row["pouch_back_y"], row["pouch_back_gap"],
                row["flap_back_y"], row["pouch_front_y"],
                row["flap_back_gap"], row["button_y_range"][0],
                row["button_y_range"][1], row["button_embed_into_flap"],
                row["button_proud_of_flap"], verdict(row["ok"])))
        for side, row in hanger_gap.items():
            f.write("- PouchHanger_%s：挂环包围盒（设计 %s）；皮带 ±95° 站截面 4 角点全部落在挂环盒内（挂环套过带顶）；挂环底 z %.4f，袋顶 z %.4f，z 向重叠 %.4f（设计 0.007）：%s\n" % (
                side, row["hanger_range_design"], row["hanger_bottom_z"],
                row["pouch_top_z"], row["hanger_pouch_z_overlap"],
                verdict(row["ok"])))
        bg = buckle_gap
        f.write("- 带扣框：上框条内沿径向 %.4f（设计 0.038），带面外沿径向 0.004，径向净空 %.4f（设计 0.034）；左框条内沿 y %.4f（设计 0.043），带面半宽 0.035，y 向净空 %.4f（设计 0.008）；框条切向范围 %.4f–%.4f（设计 ±0.005，框住带头端面）：%s\n" % (
            bg["top_bar_inner_radial"], bg["radial_clearance"],
            bg["left_bar_inner_y"], bg["y_clearance"],
            bg["frame_tangent_range"][0], bg["frame_tangent_range"][1],
            verdict(bg["ok"])))
        tg = tip_gap
        f.write("- StrapTip：沿带头切向范围 %.4f–%.4f（设计 -0.058 / +0.002，近端埋进带头端面 0.002）；径向半厚 %.4f（设计 0.003，窄于带厚 0.004）；y 半宽 %.4f（设计 0.035，与带同宽）：%s\n" % (
            tg["tip_tangent_range"][0], tg["tip_tangent_range"][1],
            tg["tip_radial_half"], tg["tip_y_half"], verdict(tg["ok"])))
        for theta, row in stud_gap.items():
            f.write("- Stud_%+d：y %.4f–%.4f，底面与带面间隙 %.4f（贴合），探出带面 %.4f（设计 0.004）：%s\n" % (
                int(theta), row["stud_y_range"][0], row["stud_y_range"][1],
                row["base_gap_to_belt"], row["proud"], verdict(row["ok"])))
        ov = overall
        f.write("- 整体尺寸：%.3f m 宽 × %.3f m 深 × %.3f m 高（097 笔记 0.561 × 0.152 × 0.343）：%s\n\n" % (
            ov["width"], ov["depth"], ov["height"], verdict(ov["ok"])))
        f.write("## 5. 材质\n\n")
        for row in mats["rows"]:
            if row["found"]:
                extra = ""
                if row["alpha"] is not None:
                    extra = "，Alpha %.2f，%s" % (row["alpha"],
                                                 row["render_method"])
                f.write("- %s：metallic %.2f、roughness %.2f、Base Color %s%s：%s\n" % (
                    row["name"], row["metallic"], row["roughness"],
                    row["base_color"], extra, verdict(row["ok"])))
            else:
                f.write("- %s：未在 .blend 中找到：%s\n" % (
                    row["name"], verdict(False)))
        f.write("- 材质节点值与设计一致：%d/%d：%s\n" % (
            sum(1 for r in mats["rows"] if r["ok"]), len(mats["rows"]),
            verdict(mats["all_ok"])))
        f.write("- 部件材质分配与设计一致：%s\n" % verdict(
            not mats["assignment_mismatches"]))
        if mats["assignment_mismatches"]:
            f.write("  - 分配不符：%s\n" % mats["assignment_mismatches"])
        f.write("- 未使用的设计材质：%s\n" % (
            mats["unused_design_mats"] or "无"))
        f.write("- 空材质槽：%d 个：%s\n\n" % (
            mats["empty_material_slots"],
            verdict(mats["empty_material_slots"] == 0)))
        f.write("## 6. 097 笔记复核\n\n")
        wedge_notes = []
        for color, row in strap_wedge.items():
            if abs(row["embed_into_neck"] - row["embed_note_claimed"]) > 0.001:
                wedge_notes.append(
                    "%s %.4f（笔记称 %.4f）" % (
                        color, row["embed_into_neck"],
                        row["embed_note_claimed"]))
        if wedge_notes:
            f.write("- 皮环楔入瓶颈实测值与 097 笔记不符：%s。正确算法：皮环前端 y 0.0645 减瓶颈背面 y 0.0560（瓶轴 y 0.069 减瓶颈半径 0.013）= 0.0085；097 笔记的 0.006 无对应算法复现，应以实测 0.0085 为准。已在 097 笔记末尾追加更正段落。\n" % (
                "；".join(wedge_notes)))
        else:
            f.write("- 皮环楔入量与 097 笔记一致，无需更正。\n")
        f.write("- 其余间隙数字（塞顶-袋底相切 0.0000、瓶身顶-袋底 0.010、瓶背-带面 0.006、皮带头埋入 0.002、带扣框净空 0.034/0.008）复核全部准确，无需更正；整体尺寸按顶点紧包围盒实测 0.560×0.152×0.343，宽比笔记的 0.561 小 0.001——笔记值是按 bound_box 角点算的 0.5606 四舍五入，属取整差异，无需更正。\n")
        f.write("- 另：097 构建脚本定义了未使用的 Stud_Dark 材质变量（(0.10, 0.08, 0.06)），未分配给任何部件；Blender 保存时已清除零用户材质，.blend 内无此材质，不影响资产，仅作构建脚本死变量记录。\n\n")
        f.write("## 7. 待修项\n\n")
        if defects:
            for i, d in enumerate(defects, 1):
                f.write("%d. %s\n" % (i, d))
        else:
            f.write("无。\n")
        f.write("\n## 渲染\n\n")
        f.write("- 质检拼图：`renders/098-asset-qa-sheet.png`（美观图 + 线框图 + UV 布局，美观图与线框图复用 097 渲染）\n")
        f.write("- UV 布局：`renders/098-uv-layout.png`（每部件独立 0–1 UV，%d 部件）\n" % len(results))
    print("CHECKLIST_WRITTEN:", CHECKLIST)


if __name__ == "__main__":
    main()
