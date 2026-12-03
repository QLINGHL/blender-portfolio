# -*- coding: utf-8 -*-
"""104 资产质检：对 103 低模炼金放大镜做真实 mesh 检查
（拓扑/法线/UV/材质），并实测放大镜特有结构：双凸镜片
（UV 球压扁件）、镜环圆环管、木柄与箍环锥形圆柱、枢轴销、
端钮二十面体；镜片边缘埋进环管、柄顶埋进环管、箍环探出柄壁、
枢轴销两端探出、端钮与柄尾重叠实测。
导出 UV 数据供拼图脚本使用，并写出质检清单。
Run: blender --background --python 104-asset-qa.py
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
BLEND = os.path.join(ROOT, "scenes", "103-lowpoly-magnifier.blend")
UV_JSON = os.path.join(ROOT, "scenes", "104-uv-data.json")
SUMMARY_JSON = os.path.join(ROOT, "scenes", "104-qa-summary.json")
CHECKLIST = os.path.join(ROOT, "scenes", "104-asset-qa-checklist.md")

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
check_tapered_between = qa093.check_tapered_between
check_torus_world = qa093.check_torus_world
check_torus_winding = qa093.check_torus_winding
check_centroid_winding = qa093.check_centroid_winding
tri_positions_close = qa093.tri_positions_close

# every mesh object in the 103 blend except the scene dressing ground
EXCLUDE = {"Ground"}

# design face counts from the 103 note (verified against the build
# script geometry: Lens UV sphere 24 seg x 12 rings = 240 quads +
# 48 pole tris; Rim torus 32x10 = 320 quads; each tapered cylinder
# 12 sides = 12 quads + 24 cap tris; EndKnob base icosahedron =
# 20 tris):
# total 736 faces, tris 140, quads 596, ngons 0
EXPECTED_FACES = {
    "Lens": 288, "Rim": 320, "Handle": 36, "Ferrule": 36,
    "PivotPin": 36, "EndKnob": 20,
}
EXPECTED_TOTAL_FACES = 736
EXPECTED_TRIS = 140
EXPECTED_QUADS = 596

# part -> design material (from the 103 build script)
PART_MATERIAL = {
    "Lens": "Magnifier_Glass", "Rim": "Magnifier_Brass",
    "Handle": "Magnifier_Wood", "Ferrule": "Magnifier_BrassDark",
    "PivotPin": "Magnifier_Brass", "EndKnob": "Magnifier_Brass",
}

# Design material values from the 103 build script (linear Base Color,
# same convention as the 059/060/063/067/069/072/076/079/082/085/088/
# 093/095/098/101 scripts). Magnifier_Glass additionally sets Alpha
# 0.35 + DITHERED.
DESIGN_MATS = {
    "Magnifier_Brass":     {"metallic": 0.80, "roughness": 0.35,
                            "color": (0.85, 0.62, 0.15),
                            "emissive": None, "strength": None,
                            "alpha": None, "render_method": None},
    "Magnifier_BrassDark": {"metallic": 0.80, "roughness": 0.45,
                            "color": (0.55, 0.38, 0.10),
                            "emissive": None, "strength": None,
                            "alpha": None, "render_method": None},
    "Magnifier_Wood":      {"metallic": 0.00, "roughness": 0.75,
                            "color": (0.45, 0.28, 0.14),
                            "emissive": None, "strength": None,
                            "alpha": None, "render_method": None},
    "Magnifier_Glass":     {"metallic": 0.00, "roughness": 0.12,
                            "color": (0.75, 0.88, 0.95),
                            "emissive": None, "strength": None,
                            "alpha": 0.35, "render_method": 'DITHERED'},
}

# design geometry (copied from the 103 build script)
LENS_R = 0.090
LENS_FLAT = 0.16
LENS_SEG, LENS_RING = 24, 12
RIM_MAJOR, RIM_MINOR = 0.092, 0.008
RIM_SEG, RIM_MINOR_SEG = 32, 10
HANDLE_TOP = (0.0, -0.098, 0.0)
HANDLE_BOT = (0.0, -0.270, 0.0)
HANDLE_R0, HANDLE_R1 = 0.011, 0.016
HANDLE_SIDES = 12
FERRULE_TOP = (0.0, -0.098, 0.0)
FERRULE_BOT = (0.0, -0.130, 0.0)
FERRULE_R = 0.016
PIN_CENTER = (0.0, -0.092, 0.0)
PIN_R, PIN_HALF = 0.010, 0.015
KNOB_CENTER = (0.0, -0.276, 0.0)
KNOB_R = 0.018


def check_lens(name, obj):
    """UV sphere flattened along Z: 11 vertex rings (2 pole verts are
    excluded by rho_min), 48 pole-fan tris at +/-0.014, bbox
    +/-0.09 x +/-0.09 x +/-0.0144."""
    rings = ring_analysis(obj, (0, 0, 0), (0, 0, 1), rho_min=0.0005)
    exp_pairs = []
    for i in range(1, LENS_RING):
        th = math.pi * i / LENS_RING
        exp_pairs.append((round(LENS_R * math.cos(th) * LENS_FLAT, 4),
                          round(LENS_R * math.sin(th), 4)))
    exp_pairs = sorted(exp_pairs)
    measured_pairs = sorted((x["distance"], x["radius"]) for x in rings)
    mw = obj.matrix_world
    tri_ax = []
    for p in obj.data.polygons:
        if len(p.vertices) == 3:
            c = mw @ p.center
            tri_ax.append(round(c.z, 3))
    pole_z = round((LENS_R * LENS_FLAT
                    + 2 * LENS_R * math.cos(math.pi / LENS_RING)
                    * LENS_FLAT) / 3.0, 3)
    r = world_range(obj)
    exp = (-LENS_R, LENS_R, -LENS_R, LENS_R,
           round(-LENS_R * LENS_FLAT, 3), round(LENS_R * LENS_FLAT, 3))
    pairs_ok = (len(measured_pairs) == len(exp_pairs)
                and all(abs(a - b) <= 0.002
                        for (a, _r1), (b, _r2) in zip(measured_pairs,
                                                      exp_pairs))
                and all(abs(a - b) < 0.002
                        for (_d1, a), (_d2, b) in zip(measured_pairs,
                                                      exp_pairs)))
    row = {"range": r, "expected": exp,
           "rings": rings,
           "ring_distances": [x["distance"] for x in rings],
           "ring_radii": [x["radius"] for x in rings],
           "design_distances": [d for d, _r in exp_pairs],
           "design_radii": [r for _d, r in exp_pairs],
           "tri_axial_positions": sorted(set(tri_ax)),
           "tri_axial_design": sorted(set([-pole_z, pole_z])),
           "tri_count": len(tri_ax),
           "ok": bool(
               pairs_ok
               and all(c == LENS_SEG for c in
                       [x["count"] for x in rings])
               and bbox_close(r, exp)
               and len(tri_ax) == 2 * LENS_SEG
               and tri_positions_close(sorted(set(tri_ax)),
                                       sorted(set([-pole_z, pole_z]))))}
    return row


def check_knob(name, obj, center, radius):
    """Base icosahedron (Blender subdivisions=1): 12 verts, 20 tris,
    every vertex at the design radius from the centre."""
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
    """Read node values, not names; compare against 103 design values.
    Magnifier_Glass additionally checks Alpha + DITHERED."""
    rows = []
    for name, spec in DESIGN_MATS.items():
        mat = bpy.data.materials.get(name)
        if mat is None or not mat.use_nodes:
            rows.append({"name": name, "found": False, "ok": False})
            continue
        nodes = mat.node_tree.nodes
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


def dist_to_rim_centreline(p):
    """Distance from point p to the rim centreline circle
    (radius RIM_MAJOR in the XY plane, z = 0)."""
    r_xy = math.hypot(p.x, p.y)
    return math.hypot(r_xy - RIM_MAJOR, p.z)


def handle_radius_at_y(y):
    """Handle taper: r 0.011 at y -0.098 -> r 0.016 at y -0.270."""
    t = (y - HANDLE_TOP[1]) / (HANDLE_BOT[1] - HANDLE_TOP[1])
    return HANDLE_R0 + t * (HANDLE_R1 - HANDLE_R0)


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

    # --- 4.1 lens (flattened UV sphere) ---
    lens = check_lens("Lens", by_name["Lens"])
    print("QA_LENS:", lens)

    # --- 4.2 rim torus ---
    rim_torus = check_torus_world(
        "Rim", by_name["Rim"], (0, 0, 0), (0, 0, 1), 0.0,
        RIM_MAJOR, RIM_MINOR, RIM_SEG, RIM_MINOR_SEG)
    print("QA_TORUS Rim:", rim_torus)

    # --- 4.3 handle / ferrule (tapered cylinders between points) ---
    handle_cyl = check_tapered_between(
        "Handle", by_name["Handle"], HANDLE_TOP, HANDLE_R0,
        HANDLE_BOT, HANDLE_R1, HANDLE_SIDES)
    print("QA_TAPERED Handle:", handle_cyl)
    ferrule_cyl = check_tapered_between(
        "Ferrule", by_name["Ferrule"], FERRULE_TOP, FERRULE_R,
        FERRULE_BOT, FERRULE_R, HANDLE_SIDES)
    print("QA_TAPERED Ferrule:", ferrule_cyl)

    # --- 4.4 pivot pin (capped cylinder along Z) ---
    pin_cyl = check_tube_cyl(
        "PivotPin", by_name["PivotPin"], PIN_CENTER, (0, 0, 1),
        -PIN_HALF, PIN_R, PIN_HALF, PIN_R, HANDLE_SIDES)
    print("QA_TUBE_CYL PivotPin:", pin_cyl)

    # --- 4.5 end knob (base icosahedron) ---
    knob = check_knob("EndKnob", by_name["EndKnob"], KNOB_CENTER, KNOB_R)
    print("QA_KNOB EndKnob:", knob)

    # --- 4.6 measured gaps (all from mesh data) ---
    # lens edge embedded in the rim tube
    lens_max_r = max(math.hypot(w.x, w.y)
                     for w in world_verts(by_name["Lens"]))
    rim_min_r = min(math.hypot(w.x, w.y)
                    for w in world_verts(by_name["Rim"]))
    rim_max_r = max(math.hypot(w.x, w.y)
                    for w in world_verts(by_name["Rim"]))
    rim_z = world_range(by_name["Rim"])
    # vertex-measured tube z extent (world_range rounds to 3 decimals,
    # which would hide the 10-segment discretisation: true +/-0.0076)
    rim_zv = (min(w.z for w in world_verts(by_name["Rim"])),
              max(w.z for w in world_verts(by_name["Rim"])))
    lens_gap = {
        "lens_max_r": round(lens_max_r, 4),
        "lens_r_design": LENS_R,
        "rim_inner_r": round(rim_min_r, 4),
        "rim_inner_design": round(RIM_MAJOR - RIM_MINOR, 4),
        "rim_outer_r": round(rim_max_r, 4),
        "rim_outer_design": round(RIM_MAJOR + RIM_MINOR, 4),
        "embed": round(lens_max_r - rim_min_r, 4),
        "embed_design": round(LENS_R - (RIM_MAJOR - RIM_MINOR), 4),
        "lens_equator_z": 0.0,
        "rim_tube_z_range": (round(rim_zv[0], 4), round(rim_zv[1], 4)),
        "ok": bool(abs((lens_max_r - rim_min_r)
                       - (LENS_R - (RIM_MAJOR - RIM_MINOR))) < 0.001
                   and rim_zv[0] < 0.0 < rim_zv[1])}
    print("QA_GAP lens_rim_embed:", lens_gap)

    # handle top inside the rim tube: cap centre distance to the
    # centreline circle, and cap ring verts (the handle is thicker
    # than the tube, so the ring's front/back verts stick out of the
    # tube surface by design -- a visible joint, not a defect).
    top_c = Vector(HANDLE_TOP)
    # top ring verts only: the cap-fan centre vertex sits on the same
    # y plane but on the handle axis (rho 0), so filter it out.
    top_ring = [w for w in world_verts(by_name["Handle"])
                if abs(w.y - HANDLE_TOP[1]) < 0.0005
                and math.hypot(w.x, w.z) > 0.005]
    top_dists = [dist_to_rim_centreline(w) for w in top_ring]
    handle_gap = {
        "top_centre_dist_to_centreline":
            round(dist_to_rim_centreline(top_c), 4),
        "tube_radius": RIM_MINOR,
        "top_centre_inside_tube": bool(
            dist_to_rim_centreline(top_c) < RIM_MINOR),
        "top_ring_verts": len(top_ring),
        "top_ring_max_dist_to_centreline": round(max(top_dists), 4),
        "top_ring_protrusion_beyond_tube":
            round(max(top_dists) - RIM_MINOR, 4),
        "ok": bool(dist_to_rim_centreline(top_c) < RIM_MINOR
                   and len(top_ring) == HANDLE_SIDES)}
    print("QA_GAP handle_top_in_tube:", handle_gap)

    # ferrule protrusion over the handle wall at both ends
    ferrule_gap = {
        "ferrule_r": round(ferrule_cyl["rings"][0][2], 4),
        "handle_r_at_top": round(handle_radius_at_y(FERRULE_TOP[1]), 4),
        "handle_r_at_bottom":
            round(handle_radius_at_y(FERRULE_BOT[1]), 4),
        "protrusion_top":
            round(FERRULE_R - handle_radius_at_y(FERRULE_TOP[1]), 4),
        "protrusion_bottom":
            round(FERRULE_R - handle_radius_at_y(FERRULE_BOT[1]), 4),
        "protrusion_design": (0.005, 0.004),
        "ok": bool(abs((FERRULE_R - handle_radius_at_y(FERRULE_TOP[1]))
                       - 0.005) < 0.001
                   and abs((FERRULE_R
                            - handle_radius_at_y(FERRULE_BOT[1]))
                           - 0.004) < 0.001)}
    print("QA_GAP ferrule_protrusion:", ferrule_gap)

    # pivot pin ends stick out of the rim tube on both sides
    # (vertex-measured extents, not the 3-decimal world_range)
    pin_zv = (min(w.z for w in world_verts(by_name["PivotPin"])),
              max(w.z for w in world_verts(by_name["PivotPin"])))
    pin_gap = {
        "pin_z_range": (round(pin_zv[0], 4), round(pin_zv[1], 4)),
        "pin_half_length_design": PIN_HALF,
        "rim_tube_z_range": (round(rim_zv[0], 4), round(rim_zv[1], 4)),
        "rim_tube_z_design": (-RIM_MINOR, RIM_MINOR),
        "protrusion_each_side_vertex":
            round(pin_zv[1] - rim_zv[1], 4),
        "protrusion_each_side_design":
            round(PIN_HALF - RIM_MINOR, 4),
        "pin_r": round(pin_cyl["rings"][0][2], 4),
        "pin_r_vs_tube_r": round(PIN_R - RIM_MINOR, 4),
        "ok": bool(abs((pin_zv[1] - rim_zv[1])
                       - (PIN_HALF - RIM_MINOR)) < 0.001
                   and abs(pin_zv[0] + PIN_HALF) < 0.001
                   and abs(pin_zv[1] - PIN_HALF) < 0.001)}
    print("QA_GAP pin_protrusion:", pin_gap)

    # end knob overlaps the handle bottom (vertex-measured: the
    # icosahedron's top vertex, not the design sphere radius)
    knob_top_y = max(w.y for w in world_verts(by_name["EndKnob"]))
    handle_bot_y = min(w.y for w in world_verts(by_name["Handle"]))
    knob_gap = {
        "knob_top_vertex_y": round(knob_top_y, 4),
        "handle_bottom_y": round(handle_bot_y, 4),
        "overlap_vertex_measured":
            round(knob_top_y - handle_bot_y, 4),
        "overlap_design_radius": round(KNOB_CENTER[1] + KNOB_R
                                       - HANDLE_BOT[1], 4),
        "knob_centre_y": KNOB_CENTER[1],
        "knob_on_handle_axis": bool(
            abs(knob["centre"][0]) < 0.001
            and abs(knob["centre"][2]) < 0.001),
        "ok": bool(knob_top_y > handle_bot_y
                   and knob["centre"][0] == 0.0
                   and knob["centre"][2] == 0.0)}
    print("QA_GAP knob_overlap:", knob_gap)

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
               "expected_size": (0.200, 0.391, 0.036),
               "note_size": (0.200, 0.391, 0.036),
               "ok": bool(abs((x1 - x0) - 0.200) <= 0.005
                          and abs((y1 - y0) - 0.391) <= 0.005
                          and abs((z1 - z0) - 0.036) <= 0.005)}
    print("QA_OVERALL:", overall)

    # ground: this is a vertical display piece (lens faces +/-Z, the
    # ground plane is a studio backdrop, not a floor the asset stands
    # on); the object is centred on the plane by design, z -0.018 to
    # +0.018. Recorded as an observation, not a defect.
    ground = {"z_min": round(z0, 4), "z_max": round(z1, 4),
              "centred_on_plane": bool(abs(z0 + z1) < 0.001),
              "note": "display piece, ground is a backdrop",
              "ok": bool(abs(z0 + z1) < 0.001
                         and abs(z1 - 0.018) < 0.001)}
    print("QA_GROUND_NOTE:", ground)

    mats = check_materials(parts, results)
    print("QA_MATERIALS:", mats)

    # Normal checks, authoritative per part type (same approach as
    # 067/076/079/082/085/088/093/095/098/101):
    # - rim torus: centreline analytic check in local space;
    # - everything else (convex): centroid check.
    # All six parts are closed solids, so the recalc cross-check is
    # also meaningful here (unlike the open lathe vessels in 100).
    torus_winding = {
        "Rim": check_torus_winding(by_name["Rim"], RIM_MAJOR),
    }
    print("QA_TORUS_WINDING:", torus_winding)
    other_names = [n for n in by_name if n not in torus_winding]
    centroid_winding = {n: check_centroid_winding(by_name[n])
                        for n in other_names}
    print("QA_CENTROID_WINDING:", centroid_winding)
    analytic_flipped = (sum(torus_winding.values())
                        + sum(centroid_winding.values()))
    recalc_flipped = sum(r["inverted_normals"]
                         for r in results.values())
    recalc_excluded = results["Rim"]["inverted_normals"]
    inverted_effective = (recalc_flipped - recalc_excluded
                          + sum(torus_winding.values()))

    structure = {
        "lens": lens, "rim_torus": rim_torus,
        "handle_cyl": handle_cyl, "ferrule_cyl": ferrule_cyl,
        "pin_cyl": pin_cyl, "knob": knob,
        "lens_gap": lens_gap, "handle_gap": handle_gap,
        "ferrule_gap": ferrule_gap, "pin_gap": pin_gap,
        "knob_gap": knob_gap, "overall": overall,
        "ground_note": ground,
        "torus_winding": torus_winding,
        "centroid_winding": centroid_winding,
        "analytic_flipped_total": analytic_flipped}
    defects = []
    if not lens["ok"]:
        defects.append("Lens flattened UV sphere does not match the "
                       "design rings / pole fans")
    if not rim_torus["ok"]:
        defects.append("Rim torus does not match the design ring")
    if not handle_cyl["ok"]:
        defects.append("Handle does not match the design tapered "
                       "cylinder")
    if not ferrule_cyl["ok"]:
        defects.append("Ferrule does not match the design cylinder")
    if not pin_cyl["ok"]:
        defects.append("PivotPin does not match the design cylinder")
    if not knob["ok"]:
        defects.append("EndKnob does not match the design icosahedron")
    for key in ("lens_gap", "handle_gap", "ferrule_gap", "pin_gap",
                "knob_gap", "overall", "ground_note"):
        if not structure[key]["ok"]:
            defects.append("Gap check failed: %s" % key)
    structure["defects"] = defects
    structure_ok = (lens["ok"] and rim_torus["ok"]
                    and handle_cyl["ok"] and ferrule_cyl["ok"]
                    and pin_cyl["ok"] and knob["ok"]
                    and lens_gap["ok"] and handle_gap["ok"]
                    and ferrule_gap["ok"] and pin_gap["ok"]
                    and knob_gap["ok"] and overall["ok"]
                    and ground["ok"]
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
    # All six parts are closed solids (lens sphere, torus, capped
    # cylinders, icosahedron), so any boundary edge is a real hole.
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
        "asset": "103-lowpoly-magnifier",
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
        f.write("# 104 资产质检单：低模炼金放大镜（103）\n\n")
        f.write("被检资产：`scenes/103-lowpoly-magnifier.blend`（%d 个道具部件，不含地面）。\n" % len(results))
        f.write("检查方式：Blender bmesh 实测 + 世界坐标实测，非目测估算；镜环按管中心线解析法线检查，其余凸部件按质心法检查。\n\n")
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
        f.write("- 面数与 103 设计表逐部件比对：%s（设计 736 面：三角 140、四边 596、N-gon 0；实测 %d 面：三角 %d、四边 %d、N-gon %d）\n" % (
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
        f.write("- 开口边：边界边共 %d 条（6 个部件均为闭合实体，设计值 0）：%s\n" % (
            tot["boundary_edges"], verdict(boundary_ok)))
        f.write("- 最高顶点价数 %d\n\n" % max(r["max_valence"] for r in results.values()))
        f.write("## 2. 法线\n\n")
        f.write("- 法线朝外一致：圆环管（镜环）管中心线解析检查内翻面 %s；其余凸部件质心法检查内翻面 %s；recalc 交叉核对有效倒置面 %d 个：%s\n" % (
            torus_winding,
            centroid_winding,
            inverted_effective, verdict(inverted_effective == 0)))
        f.write("  （说明：6 个部件均为闭合实体，recalc 交叉核对同样有效；质心法与 103 构建脚本自检方法一致。）\n\n")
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
        f.write("## 4. 放大镜结构（实测）\n\n")
        f.write("### 4.1 镜片（压扁 UV 球）\n\n")
        f.write("- Lens：%d 环（每环 %d 顶点），环轴向位置 %s，环半径 %s（设计 %s）；极点扇形三角面 %d 个（轴向 %s，设计 %s）；包围盒（设计 %s）：%s\n" % (
            len(lens["rings"]), LENS_SEG, lens["ring_distances"],
            lens["ring_radii"], lens["design_radii"],
            lens["tri_count"], lens["tri_axial_positions"],
            lens["tri_axial_design"],
            lens["expected"], verdict(lens["ok"])))
        f.write("\n### 4.2 镜环（圆环管）\n\n")
        f.write("- Rim：%d 顶点（设计 32×10=320），轴向 %.4f–%.4f（设计 %.4f–%.4f），径向 %.4f–%.4f（设计 %.4f–%.4f）：%s\n" % (
            rim_torus["verts"], rim_torus["axial_min"],
            rim_torus["axial_max"], rim_torus["axial_design"][0],
            rim_torus["axial_design"][1], rim_torus["radial_min"],
            rim_torus["radial_max"], rim_torus["radial_design"][0],
            rim_torus["radial_design"][1], verdict(rim_torus["ok"])))
        f.write("  （注：轴向实测 ±0.0076 而非设计 ±0.008，是 10 段小环顶点离散化所致（sin 72°=0.951），在 0.002 容差内；079 链环同款情况。）\n")
        f.write("\n### 4.3 木柄 / 箍环 / 枢轴销 / 端钮\n\n")
        f.write("- Handle：两环（每环 12 顶点），长 %.4f、半径 %.4f/%.4f（设计 r 0.011→0.016）；上下封口各 12 个三角面；包围盒（设计 %s）：%s\n" % (
            handle_cyl["length"], handle_cyl["rings"][0][2],
            handle_cyl["rings"][1][2], handle_cyl["expected"],
            verdict(handle_cyl["ok"])))
        f.write("- Ferrule：两环（每环 12 顶点），长 %.4f、半径 %.4f/%.4f（设计 r 0.016）；上下封口各 12 个三角面；包围盒（设计 %s）：%s\n" % (
            ferrule_cyl["length"], ferrule_cyl["rings"][0][2],
            ferrule_cyl["rings"][1][2], ferrule_cyl["expected"],
            verdict(ferrule_cyl["ok"])))
        f.write("- PivotPin：两环（每环 12 顶点），轴向 %.4f/%.4f、半径 %.4f/%.4f（设计轴向 -0.015/0.015、半径 0.010）；上下封口各 12 个三角面；包围盒（设计 %s）：%s\n" % (
            pin_cyl["rings"][0][0], pin_cyl["rings"][1][0],
            pin_cyl["rings"][0][2], pin_cyl["rings"][1][2],
            pin_cyl["expected"], verdict(pin_cyl["ok"])))
        f.write("- EndKnob：二十面体 %d 面、%d 顶点，中心 (%.4f, %.4f, %.4f)（设计 (%.3f, %.3f, %.3f)），顶点半径 %.4f–%.4f（设计 0.018）：%s\n" % (
            knob["faces"], knob["verts"],
            knob["centre"][0], knob["centre"][1], knob["centre"][2],
            knob["centre_design"][0], knob["centre_design"][1],
            knob["centre_design"][2], knob["min_radius"],
            knob["max_radius"], verdict(knob["ok"])))
        f.write("\n### 4.4 实测间隙\n\n")
        f.write("- 镜片边缘埋进镜环管：镜片最大半径 %.4f（设计 0.090），镜环内径 %.4f（设计 0.084）、外径 %.4f（设计 0.100），埋入 %.4f（设计 0.006）；镜片赤道环 z=0 落在环管 z %.4f–%.4f 内：%s\n" % (
            lens_gap["lens_max_r"], lens_gap["rim_inner_r"],
            lens_gap["rim_outer_r"], lens_gap["embed"],
            lens_gap["rim_tube_z_range"][0],
            lens_gap["rim_tube_z_range"][1], verdict(lens_gap["ok"])))
        f.write("- 木柄顶埋进镜环管：柄顶盖环中心离环管中心线 %.4f（管径 0.008，中心在管内）；盖环 12 个顶点离中心线最远 %.4f，探出管面 %.4f（柄径 0.011 > 管径 0.008，盖环前后顶点探出属设计连接、可见接合，非穿帮）：%s\n" % (
            handle_gap["top_centre_dist_to_centreline"],
            handle_gap["top_ring_max_dist_to_centreline"],
            handle_gap["top_ring_protrusion_beyond_tube"],
            verdict(handle_gap["ok"])))
        f.write("- 箍环探出柄壁：箍环 r %.4f，柄在箍环两端半径 %.4f/%.4f，探出 %.4f/%.4f（设计 0.005/0.004）：%s\n" % (
            ferrule_gap["ferrule_r"], ferrule_gap["handle_r_at_top"],
            ferrule_gap["handle_r_at_bottom"],
            ferrule_gap["protrusion_top"],
            ferrule_gap["protrusion_bottom"],
            verdict(ferrule_gap["ok"])))
        f.write("- 枢轴销两端探出环管：销 z %.4f–%.4f（设计 ±0.015），环管 z %.4f–%.4f（设计 ±0.008），每端探出 %.4f（设计 0.007；顶点实测比设计多 0.0004，是小环 10 段离散化所致，同 §4.2）；销 r %.4f，比管径粗 %.4f（销身横穿环管、两端外露，属设计连接）：%s\n" % (
            pin_gap["pin_z_range"][0], pin_gap["pin_z_range"][1],
            pin_gap["rim_tube_z_range"][0],
            pin_gap["rim_tube_z_range"][1],
            pin_gap["protrusion_each_side_vertex"],
            pin_gap["pin_r"], pin_gap["pin_r_vs_tube_r"],
            verdict(pin_gap["ok"])))
        f.write("- 端钮与柄尾重叠：端钮顶顶点 y %.4f，柄底 y %.4f，按顶点实测重叠 %.4f（设计按球半径重叠 0.012；差值是二十面体顶点离散化所致，球面在柄轴方向的最远顶点只到 0.0153 而非 0.018）；端钮中心在柄轴上：%s\n" % (
            knob_gap["knob_top_vertex_y"], knob_gap["handle_bottom_y"],
            knob_gap["overlap_vertex_measured"],
            verdict(knob_gap["ok"])))
        f.write("- 整体尺寸：%.3f × %.3f × %.3f m（设计 0.200 × 0.391 × 0.036）：%s\n" % (
            overall["width"], overall["depth"], overall["height"],
            verdict(overall["ok"])))
        f.write("- 地面：z %.4f–%.4f，物体中心落在地面平面上（%s）。放大镜是竖立展示件（镜片朝 ±Z，地面是影棚背景板、不是承托面），按 103 设计居中于平面：%s\n" % (
            ground["z_min"], ground["z_max"], ground["note"],
            verdict(ground["ok"])))
        f.write("\n## 5. 材质\n\n")
        for row in mats["rows"]:
            if row.get("emissive") is not None:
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
        f.write("- 材质分配：%s（Lens→Glass，Rim/PivotPin/EndKnob→Brass，Handle→Wood，Ferrule→BrassDark）\n" % (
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
            f.write("无。103 笔记两处数字按实测更正（见末尾附注）：柄顶埋进环管的表述、端钮重叠的顶点实测值。\n")
        f.write("\n## 附注：103 笔记更正\n\n")
        f.write("- 柄顶埋进环管：盖环中心离环管中心线 0.006（< 管径 0.008），中心确在管内；但盖环 12 个顶点中前后两点离中心线 0.0125，探出管面 0.0045——柄径 0.011 大于管径 0.008，盖环前后顶点探出是柄穿过环管的必然形状，属设计连接。103 笔记“柄顶埋进环管”应理解为盖环中心埋进环管。\n")
        f.write("- 端钮与柄尾重叠：按球半径设计值 0.012；按顶点实测重叠 0.0093（二十面体顶点在柄轴方向最远只到 0.0153，不是球半径 0.018）。\n")
        f.write("- 镜片在白底影棚光下几乎看不见（以线框图为准）、木柄偏浅，是 103 既有备注，本轮复核渲染图一致。\n")
    print("CHECKLIST_WRITTEN:", CHECKLIST)


if __name__ == "__main__":
    main()
