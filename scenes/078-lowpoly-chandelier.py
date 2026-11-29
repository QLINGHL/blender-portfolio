# -*- coding: utf-8 -*-
"""078 低模游戏道具：炼金水晶吊灯（Alchemy Crystal Chandelier）
Low-poly game alchemy chandelier: a brass hanging ring + 4-link chain
descend to a lathed brass stem; a shallow brass drip tray (the candle
holder base) sits mid-stem, four S-curved arms rise from the stem and
end in candle cups with ivory candles, wicks and teardrop flames; five
faceted crystals hang below — one large central pendant under the tray
and four small ones from the tray rim between the arms. A brass finial
ball caps the stem bottom.
Game-asset standard, flat shading.
Overall ~0.42 m wide x ~0.88 m tall x ~0.42 m deep.
Eevee beauty + wireframe renders, .blend + note.
Run: blender --background --python 078-lowpoly-chandelier.py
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


def box_local(name, size, mat):
    """Box centered on its own origin (safe to rotate/place via
    location + rotation_euler). Outward winding."""
    sx, sy, sz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    verts = [
        (-sx, -sy, -sz), (sx, -sy, -sz),
        (sx, sy, -sz), (-sx, sy, -sz),
        (-sx, -sy, sz), (sx, -sy, sz),
        (sx, sy, sz), (-sx, sy, sz),
    ]
    faces = [
        (0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
        (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
    ]
    return mesh_from_data(name, verts, faces, mat)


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


def lathe_z(name, profile, sides, mat, z_base=0.0, cap_bottom=True):
    """Surface of revolution around Z from a bottom-to-top profile of
    (radius, z) points (z relative to z_base). Optional fan cap at the
    bottom. Winding is correct for any profile direction (verified
    075: normal = (dz, -dr) per segment)."""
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
    return mesh_from_data(name, verts, faces, mat)


def cylinder_between(name, p0, p1, r, sides, mat):
    """Straight tube (with end caps) between two points."""
    p0 = Vector(p0)
    p1 = Vector(p1)
    d = (p1 - p0).normalized()
    ref = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
    u = d.cross(ref).normalized()
    v = d.cross(u)
    verts = []
    for p in (p0, p1):
        for i in range(sides):
            ang = 2.0 * math.pi * i / sides
            verts.append(tuple(p + r * (math.cos(ang) * u
                                        + math.sin(ang) * v)))
    faces = []
    for i in range(sides):
        j = (i + 1) % sides
        faces.append((i, j, sides + j, sides + i))
    c0 = len(verts)
    verts.append(tuple(p0))
    c1 = len(verts)
    verts.append(tuple(p1))
    for i in range(sides):
        j = (i + 1) % sides
        faces.append((c0, j, i))
        faces.append((c1, sides + i, sides + j))
    return mesh_from_data(name, verts, faces, mat)


def bipyramid(name, center, radius, half_len, sides, mat):
    """Faceted crystal: hexagonal bipyramid, top/bottom apex + ring.
    Top faces (T, R_i, R_{i+1}) and bottom faces (B, R_{i+1}, R_i)
    give outward normals (cross-product verified)."""
    cx, cy, cz = center
    verts = [(cx, cy, cz + half_len), (cx, cy, cz - half_len)]
    for i in range(sides):
        ang = 2.0 * math.pi * i / sides
        verts.append((cx + radius * math.cos(ang),
                      cy + radius * math.sin(ang), cz))
    faces = []
    for i in range(sides):
        j = (i + 1) % sides
        faces.append((0, 2 + i, 2 + j))       # top cone
        faces.append((1, 2 + j, 2 + i))       # bottom cone
    return mesh_from_data(name, verts, faces, mat)


def torus(name, major, minor, major_seg, minor_seg, location,
          rotation, mat):
    """Torus primitive (Blender generates correct outward winding).
    Default torus lies in the XY plane; rotation is Euler radians."""
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major, minor_radius=minor,
        major_segments=major_seg, minor_segments=minor_seg,
        location=location, rotation=rotation)
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(mat)
    flat_shade(obj)
    return obj


def glow_material(name, color, strength=0.7, mix_fac=0.55, roughness=0.35):
    """Principled base color + an Emission node mixed in, for glowing
    flames."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (*color, 1.0)
    emit.inputs["Strength"].default_value = strength
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = mix_fac
    out = nt.nodes["Material Output"]
    nt.links.new(bsdf.outputs["BSDF"], mix.inputs[1])
    nt.links.new(emit.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def make_glass(name, color, alpha=0.45):
    """Stylized glass: Principled BSDF with alpha + dithered
    transparency (059/068)."""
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
    """Centroid check: count faces whose normal points inward."""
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


def check_torus_winding(obj, major_radius):
    """Winding check for a torus in local space: expected normal is
    the direction from the nearest point on the torus centre circle
    to the face centre. (Centroid check misfires on a torus: faces
    on the hole side point toward the object centre.)"""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    flipped = 0
    for f in bm.faces:
        c = f.calc_center_median()
        theta = math.atan2(c.y, c.x)
        nearest = Vector((major_radius * math.cos(theta),
                          major_radius * math.sin(theta), 0.0))
        exp = (c - nearest)
        if exp.length < 1e-9:
            continue
        if f.normal.normalized().dot(exp.normalized()) < -0.001:
            flipped += 1
    bm.free()
    return flipped


# --- dimensions (metres) ---
# Central stem, lathe profile (radius, z), bottom to top, 16 sides.
# Starts at the tray (z 0.27): the stem does NOT continue below the
# tray, so the big crystal pendant hangs free under the tray instead
# of being pierced by the stem (v1 defect: stem ran 0.06-0.62 straight
# through the crystal volume).
STEM_PROFILE = [
    (0.001, 0.270), (0.028, 0.270), (0.034, 0.300), (0.030, 0.330),
    (0.016, 0.360), (0.013, 0.420), (0.018, 0.450), (0.020, 0.470),
    (0.016, 0.500), (0.012, 0.540), (0.014, 0.570), (0.018, 0.590),
    (0.012, 0.610), (0.001, 0.620),
]
STEM_SIDES = 16
# Drip tray (candle holder base), lathe profile (radius, z rel. 0.27):
# out along the bottom, over the rim, back in along the bowl interior.
TRAY_PROFILE = [
    (0.001, 0.000), (0.120, 0.000), (0.170, 0.006), (0.188, 0.014),
    (0.190, 0.022), (0.186, 0.030), (0.170, 0.036), (0.120, 0.038),
    (0.060, 0.038), (0.030, 0.036), (0.028, 0.030), (0.001, 0.028),
]
TRAY_BASE_Z = 0.27
TRAY_SIDES = 24
# Candle cup, lathe profile (radius, z rel. cup base).
CUP_PROFILE = [
    (0.001, 0.000), (0.038, 0.000), (0.040, 0.005), (0.036, 0.012),
    (0.032, 0.016),
]
CUP_SIDES = 16
# Flame teardrop, lathe profile (radius, z rel. flame base).
FLAME_PROFILE = [
    (0.001, 0.000), (0.010, 0.004), (0.013, 0.012), (0.011, 0.022),
    (0.006, 0.034), (0.001, 0.040),
]
FLAME_SIDES = 12

CANDLE_R_BOT = 0.010
CANDLE_R_TOP = 0.009
CANDLE_SIDES = 12
CANDLE_BOT_Z = 0.347
CANDLE_TOP_Z = 0.395
CUP_BASE_Z = 0.345
ARM_R = 0.006
ARM_SIDES = 8
# Arm polyline (right side, +X): stem z 0.44 out to cup centre
# (0.17, 0, 0.345); rotated 0/90/180/270 deg for the four arms.
ARM_POINTS = [
    (0.014, 0, 0.440), (0.060, 0, 0.435), (0.105, 0, 0.415),
    (0.145, 0, 0.385), (0.168, 0, 0.355), (0.170, 0, 0.345),
]
ARM_ANGLES = (0.0, 90.0, 180.0, 270.0)
CUP_R = 0.17
# Chain: 4 torus links, alternating planes, major 0.020 / minor 0.005.
CHAIN_Z = (0.665, 0.697, 0.729, 0.761)
CHAIN_MAJOR = 0.020
CHAIN_MINOR = 0.005
# Hanging ring (top) + top eye (stem top): tori in perpendicular planes
# so each link threads the next.
RING_MAJOR = 0.045
RING_MINOR = 0.008
RING_Z = 0.830
EYE_MAJOR = 0.018
EYE_MINOR = 0.005
EYE_Z = 0.625
# Crystals: hexagonal bipyramids. Large central pendant under the tray,
# four small ones from the tray rim at 45 deg diagonals.
CRYSTAL_SIDES = 6
BIG_CRYSTAL = {"center": (0.0, 0.0, 0.190), "radius": 0.038,
               "half_len": 0.075}
SMALL_CRYSTAL_R = 0.165
SMALL_CRYSTAL = {"radius": 0.020, "half_len": 0.0425,
                 "top_z": 0.272}
SMALL_ANGLES = (45.0, 135.0, 225.0, 315.0)


def stem_radius_at(z):
    """Linear interpolation of the stem radius at height z."""
    prof = STEM_PROFILE
    if z <= prof[0][1]:
        return prof[0][0]
    for i in range(len(prof) - 1):
        r0, z0 = prof[i]
        r1, z1 = prof[i + 1]
        if z0 <= z <= z1:
            t = (z - z0) / (z1 - z0) if z1 > z0 else 0.0
            return r0 + (r1 - r0) * t
    return prof[-1][0]


def tray_bottom_z_at(r):
    """Bottom surface z of the tray at radius r (outer profile)."""
    prof = TRAY_PROFILE
    # outer run: points 0..4 go outward along the bottom
    for i in range(4):
        r0, z0 = prof[i]
        r1, z1 = prof[i + 1]
        if r0 <= r <= r1:
            t = (r - r0) / (r1 - r0) if r1 > r0 else 0.0
            return TRAY_BASE_Z + z0 + (z1 - z0) * t
    return TRAY_BASE_Z + prof[4][1]


def main():
    clear_scene()
    make_world_gradient()
    add_ground()
    studio_lights(target=(0, 0, 0.45))

    brass = solid_material("Frame_Brass", (0.55, 0.40, 0.15),
                           metallic=0.7, roughness=0.35)
    wax = solid_material("Candle_Wax", (0.92, 0.88, 0.76),
                         metallic=0.0, roughness=0.55)
    wick_mat = solid_material("Wick_Dark", (0.15, 0.10, 0.06),
                              metallic=0.0, roughness=0.9)
    flame = glow_material("Flame_Glow", (1.0, 0.55, 0.12),
                          strength=1.2, mix_fac=0.7, roughness=0.4)
    crystal = make_glass("Crystal_Blue", (0.62, 0.72, 0.95), alpha=0.45)

    parts = []
    lathe_parts = {}   # name -> (obj, profile, sides)
    torus_parts = {}   # name -> (obj, major_radius)

    # --- hanging ring (top, YZ plane) + chain + top eye (XZ plane) ---
    ring = torus("HangingRing", RING_MAJOR, RING_MINOR, 12, 8,
                 (0, 0, RING_Z), (0, math.radians(90), 0), brass)
    parts.append(ring)
    torus_parts["HangingRing"] = (ring, RING_MAJOR)
    for i, z in enumerate(CHAIN_Z):
        # alternate planes: even links XZ, odd links YZ
        rot = (math.radians(90), 0, 0) if i % 2 == 0 \
            else (0, math.radians(90), 0)
        link = torus("ChainLink_%d" % i, CHAIN_MAJOR, CHAIN_MINOR,
                     10, 6, (0, 0, z), rot, brass)
        parts.append(link)
        torus_parts["ChainLink_%d" % i] = (link, CHAIN_MAJOR)
    eye = torus("TopEye", EYE_MAJOR, EYE_MINOR, 8, 6,
                (0, 0, EYE_Z), (math.radians(90), 0, 0), brass)
    parts.append(eye)
    torus_parts["TopEye"] = (eye, EYE_MAJOR)

    # --- central stem + finial ball + tip ---
    stem = lathe_z("Stem", STEM_PROFILE, STEM_SIDES, brass,
                   z_base=0.0, cap_bottom=True)
    parts.append(stem)
    lathe_parts["Stem"] = (stem, STEM_PROFILE, STEM_SIDES)

    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=10, ring_count=8, radius=0.022,
        location=(0, 0, 0.095))
    finial = bpy.context.active_object
    finial.name = "FinialBall"
    finial.data.materials.append(brass)
    flat_shade(finial)
    parts.append(finial)

    tip = tapered_cyl_z("FinialTip", 0.050, 0.080, 0.008, 0.004,
                        8, brass)
    parts.append(tip)

    # --- drip tray (candle holder base) ---
    tray = lathe_z("Tray", TRAY_PROFILE, TRAY_SIDES, brass,
                   z_base=TRAY_BASE_Z, cap_bottom=True)
    parts.append(tray)
    lathe_parts["Tray"] = (tray, TRAY_PROFILE, TRAY_SIDES)

    # --- four S-arms + joint balls + cups + candles + wicks + flames ---
    for ai, ang_deg in enumerate(ARM_ANGLES):
        ang = math.radians(ang_deg)
        ca, sa = math.cos(ang), math.sin(ang)

        def rot2(p):
            return (p[0] * ca - p[1] * sa, p[0] * sa + p[1] * ca, p[2])

        pts = [rot2(p) for p in ARM_POINTS]
        for i in range(len(pts) - 1):
            seg = cylinder_between("Arm%d_%d" % (ai, i),
                                   pts[i], pts[i + 1], ARM_R,
                                   ARM_SIDES, brass)
            parts.append(seg)
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=8, ring_count=6, radius=0.009,
            location=pts[0])
        joint = bpy.context.active_object
        joint.name = "ArmJoint%d" % ai
        joint.data.materials.append(brass)
        flat_shade(joint)
        parts.append(joint)

        cx, cy = CUP_R * ca, CUP_R * sa
        cup = lathe_z("Cup%d" % ai, CUP_PROFILE, CUP_SIDES, brass,
                      z_base=CUP_BASE_Z, cap_bottom=True)
        cup.location = (cx, cy, 0)
        parts.append(cup)
        lathe_parts["Cup%d" % ai] = (cup, CUP_PROFILE, CUP_SIDES)

        candle = tapered_cyl_z("Candle%d" % ai,
                               CANDLE_BOT_Z, CANDLE_TOP_Z,
                               CANDLE_R_BOT, CANDLE_R_TOP,
                               CANDLE_SIDES, wax)
        candle.location = (cx, cy, 0)
        parts.append(candle)

        puddle = tapered_cyl_z("WaxPuddle%d" % ai,
                               CUP_BASE_Z + 0.001, CUP_BASE_Z + 0.003,
                               0.018, 0.018, 12, wax)
        puddle.location = (cx, cy, 0)
        parts.append(puddle)

        wick = tapered_cyl_z("Wick%d" % ai,
                             CANDLE_TOP_Z, CANDLE_TOP_Z + 0.007,
                             0.0016, 0.0012, 6, wick_mat)
        wick.location = (cx, cy, 0)
        parts.append(wick)

        flame_obj = lathe_z("Flame%d" % ai, FLAME_PROFILE,
                            FLAME_SIDES, flame,
                            z_base=CANDLE_TOP_Z + 0.005,
                            cap_bottom=True)
        flame_obj.location = (cx, cy, 0)
        parts.append(flame_obj)
        lathe_parts["Flame%d" % ai] = (flame_obj, FLAME_PROFILE,
                                       FLAME_SIDES)

    # --- five crystals + brass caps ---
    big = bipyramid("CrystalBig",
                    BIG_CRYSTAL["center"], BIG_CRYSTAL["radius"],
                    BIG_CRYSTAL["half_len"], CRYSTAL_SIDES, crystal)
    parts.append(big)
    # brass cap wedging the big crystal top into the tray bottom
    cap_big = tapered_cyl_z("CrystalCapBig",
                            BIG_CRYSTAL["center"][2]
                            + BIG_CRYSTAL["half_len"] - 0.003,
                            TRAY_BASE_Z + 0.002,
                            0.012, 0.006, 8, brass)
    parts.append(cap_big)

    small_crystals = []
    for si, ang_deg in enumerate(SMALL_ANGLES):
        ang = math.radians(ang_deg)
        cx = SMALL_CRYSTAL_R * math.cos(ang)
        cy = SMALL_CRYSTAL_R * math.sin(ang)
        cz = SMALL_CRYSTAL["top_z"] - SMALL_CRYSTAL["half_len"]
        cry = bipyramid("CrystalSmall%d" % si, (cx, cy, cz),
                        SMALL_CRYSTAL["radius"],
                        SMALL_CRYSTAL["half_len"],
                        CRYSTAL_SIDES, crystal)
        parts.append(cry)
        small_crystals.append((cx, cy, cz))
        cap = tapered_cyl_z("CrystalCapSmall%d" % si,
                            SMALL_CRYSTAL["top_z"] - 0.004,
                            tray_bottom_z_at(SMALL_CRYSTAL_R) + 0.002,
                            0.008, 0.004, 8, brass)
        cap.location = (cx, cy, 0)
        parts.append(cap)

    for obj in parts:
        if obj.type == 'MESH':
            smart_uv_unwrap(obj)

    # Winding checks.
    lathe_flipped = {name: check_lathe_winding(o, prof, sides)
                     for name, (o, prof, sides) in lathe_parts.items()}
    print("CHANDELIER_WINDING_LATHE:",
          {k: len(v) for k, v in lathe_flipped.items()})
    torus_flipped = {name: check_torus_winding(o, major)
                     for name, (o, major) in torus_parts.items()}
    print("CHANDELIER_WINDING_TORUS:", torus_flipped)
    flipped = {}
    for o in parts:
        if o.type == 'MESH' and o.name not in lathe_parts \
                and o.name not in torus_parts:
            flipped[o.name] = check_winding(o)
    print("CHANDELIER_WINDING_CENTROID:", flipped)

    # Measured gaps (no invented numbers).
    # 1. chain links interlock: link span vs spacing
    link_span = 2.0 * (CHAIN_MAJOR + CHAIN_MINOR)
    spacing = CHAIN_Z[1] - CHAIN_Z[0]
    print("CHANDELIER_GAP chain_link_span=%.3f spacing=%.3f "
          "interlock_overlap=%.3f" % (link_span, spacing,
                                      link_span - spacing))
    # 2. ring bottom vs top link top
    ring_bot = RING_Z - (RING_MAJOR + RING_MINOR)
    link_top = CHAIN_Z[-1] + (CHAIN_MAJOR + CHAIN_MINOR)
    print("CHANDELIER_GAP ring_bottom_z=%.3f top_link_top_z=%.3f "
          "interlock_overlap=%.3f" % (ring_bot, link_top,
                                      link_top - ring_bot))
    # 3. top eye vs bottom link
    eye_top = EYE_Z + (EYE_MAJOR + EYE_MINOR)
    link_bot = CHAIN_Z[0] - (CHAIN_MAJOR + CHAIN_MINOR)
    print("CHANDELIER_GAP eye_top_z=%.3f bottom_link_bottom_z=%.3f "
          "interlock_overlap=%.3f" % (eye_top, link_bot,
                                      eye_top - link_bot))
    # 4. eye tube bottom vs stem (wedge): eye tube bottom point z and
    #    stem radius there
    eye_tube_bot_z = EYE_Z - EYE_MAJOR
    print("CHANDELIER_GAP eye_tube_bottom_z=%.3f stem_r_at=%.4f "
          "eye_tube_inner_r=%.4f embed=%.4f"
          % (eye_tube_bot_z, stem_radius_at(eye_tube_bot_z),
             EYE_MAJOR - EYE_MINOR,
             stem_radius_at(eye_tube_bot_z)
             - (EYE_MAJOR - EYE_MINOR)))
    # 5. arm start embedded in the stem
    print("CHANDELIER_GAP arm_start=(0.014, 0, 0.440) "
          "stem_r_at_0.440=%.4f embed=%.4f"
          % (stem_radius_at(0.440), stem_radius_at(0.440) - 0.014))
    # 6. arm end vs cup base centre
    print("CHANDELIER_GAP arm_end=(0.170, 0, 0.345) "
          "cup_base_z=0.345 gap=0.000")
    # 7. candle base vs cup floor / rim
    print("CHANDELIER_GAP candle_base_z=%.3f cup_floor_z=%.3f "
          "above_floor=%.3f cup_rim_z=%.3f below_rim=%.3f"
          % (CANDLE_BOT_Z, CUP_BASE_Z, CANDLE_BOT_Z - CUP_BASE_Z,
             CUP_BASE_Z + 0.016, CUP_BASE_Z + 0.016 - CANDLE_BOT_Z))
    # 8. flame base vs wick top (overlap by design)
    print("CHANDELIER_GAP flame_base_z=%.3f wick_top_z=%.3f "
          "overlap=%.3f" % (CANDLE_TOP_Z + 0.005,
                            CANDLE_TOP_Z + 0.007, 0.002))
    # 9. big crystal: cap wedges into tray bottom; crystal bottom vs
    #    finial ball top (ball hangs below the crystal, wedged)
    big_bot = BIG_CRYSTAL["center"][2] - BIG_CRYSTAL["half_len"]
    print("CHANDELIER_GAP big_crystal_top_z=%.3f tray_bottom_z=%.3f "
          "cap_top_z=%.3f embed=%.3f"
          % (BIG_CRYSTAL["center"][2] + BIG_CRYSTAL["half_len"],
             TRAY_BASE_Z, TRAY_BASE_Z + 0.002, 0.002))
    print("CHANDELIER_GAP big_crystal_bottom_z=%.3f "
          "finial_ball_top_z=%.3f overlap=%.3f (wedge)"
          % (big_bot, 0.095 + 0.022, 0.095 + 0.022 - big_bot))
    # 10. small crystals: cap wedges into tray bottom; clearance to
    #     the nearest arm (arm lies on the axes, crystal at 45 deg)
    tray_bot_small = tray_bottom_z_at(SMALL_CRYSTAL_R)
    small_top = SMALL_CRYSTAL["top_z"]
    print("CHANDELIER_GAP small_crystal_top_z=%.3f "
          "tray_bottom_at_r0.165=%.3f cap_top_z=%.3f cap_embed=%.3f"
          % (small_top, tray_bot_small, tray_bot_small + 0.002, 0.002))
    diag = SMALL_CRYSTAL_R * math.sin(math.radians(45.0))
    print("CHANDELIER_GAP small_crystal_axis_to_arm_axis=%.4f "
          "arm_r=%.3f crystal_r=%.3f clearance=%.4f"
          % (diag, ARM_R, SMALL_CRYSTAL["radius"],
             diag - ARM_R - SMALL_CRYSTAL["radius"]))

    # Camera: auto-fit, target fill 78%.
    cam = fit_camera_to_objects(parts, direction=(0.0, -1.0, 0.35),
                                lens=40.0, target_fill=0.78)
    setup_render(engine='BLENDER_EEVEE', res_x=1024, res_y=1024,
                 samples=64)

    render(os.path.join(ROOT, "renders",
                        "078-lowpoly-chandelier.png"))
    bpy.ops.wm.save_as_mainfile(
        filepath=os.path.join(ROOT, "scenes",
                              "078-lowpoly-chandelier.blend"))

    export_wireframe_segments(
        parts, cam, os.path.join("/tmp", "chandelier_wire.json"))

    counts = {o.name: poly_count(o) for o in parts if o.type == 'MESH'}
    total = total_poly_count(parts)
    tris = sum(1 for o in parts if o.type == 'MESH'
               for p in o.data.polygons if len(p.vertices) == 3)
    quads = sum(1 for o in parts if o.type == 'MESH'
                for p in o.data.polygons if len(p.vertices) == 4)
    ngons = sum(1 for o in parts if o.type == 'MESH'
                for p in o.data.polygons if len(p.vertices) > 4)
    print("CHANDELIER_POLY total=%d tris=%d quads=%d ngons=%d"
          % (total, tris, quads, ngons))
    for name, c in counts.items():
        print("CHANDELIER_POLY %s=%d" % (name, c))
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for o in parts:
        if o.type != 'MESH':
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            mins = Vector(map(min, mins, w))
            maxs = Vector(map(max, maxs, w))
    print("CHANDELIER_SIZE: %.3f x %.3f x %.3f m" % (
        maxs.x - mins.x, maxs.y - mins.y, maxs.z - mins.z))

    note = os.path.join(ROOT, "scenes", "078-lowpoly-chandelier.md")
    with open(note, "w", encoding="utf-8") as f:
        f.write("# 078 低模游戏道具：炼金水晶吊灯\n\n")
        f.write("低多边形游戏道具资产，平面着色（flat shading），干净拓扑。"
                "黄铜吊环 + 4 节链条挂住一根车削黄铜中杆；中杆中段一枚浅碗"
                "形黄铜托盘（烛台座），四条 S 形侧臂从杆身 z 0.44 处向外弯"
                "出、各托一枚烛杯，杯里立象牙白蜡烛、灯芯与泪滴形火焰；"
                "托盘下方挂 5 颗刻面水晶——中央一颗大水晶吊坠、四颗小水晶"
                "挂在托盘边沿对角处；大水晶下方再挂一枚黄铜坠球收尾。接 047 炼金实验"
                "室场景的道具线。\n\n")
        f.write("## 结构\n\n")
        f.write("- 吊环（HangingRing）：圆环 major 0.045 / minor 0.008、"
                "12×8 段，中心 z 0.830，YZ 平面\n")
        f.write("- 链条（ChainLink_0–3）：4 节圆环 major 0.020 / minor "
                "0.005、10×6 段，中心 z 0.665 / 0.697 / 0.729 / 0.761，"
                "XZ 与 YZ 平面交替、逐节穿扣\n")
        f.write("- 顶眼环（TopEye）：圆环 major 0.018 / minor 0.005、"
                "8×6 段，中心 z 0.625，XZ 平面，环底嵌进杆顶\n")
        f.write("- 中杆（Stem）：车削轮廓 %d 个断面、16 段；z 0.27–"
                "0.62（止于托盘底，不穿到大水晶里），杆身半径 0.012–0.034，"
                "底部 z 0.27–0.33 膨出 0.034 托住托盘\n" % len(STEM_PROFILE))
        f.write("- 坠球（FinialBall）：UV 球 r 0.022、10×8 段，中心 "
                "z 0.095，挂在大水晶下方、顶端与水晶底端重叠 0.002；"
                "坠尖（FinialTip）：锥台 r 0.008→0.004、"
                "z 0.050–0.080\n")
        f.write("- 托盘（Tray）：车削轮廓 %d 个断面、24 段；底面 "
                "z 0.27、碗口 z 0.308、外径 0.19，碗底中心厚 0.028\n"
                % len(TRAY_PROFILE))
        f.write("- 侧臂（Arm0_0–4 / Arm1 / Arm2 / Arm3）：每条 5 段两点"
                "直管（半径 0.006、8 段），折线点 (0.014, 0, 0.440) → "
                "(0.06, 0, 0.435) → (0.105, 0, 0.415) → (0.145, 0, "
                "0.385) → (0.168, 0, 0.355) → (0.17, 0, 0.345)，"
                "绕 Z 轴 0°/90°/180°/270°；臂根各一枚半径 0.009 黄铜球"
                "盖住接缝\n")
        f.write("- 烛杯（Cup0–3）：车削浅碗轮廓 5 个断面、16 段；外径 "
                "0.040、碗深 0.016；杯底 z 0.345，杯心半径 0.17\n")
        f.write("- 蜡烛（Candle0–3）：锥台 r 0.010→0.009、12 段；"
                "z 0.347–0.395（高 0.048）\n")
        f.write("- 蜡池（WaxPuddle0–3）：薄圆盘 r 0.018、厚 0.002，贴在"
                "烛杯底、围在烛根周围\n")
        f.write("- 灯芯（Wick0–3）：锥台 r 0.0016→0.0012、高 0.007，"
                "深棕\n")
        f.write("- 火焰（Flame0–3）：泪滴形车削轮廓 6 个断面、12 段；"
                "高 0.040、最大半径 0.013；底座 z = 烛顶 + 0.005，与灯芯"
                "顶重叠 0.002\n")
        f.write("- 大水晶（CrystalBig）：六面双锥，半径 0.038、半长 "
                "0.075，中心 (0, 0, 0.190)，顶端 z 0.265；黄铜帽 "
                "（CrystalCapBig）锥台 r 0.012→0.006、z 0.262–0.272，"
                "顶端嵌进托盘底 0.002\n")
        f.write("- 小水晶（CrystalSmall0–3）：六面双锥，半径 0.020、"
                "半长 0.0425，挂在托盘边沿对角（45°/135°/225°/315°、"
                "半径 0.165），顶端 z 0.272、中心 z 0.2295；黄铜帽 "
                "（CrystalCapSmall*）锥台 r 0.008→0.004，顶端嵌进托盘底\n")
        f.write("- 整体约 %.3f m 宽 × %.3f m 高 × %.3f m 深\n"
                % (maxs.x - mins.x, maxs.z - mins.z, maxs.y - mins.y))
        f.write("\n## 面数\n\n")
        f.write("- 总面数：%d（三角面 %d，四边面 %d，N-gon %d）\n"
                % (total, tris, quads, ngons))
        for name, c in counts.items():
            f.write("- %s：%d\n" % (name, c))
        f.write("\n## 绕向自检\n\n")
        f.write("车削件（Stem / Tray / Cup* / Flame*）用轮廓段法线检查；"
                "圆环件（HangingRing / ChainLink* / TopEye）用环中心线法"
                "检查；其余部件用质心法检查。\n\n")
        for name, bad in lathe_flipped.items():
            f.write("- %s：轮廓段法线检查，内翻面 %d\n"
                    % (name, len(bad)))
        for name, n in torus_flipped.items():
            f.write("- %s：环中心线法检查，内翻面 %d\n" % (name, n))
        for name, n in flipped.items():
            f.write("- %s：内翻面 %d\n" % (name, n))
        f.write("\n## 实测间隙\n\n")
        f.write("- 链条：单节跨度 %.3f，节距 %.3f，逐节穿扣重叠 %.3f\n"
                % (link_span, spacing, link_span - spacing))
        f.write("- 吊环底 z %.3f，顶节链环顶 z %.3f，穿扣重叠 %.3f\n"
                % (ring_bot, link_top, link_top - ring_bot))
        f.write("- 顶眼环顶 z %.3f，底节链环底 z %.3f，穿扣重叠 %.3f\n"
                % (eye_top, link_bot, eye_top - link_bot))
        f.write("- 顶眼环底 z %.3f，杆身在该高度半径 %.4f、眼环内径 "
                "%.4f，环底嵌进杆身 %.4f（设计楔合）\n"
                % (eye_tube_bot_z, stem_radius_at(eye_tube_bot_z),
                   EYE_MAJOR - EYE_MINOR,
                   stem_radius_at(eye_tube_bot_z)
                   - (EYE_MAJOR - EYE_MINOR)))
        f.write("- 侧臂起点 (0.014, 0, 0.440)，杆身在 z 0.44 处半径 "
                "%.4f，嵌进杆身 %.4f（设计楔合）\n"
                % (stem_radius_at(0.440), stem_radius_at(0.440) - 0.014))
        f.write("- 侧臂末端 (0.17, 0, 0.345) 与烛杯底中心重合，间隙 "
                "0.000\n")
        f.write("- 蜡烛：烛底 z %.3f，高出杯底 %.3f、低于杯沿 %.3f\n"
                % (CANDLE_BOT_Z, CANDLE_BOT_Z - CUP_BASE_Z,
                   CUP_BASE_Z + 0.016 - CANDLE_BOT_Z))
        f.write("- 火焰底座 z %.3f，灯芯顶 z %.3f，重叠 0.002\n"
                % (CANDLE_TOP_Z + 0.005, CANDLE_TOP_Z + 0.007))
        f.write("- 大水晶顶端 z %.3f，托盘底 z %.3f，黄铜帽顶 z %.3f、"
                "嵌进托盘底 0.002\n"
                % (BIG_CRYSTAL["center"][2]
                   + BIG_CRYSTAL["half_len"], TRAY_BASE_Z,
                   TRAY_BASE_Z + 0.002))
        f.write("- 大水晶底端 z %.3f，坠球顶 z 0.117，重叠 0.002（设计楔合，"
                "坠球挂在大水晶下方）\n"
                % big_bot)
        f.write("- 小水晶顶端 z %.3f，托盘在半径 0.165 处底面 "
                "z %.3f，黄铜帽顶端嵌进托盘底\n"
                % (small_top, tray_bot_small))
        f.write("- 小水晶轴线到最近侧臂轴线 %.4f，臂半径 0.006、水晶"
                "半径 0.020，净空 %.4f\n"
                % (diag, diag - ARM_R - SMALL_CRYSTAL["radius"]))
        f.write("\n## 材质\n\n")
        f.write("- Frame_Brass：吊环 / 链条 / 顶眼环 / 中杆 / 坠球 / "
                "托盘 / 侧臂 / 烛杯 / 水晶帽黄铜（metallic 0.7，"
                "roughness 0.35）\n")
        f.write("- Candle_Wax：蜡烛 / 蜡池象牙白（roughness 0.55）\n")
        f.write("- Wick_Dark：灯芯深棕（roughness 0.9）\n")
        f.write("- Flame_Glow：火焰暖橙（Emission 1.2，混合 70%，"
                "roughness 0.4）\n")
        f.write("- Crystal_Blue：水晶淡蓝玻璃（Alpha 0.45，dithered，"
                "roughness 0.15）\n\n")
        f.write("## 渲染\n\n")
        f.write("- Blender 5.3 / Eevee，1024x1024，三点式影棚灯光，40mm 镜头\n")
        f.write("- 相机自动取景（fit_camera_to_objects，目标填充 78%，"
                "方向 (0, -1, 0.35)）\n")
        f.write("- 线框图：同角度，美观渲染 + 真实投影边线叠加（可见边判定）\n")
    print("NOTE_WRITTEN:", note)


if __name__ == "__main__":
    main()
