# -*- coding: utf-8 -*-
"""100 低模游戏道具：炼金熏香炉（Alchemist's Incense Burner）
Low-poly game alchemy incense burner / censer: a brass lathe bowl
on three splayed legs, a pierced dome lid (8 dark inset holes),
a finial knob, three chains to a hanging ring, glowing embers
inside the bowl and a thin smoke wisp rising from the lid.
Game-asset standard, flat shading.
Overall ~0.29 m wide x ~0.29 m deep x ~0.42 m tall (hanging ring top).
Eevee beauty + wireframe renders, .blend + note.
Run: blender --background --python 100-lowpoly-incense-burner.py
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


def torus_z(name, major_r, minor_r, major_seg, minor_seg, mat):
    """Torus around Z (ring in the XY plane). Faces ordered so the
    outward normal is (cos v * cos u, cos v * sin u, sin v)."""
    verts = []
    for i in range(major_seg):
        u = 2.0 * math.pi * i / major_seg
        cu, su = math.cos(u), math.sin(u)
        for j in range(minor_seg):
            v = 2.0 * math.pi * j / minor_seg
            cv, sv = math.cos(v), math.sin(v)
            r = major_r + minor_r * cv
            verts.append((r * cu, r * su, minor_r * sv))
    faces = []
    for i in range(major_seg):
        i2 = (i + 1) % major_seg
        for j in range(minor_seg):
            j2 = (j + 1) % minor_seg
            faces.append((i * minor_seg + j, i2 * minor_seg + j,
                          i2 * minor_seg + j2, i * minor_seg + j2))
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


def make_glass(name, color, alpha=0.30):
    """Stylized glass: Principled BSDF with alpha + dithered
    transparency (059/066)."""
    mat = solid_material(name, color, metallic=0.0, roughness=0.15)
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Alpha"].default_value = alpha
    mat.surface_render_method = 'DITHERED'
    return mat


def make_emissive(name, color, strength=3.0):
    """Emission material (glowing embers)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (*color, 1.0)
    emit.inputs["Strength"].default_value = strength
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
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


def check_torus_winding(obj, major_seg, minor_seg):
    """Analytic winding check for a torus built by torus_z (local)."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    flipped = []
    for idx, f in enumerate(bm.faces):
        i = idx // minor_seg
        j = idx % minor_seg
        u = 2.0 * math.pi * (i + 0.5) / major_seg
        v = 2.0 * math.pi * (j + 0.5) / minor_seg
        exp = Vector((math.cos(v) * math.cos(u),
                      math.cos(v) * math.sin(u), math.sin(v)))
        if f.normal.normalized().dot(exp) < -0.001:
            flipped.append(idx)
    bm.free()
    return flipped


# --- dimensions (metres) ---
BODY_Z0 = 0.120          # bowl bottom sits on the tripod
BODY_PROFILE = [(0.020, 0.000), (0.070, 0.000), (0.110, 0.012),
                (0.130, 0.040), (0.138, 0.075), (0.130, 0.105),
                (0.118, 0.120), (0.100, 0.125)]
BODY_SIDES = 24
BAND_MAJOR, BAND_MINOR = 0.136, 0.008
BAND_Z = BODY_Z0 + 0.075
LID_PROFILE = [(0.118, 0.125), (0.115, 0.150), (0.095, 0.175),
               (0.060, 0.192), (0.025, 0.200), (0.012, 0.202)]
LID_SIDES = 24
FINIAL_PROFILE = [(0.004, 0.202), (0.014, 0.206), (0.016, 0.214),
                  (0.010, 0.222), (0.004, 0.224)]
FINIAL_SIDES = 12
HOLE_R = 0.008
HOLE_COUNT = 8
HOLE_RING_R = 0.075
# Dome surface at r=0.075: between (0.095, 0.175) and (0.060, 0.192),
# dz/dr = -0.486 -> z = 0.1847, surface tilt atan(0.486) = 25.9 deg.
HOLE_Z = BODY_Z0 + 0.1847
HOLE_TILT = math.radians(25.9)
LEG_TOP_R = 0.075
LEG_FOOT_R = 0.115
LEG_R = 0.012
FOOT_R, FOOT_Z0, FOOT_Z1 = 0.020, 0.000, 0.008
EMBER_Z0, EMBER_Z1 = BODY_Z0 + 0.112, BODY_Z0 + 0.118
EMBER_R = 0.090
LUMP_R = 0.016
LUMPS = [(0.035, 0.020), (-0.040, 0.015), (0.005, -0.045)]
RING_MAJOR, RING_MINOR = 0.030, 0.006
RING_Z = 0.380
CHAIN_TOP = (0.0, 0.0, RING_Z - RING_MAJOR)
CHAIN_RIM_R = 0.100
CHAIN_RIM_Z = BODY_Z0 + 0.135
CHAIN_R = 0.004
SMOKE_P0 = (0.020, 0.005, BODY_Z0 + 0.198)
SMOKE_P1 = (0.050, 0.012, 0.350)
SMOKE_R0, SMOKE_R1 = 0.010, 0.028


def main():
    clear_scene()
    make_world_gradient()
    add_ground()
    studio_lights(target=(0, 0, 0.18))

    brass = solid_material("Burner_Brass", (0.85, 0.62, 0.15),
                           metallic=0.8, roughness=0.35)
    brass_dark = solid_material("Burner_BrassDark", (0.55, 0.38, 0.10),
                                metallic=0.8, roughness=0.45)
    hole_mat = solid_material("Pierce_Hole", (0.05, 0.04, 0.03),
                              metallic=0.0, roughness=0.9)
    ember_mat = make_emissive("Ember_Glow", (1.0, 0.35, 0.05),
                              strength=3.0)
    ember_dark = solid_material("Ember_Coal", (0.12, 0.08, 0.06),
                                metallic=0.0, roughness=0.9)
    smoke_mat = make_glass("Smoke", (0.85, 0.85, 0.88), alpha=0.35)

    parts = []
    lathe_parts = {}
    torus_parts = {}

    # --- bowl body (lathe, z_base = BODY_Z0) ---
    body = lathe_z("Bowl", BODY_PROFILE, BODY_SIDES, brass,
                   z_base=BODY_Z0, cap_bottom=True, cap_top=False)
    parts.append(body)
    lathe_parts["Bowl"] = (body, BODY_PROFILE, BODY_SIDES)

    # --- equator band (torus) ---
    band = torus_z("Band", BAND_MAJOR, BAND_MINOR, 24, 8, brass_dark)
    band.location = (0, 0, BAND_Z)
    parts.append(band)
    torus_parts["Band"] = (band, 24, 8)

    # --- dome lid (lathe) + finial knob (lathe) ---
    lid = lathe_z("Lid", LID_PROFILE, LID_SIDES, brass,
                  z_base=BODY_Z0, cap_bottom=False, cap_top=True)
    parts.append(lid)
    lathe_parts["Lid"] = (lid, LID_PROFILE, LID_SIDES)
    finial = lathe_z("Finial", FINIAL_PROFILE, FINIAL_SIDES, brass_dark,
                     z_base=BODY_Z0, cap_bottom=False, cap_top=True)
    parts.append(finial)
    lathe_parts["Finial"] = (finial, FINIAL_PROFILE, FINIAL_SIDES)

    # --- 8 pierced holes: dark short cylinders set into the dome ---
    hole_info = []
    for k in range(HOLE_COUNT):
        ang = 2.0 * math.pi * k / HOLE_COUNT
        ca, sa = math.cos(ang), math.sin(ang)
        # Dome outward normal at this ring point: radial tilt.
        n = Vector((math.sin(HOLE_TILT) * ca,
                    math.sin(HOLE_TILT) * sa,
                    math.cos(HOLE_TILT)))
        p = Vector((HOLE_RING_R * ca, HOLE_RING_R * sa, HOLE_Z))
        hole = cyl_between("Hole_%d" % k, tuple(p - n * 0.004),
                           tuple(p + n * 0.002), HOLE_R, HOLE_R, 12,
                           hole_mat)
        parts.append(hole)
        hole_info.append((k, math.degrees(ang), tuple(p)))

    # --- tripod: 3 splayed legs + foot pads ---
    leg_info = []
    for k in range(3):
        ang = 2.0 * math.pi * k / 3.0 + math.pi / 6.0
        ca, sa = math.cos(ang), math.sin(ang)
        top = (LEG_TOP_R * ca, LEG_TOP_R * sa, BODY_Z0 + 0.005)
        foot = (LEG_FOOT_R * ca, LEG_FOOT_R * sa, FOOT_Z1)
        leg = cyl_between("Leg_%d" % k, top, foot, LEG_R, LEG_R, 12,
                          brass)
        parts.append(leg)
        pad = tapered_cyl_z("Foot_%d" % k, FOOT_Z0, FOOT_Z1, FOOT_R,
                            FOOT_R * 0.8, 12, brass_dark)
        pad.location = (LEG_FOOT_R * ca, LEG_FOOT_R * sa, 0.0)
        parts.append(pad)
        leg_info.append((k, math.degrees(ang), top, foot))

    # --- embers: glowing disc + 3 coal lumps inside the bowl ---
    ember = tapered_cyl_z("Embers", EMBER_Z0, EMBER_Z1, EMBER_R,
                          EMBER_R, 16, ember_mat)
    parts.append(ember)
    for k, (lx, ly) in enumerate(LUMPS):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1,
                                              radius=LUMP_R,
                                              location=(lx, ly,
                                                        EMBER_Z1 - 0.004))
        lump = bpy.context.active_object
        lump.name = "Coal_%d" % k
        lump.scale = (1.0, 1.0, 0.6)
        bpy.ops.object.transform_apply(location=False, rotation=False,
                                       scale=True)
        lump.data.materials.append(ember_dark)
        flat_shade(lump)
        parts.append(lump)

    # --- hanging ring (torus, vertical XZ plane) + 3 chains ---
    ring = torus_z("HangRing", RING_MAJOR, RING_MINOR, 16, 8, brass)
    ring.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    ring.location = (0, 0, RING_Z)
    parts.append(ring)
    torus_parts["HangRing"] = (ring, 16, 8)
    chain_info = []
    for k in range(3):
        ang = 2.0 * math.pi * k / 3.0
        ca, sa = math.cos(ang), math.sin(ang)
        rim = (CHAIN_RIM_R * ca, CHAIN_RIM_R * sa, CHAIN_RIM_Z)
        chain = cyl_between("Chain_%d" % k, rim, CHAIN_TOP,
                            CHAIN_R, CHAIN_R, 8, brass_dark)
        parts.append(chain)
        chain_info.append((k, math.degrees(ang), rim))

    # --- smoke wisp ---
    smoke = cyl_between("Smoke", SMOKE_P0, SMOKE_P1, SMOKE_R0,
                        SMOKE_R1, 12, smoke_mat)
    parts.append(smoke)

    # UV unwrap (torus / lathe / cylinders; smart project handles it).
    for obj in parts:
        if obj.type == 'MESH':
            smart_uv_unwrap(obj)

    # Winding checks.
    lathe_flipped = {}
    for name, (o, prof, sides) in lathe_parts.items():
        lathe_flipped[name] = check_lathe_winding(o, prof, sides)
    print("BURNER_WINDING_LATHE:",
          {k: len(v) for k, v in lathe_flipped.items()})
    torus_flipped = {}
    for name, (o, ms, ns) in torus_parts.items():
        torus_flipped[name] = check_torus_winding(o, ms, ns)
    print("BURNER_WINDING_TORUS:",
          {k: len(v) for k, v in torus_flipped.items()})
    centroid_flipped = {}
    skip = set(lathe_parts) | set(torus_parts)
    for o in parts:
        if o.type == 'MESH' and o.name not in skip:
            centroid_flipped[o.name] = check_winding(o)
    print("BURNER_WINDING_CENTROID:", centroid_flipped)

    # Measured gaps (no invented numbers).
    print("BURNER_GAP bowl bottom z=%.3f rim z=%.3f band z=%.3f "
          "(band r %.3f vs bowl r %.3f at that height -> "
          "protrudes %.3f)"
          % (BODY_Z0, BODY_Z0 + 0.125, BAND_Z, BAND_MAJOR + BAND_MINOR,
             0.138, BAND_MAJOR + BAND_MINOR - 0.138))
    print("BURNER_GAP lid rim r %.3f at z %.3f vs bowl rim r %.3f "
          "at z %.3f (lid sits on rim, overlap %.3f)"
          % (0.118, BODY_Z0 + 0.125, 0.100, BODY_Z0 + 0.125, 0.018))
    print("BURNER_GAP finial base z=%.3f lid top z=%.3f "
          "(finial base r %.3f vs lid top r %.3f)"
          % (BODY_Z0 + 0.202, BODY_Z0 + 0.202, 0.004, 0.012))
    for k, deg, p in hole_info:
        print("BURNER_GAP hole_%d angle=%.0f centre=(%.4f, %.4f, "
              "%.4f) r=%.3f (embedded -0.004..+0.002 along dome "
              "normal)" % (k, deg, p[0], p[1], p[2], HOLE_R))
    for k, deg, top, foot in leg_info:
        print("BURNER_GAP leg_%d angle=%.0f top=(%.4f, %.4f, %.4f) "
              "foot=(%.4f, %.4f, %.4f) footpad z %.3f..%.3f"
              % (k, deg, top[0], top[1], top[2], foot[0], foot[1],
                 foot[2], FOOT_Z0, FOOT_Z1))
    print("BURNER_GAP embers disc z %.3f..%.3f r %.3f vs bowl "
          "inner r ~%.3f at that height (disc inside bowl); "
          "coal lumps sit on disc top z %.3f, scaled z 0.6"
          % (EMBER_Z0, EMBER_Z1, EMBER_R, 0.130, EMBER_Z1))
    print("BURNER_GAP ring centre z=%.3f r %.3f; chains rim "
          "r %.3f z %.3f -> ring bottom z %.3f"
          % (RING_Z, RING_MAJOR, CHAIN_RIM_R, CHAIN_RIM_Z,
             CHAIN_TOP[2]))
    print("BURNER_GAP smoke p0=(%.3f, %.3f, %.3f) r %.3f -> "
          "p1=(%.3f, %.3f, %.3f) r %.3f (rises from lid top)"
          % (SMOKE_P0[0], SMOKE_P0[1], SMOKE_P0[2], SMOKE_R0,
             SMOKE_P1[0], SMOKE_P1[1], SMOKE_P1[2], SMOKE_R1))

    # Camera: auto-fit, target fill 78%. 3/4 view from the front-right.
    cam = fit_camera_to_objects(parts, direction=(0.6, -0.8, 0.35),
                                lens=40.0, target_fill=0.78)
    setup_render(engine='BLENDER_EEVEE', res_x=1024, res_y=1024,
                 samples=64)

    render(os.path.join(ROOT, "renders",
                        "100-lowpoly-incense-burner.png"))
    bpy.ops.wm.save_as_mainfile(
        filepath=os.path.join(ROOT, "scenes",
                              "100-lowpoly-incense-burner.blend"))

    export_wireframe_segments(
        parts, cam, os.path.join("/tmp", "incense_burner_wire.json"))

    counts = {o.name: poly_count(o) for o in parts if o.type == 'MESH'}
    total = total_poly_count(parts)
    tris = sum(1 for o in parts if o.type == 'MESH'
               for p in o.data.polygons if len(p.vertices) == 3)
    quads = sum(1 for o in parts if o.type == 'MESH'
                for p in o.data.polygons if len(p.vertices) == 4)
    ngons = sum(1 for o in parts if o.type == 'MESH'
                for p in o.data.polygons if len(p.vertices) > 4)
    print("BURNER_POLY total=%d tris=%d quads=%d ngons=%d"
          % (total, tris, quads, ngons))
    for name, c in counts.items():
        print("BURNER_POLY %s=%d" % (name, c))
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for o in parts:
        if o.type != 'MESH':
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            mins = Vector(map(min, mins, w))
            maxs = Vector(map(max, maxs, w))
    print("BURNER_SIZE: %.3f x %.3f x %.3f m" % (
        maxs.x - mins.x, maxs.y - mins.y, maxs.z - mins.z))

    note = os.path.join(ROOT, "scenes", "100-lowpoly-incense-burner.md")
    with open(note, "w", encoding="utf-8") as f:
        f.write("# 100 低模游戏道具：炼金熏香炉\n\n")
        f.write("低多边形游戏道具资产，平面着色（flat shading），干净拓扑。"
                "黄铜车削炉身立在三脚架上，穹顶盖带 8 个镂孔（深色短圆柱"
                "嵌进盖面），顶钮在盖顶；三条细链从盖沿连到上方悬挂圆环；"
                "炉内一盘发光炭火（橙色自发光圆盘 + 3 块压扁炭块），"
                "一缕半透明烟从盖顶斜升。接 047 炼金实验室场景的道具线；"
                "熏香炉类首次——此前全是器皿/角色/场景件，带链环提手与"
                "镂孔盖的悬挂件是新几何类型。\n\n")
        f.write("## 结构\n\n")
        f.write("- 炉身（Bowl）：车削 %d 段，轮廓 r 0.020→0.138，"
                "底 z %.3f、沿口 z %.3f，最大半径 %.3f（z %.3f 处）\n"
                % (BODY_SIDES, BODY_Z0, BODY_Z0 + 0.125, 0.138,
                   BODY_Z0 + 0.075))
        f.write("- 赤道箍（Band）：圆环管，大环 r %.3f、小环 r %.3f，"
                "z %.3f，探出炉壁 %.3f\n"
                % (BAND_MAJOR, BAND_MINOR, BAND_Z,
                   BAND_MAJOR + BAND_MINOR - 0.138))
        f.write("- 穹顶盖（Lid）：车削 %d 段，沿口 r 0.118（z %.3f，"
                "与炉沿 r 0.100 重叠 0.018，盖合在沿口上），"
                "顶 z %.3f\n"
                % (LID_SIDES, BODY_Z0 + 0.125, BODY_Z0 + 0.202))
        f.write("- 顶钮（Finial）：车削 %d 段，底 r 0.004（z %.3f）、"
                "顶 z %.3f\n" % (FINIAL_SIDES, BODY_Z0 + 0.202,
                                 BODY_Z0 + 0.224))
        f.write("- 镂孔（Hole_0–7）：8 个深色短圆柱 r %.3f，"
                "环半径 %.3f、z %.3f，沿盖面法线（外倾 %.1f°）"
                "嵌进盖面 -0.004、探出 +0.002\n"
                % (HOLE_R, HOLE_RING_R, HOLE_Z,
                   math.degrees(HOLE_TILT)))
        for k, deg, top, foot in leg_info:
            f.write("- 支腿（Leg_%d）：黄铜圆柱 r %.3f，%.0f°，"
                    "顶 (%.4f, %.4f, %.4f) 插进炉底、"
                    "脚 (%.4f, %.4f, %.4f) 落在脚垫上；"
                    "脚垫（Foot_%d）r %.3f、z %.3f–%.3f 着地\n"
                    % (k, LEG_R, deg, top[0], top[1], top[2],
                       foot[0], foot[1], foot[2], k, FOOT_R,
                       FOOT_Z0, FOOT_Z1))
        f.write("- 炭火（Embers）：自发光橙色圆盘 r %.3f、"
                "z %.3f–%.3f，藏在炉内（炉沿下）；"
                "炭块（Coal_0–2）r %.3f 二十面体压扁 ×0.6，"
                "中心 z %.3f（埋进炭火盘 0.004）\n"
                % (EMBER_R, EMBER_Z0, EMBER_Z1, LUMP_R, EMBER_Z1 - 0.004))
        f.write("- 悬挂环（HangRing）：圆环管，大环 r %.3f、"
                "小环 r %.3f，竖直（XZ 平面），中心 z %.3f\n"
                % (RING_MAJOR, RING_MINOR, RING_Z))
        for k, deg, rim in chain_info:
            f.write("- 链条（Chain_%d）：细圆柱 r %.3f，%.0f°，"
                    "从盖沿 (%.4f, %.4f, %.4f) 连到环底 "
                    "(0, 0, %.3f)\n"
                    % (k, CHAIN_R, deg, rim[0], rim[1], rim[2],
                       CHAIN_TOP[2]))
        f.write("- 烟缕（Smoke）：半透明浅灰锥筒（Alpha 0.35，"
                "dithered），从盖顶 (%.3f, %.3f, %.3f) r %.3f "
                "斜升到 (%.3f, %.3f, %.3f) r %.3f\n"
                % (SMOKE_P0[0], SMOKE_P0[1], SMOKE_P0[2], SMOKE_R0,
                   SMOKE_P1[0], SMOKE_P1[1], SMOKE_P1[2], SMOKE_R1))
        f.write("- 整体约 %.3f m 宽 × %.3f m 深 × %.3f m 高\n"
                % (maxs.x - mins.x, maxs.y - mins.y, maxs.z - mins.z))
        f.write("\n## 面数\n\n")
        f.write("- 总面数：%d（三角面 %d，四边面 %d，N-gon %d）\n"
                % (total, tris, quads, ngons))
        for name, c in counts.items():
            f.write("- %s：%d\n" % (name, c))
        f.write("\n## 绕向自检\n\n")
        f.write("车削件（炉身 / 穹顶盖 / 顶钮）用轮廓段法线检查；"
                "圆环管（赤道箍 / 悬挂环）用圆环解析法线检查；"
                "其余凸部件（镂孔、支腿、脚垫、炭火盘、炭块、"
                "链条、烟缕）用质心法检查。炭块为二十面体，"
                "质心法对凸体有效。\n\n")
        for name, bad in lathe_flipped.items():
            f.write("- %s：轮廓段法线检查，内翻面 %d\n"
                    % (name, len(bad)))
        for name, bad in torus_flipped.items():
            f.write("- %s：圆环解析法线检查，内翻面 %d\n"
                    % (name, len(bad)))
        for name, n in centroid_flipped.items():
            f.write("- %s：内翻面 %d\n" % (name, n))
        f.write("\n## 实测间隙\n\n")
        f.write("- 赤道箍探出炉壁 %.3f；穹顶盖沿口与炉沿重叠 0.018\n"
                % (BAND_MAJOR + BAND_MINOR - 0.138))
        f.write("- 顶钮底 r 0.004 落在盖顶 r 0.012 圆盘内，"
                "z %.3f 与盖顶齐平\n" % (BODY_Z0 + 0.202))
        f.write("- 镂孔沿盖面法线嵌进 -0.004、探出 +0.002\n")
        f.write("- 支腿顶插进炉底 0.005（顶 z %.3f 高于炉底 z %.3f），"
                "脚垫 z 0 着地\n" % (BODY_Z0 + 0.005, BODY_Z0))
        f.write("- 炭火盘在炉沿下 %.3f（沿口 z %.3f），"
                "炭块压扁后顶约 z %.3f，仍在炉沿下\n"
                % (BODY_Z0 + 0.125 - EMBER_Z1, BODY_Z0 + 0.125,
                   EMBER_Z1 - 0.004 + LUMP_R * 0.6))
        f.write("- 链条从盖沿 z %.3f 连到环底 z %.3f；"
                "烟缕从盖顶升起\n" % (CHAIN_RIM_Z, CHAIN_TOP[2]))
        f.write("\n## 材质\n\n")
        f.write("- Burner_Brass：炉身 / 穹顶盖 / 支腿 / 悬挂环黄铜"
                "（metallic 0.8，roughness 0.35）\n")
        f.write("- Burner_BrassDark：赤道箍 / 顶钮 / 脚垫 / 链条深黄铜"
                "（metallic 0.8，roughness 0.45）\n")
        f.write("- Pierce_Hole：镂孔近黑（roughness 0.9）\n")
        f.write("- Ember_Glow：炭火盘橙色自发光（Emission，强度 3.0）；"
                "Ember_Coal：炭块深灰（roughness 0.9）\n")
        f.write("- Smoke：烟缕浅灰半透明（Alpha 0.35，dithered）\n\n")
        f.write("## 渲染\n\n")
        f.write("- Blender 5.3 / Eevee，1024x1024，三点式影棚灯光，40mm 镜头\n")
        f.write("- 相机自动取景（fit_camera_to_objects，目标填充 78%，"
                "方向 (0.6, -0.8, 0.35) 右前 3/4 视角；炉身、穹顶盖、"
                "链环与烟缕均可见）\n")
        f.write("- 线框图：同角度，美观渲染 + 真实投影边线叠加（可见边判定）\n")
        f.write("- 备注：黄铜在影棚光下偏淡，是仓库既有影棚风格"
                "（同 053/058/059/068）\n")
    print("NOTE_WRITTEN:", note)


if __name__ == "__main__":
    main()
