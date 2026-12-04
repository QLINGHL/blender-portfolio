# -*- coding: utf-8 -*-
"""106 低模游戏道具：炼金铁架台（Alchemist's Retort Stand）
Low-poly game alchemy retort stand: a heavy cast-iron base plate,
a vertical steel rod with a finial ball, a bosshead clamp with a
thumbscrew, a clamp arm holding a horizontal iron ring, an Erlenmeyer
flask wedged in the ring (amber liquid inside, cork stopper on top),
and an alcohol burner underneath the flask.
Game-asset standard, flat shading.
Overall ~0.30 m wide x ~0.18 m deep x ~0.59 m tall. Eevee beauty +
wireframe renders, .blend + note.
Run: blender --background --python 106-lowpoly-retort-stand.py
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


def make_box(name, center, size, mat):
    """Axis-aligned box, centre + full size (x, y, z)."""
    cx, cy, cz = center
    hx, hy, hz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    verts = [
        (cx - hx, cy - hy, cz - hz), (cx + hx, cy - hy, cz - hz),
        (cx + hx, cy + hy, cz - hz), (cx - hx, cy + hy, cz - hz),
        (cx - hx, cy - hy, cz + hz), (cx + hx, cy - hy, cz + hz),
        (cx + hx, cy + hy, cz + hz), (cx - hx, cy + hy, cz + hz),
    ]
    faces = [
        (0, 3, 2, 1),  # bottom
        (4, 5, 6, 7),  # top
        (0, 1, 5, 4),  # front (-Y)
        (3, 7, 6, 2),  # back (+Y)
        (0, 4, 7, 3),  # left (-X)
        (1, 2, 6, 5),  # right (+X)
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


def make_glass(name, color, alpha=0.35):
    """Stylized glass: Principled BSDF with alpha + dithered
    transparency (059/066)."""
    mat = solid_material(name, color, metallic=0.0, roughness=0.12)
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Alpha"].default_value = alpha
    mat.surface_render_method = 'DITHERED'
    return mat


def make_emissive(name, color, strength=3.0):
    """Emission material (glowing flame)."""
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
BASE_SIZE = (0.30, 0.18, 0.025)   # cast-iron base plate, z 0..0.025
BASE_CENTER = (0.0, 0.0, 0.0125)
ROD_X = -0.11                     # rod stands at the back edge of base
ROD_R = 0.011
ROD_Z0, ROD_Z1 = 0.025, 0.575
ROD_SIDES = 12
FINIAL_CENTER = (ROD_X, 0.0, 0.578)
FINIAL_R = 0.016
RING_Z = 0.35                     # iron ring height
RING_CENTER = (0.02, 0.0, RING_Z)
RING_MAJOR, RING_MINOR = 0.036, 0.006
RING_SEG, RING_MINOR_SEG = 24, 8
BOSS_CENTER = (ROD_X, 0.0, RING_Z)
BOSS_SIZE = (0.034, 0.028, 0.028)
ARM_P0 = (-0.095, 0.0, RING_Z)    # bosshead face -> ring outer edge
ARM_P1 = (-0.018, 0.0, RING_Z)
ARM_R = 0.0055
SCREW_P0 = (-0.127, 0.0, RING_Z)  # thumbscrew shank, along -X
SCREW_P1 = (-0.143, 0.0, RING_Z)
SCREW_R = 0.007
KNOB_P0 = (-0.143, 0.0, RING_Z)   # screw knob disc, along -X
KNOB_P1 = (-0.151, 0.0, RING_Z)
KNOB_R = 0.013
FLASK_X = 0.02
FLASK_PROFILE = [                 # Erlenmeyer flask, lathe (r, z)
    (0.020, 0.280), (0.048, 0.280), (0.050, 0.285), (0.046, 0.330),
    (0.030, 0.380), (0.018, 0.405), (0.016, 0.410), (0.016, 0.450),
    (0.018, 0.452),
]
FLASK_SIDES = 24
LIQUID_Z0, LIQUID_Z1 = 0.285, 0.330
LIQUID_R0, LIQUID_R1 = 0.042, 0.034
LIQUID_SIDES = 12
CORK_Z0, CORK_Z1 = 0.448, 0.470
CORK_R = 0.0175
BURNER_X = 0.02
BURNER_R, BURNER_Z0, BURNER_Z1 = 0.030, 0.025, 0.095
BURNER_SIDES = 16
BURNER_NECK_R = 0.012
BURNER_NECK_Z0, BURNER_NECK_Z1 = 0.095, 0.115
WICK_R = 0.005
WICK_Z0, WICK_Z1 = 0.115, 0.125
FLAME_Z0, FLAME_Z1 = 0.125, 0.190
FLAME_R0, FLAME_R1 = 0.012, 0.001


def main():
    clear_scene()
    make_world_gradient()
    add_ground()
    studio_lights(target=(0, 0, 0.25))

    iron = solid_material("Stand_Iron", (0.22, 0.22, 0.24),
                          metallic=0.7, roughness=0.5)
    steel = solid_material("Stand_Steel", (0.55, 0.58, 0.62),
                           metallic=0.9, roughness=0.3)
    brass = solid_material("Stand_Brass", (0.85, 0.62, 0.15),
                           metallic=0.8, roughness=0.35)
    cork = solid_material("Stand_Cork", (0.62, 0.45, 0.26),
                          metallic=0.0, roughness=0.9)
    wick = solid_material("Stand_Wick", (0.12, 0.10, 0.08),
                          metallic=0.0, roughness=0.95)
    glass = make_glass("Stand_Glass", (0.75, 0.88, 0.95), alpha=0.35)
    liquid = solid_material("Stand_Liquid", (0.85, 0.45, 0.10),
                            metallic=0.0, roughness=0.25)
    flame = make_emissive("Stand_Flame", (1.0, 0.55, 0.10), strength=3.0)

    parts = []
    lathe_parts = {}
    torus_parts = {}

    # --- cast-iron base plate ---
    base = make_box("Base", BASE_CENTER, BASE_SIZE, iron)
    parts.append(base)

    # --- vertical steel rod ---
    rod = tapered_cyl_z("Rod", ROD_Z0, ROD_Z1, ROD_R, ROD_R,
                        ROD_SIDES, steel)
    rod.location = (ROD_X, 0.0, 0.0)
    parts.append(rod)

    # --- finial ball on the rod top ---
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1,
                                          radius=FINIAL_R,
                                          location=FINIAL_CENTER)
    finial = bpy.context.active_object
    finial.name = "FinialBall"
    finial.data.materials.append(iron)
    flat_shade(finial)
    parts.append(finial)

    # --- bosshead clamp block on the rod ---
    boss = make_box("Bosshead", BOSS_CENTER, BOSS_SIZE, iron)
    parts.append(boss)

    # --- thumbscrew + knob (along -X, out of the bosshead) ---
    screw = cyl_between("Thumbscrew", SCREW_P0, SCREW_P1,
                        SCREW_R, SCREW_R, 10, steel)
    parts.append(screw)
    knob = cyl_between("ScrewKnob", KNOB_P0, KNOB_P1,
                       KNOB_R, KNOB_R, 12, brass)
    parts.append(knob)

    # --- clamp arm bosshead -> ring ---
    arm = cyl_between("ClampArm", ARM_P0, ARM_P1,
                      ARM_R, ARM_R, 10, steel)
    parts.append(arm)

    # --- iron ring (torus, horizontal) ---
    ring = torus_z("Ring", RING_MAJOR, RING_MINOR,
                   RING_SEG, RING_MINOR_SEG, iron)
    ring.location = RING_CENTER
    parts.append(ring)
    torus_parts["Ring"] = (ring, RING_SEG, RING_MINOR_SEG)

    # --- Erlenmeyer flask (lathe) ---
    flask = lathe_z("Flask", FLASK_PROFILE, FLASK_SIDES, glass,
                    cap_bottom=True, cap_top=True)
    flask.location = (FLASK_X, 0.0, 0.0)
    parts.append(flask)
    lathe_parts["Flask"] = (flask, FLASK_PROFILE, FLASK_SIDES)

    # --- amber liquid inside the flask ---
    liq = tapered_cyl_z("Liquid", LIQUID_Z0, LIQUID_Z1,
                        LIQUID_R0, LIQUID_R1, LIQUID_SIDES, liquid)
    liq.location = (FLASK_X, 0.0, 0.0)
    parts.append(liq)

    # --- cork stopper in the flask neck ---
    cork_obj = tapered_cyl_z("Cork", CORK_Z0, CORK_Z1, CORK_R, CORK_R,
                             12, cork)
    cork_obj.location = (FLASK_X, 0.0, 0.0)
    parts.append(cork_obj)

    # --- alcohol burner under the flask ---
    burner = tapered_cyl_z("Burner", BURNER_Z0, BURNER_Z1,
                           BURNER_R, BURNER_R, BURNER_SIDES, brass)
    burner.location = (BURNER_X, 0.0, 0.0)
    parts.append(burner)
    neck = tapered_cyl_z("BurnerNeck", BURNER_NECK_Z0, BURNER_NECK_Z1,
                         BURNER_NECK_R, BURNER_NECK_R, 10, brass)
    neck.location = (BURNER_X, 0.0, 0.0)
    parts.append(neck)
    wick_obj = tapered_cyl_z("Wick", WICK_Z0, WICK_Z1,
                             WICK_R, WICK_R, 8, wick)
    wick_obj.location = (BURNER_X, 0.0, 0.0)
    parts.append(wick_obj)
    flame_obj = tapered_cyl_z("Flame", FLAME_Z0, FLAME_Z1,
                              FLAME_R0, FLAME_R1, 12, flame)
    flame_obj.location = (BURNER_X, 0.0, 0.0)
    parts.append(flame_obj)

    # UV unwrap.
    for obj in parts:
        if obj.type == 'MESH':
            smart_uv_unwrap(obj)

    # Winding checks.
    torus_flipped = {}
    for name, (o, ms, ns) in torus_parts.items():
        torus_flipped[name] = check_torus_winding(o, ms, ns)
    print("STAND_WINDING_TORUS:",
          {k: len(v) for k, v in torus_flipped.items()})
    lathe_flipped = {}
    for name, (o, prof, sides) in lathe_parts.items():
        lathe_flipped[name] = check_lathe_winding(o, prof, sides)
    print("STAND_WINDING_LATHE:",
          {k: len(v) for k, v in lathe_flipped.items()})
    centroid_flipped = {}
    skip = set(torus_parts) | set(lathe_parts)
    for o in parts:
        if o.type == 'MESH' and o.name not in skip:
            centroid_flipped[o.name] = check_winding(o)
    print("STAND_WINDING_CENTROID:", centroid_flipped)

    # Measured gaps (no invented numbers).
    # Flask cone radius at ring height, by linear interpolation on
    # the profile segment (0.046, 0.330) -> (0.030, 0.380).
    t = (RING_Z - 0.330) / (0.380 - 0.330)
    flask_r_at_ring = 0.046 + t * (0.030 - 0.046)
    print("STAND_GAP flask r at ring z %.3f is %.4f vs ring inner r "
          "%.3f (ring embedded in flask wall %.4f)"
          % (RING_Z, flask_r_at_ring, RING_MAJOR - RING_MINOR,
             flask_r_at_ring - (RING_MAJOR - RING_MINOR)))
    print("STAND_GAP rod r %.3f vs bosshead half-x %.3f "
          "(rod embedded in bosshead)"
          % (ROD_R, BOSS_SIZE[0] / 2.0))
    print("STAND_GAP arm end x %.3f vs ring tube x %.3f..%.3f "
          "(arm embedded in ring tube)"
          % (ARM_P1[0], RING_CENTER[0] - RING_MAJOR - RING_MINOR,
             RING_CENTER[0] - RING_MAJOR + RING_MINOR))
    print("STAND_GAP screw shank x %.3f..%.3f vs bosshead face x %.3f "
          "(shank sticks out %.3f)"
          % (SCREW_P1[0], SCREW_P0[0], BOSS_CENTER[0] - BOSS_SIZE[0] / 2.0,
             (BOSS_CENTER[0] - BOSS_SIZE[0] / 2.0) - SCREW_P1[0]))
    print("STAND_GAP cork r %.4f vs flask neck r %.3f "
          "(cork protrudes %.4f); cork z %.3f..%.3f vs neck top z %.3f"
          % (CORK_R, FLASK_PROFILE[6][0], CORK_R - FLASK_PROFILE[6][0],
             CORK_Z0, CORK_Z1, FLASK_PROFILE[-1][1]))
    print("STAND_GAP liquid r %.3f..%.3f vs flask wall r %.3f..%.3f "
          "(liquid inside glass, gap %.3f..%.3f)"
          % (LIQUID_R0, LIQUID_R1, 0.050, 0.046,
             0.050 - LIQUID_R0, 0.046 - LIQUID_R1))
    print("STAND_GAP flame top z %.3f vs flask bottom z %.3f "
          "(flame-to-flask gap %.3f)"
          % (FLAME_Z1, FLASK_PROFILE[0][1], FLASK_PROFILE[0][1] - FLAME_Z1))
    print("STAND_GAP rod top z %.3f vs finial centre z %.3f r %.3f "
          "(finial bottom z %.3f, overlap %.3f)"
          % (ROD_Z1, FINIAL_CENTER[2], FINIAL_R,
             FINIAL_CENTER[2] - FINIAL_R,
             ROD_Z1 - (FINIAL_CENTER[2] - FINIAL_R)))
    print("STAND_GAP burner bottom z %.3f sits on base top z %.3f"
          % (BURNER_Z0, BASE_SIZE[2]))

    # Camera: auto-fit, target fill 78%. Front-right 3/4 view.
    cam = fit_camera_to_objects(parts, direction=(0.55, -0.85, 0.25),
                                lens=40.0, target_fill=0.78)
    setup_render(engine='BLENDER_EEVEE', res_x=1024, res_y=1024,
                 samples=64)

    render(os.path.join(ROOT, "renders",
                        "106-lowpoly-retort-stand.png"))
    bpy.ops.wm.save_as_mainfile(
        filepath=os.path.join(ROOT, "scenes",
                              "106-lowpoly-retort-stand.blend"))

    export_wireframe_segments(
        parts, cam, os.path.join("/tmp", "retort_stand_wire.json"))

    counts = {o.name: poly_count(o) for o in parts if o.type == 'MESH'}
    total = total_poly_count(parts)
    tris = sum(1 for o in parts if o.type == 'MESH'
               for p in o.data.polygons if len(p.vertices) == 3)
    quads = sum(1 for o in parts if o.type == 'MESH'
                for p in o.data.polygons if len(p.vertices) == 4)
    ngons = sum(1 for o in parts if o.type == 'MESH'
                for p in o.data.polygons if len(p.vertices) > 4)
    print("STAND_POLY total=%d tris=%d quads=%d ngons=%d"
          % (total, tris, quads, ngons))
    for name, c in counts.items():
        print("STAND_POLY %s=%d" % (name, c))
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for o in parts:
        if o.type != 'MESH':
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            mins = Vector(map(min, mins, w))
            maxs = Vector(map(max, maxs, w))
    print("STAND_SIZE: %.3f x %.3f x %.3f m" % (
        maxs.x - mins.x, maxs.y - mins.y, maxs.z - mins.z))

    note = os.path.join(ROOT, "scenes", "106-lowpoly-retort-stand.md")
    with open(note, "w", encoding="utf-8") as f:
        f.write("# 106 低模游戏道具：炼金铁架台\n\n")
        f.write("低多边形游戏道具资产，平面着色（flat shading），干净拓扑。"
                "铸铁底座上一根钢立杆，杆顶一颗铁球，杆身中部夹具座"
                "（bosshead）带蝶形螺丝，夹臂横出一枚铁环，铁环里楔着一"
                "只锥形烧瓶（瓶内琥珀药液、瓶口软木塞），烧瓶下方底座上"
                "一只酒精灯（灯芯 + 火焰）。接 047 炼金实验室场景的道具"
                "线；铁架台类首次——此前全是器皿/角色/场景件，带夹具与"
                "铁环的实验支架是新几何类型。\n\n")
        f.write("## 结构\n\n")
        f.write("- 底座（Base）：铸铁板 %.3f×%.3f×%.3f m，"
                "z 0–%.3f\n"
                % (BASE_SIZE[0], BASE_SIZE[1], BASE_SIZE[2],
                   BASE_SIZE[2]))
        f.write("- 立杆（Rod）：钢圆柱 r %.3f，z %.3f–%.3f，"
                "立于底座后沿 x %.3f\n"
                % (ROD_R, ROD_Z0, ROD_Z1, ROD_X))
        f.write("- 杆顶球（FinialBall）：二十面体铁球 r %.3f，"
                "中心 (%.3f, 0, %.3f)，与杆顶重叠 %.3f\n"
                % (FINIAL_R, FINIAL_CENTER[0], FINIAL_CENTER[2],
                   ROD_Z1 - (FINIAL_CENTER[2] - FINIAL_R)))
        f.write("- 夹具座（Bosshead）：铁盒 %.3f×%.3f×%.3f m，"
                "中心 (%.3f, 0, %.3f)，立杆穿过其中\n"
                % (BOSS_SIZE[0], BOSS_SIZE[1], BOSS_SIZE[2],
                   BOSS_CENTER[0], BOSS_CENTER[2]))
        f.write("- 蝶形螺丝（Thumbscrew + ScrewKnob）：螺杆 r %.3f 沿 -X "
                "探出夹具座 %.3f，旋钮盘 r %.3f\n"
                % (SCREW_R,
                   (BOSS_CENTER[0] - BOSS_SIZE[0] / 2.0) - SCREW_P1[0],
                   KNOB_R))
        f.write("- 夹臂（ClampArm）：钢圆柱 r %.3f，x %.3f–%.3f，"
                "连夹具座与铁环\n" % (ARM_R, ARM_P0[0], ARM_P1[0]))
        f.write("- 铁环（Ring）：圆环管，大环 r %.3f、小环 r %.3f，"
                "%d×%d 段，中心 (%.3f, 0, %.3f)\n"
                % (RING_MAJOR, RING_MINOR, RING_SEG, RING_MINOR_SEG,
                   RING_CENTER[0], RING_CENTER[2]))
        f.write("- 烧瓶（Flask）：锥形烧瓶车削件，%d 段，轮廓 %d 点，"
                "底 r %.3f、瓶口 r %.3f，z %.3f–%.3f；"
                "瓶身在铁环高度处 r %.4f，铁环内缘 r %.3f，"
                "环埋进瓶壁 %.4f（楔合支撑）\n"
                % (FLASK_SIDES, len(FLASK_PROFILE),
                   FLASK_PROFILE[1][0], FLASK_PROFILE[6][0],
                   FLASK_PROFILE[0][1], FLASK_PROFILE[-1][1],
                   flask_r_at_ring, RING_MAJOR - RING_MINOR,
                   flask_r_at_ring - (RING_MAJOR - RING_MINOR)))
        f.write("- 药液（Liquid）：锥形圆柱 r %.3f–%.3f，"
                "z %.3f–%.3f，琥珀色，藏于瓶内\n"
                % (LIQUID_R0, LIQUID_R1, LIQUID_Z0, LIQUID_Z1))
        f.write("- 软木塞（Cork）：圆柱 r %.4f，z %.3f–%.3f，"
                "瓶口 r %.3f，塞子探出瓶口 %.4f\n"
                % (CORK_R, CORK_Z0, CORK_Z1, FLASK_PROFILE[6][0],
                   CORK_R - FLASK_PROFILE[6][0]))
        f.write("- 酒精灯（Burner + BurnerNeck + Wick + Flame）："
                "黄铜灯体 r %.3f、z %.3f–%.3f，灯颈 r %.3f，"
                "灯芯 r %.3f，火焰锥 r %.3f–%.3f、"
                "z %.3f–%.3f，焰顶离瓶底 %.3f\n"
                % (BURNER_R, BURNER_Z0, BURNER_Z1, BURNER_NECK_R,
                   WICK_R, FLAME_R0, FLAME_R1, FLAME_Z0, FLAME_Z1,
                   FLASK_PROFILE[0][1] - FLAME_Z1))
        f.write("- 整体约 %.3f m 宽 × %.3f m 深 × %.3f m 高\n"
                % (maxs.x - mins.x, maxs.y - mins.y, maxs.z - mins.z))
        f.write("\n## 面数\n\n")
        f.write("- 总面数：%d（三角面 %d，四边面 %d，N-gon %d）\n"
                % (total, tris, quads, ngons))
        for name, c in counts.items():
            f.write("- %s：%d\n" % (name, c))
        f.write("\n## 绕向自检\n\n")
        f.write("圆环管（铁环）用圆环解析法线检查；烧瓶用车削轮廓段"
                "法线检查；其余凸部件（底座、立杆、杆顶球、夹具座、"
                "螺丝、旋钮、夹臂、药液、软木塞、酒精灯、灯颈、灯芯、"
                "火焰）用质心法检查。\n\n")
        for name, bad in torus_flipped.items():
            f.write("- %s：圆环解析法线检查，内翻面 %d\n"
                    % (name, len(bad)))
        for name, bad in lathe_flipped.items():
            f.write("- %s：车削轮廓段法线检查，内翻面 %d\n"
                    % (name, len(bad)))
        for name, n in centroid_flipped.items():
            f.write("- %s：内翻面 %d\n" % (name, n))
        f.write("\n## 实测间隙\n\n")
        f.write("- 烧瓶在铁环高度处 r %.4f，铁环内缘 r %.3f，"
                "环埋进瓶壁 %.4f（楔合支撑，设计意图）\n"
                % (flask_r_at_ring, RING_MAJOR - RING_MINOR,
                   flask_r_at_ring - (RING_MAJOR - RING_MINOR)))
        f.write("- 立杆 r %.3f 穿过夹具座（半宽 %.3f），埋合\n"
                % (ROD_R, BOSS_SIZE[0] / 2.0))
        f.write("- 夹臂末端 x %.3f 落在铁环管 x %.3f–%.3f 内，"
                "埋进环管\n"
                % (ARM_P1[0], RING_CENTER[0] - RING_MAJOR - RING_MINOR,
                   RING_CENTER[0] - RING_MAJOR + RING_MINOR))
        f.write("- 螺杆沿 -X 探出夹具座 %.3f，旋钮盘 r %.3f\n"
                % ((BOSS_CENTER[0] - BOSS_SIZE[0] / 2.0) - SCREW_P1[0],
                   KNOB_R))
        f.write("- 软木塞 r %.4f，大于瓶口 r %.3f，探出 %.4f；"
                "塞底 z %.3f 在瓶口顶 z %.3f 之下，塞进瓶口\n"
                % (CORK_R, FLASK_PROFILE[6][0],
                   CORK_R - FLASK_PROFILE[6][0],
                   CORK_Z0, FLASK_PROFILE[-1][1]))
        f.write("- 药液 r %.3f–%.3f，瓶壁 r %.3f–%.3f，"
                "液面离瓶壁 %.3f–%.3f\n"
                % (LIQUID_R0, LIQUID_R1, 0.050, 0.046,
                   0.050 - LIQUID_R0, 0.046 - LIQUID_R1))
        f.write("- 火焰顶 z %.3f，瓶底 z %.3f，焰顶离瓶底 %.3f\n"
                % (FLAME_Z1, FLASK_PROFILE[0][1],
                   FLASK_PROFILE[0][1] - FLAME_Z1))
        f.write("- 杆顶球底 z %.3f，杆顶 z %.3f，重叠 %.3f\n"
                % (FINIAL_CENTER[2] - FINIAL_R, ROD_Z1,
                   ROD_Z1 - (FINIAL_CENTER[2] - FINIAL_R)))
        f.write("- 酒精灯底 z %.3f，落在底座顶面 z %.3f\n"
                % (BURNER_Z0, BASE_SIZE[2]))
        f.write("\n## 材质\n\n")
        f.write("- Stand_Iron：底座 / 杆顶球 / 夹具座 / 铁环铸铁"
                "（metallic 0.7，roughness 0.5）\n")
        f.write("- Stand_Steel：立杆 / 螺杆 / 夹臂钢"
                "（metallic 0.9，roughness 0.3）\n")
        f.write("- Stand_Brass：旋钮 / 酒精灯黄铜"
                "（metallic 0.8，roughness 0.35）\n")
        f.write("- Stand_Glass：烧瓶淡蓝半透明（Alpha 0.35，"
                "dithered，roughness 0.12）\n")
        f.write("- Stand_Liquid：瓶内药液琥珀色（roughness 0.25）\n")
        f.write("- Stand_Cork：软木塞（roughness 0.9）\n")
        f.write("- Stand_Flame：火焰自发光橙（Emission 强度 3.0）\n\n")
        f.write("## 渲染\n\n")
        f.write("- Blender 5.3 / Eevee，1024x1024，三点式影棚灯光，40mm 镜头\n")
        f.write("- 相机自动取景（fit_camera_to_objects，目标填充 78%，"
                "方向 (0.55, -0.85, 0.25) 右前 3/4 视角；底座、立杆、"
                "铁环、烧瓶与酒精灯均可见）\n")
        f.write("- 线框图：同角度，美观渲染 + 真实投影边线叠加（可见边判定）\n")
        f.write("- 备注：玻璃与金属在影棚光下偏淡，是仓库既有影棚风格"
                "（同 053/058/059/068）\n")
    print("NOTE_WRITTEN:", note)


if __name__ == "__main__":
    main()
