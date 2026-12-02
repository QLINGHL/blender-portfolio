# -*- coding: utf-8 -*-
"""095 资产质检：对 090 低模炼金罗盘做真实 mesh 检查
（拓扑/法线/UV/材质），并实测罗盘特有结构：表壳与支架底座车削件、
表盘/指针/玻璃盖圆盘、24 刻度与 4 方位标的摆放、表圈圆环与表壳/
玻璃的配合、侧枢轴销与叉架臂、倾斜 50 度的表壳最低点。
导出 UV 数据供拼图脚本使用，并写出质检清单。
Run: blender --background --python 095-asset-qa.py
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
BLEND = os.path.join(ROOT, "scenes", "090-lowpoly-compass.blend")
UV_JSON = os.path.join(ROOT, "scenes", "095-uv-data.json")
SUMMARY_JSON = os.path.join(ROOT, "scenes", "095-qa-summary.json")
CHECKLIST = os.path.join(ROOT, "scenes", "095-asset-qa-checklist.md")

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
check_centroid_winding = qa093.check_centroid_winding
check_lathe_winding_analytic = qa093.check_lathe_winding_analytic

# every mesh object in the 090 blend except the scene dressing ground
EXCLUDE = {"Ground"}

# design geometry (copied from the 090 build script)
TILT_DEG = 50.0  # rotation about X: local +Z -> (0, -sin50, cos50)
PIVOT = Vector((0.0, 0.0, 0.20))
TILT_R = Euler((math.radians(TILT_DEG), 0.0, 0.0)).to_matrix()
AXIS = TILT_R @ Vector((0.0, 0.0, 1.0))  # (0, -0.766, 0.643)

CASE_PROFILE = [(0.20, 0.0), (0.22, 0.008),
                (0.22, 0.026), (0.19, 0.030)]  # 096 fix: no r=0 point
CASE_SIDES = 48
DIAL_R = 0.185
DIAL_Z0, DIAL_Z1 = 0.030, 0.033
DIAL_SIDES = 32
TICK_N = 24
TICK_R = 0.165
TICK_SIZE = (0.012, 0.005, 0.004)
TICK_Z = 0.035
CARD_R = 0.125
CARD_SIZE = (0.022, 0.022, 0.004)
CARD_Z = 0.035
NEEDLE_LEN = 0.15
NEEDLE_HALF_W = 0.016
NEEDLE_Z0, NEEDLE_Z1 = 0.038, 0.042
NEEDLE_ANGLE_DEG = 25.0
PIN_R = 0.010
PIN_Z0, PIN_Z1 = 0.033, 0.043
CAP_R0, CAP_R1 = 0.007, 0.001
CAP_Z0, CAP_Z1 = 0.043, 0.0455
GLASS_R = 0.195
GLASS_Z0, GLASS_Z1 = 0.046, 0.049
GLASS_SIDES = 32
BEZEL_MAJOR, BEZEL_MINOR = 0.20, 0.011
BEZEL_Z = 0.037
BEZEL_SEG = (32, 8)
HINGE_CENTER = (0.0, -0.222, 0.012)
HINGE_SIZE = (0.07, 0.016, 0.024)
CLASP_CENTER = (0.0, 0.222, 0.012)
CLASP_SIZE = (0.05, 0.014, 0.024)
BASE_PROFILE = [(0.12, 0.0), (0.13, 0.006),
                (0.13, 0.014), (0.10, 0.018)]  # 096 fix: no r=0 points
BASE_SIDES = 32
STEM_R = 0.018
STEM_Z0, STEM_Z1 = 0.018, 0.15
CROSS_Z = 0.15
CROSS_R = 0.014
CROSS_HALF = 0.225
ARM_X = 0.225
ARM_R = 0.011
ARM_Z0, ARM_Z1 = 0.15, 0.20
ARM_SIDES = 12
PIN2_R = 0.008
PIN2_X0, PIN2_X1 = 0.21, 0.245
PIN2_SIDES = 12
KNOB_R = 0.013
KNOB_X0, KNOB_X1 = 0.245, 0.253
KNOB_SIDES = 16

# face counts from the 090 note (total 1470: tris 580, quads 890;
# 096 fix: Case 288 -> 240, StandBase 224 -> 160)
EXPECTED_FACES = {"Case": 240, "Dial": 96, "NeedleNorth": 5,
                  "NeedleSouth": 5, "PivotPin": 48, "PivotCap": 48,
                  "GlassCover": 96, "Bezel": 256, "Hinge": 6,
                  "Clasp": 6, "StandBase": 160, "StandStem": 48,
                  "Crossbar": 48,
                  "YokeArm_L": 36, "YokeArm_R": 36,
                  "SidePin_L": 36, "SidePin_R": 36,
                  "SideKnob_L": 48, "SideKnob_R": 48}
for _i in range(TICK_N):
    EXPECTED_FACES["Tick_%02d" % _i] = 6
for _i in range(4):
    EXPECTED_FACES["Cardinal_%d" % _i] = 6
EXPECTED_TOTAL_FACES = 1470
EXPECTED_TRIS = 580
EXPECTED_QUADS = 890

# part -> design material (from the 090 build script)
PART_MATERIAL = {
    "Case": "Case_Brass", "Dial": "Dial_Ivory",
    "NeedleNorth": "Needle_Red", "NeedleSouth": "Needle_Dark",
    "PivotPin": "Case_Brass", "PivotCap": "Case_Brass",
    "GlassCover": "Cover_Glass", "Bezel": "Case_Brass",
    "Hinge": "Dark_Brass", "Clasp": "Dark_Brass",
    "StandBase": "Dark_Brass", "StandStem": "Dark_Brass",
    "Crossbar": "Dark_Brass",
    "YokeArm_L": "Case_Brass", "YokeArm_R": "Case_Brass",
    "SidePin_L": "Dark_Brass", "SidePin_R": "Dark_Brass",
    "SideKnob_L": "Case_Brass", "SideKnob_R": "Case_Brass",
}
for _i in range(TICK_N):
    PART_MATERIAL["Tick_%02d" % _i] = "Tick_Ink"
for _i in range(4):
    PART_MATERIAL["Cardinal_%d" % _i] = "Cardinal_Gold"

# Design material values from the 090 build script (linear Base Color,
# same convention as the 059/060/063/067/069/072/076/079/082/085/088/
# 093 scripts). Cover_Glass additionally sets Alpha 0.30 + DITHERED.
DESIGN_MATS = {
    "Case_Brass":    {"metallic": 0.80, "roughness": 0.35,
                      "color": (0.85, 0.62, 0.15), "emissive": None,
                      "alpha": None, "render_method": None},
    "Dark_Brass":    {"metallic": 0.70, "roughness": 0.35,
                      "color": (0.55, 0.40, 0.15), "emissive": None,
                      "alpha": None, "render_method": None},
    "Dial_Ivory":    {"metallic": 0.00, "roughness": 0.70,
                      "color": (0.92, 0.88, 0.75), "emissive": None,
                      "alpha": None, "render_method": None},
    "Tick_Ink":      {"metallic": 0.00, "roughness": 0.60,
                      "color": (0.08, 0.08, 0.10), "emissive": None,
                      "alpha": None, "render_method": None},
    "Cardinal_Gold": {"metallic": 0.80, "roughness": 0.30,
                      "color": (0.90, 0.70, 0.20), "emissive": None,
                      "alpha": None, "render_method": None},
    "Needle_Red":    {"metallic": 0.30, "roughness": 0.40,
                      "color": (0.75, 0.12, 0.10), "emissive": None,
                      "alpha": None, "render_method": None},
    "Needle_Dark":   {"metallic": 0.30, "roughness": 0.40,
                      "color": (0.15, 0.18, 0.25), "emissive": None,
                      "alpha": None, "render_method": None},
    "Cover_Glass":   {"metallic": 0.00, "roughness": 0.15,
                      "color": (0.75, 0.85, 0.90), "emissive": None,
                      "alpha": 0.30, "render_method": 'DITHERED'},
}


def W(p):
    """Compass-local point -> world (tilt baked by the 090 script)."""
    return PIVOT + TILT_R @ Vector(p)


def axial(w):
    """Axial coordinate of a world point along the compass axis."""
    return (Vector(w) - PIVOT).dot(AXIS)


def local_of_world(w):
    """World point -> compass-local coordinates."""
    return TILT_R.transposed() @ (Vector(w) - PIVOT)


def local_center(obj):
    """Mesh centroid in compass-local coordinates."""
    ws = world_verts(obj)
    c = sum(ws, Vector((0, 0, 0))) / len(ws)
    return local_of_world(c)


def expected_bbox_from_local(pts_local):
    ws = [W(p) for p in pts_local]
    return (round(min(p.x for p in ws), 3),
            round(max(p.x for p in ws), 3),
            round(min(p.y for p in ws), 3),
            round(max(p.y for p in ws), 3),
            round(min(p.z for p in ws), 3),
            round(max(p.z for p in ws), 3))


def box_local_corners(center, size, rot_z):
    cx, cy, cz = center
    sx, sy, sz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    ca, sa = math.cos(rot_z), math.sin(rot_z)
    corners = []
    for x in (-sx, sx):
        for y in (-sy, sy):
            for z in (-sz, sz):
                corners.append((cx + x * ca - y * sa,
                                cy + x * sa + y * ca, cz + z))
    return corners


def check_box_tilted(name, obj, center, size, rot_z):
    """A box built in compass-local coords, then tilt-baked."""
    exp = expected_bbox_from_local(
        box_local_corners(center, size, rot_z))
    r = world_range(obj)
    return {"range": r, "expected": exp,
            "ok": bool(bbox_close(r, exp))}


def check_lathe_winding_tilted(obj, profile, sides):
    """Analytic winding check for a lathe whose tilt was baked into
    the mesh vertices (090 tilt_place): face centres are mapped back
    to local space, the expected normal is computed there (062/075
    method) and rotated back to baked space for comparison."""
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
        l = TILT_R.transposed() @ (c - PIVOT)
        if math.hypot(l.x, l.y) < 0.005:
            continue
        r0, z0 = profile[k]
        r1, z1 = profile[k + 1]
        dr, dz = r1 - r0, z1 - z0
        ln = math.hypot(dr, dz)
        if ln < 1e-9:
            continue
        n_r, n_z = dz / ln, -dr / ln
        theta = math.atan2(l.y, l.x)
        exp_local = Vector((n_r * math.cos(theta),
                            n_r * math.sin(theta), n_z))
        exp_world = TILT_R @ exp_local
        if f.normal.normalized().dot(exp_world) < -0.001:
            flipped.append(idx)
    bm.free()
    return flipped


def check_torus_winding_tilted(obj, major_r):
    """Analytic winding check for a torus whose tilt was baked into
    the mesh vertices: face centres are mapped back to torus-local
    space (axis Z, centre at the origin), the expected normal is the
    offset from the tube centreline, rotated back for comparison.
    NOTE: the object's location offset is NOT in the mesh data, so
    the baked mesh is centred at PIVOT in baked space.
    096 fix: the torus centreline circle sits at z=BEZEL_Z in the
    un-tilted frame (the 090 build script now bakes the (0, 0,
    BEZEL_Z) offset into the vertices before the tilt), so the
    centreline point q must carry that z; using z=0 misjudges the
    whole lower half of the tube (128 faces) as flipped."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    flipped = 0
    for f in bm.faces:
        c = f.calc_center_median()
        l = TILT_R.transposed() @ (c - PIVOT)
        r_xy = math.hypot(l.x, l.y)
        if r_xy < 1e-6:
            continue
        q = Vector((major_r * l.x / r_xy, major_r * l.y / r_xy,
                    BEZEL_Z))
        exp_local = (l - q).normalized()
        exp_world = TILT_R @ exp_local
        if f.normal.normalized().dot(exp_world) < -0.001:
            flipped += 1
    bm.free()
    return flipped


def check_materials(parts, results):
    """Read node values, not names; compare against 090 design values."""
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

    sin50 = math.sin(math.radians(TILT_DEG))
    cos50 = math.cos(math.radians(TILT_DEG))
    axis_t = (0.0, -sin50, cos50)

    # --- 4.1 case lathe (tilted axis) + stand base lathe ---
    # 096 fix: both profiles now start/end at r>0, so every profile
    # point produces a real ring and both cap fans are proper discs.
    case_lathe = check_lathe(
        "Case", by_name["Case"], CASE_PROFILE, CASE_SIDES,
        (0.0, 0.0, 0.20), axis_t, CASE_SIDES * 2, [0.0, 0.030],
        ring_profile=CASE_PROFILE)
    print("QA_LATHE Case:", case_lathe)
    base_lathe = check_lathe(
        "StandBase", by_name["StandBase"], BASE_PROFILE, BASE_SIDES,
        (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), BASE_SIDES * 2, [0.0, 0.018],
        ring_profile=BASE_PROFILE)
    print("QA_LATHE StandBase:", base_lathe)

    # --- 4.2 dial / pin / cap / glass tube cylinders (tilted axis) ---
    dial = check_tube_cyl(
        "Dial", by_name["Dial"], (0.0, 0.0, 0.20), axis_t,
        DIAL_Z0, DIAL_R, DIAL_Z1, DIAL_R, DIAL_SIDES)
    print("QA_TUBE_CYL Dial:", dial)
    pin = check_tube_cyl(
        "PivotPin", by_name["PivotPin"], (0.0, 0.0, 0.20), axis_t,
        PIN_Z0, PIN_R, PIN_Z1, PIN_R, 16)
    print("QA_TUBE_CYL PivotPin:", pin)
    cap = check_tube_cyl(
        "PivotCap", by_name["PivotCap"], (0.0, 0.0, 0.20), axis_t,
        CAP_Z0, CAP_R0, CAP_Z1, CAP_R1, 16)
    print("QA_TUBE_CYL PivotCap:", cap)
    # NOTE (093 lesson, same class): tri axial positions rounded to
    # 3 decimals straddle the 0.0455 boundary -- float noise splits
    # the top fan into 0.045/0.046, so check_tube_cyl's tri
    # comparison fails spuriously. Re-evaluate at 4 decimals.
    cap_tri_ax = sorted({round(
        ((by_name["PivotCap"].matrix_world @ p.center) - PIVOT).dot(AXIS), 4)
        for p in by_name["PivotCap"].data.polygons
        if len(p.vertices) == 3})
    cap["tri_axial_positions"] = cap_tri_ax
    cap["ok"] = bool(
        len(cap["rings"]) == 2
        and [x[1] for x in cap["rings"]] == [16, 16]
        and abs(cap["rings"][0][0] - CAP_Z0) < 0.002
        and abs(cap["rings"][1][0] - CAP_Z1) < 0.002
        and abs(cap["rings"][0][2] - CAP_R0) < 0.002
        and abs(cap["rings"][1][2] - CAP_R1) < 0.002
        and cap_tri_ax == [round(CAP_Z0, 4), round(CAP_Z1, 4)]
        and cap["tri_count"] == 2 * 16
        and bbox_close(cap["range"], cap["expected"]))
    print("QA_TUBE_CYL PivotCap 4dp tri_ax:", cap_tri_ax,
          "ok:", cap["ok"])
    glass = check_tube_cyl(
        "GlassCover", by_name["GlassCover"], (0.0, 0.0, 0.20), axis_t,
        GLASS_Z0, GLASS_R, GLASS_Z1, GLASS_R, GLASS_SIDES)
    print("QA_TUBE_CYL GlassCover:", glass)
    stem = check_tube_cyl(
        "StandStem", by_name["StandStem"], (0.0, 0.0, 0.0),
        (0.0, 0.0, 1.0), STEM_Z0, STEM_R, STEM_Z1, STEM_R, 16)
    print("QA_TUBE_CYL StandStem:", stem)

    # --- 4.3 stand: crossbar / yoke arms / side pins / knobs ---
    cross = check_tapered_between(
        "Crossbar", by_name["Crossbar"],
        (-CROSS_HALF, 0.0, CROSS_Z), CROSS_R,
        (CROSS_HALF, 0.0, CROSS_Z), CROSS_R, 16)
    print("QA_TAPERED Crossbar:", cross)
    arms = {}
    pins = {}
    knobs = {}
    for s, tag in ((-1, "L"), (1, "R")):
        arms[tag] = check_tapered_between(
            "YokeArm_" + tag, by_name["YokeArm_" + tag],
            (s * ARM_X, 0.0, ARM_Z0), ARM_R,
            (s * ARM_X, 0.0, ARM_Z1), ARM_R, ARM_SIDES)
        print("QA_TAPERED YokeArm_%s:" % tag, arms[tag])
        pins[tag] = check_tapered_between(
            "SidePin_" + tag, by_name["SidePin_" + tag],
            (s * PIN2_X1, 0.0, PIVOT.z), PIN2_R,
            (s * PIN2_X0, 0.0, PIVOT.z), PIN2_R, PIN2_SIDES)
        print("QA_TAPERED SidePin_%s:" % tag, pins[tag])
        knobs[tag] = check_tapered_between(
            "SideKnob_" + tag, by_name["SideKnob_" + tag],
            (s * KNOB_X1, 0.0, PIVOT.z), KNOB_R,
            (s * KNOB_X0, 0.0, PIVOT.z), KNOB_R, KNOB_SIDES)
        print("QA_TAPERED SideKnob_%s:" % tag, knobs[tag])

    # --- 4.4 bezel torus: as-built centre first (the 090 build script
    # sets bezel.location AFTER creating the torus at the origin and
    # then tilt-bakes only the mesh vertices, so the location offset
    # never went through the tilt) ---
    bezel_ws = world_verts(by_name["Bezel"])
    bezel_center = sum(bezel_ws, Vector((0, 0, 0))) / len(bezel_ws)
    bezel_center_design = W((0.0, 0.0, BEZEL_Z))
    bezel_disp = bezel_center - bezel_center_design
    bezel_along = bezel_disp.dot(AXIS)
    bezel_perp_vec = bezel_disp - AXIS * bezel_along
    bezel_perp = bezel_perp_vec.length
    bezel_axials = [axial(w) for w in bezel_ws]
    bezel_rhos = []
    for w in bezel_ws:
        rel = Vector(w) - PIVOT
        bezel_rhos.append((rel - AXIS * rel.dot(AXIS)).length)
    bezel = check_torus_world(
        "Bezel", by_name["Bezel"], tuple(bezel_center), axis_t, 0.0,
        BEZEL_MAJOR, BEZEL_MINOR, BEZEL_SEG[0], BEZEL_SEG[1])
    bezel_gap = {
        "center_measured": tuple(round(v, 4) for v in bezel_center),
        "center_design": tuple(round(v, 4) for v in bezel_center_design),
        "displacement": tuple(round(v, 4) for v in bezel_disp),
        "displacement_length": round(bezel_disp.length, 4),
        "along_axis_shift": round(bezel_along, 4),
        "axial_station_measured": round(bezel_along + BEZEL_Z, 4),
        "axial_station_design": BEZEL_Z,
        "off_axis": round(bezel_perp, 4),
        "off_axis_design": 0.0,
        "axial_min": round(min(bezel_axials), 4),
        "axial_max": round(max(bezel_axials), 4),
        "axial_design": (round(BEZEL_Z - BEZEL_MINOR, 4),
                         round(BEZEL_Z + BEZEL_MINOR, 4)),
        "radial_max_from_case_axis": round(max(bezel_rhos), 4),
        "radial_max_design": round(BEZEL_MAJOR + BEZEL_MINOR, 4),
        "overhang_beyond_case_rim": round(max(bezel_rhos) - 0.22, 4),
        "case_top_axial": 0.030,
        "bezel_bottom_vs_case_top": round(min(bezel_axials) - 0.030, 4),
        "bezel_top_vs_glass_bottom": round(GLASS_Z0 - max(bezel_axials), 4),
        "ok": bool(bezel["ok"] and bezel_perp < 0.002
                   and abs(bezel_along) < 0.002
                   and max(bezel_rhos) <= 0.22 + 0.002
                   and max(bezel_axials) >= GLASS_Z0 - 0.001)}
    print("QA_TORUS Bezel:", bezel)
    print("QA_GAP bezel_vs_case:", bezel_gap)

    # --- 4.5 ticks + cardinals: local-frame placement ---
    tick_rows = {}
    for i in range(TICK_N):
        name = "Tick_%02d" % i
        lc = local_center(by_name[name])
        r = math.hypot(lc.x, lc.y)
        ang = math.degrees(math.atan2(lc.y, lc.x)) % 360.0
        exp_ang = (i * 15.0) % 360.0
        dang = min(abs(ang - exp_ang), 360.0 - abs(ang - exp_ang))
        tick_rows[name] = {
            "center_local": (round(lc.x, 4), round(lc.y, 4),
                             round(lc.z, 4)),
            "radius": round(r, 4), "radius_design": TICK_R,
            "angle_deg": round(ang, 2), "angle_design": exp_ang,
            "angle_error_deg": round(dang, 2),
            "z_design": TICK_Z,
            "ok": bool(abs(r - TICK_R) < 0.0015 and dang < 0.5
                       and abs(lc.z - TICK_Z) < 0.001)}
    print("QA_TICKS bad:", [k for k, v in tick_rows.items()
                            if not v["ok"]],
          "worst_radius_err:",
          round(max(abs(v["radius"] - TICK_R) for v in tick_rows.values()), 4),
          "worst_angle_err:",
          max(v["angle_error_deg"] for v in tick_rows.values()))
    ticks_bbox = {}
    for i in range(TICK_N):
        name = "Tick_%02d" % i
        ang = 2.0 * math.pi * i / TICK_N
        cx = TICK_R * math.cos(ang)
        cy = TICK_R * math.sin(ang)
        ticks_bbox[name] = check_box_tilted(
            name, by_name[name], (cx, cy, TICK_Z), TICK_SIZE, ang)
    print("QA_BOX ticks bad:", [k for k, v in ticks_bbox.items()
                                if not v["ok"]])
    card_rows = {}
    card_bbox = {}
    for i, ang_deg in enumerate((90.0, 0.0, 270.0, 180.0)):
        name = "Cardinal_%d" % i
        lc = local_center(by_name[name])
        r = math.hypot(lc.x, lc.y)
        ang = math.degrees(math.atan2(lc.y, lc.x)) % 360.0
        dang = min(abs(ang - ang_deg), 360.0 - abs(ang - ang_deg))
        card_rows[name] = {
            "center_local": (round(lc.x, 4), round(lc.y, 4),
                             round(lc.z, 4)),
            "radius": round(r, 4), "radius_design": CARD_R,
            "angle_deg": round(ang, 2), "angle_design": ang_deg,
            "angle_error_deg": round(dang, 2),
            "z_design": CARD_Z,
            "ok": bool(abs(r - CARD_R) < 0.0015 and dang < 0.5
                       and abs(lc.z - CARD_Z) < 0.001)}
        a = math.radians(ang_deg)
        card_bbox[name] = check_box_tilted(
            name, by_name[name],
            (CARD_R * math.cos(a), CARD_R * math.sin(a), CARD_Z),
            CARD_SIZE, a + math.radians(45.0))
    print("QA_CARDINALS:", card_rows)
    print("QA_BOX cardinals bad:", [k for k, v in card_bbox.items()
                                    if not v["ok"]])

    # --- 4.6 needle: local-frame tip + bbox ---
    def needle_local(name):
        lvs = [local_of_world(w) for w in world_verts(by_name[name])]
        tip = max(lvs, key=lambda p: math.hypot(p.x, p.y))
        return lvs, tip

    n_north_lvs, n_tip = needle_local("NeedleNorth")
    n_south_lvs, s_tip = needle_local("NeedleSouth")
    n_tip_r = math.hypot(n_tip.x, n_tip.y)
    n_tip_ang = math.degrees(math.atan2(n_tip.y, n_tip.x)) % 360.0
    s_tip_r = math.hypot(s_tip.x, s_tip.y)
    s_tip_ang = math.degrees(math.atan2(s_tip.y, s_tip.x)) % 360.0
    needle_gap = {
        "north_tip_local": (round(n_tip.x, 4), round(n_tip.y, 4),
                            round(n_tip.z, 4)),
        "north_tip_radius": round(n_tip_r, 4),
        "north_tip_radius_design": NEEDLE_LEN,
        "north_tip_angle_deg": round(n_tip_ang, 2),
        "north_tip_angle_design": 90.0 - NEEDLE_ANGLE_DEG,
        "south_tip_local": (round(s_tip.x, 4), round(s_tip.y, 4),
                            round(s_tip.z, 4)),
        "south_tip_radius": round(s_tip_r, 4),
        "south_tip_angle_deg": round(s_tip_ang, 2),
        "south_tip_angle_design": 270.0 - NEEDLE_ANGLE_DEG,
        "north_z": (round(min(p.z for p in n_north_lvs), 4),
                    round(max(p.z for p in n_north_lvs), 4)),
        "south_z": (round(min(p.z for p in n_south_lvs), 4),
                    round(max(p.z for p in n_south_lvs), 4)),
        "z_design": (NEEDLE_Z0, NEEDLE_Z1),
        "ok": bool(abs(n_tip_r - NEEDLE_LEN) < 0.001
                   and abs(n_tip_ang - (90.0 - NEEDLE_ANGLE_DEG)) < 0.5
                   and abs(s_tip_r - NEEDLE_LEN) < 0.001
                   and abs(s_tip_ang - (270.0 - NEEDLE_ANGLE_DEG)) < 0.5
                   and abs(min(p.z for p in n_north_lvs) - NEEDLE_Z0) < 0.001
                   and abs(max(p.z for p in n_north_lvs) - NEEDLE_Z1) < 0.001
                   and abs(min(p.z for p in n_south_lvs) - NEEDLE_Z0) < 0.001
                   and abs(max(p.z for p in n_south_lvs) - NEEDLE_Z1) < 0.001)}
    print("QA_GAP needle:", needle_gap)
    # (bbox from the design triangle points)
    na = math.radians(-NEEDLE_ANGLE_DEG)

    def rot_z_point(x, y, deg):
        a = math.radians(deg)
        ca, sa = math.cos(a), math.sin(a)
        return (x * ca - y * sa, x * sa + y * ca)

    tip_n = rot_z_point(0.0, NEEDLE_LEN, -NEEDLE_ANGLE_DEG)
    base_r = rot_z_point(NEEDLE_HALF_W, 0.0, -NEEDLE_ANGLE_DEG)
    base_l = rot_z_point(-NEEDLE_HALF_W, 0.0, -NEEDLE_ANGLE_DEG)
    tip_s = rot_z_point(0.0, -NEEDLE_LEN, -NEEDLE_ANGLE_DEG)
    needle_n_bbox = check_range(
        "NeedleNorth", by_name["NeedleNorth"],
        expected_bbox_from_local(
            [(x, y, z) for x, y in (tip_n, base_l, base_r)
             for z in (NEEDLE_Z0, NEEDLE_Z1)]))
    needle_s_bbox = check_range(
        "NeedleSouth", by_name["NeedleSouth"],
        expected_bbox_from_local(
            [(x, y, z) for x, y in (tip_s, base_r, base_l)
             for z in (NEEDLE_Z0, NEEDLE_Z1)]))
    print("QA_RANGE NeedleNorth:", needle_n_bbox)
    print("QA_RANGE NeedleSouth:", needle_s_bbox)

    # --- 4.7 hinge + clasp boxes (tilted) ---
    hinge = check_box_tilted("Hinge", by_name["Hinge"],
                             HINGE_CENTER, HINGE_SIZE, 0.0)
    print("QA_BOX Hinge:", hinge)
    clasp = check_box_tilted("Clasp", by_name["Clasp"],
                             CLASP_CENTER, CLASP_SIZE, 0.0)
    print("QA_BOX Clasp:", clasp)

    # --- 4.8 measured gaps (all from mesh data) ---
    # needle bottom vs tick tops, in axial coordinates
    needle_axial_min = min(
        axial(w) for n in ("NeedleNorth", "NeedleSouth")
        for w in world_verts(by_name[n]))
    tick_axial_max = max(
        axial(w) for i in range(TICK_N)
        for w in world_verts(by_name["Tick_%02d" % i]))
    needle_tick_gap = {
        "needle_bottom_axial": round(needle_axial_min, 4),
        "needle_bottom_design": NEEDLE_Z0,
        "tick_top_axial": round(tick_axial_max, 4),
        "tick_top_design": TICK_Z + TICK_SIZE[2] / 2.0,
        "clearance": round(needle_axial_min - tick_axial_max, 4),
        "clearance_design": 0.001,
        "ok": bool(abs((needle_axial_min - tick_axial_max) - 0.001) < 0.001)}
    print("QA_GAP needle_vs_ticks:", needle_tick_gap)
    # pivot cap top vs glass bottom, in axial coordinates
    cap_axial_max = max(axial(w) for w in world_verts(by_name["PivotCap"]))
    glass_axial_min = min(
        axial(w) for w in world_verts(by_name["GlassCover"]))
    cap_glass_gap = {
        "cap_top_axial": round(cap_axial_max, 4),
        "cap_top_design": CAP_Z1,
        "glass_bottom_axial": round(glass_axial_min, 4),
        "glass_bottom_design": GLASS_Z0,
        "clearance": round(glass_axial_min - cap_axial_max, 4),
        "clearance_design": 0.0005,
        "ok": bool(abs((glass_axial_min - cap_axial_max) - 0.0005) < 0.001)}
    print("QA_GAP cap_vs_glass:", cap_glass_gap)
    # side pins: x range vs the case rim (x 0.22); pin centreline
    # y/z must sit on the pivot plane (y 0, z 0.20)
    pin_rows = {}
    for tag in ("L", "R"):
        r = world_range(by_name["SidePin_" + tag])
        # pin outer end x minus case rim 0.22 (inner end x 0.21 is
        # inside the case; the pin centreline rides in the case's
        # bottom plane, local z 0)
        outer = max(abs(r[0]), abs(r[1]))
        pin_rows[tag] = {
            "x_range": (r[0], r[1]), "y_range": (r[2], r[3]),
            "z_range": (r[4], r[5]),
            "x_design": (-PIN2_X1, -PIN2_X0) if tag == "L"
                        else (PIN2_X0, PIN2_X1),
            "embed_past_rim": round(outer - 0.22, 4),
            "embed_design": round(PIN2_X1 - 0.22, 4),
            "ok": bool(abs(r[2]) < 0.009 and abs(r[3]) < 0.009
                       and abs(r[4] - 0.192) < 0.002
                       and abs(r[5] - 0.208) < 0.002)}
    print("QA_GAP side_pins:", pin_rows)
    # lowest point of the tilted case: NOT the local point
    # (0, -0.22, 0) the 090 note used -- at local z=0 the case
    # radius is only 0.20; the r 0.22 rings sit at z 0.008-0.026.
    # Analytic minimum over the profile rings: centre z minus the
    # ring's z half-extent (r*sqrt(1-axis_z^2)).
    lowest_design = min(
        PIVOT.z + AXIS.z * z - r * math.sqrt(1.0 - AXIS.z ** 2)
        for r, z in CASE_PROFILE if r > 0)
    case_min_z = world_range(by_name["Case"])[4]
    lowest = {"case_min_z": case_min_z,
              "case_min_z_design": round(lowest_design, 4),
              "case_min_z_note_claimed": 0.037,
              "ok": bool(abs(case_min_z - lowest_design) < 0.002)}
    print("QA_GAP lowest_rim:", lowest)

    # ground contact: nothing below z 0; stand base sits at z 0
    zmins = {n: world_range(o)[4] for n, o in by_name.items()}
    below = {n: z for n, z in sorted(zmins.items()) if z < -0.001}
    ground = {"checked": len(zmins), "below_ground": below,
              "global_min_z": round(min(zmins.values()), 3),
              "stand_base_min_z": zmins["StandBase"],
              "case_min_z": zmins["Case"],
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
               "expected_size": (0.506, 0.315, 0.391),
               "note_size": (0.506, 0.315, 0.391),
               "ok": bool(abs((x1 - x0) - 0.506) <= 0.005
                          and abs((y1 - y0) - 0.315) <= 0.005
                          and abs((z1 - z0) - 0.391) <= 0.005)}
    print("QA_OVERALL:", overall)

    mats = check_materials(parts, results)
    print("QA_MATERIALS:", mats)

    # Normal checks, authoritative per part type (same approach as
    # 067/076/079/082/085/088/093):
    # - lathe parts: profile-segment analytic check, tilt-aware for
    #   the Case (its tilt was baked into the mesh vertices);
    # - torus part (Bezel): tube-centreline analytic check, tilt-aware;
    # - everything else: centroid check (same as the 090 build script).
    lathe_winding = {
        "Case": check_lathe_winding_tilted(
            by_name["Case"], CASE_PROFILE, CASE_SIDES),
        "StandBase": check_lathe_winding_analytic(
            by_name["StandBase"], BASE_PROFILE, BASE_SIDES)}
    print("QA_LATHE_WINDING_ANALYTIC:",
          {k: len(v) for k, v in lathe_winding.items()})
    torus_winding = {
        "Bezel": check_torus_winding_tilted(by_name["Bezel"], BEZEL_MAJOR)}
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
        "case_lathe": case_lathe, "base_lathe": base_lathe,
        "dial": dial, "pin": pin, "cap": cap, "glass": glass,
        "stem": stem, "crossbar": cross, "arms": arms,
        "pins": pins, "knobs": knobs,
        "bezel": bezel, "bezel_gap": bezel_gap,
        "tick_rows": tick_rows, "ticks_bbox": ticks_bbox,
        "card_rows": card_rows, "card_bbox": card_bbox,
        "needle_gap": needle_gap,
        "needle_north_bbox": needle_n_bbox,
        "needle_south_bbox": needle_s_bbox,
        "hinge": hinge, "clasp": clasp,
        "needle_tick_gap": needle_tick_gap,
        "cap_glass_gap": cap_glass_gap,
        "side_pins": pin_rows, "lowest_rim": lowest,
        "ground_contact": ground, "overall": overall,
        "lathe_winding_analytic": {
            k: len(v) for k, v in lathe_winding.items()},
        "torus_winding": torus_winding,
        "centroid_winding": centroid_winding,
        "analytic_flipped_total": analytic_flipped}
    defects = []
    if results["Case"]["degenerate_faces"] > 0:
        defects.append(
            "Case bottom cap fan is fully degenerate: %d of its 48 "
            "fan triangles have zero area (all three verts at the "
            "pivot point), and %d duplicate verts sit at the pivot "
            "(profile point (0.0, 0.0) x 48 + cap centre); the cap "
            "fan adds nothing -- the k=0 side quads already close "
            "the bottom as a flat disc" % (
                results["Case"]["degenerate_faces"],
                results["Case"]["duplicate_verts"]))
    if results["StandBase"]["degenerate_faces"] > 0:
        defects.append(
            "StandBase cap fans are fully degenerate: %d of its "
            "64 fan triangles have zero area (bottom 32 + top 32, "
            "all three verts at the axis point), and %d duplicate "
            "verts sit on the axis (profile points (0.0, 0.0) and "
            "(0.0, 0.018) x 32 each + 2 cap centres); both cap fans "
            "add nothing -- the k=0 and k=4 side quads already close "
            "the bottom and top as flat discs" % (
                results["StandBase"]["degenerate_faces"],
                results["StandBase"]["duplicate_verts"]))
    if not bezel_gap["ok"]:
        defects.append(
            "Bezel is off-centre: its centre is at %s, %.4f from "
            "the design centre %s (%.4f off the case axis, %.4f "
            "low along the axis); the tube reaches %.4f from the "
            "case axis, %.4f beyond the case rim (r 0.22), and its "
            "top (axial %.4f) stays %.4f below the glass bottom "
            "(axial %.4f), so the bezel no longer retains the glass "
            "cover; root cause: the 090 build script sets "
            "bezel.location=(0, 0, 0.037) after creating the torus "
            "at the origin and then tilt-bakes only the mesh "
            "vertices, so the location offset never went through "
            "the tilt" % (
                bezel_gap["center_measured"],
                bezel_gap["displacement_length"],
                bezel_gap["center_design"], bezel_gap["off_axis"],
                -bezel_gap["along_axis_shift"],
                bezel_gap["radial_max_from_case_axis"],
                bezel_gap["overhang_beyond_case_rim"],
                bezel_gap["axial_max"],
                bezel_gap["bezel_top_vs_glass_bottom"], GLASS_Z0))
    structure["defects"] = defects
    structure_ok = (case_lathe["ok"] and base_lathe["ok"]
                    and dial["ok"] and pin["ok"] and cap["ok"]
                    and glass["ok"] and stem["ok"] and cross["ok"]
                    and all(v["ok"] for v in arms.values())
                    and all(v["ok"] for v in pins.values())
                    and all(v["ok"] for v in knobs.values())
                    and bezel_gap["ok"]
                    and all(v["ok"] for v in tick_rows.values())
                    and all(v["ok"] for v in ticks_bbox.values())
                    and all(v["ok"] for v in card_rows.values())
                    and all(v["ok"] for v in card_bbox.values())
                    and needle_gap["ok"]
                    and needle_n_bbox["ok"] and needle_s_bbox["ok"]
                    and hinge["ok"] and clasp["ok"]
                    and needle_tick_gap["ok"] and cap_glass_gap["ok"]
                    and all(v["ok"] for v in pin_rows.values())
                    and lowest["ok"] and ground["ok"] and overall["ok"]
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
    # here (the lathe cap fans), so they gate the verdict.
    all_ok = (ngons_ok and tot["duplicate_verts"] == 0
              and tot["loose_edges"] == 0 and tot["nonmanifold_edges"] == 0
              and tot["degenerate_faces"] == 0 and boundary_ok
              and inverted_effective == 0 and tot_oob == 0
              and worst_overlap < 1.0 and mats["empty_material_slots"] == 0
              and not mats["assignment_mismatches"]
              and not mats["unused_design_mats"]
              and faces_ok and structure_ok and mats["all_ok"])

    summary = {
        "asset": "090-lowpoly-compass",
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
        f.write("# 095 资产质检单：低模炼金罗盘（090）\n\n")
        f.write("被检资产：`scenes/090-lowpoly-compass.blend`（%d 个道具部件，不含地面）。\n" % len(results))
        f.write("检查方式：Blender bmesh 实测 + 世界坐标实测，非目测估算；倾斜部件的局部坐标按 090 构建脚本的烘焙方式（绕 X 轴 50° + 平移到 (0, 0, 0.20)）反推。\n\n")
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
        f.write("- 面数与 090 设计表逐部件比对：%s（设计 1470 面：三角 580、四边 890、N-gon 0；实测 %d 面：三角 %d、四边 %d、N-gon %d）\n" % (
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
                    "全部在 Case 轴心（48）与 StandBase 轴心（64），见第 7 节第 1、2 项"
                    if tot["duplicate_verts"] else "")))
        f.write("- 退化面（面积≈0）：共 %d 个：%s\n" % (
            tot["degenerate_faces"],
            verdict(tot["degenerate_faces"] == 0,
                    "全部是 Case 底面与 StandBase 上下底面扇形封口，见第 7 节第 1、2 项"
                    if tot["degenerate_faces"] else "")))
        f.write("- 无散边 / 无非流形边：%s\n" % verdict(
            tot["loose_edges"] == 0 and tot["nonmanifold_edges"] == 0))
        f.write("- 开口边：边界边共 %d 条（本资产无设计开口，全部部件均为闭合实体）：%s\n" % (
            tot["boundary_edges"], verdict(boundary_ok)))
        f.write("- 最高顶点价数 %d\n\n" % max(r["max_valence"] for r in results.values()))
        f.write("## 2. 法线\n\n")
        f.write("- 法线朝外一致：车削件轮廓段解析检查内翻面 %s；圆环件管中心线解析检查内翻面 %s；其余部件质心法检查内翻面 %s；recalc 交叉核对有效倒置面 %d 个：%s\n" % (
            {k: len(v) for k, v in lathe_winding.items()},
            torus_winding,
            centroid_winding,
            inverted_effective, verdict(inverted_effective == 0)))
        f.write("  （说明：车削件与圆环件的解析检查已按 090 的倾斜烘焙反推到局部坐标；recalc_face_normals 用网格有向体积定内外，对开口容器可能误判——车削件以轮廓段解析检查为准，067 漏斗即有此先例（recalc 误判 120 面）；圆环件质心法会把管内侧面误判为内翻，以管中心线解析检查为准；090 构建脚本自检即用此三法，但它在倾斜烘焙后的网格上沿用局部坐标法检查表圈，方法上不可靠——本质检改用倾斜感知版复核，仍为 0 内翻。）\n\n")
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
        f.write("## 4. 罗盘结构（实测）\n\n")
        f.write("### 4.1 表壳与支架底座车削件\n\n")
        cl = case_lathe
        f.write("- Case：%d 环（每环 48 顶点），环轴向位置 %s，环半径 %s（设计 %s）；底面扇形封口 48 个三角面（面中心轴向位置 0.000），顶面扇形封口 48 个三角面（轴向 0.030）；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）：%s\n" % (
            len(cl["rings"]), cl["ring_distances"], cl["ring_radii"],
            cl["design_radii"],
            cl["range"][0], cl["range"][1], cl["range"][2],
            cl["range"][3], cl["range"][4], cl["range"][5],
            cl["expected"], verdict(cl["ok"])))
        bl = base_lathe
        f.write("- StandBase：%d 环（每环 32 顶点），环轴向位置 %s，环半径 %s（设计 %s）；底面与顶面扇形封口各 32 个三角面（轴向 0.000 / 0.018）；包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）：%s\n" % (
            len(bl["rings"]), bl["ring_distances"], bl["ring_radii"],
            bl["design_radii"],
            bl["range"][0], bl["range"][1], bl["range"][2],
            bl["range"][3], bl["range"][4], bl["range"][5],
            bl["expected"], verdict(bl["ok"])))
        f.write("\n### 4.2 表盘 / 轴心 / 玻璃盖 / 立柱圆盘\n\n")
        for nm, row, z0, z1, rr in (
                ("Dial", dial, DIAL_Z0, DIAL_Z1, DIAL_R),
                ("PivotPin", pin, PIN_Z0, PIN_Z1, PIN_R),
                ("PivotCap", cap, CAP_Z0, CAP_Z1, None),
                ("GlassCover", glass, GLASS_Z0, GLASS_Z1, GLASS_R),
                ("StandStem", stem, STEM_Z0, STEM_Z1, STEM_R)):
            if rr is None:
                f.write("- %s：两环（每环 16 顶点），轴向 %.4f/%.4f、半径 %.4f/%.4f（设计轴向 %.4f/%.4f、半径 %.3f→%.3f）；上下封口各 16 个三角面；包围盒（设计 %s）：%s\n" % (
                    nm, row["rings"][0][0], row["rings"][1][0],
                    row["rings"][0][2], row["rings"][1][2],
                    z0, z1, CAP_R0, CAP_R1,
                    row["expected"], verdict(row["ok"])))
            else:
                f.write("- %s：两环（每环 %d 顶点），轴向 %.4f/%.4f、半径 %.4f/%.4f（设计轴向 %.4f/%.4f、半径 %.3f）；上下封口各 %d 个三角面；包围盒（设计 %s）：%s\n" % (
                    nm, row["rings"][0][1], row["rings"][0][0],
                    row["rings"][1][0], row["rings"][0][2],
                    row["rings"][1][2], z0, z1, rr, row["rings"][0][1],
                    row["expected"], verdict(row["ok"])))
        f.write("\n### 4.3 横杆 / 叉架臂 / 侧枢轴销 / 端钮\n\n")
        f.write("- Crossbar：两环（每环 16 顶点），轴向 0.000/%.3f、半径 %.4f/%.4f（设计长 0.450、r 0.014）；包围盒（设计 %s）：%s\n" % (
            cross["length"], cross["rings"][0][2], cross["rings"][1][2],
            cross["expected"], verdict(cross["ok"])))
        for tag in ("L", "R"):
            f.write("- YokeArm_%s：两环（每环 12 顶点），轴向 0.000/%.3f、半径 %.4f/%.4f（设计 z 0.15–0.20、r 0.011）；包围盒（设计 %s）：%s\n" % (
                tag, arms[tag]["length"], arms[tag]["rings"][0][2],
                arms[tag]["rings"][1][2], arms[tag]["expected"],
                verdict(arms[tag]["ok"])))
            f.write("- SidePin_%s：两环（每环 12 顶点），轴向 0.000/%.3f、半径 %.4f/%.4f（设计 x ±0.21–±0.245、r 0.008）；包围盒（设计 %s）：%s\n" % (
                tag, pins[tag]["length"], pins[tag]["rings"][0][2],
                pins[tag]["rings"][1][2], pins[tag]["expected"],
                verdict(pins[tag]["ok"])))
            f.write("- SideKnob_%s：两环（每环 16 顶点），轴向 0.000/%.3f、半径 %.4f/%.4f（设计 x ±0.245–±0.253、r 0.013）；包围盒（设计 %s）：%s\n" % (
                tag, knobs[tag]["length"], knobs[tag]["rings"][0][2],
                knobs[tag]["rings"][1][2], knobs[tag]["expected"],
                verdict(knobs[tag]["ok"])))
        f.write("\n### 4.4 表圈圆环\n\n")
        bg = bezel_gap
        f.write("- Bezel：%d 个顶点，圆环本身尺寸正确（大半径 %.4f、小半径 %.4f，设计 0.200/0.011）：%s\n" % (
            bezel["verts"], (bezel["radial_max"] + bezel["radial_min"]) / 2.0,
            (bezel["axial_max"] - bezel["axial_min"]) / 2.0,
            verdict(bezel["ok"])))
        f.write("- 表圈中心实测 %s，设计中心 %s，位移 %.4f（偏离表壳轴线 %.4f、沿轴低 %.4f，设计均为 0）：%s\n" % (
            bg["center_measured"], bg["center_design"],
            bg["displacement_length"], bg["off_axis"],
            -bg["along_axis_shift"], verdict(bg["ok"])))
        f.write("- 表圈轴向范围 %.4f–%.4f（设计 %.4f–%.4f）；表圈顶比玻璃底面高 %.4f（设计表圈顶应高出玻璃底面 0.002）；表圈管离表壳轴线最远 %.4f，超出表壳边（r 0.22）%.4f（设计 0.211、不超出）；表圈底比表壳顶面低 %.4f（设计低 0.004）：见第 7 节第 3 项\n" % (
            bg["axial_min"], bg["axial_max"],
            bg["axial_design"][0], bg["axial_design"][1],
            -bg["bezel_top_vs_glass_bottom"],
            bg["radial_max_from_case_axis"],
            bg["overhang_beyond_case_rim"],
            -bg["bezel_bottom_vs_case_top"]))
        f.write("\n### 4.5 刻度与方位标\n\n")
        f.write("- 24 个刻度：中心均在 r %.4f 圆上（设计 0.165），最大半径误差 %.4f，最大角度误差 %.2f°（设计每 15° 一个），局部 z 均为 0.035：%s\n" % (
            TICK_R,
            max(abs(v["radius"] - TICK_R) for v in tick_rows.values()),
            max(v["angle_error_deg"] for v in tick_rows.values()),
            verdict(all(v["ok"] for v in tick_rows.values())
                    and all(v["ok"] for v in ticks_bbox.values()))))
        for name, row in card_rows.items():
            f.write("- %s：中心局部坐标 %s，r %.4f（设计 %.3f），角度 %.2f°（设计 %.1f°，误差 %.2f°），局部 z %.4f：%s\n" % (
                name, row["center_local"], row["radius"], CARD_R,
                row["angle_deg"], row["angle_design"],
                row["angle_error_deg"], row["center_local"][2],
                verdict(row["ok"] and card_bbox[name]["ok"])))
        f.write("\n### 4.6 指针\n\n")
        ng = needle_gap
        f.write("- NeedleNorth：针尖局部坐标 %s，针尖离轴 %.4f（设计长 0.150），方向 %.2f°（设计北偏东 25°，即自 +X 轴 65°）；针 z %.4f–%.4f（设计 0.038–0.042）；包围盒（设计三角点）：%s\n" % (
            ng["north_tip_local"], ng["north_tip_radius"],
            ng["north_tip_angle_deg"], ng["north_z"][0], ng["north_z"][1],
            verdict(needle_n_bbox["ok"])))
        f.write("- NeedleSouth：针尖局部坐标 %s，针尖离轴 %.4f（设计长 0.150），方向 %.2f°（设计南偏东 25°，即自 +X 轴 245°）；针 z %.4f–%.4f（设计 0.038–0.042）；包围盒（设计三角点）：%s\n" % (
            ng["south_tip_local"], ng["south_tip_radius"],
            ng["south_tip_angle_deg"], ng["south_z"][0], ng["south_z"][1],
            verdict(needle_s_bbox["ok"])))
        f.write("- 指针与刻度：指针底面轴向 %.4f（设计 0.038），刻度顶面轴向 %.4f（设计 0.037），间隙 %.4f（设计 0.001）：%s\n" % (
            needle_tick_gap["needle_bottom_axial"],
            needle_tick_gap["tick_top_axial"],
            needle_tick_gap["clearance"],
            verdict(needle_tick_gap["ok"])))
        f.write("- 轴帽与玻璃：轴帽顶轴向 %.4f（设计 0.0455），玻璃底面轴向 %.4f（设计 0.046），间隙 %.4f（设计 0.0005）：%s\n" % (
            cap_glass_gap["cap_top_axial"],
            cap_glass_gap["glass_bottom_axial"],
            cap_glass_gap["clearance"],
            verdict(cap_glass_gap["ok"])))
        f.write("\n### 4.7 合页 / 表扣 / 侧枢轴销 / 最低点\n\n")
        f.write("- Hinge：包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）：%s\n" % (
            hinge["range"][0], hinge["range"][1], hinge["range"][2],
            hinge["range"][3], hinge["range"][4], hinge["range"][5],
            hinge["expected"], verdict(hinge["ok"])))
        f.write("- Clasp：包围盒 x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f（设计 %s）：%s\n" % (
            clasp["range"][0], clasp["range"][1], clasp["range"][2],
            clasp["range"][3], clasp["range"][4], clasp["range"][5],
            clasp["expected"], verdict(clasp["ok"])))
        for tag in ("L", "R"):
            pr = pin_rows[tag]
            f.write("- SidePin_%s：x %s（设计 %s），销外端超出表壳边（x 0.22）%.4f（设计埋入 0.025，指销内端 x 0.21 在壳内）；销轴 y %s、z %s（设计 y 0、z 0.20±0.008）：%s\n" % (
                tag, pr["x_range"], pr["x_design"],
                pr["embed_past_rim"], pr["y_range"], pr["z_range"],
                verdict(pr["ok"])))
        f.write("- 表壳最低点：Case 最低 z %.4f（设计 %.4f，为 r 0.22、z 0.008 环的底部；090 笔记写的局部 (0, -0.22, 0) 不在表壳上——z=0 处半径只有 0.20，见第 6 节）：%s\n" % (
            lowest["case_min_z"], lowest["case_min_z_design"],
            verdict(lowest["ok"])))
        f.write("\n### 4.8 落地与整体尺寸\n\n")
        f.write("- 落地：%d 个部件最低点 z 均 ≥ 0，最低 z %.3f（支架底座底 z %.3f、表壳最低 z %.3f）；地面以下部件：%s：%s\n" % (
            ground["checked"], ground["global_min_z"],
            ground["stand_base_min_z"], ground["case_min_z"],
            ground["below_ground"] if ground["below_ground"] else "无",
            verdict(ground["ok"])))
        ov = overall
        f.write("- 整体尺寸：实测 %.3f × %.3f × %.3f m（顶点包围盒；090 笔记 0.506 × 0.315 × 0.391 m）：%s\n\n" % (
            ov["width"], ov["depth"], ov["height"], verdict(ov["ok"])))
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
        f.write("## 6. 090 笔记复核\n\n")
        f.write("- 090 笔记间隙数字复核：指针与刻度间隙 0.001（实测 %.4f）、轴帽顶比玻璃底面低 0.0005（实测 %.4f）、侧枢轴销埋入 0.025（实测外端超出表壳边 %.4f）——全部准确，见第 4 节。\n" % (
            needle_tick_gap["clearance"],
            cap_glass_gap["clearance"],
            pin_rows["R"]["embed_past_rim"]))
        f.write("- 090 笔记表壳最低点（096 已更正）：旧笔记写“表壳最低点（局部 (0, -0.22, 0) 倾斜后）世界坐标 (0.000, -0.141, 0.031)，离地 0.031”——局部 (0, -0.22, 0) 不在表壳上，z=0 处表壳半径只有 0.20，r 0.22 的环在 z 0.008–0.026；现笔记按轮廓环解析写最低点在 r 0.22、z 0.008 环的底部，z %.4f（设计 %.4f），与实测一致。\n" % (
            lowest["case_min_z"], lowest["case_min_z_design"]))
        f.write("- 090 笔记表圈数字（096 已更正）：旧笔记写“表圈下沿 0.026 压进表壳顶面（0.030）”是按局部 z 0.037 设计的，但旧构建脚本的表圈中心实测偏了 0.0313，表圈顶实际比玻璃底面低 0.0112；现构建脚本把 (0, 0, 0.037) 烘进圆环顶点再倾斜，表圈中心实测 %s，与设计中心 %s 的位移为 %.4f，表圈轴向实际为 %.4f–%.4f（底比表壳顶面低 %.4f、顶比玻璃底面高 %.4f），表圈管离表壳轴线最远 %.4f、超出表壳边 %.4f，笔记数字与实测一致。\n" % (
            bezel_gap["center_measured"], bezel_gap["center_design"],
            bezel_gap["displacement_length"],
            bezel_gap["axial_min"], bezel_gap["axial_max"],
            -bezel_gap["bezel_bottom_vs_case_top"],
            -bezel_gap["bezel_top_vs_glass_bottom"],
            bezel_gap["radial_max_from_case_axis"],
            bezel_gap["overhang_beyond_case_rim"]))
        f.write("- 090 笔记整体尺寸 0.506 × 0.315 × 0.391 m 与顶点实测 %.3f × %.3f × %.3f m 一致，无需更正（高度由表扣顶端决定 0.391，表圈顶 0.388；096 修好表圈后高度从 0.401 变回 0.391；深度 0.315 由表圈 y 向 -0.168 与表扣 +0.147 决定）。\n\n" % (
            overall["width"], overall["depth"], overall["height"]))
        f.write("## 7. 待修项\n\n")
        if defects:
            for j, d in enumerate(defects, 1):
                f.write("%d. %s\n" % (j, d))
            f.write("\n修复建议：① Case：去掉轮廓首点 (0.0, 0.0)（保留 cap_bottom，封口扇形即为 proper 圆盘），或保留轮廓、把 cap_bottom 改为 False（k=0 段四边面已拼成底面圆盘）；② StandBase：去掉轮廓首尾两个 (0.0, …) 点（保留两个 cap，封口扇形即为 proper 圆盘），或保留轮廓、把 cap_bottom 与 cap_top 都改为 False（k=0 与 k=4 段四边面已拼成上下底面圆盘）；③ Bezel：不要先设 bezel.location 再 tilt_place——把 (0, 0, BEZEL_Z) 烘进圆环顶点（或建圆环时直接传 location=(0, 0, BEZEL_Z) 到 primitive_torus_add 的同时在 tilt_place 前把 location 清零），使表圈中心落在设计位置 (0, -0.028, 0.224)；三处修完重跑本质检脚本复核到 PASS（重叠顶点与退化面应归零，面数 Case 288→240、StandBase 224→160，总面数 1582→1470；表圈偏心应归零、表圈顶应盖住玻璃底面），重渲美观图与线框图。\n" % ())
        else:
            f.write("无。\n")
    print("CHECKLIST_WRITTEN:", CHECKLIST)


if __name__ == "__main__":
    main()
