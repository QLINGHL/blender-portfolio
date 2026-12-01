# -*- coding: utf-8 -*-
"""092 低模游戏道具：炼金羽毛笔与墨水瓶（Alchemy Quill & Inkwell）
Low-poly game alchemy quill & inkwell: a squat dark-glass inkwell
(lathe) with a brass collar ring and a black ink surface visible
through the neck, a quill (cream leaf vane + tapered shaft + ink-dipped
nib) lying diagonally across a parchment sheet, three ink strokes,
an ink blot and a red wax seal on the parchment.
Game-asset standard, flat shading.
Overall ~0.42 m wide x ~0.29 m deep x ~0.08 m tall.
Eevee beauty + wireframe renders, .blend + note.
Run: blender --background --python 092-lowpoly-quill-inkwell.py
"""
import os
import sys
import math
import bpy
from mathutils import Vector, Matrix, Euler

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


def tapered_cyl_y(name, y0, y1, r0, r1, sides, mat):
    """Tapered cylinder along Y (rings in the XZ plane).
    NOTE: face order is NOT a copy of tapered_cyl_z -- swapping the
    Y/Z axes is a reflection, so side and cap winding must be
    reversed to stay outward."""
    verts = []
    for y, r in ((y0, r0), (y1, r1)):
        for i in range(sides):
            ang = 2.0 * math.pi * i / sides
            verts.append((r * math.cos(ang), y, r * math.sin(ang)))
    faces = []
    for i in range(sides):
        j = (i + 1) % sides
        faces.append((i, sides + i, sides + j, j))
    c0 = len(verts)
    verts.append((0, y0, 0))
    c1 = len(verts)
    verts.append((0, y1, 0))
    for i in range(sides):
        j = (i + 1) % sides
        faces.append((c0, i, j))
        faces.append((c1, sides + j, sides + i))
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
# Inkwell (world coords, centred at INK_POS).
INK_POS = (-0.10, -0.02)
INK_PROFILE = [(0.0, 0.0), (0.055, 0.0), (0.068, 0.008),
               (0.070, 0.020), (0.062, 0.045), (0.045, 0.060),
               (0.042, 0.075), (0.045, 0.082)]
INK_SIDES = 32
INK_SURF_R = 0.038
INK_SURF_Z0, INK_SURF_Z1 = 0.0575, 0.0585
COLLAR_MAJOR, COLLAR_MINOR = 0.044, 0.006
COLLAR_Z = 0.078
COLLAR_SEG = (32, 8)

# Parchment (world coords, rotated PARCH_ROT about Z).
PARCH_CENTER = (0.08, 0.05)
PARCH_SIZE = (0.30, 0.22, 0.004)
PARCH_ROT = math.radians(15.0)
PARCH_TOP = 0.004
# Ink strokes / blot / wax seal, given in parchment-local coords
# (x along the sheet, y across it); converted to world below.
STROKES = [((-0.06, 0.05), (0.10, 0.006, 0.0015)),
           ((-0.03, 0.02), (0.07, 0.006, 0.0015)),
           ((-0.05, -0.01), (0.085, 0.006, 0.0015))]
BLOT_LOCAL = (0.03, -0.05)
BLOT_R = 0.012
SEAL_LOCAL = (0.10, -0.06)
SEAL_R = 0.020
SEAL_Z0, SEAL_Z1 = 0.004, 0.008
SEAL_TOP_R = 0.008
SEAL_TOP_Z0, SEAL_TOP_Z1 = 0.008, 0.0095

# Quill (local frame: +Y from nib tip to feather tip, origin at the
# nib tip). Placement: tilt +12 deg about local X (feather end lifts),
# then rotate -50 deg about Z, then translate to NIB_WORLD.
NIB_WORLD = Vector((-0.02, -0.01, 0.005))
QUILL_RX_DEG = 12.0
QUILL_RZ_DEG = -50.0
SHAFT_Y0, SHAFT_Y1 = 0.02, 0.32
SHAFT_R0, SHAFT_R1 = 0.0045, 0.0035
SHAFT_SIDES = 10
NIB_Y0, NIB_Y1 = 0.0, 0.025
NIB_R0, NIB_R1 = 0.0012, 0.0045
NIB_SIDES = 8
VANE_POINTS = [(0.0, 0.10), (0.028, 0.16), (0.030, 0.24),
               (0.018, 0.30), (0.0, 0.325), (-0.018, 0.30),
               (-0.030, 0.24), (-0.028, 0.16)]
VANE_Z0, VANE_Z1 = -0.001, 0.001


def parch_to_world(lx, ly):
    """Parchment-local (x, y) -> world (x, y)."""
    ca, sa = math.cos(PARCH_ROT), math.sin(PARCH_ROT)
    return (PARCH_CENTER[0] + lx * ca - ly * sa,
            PARCH_CENTER[1] + lx * sa + ly * ca)


def profile_r_at_z(profile, z):
    """Linear interpolation of a lathe profile radius at height z."""
    for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
        if z0 <= z <= z1:
            t = (z - z0) / (z1 - z0) if z1 > z0 else 0.0
            return r0 + t * (r1 - r0)
    return profile[-1][0]


def quill_place(obj):
    """Bake the quill placement into the mesh vertices.
    Call AFTER winding checks (which run in local space)."""
    m = (Matrix.Translation(NIB_WORLD)
         @ Euler((0.0, 0.0, math.radians(QUILL_RZ_DEG))).to_matrix().to_4x4()
         @ Euler((math.radians(QUILL_RX_DEG), 0.0, 0.0)).to_matrix().to_4x4())
    for v in obj.data.vertices:
        v.co = m @ v.co
    obj.data.update()
    return m


def main():
    clear_scene()
    make_world_gradient()
    add_ground()
    studio_lights(target=(0, 0, 0.10))

    glass = make_glass("Inkwell_Glass", (0.10, 0.14, 0.20), alpha=0.55)
    brass = solid_material("Collar_Brass", (0.85, 0.62, 0.15),
                           metallic=0.8, roughness=0.35)
    ink = solid_material("Ink_Black", (0.05, 0.05, 0.08),
                         metallic=0.0, roughness=0.3)
    feather = solid_material("Feather_Cream", (0.93, 0.90, 0.80),
                             metallic=0.0, roughness=0.8)
    shaft_mat = solid_material("Shaft_Tan", (0.85, 0.78, 0.60),
                               metallic=0.0, roughness=0.7)
    parch_mat = solid_material("Parchment", (0.90, 0.85, 0.70),
                               metallic=0.0, roughness=0.9)
    wax = solid_material("Wax_Red", (0.55, 0.10, 0.10),
                         metallic=0.0, roughness=0.5)
    wax_dark = solid_material("Wax_DarkRed", (0.42, 0.07, 0.07),
                              metallic=0.0, roughness=0.5)

    parts = []
    lathe_parts = {}
    torus_parts = {}

    # --- inkwell body (lathe, world coords) ---
    inkwell = lathe_z("Inkwell", INK_PROFILE, INK_SIDES, glass,
                      z_base=0.0, cap_bottom=True, cap_top=False)
    inkwell.location = (INK_POS[0], INK_POS[1], 0.0)
    parts.append(inkwell)
    lathe_parts["Inkwell"] = (inkwell, INK_PROFILE, INK_SIDES)

    # --- ink surface disc inside the neck ---
    ink_surf = tapered_cyl_z("InkSurface", INK_SURF_Z0, INK_SURF_Z1,
                             INK_SURF_R, INK_SURF_R, 24, ink)
    ink_surf.location = (INK_POS[0], INK_POS[1], 0.0)
    parts.append(ink_surf)

    # --- brass collar ring around the neck ---
    collar = torus_z("Collar", COLLAR_MAJOR, COLLAR_MINOR,
                     COLLAR_SEG[0], COLLAR_SEG[1], brass)
    collar.location = (INK_POS[0], INK_POS[1], COLLAR_Z)
    parts.append(collar)
    torus_parts["Collar"] = (collar, COLLAR_MAJOR)

    # --- parchment sheet ---
    parch = box_at("Parchment", (PARCH_CENTER[0], PARCH_CENTER[1],
                                 PARCH_SIZE[2] / 2.0),
                   PARCH_SIZE, PARCH_ROT, parch_mat)
    parts.append(parch)

    # --- ink strokes on the parchment ---
    for i, ((lx, ly), size) in enumerate(STROKES):
        wx, wy = parch_to_world(lx, ly)
        stroke = box_at("InkStroke_%d" % i,
                        (wx, wy, PARCH_TOP + size[2] / 2.0),
                        size, PARCH_ROT, ink)
        parts.append(stroke)

    # --- ink blot ---
    bx, by = parch_to_world(*BLOT_LOCAL)
    blot = tapered_cyl_z("InkBlot", PARCH_TOP, PARCH_TOP + 0.0015,
                         BLOT_R, BLOT_R * 0.8, 16, ink)
    blot.location = (bx, by, 0.0)
    parts.append(blot)

    # --- wax seal + raised emblem disc ---
    sx, sy = parch_to_world(*SEAL_LOCAL)
    seal = tapered_cyl_z("WaxSeal", SEAL_Z0, SEAL_Z1,
                         SEAL_R, SEAL_R, 24, wax)
    seal.location = (sx, sy, 0.0)
    parts.append(seal)
    seal_top = tapered_cyl_z("WaxSealTop", SEAL_TOP_Z0, SEAL_TOP_Z1,
                             SEAL_TOP_R, SEAL_TOP_R, 16, wax_dark)
    seal_top.location = (sx, sy, 0.0)
    parts.append(seal_top)

    # --- quill (local frame, winding checks before placement) ---
    quill_parts = []
    nib = tapered_cyl_y("QuillNib", NIB_Y0, NIB_Y1, NIB_R0, NIB_R1,
                        NIB_SIDES, ink)
    quill_parts.append(nib)
    shaft = tapered_cyl_y("QuillShaft", SHAFT_Y0, SHAFT_Y1,
                          SHAFT_R0, SHAFT_R1, SHAFT_SIDES, shaft_mat)
    quill_parts.append(shaft)
    vane = prism_xy("QuillVane", VANE_POINTS, VANE_Z0, VANE_Z1, feather)
    quill_parts.append(vane)

    for obj in parts + quill_parts:
        if obj.type == 'MESH':
            smart_uv_unwrap(obj)

    # Winding checks in LOCAL space (before the quill placement bake).
    lathe_flipped = {name: check_lathe_winding(o, prof, sides)
                     for name, (o, prof, sides) in lathe_parts.items()}
    print("QUILL_WINDING_LATHE:",
          {k: len(v) for k, v in lathe_flipped.items()})
    torus_flipped = {name: check_torus_winding(o, major_r)
                     for name, (o, major_r) in torus_parts.items()}
    print("QUILL_WINDING_TORUS:", torus_flipped)
    flipped = {}
    for o in parts + quill_parts:
        if o.type == 'MESH' and o.name not in lathe_parts \
                and o.name not in torus_parts:
            flipped[o.name] = check_winding(o)
    print("QUILL_WINDING_CENTROID:", flipped)

    # Bake the quill placement into its vertices.
    place_m = quill_place(nib)
    quill_place(shaft)
    quill_place(vane)
    parts.extend(quill_parts)

    # Measured gaps (no invented numbers).
    print("QUILL_GAP inkwell_r_max=%.3f neck_r=%.3f@z0.075 "
          "ink_surf_r=%.3f z=%.4f..%.4f neck_clearance=%.3f"
          % (max(r for r, _ in INK_PROFILE), 0.042, INK_SURF_R,
             INK_SURF_Z0, INK_SURF_Z1, 0.042 - INK_SURF_R))
    neck_r_collar = profile_r_at_z(INK_PROFILE, COLLAR_Z)
    print("QUILL_GAP collar_major=%.3f minor=%.3f z=%.3f "
          "collar_inner=%.3f neck_r@z%.3f=%.4f collar_embed=%.4f"
          % (COLLAR_MAJOR, COLLAR_MINOR, COLLAR_Z,
             COLLAR_MAJOR - COLLAR_MINOR, COLLAR_Z, neck_r_collar,
             neck_r_collar - (COLLAR_MAJOR - COLLAR_MINOR)))
    print("QUILL_GAP parchment_top=%.3f stroke_top=%.4f "
          "blot_top=%.4f seal_top=%.4f"
          % (PARCH_TOP, PARCH_TOP + 0.0015, PARCH_TOP + 0.0015,
             SEAL_Z1))
    print("QUILL_GAP nib_tip=(%.3f, %.3f, %.3f) parchment_top=%.3f "
          "tip_above=%.3f"
          % (NIB_WORLD.x, NIB_WORLD.y, NIB_WORLD.z, PARCH_TOP,
             NIB_WORLD.z - PARCH_TOP))
    feather_tip_local = Vector((0.0, 0.325, 0.0))
    feather_tip = place_m @ feather_tip_local
    print("QUILL_GAP feather_tip=(%.3f, %.3f, %.3f) "
          "tilt_rx=%.0f deg rot_rz=%.0f deg"
          % (feather_tip.x, feather_tip.y, feather_tip.z,
             QUILL_RX_DEG, QUILL_RZ_DEG))
    # Shaft clearance over the nearest ink stroke (stroke 2 centre).
    s2x, s2y = parch_to_world(*STROKES[1][0])
    print("QUILL_GAP stroke2_centre=(%.3f, %.3f) nib=(%.3f, %.3f)"
          % (s2x, s2y, NIB_WORLD.x, NIB_WORLD.y))

    # Camera: auto-fit, target fill 78%. 3/4 view from the front-right
    # so the inkwell neck, quill vane and parchment all read.
    cam = fit_camera_to_objects(parts, direction=(0.7, -0.7, 0.5),
                                lens=40.0, target_fill=0.78)
    setup_render(engine='BLENDER_EEVEE', res_x=1024, res_y=1024,
                 samples=64)

    render(os.path.join(ROOT, "renders",
                        "092-lowpoly-quill-inkwell.png"))
    bpy.ops.wm.save_as_mainfile(
        filepath=os.path.join(ROOT, "scenes",
                              "092-lowpoly-quill-inkwell.blend"))

    export_wireframe_segments(
        parts, cam, os.path.join("/tmp", "quill_wire.json"))

    counts = {o.name: poly_count(o) for o in parts if o.type == 'MESH'}
    total = total_poly_count(parts)
    tris = sum(1 for o in parts if o.type == 'MESH'
               for p in o.data.polygons if len(p.vertices) == 3)
    quads = sum(1 for o in parts if o.type == 'MESH'
                for p in o.data.polygons if len(p.vertices) == 4)
    ngons = sum(1 for o in parts if o.type == 'MESH'
                for p in o.data.polygons if len(p.vertices) > 4)
    print("QUILL_POLY total=%d tris=%d quads=%d ngons=%d"
          % (total, tris, quads, ngons))
    for name, c in counts.items():
        print("QUILL_POLY %s=%d" % (name, c))
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for o in parts:
        if o.type != 'MESH':
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            mins = Vector(map(min, mins, w))
            maxs = Vector(map(max, maxs, w))
    print("QUILL_SIZE: %.3f x %.3f x %.3f m" % (
        maxs.x - mins.x, maxs.y - mins.y, maxs.z - mins.z))

    note = os.path.join(ROOT, "scenes", "092-lowpoly-quill-inkwell.md")
    with open(note, "w", encoding="utf-8") as f:
        f.write("# 092 低模游戏道具：炼金羽毛笔与墨水瓶\n\n")
        f.write("低多边形游戏道具资产，平面着色（flat shading），干净拓扑。"
                "矮胖深色玻璃墨水瓶（车削）配黄铜瓶口环，瓶颈内可见黑色"
                "墨水面；羽毛笔（奶油色羽片 + 锥形笔杆 + 蘸墨笔尖）斜搭在"
                "羊皮纸上，纸面三道墨迹、一处墨点与一枚红色蜡封。"
                "接 047 炼金实验室场景的道具线。\n\n")
        f.write("## 结构\n\n")
        f.write("- 墨水瓶（Inkwell）：车削轮廓 %d 个断面、%d 段，最大半径 "
                "%.3f、高 0.082，瓶颈半径 0.042（z 0.075）；深色玻璃 "
                "（Alpha 0.55，dithered），中心在 (%.2f, %.2f)\n"
                % (len(INK_PROFILE), INK_SIDES,
                   max(r for r, _ in INK_PROFILE),
                   INK_POS[0], INK_POS[1]))
        f.write("- 墨水面（InkSurface）：黑色圆盘 r %.3f，z %.4f–%.4f，"
                "瓶颈内壁间隙 %.3f\n"
                % (INK_SURF_R, INK_SURF_Z0, INK_SURF_Z1,
                   0.042 - INK_SURF_R))
        f.write("- 瓶口环（Collar）：黄铜圆环，大半径 %.3f、小半径 %.3f，"
                "z %.3f，内缘 %.3f，比当地瓶颈半径 %.4f 小 %.4f"
                "（楔入瓶颈，轮廓插值实测）\n"
                % (COLLAR_MAJOR, COLLAR_MINOR, COLLAR_Z,
                   COLLAR_MAJOR - COLLAR_MINOR, neck_r_collar,
                   neck_r_collar - (COLLAR_MAJOR - COLLAR_MINOR)))
        f.write("- 羊皮纸（Parchment）：盒子 %.2f×%.2f×%.3f，绕 Z 轴转 "
                "15°，中心 (%.2f, %.2f)，顶面 z %.3f\n"
                % (PARCH_SIZE[0], PARCH_SIZE[1], PARCH_SIZE[2],
                   PARCH_CENTER[0], PARCH_CENTER[1], PARCH_TOP))
        f.write("- 墨迹（InkStroke_0–2）：3 条细盒子，长度 0.10/0.07/"
                "0.085、宽 0.006、高 0.0015，贴在纸面（顶 z %.4f），"
                "与纸同向转 15°\n" % (PARCH_TOP + 0.0015))
        f.write("- 墨点（InkBlot）：扁圆柱 r %.3f→%.3f，z %.3f–%.4f，"
                "在纸面局部坐标 (%.2f, %.2f)\n"
                % (BLOT_R, BLOT_R * 0.8, PARCH_TOP, PARCH_TOP + 0.0015,
                   BLOT_LOCAL[0], BLOT_LOCAL[1]))
        f.write("- 蜡封（WaxSeal）：红色圆盘 r %.3f，z %.3f–%.3f，"
                "顶部小凸盘 r %.3f（深红），z %.4f–%.4f；"
                "在纸面局部坐标 (%.2f, %.2f)\n"
                % (SEAL_R, SEAL_Z0, SEAL_Z1, SEAL_TOP_R,
                   SEAL_TOP_Z0, SEAL_TOP_Z1,
                   SEAL_LOCAL[0], SEAL_LOCAL[1]))
        f.write("- 羽毛笔（QuillNib / QuillShaft / QuillVane）：局部坐标"
                "沿 +Y（笔尖→羽梢）；笔尖锥体 r %.4f→%.4f、"
                "y %.3f–%.3f（蘸墨黑色）；笔杆锥体 r %.4f→%.4f、"
                "y %.3f–%.3f；羽片扁棱柱，叶形多边形 %d 个顶点、"
                "厚 0.002，y 0.10–0.325、最大半宽 0.030\n"
                % (NIB_R0, NIB_R1, NIB_Y0, NIB_Y1,
                   SHAFT_R0, SHAFT_R1, SHAFT_Y0, SHAFT_Y1,
                   len(VANE_POINTS)))
        f.write("- 羽毛笔摆放：局部先绕 X 轴 +%.0f°（羽梢抬起），再绕 Z 轴 "
                "%.0f°，平移到笔尖 (%.2f, %.2f, %.3f)；笔尖高出纸面 "
                "%.3f；羽梢世界坐标 (%.3f, %.3f, %.3f)\n"
                % (QUILL_RX_DEG, QUILL_RZ_DEG, NIB_WORLD.x,
                   NIB_WORLD.y, NIB_WORLD.z, NIB_WORLD.z - PARCH_TOP,
                   feather_tip.x, feather_tip.y, feather_tip.z))
        f.write("- 整体约 %.3f m 宽 × %.3f m 深 × %.3f m 高\n"
                % (maxs.x - mins.x, maxs.y - mins.y, maxs.z - mins.z))
        f.write("\n## 面数\n\n")
        f.write("- 总面数：%d（三角面 %d，四边面 %d，N-gon %d）\n"
                % (total, tris, quads, ngons))
        for name, c in counts.items():
            f.write("- %s：%d\n" % (name, c))
        f.write("\n## 绕向自检\n\n")
        f.write("车削件（Inkwell）用轮廓段法线检查；圆环件（Collar）用"
                "圆环管中心线法检查；其余凸部件（墨水面、羊皮纸、墨迹、"
                "墨点、蜡封、笔尖、笔杆、羽片）用质心法检查；"
                "羽毛笔三件的绕向检查在摆放烘焙前、局部坐标下进行。\n\n")
        for name, bad in lathe_flipped.items():
            f.write("- %s：轮廓段法线检查，内翻面 %d\n"
                    % (name, len(bad)))
        for name, n in torus_flipped.items():
            f.write("- %s：圆环管中心线检查，内翻面 %d\n" % (name, n))
        for name, n in flipped.items():
            f.write("- %s：内翻面 %d\n" % (name, n))
        f.write("\n## 实测间隙\n\n")
        f.write("- 墨水面 r %.3f，瓶颈内壁 r 0.042，间隙 %.3f\n"
                % (INK_SURF_R, 0.042 - INK_SURF_R))
        f.write("- 瓶口环内缘 %.3f，瓶颈半径 %.4f（z %.3f 轮廓插值），"
                "楔入 %.4f\n"
                % (COLLAR_MAJOR - COLLAR_MINOR, neck_r_collar, COLLAR_Z,
                   neck_r_collar - (COLLAR_MAJOR - COLLAR_MINOR)))
        f.write("- 笔尖高出纸面 %.3f；羽梢 (%.3f, %.3f, %.3f)\n"
                % (NIB_WORLD.z - PARCH_TOP, feather_tip.x,
                   feather_tip.y, feather_tip.z))
        f.write("- 墨迹顶 z %.4f、墨点顶 z %.4f、蜡封顶 z %.4f，"
                "均贴在纸面（%.3f）上\n"
                % (PARCH_TOP + 0.0015, PARCH_TOP + 0.0015, SEAL_Z1,
                   PARCH_TOP))
        f.write("\n## 材质\n\n")
        f.write("- Inkwell_Glass：墨水瓶深蓝玻璃（Alpha 0.55，dithered）\n")
        f.write("- Collar_Brass：瓶口环黄铜（metallic 0.8，roughness 0.35）\n")
        f.write("- Ink_Black：墨水面 / 笔尖 / 墨迹 / 墨点近黑\n")
        f.write("- Feather_Cream：羽片奶油白（roughness 0.8）\n")
        f.write("- Shaft_Tan：笔杆浅褐（roughness 0.7）\n")
        f.write("- Parchment：羊皮纸浅黄（roughness 0.9）\n")
        f.write("- Wax_Red / Wax_DarkRed：蜡封红色 / 顶部深红\n\n")
        f.write("## 渲染\n\n")
        f.write("- Blender 5.3 / Eevee，1024x1024，三点式影棚灯光，40mm 镜头\n")
        f.write("- 相机自动取景（fit_camera_to_objects，目标填充 78%，"
                "方向 (0.7, -0.7, 0.5) 侧前方 3/4 视角；墨水瓶瓶颈、"
                "羽毛笔羽片与羊皮纸均可见）\n")
        f.write("- 线框图：同角度，美观渲染 + 真实投影边线叠加（可见边判定）\n")
    print("NOTE_WRITTEN:", note)


if __name__ == "__main__":
    main()
