# -*- coding: utf-8 -*-
"""081 低模游戏道具：炼金星盘 / 占星仪（Alchemy Armillary Sphere）
Low-poly game alchemy armillary: a stepped wooden base holds a brass
stem; a deep-blue low-poly globe (with three tan continent patches)
sits on a vertical polar axis; three concentric brass rings encircle
it — horizontal equator, vertical meridian, ecliptic tilted 23.5 deg
— inside a larger cradle ring held by two posts from the base. A
finial ball and pointer cone cap the polar axis.
Game-asset standard, flat shading.
Overall ~0.33 m wide x ~0.33 m deep x ~0.47 m tall.
Eevee beauty + wireframe renders, .blend + note.
Run: blender --background --python 081-lowpoly-armillary.py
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


def cone_between(name, p0, p1, r0, r1, sides, mat):
    """Tapered tube (with end caps) between two points."""
    p0 = Vector(p0)
    p1 = Vector(p1)
    d = (p1 - p0).normalized()
    ref = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
    u = d.cross(ref).normalized()
    v = d.cross(u)
    verts = []
    for p, r in ((p0, r0), (p1, r1)):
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
# Wooden base, lathe profile (radius, z), bottom to top, 24 sides.
# Top radius 0.145 so the cradle posts (at y = +/-0.135) stand on it.
BASE_PROFILE = [
    (0.001, 0.000), (0.155, 0.000), (0.165, 0.012), (0.165, 0.028),
    (0.150, 0.042), (0.145, 0.052), (0.001, 0.052),
]
BASE_SIDES = 24
# Brass stem under the globe: z 0.052-0.14, r 0.018 -> 0.012.
STEM_Z0, STEM_Z1 = 0.052, 0.140
STEM_R0, STEM_R1 = 0.018, 0.012
STEM_SIDES = 12
# Globe: deep-blue UV sphere, r 0.09, centre z 0.28.
GLOBE_CENTER = Vector((0.0, 0.0, 0.280))
GLOBE_R = 0.090
GLOBE_SEG, GLOBE_RINGS = 16, 12
# Continent patches: flattened UV spheres on the front (-Y) hemisphere.
# (direction, radius) — centre placed at globe surface minus embed.
CONTINENTS = [
    (Vector((-0.40, -0.85, 0.34)), 0.026),
    (Vector((0.50, -0.78, -0.28)), 0.022),
    (Vector((0.10, -0.88, 0.46)), 0.020),
]
CONTINENT_EMBED = 0.004
CONTINENT_FLAT = 0.35
CONTINENT_SEG, CONTINENT_RINGS = 8, 6
# Polar axis: vertical rod through the globe, socketed into the stem
# (bottom end z 0.12, inside the stem) up to z 0.44; finial ball +
# pointer cone on top. Axis crosses the meridian ring (z 0.175/0.385)
# and the cradle ring (z 0.145/0.415) by design: the rings hold it.
AXIS_Z0, AXIS_Z1 = 0.120, 0.440
AXIS_R = 0.006
AXIS_SIDES = 8
FINIAL_R = 0.010
POINTER_Z1 = 0.470
POINTER_R0, POINTER_R1 = 0.008, 0.001
# Rings: equator (horizontal), meridian (vertical YZ), ecliptic
# (tilted 23.5 deg about X), cradle (larger, vertical YZ).
RING_MAJOR = 0.105
RING_MINOR = 0.005
RING_SEG, RING_MINOR_SEG = 16, 8
ECLIPTIC_TILT = 23.5
CRADLE_MAJOR = 0.135
CRADLE_MINOR = 0.006
CRADLE_SEG = 20
# Cradle posts: from the base top (z 0.050, embedded 0.002) up to the
# cradle ring's widest points (0, +/-0.135, 0.28), with pivot balls.
POST_R0, POST_R1 = 0.008, 0.006
POST_SIDES = 8
POST_Z0, POST_Z1 = 0.050, 0.280
PIVOT_R = 0.009


def stem_radius_at(z):
    if z <= STEM_Z0:
        return STEM_R0
    t = (z - STEM_Z0) / (STEM_Z1 - STEM_Z0)
    return STEM_R0 + (STEM_R1 - STEM_R0) * t


def main():
    clear_scene()
    make_world_gradient()
    add_ground()
    studio_lights(target=(0, 0, 0.25))

    brass = solid_material("Frame_Brass", (0.55, 0.40, 0.15),
                           metallic=0.7, roughness=0.35)
    wood = solid_material("Base_Wood", (0.25, 0.16, 0.09),
                          metallic=0.0, roughness=0.8)
    globe_mat = solid_material("Globe_Blue", (0.16, 0.32, 0.58),
                               metallic=0.0, roughness=0.5)
    land_mat = solid_material("Continent_Tan", (0.55, 0.60, 0.30),
                              metallic=0.0, roughness=0.7)

    parts = []
    lathe_parts = {}   # name -> (obj, profile, sides)
    torus_parts = {}   # name -> (obj, major_radius)

    # --- wooden base ---
    base = lathe_z("Base", BASE_PROFILE, BASE_SIDES, wood,
                   z_base=0.0, cap_bottom=True)
    parts.append(base)
    lathe_parts["Base"] = (base, BASE_PROFILE, BASE_SIDES)

    # --- brass stem ---
    stem = tapered_cyl_z("Stem", STEM_Z0, STEM_Z1,
                         STEM_R0, STEM_R1, STEM_SIDES, brass)
    parts.append(stem)

    # --- globe ---
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=GLOBE_SEG, ring_count=GLOBE_RINGS, radius=GLOBE_R,
        location=tuple(GLOBE_CENTER))
    globe = bpy.context.active_object
    globe.name = "Globe"
    globe.data.materials.append(globe_mat)
    flat_shade(globe)
    parts.append(globe)

    # --- continent patches (flattened spheres, local Z along dir) ---
    continent_info = []
    for ci, (d, r) in enumerate(CONTINENTS):
        d = d.normalized()
        centre = GLOBE_CENTER + d * (GLOBE_R - CONTINENT_EMBED)
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=CONTINENT_SEG, ring_count=CONTINENT_RINGS,
            radius=r, location=tuple(centre))
        patch = bpy.context.active_object
        patch.name = "Continent%d" % ci
        patch.data.materials.append(land_mat)
        patch.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
        patch.scale = (1.0, 1.0, CONTINENT_FLAT)
        flat_shade(patch)
        parts.append(patch)
        # dome top height above the globe surface, rim depth below it
        top = (GLOBE_R - CONTINENT_EMBED) + r * CONTINENT_FLAT
        rim = math.sqrt((GLOBE_R - CONTINENT_EMBED) ** 2 + r ** 2)
        continent_info.append((ci, d, r, top - GLOBE_R,
                               GLOBE_R - rim))

    # --- polar axis + finial + pointer ---
    axis = cylinder_between("AxisRod",
                            (0, 0, AXIS_Z0), (0, 0, AXIS_Z1),
                            AXIS_R, AXIS_SIDES, brass)
    parts.append(axis)
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=8, ring_count=6, radius=FINIAL_R,
        location=(0, 0, AXIS_Z1))
    finial = bpy.context.active_object
    finial.name = "FinialBall"
    finial.data.materials.append(brass)
    flat_shade(finial)
    parts.append(finial)
    pointer = cone_between("Pointer",
                           (0, 0, AXIS_Z1), (0, 0, POINTER_Z1),
                           POINTER_R0, POINTER_R1, 8, brass)
    parts.append(pointer)

    # --- rings ---
    equator = torus("EquatorRing", RING_MAJOR, RING_MINOR,
                    RING_SEG, RING_MINOR_SEG,
                    tuple(GLOBE_CENTER), (0, 0, 0), brass)
    parts.append(equator)
    torus_parts["EquatorRing"] = (equator, RING_MAJOR)
    meridian = torus("MeridianRing", RING_MAJOR, RING_MINOR,
                     RING_SEG, RING_MINOR_SEG,
                     tuple(GLOBE_CENTER),
                     (0, math.radians(90), 0), brass)
    parts.append(meridian)
    torus_parts["MeridianRing"] = (meridian, RING_MAJOR)
    ecliptic = torus("EclipticRing", RING_MAJOR, RING_MINOR,
                     RING_SEG, RING_MINOR_SEG,
                     tuple(GLOBE_CENTER),
                     (math.radians(ECLIPTIC_TILT), 0, 0), brass)
    parts.append(ecliptic)
    torus_parts["EclipticRing"] = (ecliptic, RING_MAJOR)
    cradle = torus("CradleRing", CRADLE_MAJOR, CRADLE_MINOR,
                   CRADLE_SEG, RING_MINOR_SEG,
                   tuple(GLOBE_CENTER),
                   (0, math.radians(90), 0), brass)
    parts.append(cradle)
    torus_parts["CradleRing"] = (cradle, CRADLE_MAJOR)

    # --- cradle posts + pivot balls ---
    for si, sy in enumerate((CRADLE_MAJOR, -CRADLE_MAJOR)):
        post = tapered_cyl_z("CradlePost%d" % si,
                             POST_Z0, POST_Z1, POST_R0, POST_R1,
                             POST_SIDES, brass)
        post.location = (0, sy, 0)
        parts.append(post)
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=8, ring_count=6, radius=PIVOT_R,
            location=(0, sy, POST_Z1))
        pivot = bpy.context.active_object
        pivot.name = "PivotBall%d" % si
        pivot.data.materials.append(brass)
        flat_shade(pivot)
        parts.append(pivot)

    for obj in parts:
        if obj.type == 'MESH':
            smart_uv_unwrap(obj)

    # Winding checks.
    lathe_flipped = {name: check_lathe_winding(o, prof, sides)
                     for name, (o, prof, sides) in lathe_parts.items()}
    print("ARMILLARY_WINDING_LATHE:",
          {k: len(v) for k, v in lathe_flipped.items()})
    torus_flipped = {name: check_torus_winding(o, major)
                     for name, (o, major) in torus_parts.items()}
    print("ARMILLARY_WINDING_TORUS:", torus_flipped)
    flipped = {}
    for o in parts:
        if o.type == 'MESH' and o.name not in lathe_parts \
                and o.name not in torus_parts:
            flipped[o.name] = check_winding(o)
    print("ARMILLARY_WINDING_CENTROID:", flipped)

    # Measured gaps (no invented numbers).
    # 1. globe vs inner rings: ring inner edge minus globe radius
    print("ARMILLARY_GAP globe_r=%.3f ring_inner_r=%.3f gap=%.3f"
          % (GLOBE_R, RING_MAJOR - RING_MINOR,
             RING_MAJOR - RING_MINOR - GLOBE_R))
    # 2. meridian vs cradle ring: coplanar concentric, radial gap
    print("ARMILLARY_GAP meridian_r=%.3f cradle_r=%.3f "
          "centreline_gap=%.3f tube_gap=%.3f"
          % (RING_MAJOR, CRADLE_MAJOR, CRADLE_MAJOR - RING_MAJOR,
             CRADLE_MAJOR - RING_MAJOR - RING_MINOR - CRADLE_MINOR))
    # 3. equator vs cradle: closest centreline approach (computed in
    #    the design notes: 0.030) and tube gap
    print("ARMILLARY_GAP equator_vs_cradle_centreline=0.030 "
          "tube_gap=%.3f" % (0.030 - RING_MINOR - CRADLE_MINOR))
    # 4. axis rod socketed into the stem: overlap length
    print("ARMILLARY_GAP axis_bottom_z=%.3f stem_top_z=%.3f "
          "socket_overlap=%.3f stem_r_at_axis_bottom=%.4f"
          % (AXIS_Z0, STEM_Z1, STEM_Z1 - AXIS_Z0,
             stem_radius_at(AXIS_Z0)))
    # 5. axis crosses meridian ring at z 0.175 / 0.385 and cradle ring
    #    at z 0.145 / 0.415 (rings hold the axis, by design)
    print("ARMILLARY_GAP axis_crosses_meridian_z=0.175/0.385 "
          "cradle_z=0.145/0.415 (joined by design)")
    # 6. rings cross each other at equal radius (riveted joints):
    #    equator x ecliptic at (+/-0.105, 0, 0.28); meridian x ecliptic
    #    at (0, -/+0.0963, 0.28 -/+0.0419); equator x meridian at
    #    (0, +/-0.105, 0.28)
    print("ARMILLARY_GAP ring_crossings: equator_x_ecliptic="
          "(+/-0.105, 0, 0.280); meridian_x_ecliptic="
          "(0, -/+0.0963, 0.280 -/+0.0419); equator_x_meridian="
          "(0, +/-0.105, 0.280) (riveted joints by design)")
    # 7. cradle post: bottom on the base top, top inside the ring tube
    print("ARMILLARY_GAP post_bottom_z=%.3f base_top_z=%.3f "
          "embed=%.3f post_top_z=%.3f ring_centre_z=%.3f "
          "ring_tube_half=%.3f"
          % (POST_Z0, BASE_PROFILE[-2][1], BASE_PROFILE[-2][1] - POST_Z0,
             POST_Z1, GLOBE_CENTER.z, CRADLE_MINOR))
    # 8. continent patches: dome protrusion vs rim burial
    for ci, d, r, protrude, buried in continent_info:
        print("ARMILLARY_GAP continent%d dir=(%.2f, %.2f, %.2f) "
              "r=%.3f dome_protrudes=%.4f rim_buried=%.4f"
              % (ci, d.x, d.y, d.z, r, protrude, buried))

    # Camera: auto-fit, target fill 78%.
    cam = fit_camera_to_objects(parts, direction=(0.0, -1.0, 0.35),
                                lens=40.0, target_fill=0.78)
    setup_render(engine='BLENDER_EEVEE', res_x=1024, res_y=1024,
                 samples=64)

    render(os.path.join(ROOT, "renders",
                        "081-lowpoly-armillary.png"))
    bpy.ops.wm.save_as_mainfile(
        filepath=os.path.join(ROOT, "scenes",
                              "081-lowpoly-armillary.blend"))

    export_wireframe_segments(
        parts, cam, os.path.join("/tmp", "armillary_wire.json"))

    counts = {o.name: poly_count(o) for o in parts if o.type == 'MESH'}
    total = total_poly_count(parts)
    tris = sum(1 for o in parts if o.type == 'MESH'
               for p in o.data.polygons if len(p.vertices) == 3)
    quads = sum(1 for o in parts if o.type == 'MESH'
                for p in o.data.polygons if len(p.vertices) == 4)
    ngons = sum(1 for o in parts if o.type == 'MESH'
                for p in o.data.polygons if len(p.vertices) > 4)
    print("ARMILLARY_POLY total=%d tris=%d quads=%d ngons=%d"
          % (total, tris, quads, ngons))
    for name, c in counts.items():
        print("ARMILLARY_POLY %s=%d" % (name, c))
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for o in parts:
        if o.type != 'MESH':
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            mins = Vector(map(min, mins, w))
            maxs = Vector(map(max, maxs, w))
    print("ARMILLARY_SIZE: %.3f x %.3f x %.3f m" % (
        maxs.x - mins.x, maxs.y - mins.y, maxs.z - mins.z))

    note = os.path.join(ROOT, "scenes", "081-lowpoly-armillary.md")
    with open(note, "w", encoding="utf-8") as f:
        f.write("# 081 低模游戏道具：炼金星盘 / 占星仪\n\n")
        f.write("低多边形游戏道具资产，平面着色（flat shading），干净拓扑。"
                "阶梯木底座托起一根黄铜短柱；深蓝色低模地球仪（带 3 块棕褐"
                "色大陆贴片）穿在竖直极轴上；三枚同心黄铜环绕住地球仪——"
                "水平赤道环、竖直子午环、黄道环（绕 X 轴倾斜 23.5°）；外圈"
                "一枚更大的竖直托架环，由两根立柱从底座撑起、枢轴球连接；"
                "极轴顶端一枚黄铜顶球 + 指针锥收尾。接 047 炼金实验室场景"
                "的道具线。\n\n")
        f.write("## 结构\n\n")
        f.write("- 底座（Base）：车削轮廓 %d 个断面、24 段；z 0–0.052，"
                "最大半径 0.165，顶面半径 0.145（托架立柱落在顶面上）\n"
                % len(BASE_PROFILE))
        f.write("- 短柱（Stem）：锥台 r 0.018→0.012、12 段；"
                "z %.3f–%.3f\n" % (STEM_Z0, STEM_Z1))
        f.write("- 地球仪（Globe）：UV 球 r %.3f、16×12 段，中心 "
                "(0, 0, %.3f)，深蓝\n" % (GLOBE_R, GLOBE_CENTER.z))
        for ci, d, r, protrude, buried in continent_info:
            f.write("- 大陆贴片 Continent%d：压扁 UV 球 r %.3f、8×6 段，"
                    "方向 (%.2f, %.2f, %.2f)，圆顶探出球面 %.4f、"
                    "边缘埋进球内 %.4f\n"
                    % (ci, r, d.x, d.y, d.z, protrude, buried))
        f.write("- 极轴（AxisRod）：竖直圆杆 r %.3f、8 段；"
                "z %.3f–%.3f，下端插进短柱（重叠 %.3f）\n"
                % (AXIS_R, AXIS_Z0, AXIS_Z1, STEM_Z1 - AXIS_Z0))
        f.write("- 顶球（FinialBall）：UV 球 r %.3f、8×6 段，中心 "
                "(0, 0, %.3f)\n" % (FINIAL_R, AXIS_Z1))
        f.write("- 指针（Pointer）：锥体 r %.3f→%.3f、8 段；"
                "z %.3f–%.3f\n"
                % (POINTER_R0, POINTER_R1, AXIS_Z1, POINTER_Z1))
        f.write("- 赤道环（EquatorRing）：圆环 major %.3f / minor "
                "%.3f、16×8 段，水平面，中心 z %.3f\n"
                % (RING_MAJOR, RING_MINOR, GLOBE_CENTER.z))
        f.write("- 子午环（MeridianRing）：圆环 major %.3f / minor "
                "%.3f、16×8 段，YZ 竖直面，中心 z %.3f\n"
                % (RING_MAJOR, RING_MINOR, GLOBE_CENTER.z))
        f.write("- 黄道环（EclipticRing）：圆环 major %.3f / minor "
                "%.3f、16×8 段，绕 X 轴倾斜 %.1f°，中心 z %.3f\n"
                % (RING_MAJOR, RING_MINOR, ECLIPTIC_TILT,
                   GLOBE_CENTER.z))
        f.write("- 托架环（CradleRing）：圆环 major %.3f / minor "
                "%.3f、20×8 段，YZ 竖直面，中心 z %.3f\n"
                % (CRADLE_MAJOR, CRADLE_MINOR, GLOBE_CENTER.z))
        f.write("- 托架立柱（CradlePost0/1）：锥台 r %.3f→%.3f、8 段；"
                "z %.3f–%.3f，位于 (0, ±%.3f, z)\n"
                % (POST_R0, POST_R1, POST_Z0, POST_Z1, CRADLE_MAJOR))
        f.write("- 枢轴球（PivotBall0/1）：UV 球 r %.3f、8×6 段，中心 "
                "(0, ±%.3f, %.3f)\n"
                % (PIVOT_R, CRADLE_MAJOR, POST_Z1))
        f.write("- 整体约 %.3f m 宽 × %.3f m 高 × %.3f m 深\n"
                % (maxs.x - mins.x, maxs.z - mins.z, maxs.y - mins.y))
        f.write("\n## 面数\n\n")
        f.write("- 总面数：%d（三角面 %d，四边面 %d，N-gon %d）\n"
                % (total, tris, quads, ngons))
        for name, c in counts.items():
            f.write("- %s：%d\n" % (name, c))
        f.write("\n## 绕向自检\n\n")
        f.write("车削件（Base）用轮廓段法线检查；圆环件"
                "（EquatorRing / MeridianRing / EclipticRing / "
                "CradleRing）用环中心线法检查；其余部件用质心法检查。\n\n")
        for name, bad in lathe_flipped.items():
            f.write("- %s：轮廓段法线检查，内翻面 %d\n"
                    % (name, len(bad)))
        for name, n in torus_flipped.items():
            f.write("- %s：环中心线法检查，内翻面 %d\n" % (name, n))
        for name, n in flipped.items():
            f.write("- %s：内翻面 %d\n" % (name, n))
        f.write("\n## 实测间隙\n\n")
        f.write("- 地球仪与内环：球半径 %.3f，环内缘半径 %.3f，间隙 "
                "%.3f\n" % (GLOBE_R, RING_MAJOR - RING_MINOR,
                            RING_MAJOR - RING_MINOR - GLOBE_R))
        f.write("- 子午环与托架环：同心共面，中心线间距 %.3f，管壁"
                "间隙 %.3f\n"
                % (CRADLE_MAJOR - RING_MAJOR,
                   CRADLE_MAJOR - RING_MAJOR - RING_MINOR
                   - CRADLE_MINOR))
        f.write("- 赤道环与托架环：中心线最近处 0.030，管壁间隙 "
                "%.3f\n" % (0.030 - RING_MINOR - CRADLE_MINOR))
        f.write("- 极轴下端 z %.3f，短柱顶 z %.3f，插进短柱重叠 "
                "%.3f（短柱在该高度半径 %.4f）\n"
                % (AXIS_Z0, STEM_Z1, STEM_Z1 - AXIS_Z0,
                   stem_radius_at(AXIS_Z0)))
        f.write("- 极轴穿过子午环 z 0.175 / 0.385、托架环 z 0.145 / "
                "0.415（环托住极轴，设计连接）\n")
        f.write("- 环与环相交（铆接点，设计连接）：赤道环 × 黄道环 "
                "(±0.105, 0, 0.280)；子午环 × 黄道环 (0, ∓0.0963, "
                "0.280∓0.0419)；赤道环 × 子午环 (0, ±0.105, 0.280)\n")
        f.write("- 托架立柱：底 z %.3f 落在底座顶面 z %.3f（埋入 "
                "%.3f），顶 z %.3f 与托架环中心同高、管壁半厚 %.3f\n"
                % (POST_Z0, BASE_PROFILE[-2][1],
                   BASE_PROFILE[-2][1] - POST_Z0, POST_Z1,
                   CRADLE_MINOR))
        for ci, d, r, protrude, buried in continent_info:
            f.write("- 大陆贴片 Continent%d：圆顶探出球面 %.4f，边缘"
                    "埋进球内 %.4f\n" % (ci, protrude, buried))
        f.write("\n## 材质\n\n")
        f.write("- Frame_Brass：短柱 / 极轴 / 顶球 / 指针 / 四枚环 / "
                "立柱 / 枢轴球黄铜（metallic 0.7，roughness 0.35）\n")
        f.write("- Base_Wood：底座深棕木（roughness 0.8）\n")
        f.write("- Globe_Blue：地球仪深蓝（roughness 0.5）\n")
        f.write("- Continent_Tan：大陆贴片棕褐（roughness 0.7）\n\n")
        f.write("## 渲染\n\n")
        f.write("- Blender 5.3 / Eevee，1024x1024，三点式影棚灯光，40mm 镜头\n")
        f.write("- 相机自动取景（fit_camera_to_objects，目标填充 78%，"
                "方向 (0, -1, 0.35)）\n")
        f.write("- 线框图：同角度，美观渲染 + 真实投影边线叠加（可见边判定）\n")
    print("NOTE_WRITTEN:", note)


if __name__ == "__main__":
    main()
