# -*- coding: utf-8 -*-
"""084 低模游戏道具：炼金符文法阵（Alchemy Rune Circle）
Low-poly game alchemy rune circle: a flat stone disc lying on the
ground (z=0) carries three concentric gold rings, a six-pointed star
(hexagram, two overlapping triangles) whose vertices touch the inner
ring, 24 raised rune ticks between the middle and outer rings
(alternating radial bars and diamonds), and a small centre disc with
a raised dot. All runes are raised geometry, not texture.
Game-asset standard, flat shading. First flat ground-piece in the
repo (previous items were all vessels / characters / furniture).
Overall ~1.06 m diameter x ~0.026 m tall.
Eevee beauty + wireframe renders, .blend + note.
Run: blender --background --python 084-lowpoly-rune-circle.py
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


def annulus_plate(name, r_inner, r_outer, z0, z1, sides, mat):
    """Flat ring plate: top/bottom annulus faces + outer/inner walls.
    Vertex rings: 0 bottom-outer, 1 top-outer, 2 bottom-inner,
    3 top-inner (each `sides` verts, angle CCW from +X)."""
    verts = []
    for z, r in ((z0, r_outer), (z1, r_outer),
                 (z0, r_inner), (z1, r_inner)):
        for i in range(sides):
            ang = 2.0 * math.pi * i / sides
            verts.append((r * math.cos(ang), r * math.sin(ang), z))
    faces = []
    N = sides
    for i in range(sides):
        j = (i + 1) % sides
        # top annulus (+Z): outer CCW -> inner
        faces.append((N + i, N + j, 3 * N + j, 3 * N + i))
        # bottom annulus (-Z): reversed
        faces.append((j, i, 2 * N + i, 2 * N + j))
        # outer wall (outward): as tapered_cyl_z side
        faces.append((i, j, N + j, N + i))
        # inner wall (inward): reversed side
        faces.append((2 * N + j, 2 * N + i, 3 * N + i, 3 * N + j))
    return mesh_from_data(name, verts, faces, mat)


def bar_between(name, p0, p1, width, z0, z1, mat):
    """Flat rectangular bar in the XY plane from p0 to p1 (2D points),
    `width` across, z0..z1 tall. 8-vertex box, convex: centroid
    winding check applies."""
    p0 = Vector((p0[0], p0[1], 0.0))
    p1 = Vector((p1[0], p1[1], 0.0))
    d = (p1 - p0)
    length = d.length
    d = d.normalized()
    perp = Vector((-d.y, d.x, 0.0)) * (width / 2.0)
    mid = (p0 + p1) / 2.0
    # corners: bottom ring (z0) then top ring (z1), CCW from above
    c = [mid - d * (length / 2.0) - perp,
         mid + d * (length / 2.0) - perp,
         mid + d * (length / 2.0) + perp,
         mid - d * (length / 2.0) + perp]
    verts = [(v.x, v.y, z0) for v in c] + [(v.x, v.y, z1) for v in c]
    faces = [
        (3, 2, 1, 0),          # bottom (-Z)
        (4, 5, 6, 7),          # top (+Z)
        (0, 1, 5, 4),          # side -perp
        (1, 2, 6, 5),          # side +d end
        (2, 3, 7, 6),          # side +perp
        (3, 0, 4, 7),          # side -d end
    ]
    return mesh_from_data(name, verts, faces, mat)


def diamond_prism(name, centre, diag, z0, z1, mat, rot=0.0):
    """Small flat diamond (square rotated 45 deg in plan) prism:
    `diag` is the corner-to-corner diagonal. `rot` rotates the
    diamond in the XY plane."""
    cx, cy = centre
    half = diag / 2.0
    pts = []
    for k in range(4):
        ang = rot + math.pi / 2.0 * k
        pts.append((cx + half * math.cos(ang), cy + half * math.sin(ang)))
    verts = [(x, y, z0) for x, y in pts] + [(x, y, z1) for x, y in pts]
    faces = [
        (3, 2, 1, 0),
        (4, 5, 6, 7),
        (0, 1, 5, 4),
        (1, 2, 6, 5),
        (2, 3, 7, 6),
        (3, 0, 4, 7),
    ]
    return mesh_from_data(name, verts, faces, mat)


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


def check_annulus_winding(obj, r_inner, r_outer, z0, z1):
    """Winding check for an annulus plate, in local space.
    Expected normal per face centre: top face +Z (centre z == z1),
    bottom face -Z (centre z == z0), outer wall outward radial,
    inner wall inward radial (side faces sit at mid height)."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    flipped = 0
    mid_r = (r_inner + r_outer) / 2.0
    for f in bm.faces:
        c = f.calc_center_median()
        r = math.hypot(c.x, c.y)
        if abs(c.z - z1) < 1e-6:
            exp = Vector((0, 0, 1))
        elif abs(c.z - z0) < 1e-6:
            exp = Vector((0, 0, -1))
        elif r > mid_r:
            exp = Vector((c.x / r, c.y / r, 0))
        else:
            exp = Vector((-c.x / r, -c.y / r, 0))
        if f.normal.normalized().dot(exp) < -0.001:
            flipped += 1
    bm.free()
    return flipped


# --- dimensions (metres) ---
# Stone base disc: lathe profile (radius, z), chamfered rim, 48 sides.
BASE_PROFILE = [
    (0.001, 0.000), (0.600, 0.000), (0.600, 0.008),
    (0.580, 0.012), (0.001, 0.012),
]
BASE_SIDES = 48
BASE_TOP_Z = 0.012
# Three concentric gold rings (annulus plates on the base top).
# (name, r_inner, r_outer, sides)
RINGS = [
    ("RingOuter", 0.500, 0.530, 48),
    ("RingMiddle", 0.380, 0.410, 40),
    ("RingInner", 0.240, 0.270, 32),
]
RING_Z0, RING_Z1 = BASE_TOP_Z, 0.020
# Hexagram: two triangles inscribed in the inner ring (vertex radius
# = inner ring inner radius, so vertices touch the ring).
HEX_R = 0.240
HEX_BAR_W = 0.020
HEX_Z0 = BASE_TOP_Z
HEX_Z1_A = 0.020   # triangle A
HEX_Z1_B = 0.021   # triangle B, 0.001 taller: kills z-fighting where
# the two triangles cross (their top faces would otherwise be coplanar)
TRI_A = (90.0, 210.0, 330.0)
TRI_B = (270.0, 30.0, 150.0)
# Rune ticks x24 between middle ring (outer 0.410) and outer ring
# (inner 0.500): radial span 0.43-0.48, centre radius 0.455.
# Alternating radial bars and diamonds, every 15 deg.
RUNE_COUNT = 24
RUNE_R = 0.455
RUNE_BAR_LEN = 0.050   # radial
RUNE_BAR_W = 0.014
RUNE_DIAMOND_DIAG = 0.035
RUNE_Z0, RUNE_Z1 = BASE_TOP_Z, 0.020
# Centre disc + dot.
CENTRE_R = 0.060
CENTRE_SIDES = 24
CENTRE_Z0, CENTRE_Z1 = BASE_TOP_Z, 0.020
DOT_R = 0.022
DOT_SIDES = 12
DOT_Z0, DOT_Z1 = BASE_TOP_Z, 0.026


def tri_vertices(angles_deg):
    pts = []
    for a in angles_deg:
        t = math.radians(a)
        pts.append((HEX_R * math.cos(t), HEX_R * math.sin(t)))
    return pts


def main():
    clear_scene()
    make_world_gradient()
    add_ground()
    studio_lights(target=(0, 0, 0.02))

    stone = solid_material("Base_Stone", (0.16, 0.17, 0.22),
                           metallic=0.0, roughness=0.85)
    gold = solid_material("Ring_Gold", (0.85, 0.62, 0.15),
                          metallic=0.8, roughness=0.35)
    arcane = solid_material("Hex_Arcane", (0.15, 0.65, 0.70),
                            metallic=0.2, roughness=0.4)

    parts = []
    lathe_parts = {}
    annulus_parts = {}

    # --- stone base disc ---
    base = lathe_z("BaseDisc", BASE_PROFILE, BASE_SIDES, stone,
                   z_base=0.0, cap_bottom=True)
    parts.append(base)
    lathe_parts["BaseDisc"] = (base, BASE_PROFILE, BASE_SIDES)

    # --- three concentric rings ---
    for name, r_in, r_out, sides in RINGS:
        ring = annulus_plate(name, r_in, r_out, RING_Z0, RING_Z1,
                             sides, gold)
        parts.append(ring)
        annulus_parts[name] = (ring, r_in, r_out, RING_Z0, RING_Z1)

    # --- hexagram (two triangles) ---
    hex_info = []
    for tri_i, (angles, z1) in enumerate(
            ((TRI_A, HEX_Z1_A), (TRI_B, HEX_Z1_B))):
        pts = tri_vertices(angles)
        for side_i in range(3):
            p0 = pts[side_i]
            p1 = pts[(side_i + 1) % 3]
            bar = bar_between("HexBar_T%d_%d" % (tri_i, side_i),
                              p0, p1, HEX_BAR_W, HEX_Z0, z1, arcane)
            parts.append(bar)
        hex_info.append((tri_i, pts, z1))

    # --- 24 rune ticks between middle and outer rings ---
    rune_info = []
    for k in range(RUNE_COUNT):
        ang = 2.0 * math.pi * k / RUNE_COUNT
        cx, cy = RUNE_R * math.cos(ang), RUNE_R * math.sin(ang)
        if k % 2 == 0:
            # radial bar: long axis along the radius
            half = RUNE_BAR_LEN / 2.0
            ux, uy = math.cos(ang), math.sin(ang)
            p0 = (cx - ux * half, cy - uy * half)
            p1 = (cx + ux * half, cy + uy * half)
            tick = bar_between("RuneBar_%02d" % k, p0, p1,
                               RUNE_BAR_W, RUNE_Z0, RUNE_Z1, gold)
            rune_info.append((k, "bar", ang))
        else:
            # diamond, one diagonal along the radius
            tick = diamond_prism("RuneDiamond_%02d" % k, (cx, cy),
                                 RUNE_DIAMOND_DIAG, RUNE_Z0, RUNE_Z1,
                                 gold, rot=ang)
            rune_info.append((k, "diamond", ang))
        parts.append(tick)

    # --- centre disc + dot ---
    centre = tapered_cyl_z("CentreDisc", CENTRE_Z0, CENTRE_Z1,
                           CENTRE_R, CENTRE_R, CENTRE_SIDES, gold)
    parts.append(centre)
    dot = tapered_cyl_z("CentreDot", DOT_Z0, DOT_Z1,
                        DOT_R, DOT_R, DOT_SIDES, arcane)
    parts.append(dot)

    for obj in parts:
        if obj.type == 'MESH':
            smart_uv_unwrap(obj)

    # Winding checks.
    lathe_flipped = {name: check_lathe_winding(o, prof, sides)
                     for name, (o, prof, sides) in lathe_parts.items()}
    print("RUNE_WINDING_LATHE:",
          {k: len(v) for k, v in lathe_flipped.items()})
    annulus_flipped = {name: check_annulus_winding(o, r_in, r_out, z0, z1)
                       for name, (o, r_in, r_out, z0, z1)
                       in annulus_parts.items()}
    print("RUNE_WINDING_ANNULUS:", annulus_flipped)
    flipped = {}
    for o in parts:
        if o.type == 'MESH' and o.name not in lathe_parts \
                and o.name not in annulus_parts:
            flipped[o.name] = check_winding(o)
    print("RUNE_WINDING_CENTROID:", flipped)

    # Measured gaps (no invented numbers).
    # 1. ring concentricity: all three rings centred on (0, 0) by
    #    construction; radial gaps between adjacent rings
    print("RUNE_GAP rings_concentric centre=(0,0,0) "
          "outer_in=%.3f middle_out=%.3f gap=%.3f"
          % (RINGS[0][1], RINGS[1][2], RINGS[0][1] - RINGS[1][2]))
    print("RUNE_GAP middle_in=%.3f inner_out=%.3f gap=%.3f"
          % (RINGS[1][1], RINGS[2][2], RINGS[1][1] - RINGS[2][2]))
    # 2. hexagram vertices touch the inner ring inner edge
    print("RUNE_GAP hex_vertex_r=%.3f inner_ring_in=%.3f gap=%.3f "
          "(vertices touch the ring by design)"
          % (HEX_R, RINGS[2][1], HEX_R - RINGS[2][1]))
    # 3. rune ticks sit between the rings with clearance both sides
    print("RUNE_GAP rune_radial_span=%.3f-%.3f middle_out=%.3f "
          "outer_in=%.3f clear_inner=%.3f clear_outer=%.3f"
          % (RUNE_R - RUNE_BAR_LEN / 2.0, RUNE_R + RUNE_BAR_LEN / 2.0,
             RINGS[1][2], RINGS[0][1],
             (RUNE_R - RUNE_BAR_LEN / 2.0) - RINGS[1][2],
             RINGS[0][1] - (RUNE_R + RUNE_BAR_LEN / 2.0)))
    # 4. centre disc vs inner ring
    print("RUNE_GAP centre_r=%.3f inner_ring_in=%.3f gap=%.3f"
          % (CENTRE_R, RINGS[2][1], RINGS[2][1] - CENTRE_R))
    # 5. everything sits on the base top; base sits on the ground
    print("RUNE_GAP base_bottom_z=0.000 base_top_z=%.3f "
          "rings/runes/hex_bottom_z=%.3f (flush on base top)"
          % (BASE_TOP_Z, RING_Z0))
    # 6. hexagram triangle B 0.001 taller than A (no z-fighting at
    #    the 6 crossings)
    print("RUNE_GAP hex_triA_top_z=%.3f hex_triB_top_z=%.3f "
          "step=%.3f" % (HEX_Z1_A, HEX_Z1_B, HEX_Z1_B - HEX_Z1_A))
    # 7. hexagram side length (equilateral triangle, r=0.24)
    print("RUNE_GAP hex_side_len=%.4f (r*sqrt(3))"
          % (HEX_R * math.sqrt(3.0)))
    # 8. rune angular spacing
    print("RUNE_GAP rune_count=%d angular_spacing=%.1f deg "
          "bars=%d diamonds=%d"
          % (RUNE_COUNT, 360.0 / RUNE_COUNT,
             sum(1 for _, t, _ in rune_info if t == "bar"),
             sum(1 for _, t, _ in rune_info if t == "diamond")))

    # Camera: auto-fit, high angle (flat ground piece — side view
    # would show almost nothing), target fill 78%.
    cam = fit_camera_to_objects(parts, direction=(0.0, -1.0, 1.2),
                                lens=40.0, target_fill=0.78)
    setup_render(engine='BLENDER_EEVEE', res_x=1024, res_y=1024,
                 samples=64)

    render(os.path.join(ROOT, "renders",
                        "084-lowpoly-rune-circle.png"))
    bpy.ops.wm.save_as_mainfile(
        filepath=os.path.join(ROOT, "scenes",
                              "084-lowpoly-rune-circle.blend"))

    export_wireframe_segments(
        parts, cam, os.path.join("/tmp", "rune_circle_wire.json"))

    counts = {o.name: poly_count(o) for o in parts if o.type == 'MESH'}
    total = total_poly_count(parts)
    tris = sum(1 for o in parts if o.type == 'MESH'
               for p in o.data.polygons if len(p.vertices) == 3)
    quads = sum(1 for o in parts if o.type == 'MESH'
                for p in o.data.polygons if len(p.vertices) == 4)
    ngons = sum(1 for o in parts if o.type == 'MESH'
                for p in o.data.polygons if len(p.vertices) > 4)
    print("RUNE_POLY total=%d tris=%d quads=%d ngons=%d"
          % (total, tris, quads, ngons))
    for name, c in counts.items():
        print("RUNE_POLY %s=%d" % (name, c))
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for o in parts:
        if o.type != 'MESH':
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            mins = Vector(map(min, mins, w))
            maxs = Vector(map(max, maxs, w))
    print("RUNE_SIZE: %.3f x %.3f x %.3f m" % (
        maxs.x - mins.x, maxs.y - mins.y, maxs.z - mins.z))

    note = os.path.join(ROOT, "scenes", "084-lowpoly-rune-circle.md")
    with open(note, "w", encoding="utf-8") as f:
        f.write("# 084 低模游戏道具：炼金符文法阵\n\n")
        f.write("低多边形游戏道具资产，平面着色（flat shading），干净拓扑。"
                "法阵类首次做——此前全是器皿/角色/家具，扁平地面件是新几何"
                "类型。深灰石质圆盘平放在地面（z=0）上，盘面三枚同心金环，"
                "内环里一个青色六芒星（两个重叠三角形，顶点落在内环上），"
                "中环与外环之间 24 个几何凸起的符文刻度（径向短条与菱形"
                "交替），中心一枚小金圆 + 青色圆点。所有符文均为几何凸起，"
                "不是贴图。接 047 炼金实验室场景的道具线。\n\n")
        f.write("## 结构\n\n")
        f.write("- 底座圆盘（BaseDisc）：车削轮廓 %d 个断面、48 段；"
                "z 0–%.3f，半径 0.600，边缘倒角收至 0.580\n"
                % (len(BASE_PROFILE), BASE_TOP_Z))
        for name, r_in, r_out, sides in RINGS:
            f.write("- %s：环形平板，内径 %.3f / 外径 %.3f、%d 段；"
                    "z %.3f–%.3f，金色\n"
                    % (name, r_in, r_out, sides, RING_Z0, RING_Z1))
        f.write("- 六芒星（HexBar_T0_0~2 / HexBar_T1_0~2）：两个等边"
                "三角形，顶点半径 %.3f（= 内环内径，顶点落在环上），"
                "边长 %.4f，条宽 %.3f；三角 A 顶 z %.3f，三角 B 顶 "
                "z %.3f（B 高 0.001，避免两三角交叉处顶面共面 "
                "z-fighting）\n"
                % (HEX_R, HEX_R * math.sqrt(3.0), HEX_BAR_W,
                   HEX_Z1_A, HEX_Z1_B))
        f.write("- 符文刻度 ×24（RuneBar_00~22 / RuneDiamond_01~23）："
                "中环与外环之间，中心半径 %.3f，径向跨度 %.3f–%.3f；"
                "偶数号为径向短条（长 %.3f、宽 %.3f），奇数号为菱形"
                "（对角线 %.3f，一条对角线沿径向），每 15° 一个，"
                "z %.3f–%.3f\n"
                % (RUNE_R, RUNE_R - RUNE_BAR_LEN / 2.0,
                   RUNE_R + RUNE_BAR_LEN / 2.0, RUNE_BAR_LEN,
                   RUNE_BAR_W, RUNE_DIAMOND_DIAG, RUNE_Z0, RUNE_Z1))
        f.write("- 中心圆（CentreDisc）：圆柱 r %.3f、%d 段；"
                "z %.3f–%.3f，金色\n"
                % (CENTRE_R, CENTRE_SIDES, CENTRE_Z0, CENTRE_Z1))
        f.write("- 中心点（CentreDot）：圆柱 r %.3f、%d 段；"
                "z %.3f–%.3f，青色\n"
                % (DOT_R, DOT_SIDES, DOT_Z0, DOT_Z1))
        f.write("- 整体约 %.3f m 宽 × %.3f m 深 × %.3f m 高\n"
                % (maxs.x - mins.x, maxs.y - mins.y, maxs.z - mins.z))
        f.write("\n## 面数\n\n")
        f.write("- 总面数：%d（三角面 %d，四边面 %d，N-gon %d）\n"
                % (total, tris, quads, ngons))
        for name, c in counts.items():
            f.write("- %s：%d\n" % (name, c))
        f.write("\n## 绕向自检\n\n")
        f.write("车削件（BaseDisc）用轮廓段法线检查；环形平板"
                "（RingOuter / RingMiddle / RingInner）用环板解析检查"
                "（顶面 +Z、底面 -Z、外壁向外、内壁向内）；其余凸部件"
                "（六芒星条、符文刻度、中心圆/点）用质心法检查。\n\n")
        for name, bad in lathe_flipped.items():
            f.write("- %s：轮廓段法线检查，内翻面 %d\n"
                    % (name, len(bad)))
        for name, n in annulus_flipped.items():
            f.write("- %s：环板解析检查，内翻面 %d\n" % (name, n))
        for name, n in flipped.items():
            f.write("- %s：内翻面 %d\n" % (name, n))
        f.write("\n## 实测间隙\n\n")
        f.write("- 三枚环同心，中心均为 (0, 0)；外环内径 %.3f 与中环"
                "外径 %.3f 间距 %.3f，中环内径 %.3f 与内环外径 %.3f "
                "间距 %.3f\n"
                % (RINGS[0][1], RINGS[1][2],
                   RINGS[0][1] - RINGS[1][2], RINGS[1][1], RINGS[2][2],
                   RINGS[1][1] - RINGS[2][2]))
        f.write("- 六芒星顶点半径 %.3f，内环内径 %.3f，间隙 %.3f"
                "（顶点落在环上，设计接触）\n"
                % (HEX_R, RINGS[2][1], HEX_R - RINGS[2][1]))
        f.write("- 符文刻度径向跨度 %.3f–%.3f，离中环外径 %.3f、离外环"
                "内径 %.3f\n"
                % (RUNE_R - RUNE_BAR_LEN / 2.0,
                   RUNE_R + RUNE_BAR_LEN / 2.0,
                   (RUNE_R - RUNE_BAR_LEN / 2.0) - RINGS[1][2],
                   RINGS[0][1] - (RUNE_R + RUNE_BAR_LEN / 2.0)))
        f.write("- 中心圆半径 %.3f，内环内径 %.3f，间隙 %.3f\n"
                % (CENTRE_R, RINGS[2][1], RINGS[2][1] - CENTRE_R))
        f.write("- 底座底面 z 0.000 落地，顶面 z %.3f；三枚环 / 六芒星"
                " / 符文刻度底面 z %.3f，与盘面齐平贴合\n"
                % (BASE_TOP_Z, RING_Z0))
        f.write("- 六芒星三角 A 顶 z %.3f、三角 B 顶 z %.3f，B 高 "
                "%.3f（防交叉处 z-fighting）\n"
                % (HEX_Z1_A, HEX_Z1_B, HEX_Z1_B - HEX_Z1_A))
        f.write("- 符文刻度 %d 个，角间距 %.1f°，径向短条 %d 个、"
                "菱形 %d 个\n"
                % (RUNE_COUNT, 360.0 / RUNE_COUNT,
                   sum(1 for _, t, _ in rune_info if t == "bar"),
                   sum(1 for _, t, _ in rune_info if t == "diamond")))
        f.write("\n## 材质\n\n")
        f.write("- Base_Stone：底座圆盘深灰石质（roughness 0.85）\n")
        f.write("- Ring_Gold：三枚环 / 符文刻度 / 中心圆金色"
                "（metallic 0.8，roughness 0.35）\n")
        f.write("- Hex_Arcane：六芒星 / 中心点青色（metallic 0.2，"
                "roughness 0.4）\n\n")
        f.write("## 渲染\n\n")
        f.write("- Blender 5.3 / Eevee，1024x1024，三点式影棚灯光，40mm 镜头\n")
        f.write("- 相机自动取景（fit_camera_to_objects，目标填充 78%，"
                "方向 (0, -1, 1.2) 高俯角；扁平地面件不用 side 平视，"
                "平视几乎看不见——083 教训）\n")
        f.write("- 线框图：同角度，美观渲染 + 真实投影边线叠加（可见边判定）\n")
    print("NOTE_WRITTEN:", note)


if __name__ == "__main__":
    main()
