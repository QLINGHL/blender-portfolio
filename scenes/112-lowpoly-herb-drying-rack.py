# -*- coding: utf-8 -*-
"""112 低模游戏道具：炼金草药晾晒架（Alchemist's Herb Drying Rack）
Low-poly game alchemy herb drying rack: a wooden frame (two posts,
feet, top + middle bars) with four hanging herb bundles (sage,
lavender, chamomile, mint) tied to the bars with twine rings, a
wicker basket with three loose sprigs at the base, and a parchment
hang tag on the top bar.
Game-asset standard, flat shading.
Overall ~0.56 m wide x ~0.16 m deep x ~0.53 m tall. Eevee beauty +
wireframe renders, .blend + note.
Run: blender --background --python 112-lowpoly-herb-drying-rack.py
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


def cone_between(name, p0, p1, r, sides, mat):
    """Cone with base disc centred at p0 and tip at p1 (r -> ~0)."""
    p0 = Vector(p0)
    p1 = Vector(p1)
    direction = p1 - p0
    length = direction.length
    verts = []
    for i in range(sides):
        ang = 2.0 * math.pi * i / sides
        verts.append((r * math.cos(ang), r * math.sin(ang), 0.0))
    tip = len(verts)
    verts.append((0.0, 0.0, length))
    base_c = len(verts)
    verts.append((0.0, 0.0, 0.0))
    faces = []
    for i in range(sides):
        j = (i + 1) % sides
        faces.append((i, j, tip))
        faces.append((base_c, j, i))
    obj = mesh_from_data(name, verts, faces, mat)
    obj.location = p0
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = direction.to_track_quat('Z', 'Y')
    return obj


def torus_yz(name, center, R, r, major, minor, mat):
    """Torus whose centreline circle lies in the YZ plane (axis along X):
    a twine ring wrapped around a bar running along X."""
    cx, cy, cz = center
    verts = []
    for i in range(major):
        th = 2.0 * math.pi * i / major
        # centreline point + radial direction in the YZ plane
        cc = (0.0, R * math.cos(th), R * math.sin(th))
        radial = (0.0, math.cos(th), math.sin(th))
        for j in range(minor):
            ph = 2.0 * math.pi * j / minor
            verts.append((
                cx + r * math.sin(ph),
                cy + cc[1] + r * math.cos(ph) * radial[1],
                cz + cc[2] + r * math.cos(ph) * radial[2],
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


def check_torus_winding(obj, center, R):
    """Winding check for a YZ-plane torus: every face normal must point
    away from the nearest point on the centreline circle."""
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
        # nearest centreline point: project rel onto the YZ plane, scale
        # the YZ part to radius R
        yz = Vector((0.0, rel.y, rel.z))
        if yz.length < 1e-9:
            continue
        nearest = c0 + yz.normalized() * R
        exp = (c - nearest).normalized()
        if n.dot(exp) < -0.001:
            flipped += 1
    bm.free()
    return flipped


# --- dimensions (metres) ---
POST_X = 0.26
POST_SIZE = (0.03, 0.03, 0.52)    # posts, z 0..0.52
FOOT_SIZE = (0.04, 0.16, 0.025)   # feet run along Y, z 0..0.025
BAR_LEN = 0.56                    # bars span x -0.28..0.28, ends embedded 0.005 into posts
TOP_BAR_Z = 0.505                 # top bar, 0.03 x 0.03, z 0.49..0.52
MID_BAR_Z = 0.34                  # middle bar, 0.025 x 0.025, z 0.3275..0.3525
TIE_R_TOP = 0.027                 # twine ring major radius, top bar (0.03 bar, half-diagonal 0.0212)
TIE_R_MID = 0.024                 # twine ring major radius, mid bar (0.025 bar, half-diagonal 0.0177)
TIE_r = 0.0045                    # twine ring minor radius
STEM_R = 0.004
BUNDLE_H = 0.11                   # bundle body height
BUNDLE_R_TOP = 0.010
BUNDLE_R_BOT = 0.042
BUNDLE_SIDES = 8
LEAF_R = 0.008
LEAF_LEN = 0.035
LEAF_SIDES = 6
# leaf direction is (0.55*cosA, 0.55*sinA, -0.835): 0.55 is the
# horizontal magnitude, so |direction| = sqrt(0.55**2 + 0.835**2)
# = 0.9999 (113 correction: the old formula double-counted the
# horizontal component as sqrt(0.55**2 + 0.55**2 + 0.835**2)).
# The real vertical drop of a leaf tip is LEAF_LEN * 0.835 / |direction|.
LEAF_DROP = LEAF_LEN * 0.835 / math.sqrt(0.55 ** 2 + 0.835 ** 2)
# bundles: (name, bar_z, x, colour)
BUNDLES = [
    ("Sage", TOP_BAR_Z, -0.16, (0.35, 0.55, 0.30)),
    ("Lavender", TOP_BAR_Z, 0.12, (0.55, 0.45, 0.70)),
    ("Chamomile", MID_BAR_Z, -0.06, (0.75, 0.65, 0.25)),
    ("Mint", MID_BAR_Z, 0.21, (0.30, 0.60, 0.45)),
]
BASKET_CENTER = (0.08, 0.0, 0.0075)
BASKET_SIZE = (0.24, 0.14, 0.015)  # bottom plate
BASKET_WALL_H = 0.04
TAG_X = 0.225
TAG_SIZE = (0.035, 0.002, 0.05)


def bundle_top_z(bar_z, bar_half):
    """Top of the bundle body: just under the bar bottom."""
    return bar_z - bar_half - 0.02


def main():
    clear_scene()
    make_world_gradient()
    add_ground()
    studio_lights(target=(0, 0, 0.25))

    wood = solid_material("Rack_Wood", (0.45, 0.30, 0.16),
                          metallic=0.0, roughness=0.8)
    wood_dark = solid_material("Rack_WoodDark", (0.35, 0.22, 0.11),
                               metallic=0.0, roughness=0.85)
    twine = solid_material("Rack_Twine", (0.72, 0.60, 0.40),
                           metallic=0.0, roughness=0.9)
    parchment = solid_material("Rack_Parchment", (0.85, 0.78, 0.60),
                               metallic=0.0, roughness=0.85)
    herb_mats = {}
    for name, _z, _x, col in BUNDLES:
        herb_mats[name] = solid_material("Rack_Herb_%s" % name, col,
                                         metallic=0.0, roughness=0.85)

    parts = []
    torus_parts = {}

    # --- wooden frame ---
    for side, sx in (("Post_L", -POST_X), ("Post_R", POST_X)):
        post = make_box(side, (sx, 0.0, POST_SIZE[2] / 2.0),
                        POST_SIZE, wood)
        parts.append(post)
        foot = make_box("Foot_%s" % side[-1], (sx, 0.0,
                        FOOT_SIZE[2] / 2.0), FOOT_SIZE, wood_dark)
        parts.append(foot)
    top_bar = make_box("TopBar", (0.0, 0.0, TOP_BAR_Z),
                       (BAR_LEN, 0.03, 0.03), wood_dark)
    parts.append(top_bar)
    mid_bar = make_box("MidBar", (0.0, 0.0, MID_BAR_Z),
                       (BAR_LEN, 0.025, 0.025), wood)
    parts.append(mid_bar)

    # --- four hanging herb bundles ---
    for name, bar_z, bx, _col in BUNDLES:
        bar_half = 0.015 if bar_z == TOP_BAR_Z else 0.0125
        tie_R = TIE_R_TOP if bar_z == TOP_BAR_Z else TIE_R_MID
        mat = herb_mats[name]
        # twine ring around the bar
        tie = torus_yz("Tie_%s" % name, (bx, 0.0, bar_z), tie_R, TIE_r,
                       12, 6, twine)
        parts.append(tie)
        torus_parts["Tie_%s" % name] = (tie, (bx, 0.0, bar_z), tie_R)
        # stem from bar bottom down to bundle top (bottom sunk 0.005
        # into the bundle so the two cap discs are not coplanar)
        body_top = bundle_top_z(bar_z, bar_half)
        stem = tapered_cyl_z("Stem_%s" % name, body_top - 0.005,
                             bar_z - bar_half, STEM_R, STEM_R, 6, twine)
        stem.location = (bx, 0.0, 0.0)
        parts.append(stem)
        # bundle body: inverted cone (narrow top, wide bottom)
        body = tapered_cyl_z("Bundle_%s" % name, body_top - BUNDLE_H,
                             body_top, BUNDLE_R_BOT, BUNDLE_R_TOP,
                             BUNDLE_SIDES, mat)
        body.location = (bx, 0.0, 0.0)
        parts.append(body)
        # six leaf spikes around the bottom rim, angled down-out
        bot_z = body_top - BUNDLE_H
        for li in range(6):
            ang = 2.0 * math.pi * li / 6.0 + math.pi / 6.0
            base = Vector((bx + 0.038 * math.cos(ang),
                           0.038 * math.sin(ang), bot_z))
            direction = Vector((0.55 * math.cos(ang),
                                0.55 * math.sin(ang), -0.835))
            tip = base + direction.normalized() * LEAF_LEN
            leaf = cone_between("Leaf_%s_%d" % (name, li + 1), base, tip,
                                LEAF_R, LEAF_SIDES, mat)
            parts.append(leaf)

    # --- basket with three loose sprigs ---
    basket = make_box("Basket", BASKET_CENTER, BASKET_SIZE, wood_dark)
    parts.append(basket)
    bx0, _by0, _bz0 = BASKET_CENTER
    wall_z = BASKET_SIZE[2] + BASKET_WALL_H / 2.0
    for wname, center, size in (
            ("BasketWall_F", (bx0, -0.064, wall_z),
             (BASKET_SIZE[0], 0.012, BASKET_WALL_H)),
            ("BasketWall_B", (bx0, 0.064, wall_z),
             (BASKET_SIZE[0], 0.012, BASKET_WALL_H)),
            ("BasketWall_L", (bx0 - 0.114, 0.0, wall_z),
             (0.012, 0.116, BASKET_WALL_H)),
            ("BasketWall_R", (bx0 + 0.114, 0.0, wall_z),
             (0.012, 0.116, BASKET_WALL_H))):
        parts.append(make_box(wname, center, size, wood))
    for si, (sy, col) in enumerate(((-0.03, (0.35, 0.55, 0.30)),
                                    (0.0, (0.75, 0.65, 0.25)),
                                    (0.03, (0.30, 0.60, 0.45)))):
        sprig = cone_between("Sprig_%d" % (si + 1),
                             (bx0 - 0.05, sy, 0.022),
                             (bx0 + 0.05, sy, 0.020), 0.007, 6,
                             solid_material("Rack_Sprig_%d" % (si + 1),
                                            col, metallic=0.0,
                                            roughness=0.85))
        parts.append(sprig)

    # --- parchment hang tag on the top bar ---
    tag_top = TOP_BAR_Z - 0.015 - 0.02
    tag = make_box("HangTag", (TAG_X, 0.0, tag_top - TAG_SIZE[2] / 2.0),
                   TAG_SIZE, parchment)
    parts.append(tag)
    tag_twine = tapered_cyl_z("TagTwine", tag_top - 0.005,
                              TOP_BAR_Z - 0.015, 0.002, 0.002, 6, twine)
    tag_twine.location = (TAG_X, 0.0, 0.0)
    parts.append(tag_twine)

    # UV unwrap.
    for obj in parts:
        if obj.type == 'MESH':
            smart_uv_unwrap(obj)

    bpy.context.view_layer.update()

    # Winding checks.
    torus_flipped = {}
    for name, (o, center, R) in torus_parts.items():
        torus_flipped[name] = check_torus_winding(o, center, R)
    print("RACK_WINDING_TORUS:",
          {k: v for k, v in torus_flipped.items()})
    centroid_flipped = {}
    skip = set(torus_parts)
    for o in parts:
        if o.type == 'MESH' and o.name not in skip:
            centroid_flipped[o.name] = check_winding(o)
    print("RACK_WINDING_CENTROID:", centroid_flipped)

    # Measured gaps (no invented numbers).
    print("RACK_GAP bar ends x +-%.3f vs post outer faces x +-%.3f "
          "(bar ends embedded in posts %.3f)"
          % (BAR_LEN / 2.0, POST_X + POST_SIZE[0] / 2.0,
             BAR_LEN / 2.0 - (POST_X + POST_SIZE[0] / 2.0)))
    print("RACK_GAP tie ring top bar: R %.4f + r %.4f, inner edge %.4f "
          "vs bar half-diagonal %.4f (ring clears bar corners by %.4f)"
          % (TIE_R_TOP, TIE_r, TIE_R_TOP - TIE_r, 0.015 * math.sqrt(2),
             (TIE_R_TOP - TIE_r) - 0.015 * math.sqrt(2)))
    print("RACK_GAP tie ring mid bar: R %.4f + r %.4f, inner edge %.4f "
          "vs bar half-diagonal %.4f (ring clears bar corners by %.4f)"
          % (TIE_R_MID, TIE_r, TIE_R_MID - TIE_r, 0.0125 * math.sqrt(2),
             (TIE_R_MID - TIE_r) - 0.0125 * math.sqrt(2)))
    top_bot = bundle_top_z(TOP_BAR_Z, 0.015)
    mid_bot = bundle_top_z(MID_BAR_Z, 0.0125)
    print("RACK_GAP top bundles bottom z %.4f vs mid bundles top z %.4f "
          "(vertical clearance %.4f)"
          % (top_bot - BUNDLE_H - LEAF_DROP, mid_bot,
             (top_bot - BUNDLE_H - LEAF_DROP) - mid_bot))
    print("RACK_GAP top bundle B edge x %.3f vs mid bundle D edge x %.3f "
          "(x clearance %.3f)"
          % (0.12 + BUNDLE_R_BOT, 0.21 - BUNDLE_R_BOT,
             (0.21 - BUNDLE_R_BOT) - (0.12 + BUNDLE_R_BOT)))
    print("RACK_GAP top bundle A edge x %.3f vs mid bundle C edge x %.3f "
          "(x clearance %.3f)"
          % (-0.16 + BUNDLE_R_BOT, -0.06 - BUNDLE_R_BOT,
             (-0.06 - BUNDLE_R_BOT) - (-0.16 + BUNDLE_R_BOT)))
    print("RACK_GAP basket x %.3f..%.3f vs post inner faces x +-%.3f "
          "(clearance %.3f)"
          % (BASKET_CENTER[0] - BASKET_SIZE[0] / 2.0,
             BASKET_CENTER[0] + BASKET_SIZE[0] / 2.0,
             POST_X - POST_SIZE[0] / 2.0,
             (POST_X - POST_SIZE[0] / 2.0)
             - (BASKET_CENTER[0] + BASKET_SIZE[0] / 2.0)))
    print("RACK_GAP tag x %.4f..%.4f vs post inner face x %.3f "
          "(clearance %.4f)"
          % (TAG_X - TAG_SIZE[0] / 2.0, TAG_X + TAG_SIZE[0] / 2.0,
             POST_X - POST_SIZE[0] / 2.0,
             (POST_X - POST_SIZE[0] / 2.0)
             - (TAG_X + TAG_SIZE[0] / 2.0)))
    print("RACK_GAP mid bundles bottom z %.4f vs basket wall top z %.3f "
          "(clearance %.4f)"
          % (mid_bot - BUNDLE_H - LEAF_DROP,
             BASKET_SIZE[2] + BASKET_WALL_H,
             (mid_bot - BUNDLE_H - LEAF_DROP)
             - (BASKET_SIZE[2] + BASKET_WALL_H)))

    # Camera: auto-fit, target fill 78%. Front-right 3/4 view.
    cam = fit_camera_to_objects(parts, direction=(0.45, -0.85, 0.30),
                                lens=40.0, target_fill=0.78)
    setup_render(engine='BLENDER_EEVEE', res_x=1024, res_y=1024,
                 samples=64)

    render(os.path.join(ROOT, "renders",
                        "112-lowpoly-herb-drying-rack.png"))
    bpy.ops.wm.save_as_mainfile(
        filepath=os.path.join(ROOT, "scenes",
                              "112-lowpoly-herb-drying-rack.blend"))

    export_wireframe_segments(
        parts, cam, os.path.join("/tmp", "herb_drying_rack_wire.json"))

    counts = {o.name: poly_count(o) for o in parts if o.type == 'MESH'}
    total = total_poly_count(parts)
    tris = sum(1 for o in parts if o.type == 'MESH'
               for p in o.data.polygons if len(p.vertices) == 3)
    quads = sum(1 for o in parts if o.type == 'MESH'
                for p in o.data.polygons if len(p.vertices) == 4)
    ngons = sum(1 for o in parts if o.type == 'MESH'
                for p in o.data.polygons if len(p.vertices) > 4)
    print("RACK_POLY total=%d tris=%d quads=%d ngons=%d"
          % (total, tris, quads, ngons))
    for name, c in counts.items():
        print("RACK_POLY %s=%d" % (name, c))
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for o in parts:
        if o.type != 'MESH':
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            mins = Vector(map(min, mins, w))
            maxs = Vector(map(max, maxs, w))
    print("RACK_SIZE: %.3f x %.3f x %.3f m" % (
        maxs.x - mins.x, maxs.y - mins.y, maxs.z - mins.z))

    note = os.path.join(ROOT, "scenes",
                        "112-lowpoly-herb-drying-rack.md")
    with open(note, "w", encoding="utf-8") as f:
        f.write("# 112 低模游戏道具：炼金草药晾晒架\n\n")
        f.write("低多边形游戏道具资产，平面着色（flat shading），干净拓扑。"
                "木质晾架（两根立柱 + 脚撑 + 上下两根横杆）上用麻绳环"
                "吊着四束草药（鼠尾草 / 薰衣草 / 洋甘菊 / 薄荷，四色），"
                "架底一只木篮里平放着三株散草药，顶杆上还挂着一张羊皮纸"
                "吊牌。接 047 炼金实验室场景的道具线；晾晒架与悬挂草药束"
                "类首次——此前全是器皿/角色/场景件，带悬挂束的木质晾架"
                "是新几何类型。\n\n")
        f.write("## 结构\n\n")
        f.write("- 立柱（Post_L / Post_R）：木柱 %.3f×%.3f×%.3f m，"
                "x ±%.2f，z 0–%.2f\n"
                % (POST_SIZE[0], POST_SIZE[1], POST_SIZE[2], POST_X,
                   POST_SIZE[2]))
        f.write("- 脚撑（Foot_L / Foot_R）：深色木条 %.3f×%.3f×%.3f m，"
                "沿 Y 向，z 0–%.3f\n"
                % (FOOT_SIZE[0], FOOT_SIZE[1], FOOT_SIZE[2],
                   FOOT_SIZE[2]))
        f.write("- 横杆：顶杆 %.3f m 长、0.03×0.03，z %.3f；"
                "中杆 %.3f m 长、0.025×0.025，z %.3f；"
                "两端各埋进立柱 %.3f\n"
                % (BAR_LEN, TOP_BAR_Z, BAR_LEN, MID_BAR_Z,
                   BAR_LEN / 2.0 - (POST_X + POST_SIZE[0] / 2.0)))
        f.write("- 草药束（Bundle_Sage / Lavender / Chamomile / Mint）："
                "倒锥体，%d 段，上 r %.3f、下 r %.3f、高 %.3f；"
                "顶杆两束 x %.2f / %.2f，中杆两束 x %.2f / %.2f\n"
                % (BUNDLE_SIDES, BUNDLE_R_TOP, BUNDLE_R_BOT, BUNDLE_H,
                   -0.16, 0.12, -0.06, 0.21))
        f.write("- 茎（Stem_*）：麻绳色细圆柱 r %.3f，"
                "连横杆底与束顶\n" % STEM_R)
        f.write("- 系环（Tie_*）：麻绳圆环，中心线圆 R %.3f（顶杆）/"
                "%.3f（中杆）、管 r %.4f，绕在横杆上\n"
                % (TIE_R_TOP, TIE_R_MID, TIE_r))
        f.write("- 叶刺（Leaf_*_1–6）：每束 6 支小锥，r %.3f、长 %.3f，"
                "绕束底边缘向下向外张开\n" % (LEAF_R, LEAF_LEN))
        f.write("- 木篮（Basket + 4 侧壁）：底板 %.3f×%.3f×%.3f m，"
                "中心 (%.2f, 0, %.4f)，侧壁高 %.3f；"
                "篮内三株平放草药（Sprig_1–3），长 0.10 m\n"
                % (BASKET_SIZE[0], BASKET_SIZE[1], BASKET_SIZE[2],
                   BASKET_CENTER[0], BASKET_CENTER[2], BASKET_WALL_H))
        f.write("- 吊牌（HangTag）：羊皮纸 %.3f×%.3f×%.3f m，"
                "x %.3f，麻绳吊线连顶杆\n"
                % (TAG_SIZE[0], TAG_SIZE[1], TAG_SIZE[2], TAG_X))
        f.write("- 整体约 %.3f m 宽 × %.3f m 深 × %.3f m 高\n"
                % (maxs.x - mins.x, maxs.y - mins.y, maxs.z - mins.z))
        f.write("\n## 面数\n\n")
        f.write("- 总面数：%d（三角面 %d，四边面 %d，N-gon %d）\n"
                % (total, tris, quads, ngons))
        for name, c in counts.items():
            f.write("- %s：%d\n" % (name, c))
        f.write("\n## 绕向自检\n\n")
        f.write("麻绳系环用圆环中心线法检查；其余凸部件（立柱、脚撑、"
                "横杆、茎、束体、叶刺、木篮、吊牌）用质心法检查。\n\n")
        for name, n in torus_flipped.items():
            f.write("- %s：圆环中心线法线检查，内翻面 %d\n" % (name, n))
        for name, n in centroid_flipped.items():
            f.write("- %s：内翻面 %d\n" % (name, n))
        f.write("\n## 实测间隙\n\n")
        f.write("- 横杆两端 x ±%.3f，立柱外侧面 x ±%.3f，"
                "杆端埋进立柱 %.3f\n"
                % (BAR_LEN / 2.0, POST_X + POST_SIZE[0] / 2.0,
                   BAR_LEN / 2.0 - (POST_X + POST_SIZE[0] / 2.0)))
        f.write("- 系环中心线 R %.4f（顶杆）/ %.4f（中杆），管 r %.4f，"
                "环内缘离杆心 %.4f / %.4f，杆半对角 %.4f / %.4f，"
                "环套住横杆、余量 %.4f / %.4f\n"
                % (TIE_R_TOP, TIE_R_MID, TIE_r,
                   TIE_R_TOP - TIE_r, TIE_R_MID - TIE_r,
                   0.015 * math.sqrt(2), 0.0125 * math.sqrt(2),
                   (TIE_R_TOP - TIE_r) - 0.015 * math.sqrt(2),
                   (TIE_R_MID - TIE_r) - 0.0125 * math.sqrt(2)))
        f.write("- 顶杆束叶尖 z %.4f，中杆束顶 z %.4f，"
                "上下束垂直净空 %.4f\n"
                % (top_bot - BUNDLE_H - LEAF_DROP, mid_bot,
                   (top_bot - BUNDLE_H - LEAF_DROP) - mid_bot))
        f.write("- 顶杆 B 束右缘 x %.3f，中杆 D 束左缘 x %.3f，"
                "x 向间隙 %.3f\n"
                % (0.12 + BUNDLE_R_BOT, 0.21 - BUNDLE_R_BOT,
                   (0.21 - BUNDLE_R_BOT) - (0.12 + BUNDLE_R_BOT)))
        f.write("- 顶杆 A 束右缘 x %.3f，中杆 C 束左缘 x %.3f，"
                "x 向间隙 %.3f\n"
                % (-0.16 + BUNDLE_R_BOT, -0.06 - BUNDLE_R_BOT,
                   (-0.06 - BUNDLE_R_BOT) - (-0.16 + BUNDLE_R_BOT)))
        f.write("- 木篮 x %.3f–%.3f，立柱内面 x ±%.3f，间隙 %.3f\n"
                % (BASKET_CENTER[0] - BASKET_SIZE[0] / 2.0,
                   BASKET_CENTER[0] + BASKET_SIZE[0] / 2.0,
                   POST_X - POST_SIZE[0] / 2.0,
                   (POST_X - POST_SIZE[0] / 2.0)
                   - (BASKET_CENTER[0] + BASKET_SIZE[0] / 2.0)))
        f.write("- 吊牌 x %.4f–%.4f，立柱内面 x %.3f，间隙 %.4f\n"
                % (TAG_X - TAG_SIZE[0] / 2.0,
                   TAG_X + TAG_SIZE[0] / 2.0,
                   POST_X - POST_SIZE[0] / 2.0,
                   (POST_X - POST_SIZE[0] / 2.0)
                   - (TAG_X + TAG_SIZE[0] / 2.0)))
        f.write("- 中杆束叶尖 z %.4f，篮壁顶 z %.3f，净空 %.4f\n"
                % (mid_bot - BUNDLE_H - LEAF_DROP,
                   BASKET_SIZE[2] + BASKET_WALL_H,
                   (mid_bot - BUNDLE_H - LEAF_DROP)
                   - (BASKET_SIZE[2] + BASKET_WALL_H)))
        f.write("\n## 材质\n\n")
        f.write("- Rack_Wood：立柱 / 中杆 / 篮侧壁木材（roughness 0.8）\n")
        f.write("- Rack_WoodDark：脚撑 / 顶杆 / 篮底深色木材"
                "（roughness 0.85）\n")
        f.write("- Rack_Twine：麻绳系环 / 茎 / 吊线（roughness 0.9）\n")
        f.write("- Rack_Herb_Sage / Lavender / Chamomile / Mint："
                "四色草药（roughness 0.85）\n")
        f.write("- Rack_Sprig_1–3：篮内散草药（与束色对应）\n")
        f.write("- Rack_Parchment：羊皮纸吊牌（roughness 0.85）\n\n")
        f.write("## 渲染\n\n")
        f.write("- Blender 5.3 / Eevee，1024x1024，三点式影棚灯光，40mm 镜头\n")
        f.write("- 相机自动取景（fit_camera_to_objects，目标填充 78%，"
                "方向 (0.45, -0.85, 0.30) 右前 3/4 视角；四束草药、"
                "木篮与吊牌均可见）\n")
        f.write("- 线框图：同角度，美观渲染 + 真实投影边线叠加（可见边判定）\n")
        f.write("- 备注：木材与草药在影棚光下偏淡，是仓库既有影棚风格"
                "（同 053/058/059/068）\n")
    print("NOTE_WRITTEN:", note)


if __name__ == "__main__":
    main()
