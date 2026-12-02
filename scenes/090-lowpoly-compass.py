# -*- coding: utf-8 -*-
"""090 低模游戏道具：炼金罗盘（Alchemy Compass）
Low-poly game alchemy compass: a brass case (lathe) with an ivory
dial, 24 rune tick marks, 4 gold cardinal diamonds, a two-colour
needle (red north / dark south) pointing 25 deg off north, brass
pivot pin, glass cover held by a brass bezel ring, hinge + clasp
on the case rim. The compass is tilted 40 deg from horizontal
(face toward the camera) and held by two side pivot pins on a
brass desk stand (lathe base + stem + crossbar + yoke arms).
Game-asset standard, flat shading.
Overall ~0.51 m wide x ~0.32 m deep x ~0.39 m tall.
Eevee beauty + wireframe renders, .blend + note.
Run: blender --background --python 090-lowpoly-compass.py
"""
import os
import sys
import math
import bpy
from mathutils import Vector, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from common import (clear_scene, solid_material, make_world_gradient,
                    add_ground, studio_lights, flat_shade,
                    poly_count, total_poly_count, setup_render, render,
                    fit_camera_to_objects, export_wireframe_segments)


def mesh_from_data(name, verts, faces, material=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    if material is not None:
        mesh.materials.append(material)
    flat_shade(obj)
    return obj


def tapered_cyl_z(name, z0, z1, r0, r1, sides, mat):
    """Vertical tapered cylinder (with end caps) along Z."""
    verts = []
    for z, r in ((z0, r0), (z1, r1)):
        for i in range(sides):
            ang = 2.0 * math.pi * i / sides
            verts.append((r * math.cos(ang), r * math.sin(ang), z))
    faces = []
    for i in range(sides):
        j = (i + 1) % sides
        faces.append((i, j, sides + j, sides + i))
    c0 = len(verts)
    verts.append((0, 0, z0))
    c1 = len(verts)
    verts.append((0, 0, z1))
    for i in range(sides):
        j = (i + 1) % sides
        faces.append((c0, j, i))
        faces.append((c1, sides + i, sides + j))
    return mesh_from_data(name, verts, faces, mat)


def lathe_z(name, profile, sides, mat, z_base=0.0, cap_bottom=True,
            cap_top=False):
    """Surface of revolution around Z from a bottom-to-top profile of
    (radius, z) points (z relative to z_base). Optional fan caps.
    Winding is correct for any profile direction (verified 075:
    normal = (dz, -dr) per segment)."""
    verts = []
    for r, z in profile:
        for i in range(sides):
            ang = 2.0 * math.pi * i / sides
            verts.append((r * math.cos(ang), r * math.sin(ang),
                          z_base + z))
    faces = []
    n = len(profile)
    for k in range(n - 1):
        for i in range(sides):
            j = (i + 1) % sides
            faces.append((k * sides + i, k * sides + j,
                          (k + 1) * sides + j, (k + 1) * sides + i))
    if cap_bottom:
        c = len(verts)
        verts.append((0.0, 0.0, z_base + profile[0][1]))
        for i in range(sides):
            j = (i + 1) % sides
            faces.append((c, j, i))
    if cap_top:
        c = len(verts)
        verts.append((0.0, 0.0, z_base + profile[-1][1]))
        for i in range(sides):
            j = (i + 1) % sides
            faces.append((c, (n - 1) * sides + i,
                          (n - 1) * sides + j))
    return mesh_from_data(name, verts, faces, mat)


def cyl_between(name, p0, p1, r0, r1, sides, mat):
    """Tapered cylinder from point p0 to p1 (r0 at p0, r1 at p1),
    with end caps. Built along local Z, then oriented by track quat."""
    p0 = Vector(p0)
    p1 = Vector(p1)
    d = p1 - p0
    length = d.length
    obj = tapered_cyl_z(name, -length / 2.0, length / 2.0, r0, r1,
                        sides, mat)
    obj.location = (p0 + p1) / 2.0
    obj.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
    return obj


def torus_z(name, major_r, minor_r, major_seg, minor_seg, mat):
    """Torus in the XY plane (axis Z), centred at the origin."""
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major_r, minor_radius=minor_r,
        major_segments=major_seg, minor_segments=minor_seg,
        location=(0, 0, 0))
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(mat)
    flat_shade(obj)
    return obj


def box_at(name, center, size, rot_z, mat):
    """Axis-aligned box (size = full x/y/z) centred at `center`,
    rotated rot_z about Z. Outward winding (verified 090)."""
    cx, cy, cz = center
    sx, sy, sz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    ca, sa = math.cos(rot_z), math.sin(rot_z)
    corners = [(-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz),
               (-sx, sy, -sz), (-sx, -sy, sz), (sx, -sy, sz),
               (sx, sy, sz), (-sx, sy, sz)]
    verts = []
    for x, y, z in corners:
        verts.append((cx + x * ca - y * sa, cy + x * sa + y * ca,
                      cz + z))
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
             (2, 3, 7, 6), (3, 0, 4, 7), (1, 2, 6, 5)]
    return mesh_from_data(name, verts, faces, mat)


def prism_xy(name, points, z0, z1, mat):
    """Flat prism from a CCW 2D polygon `points`, z0..z1.
    Top/bottom fans + side quads, outward winding."""
    n = len(points)
    verts = [(x, y, z0) for x, y in points]
    verts += [(x, y, z1) for x, y in points]
    faces = []
    for i in range(1, n - 1):
        faces.append((0, i + 1, i))          # bottom fan (-Z)
        faces.append((n, n + i, n + i + 1))  # top fan (+Z)
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    return mesh_from_data(name, verts, faces, mat)


def make_glass(name, color, alpha=0.30):
    """Stylized glass: Principled BSDF with alpha + dithered
    transparency (059/066)."""
    mat = solid_material(name, color, metallic=0.0, roughness=0.15)
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Alpha"].default_value = alpha
    mat.surface_render_method = 'DITHERED'
    return mat


def smart_uv_unwrap(obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.02)
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='DESELECT')


def check_winding(obj):
    """Centroid check: count faces whose normal points inward.
    Valid for convex parts only."""
    import bmesh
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


def check_lathe_winding(obj, profile, sides):
    """Winding check for a lathe mesh, in local space (062)."""
    import bmesh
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
    import bmesh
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


# --- dimensions (metres) ---
# Compass local frame: face up (+Z normal), local +Y = north.
# Whole compass tilted 40 deg from horizontal (face toward -Y
# camera) and centred at PIVOT.
TILT_DEG = 50.0  # rotation about X: local +Z -> (0, -sin50, cos50)
PIVOT = Vector((0.0, 0.0, 0.20))
TILT_R = Euler((math.radians(TILT_DEG), 0.0, 0.0)).to_matrix()

# Case: lathe disc, r 0.22, 0.030 thick.
# 096 fix: the profile used to start at (0.0, 0.0), which made the
# bottom cap fan 48 degenerate triangles (all three verts at the axis
# point) plus 48 duplicate verts at the pivot; the k=0 side quads
# already close the bottom as a flat disc, so with the r=0 point
# dropped the cap fan is a proper disc from r 0.20.
CASE_PROFILE = [(0.20, 0.0), (0.22, 0.008),
                (0.22, 0.026), (0.19, 0.030)]
CASE_SIDES = 48
# Dial: ivory disc on the case top.
DIAL_R = 0.185
DIAL_Z0, DIAL_Z1 = 0.030, 0.033
DIAL_SIDES = 32
# Rune ticks: 24 small boxes on the dial at r 0.165.
TICK_N = 24
TICK_R = 0.165
TICK_SIZE = (0.012, 0.005, 0.004)  # radial, tangential, height
TICK_Z = 0.035
# Cardinal diamonds: 4 gold squares rotated 45 deg at r 0.125.
CARD_R = 0.125
CARD_SIZE = (0.022, 0.022, 0.004)
CARD_Z = 0.035
# Needle: two flat triangle halves, 25 deg off north toward east.
NEEDLE_LEN = 0.15
NEEDLE_HALF_W = 0.016
NEEDLE_Z0, NEEDLE_Z1 = 0.038, 0.042
NEEDLE_ANGLE_DEG = 25.0  # rotate local points by -25 deg about Z
# Pivot pin + cap cone.
PIN_R = 0.010
PIN_Z0, PIN_Z1 = 0.033, 0.043
CAP_R0, CAP_R1 = 0.007, 0.001
CAP_Z0, CAP_Z1 = 0.043, 0.0455
# Glass cover + bezel ring.
GLASS_R = 0.195
GLASS_Z0, GLASS_Z1 = 0.046, 0.049
GLASS_SIDES = 32
BEZEL_MAJOR = 0.20
BEZEL_MINOR = 0.011
BEZEL_Z = 0.037
BEZEL_SEG = (32, 8)
# Hinge (south rim) + clasp (north rim).
HINGE_CENTER = (0.0, -0.222, 0.012)
HINGE_SIZE = (0.07, 0.016, 0.024)
CLASP_CENTER = (0.0, 0.222, 0.012)
CLASP_SIZE = (0.05, 0.014, 0.024)
# Desk stand (world coords): lathe base + stem + crossbar + arms.
# 096 fix: the base profile used to start and end at r=0, which made
# both cap fans 64 degenerate triangles + 64 duplicate verts on the
# axis; the k=0 and k=3 side quads already close both ends as flat
# discs, so with the r=0 points dropped both cap fans are proper.
BASE_PROFILE = [(0.12, 0.0), (0.13, 0.006),
                (0.13, 0.014), (0.10, 0.018)]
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
# Side pivot pins along X through the case rim (world z = PIVOT.z).
PIN2_R = 0.008
PIN2_X0, PIN2_X1 = 0.21, 0.245
PIN2_SIDES = 12
KNOB_R = 0.013
KNOB_X0, KNOB_X1 = 0.245, 0.253
KNOB_SIDES = 16


def tilt_place(obj):
    """Bake the compass tilt + pivot into the mesh vertices.
    Call AFTER winding checks (which run in local space)."""
    for v in obj.data.vertices:
        v.co = TILT_R @ v.co + PIVOT
    obj.data.update()


def rot_z_point(x, y, deg):
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    return (x * ca - y * sa, x * sa + y * ca)


def main():
    clear_scene()
    make_world_gradient()
    add_ground()
    studio_lights(target=(0, 0, 0.20))

    brass = solid_material("Case_Brass", (0.85, 0.62, 0.15),
                           metallic=0.8, roughness=0.35)
    dark_brass = solid_material("Dark_Brass", (0.55, 0.40, 0.15),
                                metallic=0.7, roughness=0.35)
    ivory = solid_material("Dial_Ivory", (0.92, 0.88, 0.75),
                           metallic=0.0, roughness=0.7)
    ink = solid_material("Tick_Ink", (0.08, 0.08, 0.10),
                         metallic=0.0, roughness=0.6)
    gold = solid_material("Cardinal_Gold", (0.90, 0.70, 0.20),
                          metallic=0.8, roughness=0.3)
    needle_red = solid_material("Needle_Red", (0.75, 0.12, 0.10),
                                metallic=0.3, roughness=0.4)
    needle_dark = solid_material("Needle_Dark", (0.15, 0.18, 0.25),
                                 metallic=0.3, roughness=0.4)
    glass = make_glass("Cover_Glass", (0.75, 0.85, 0.90), alpha=0.30)

    parts = []
    compass_parts = []
    lathe_parts = {}
    torus_parts = {}

    # --- case (lathe) ---
    case = lathe_z("Case", CASE_PROFILE, CASE_SIDES, brass,
                   z_base=0.0, cap_bottom=True, cap_top=True)
    compass_parts.append(case)
    lathe_parts["Case"] = (case, CASE_PROFILE, CASE_SIDES)

    # --- dial ---
    dial = tapered_cyl_z("Dial", DIAL_Z0, DIAL_Z1, DIAL_R, DIAL_R,
                         DIAL_SIDES, ivory)
    compass_parts.append(dial)

    # --- 24 rune ticks ---
    for i in range(TICK_N):
        ang = 2.0 * math.pi * i / TICK_N
        cx = TICK_R * math.cos(ang)
        cy = TICK_R * math.sin(ang)
        tick = box_at("Tick_%02d" % i, (cx, cy, TICK_Z), TICK_SIZE,
                      ang, ink)
        compass_parts.append(tick)

    # --- 4 cardinal diamonds (N/E/S/W at 90/0/270/180 deg) ---
    for i, ang_deg in enumerate((90.0, 0.0, 270.0, 180.0)):
        a = math.radians(ang_deg)
        cx = CARD_R * math.cos(a)
        cy = CARD_R * math.sin(a)
        card = box_at("Cardinal_%d" % i, (cx, cy, CARD_Z), CARD_SIZE,
                      a + math.radians(45.0), gold)
        compass_parts.append(card)

    # --- needle: two triangle halves, rotated 25 deg off north ---
    na = -NEEDLE_ANGLE_DEG
    tip_n = rot_z_point(0.0, NEEDLE_LEN, na)
    base_r = rot_z_point(NEEDLE_HALF_W, 0.0, na)
    base_l = rot_z_point(-NEEDLE_HALF_W, 0.0, na)
    tip_s = rot_z_point(0.0, -NEEDLE_LEN, na)
    needle_n = prism_xy("NeedleNorth", [tip_n, base_l, base_r],
                        NEEDLE_Z0, NEEDLE_Z1, needle_red)
    compass_parts.append(needle_n)
    needle_s = prism_xy("NeedleSouth", [tip_s, base_r, base_l],
                        NEEDLE_Z0, NEEDLE_Z1, needle_dark)
    compass_parts.append(needle_s)

    # --- pivot pin + cap cone ---
    pin = tapered_cyl_z("PivotPin", PIN_Z0, PIN_Z1, PIN_R, PIN_R,
                        16, brass)
    compass_parts.append(pin)
    cap = tapered_cyl_z("PivotCap", CAP_Z0, CAP_Z1, CAP_R0, CAP_R1,
                        16, brass)
    compass_parts.append(cap)

    # --- glass cover ---
    cover = tapered_cyl_z("GlassCover", GLASS_Z0, GLASS_Z1,
                          GLASS_R, GLASS_R, GLASS_SIDES, glass)
    compass_parts.append(cover)

    # --- bezel ring (torus) ---
    # 096 fix (095 defect 3): do NOT set bezel.location -- the offset
    # lives outside the mesh, so tilt_place never rotated it and the
    # bezel ended up 0.0313 off-centre. The (0, 0, BEZEL_Z) offset is
    # baked into the torus vertices after the winding check, below.
    bezel = torus_z("Bezel", BEZEL_MAJOR, BEZEL_MINOR,
                    BEZEL_SEG[0], BEZEL_SEG[1], brass)
    compass_parts.append(bezel)
    torus_parts["Bezel"] = (bezel, BEZEL_MAJOR)

    # --- hinge + clasp ---
    hinge = box_at("Hinge", HINGE_CENTER, HINGE_SIZE, 0.0, dark_brass)
    compass_parts.append(hinge)
    clasp = box_at("Clasp", CLASP_CENTER, CLASP_SIZE, 0.0, dark_brass)
    compass_parts.append(clasp)

    for obj in compass_parts:
        if obj.type == 'MESH':
            smart_uv_unwrap(obj)

    # Winding checks in LOCAL space (before the tilt is baked in).
    lathe_flipped = {name: check_lathe_winding(o, prof, sides)
                     for name, (o, prof, sides) in lathe_parts.items()}
    print("COMPASS_WINDING_LATHE:",
          {k: len(v) for k, v in lathe_flipped.items()})
    torus_flipped = {name: check_torus_winding(o, major_r)
                     for name, (o, major_r) in torus_parts.items()}
    print("COMPASS_WINDING_TORUS:", torus_flipped)
    flipped = {}
    for o in compass_parts:
        if o.type == 'MESH' and o.name not in lathe_parts \
                and o.name not in torus_parts:
            flipped[o.name] = check_winding(o)
    print("COMPASS_WINDING_CENTROID:", flipped)

    # Bake the bezel's (0, 0, BEZEL_Z) offset into the torus vertices
    # BEFORE tilt_place (096 fix, see above): the winding check above
    # ran in local space with the centreline at z=0, so the offset
    # must go in after it and before the tilt.
    for v in bezel.data.vertices:
        v.co.z += BEZEL_Z
    bezel.data.update()

    # Bake the tilt into every compass part.
    for obj in compass_parts:
        tilt_place(obj)
    parts.extend(compass_parts)

    # --- desk stand (world coords, no tilt) ---
    stand_lathe = {}
    base = lathe_z("StandBase", BASE_PROFILE, BASE_SIDES, dark_brass,
                   z_base=0.0, cap_bottom=True, cap_top=True)
    parts.append(base)
    stand_lathe["StandBase"] = (base, BASE_PROFILE, BASE_SIDES)
    stem = tapered_cyl_z("StandStem", STEM_Z0, STEM_Z1, STEM_R, STEM_R,
                         16, dark_brass)
    parts.append(stem)
    cross = cyl_between("Crossbar", (-CROSS_HALF, 0, CROSS_Z),
                        (CROSS_HALF, 0, CROSS_Z), CROSS_R, CROSS_R,
                        16, dark_brass)
    parts.append(cross)
    for s in (-1, 1):
        arm = cyl_between("YokeArm_%s" % ("L" if s < 0 else "R"),
                          (s * ARM_X, 0, ARM_Z0),
                          (s * ARM_X, 0, ARM_Z1),
                          ARM_R, ARM_R, ARM_SIDES, brass)
        parts.append(arm)
        pin2 = cyl_between("SidePin_%s" % ("L" if s < 0 else "R"),
                           (s * PIN2_X0, 0, PIVOT.z),
                           (s * PIN2_X1, 0, PIVOT.z),
                           PIN2_R, PIN2_R, PIN2_SIDES, dark_brass)
        parts.append(pin2)
        knob = cyl_between("SideKnob_%s" % ("L" if s < 0 else "R"),
                           (s * KNOB_X0, 0, PIVOT.z),
                           (s * KNOB_X1, 0, PIVOT.z),
                           KNOB_R, KNOB_R, KNOB_SIDES, brass)
        parts.append(knob)

    stand_parts = [o for o in parts if o not in compass_parts]
    for obj in stand_parts:
        if obj.type == 'MESH':
            smart_uv_unwrap(obj)
    stand_lathe_flipped = {
        name: check_lathe_winding(o, prof, sides)
        for name, (o, prof, sides) in stand_lathe.items()}
    print("COMPASS_WINDING_STAND_LATHE:",
          {k: len(v) for k, v in stand_lathe_flipped.items()})
    stand_flipped = {}
    for o in stand_parts:
        if o.type == 'MESH' and o.name not in stand_lathe:
            stand_flipped[o.name] = check_winding(o)
    print("COMPASS_WINDING_STAND_CENTROID:", stand_flipped)

    # Measured gaps (no invented numbers).
    print("COMPASS_GAP tilt=%.0f deg face_normal=(0, %.3f, %.3f) "
          "pivot_z=%.2f"
          % (TILT_DEG, -math.sin(math.radians(TILT_DEG)),
             math.cos(math.radians(TILT_DEG)), PIVOT.z))
    print("COMPASS_GAP case_r=0.22 thick=0.030 dial_r=%.3f "
          "dial_z=%.3f..%.3f"
          % (DIAL_R, DIAL_Z0, DIAL_Z1))
    print("COMPASS_GAP ticks=%d r=%.3f size=%.3fx%.3fx%.3f "
          "z=%.3f..%.3f (on dial top %.3f)"
          % (TICK_N, TICK_R, TICK_SIZE[0], TICK_SIZE[1], TICK_SIZE[2],
             TICK_Z - TICK_SIZE[2] / 2, TICK_Z + TICK_SIZE[2] / 2,
             DIAL_Z1))
    print("COMPASS_GAP cardinals=4 r=%.3f size=%.3f z=%.3f..%.3f"
          % (CARD_R, CARD_SIZE[0], CARD_Z - CARD_SIZE[2] / 2,
             CARD_Z + CARD_SIZE[2] / 2))
    print("COMPASS_GAP needle_len=%.3f half_w=%.3f angle=%.0f deg "
          "z=%.3f..%.3f tick_top=%.3f clearance=%.3f"
          % (NEEDLE_LEN, NEEDLE_HALF_W, NEEDLE_ANGLE_DEG,
             NEEDLE_Z0, NEEDLE_Z1, TICK_Z + TICK_SIZE[2] / 2,
             NEEDLE_Z0 - (TICK_Z + TICK_SIZE[2] / 2)))
    print("COMPASS_GAP pin_r=%.3f z=%.3f..%.3f cap_z=%.3f..%.3f "
          "glass_bottom=%.3f cap_clearance=%.4f"
          % (PIN_R, PIN_Z0, PIN_Z1, CAP_Z0, CAP_Z1, GLASS_Z0,
             GLASS_Z0 - CAP_Z1))
    print("COMPASS_GAP glass_r=%.3f z=%.3f..%.3f bezel_major=%.3f "
          "minor=%.3f z=%.3f bezel_bottom=%.3f case_top=0.030"
          % (GLASS_R, GLASS_Z0, GLASS_Z1, BEZEL_MAJOR, BEZEL_MINOR,
             BEZEL_Z, BEZEL_Z - BEZEL_MINOR))
    print("COMPASS_GAP stand_base_r=0.13 stem_r=%.3f z=%.3f..%.3f "
          "crossbar_z=%.2f arms_x=+-%.3f z=%.2f..%.2f"
          % (STEM_R, STEM_Z0, STEM_Z1, CROSS_Z, ARM_X, ARM_Z0, ARM_Z1))
    print("COMPASS_GAP sidepin_x=%.3f..%.3f case_rim_x=0.22 "
          "embed=%.3f knob_x=%.3f..%.3f"
          % (PIN2_X0, PIN2_X1, PIN2_X1 - 0.22, KNOB_X0, KNOB_X1))
    # Lowest point of the tilted case (096 fix: the old code used
    # local (0, -0.22, 0), which is not on the case -- at local z=0
    # the case radius is only 0.20. For each profile ring the lowest
    # vertex is at local (0, -r, z); take the min over the rings).
    low = None
    low_ring = None
    for r, z in CASE_PROFILE:
        if r <= 0:
            continue
        w = PIVOT + TILT_R @ Vector((0.0, -r, z))
        if low is None or w.z < low.z:
            low, low_ring = w, (r, z)
    print("COMPASS_GAP lowest_rim_point=(%.3f, %.3f, %.3f) "
          "ring_r=%.3f ring_z=%.3f above_ground=%.3f"
          % (low.x, low.y, low.z, low_ring[0], low_ring[1], low.z))

    # Camera: auto-fit, target fill 78%. 3/4 view from the front-right
    # so the tilted dial face, needle and bezel all read.
    cam = fit_camera_to_objects(parts, direction=(0.7, -0.7, 0.5),
                                lens=40.0, target_fill=0.78)
    setup_render(engine='BLENDER_EEVEE', res_x=1024, res_y=1024,
                 samples=64)

    render(os.path.join(ROOT, "renders",
                        "090-lowpoly-compass.png"))
    bpy.ops.wm.save_as_mainfile(
        filepath=os.path.join(ROOT, "scenes",
                              "090-lowpoly-compass.blend"))

    export_wireframe_segments(
        parts, cam, os.path.join("/tmp", "compass_wire.json"))

    counts = {o.name: poly_count(o) for o in parts if o.type == 'MESH'}
    total = total_poly_count(parts)
    tris = sum(1 for o in parts if o.type == 'MESH'
               for p in o.data.polygons if len(p.vertices) == 3)
    quads = sum(1 for o in parts if o.type == 'MESH'
                for p in o.data.polygons if len(p.vertices) == 4)
    ngons = sum(1 for o in parts if o.type == 'MESH'
                for p in o.data.polygons if len(p.vertices) > 4)
    print("COMPASS_POLY total=%d tris=%d quads=%d ngons=%d"
          % (total, tris, quads, ngons))
    for name, c in counts.items():
        print("COMPASS_POLY %s=%d" % (name, c))
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for o in parts:
        if o.type != 'MESH':
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            mins = Vector(map(min, mins, w))
            maxs = Vector(map(max, maxs, w))
    print("COMPASS_SIZE: %.3f x %.3f x %.3f m" % (
        maxs.x - mins.x, maxs.y - mins.y, maxs.z - mins.z))

    note = os.path.join(ROOT, "scenes", "090-lowpoly-compass.md")
    with open(note, "w", encoding="utf-8") as f:
        f.write("# 090 低模游戏道具：炼金罗盘\n\n")
        f.write("低多边形游戏道具资产，平面着色（flat shading），干净拓扑。"
                "黄铜表壳（车削）内嵌象牙白表盘，表盘 24 个符文刻度、"
                "4 枚金色方位菱形标，双色指针（红北 / 深蓝南）偏北 25°，"
                "黄铜轴心 + 玻璃盖（黄铜表圈固定）；表壳绕 X 轴倾斜 40°"
                "（盘面朝镜头），由两侧枢轴销固定在黄铜桌面支架上。"
                "接 047 炼金实验室场景的道具线。\n\n")
        f.write("## 结构\n\n")
        f.write("- 表壳（Case）：车削轮廓 %d 个断面、%d 段，r 0.22、"
                "厚 0.030；绕 X 轴转 %.0f°（盘面法线 (0, %.3f, %.3f)，"
                "朝 -Y 镜头），中心在 (0, 0, %.2f)\n"
                % (len(CASE_PROFILE), CASE_SIDES, TILT_DEG,
                   -math.sin(math.radians(TILT_DEG)),
                   math.cos(math.radians(TILT_DEG)), PIVOT.z))
        f.write("- 表盘（Dial）：象牙白圆盘 r %.3f、%d 段，"
                "局部 z %.3f–%.3f\n"
                % (DIAL_R, DIAL_SIDES, DIAL_Z0, DIAL_Z1))
        f.write("- 刻度（Tick_00–23）：24 个小盒子，r %.3f 处每 15° "
                "一个，尺寸 %.3f×%.3f×%.3f，局部 z %.3f–%.3f，"
                "贴在表盘顶面（%.3f）\n"
                % (TICK_R, TICK_SIZE[0], TICK_SIZE[1], TICK_SIZE[2],
                   TICK_Z - TICK_SIZE[2] / 2,
                   TICK_Z + TICK_SIZE[2] / 2, DIAL_Z1))
        f.write("- 方位标（Cardinal_0–3）：4 枚金色菱形（正方形转 45°），"
                "r %.3f，尺寸 %.3f×%.3f×%.3f，局部 z %.3f–%.3f，"
                "分别在北（90°）/东（0°）/南（270°）/西（180°）\n"
                % (CARD_R, CARD_SIZE[0], CARD_SIZE[1], CARD_SIZE[2],
                   CARD_Z - CARD_SIZE[2] / 2,
                   CARD_Z + CARD_SIZE[2] / 2))
        f.write("- 指针（NeedleNorth / NeedleSouth）：两片三角形扁棱柱，"
                "长 %.3f、半宽 %.3f，局部 z %.3f–%.3f，北半红、南半"
                "深蓝，整体偏北 %.0f°（向东）\n"
                % (NEEDLE_LEN, NEEDLE_HALF_W, NEEDLE_Z0, NEEDLE_Z1,
                   NEEDLE_ANGLE_DEG))
        f.write("- 轴心（PivotPin）：圆柱 r %.3f，局部 z %.3f–%.3f；"
                "轴帽（PivotCap）：锥体 r %.3f→%.3f，局部 z %.3f–%.3f，"
                "帽顶比玻璃底面低 %.4f\n"
                % (PIN_R, PIN_Z0, PIN_Z1, CAP_R0, CAP_R1, CAP_Z0, CAP_Z1,
                   GLASS_Z0 - CAP_Z1))
        f.write("- 玻璃盖（GlassCover）：半透明圆盘 r %.3f、%d 段，"
                "局部 z %.3f–%.3f（Alpha 0.30，dithered）；"
                "表圈（Bezel）：圆环，大半径 %.3f、小半径 %.3f，"
                "局部 z %.3f，下沿 %.3f 压进表壳顶面（0.030）\n"
                % (GLASS_R, GLASS_SIDES, GLASS_Z0, GLASS_Z1,
                   BEZEL_MAJOR, BEZEL_MINOR, BEZEL_Z,
                   BEZEL_Z - BEZEL_MINOR))
        f.write("- 合页（Hinge）：南缘盒子 %.3f×%.3f×%.3f，局部 "
                "(%.3f, %.3f, %.3f)；表扣（Clasp）：北缘盒子 "
                "%.3f×%.3f×%.3f，局部 (%.3f, %.3f, %.3f)\n"
                % (HINGE_SIZE[0], HINGE_SIZE[1], HINGE_SIZE[2],
                   HINGE_CENTER[0], HINGE_CENTER[1], HINGE_CENTER[2],
                   CLASP_SIZE[0], CLASP_SIZE[1], CLASP_SIZE[2],
                   CLASP_CENTER[0], CLASP_CENTER[1], CLASP_CENTER[2]))
        f.write("- 支架底座（StandBase）：车削，r 0.13、高 0.018，"
                "z 0 落地；立柱（StandStem）圆柱 r %.3f，"
                "z %.3f–%.3f；横杆（Crossbar）圆柱 r %.3f，"
                "沿 X 轴 x ±%.3f，z %.2f\n"
                % (STEM_R, STEM_Z0, STEM_Z1, CROSS_R, CROSS_HALF, CROSS_Z))
        f.write("- 叉架臂 ×2（YokeArm_L/R）：圆柱 r %.3f，x ±%.3f，"
                "z %.2f–%.2f；侧枢轴销 ×2（SidePin_L/R）：沿 X 轴"
                "圆柱 r %.3f，x %.3f–%.3f，埋进表壳边（x 0.22）"
                "%.3f；端钮 ×2（SideKnob_L/R）：圆柱 r %.3f，"
                "x %.3f–%.3f\n"
                % (ARM_R, ARM_X, ARM_Z0, ARM_Z1, PIN2_R, PIN2_X0,
                   PIN2_X1, PIN2_X1 - 0.22, KNOB_R, KNOB_X0, KNOB_X1))
        f.write("- 表壳最低点（r %.3f、z %.3f 环的底部，局部 "
                "(0, -%.3f, %.3f) 倾斜后）世界坐标 (%.3f, %.3f, %.3f)，"
                "离地 %.3f\n"
                % (low_ring[0], low_ring[1], low_ring[0], low_ring[1],
                   low.x, low.y, low.z, low.z))
        f.write("- 整体约 %.3f m 宽 × %.3f m 深 × %.3f m 高\n"
                % (maxs.x - mins.x, maxs.y - mins.y, maxs.z - mins.z))
        f.write("\n## 面数\n\n")
        f.write("- 总面数：%d（三角面 %d，四边面 %d，N-gon %d）\n"
                % (total, tris, quads, ngons))
        for name, c in counts.items():
            f.write("- %s：%d\n" % (name, c))
        f.write("\n## 绕向自检\n\n")
        f.write("车削件（Case / StandBase）用轮廓段法线检查；圆环件"
                "（Bezel）用圆环管中心线法检查；其余凸部件（表盘、"
                "刻度、方位标、指针、轴心、轴帽、玻璃盖、合页、表扣、"
                "立柱、横杆、叉架臂、枢轴销、端钮）用质心法检查；"
                "绕向检查在倾斜烘焙前、局部坐标下进行。\n\n")
        for name, bad in lathe_flipped.items():
            f.write("- %s：轮廓段法线检查，内翻面 %d\n"
                    % (name, len(bad)))
        for name, bad in stand_lathe_flipped.items():
            f.write("- %s：轮廓段法线检查，内翻面 %d\n"
                    % (name, len(bad)))
        for name, n in torus_flipped.items():
            f.write("- %s：圆环管中心线检查，内翻面 %d\n" % (name, n))
        for name, n in flipped.items():
            f.write("- %s：内翻面 %d\n" % (name, n))
        for name, n in stand_flipped.items():
            f.write("- %s：内翻面 %d\n" % (name, n))
        f.write("\n## 实测间隙\n\n")
        f.write("- 指针 z %.3f–%.3f，刻度顶 %.3f，指针与刻度间隙 %.3f\n"
                % (NEEDLE_Z0, NEEDLE_Z1, TICK_Z + TICK_SIZE[2] / 2,
                   NEEDLE_Z0 - (TICK_Z + TICK_SIZE[2] / 2)))
        f.write("- 轴帽顶 %.3f，玻璃底面 %.3f，间隙 %.4f\n"
                % (CAP_Z1, GLASS_Z0, GLASS_Z0 - CAP_Z1))
        f.write("- 表圈下沿 %.3f，表壳顶面 0.030，表圈压入表壳顶面\n"
                % (BEZEL_Z - BEZEL_MINOR))
        f.write("- 侧枢轴销 x %.3f–%.3f，表壳边 x 0.22，埋入 %.3f\n"
                % (PIN2_X0, PIN2_X1, PIN2_X1 - 0.22))
        f.write("- 表壳最低点离地 %.3f\n" % low.z)
        f.write("\n## 材质\n\n")
        f.write("- Case_Brass：表壳 / 表圈 / 叉架臂 / 端钮金色"
                "（metallic 0.8，roughness 0.35）\n")
        f.write("- Dark_Brass：合页 / 表扣 / 底座 / 立柱 / 横杆 / "
                "枢轴销深金色（metallic 0.7，roughness 0.35）\n")
        f.write("- Dial_Ivory：表盘象牙白（roughness 0.7）\n")
        f.write("- Tick_Ink：24 刻度近黑（roughness 0.6）\n")
        f.write("- Cardinal_Gold：4 方位标金色"
                "（metallic 0.8，roughness 0.3）\n")
        f.write("- Needle_Red：北半指针红色；Needle_Dark：南半指针深蓝\n")
        f.write("- Cover_Glass：玻璃盖淡蓝半透明（Alpha 0.30，dithered）\n\n")
        f.write("## 渲染\n\n")
        f.write("- Blender 5.3 / Eevee，1024x1024，三点式影棚灯光，40mm 镜头\n")
        f.write("- 相机自动取景（fit_camera_to_objects，目标填充 78%，"
                "方向 (0.7, -0.7, 0.5) 侧前方 3/4 视角；盘面已倾斜 40°"
                "朝镜头，表盘、指针与表圈均可见）\n")
        f.write("- 线框图：同角度，美观渲染 + 真实投影边线叠加（可见边判定）\n")
    print("NOTE_WRITTEN:", note)


if __name__ == "__main__":
    main()
