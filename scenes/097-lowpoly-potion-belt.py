# -*- coding: utf-8 -*-
"""097 低模游戏道具：炼金药剂腰带（Alchemist's Potion Belt）
Low-poly game alchemy potion belt: a leather belt arc standing
upright on its rim (swept rectangular cross-section, -100..100 deg),
brass buckle frame at the right end, tapered strap tip at the left
end, 4 small hanging potion vials (red / green / blue / amber glass
with coloured liquid + cork, leather neck straps), 2 leather pouches
with flaps + brass buttons (hung over the belt by leather hangers),
4 brass studs on the belt front face.
Game-asset standard, flat shading.
Overall ~0.49 m wide x ~0.14 m deep x ~0.49 m tall.
Eevee beauty + wireframe renders, .blend + note.
Run: blender --background --python 097-lowpoly-potion-belt.py
"""
import os
import sys
import math
import bpy
from mathutils import Vector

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
    Profile must NOT start/end at r=0 (096 lesson): with the first
    point at r>0 the bottom cap fan is a proper disc, not degenerate
    triangles. Winding is correct for any profile direction (075:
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


def box_oriented(name, center, size, u, v, w, mat):
    """Box centred at `center`, size = full lengths along the
    orthonormal right-handed axes (u, v, w) (u x v == w). Same face
    order as box_at, so outward winding holds for any right-handed
    frame."""
    cx = Vector(center)
    hu, hv, hw = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    corners = [(-hu, -hv, -hw), (hu, -hv, -hw), (hu, hv, -hw),
               (-hu, hv, -hw), (-hu, -hv, hw), (hu, -hv, hw),
               (hu, hv, hw), (-hu, hv, hw)]
    verts = []
    for a, b, c in corners:
        verts.append(tuple(cx + a * u + b * v + c * w))
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
             (2, 3, 7, 6), (3, 0, 4, 7), (1, 2, 6, 5)]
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


# --- dimensions (metres) ---
# Belt arc: centre O = (0, 0, R + T/2) so the outer rim touches z=0.
BELT_R = 0.24
BELT_T = 0.008   # radial thickness
BELT_W = 0.07    # width along Y
BELT_A0 = -100.0
BELT_A1 = 100.0
BELT_STEP = 5.0  # deg per station
OZ = BELT_R + BELT_T / 2.0


def belt_point(theta_deg):
    """Centre point, radial-out and tangent unit vectors at angle."""
    t = math.radians(theta_deg)
    c = Vector((BELT_R * math.sin(t), 0.0, OZ - BELT_R * math.cos(t)))
    ur = Vector((math.sin(t), 0.0, -math.cos(t)))
    ut = Vector((math.cos(t), 0.0, math.sin(t)))
    return c, ur, ut


def build_belt(name, mat):
    """Sweep a rectangle (radial +/-T/2 x Y +/-W/2) along the arc.
    Per-station corners: A outer/+Y, B outer/-Y, C inner/-Y, D inner/+Y.
    Face order verified analytically (see note): outer/inner side
    quads, +/-Y side quads, start cap (-tangent) / end cap (+tangent).
    Returns (obj, face_types) where face_types[i] is the expected
    outward normal of face i (for the winding check)."""
    stations = []
    th = BELT_A0
    while th <= BELT_A1 + 1e-9:
        stations.append(th)
        th += BELT_STEP
    n = len(stations)
    verts = []
    for theta in stations:
        c, ur, _ut = belt_point(theta)
        verts.append(tuple(c + (BELT_T / 2.0) * ur + (BELT_W / 2.0) * Vector((0, 1, 0))))  # A
        verts.append(tuple(c + (BELT_T / 2.0) * ur - (BELT_W / 2.0) * Vector((0, 1, 0))))  # B
        verts.append(tuple(c - (BELT_T / 2.0) * ur - (BELT_W / 2.0) * Vector((0, 1, 0))))  # C
        verts.append(tuple(c - (BELT_T / 2.0) * ur + (BELT_W / 2.0) * Vector((0, 1, 0))))  # D
    faces = []
    types = []  # expected outward normal per face
    y_axis = Vector((0, 1, 0))
    for i in range(n - 1):
        a0, b0, c0, d0 = 4 * i, 4 * i + 1, 4 * i + 2, 4 * i + 3
        a1, b1, c1, d1 = 4 * i + 4, 4 * i + 5, 4 * i + 6, 4 * i + 7
        mid = (stations[i] + stations[i + 1]) / 2.0
        _c, ur_mid, _ut = belt_point(mid)
        faces.append((a0, a1, b1, b0))   # outer
        types.append(ur_mid)
        faces.append((d0, c0, c1, d1))   # inner
        types.append(-ur_mid)
        faces.append((a0, d0, d1, a1))   # +Y
        types.append(y_axis)
        faces.append((b0, b1, c1, c0))   # -Y
        types.append(-y_axis)
    _c0, _ur0, ut0 = belt_point(stations[0])
    faces.append((0, 1, 2, 3))           # start cap
    types.append(-ut0)
    _c1, _ur1, ut1 = belt_point(stations[-1])
    faces.append((4 * (n - 1), 4 * (n - 1) + 3,
                  4 * (n - 1) + 2, 4 * (n - 1) + 1))  # end cap
    types.append(ut1)
    obj = mesh_from_data(name, verts, faces, mat)
    return obj, types


def check_belt_winding(obj, types):
    """Each belt face normal must match its analytic expected normal."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    flipped = []
    for idx, f in enumerate(bm.faces):
        if f.normal.normalized().dot(types[idx]) < 0.999:
            flipped.append(idx)
    bm.free()
    return flipped


# Vials: lathe bottles hanging on the belt front face (+Y).
VIAL_PROFILE = [(0.026, 0.0), (0.028, 0.004), (0.028, 0.038),
                (0.020, 0.046), (0.013, 0.050), (0.013, 0.058),
                (0.016, 0.060)]
VIAL_SIDES = 16
LIQ_PROFILE = [(0.022, 0.002), (0.024, 0.006), (0.024, 0.030),
               (0.020, 0.034)]
LIQ_SIDES = 12
CORK_Z0, CORK_Z1 = 0.058, 0.070
CORK_R0, CORK_R1 = 0.011, 0.009
VIAL_Y = BELT_W / 2.0 + 0.006 + 0.028  # front face + strap + body r
VIALS = [(-70.0, "Red"), (-45.0, "Green"),
         (45.0, "Blue"), (70.0, "Amber")]
STRAP_SIZE = (0.018, 0.030, 0.010)
# Pouches at +/-95 deg: box + flap + button + hanger over the belt.
POUCH_ANGLES = (-95.0, 95.0)
POUCH_SIZE = (0.07, 0.035, 0.10)
POUCH_Y = BELT_W / 2.0 + POUCH_SIZE[1] / 2.0
FLAP_SIZE = (0.07, 0.006, 0.045)
BUTTON_R = 0.007
HANGER_SIZE = (0.05, 0.085, 0.012)
# Buckle frame at the right end (+100 deg), strap tip at left (-100).
BUCKLE_OUTER_R = 0.10   # along radial
BUCKLE_OUTER_Y = 0.11   # along Y
BUCKLE_BAR_R = 0.012
BUCKLE_BAR_Y = 0.012
BUCKLE_DEPTH = 0.010    # along tangent
TIP_LEN = 0.06
TIP_SIZE = (TIP_LEN, BELT_W, 0.006)
# Studs on the belt front face.
STUD_ANGLES = (-55.0, -25.0, 25.0, 55.0)
STUD_R = 0.006
STUD_Y0, STUD_Y1 = BELT_W / 2.0, BELT_W / 2.0 + 0.004


def main():
    clear_scene()
    make_world_gradient()
    add_ground()
    studio_lights(target=(0, 0, 0.24))

    leather = solid_material("Belt_Leather", (0.45, 0.28, 0.15),
                             metallic=0.0, roughness=0.85)
    leather_dark = solid_material("Pouch_Leather", (0.30, 0.18, 0.10),
                                  metallic=0.0, roughness=0.85)
    brass = solid_material("Buckle_Brass", (0.85, 0.62, 0.15),
                           metallic=0.8, roughness=0.35)
    cork_mat = solid_material("Cork", (0.75, 0.60, 0.35),
                              metallic=0.0, roughness=0.9)
    ink_dark = solid_material("Stud_Dark", (0.10, 0.08, 0.06),
                              metallic=0.0, roughness=0.6)
    liquid_mats = {
        "Red": solid_material("Liquid_Red", (0.75, 0.10, 0.08),
                              metallic=0.0, roughness=0.3),
        "Green": solid_material("Liquid_Green", (0.15, 0.55, 0.20),
                                metallic=0.0, roughness=0.3),
        "Blue": solid_material("Liquid_Blue", (0.10, 0.25, 0.70),
                               metallic=0.0, roughness=0.3),
        "Amber": solid_material("Liquid_Amber", (0.85, 0.55, 0.10),
                                metallic=0.0, roughness=0.3),
    }
    glass = make_glass("Vial_Glass", (0.80, 0.88, 0.90), alpha=0.45)

    parts = []
    lathe_parts = {}

    # --- belt arc (sweep) ---
    belt, belt_types = build_belt("Belt", leather)
    parts.append(belt)
    belt_flipped = check_belt_winding(belt, belt_types)
    print("BELT_WINDING_ANALYTIC flipped=%d / %d"
          % (len(belt_flipped), len(belt_types)))

    # --- buckle frame at the right end (+100 deg) ---
    ce, ur_e, ut_e = belt_point(BELT_A1)
    y_axis = Vector((0, 1, 0))
    buckle_bars = [
        ("BuckleTop", ce + (BUCKLE_OUTER_R / 2.0 - BUCKLE_BAR_R / 2.0) * ur_e,
         (BUCKLE_BAR_R, BUCKLE_OUTER_Y, BUCKLE_DEPTH)),
        ("BuckleBottom", ce - (BUCKLE_OUTER_R / 2.0 - BUCKLE_BAR_R / 2.0) * ur_e,
         (BUCKLE_BAR_R, BUCKLE_OUTER_Y, BUCKLE_DEPTH)),
        ("BuckleLeft", ce + (BUCKLE_OUTER_Y / 2.0 - BUCKLE_BAR_Y / 2.0) * y_axis,
         (BUCKLE_OUTER_R - 2 * BUCKLE_BAR_R, BUCKLE_BAR_Y, BUCKLE_DEPTH)),
        ("BuckleRight", ce - (BUCKLE_OUTER_Y / 2.0 - BUCKLE_BAR_Y / 2.0) * y_axis,
         (BUCKLE_OUTER_R - 2 * BUCKLE_BAR_R, BUCKLE_BAR_Y, BUCKLE_DEPTH)),
    ]
    for name, center, size in buckle_bars:
        bar = box_oriented(name, center, size, ur_e, y_axis, ut_e, brass)
        parts.append(bar)

    # --- strap tip at the left end (-100 deg), continuing the curve ---
    cl, ur_l, ut_l = belt_point(BELT_A0)
    tip_center = cl + (TIP_LEN / 2.0 - 0.002) * (-ut_l)
    tip = box_oriented("StrapTip", tip_center, TIP_SIZE,
                       -ut_l, y_axis, ur_l, leather_dark)
    parts.append(tip)

    # --- 4 hanging vials ---
    vial_info = []
    for theta, color in VIALS:
        c, ur, _ut = belt_point(theta)
        band_z = c.z
        origin_z = band_z + 0.008 - 0.070  # cork top at band_z + 0.008
        x = c.x
        vial = lathe_z("Vial_%s" % color, VIAL_PROFILE, VIAL_SIDES,
                       glass, z_base=origin_z,
                       cap_bottom=True, cap_top=True)
        vial.location = (x, VIAL_Y, 0.0)
        parts.append(vial)
        lathe_parts["Vial_%s" % color] = (vial, VIAL_PROFILE,
                                          VIAL_SIDES, origin_z)
        liq = lathe_z("Liquid_%s" % color, LIQ_PROFILE, LIQ_SIDES,
                      liquid_mats[color], z_base=origin_z,
                      cap_bottom=True, cap_top=True)
        liq.location = (x, VIAL_Y, 0.0)
        parts.append(liq)
        lathe_parts["Liquid_%s" % color] = (liq, LIQ_PROFILE,
                                            LIQ_SIDES, origin_z)
        cork = tapered_cyl_z("Cork_%s" % color, origin_z + CORK_Z0,
                             origin_z + CORK_Z1, CORK_R0, CORK_R1,
                             12, cork_mat)
        cork.location = (x, VIAL_Y, 0.0)
        parts.append(cork)
        strap = box_at("Strap_%s" % color,
                       (x, (BELT_W / 2.0 + (VIAL_Y - 0.013)) / 2.0 + 0.004,
                        origin_z + 0.054),
                       STRAP_SIZE, 0.0, leather_dark)
        parts.append(strap)
        vial_info.append((color, theta, x, origin_z,
                          origin_z + 0.070))

    # --- 2 pouches ---
    pouch_info = []
    for theta in POUCH_ANGLES:
        c, ur, _ut = belt_point(theta)
        band_z = c.z
        top_z = band_z + 0.005
        center_z = top_z - POUCH_SIZE[2] / 2.0
        side = "L" if theta < 0 else "R"
        pouch = box_at("Pouch_%s" % side, (c.x, POUCH_Y, center_z),
                       POUCH_SIZE, 0.0, leather_dark)
        parts.append(pouch)
        flap = box_at("PouchFlap_%s" % side,
                      (c.x, POUCH_Y + POUCH_SIZE[1] / 2.0 + 0.003,
                       top_z - FLAP_SIZE[2] / 2.0),
                      FLAP_SIZE, 0.0, leather)
        parts.append(flap)
        button = cyl_between("PouchButton_%s" % side,
                             (c.x, POUCH_Y + POUCH_SIZE[1] / 2.0 + 0.003,
                              center_z + 0.030),
                             (c.x, POUCH_Y + POUCH_SIZE[1] / 2.0 + 0.009,
                              center_z + 0.030),
                             BUTTON_R, BUTTON_R, 12, brass)
        parts.append(button)
        hanger = box_at("PouchHanger_%s" % side,
                        (c.x, 0.0, band_z + 0.004),
                        HANGER_SIZE, 0.0, leather_dark)
        parts.append(hanger)
        pouch_info.append((side, theta, c.x, band_z, center_z))

    # --- 4 studs on the belt front face ---
    stud_info = []
    for theta in STUD_ANGLES:
        c, ur, _ut = belt_point(theta)
        stud = cyl_between("Stud_%+d" % int(theta),
                           (c.x, STUD_Y0, c.z),
                           (c.x, STUD_Y1, c.z),
                           STUD_R, STUD_R, 12, brass)
        parts.append(stud)
        stud_info.append((theta, c.x, c.z))

    # UV unwrap (belt sweep included; smart project handles it).
    for obj in parts:
        if obj.type == 'MESH':
            smart_uv_unwrap(obj)

    # Winding checks. Lathe checks run in local space: vials/liquids
    # were built with z_base baked into the verts but location set
    # afterwards, so local coords are the lathe frame (origin_z baked
    # in -- the profile check uses local coords, z offset is uniform
    # and does not affect the radial/axial normal test).
    lathe_flipped = {}
    for name, (o, prof, sides, _zb) in lathe_parts.items():
        lathe_flipped[name] = check_lathe_winding(o, prof, sides)
    print("BELT_WINDING_LATHE:",
          {k: len(v) for k, v in lathe_flipped.items()})
    centroid_flipped = {}
    skip = set(lathe_parts) | {"Belt"}
    for o in parts:
        if o.type == 'MESH' and o.name not in skip:
            centroid_flipped[o.name] = check_winding(o)
    print("BELT_WINDING_CENTROID:", centroid_flipped)

    # Measured gaps (no invented numbers).
    for color, theta, x, oz, top_z in vial_info:
        _c, _ur, _ut = belt_point(theta)
        print("BELT_GAP vial_%s theta=%+.0f x=%.4f origin_z=%.4f "
              "bottom_z=%.4f cork_top_z=%.4f band_z=%.4f"
              % (color, theta, x, oz, oz, top_z, _c.z))
    for side, theta, x, band_z, cz in pouch_info:
        print("BELT_GAP pouch_%s theta=%+.0f x=%.4f band_z=%.4f "
              "top_z=%.4f bottom_z=%.4f"
              % (side, theta, x, band_z,
                 cz + POUCH_SIZE[2] / 2.0, cz - POUCH_SIZE[2] / 2.0))
    print("BELT_GAP belt arc=%.0f..%.0f deg R=%.3f T=%.3f W=%.3f "
          "rim_bottom_z=0.000 ends_z=%.4f ends_x=+/-%.4f "
          "(arc tops at the two ends; full-circle top 0.488 not "
          "reached; overall max z is the strap tip)"
          % (BELT_A0, BELT_A1, BELT_R, BELT_T, BELT_W, ce.z, ce.x))
    print("BELT_GAP buckle outer=%.3fx%.3f bar=%.3f depth=%.3f "
          "centre=(%.4f, 0, %.4f)"
          % (BUCKLE_OUTER_R, BUCKLE_OUTER_Y, BUCKLE_BAR_R,
             BUCKLE_DEPTH, ce.x, ce.z))
    print("BELT_GAP tip_len=%.3f centre=(%.4f, 0, %.4f) "
          "belt_end=(%.4f, 0, %.4f)"
          % (TIP_LEN, tip_center.x, tip_center.z, cl.x, cl.z))
    for theta, x, z in stud_info:
        print("BELT_GAP stud theta=%+.0f x=%.4f z=%.4f y=%.3f..%.3f"
              % (theta, x, z, STUD_Y0, STUD_Y1))
    # Vial/pouch clearance: nearest vial top vs pouch bottom on each
    # side (x/z plane, y ranges disjoint by 0.002 so report both).
    # Vial/pouch clearance, same side: the +-70 deg vial's cork top
    # vs the +-95 deg pouch bottom (both z 0.1699 by construction --
    # check they only touch, and the vial body top stays below).
    for color, theta, x, oz, top_z in vial_info:
        if abs(theta) == 70.0:
            pouch_bottom = pouch_info[0][4] - POUCH_SIZE[2] / 2.0 \
                if theta < 0 else pouch_info[1][4] - POUCH_SIZE[2] / 2.0
            print("BELT_GAP vial_%s cork_top_z=%.4f pouch_bottom_z=%.4f "
                  "delta=%.4f body_top_z=%.4f (body below pouch by "
                  "%.4f)"
                  % (color, top_z, pouch_bottom, top_z - pouch_bottom,
                     oz + 0.060, pouch_bottom - (oz + 0.060)))

    # Camera: auto-fit, target fill 78%. 3/4 view from the front-right
    # so the belt arc face, vials and pouches all read.
    cam = fit_camera_to_objects(parts, direction=(0.6, -0.8, 0.45),
                                lens=40.0, target_fill=0.78)
    setup_render(engine='BLENDER_EEVEE', res_x=1024, res_y=1024,
                 samples=64)

    render(os.path.join(ROOT, "renders",
                        "097-lowpoly-potion-belt.png"))
    bpy.ops.wm.save_as_mainfile(
        filepath=os.path.join(ROOT, "scenes",
                              "097-lowpoly-potion-belt.blend"))

    export_wireframe_segments(
        parts, cam, os.path.join("/tmp", "potion_belt_wire.json"))

    counts = {o.name: poly_count(o) for o in parts if o.type == 'MESH'}
    total = total_poly_count(parts)
    tris = sum(1 for o in parts if o.type == 'MESH'
               for p in o.data.polygons if len(p.vertices) == 3)
    quads = sum(1 for o in parts if o.type == 'MESH'
                for p in o.data.polygons if len(p.vertices) == 4)
    ngons = sum(1 for o in parts if o.type == 'MESH'
                for p in o.data.polygons if len(p.vertices) > 4)
    print("BELT_POLY total=%d tris=%d quads=%d ngons=%d"
          % (total, tris, quads, ngons))
    for name, c in counts.items():
        print("BELT_POLY %s=%d" % (name, c))
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for o in parts:
        if o.type != 'MESH':
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            mins = Vector(map(min, mins, w))
            maxs = Vector(map(max, maxs, w))
    print("BELT_SIZE: %.3f x %.3f x %.3f m" % (
        maxs.x - mins.x, maxs.y - mins.y, maxs.z - mins.z))

    note = os.path.join(ROOT, "scenes", "097-lowpoly-potion-belt.md")
    with open(note, "w", encoding="utf-8") as f:
        f.write("# 097 低模游戏道具：炼金药剂腰带\n\n")
        f.write("低多边形游戏道具资产，平面着色（flat shading），干净拓扑。"
                "皮带沿圆弧立起（扫掠矩形截面，-100°~100°，下缘着地），"
                "右端黄铜带扣、左端收窄皮带头；带面挂 4 瓶小药水"
                "（红/绿/蓝/琥珀，玻璃瓶 + 彩色药液 + 软木塞，皮带环固定）"
                "与 2 个皮袋（翻盖 + 黄铜扣，挂环搭在带顶）；带面 4 枚"
                "黄铜铆钉。接 047 炼金实验室场景的道具线；腰带类首次——"
                "此前全是器皿/角色/场景件，弧形悬挂件是新几何类型。\n\n")
        f.write("## 结构\n\n")
        f.write("- 皮带（Belt）：矩形截面扫掠，弧 -100°~100°（每 5° 一站，"
                "41 站），弧半径 %.3f、厚 %.3f、宽 %.3f（沿 Y），"
                "圆心 (0, 0, %.3f)，外缘下沿 z 0 着地，弧顶在两端 "
                "z %.4f（弧只到 ±100°，不到圆顶 %.3f），整体最高点是"
                "皮带头顶 z %.3f，两端 x ±%.4f、z %.4f\n"
                % (BELT_R, BELT_T, BELT_W, OZ, ce.z,
                   OZ + BELT_R + BELT_T / 2.0,
                   maxs.z, ce.x, ce.z))
        f.write("- 带扣（BuckleTop/Bottom/Left/Right）：黄铜矩形框，"
                "外框 %.3f（沿径向）×%.3f（沿 Y），框条 %.3f、"
                "框深 %.3f，中心 (%.4f, 0, %.4f)，套在右端带头\n"
                % (BUCKLE_OUTER_R, BUCKLE_OUTER_Y, BUCKLE_BAR_R,
                   BUCKLE_DEPTH, ce.x, ce.z))
        f.write("- 皮带头（StrapTip）：深色皮革盒子，长 %.3f、宽 %.3f、"
                "厚 %.3f，沿左端切线方向伸出，中心 (%.4f, 0, %.4f)\n"
                % (TIP_LEN, BELT_W, 0.006, tip_center.x, tip_center.z))
        for color, theta, x, oz, top_z in vial_info:
            f.write("- 药水瓶（Vial_%s）：车削 %d 段，瓶身 r 0.028、"
                    "高 0.060，挂在 %.0f° 处 x %.4f，瓶底 z %.4f、"
                    "塞顶 z %.4f（带面 z %.4f 上方 0.008）；"
                    "药液（Liquid_%s）r 0.024、高 0.034；"
                    "软木塞（Cork_%s）r 0.011→0.009、z %.4f–%.4f；"
                    "皮环（Strap_%s）%.3f×%.3f×%.3f，卡在瓶颈处\n"
                    % (color, VIAL_SIDES, theta, x, oz, top_z,
                       belt_point(theta)[0].z, color, color,
                       oz + CORK_Z0, oz + CORK_Z1, color,
                       STRAP_SIZE[0], STRAP_SIZE[1], STRAP_SIZE[2]))
        for side, theta, x, band_z, cz in pouch_info:
            f.write("- 皮袋（Pouch_%s）：盒子 %.3f×%.3f×%.3f，挂在 %.0f° "
                    "处 x %.4f，顶 z %.4f、底 z %.4f（带面 z %.4f）；"
                    "翻盖（PouchFlap_%s）%.3f×%.3f×%.3f；"
                    "黄铜扣（PouchButton_%s）r %.3f；"
                    "挂环（PouchHanger_%s）%.3f×%.3f×%.3f 搭在带顶\n"
                    % (side, POUCH_SIZE[0], POUCH_SIZE[1],
                       POUCH_SIZE[2], theta, x,
                       cz + POUCH_SIZE[2] / 2.0,
                       cz - POUCH_SIZE[2] / 2.0, band_z, side,
                       FLAP_SIZE[0], FLAP_SIZE[1], FLAP_SIZE[2],
                       side, BUTTON_R, side,
                       HANGER_SIZE[0], HANGER_SIZE[1], HANGER_SIZE[2]))
        for theta, x, z in stud_info:
            f.write("- 铆钉（Stud_%+d）：黄铜圆柱 r %.3f，%.0f° 处 "
                    "x %.4f、z %.4f，y %.3f–%.3f 贴在带面\n"
                    % (int(theta), STUD_R, theta, x, z,
                       STUD_Y0, STUD_Y1))
        f.write("- 整体约 %.3f m 宽 × %.3f m 深 × %.3f m 高\n"
                % (maxs.x - mins.x, maxs.y - mins.y, maxs.z - mins.z))
        f.write("\n## 面数\n\n")
        f.write("- 总面数：%d（三角面 %d，四边面 %d，N-gon %d）\n"
                % (total, tris, quads, ngons))
        for name, c in counts.items():
            f.write("- %s：%d\n" % (name, c))
        f.write("\n## 绕向自检\n\n")
        f.write("皮带扫掠件用解析法线检查（每面法线与按截面类型算出的"
                "期望方向比对：外侧径向 / 内侧反径向 / ±Y / 两端 ±切向）；"
                "车削件（药水瓶 / 药液）用轮廓段法线检查；其余凸部件"
                "（带扣、皮带头、软木塞、皮环、皮袋、翻盖、扣子、挂环、"
                "铆钉）用质心法检查。\n\n")
        f.write("- Belt：解析法线检查，内翻面 %d\n" % len(belt_flipped))
        for name, bad in lathe_flipped.items():
            f.write("- %s：轮廓段法线检查，内翻面 %d\n"
                    % (name, len(bad)))
        for name, n in centroid_flipped.items():
            f.write("- %s：内翻面 %d\n" % (name, n))
        f.write("\n## 实测间隙\n\n")
        for color, theta, x, oz, top_z in vial_info:
            f.write("- Vial_%s：瓶底 z %.4f（%.0f° 处带面 z %.4f），"
                    "塞顶比带面高 0.008，瓶颈皮环卡进瓶颈 0.006\n"
                    % (color, oz, theta, belt_point(theta)[0].z))
        for side, theta, x, band_z, cz in pouch_info:
            f.write("- Pouch_%s：袋底 z %.4f，挂环搭在带顶（带面 z %.4f）\n"
                    % (side, cz - POUCH_SIZE[2] / 2.0, band_z))
        f.write("- 皮带外缘下沿 z 0 着地；同侧 ±70° 药水瓶塞顶 z %.4f "
                "与皮袋底面 z %.4f 相切（零间隙、无穿插），"
                "瓶身顶 z %.4f 比袋底低 %.4f\n"
                % (vial_info[0][4], pouch_info[0][4] - POUCH_SIZE[2] / 2.0,
                   vial_info[0][3] + 0.060,
                   (pouch_info[0][4] - POUCH_SIZE[2] / 2.0)
                   - (vial_info[0][3] + 0.060)))
        f.write("\n## 材质\n\n")
        f.write("- Belt_Leather：皮带棕色皮革（roughness 0.85）；"
                "Pouch_Leather：皮袋/皮带头/皮环深棕皮革\n")
        f.write("- Buckle_Brass：带扣 / 铆钉 / 袋扣黄铜"
                "（metallic 0.8，roughness 0.35）\n")
        f.write("- Vial_Glass：药水瓶淡蓝玻璃（Alpha 0.45，dithered）；"
                "Liquid_Red/Green/Blue/Amber：四色药液\n")
        f.write("- Cork：软木塞浅褐（roughness 0.9）\n\n")
        f.write("## 渲染\n\n")
        f.write("- Blender 5.3 / Eevee，1024x1024，三点式影棚灯光，40mm 镜头\n")
        f.write("- 相机自动取景（fit_camera_to_objects，目标填充 78%，"
                "方向 (0.6, -0.8, 0.45) 右前 3/4 视角；带面、药水瓶与"
                "皮袋均可见）\n")
        f.write("- 线框图：同角度，美观渲染 + 真实投影边线叠加（可见边判定）\n")
        f.write("- 备注：皮革在影棚光下偏浅，是仓库既有影棚风格"
                "（同 053/058/059/068）\n")
    print("NOTE_WRITTEN:", note)


if __name__ == "__main__":
    main()
