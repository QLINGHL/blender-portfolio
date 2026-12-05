# -*- coding: utf-8 -*-
"""115 低模游戏道具：炼金羊皮纸卷轴（Alchemist's Parchment Scroll）
Low-poly game alchemy parchment scroll: two wooden rollers with
finial knobs, a sheet of parchment unrolled flat between them (ends
tucked under the paper rolls), an ink rune circle with an inner
triangle at the centre, four lines of ink rune glyphs on the left,
and a red wax seal stamped near the right end.
Game-asset standard, flat shading.
Overall ~0.62 m wide x ~0.44 m deep x ~0.07 m tall. Eevee beauty +
wireframe renders, .blend + note.
Run: blender --background --python 115-lowpoly-parchment-scroll.py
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


def make_box(name, center, size, mat, rot_z=0.0):
    """Axis-aligned box, centre + full size (x, y, z); optionally spun
    about Z after placement (rotation baked into the object, so the
    mesh stays axis-aligned in local space)."""
    cx, cy, cz = center
    hx, hy, hz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    verts = [
        (-hx, -hy, -hz), (hx, -hy, -hz),
        (hx, hy, -hz), (-hx, hy, -hz),
        (-hx, -hy, hz), (hx, -hy, hz),
        (hx, hy, hz), (-hx, hy, hz),
    ]
    faces = [
        (0, 3, 2, 1),  # bottom
        (4, 5, 6, 7),  # top
        (0, 1, 5, 4),  # front (-Y)
        (3, 7, 6, 2),  # back (+Y)
        (0, 4, 7, 3),  # left (-X)
        (1, 2, 6, 5),  # right (+X)
    ]
    obj = mesh_from_data(name, verts, faces, mat)
    obj.location = (cx, cy, cz)
    if rot_z:
        obj.rotation_euler = (0.0, 0.0, rot_z)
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


def cyl_y(name, y0, y1, r, sides, mat):
    """Cylinder (with end caps) along Y, centred at (x0, z0) via the
    object's location. Face order is the Y-axis mirror of the Z
    version: side quads run (i, sides+i, sides+j, j), bottom cap
    (c0, i, j), top cap (c1, sides+j, sides+i) -- the 092 lesson:
    swapping Z for Y is a reflection, so the Z face order flips
    normals here if copied verbatim."""
    verts = []
    for y in (y0, y1):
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


def torus_xy(name, center, R, r, major, minor, mat):
    """Torus whose centreline circle lies in the XY plane (axis along Z):
    a flat ink ring drawn on the parchment."""
    cx, cy, cz = center
    verts = []
    for i in range(major):
        th = 2.0 * math.pi * i / major
        cc = (R * math.cos(th), R * math.sin(th), 0.0)
        radial = (math.cos(th), math.sin(th), 0.0)
        for j in range(minor):
            ph = 2.0 * math.pi * j / minor
            verts.append((
                cx + cc[0] + r * math.cos(ph) * radial[0],
                cy + cc[1] + r * math.cos(ph) * radial[1],
                cz + r * math.sin(ph),
            ))
    faces = []
    for i in range(major):
        i2 = (i + 1) % major
        for j in range(minor):
            j2 = (j + 1) % minor
            faces.append((i * minor + j, i2 * minor + j,
                          i2 * minor + j2, i * minor + j2))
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


def check_torus_xy_winding(obj, center, R):
    """Winding check for an XY-plane torus: every face normal must
    point away from the nearest point on the centreline circle."""
    import bmesh
    mw = obj.matrix_world
    c0 = Vector(center)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    flipped = 0
    for f in bm.faces:
        n = (mw.to_3x3() @ f.normal).normalized()
        c = mw @ f.calc_center_median()
        rel = c - c0
        xy = Vector((rel.x, rel.y, 0.0))
        if xy.length < 1e-9:
            continue
        nearest = c0 + xy.normalized() * R
        exp = (c - nearest).normalized()
        if n.dot(exp) < -0.001:
            flipped += 1
    bm.free()
    return flipped


# --- dimensions (metres) ---
ROLL_X = 0.26            # paper roll centres at x +-0.26
ROLL_R = 0.032           # paper roll radius; centre z = ROLL_R (rests on ground)
ROLL_LEN = 0.24          # paper roll length along Y
ROD_R = 0.020            # wooden roller radius (inside the paper roll)
ROD_LEN = 0.36           # wooden roller length along Y (protrudes past paper)
KNOB_R = 0.026           # finial ball radius
KNOB_Y = 0.195           # finial ball centre y
SHEET_X = 0.26           # sheet half-length (ends tuck into the rolls)
SHEET_Y = 0.11           # sheet half-width
SHEET_Z0 = 0.001         # sheet bottom (0.001 above ground: no z-fight)
SHEET_Z1 = 0.003         # sheet top
GLYPH_Z0 = SHEET_Z1      # glyphs sit on the sheet top
GLYPH_H = 0.0012
CIRCLE_CENTER = (0.02, 0.0)
CIRCLE_R = 0.05          # ink rune circle radius
CIRCLE_r = 0.002         # ink ring tube radius
TRI_R = 0.035            # inner triangle circumradius
SEAL_X = 0.185           # wax seal centre x
SEAL_R = 0.032           # wax seal disc radius
SEAL_H = 0.005
EMBOSS_R = 0.018
EMBOSS_H = 0.003
# glyph text block (left of the circle): 4 rows x 3 glyphs
GLYPH_ROWS_Y = (-0.075, -0.025, 0.025, 0.075)
GLYPH_X0 = -0.23
GLYPH_XS = (-0.23, -0.185, -0.14)   # glyph left edges per column
GLYPH_WS = (0.018, 0.012, 0.020)    # glyph widths per column


def main():
    clear_scene()
    make_world_gradient()
    add_ground()
    studio_lights(target=(0, 0, 0.03))

    wood = solid_material("Scroll_Wood", (0.45, 0.30, 0.16),
                          metallic=0.0, roughness=0.8)
    wood_dark = solid_material("Scroll_WoodDark", (0.35, 0.22, 0.11),
                               metallic=0.0, roughness=0.85)
    parchment = solid_material("Scroll_Parchment", (0.87, 0.80, 0.62),
                               metallic=0.0, roughness=0.85)
    paper_roll = solid_material("Scroll_PaperRoll", (0.84, 0.76, 0.58),
                                metallic=0.0, roughness=0.85)
    ink = solid_material("Scroll_Ink", (0.12, 0.10, 0.12),
                         metallic=0.0, roughness=0.9)
    wax = solid_material("Scroll_Wax", (0.55, 0.08, 0.08),
                         metallic=0.0, roughness=0.5)
    wax_dark = solid_material("Scroll_WaxDark", (0.42, 0.05, 0.05),
                              metallic=0.0, roughness=0.55)

    parts = []
    torus_parts = {}

    # --- rollers: wooden rod + paper roll + finial balls, both ends ---
    for side, sx in (("L", -ROLL_X), ("R", ROLL_X)):
        rod = cyl_y("Roller_%s" % side, -ROD_LEN / 2.0, ROD_LEN / 2.0,
                    ROD_R, 16, wood)
        rod.location = (sx, 0.0, ROLL_R)
        parts.append(rod)
        roll = cyl_y("PaperRoll_%s" % side, -ROLL_LEN / 2.0,
                     ROLL_LEN / 2.0, ROLL_R, 16, paper_roll)
        roll.location = (sx, 0.0, ROLL_R)
        parts.append(roll)
        for end, ky in (("Pos", KNOB_Y), ("Neg", -KNOB_Y)):
            bpy.ops.mesh.primitive_ico_sphere_add(
                subdivisions=1, radius=KNOB_R,
                location=(sx, ky, ROLL_R))
            knob = bpy.context.active_object
            knob.name = "Knob_%s_%s" % (side, end)
            knob.data.materials.append(wood_dark)
            flat_shade(knob)
            parts.append(knob)

    # --- parchment sheet, flat on the ground between the rolls ---
    sheet = make_box("Sheet", (0.0, 0.0, (SHEET_Z0 + SHEET_Z1) / 2.0),
                     (2 * SHEET_X, 2 * SHEET_Y, SHEET_Z1 - SHEET_Z0),
                     parchment)
    parts.append(sheet)

    # --- ink border lines along the sheet edges ---
    for bname, by in (("Border_F", -0.095), ("Border_B", 0.095)):
        border = make_box(bname, (0.0, by, GLYPH_Z0 + GLYPH_H / 2.0),
                          (0.48, 0.002, GLYPH_H), ink)
        parts.append(border)

    # --- ink rune glyphs: 4 rows x 3 glyphs, left block ---
    glyph_names = []
    for ri, gy in enumerate(GLYPH_ROWS_Y):
        for ci, (gx, gw) in enumerate(zip(GLYPH_XS, GLYPH_WS)):
            # every second row's middle glyph is a vertical bar
            if ri % 2 == 1 and ci == 1:
                g = make_box("Glyph_%d_%d" % (ri + 1, ci + 1),
                             (gx + gw / 2.0, gy,
                              GLYPH_Z0 + GLYPH_H / 2.0),
                             (0.0035, 0.014, GLYPH_H), ink)
            else:
                g = make_box("Glyph_%d_%d" % (ri + 1, ci + 1),
                             (gx + gw / 2.0, gy,
                              GLYPH_Z0 + GLYPH_H / 2.0),
                             (gw, 0.0035, GLYPH_H), ink)
            parts.append(g)
            glyph_names.append(g.name)

    # --- ink rune circle + inner triangle, centre of the sheet ---
    ring = torus_xy("RuneRing", (CIRCLE_CENTER[0], CIRCLE_CENTER[1],
                                 GLYPH_Z0 + CIRCLE_r),
                    CIRCLE_R, CIRCLE_r, 24, 6, ink)
    parts.append(ring)
    torus_parts["RuneRing"] = (ring, (CIRCLE_CENTER[0], CIRCLE_CENTER[1],
                                      GLYPH_Z0 + CIRCLE_r), CIRCLE_R)
    # triangle vertices at 90 / 210 / 330 degrees on TRI_R
    tri_verts = []
    for k in range(3):
        ang = math.radians(90.0 + 120.0 * k)
        tri_verts.append((CIRCLE_CENTER[0] + TRI_R * math.cos(ang),
                          CIRCLE_CENTER[1] + TRI_R * math.sin(ang)))
    for k in range(3):
        p0 = Vector((tri_verts[k][0], tri_verts[k][1], 0.0))
        p1 = Vector((tri_verts[(k + 1) % 3][0],
                     tri_verts[(k + 1) % 3][1], 0.0))
        mid = (p0 + p1) / 2.0
        length = (p1 - p0).length
        ang = math.atan2(p1.y - p0.y, p1.x - p0.x)
        tri = make_box("RuneTri_%d" % (k + 1),
                       (mid.x, mid.y, GLYPH_Z0 + GLYPH_H / 2.0),
                       (length, 0.004, GLYPH_H), ink, rot_z=ang)
        parts.append(tri)

    # --- wax seal near the right end + embossed inner disc ---
    seal = tapered_cyl_z("WaxSeal", GLYPH_Z0, GLYPH_Z0 + SEAL_H,
                         SEAL_R, SEAL_R, 16, wax)
    seal.location = (SEAL_X, 0.0, 0.0)
    parts.append(seal)
    emboss = tapered_cyl_z("WaxEmboss", GLYPH_Z0 + SEAL_H,
                           GLYPH_Z0 + SEAL_H + EMBOSS_H,
                           EMBOSS_R, EMBOSS_R, 12, wax_dark)
    emboss.location = (SEAL_X, 0.0, 0.0)
    parts.append(emboss)

    # UV unwrap.
    for obj in parts:
        if obj.type == 'MESH':
            smart_uv_unwrap(obj)

    bpy.context.view_layer.update()

    # Winding checks.
    torus_flipped = {}
    for name, (o, center, R) in torus_parts.items():
        torus_flipped[name] = check_torus_xy_winding(o, center, R)
    print("SCROLL_WINDING_TORUS:",
          {k: v for k, v in torus_flipped.items()})
    centroid_flipped = {}
    skip = set(torus_parts)
    for o in parts:
        if o.type == 'MESH' and o.name not in skip:
            centroid_flipped[o.name] = check_winding(o)
    print("SCROLL_WINDING_CENTROID:", centroid_flipped)

    # Measured gaps (no invented numbers).
    print("SCROLL_GAP paper roll r %.3f vs wooden rod r %.3f "
          "(paper wraps rod, radial gap %.3f)"
          % (ROLL_R, ROD_R, ROLL_R - ROD_R))
    print("SCROLL_GAP rod half-length %.3f vs paper roll half-length "
          "%.3f (rod protrudes %.3f each end)"
          % (ROD_LEN / 2.0, ROLL_LEN / 2.0,
             ROD_LEN / 2.0 - ROLL_LEN / 2.0))
    print("SCROLL_GAP knob centre y %.3f vs rod end y %.3f "
          "(knob overlaps rod end %.3f)"
          % (KNOB_Y, ROD_LEN / 2.0,
             ROD_LEN / 2.0 - (KNOB_Y - KNOB_R)))
    print("SCROLL_GAP sheet end x %.3f vs roll centre x %.3f "
          "(sheet end tucked %.3f past roll centre)"
          % (SHEET_X, ROLL_X, SHEET_X - ROLL_X))
    print("SCROLL_GAP sheet bottom z %.3f vs ground z 0 (clearance %.3f)"
          % (SHEET_Z0, SHEET_Z0))
    print("SCROLL_GAP glyph bottom z %.4f vs sheet top z %.4f "
          "(glyphs sit on sheet, gap %.4f)"
          % (GLYPH_Z0, SHEET_Z1, GLYPH_Z0 - SHEET_Z1))
    print("SCROLL_GAP rune ring tube r %.4f at z %.4f..%.4f vs sheet "
          "top z %.4f (ring bottom buried %.4f into sheet)"
          % (CIRCLE_r, GLYPH_Z0, GLYPH_Z0 + 2 * CIRCLE_r, SHEET_Z1,
             SHEET_Z1 - GLYPH_Z0))
    print("SCROLL_GAP wax seal bottom z %.4f vs sheet top z %.4f "
          "(seal sits on sheet, gap %.4f)"
          % (GLYPH_Z0, SHEET_Z1, GLYPH_Z0 - SHEET_Z1))
    print("SCROLL_GAP seal edge x %.3f vs sheet end x %.3f "
          "(seal inside sheet by %.3f)"
          % (SEAL_X + SEAL_R, SHEET_X, SHEET_X - (SEAL_X + SEAL_R)))
    print("SCROLL_GAP glyph block right edge x %.3f vs rune ring "
          "left edge x %.3f (gap %.3f)"
          % (GLYPH_XS[-1] + GLYPH_WS[-1], CIRCLE_CENTER[0] - CIRCLE_R,
             (CIRCLE_CENTER[0] - CIRCLE_R)
             - (GLYPH_XS[-1] + GLYPH_WS[-1])))
    print("SCROLL_GAP rune ring right edge x %.3f vs seal left edge "
          "x %.3f (gap %.3f)"
          % (CIRCLE_CENTER[0] + CIRCLE_R, SEAL_X - SEAL_R,
             (SEAL_X - SEAL_R) - (CIRCLE_CENTER[0] + CIRCLE_R)))

    # Camera: auto-fit, target fill 78%. Front-right 3/4 elevated view
    # so the flat sheet and its inkwork read clearly.
    cam = fit_camera_to_objects(parts, direction=(0.45, -0.85, 0.35),
                                lens=40.0, target_fill=0.78)
    setup_render(engine='BLENDER_EEVEE', res_x=1024, res_y=1024,
                 samples=64)

    render(os.path.join(ROOT, "renders",
                        "115-lowpoly-parchment-scroll.png"))
    bpy.ops.wm.save_as_mainfile(
        filepath=os.path.join(ROOT, "scenes",
                              "115-lowpoly-parchment-scroll.blend"))

    export_wireframe_segments(
        parts, cam, os.path.join("/tmp", "parchment_scroll_wire.json"))

    counts = {o.name: poly_count(o) for o in parts if o.type == 'MESH'}
    total = total_poly_count(parts)
    tris = sum(1 for o in parts if o.type == 'MESH'
               for p in o.data.polygons if len(p.vertices) == 3)
    quads = sum(1 for o in parts if o.type == 'MESH'
                for p in o.data.polygons if len(p.vertices) == 4)
    ngons = sum(1 for o in parts if o.type == 'MESH'
                for p in o.data.polygons if len(p.vertices) > 4)
    print("SCROLL_POLY total=%d tris=%d quads=%d ngons=%d"
          % (total, tris, quads, ngons))
    for name, c in counts.items():
        print("SCROLL_POLY %s=%d" % (name, c))
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for o in parts:
        if o.type != 'MESH':
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            mins = Vector(map(min, mins, w))
            maxs = Vector(map(max, maxs, w))
    print("SCROLL_SIZE: %.3f x %.3f x %.3f m" % (
        maxs.x - mins.x, maxs.y - mins.y, maxs.z - mins.z))

    note = os.path.join(ROOT, "scenes",
                        "115-lowpoly-parchment-scroll.md")
    with open(note, "w", encoding="utf-8") as f:
        f.write("# 115 低模游戏道具：炼金羊皮纸卷轴\n\n")
        f.write("低多边形游戏道具资产，平面着色（flat shading），干净拓扑。"
                "两根木轴各带一截卷起的羊皮纸与两端木质圆钮，中间一张羊皮纸"
                "平铺展开（两端收进纸卷下），纸面左侧四行墨迹符文、中央一枚"
                "墨迹符文环套内三角、右端一枚红色蜡封。接 047 炼金实验室"
                "场景的道具线；卷轴类首次——此前全是器皿/角色/场景件，"
                "带双木轴与平铺纸面的卷轴是新几何类型。\n\n")
        f.write("## 结构\n\n")
        f.write("- 木轴（Roller_L / Roller_R）：沿 Y 向圆柱，r %.3f、长 %.3f，"
                "中心 (±%.2f, 0, %.3f)\n" % (ROD_R, ROD_LEN, ROLL_X, ROLL_R))
        f.write("- 纸卷（PaperRoll_L / PaperRoll_R）：沿 Y 向圆柱，r %.3f、"
                "长 %.3f，套在木轴外（径向间隙 %.3f），中心 z %.3f、"
                "底面 z 0 落地\n" % (ROLL_R, ROLL_LEN, ROLL_R - ROD_R, ROLL_R))
        f.write("- 圆钮（Knob_*_Pos / Neg）：二十面体球，r %.3f，"
                "中心 y ±%.3f，木轴端 y ±%.3f，圆钮与轴端重叠 %.3f\n"
                % (KNOB_R, KNOB_Y, ROD_LEN / 2.0,
                   ROD_LEN / 2.0 - (KNOB_Y - KNOB_R)))
        f.write("- 纸面（Sheet）：%.3f×%.3f×%.3f m 平铺薄板，"
                "z %.3f–%.3f（底面离地 %.3f，防 z-fighting），"
                "两端 x ±%.3f 收到纸卷中心下方\n"
                % (2 * SHEET_X, 2 * SHEET_Y, SHEET_Z1 - SHEET_Z0,
                   SHEET_Z0, SHEET_Z1, SHEET_Z0, SHEET_X))
        f.write("- 边线（Border_F / Border_B）：墨迹细条 %.3f×0.002 m，"
                "y ±0.095，贴在纸面顶\n" % 0.48)
        f.write("- 符文（Glyph_*_*）：4 行 × 3 列共 12 枚，"
                "横条 0.012–0.020×0.0035 m、竖条 0.0035×0.014 m，"
                "厚 %.4f m，贴在纸面顶（z %.4f–%.4f）\n"
                % (GLYPH_H, GLYPH_Z0, GLYPH_Z0 + GLYPH_H))
        f.write("- 符文环（RuneRing）：XY 平面墨迹圆环，中心线 R %.3f、"
                "管 r %.4f，中心 (%.2f, 0)，管底埋进纸面 %.4f\n"
                % (CIRCLE_R, CIRCLE_r, CIRCLE_CENTER[0],
                   SHEET_Z1 - GLYPH_Z0))
        f.write("- 内三角（RuneTri_1–3）：三条墨迹细条围成三角形，"
                "外接圆 r %.3f，条宽 0.004 m\n" % TRI_R)
        f.write("- 蜡封（WaxSeal）：圆盘 r %.3f、高 %.3f，中心 "
                "(%.3f, 0)，底面贴纸面顶；内嵌纹章圆盘（WaxEmboss）"
                "r %.3f、高 %.3f、深红色\n"
                % (SEAL_R, SEAL_H, SEAL_X, EMBOSS_R, EMBOSS_H))
        f.write("- 整体约 %.3f m 宽 × %.3f m 深 × %.3f m 高\n"
                % (maxs.x - mins.x, maxs.y - mins.y, maxs.z - mins.z))
        f.write("\n## 面数\n\n")
        f.write("- 总面数：%d（三角面 %d，四边面 %d，N-gon %d）\n"
                % (total, tris, quads, ngons))
        for name, c in counts.items():
            f.write("- %s：%d\n" % (name, c))
        f.write("\n## 绕向自检\n\n")
        f.write("符文环用 XY 平面圆环中心线法检查；木轴与纸卷用 Y 向圆柱"
                "面序（092 教训：沿 Y 轴圆柱须反向 Z 版面序，否则法线内翻）；"
                "其余凸部件（圆钮、纸面、边线、符文、内三角、蜡封）用质心法"
                "检查。\n\n")
        for name, n in torus_flipped.items():
            f.write("- %s：圆环中心线法线检查，内翻面 %d\n" % (name, n))
        for name, n in centroid_flipped.items():
            f.write("- %s：内翻面 %d\n" % (name, n))
        f.write("\n## 实测间隙\n\n")
        f.write("- 纸卷 r %.3f 套木轴 r %.3f，径向间隙 %.3f\n"
                % (ROLL_R, ROD_R, ROLL_R - ROD_R))
        f.write("- 木轴半长 %.3f，纸卷半长 %.3f，木轴每端探出 %.3f\n"
                % (ROD_LEN / 2.0, ROLL_LEN / 2.0,
                   ROD_LEN / 2.0 - ROLL_LEN / 2.0))
        f.write("- 圆钮中心 y ±%.3f、r %.3f，木轴端 y ±%.3f，"
                "圆钮与轴端重叠 %.3f\n"
                % (KNOB_Y, KNOB_R, ROD_LEN / 2.0,
                   ROD_LEN / 2.0 - (KNOB_Y - KNOB_R)))
        f.write("- 纸面端 x ±%.3f，纸卷中心 x ±%.3f，"
                "纸面端收进纸卷中心下方（纸卷底面 z 0 落地，纸面端埋进"
                "纸卷下部，无悬空缝隙）\n" % (SHEET_X, ROLL_X))
        f.write("- 纸面底 z %.3f，离地 %.3f\n" % (SHEET_Z0, SHEET_Z0))
        f.write("- 符文 / 边线 / 符文环 / 蜡封底面均贴在纸面顶 "
                "z %.4f，间隙 0\n" % SHEET_Z1)
        f.write("- 符文块右缘 x %.3f，符文环左缘 x %.3f，间隙 %.3f\n"
                % (GLYPH_XS[-1] + GLYPH_WS[-1],
                   CIRCLE_CENTER[0] - CIRCLE_R,
                   (CIRCLE_CENTER[0] - CIRCLE_R)
                   - (GLYPH_XS[-1] + GLYPH_WS[-1])))
        f.write("- 符文环右缘 x %.3f，蜡封左缘 x %.3f，间隙 %.3f\n"
                % (CIRCLE_CENTER[0] + CIRCLE_R, SEAL_X - SEAL_R,
                   (SEAL_X - SEAL_R) - (CIRCLE_CENTER[0] + CIRCLE_R)))
        f.write("- 蜡封右缘 x %.3f，纸面端 x %.3f，蜡封在纸面内 %.3f\n"
                % (SEAL_X + SEAL_R, SHEET_X,
                   SHEET_X - (SEAL_X + SEAL_R)))
        f.write("\n## 材质\n\n")
        f.write("- Scroll_Wood：木轴（roughness 0.8）\n")
        f.write("- Scroll_WoodDark：圆钮深色木材（roughness 0.85）\n")
        f.write("- Scroll_Parchment：纸面羊皮纸（roughness 0.85）\n")
        f.write("- Scroll_PaperRoll：纸卷（roughness 0.85）\n")
        f.write("- Scroll_Ink：墨迹符文 / 边线（roughness 0.9）\n")
        f.write("- Scroll_Wax / Scroll_WaxDark：蜡封 / 内嵌纹章"
                "（roughness 0.5 / 0.55）\n\n")
        f.write("## 渲染\n\n")
        f.write("- Blender 5.3 / Eevee，1024x1024，三点式影棚灯光，40mm 镜头\n")
        f.write("- 相机自动取景（fit_camera_to_objects，目标填充 78%，"
                "方向 (0.45, -0.85, 0.35) 右前 3/4 俯视；纸面平铺，"
                "墨迹与蜡封均可见）\n")
        f.write("- 线框图：同角度，美观渲染 + 真实投影边线叠加（可见边判定）\n")
        f.write("- 备注：木轴两端与圆钮按真实结构悬于纸卷中心高度，"
                "底面离地约 0.006–0.012 m（纸卷承托，非穿帮）；"
                "羊皮纸在影棚光下偏淡，是仓库既有影棚风格"
                "（同 053/058/059/068）\n")
    print("NOTE_WRITTEN:", note)


if __name__ == "__main__":
    main()
