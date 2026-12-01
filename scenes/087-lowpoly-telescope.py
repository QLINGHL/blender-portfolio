# -*- coding: utf-8 -*-
"""087 低模游戏道具：炼金望远镜（Alchemy Telescope）
Low-poly game alchemy telescope: a brass telescope tube (lathe,
objective bell + eyepiece) tilted 30 deg on a pivot axle, held by a
brass yoke on a central column, standing on a three-legged wooden
tripod. Objective lens is pale-blue glass, two knurled focus rings
and two decorative bands around the tube, adjustment knob on the
column. Game-asset standard, flat shading.
Overall ~0.53 m wide x ~0.62 m deep x ~1.02 m tall.
Eevee beauty + wireframe renders, .blend + note.
Run: blender --background --python 087-lowpoly-telescope.py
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


def make_glass(name, color, alpha=0.35):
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
# Pivot centre (tube centre) and tube tilt: 30 deg elevation, tube
# axis pointing toward -Y (camera side) and up.
PIVOT = Vector((0.0, 0.0, 0.80))
TILT_DEG = 60.0  # rotation about X: local +Z -> (0, -sin60, cos60)
TUBE_DIR = Vector((0.0, -math.sin(math.radians(TILT_DEG)),
                   math.cos(math.radians(TILT_DEG))))
# Main tube lathe profile (radius, local z), z=0 at the pivot.
# Eyepiece end at local z -0.23, objective rim at +0.31.
TUBE_PROFILE = [
    (0.032, -0.230), (0.032, 0.180),
    (0.042, 0.200), (0.042, 0.240),
    (0.055, 0.260), (0.058, 0.290), (0.058, 0.310),
]
TUBE_SIDES = 32
# Objective lens: thin glass disc just inside the bell rim.
LENS_R = 0.0565
LENS_Z0, LENS_Z1 = 0.296, 0.302
LENS_SIDES = 24
# Eyepiece tube + cup (local z, brass / dark brass).
EYE_R = 0.018
EYE_Z0, EYE_Z1 = -0.310, -0.220
EYE_SIDES = 16
CUP_PROFILE = [(0.018, -0.335), (0.030, -0.315), (0.030, -0.310)]
CUP_SIDES = 16
# Focus rings: torus around the tube (local z stations).
FOCUS_Z = (0.05, 0.14)
FOCUS_MAJOR = 0.034   # tube r 0.032 + 0.002
FOCUS_MINOR = 0.007
FOCUS_SEG = (24, 8)
# Decorative bands: thin cylinders around the tube.
# 091 fix: Band_1 sits on the bell flare (local z 0.22, wall r 0.042),
# so its radius is 0.044 to protrude 0.002; Band_0 stays 0.034 on the
# main tube (wall r 0.032, protrudes 0.002). Before the fix both were
# 0.034 and Band_1 was buried 0.008 inside the flare (088 defect 1).
BAND_Z = (-0.10, 0.22)
BAND_R = (0.034, 0.044)
BAND_HALF = 0.004
BAND_SIDES = 32
# Objective rim ring: torus at the bell mouth.
RIM_Z = 0.305
RIM_MAJOR = 0.056
RIM_MINOR = 0.006
RIM_SEG = (32, 8)
# Pivot axle along X through the tube centre, + end knobs.
AXLE_R = 0.014
AXLE_HALF = 0.110
KNOB_R = 0.022
KNOB_HALF = 0.006
KNOB_X = 0.116
# Yoke arms: from column top to the pivot, at x = +/-0.045.
# 091 fix: arms moved in from +/-0.085 so the arm inner face
# (x 0.032) touches the column (r 0.032) and embeds 0.010 into the
# column collar (outer r 0.042); before the fix the arms hung on the
# pivot axle only, 0.030 clear of the collar (088 defect 2).
YOKE_X = 0.045
YOKE_Z0, YOKE_Z1 = 0.68, 0.80
YOKE_R = 0.013
YOKE_SIDES = 12
# Central column + collar + hub.
COL_R = 0.032
COL_Z0, COL_Z1 = 0.52, 0.70
COL_SIDES = 20
COLLAR_Z = 0.70
COLLAR_MAJOR = 0.034
COLLAR_MINOR = 0.008
HUB_R = 0.055
HUB_Z0, HUB_Z1 = 0.50, 0.56
HUB_SIDES = 20
# Tripod legs x3: hub edge (r 0.05, z 0.52) -> foot (r 0.24, z 0.012).
# Angles 90/210/330 deg: front (-Y) stays open for the camera.
LEG_ANGLES = (90.0, 210.0, 330.0)
LEG_TOP_R = 0.050
LEG_TOP_Z = 0.52
LEG_FOOT_R = 0.240
LEG_FOOT_Z = 0.012
LEG_R_TOP, LEG_R_FOOT = 0.016, 0.011
LEG_SIDES = 10
FOOT_R = 0.026
FOOT_H = 0.012
LEG_COLLAR_R = 0.019
LEG_COLLAR_LEN = 0.030
# Adjustment knob on the column side (+X).
KNOB2_X0, KNOB2_X1 = 0.032, 0.082
KNOB2_Z = 0.62
KNOB2_R = 0.012
KNOB2_DISC_R = 0.020
KNOB2_DISC_X = 0.086
KNOB2_DISC_HALF = 0.005


def tube_point(local_z):
    """World position of a point on the tube axis at local z."""
    return PIVOT + TUBE_DIR * local_z


def tube_orient(obj, local_z):
    """Place a Z-axis part (torus / cylinder) on the tube axis."""
    obj.location = tube_point(local_z)
    obj.rotation_euler = (math.radians(TILT_DEG), 0.0, 0.0)


def main():
    clear_scene()
    make_world_gradient()
    add_ground()
    studio_lights(target=(0, 0, 0.55))

    brass = solid_material("Tube_Brass", (0.85, 0.62, 0.15),
                           metallic=0.8, roughness=0.35)
    dark_brass = solid_material("Dark_Brass", (0.55, 0.40, 0.15),
                                metallic=0.7, roughness=0.35)
    wood = solid_material("Tripod_Wood", (0.25, 0.15, 0.08),
                          metallic=0.0, roughness=0.8)
    wood_dark = solid_material("Foot_WoodDark", (0.16, 0.10, 0.05),
                               metallic=0.0, roughness=0.85)
    glass = make_glass("Lens_Glass", (0.65, 0.80, 0.88), alpha=0.45)

    parts = []
    lathe_parts = {}
    torus_parts = {}

    # --- main tube (lathe, tilted 30 deg) ---
    tube = lathe_z("Tube", TUBE_PROFILE, TUBE_SIDES, brass,
                   z_base=0.0, cap_bottom=True, cap_top=False)
    tube.location = PIVOT
    tube.rotation_euler = (math.radians(TILT_DEG), 0.0, 0.0)
    parts.append(tube)
    lathe_parts["Tube"] = (tube, TUBE_PROFILE, TUBE_SIDES)

    # --- objective lens (glass disc inside the bell) ---
    lens = tapered_cyl_z("ObjectiveLens", LENS_Z0, LENS_Z1,
                         LENS_R, LENS_R, LENS_SIDES, glass)
    # Mesh local z is already LENS_Z0..LENS_Z1: place the object
    # origin at the pivot (tube_point(0)) and rotate only.
    tube_orient(lens, 0.0)
    parts.append(lens)

    # --- eyepiece tube + cup ---
    eye = tapered_cyl_z("EyepieceTube", EYE_Z0, EYE_Z1,
                        EYE_R, EYE_R, EYE_SIDES, dark_brass)
    eye.location = PIVOT
    eye.rotation_euler = (math.radians(TILT_DEG), 0.0, 0.0)
    parts.append(eye)
    cup = lathe_z("Eyecup", CUP_PROFILE, CUP_SIDES, dark_brass,
                  z_base=0.0, cap_bottom=False, cap_top=False)
    cup.location = PIVOT
    cup.rotation_euler = (math.radians(TILT_DEG), 0.0, 0.0)
    parts.append(cup)
    lathe_parts["Eyecup"] = (cup, CUP_PROFILE, CUP_SIDES)

    # --- focus rings (torus) ---
    for i, z in enumerate(FOCUS_Z):
        ring = torus_z("FocusRing_%d" % i, FOCUS_MAJOR, FOCUS_MINOR,
                       FOCUS_SEG[0], FOCUS_SEG[1], dark_brass)
        tube_orient(ring, z)
        parts.append(ring)
        torus_parts["FocusRing_%d" % i] = (ring, FOCUS_MAJOR)

    # --- decorative bands ---
    for i, z in enumerate(BAND_Z):
        band = tapered_cyl_z("Band_%d" % i, z - BAND_HALF, z + BAND_HALF,
                             BAND_R[i], BAND_R[i], BAND_SIDES, dark_brass)
        band.location = PIVOT
        band.rotation_euler = (math.radians(TILT_DEG), 0.0, 0.0)
        parts.append(band)

    # --- objective rim ring (torus) ---
    rim = torus_z("ObjectiveRim", RIM_MAJOR, RIM_MINOR,
                  RIM_SEG[0], RIM_SEG[1], brass)
    tube_orient(rim, RIM_Z)
    parts.append(rim)
    torus_parts["ObjectiveRim"] = (rim, RIM_MAJOR)

    # --- pivot axle (X) + end knobs ---
    axle = cyl_between("PivotAxle", (-AXLE_HALF, 0, PIVOT.z),
                       (AXLE_HALF, 0, PIVOT.z), AXLE_R, AXLE_R,
                       16, dark_brass)
    parts.append(axle)
    for s in (-1, 1):
        knob = cyl_between("AxleKnob_%s" % ("L" if s < 0 else "R"),
                           (s * KNOB_X - KNOB_HALF, 0, PIVOT.z),
                           (s * KNOB_X + KNOB_HALF, 0, PIVOT.z),
                           KNOB_R, KNOB_R, 16, brass)
        parts.append(knob)

    # --- yoke arms (column top -> pivot) ---
    for s in (-1, 1):
        arm = cyl_between("YokeArm_%s" % ("L" if s < 0 else "R"),
                          (s * YOKE_X, 0, YOKE_Z0),
                          (s * YOKE_X, 0, YOKE_Z1),
                          YOKE_R, YOKE_R, YOKE_SIDES, brass)
        parts.append(arm)

    # --- central column + collar + hub ---
    column = tapered_cyl_z("Column", COL_Z0, COL_Z1, COL_R, COL_R,
                           COL_SIDES, dark_brass)
    parts.append(column)
    collar = torus_z("ColumnCollar", COLLAR_MAJOR, COLLAR_MINOR, 24, 8,
                     brass)
    collar.location = (0, 0, COLLAR_Z)
    parts.append(collar)
    torus_parts["ColumnCollar"] = (collar, COLLAR_MAJOR)
    hub = tapered_cyl_z("Hub", HUB_Z0, HUB_Z1, HUB_R, HUB_R,
                        HUB_SIDES, dark_brass)
    parts.append(hub)

    # --- tripod legs + feet + leg collars ---
    for i, ang_deg in enumerate(LEG_ANGLES):
        a = math.radians(ang_deg)
        ux, uy = math.cos(a), math.sin(a)
        top = (ux * LEG_TOP_R, uy * LEG_TOP_R, LEG_TOP_Z)
        foot = (ux * LEG_FOOT_R, uy * LEG_FOOT_R, LEG_FOOT_Z)
        leg = cyl_between("Leg_%d" % i, top, foot,
                          LEG_R_TOP, LEG_R_FOOT, LEG_SIDES, wood)
        parts.append(leg)
        # brass collar near the leg top (first 0.03 m of the leg)
        d = Vector(foot) - Vector(top)
        c0 = Vector(top)
        c1 = Vector(top) + d.normalized() * LEG_COLLAR_LEN
        col = cyl_between("LegCollar_%d" % i, tuple(c0), tuple(c1),
                          LEG_COLLAR_R, LEG_COLLAR_R - 0.001, 10,
                          dark_brass)
        parts.append(col)
        # foot pad: flat disc on the ground at the foot point
        pad = tapered_cyl_z("FootPad_%d" % i, 0.0, FOOT_H,
                            FOOT_R, FOOT_R, 16, wood_dark)
        pad.location = (ux * LEG_FOOT_R, uy * LEG_FOOT_R, 0.0)
        parts.append(pad)

    # --- adjustment knob on the column side (+X) ---
    kshaft = cyl_between("AdjustShaft", (KNOB2_X0, 0, KNOB2_Z),
                         (KNOB2_X1, 0, KNOB2_Z), KNOB2_R, KNOB2_R,
                         12, dark_brass)
    parts.append(kshaft)
    kdisc = cyl_between("AdjustDisc",
                        (KNOB2_DISC_X - KNOB2_DISC_HALF, 0, KNOB2_Z),
                        (KNOB2_DISC_X + KNOB2_DISC_HALF, 0, KNOB2_Z),
                        KNOB2_DISC_R, KNOB2_DISC_R, 20, brass)
    parts.append(kdisc)

    for obj in parts:
        if obj.type == 'MESH':
            smart_uv_unwrap(obj)

    # Winding checks.
    lathe_flipped = {name: check_lathe_winding(o, prof, sides)
                     for name, (o, prof, sides) in lathe_parts.items()}
    print("TELESCOPE_WINDING_LATHE:",
          {k: len(v) for k, v in lathe_flipped.items()})
    torus_flipped = {name: check_torus_winding(o, major_r)
                     for name, (o, major_r) in torus_parts.items()}
    print("TELESCOPE_WINDING_TORUS:", torus_flipped)
    flipped = {}
    for o in parts:
        if o.type == 'MESH' and o.name not in lathe_parts \
                and o.name not in torus_parts:
            flipped[o.name] = check_winding(o)
    print("TELESCOPE_WINDING_CENTROID:", flipped)

    # Measured gaps (no invented numbers).
    # 1. tube ends: objective rim vs eyecup tip along the axis
    tube_len = TUBE_PROFILE[-1][1] - TUBE_PROFILE[0][1]
    print("TELESCOPE_GAP tube_local_z=%.3f..%.3f len=%.3f "
          "tilt=%.0f deg elev=%.0f deg"
          % (TUBE_PROFILE[0][1], TUBE_PROFILE[-1][1], tube_len,
             TILT_DEG, 90.0 - TILT_DEG))
    print("TELESCOPE_GAP objective_end=%s eyepiece_end=%s"
          % (tuple(round(v, 3) for v in tube_point(0.310)),
             tuple(round(v, 3) for v in tube_point(-0.335))))
    # 2. lens vs bell: lens radius vs bell inner radius
    print("TELESCOPE_GAP lens_r=%.4f bell_r=%.3f overlap=%.4f "
          "(lens sits snug inside the bell)"
          % (LENS_R, TUBE_PROFILE[-1][0],
             TUBE_PROFILE[-1][0] - LENS_R))
    print("TELESCOPE_GAP lens_z=%.3f..%.3f bell_rim_z=%.3f "
          "recess=%.3f"
          % (LENS_Z0, LENS_Z1, TUBE_PROFILE[-1][1],
             TUBE_PROFILE[-1][1] - LENS_Z1))
    # 3. eyepiece tube insertion into the main tube back
    print("TELESCOPE_GAP eyepiece_z=%.3f..%.3f tube_back_z=%.3f "
          "insert_overlap=%.3f"
          % (EYE_Z0, EYE_Z1, TUBE_PROFILE[0][1],
             EYE_Z1 - TUBE_PROFILE[0][1]))
    # 4. focus rings vs tube wall at their stations
    print("TELESCOPE_GAP focus_major=%.3f minor=%.3f tube_r=0.032 "
          "protrusion=%.3f (major+minor-tube_r)"
          % (FOCUS_MAJOR, FOCUS_MINOR,
             FOCUS_MAJOR + FOCUS_MINOR - 0.032))
    # 5. axle vs tube: axle passes through the tube centre
    print("TELESCOPE_GAP axle_r=%.3f tube_r_at_pivot=0.032 "
          "axle_embedded=%.3f axle_half=%.3f yoke_x=%.3f "
          "axle_end_clearance=%.3f"
          % (AXLE_R, 0.032 - AXLE_R, AXLE_HALF, YOKE_X,
             AXLE_HALF - YOKE_X))
    # 6. tripod: leg spread + foot pads on the ground
    leg_len = math.sqrt((LEG_FOOT_R - LEG_TOP_R) ** 2
                        + (LEG_TOP_Z - LEG_FOOT_Z) ** 2)
    print("TELESCOPE_GAP legs=%d spread_r=%.3f foot_pad_z=0..%.3f "
          "leg_len=%.3f leg_splay_deg=%.1f"
          % (len(LEG_ANGLES), LEG_FOOT_R, FOOT_H, leg_len,
             math.degrees(math.atan2(LEG_FOOT_R - LEG_TOP_R,
                                     LEG_TOP_Z - LEG_FOOT_Z))))
    # 7. column / hub / yoke stack
    print("TELESCOPE_GAP hub_z=%.2f..%.2f col_z=%.2f..%.2f "
          "yoke_z=%.2f..%.2f pivot_z=%.2f"
          % (HUB_Z0, HUB_Z1, COL_Z0, COL_Z1,
             YOKE_Z0, YOKE_Z1, PIVOT.z))

    # Camera: auto-fit, target fill 78%. Side-front 3/4 view: the tube
    # points at -Y, so a straight (0,-1,0.45) front view foreshortens
    # it to a circle and hides the eyepiece / focus rings / bands
    # (v1); (0.8,-0.6,0.45) shows the full tube profile.
    cam = fit_camera_to_objects(parts, direction=(0.8, -0.6, 0.45),
                                lens=40.0, target_fill=0.78)
    setup_render(engine='BLENDER_EEVEE', res_x=1024, res_y=1024,
                 samples=64)

    render(os.path.join(ROOT, "renders",
                        "087-lowpoly-telescope.png"))
    bpy.ops.wm.save_as_mainfile(
        filepath=os.path.join(ROOT, "scenes",
                              "087-lowpoly-telescope.blend"))

    export_wireframe_segments(
        parts, cam, os.path.join("/tmp", "telescope_wire.json"))

    counts = {o.name: poly_count(o) for o in parts if o.type == 'MESH'}
    total = total_poly_count(parts)
    tris = sum(1 for o in parts if o.type == 'MESH'
               for p in o.data.polygons if len(p.vertices) == 3)
    quads = sum(1 for o in parts if o.type == 'MESH'
                for p in o.data.polygons if len(p.vertices) == 4)
    ngons = sum(1 for o in parts if o.type == 'MESH'
                for p in o.data.polygons if len(p.vertices) > 4)
    print("TELESCOPE_POLY total=%d tris=%d quads=%d ngons=%d"
          % (total, tris, quads, ngons))
    for name, c in counts.items():
        print("TELESCOPE_POLY %s=%d" % (name, c))
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for o in parts:
        if o.type != 'MESH':
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            mins = Vector(map(min, mins, w))
            maxs = Vector(map(max, maxs, w))
    print("TELESCOPE_SIZE: %.3f x %.3f x %.3f m" % (
        maxs.x - mins.x, maxs.y - mins.y, maxs.z - mins.z))

    note = os.path.join(ROOT, "scenes", "087-lowpoly-telescope.md")
    with open(note, "w", encoding="utf-8") as f:
        f.write("# 087 低模游戏道具：炼金望远镜\n\n")
        f.write("低多边形游戏道具资产，平面着色（flat shading），干净拓扑。"
                "黄铜镜筒（车削：主筒 + 喇叭形物镜罩）在枢轴上倾斜 30°，"
                "物镜为淡蓝半透明玻璃，筒身两枚调焦环 + 两条装饰带；"
                "镜筒由黄铜叉架（yoke）夹持，叉架立在中央立柱上，立柱"
                "下接三脚木质三脚架。接 047 炼金实验室场景的道具线。\n\n")
        f.write("## 结构\n\n")
        f.write("- 镜筒（Tube）：车削轮廓 %d 个断面、%d 段；局部 z "
                "%.3f–%.3f（z=0 为枢轴中心），主筒 r 0.032，物镜罩"
                "张至 r 0.058；整体绕 X 轴转 %.0f°，仰角 30° 朝 -Y\n"
                % (len(TUBE_PROFILE), TUBE_SIDES,
                   TUBE_PROFILE[0][1], TUBE_PROFILE[-1][1], TILT_DEG))
        f.write("- 物镜（ObjectiveLens）：玻璃圆盘 r %.4f、%d 段，"
                "局部 z %.3f–%.3f，嵌进物镜罩内（罩内径 r 0.058，"
                "重叠 %.4f），顶面比罩口低 %.3f\n"
                % (LENS_R, LENS_SIDES, LENS_Z0, LENS_Z1,
                   TUBE_PROFILE[-1][0] - LENS_R,
                   TUBE_PROFILE[-1][1] - LENS_Z1))
        f.write("- 目镜筒（EyepieceTube）：圆柱 r %.3f、%d 段，局部 z "
                "%.3f–%.3f，插进镜筒尾部 %.3f\n"
                % (EYE_R, EYE_SIDES, EYE_Z0, EYE_Z1,
                   EYE_Z1 - TUBE_PROFILE[0][1]))
        f.write("- 目镜罩（Eyecup）：车削喇叭，r 0.018→0.030，局部 z "
                "%.3f–%.3f\n" % (CUP_PROFILE[0][1], CUP_PROFILE[-1][1]))
        f.write("- 调焦环 ×2（FocusRing_0/1）：圆环，大半径 %.3f、"
                "小半径 %.3f，局部 z %.2f / %.2f，探出筒壁 %.3f\n"
                % (FOCUS_MAJOR, FOCUS_MINOR, FOCUS_Z[0], FOCUS_Z[1],
                   FOCUS_MAJOR + FOCUS_MINOR - 0.032))
        f.write("- 装饰带 ×2（Band_0/1）：圆柱，Band_0 r %.3f、"
                "Band_1 r %.3f、厚 %.3f，局部 z %.2f / %.2f\n"
                % (BAND_R[0], BAND_R[1], BAND_HALF * 2,
                   BAND_Z[0], BAND_Z[1]))
        f.write("- 物镜口环（ObjectiveRim）：圆环，大半径 %.3f、"
                "小半径 %.3f，局部 z %.3f\n"
                % (RIM_MAJOR, RIM_MINOR, RIM_Z))
        f.write("- 枢轴（PivotAxle）：沿 X 轴圆柱 r %.3f、半长 %.3f，"
                "穿过镜筒中心（枢轴 z %.2f）；两端旋钮 r %.3f，"
                "x ±%.3f，超出叉架 %.3f\n"
                % (AXLE_R, AXLE_HALF, PIVOT.z, KNOB_R, KNOB_X,
                   AXLE_HALF - YOKE_X))
        f.write("- 叉架臂 ×2（YokeArm_L/R）：圆柱 r %.3f，x ±%.3f，"
                "z %.2f–%.2f\n" % (YOKE_R, YOKE_X, YOKE_Z0, YOKE_Z1))
        f.write("- 立柱（Column）：圆柱 r %.3f，z %.2f–%.2f；"
                "柱顶环（ColumnCollar）圆环大半径 %.3f、小半径 %.3f，"
                "z %.2f；轮毂（Hub）圆柱 r %.3f，z %.2f–%.2f\n"
                % (COL_R, COL_Z0, COL_Z1, COLLAR_MAJOR, COLLAR_MINOR,
                   COLLAR_Z, HUB_R, HUB_Z0, HUB_Z1))
        f.write("- 三脚架 ×3（Leg_0/1/2）：锥形圆柱 r %.3f→%.3f，"
                "从轮毂边（r %.3f、z %.2f）斜撑到地面（r %.3f、"
                "z %.3f），腿长 %.3f、外张角 %.1f°；腿根黄铜箍 "
                "r %.3f、长 %.3f；脚垫圆盘 r %.3f、厚 %.3f，"
                "z 0 落地；三腿方位 90°/210°/330°，正前方（-Y）"
                "留空不挡镜头\n"
                % (LEG_R_TOP, LEG_R_FOOT, LEG_TOP_R, LEG_TOP_Z,
                   LEG_FOOT_R, LEG_FOOT_Z, leg_len,
                   math.degrees(math.atan2(LEG_FOOT_R - LEG_TOP_R,
                                           LEG_TOP_Z - LEG_FOOT_Z)),
                   LEG_COLLAR_R, LEG_COLLAR_LEN, FOOT_R, FOOT_H))
        f.write("- 调节旋钮（AdjustShaft/AdjustDisc）：立柱 +X 侧，"
                "轴 r %.3f、x %.3f–%.3f，圆盘 r %.3f、z %.2f\n"
                % (KNOB2_R, KNOB2_X0, KNOB2_X1, KNOB2_DISC_R, KNOB2_Z))
        obj_end = tube_point(0.310)
        eye_end = tube_point(-0.335)
        f.write("- 物镜端世界坐标 (%.3f, %.3f, %.3f)，目镜罩端 "
                "(%.3f, %.3f, %.3f)\n"
                % (obj_end.x, obj_end.y, obj_end.z,
                   eye_end.x, eye_end.y, eye_end.z))
        f.write("- 整体约 %.3f m 宽 × %.3f m 深 × %.3f m 高\n"
                % (maxs.x - mins.x, maxs.y - mins.y, maxs.z - mins.z))
        f.write("\n## 面数\n\n")
        f.write("- 总面数：%d（三角面 %d，四边面 %d，N-gon %d）\n"
                % (total, tris, quads, ngons))
        for name, c in counts.items():
            f.write("- %s：%d\n" % (name, c))
        f.write("\n## 绕向自检\n\n")
        f.write("车削件（Tube / Eyecup）用轮廓段法线检查；圆环件"
                "（FocusRing_0/1、ObjectiveRim、ColumnCollar）用圆环"
                "管中心线法检查（法线须背离管中心圆）；其余凸部件"
                "（物镜、目镜筒、装饰带、枢轴、旋钮、叉架臂、立柱、"
                "轮毂、腿、腿箍、脚垫、调节旋钮）用质心法检查。\n\n")
        for name, bad in lathe_flipped.items():
            f.write("- %s：轮廓段法线检查，内翻面 %d\n"
                    % (name, len(bad)))
        for name, n in torus_flipped.items():
            f.write("- %s：圆环管中心线检查，内翻面 %d\n" % (name, n))
        for name, n in flipped.items():
            f.write("- %s：内翻面 %d\n" % (name, n))
        f.write("\n## 实测间隙\n\n")
        f.write("- 镜筒局部 z %.3f–%.3f、长 %.3f，绕 X 轴转 %.0f°"
                "（仰角 30° 朝 -Y）\n"
                % (TUBE_PROFILE[0][1], TUBE_PROFILE[-1][1], tube_len,
                   TILT_DEG))
        f.write("- 物镜 r %.4f 与物镜罩 r 0.058 重叠 %.4f（嵌合），"
                "顶面比罩口低 %.3f\n"
                % (LENS_R, TUBE_PROFILE[-1][0] - LENS_R,
                   TUBE_PROFILE[-1][1] - LENS_Z1))
        f.write("- 目镜筒插进镜筒尾部 %.3f\n"
                % (EYE_Z1 - TUBE_PROFILE[0][1]))
        f.write("- 调焦环探出筒壁 %.3f\n"
                % (FOCUS_MAJOR + FOCUS_MINOR - 0.032))
        f.write("- 枢轴 r %.3f 穿过镜筒中心（筒 r 0.032），埋入 "
                "%.3f；轴端超出叉架 %.3f\n"
                % (AXLE_R, 0.032 - AXLE_R, AXLE_HALF - YOKE_X))
        f.write("- 三脚架 %d 条腿，展开半径 %.3f，脚垫 z 0–%.3f "
                "落地，腿长 %.3f、外张角 %.1f°\n"
                % (len(LEG_ANGLES), LEG_FOOT_R, FOOT_H, leg_len,
                   math.degrees(math.atan2(LEG_FOOT_R - LEG_TOP_R,
                                           LEG_TOP_Z - LEG_FOOT_Z))))
        f.write("- 轮毂 z %.2f–%.2f，立柱 z %.2f–%.2f，叉架臂 z "
                "%.2f–%.2f，枢轴 z %.2f\n"
                % (HUB_Z0, HUB_Z1, COL_Z0, COL_Z1,
                   YOKE_Z0, YOKE_Z1, PIVOT.z))
        f.write("\n## 材质\n\n")
        f.write("- Tube_Brass：镜筒 / 物镜口环 / 叉架臂 / 柱顶环 / "
                "轴端旋钮 / 调节圆盘金色（metallic 0.8，roughness 0.35）\n")
        f.write("- Dark_Brass：目镜筒 / 目镜罩 / 调焦环 / 装饰带 / "
                "枢轴 / 立柱 / 轮毂 / 腿箍 / 调节轴深金色"
                "（metallic 0.7，roughness 0.35）\n")
        f.write("- Tripod_Wood：三条腿深棕木质（roughness 0.8）\n")
        f.write("- Foot_WoodDark：脚垫更深木色（roughness 0.85）\n")
        f.write("- Lens_Glass：物镜淡蓝半透明玻璃（Alpha 0.45，dithered）\n\n")
        f.write("## 渲染\n\n")
        f.write("- Blender 5.3 / Eevee，1024x1024，三点式影棚灯光，40mm 镜头\n")
        f.write("- 相机自动取景（fit_camera_to_objects，目标填充 78%，"
                "方向 (0.8, -0.6, 0.45) 侧前方 3/4 视角；镜筒朝 -Y，"
                "正前方 (0, -1, 0.45) 会把镜筒压成一个圆、目镜与调焦环"
                "全被挡住，v1 已验证）\n")
        f.write("- 线框图：同角度，美观渲染 + 真实投影边线叠加（可见边判定）\n")
    print("NOTE_WRITTEN:", note)


if __name__ == "__main__":
    main()
