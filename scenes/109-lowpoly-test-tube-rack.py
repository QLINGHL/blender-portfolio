# -*- coding: utf-8 -*-
"""109 低模游戏道具：炼金试管架（Alchemist's Test Tube Rack）
Low-poly game alchemy test tube rack: a wooden rack (base plate,
two side panels, top plate) holding six glass test tubes with
different coloured liquids; three tubes corked, three open.
Game-asset standard, flat shading.
Overall ~0.38 m wide x ~0.12 m deep x ~0.19 m tall. Eevee beauty +
wireframe renders, .blend + note.
Run: blender --background --python 109-lowpoly-test-tube-rack.py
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


def make_glass(name, color, alpha=0.35):
    """Stylized glass: Principled BSDF with alpha + dithered
    transparency (059/066)."""
    mat = solid_material(name, color, metallic=0.0, roughness=0.12)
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
BASE_SIZE = (0.38, 0.12, 0.015)   # wooden base plate, z 0..0.015
BASE_CENTER = (0.0, 0.0, 0.0075)
SIDE_SIZE = (0.015, 0.12, 0.16)   # side panels, z 0.015..0.175
SIDE_X = 0.1725
TOP_SIZE = (0.345, 0.10, 0.012)   # top plate, z 0.150..0.162, ends embedded 0.0075 into side panels
TOP_CENTER = (0.0, 0.0, 0.156)
TUBE_XS = [-0.125, -0.075, -0.025, 0.025, 0.075, 0.125]
TUBE_Z0 = 0.028                   # tube bottom (hangs above base)
TUBE_PROFILE = [                  # test tube, lathe (r, z), rim lip
    (0.002, 0.000), (0.009, 0.0015), (0.013, 0.006), (0.014, 0.012),
    (0.014, 0.132), (0.017, 0.134), (0.017, 0.140), (0.0145, 0.140),
]
TUBE_SIDES = 16
TUBE_R = 0.014
TUBE_RIM_R = 0.017
LIQUID_R = 0.0115
LIQUID_Z0 = 0.032                 # liquid bottom, inside tube
LIQUID_TOPS = [0.075, 0.095, 0.065, 0.105, 0.085, 0.115]
LIQUID_COLORS = [                 # red / green / blue / amber / violet / teal
    (0.80, 0.12, 0.12), (0.15, 0.65, 0.20), (0.15, 0.30, 0.85),
    (0.85, 0.45, 0.10), (0.55, 0.20, 0.75), (0.10, 0.60, 0.60),
]
LIQUID_NAMES = ["Red", "Green", "Blue", "Amber", "Violet", "Teal"]
CORKED = [0, 2, 4]                # tubes 1, 3, 5 carry cork stoppers
CORK_Z0, CORK_Z1 = 0.155, 0.176
CORK_R0, CORK_R1 = 0.0135, 0.0155
CORK_SIDES = 10


def main():
    clear_scene()
    make_world_gradient()
    add_ground()
    studio_lights(target=(0, 0, 0.10))

    wood = solid_material("Rack_Wood", (0.45, 0.30, 0.16),
                          metallic=0.0, roughness=0.8)
    wood_dark = solid_material("Rack_WoodDark", (0.35, 0.22, 0.11),
                               metallic=0.0, roughness=0.85)
    cork = solid_material("Rack_Cork", (0.62, 0.45, 0.26),
                          metallic=0.0, roughness=0.9)
    glass = make_glass("Rack_Glass", (0.75, 0.88, 0.95), alpha=0.35)
    liquids = [solid_material("Rack_Liquid_%s" % n, c,
                              metallic=0.0, roughness=0.25)
               for n, c in zip(LIQUID_NAMES, LIQUID_COLORS)]

    parts = []
    lathe_parts = {}

    # --- wooden rack ---
    base = make_box("Base", BASE_CENTER, BASE_SIZE, wood)
    parts.append(base)
    for side, sx in (("Side_L", -SIDE_X), ("Side_R", SIDE_X)):
        panel = make_box(side, (sx, 0.0, 0.015 + SIDE_SIZE[2] / 2.0),
                         SIDE_SIZE, wood_dark)
        parts.append(panel)
    top = make_box("TopPlate", TOP_CENTER, TOP_SIZE, wood)
    parts.append(top)

    # --- six test tubes ---
    for idx, tx in enumerate(TUBE_XS):
        tube = lathe_z("Tube_%d" % (idx + 1), TUBE_PROFILE, TUBE_SIDES,
                       glass, z_base=TUBE_Z0, cap_bottom=True,
                       cap_top=False)
        tube.location = (tx, 0.0, 0.0)
        parts.append(tube)
        lathe_parts["Tube_%d" % (idx + 1)] = (tube, TUBE_PROFILE,
                                              TUBE_SIDES)
        liq = tapered_cyl_z("Liquid_%d" % (idx + 1), LIQUID_Z0,
                            LIQUID_TOPS[idx], LIQUID_R, LIQUID_R,
                            12, liquids[idx])
        liq.location = (tx, 0.0, 0.0)
        parts.append(liq)
        if idx in CORKED:
            ck = tapered_cyl_z("Cork_%d" % (idx + 1), CORK_Z0, CORK_Z1,
                               CORK_R0, CORK_R1, CORK_SIDES, cork)
            ck.location = (tx, 0.0, 0.0)
            parts.append(ck)

    # UV unwrap.
    for obj in parts:
        if obj.type == 'MESH':
            smart_uv_unwrap(obj)

    # Winding checks.
    lathe_flipped = {}
    for name, (o, prof, sides) in lathe_parts.items():
        lathe_flipped[name] = check_lathe_winding(o, prof, sides)
    print("RACK_WINDING_LATHE:",
          {k: len(v) for k, v in lathe_flipped.items()})
    centroid_flipped = {}
    skip = set(lathe_parts)
    for o in parts:
        if o.type == 'MESH' and o.name not in skip:
            centroid_flipped[o.name] = check_winding(o)
    print("RACK_WINDING_CENTROID:", centroid_flipped)

    # Measured gaps (no invented numbers).
    print("RACK_GAP tube bottom z %.3f vs base top z %.3f "
          "(tube hangs %.3f above base)"
          % (TUBE_Z0, BASE_SIZE[2], TUBE_Z0 - BASE_SIZE[2]))
    print("RACK_GAP rim lip z %.3f..%.3f vs top plate z %.3f..%.3f "
          "(lip bottom sits on plate top, lip top %.3f above plate top)"
          % (TUBE_Z0 + 0.134, TUBE_Z0 + 0.140,
             TOP_CENTER[2] - TOP_SIZE[2] / 2.0,
             TOP_CENTER[2] + TOP_SIZE[2] / 2.0,
             (TUBE_Z0 + 0.140) - (TOP_CENTER[2] + TOP_SIZE[2] / 2.0)))
    print("RACK_GAP tube r %.3f vs side panel inner face x %.3f "
          "(outer tube edge x %.3f, clearance %.3f)"
          % (TUBE_R, SIDE_X - SIDE_SIZE[0] / 2.0,
             max(TUBE_XS) + TUBE_R,
             (SIDE_X - SIDE_SIZE[0] / 2.0) - (max(TUBE_XS) + TUBE_R)))
    print("RACK_GAP tube spacing %.3f, tube r %.3f, gap between "
          "neighbouring tubes %.3f"
          % (TUBE_XS[1] - TUBE_XS[0], TUBE_R,
             (TUBE_XS[1] - TUBE_XS[0]) - 2 * TUBE_R))
    print("RACK_GAP liquid r %.4f vs tube inner r %.3f "
          "(liquid-to-wall gap %.4f)"
          % (LIQUID_R, TUBE_R, TUBE_R - LIQUID_R))
    print("RACK_GAP cork r %.4f..%.4f vs tube mouth r %.4f "
          "(cork wedged in mouth, protrudes %.3f above rim)"
          % (CORK_R0, CORK_R1, TUBE_PROFILE[-1][0],
             CORK_Z1 - (TUBE_Z0 + 0.140)))
    print("RACK_GAP top plate x %.3f..%.3f vs side panel inner faces "
          "x %.3f..%.3f (plate ends embedded in panels %.3f)"
          % (-TOP_SIZE[0] / 2.0, TOP_SIZE[0] / 2.0,
             -(SIDE_X - SIDE_SIZE[0] / 2.0),
             SIDE_X - SIDE_SIZE[0] / 2.0,
             TOP_SIZE[0] / 2.0 - (SIDE_X - SIDE_SIZE[0] / 2.0)))
    print("RACK_GAP liquid tops: %s (rim top z %.3f, highest liquid "
          "%.3f below rim)"
          % (["%.3f" % t for t in LIQUID_TOPS], TUBE_Z0 + 0.140,
             (TUBE_Z0 + 0.140) - max(LIQUID_TOPS)))

    # Camera: auto-fit, target fill 78%. Front-right 3/4 view.
    cam = fit_camera_to_objects(parts, direction=(0.5, -0.85, 0.3),
                                lens=40.0, target_fill=0.78)
    setup_render(engine='BLENDER_EEVEE', res_x=1024, res_y=1024,
                 samples=64)

    render(os.path.join(ROOT, "renders",
                        "109-lowpoly-test-tube-rack.png"))
    bpy.ops.wm.save_as_mainfile(
        filepath=os.path.join(ROOT, "scenes",
                              "109-lowpoly-test-tube-rack.blend"))

    export_wireframe_segments(
        parts, cam, os.path.join("/tmp", "test_tube_rack_wire.json"))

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

    note = os.path.join(ROOT, "scenes", "109-lowpoly-test-tube-rack.md")
    with open(note, "w", encoding="utf-8") as f:
        f.write("# 109 低模游戏道具：炼金试管架\n\n")
        f.write("低多边形游戏道具资产，平面着色（flat shading），干净拓扑。"
                "木质试管架（底板 + 两块侧板 + 顶板）上挂着六支玻璃试管，"
                "管内六色药液高低不同，其中 1、3、5 号管口塞着软木塞，"
                "2、4、6 号敞口、液面可见。接 047 炼金实验室场景的道具"
                "线；试管架类首次——此前全是器皿/角色/场景件，带多支试"
                "管的木质支架是新几何类型。\n\n")
        f.write("## 结构\n\n")
        f.write("- 底板（Base）：木板 %.3f×%.3f×%.3f m，z 0–%.3f\n"
                % (BASE_SIZE[0], BASE_SIZE[1], BASE_SIZE[2],
                   BASE_SIZE[2]))
        f.write("- 侧板（Side_L / Side_R）：深色木板 %.3f×%.3f×%.3f m，"
                "x ±%.4f，z %.3f–%.3f\n"
                % (SIDE_SIZE[0], SIDE_SIZE[1], SIDE_SIZE[2], SIDE_X,
                   0.015, 0.015 + SIDE_SIZE[2]))
        f.write("- 顶板（TopPlate）：木板 %.3f×%.3f×%.3f m，"
                "中心 (0, 0, %.3f)，z %.3f–%.3f，两端埋进侧板\n"
                % (TOP_SIZE[0], TOP_SIZE[1], TOP_SIZE[2],
                   TOP_CENTER[2], TOP_CENTER[2] - TOP_SIZE[2] / 2.0,
                   TOP_CENTER[2] + TOP_SIZE[2] / 2.0))
        f.write("- 试管（Tube_1–6）：玻璃车削件，%d 段，轮廓 %d 点，"
                "管身 r %.3f、管口翻边 r %.3f，管底 z %.3f、"
                "管口顶 z %.3f，六支 x = %s，间距 %.3f\n"
                % (TUBE_SIDES, len(TUBE_PROFILE), TUBE_R, TUBE_RIM_R,
                   TUBE_Z0, TUBE_Z0 + 0.140,
                   ", ".join("%.3f" % x for x in TUBE_XS),
                   TUBE_XS[1] - TUBE_XS[0]))
        f.write("- 药液（Liquid_1–6）：圆柱 r %.4f，z %.3f 起，"
                "液面高度分别为 %s（红 / 绿 / 蓝 / 琥珀 / 紫 / 青）\n"
                % (LIQUID_R, LIQUID_Z0,
                   ", ".join("%.3f" % t for t in LIQUID_TOPS)))
        f.write("- 软木塞（Cork_1/3/5）：锥形圆柱 r %.4f–%.4f，"
                "z %.3f–%.3f，塞进 1、3、5 号管口，"
                "高出管口 %.3f\n"
                % (CORK_R0, CORK_R1, CORK_Z0, CORK_Z1,
                   CORK_Z1 - (TUBE_Z0 + 0.140)))
        f.write("- 整体约 %.3f m 宽 × %.3f m 深 × %.3f m 高\n"
                % (maxs.x - mins.x, maxs.y - mins.y, maxs.z - mins.z))
        f.write("\n## 面数\n\n")
        f.write("- 总面数：%d（三角面 %d，四边面 %d，N-gon %d）\n"
                % (total, tris, quads, ngons))
        for name, c in counts.items():
            f.write("- %s：%d\n" % (name, c))
        f.write("\n## 绕向自检\n\n")
        f.write("六支试管用车削轮廓段法线检查；其余凸部件（底板、"
                "侧板、顶板、药液、软木塞）用质心法检查。\n\n")
        for name, bad in lathe_flipped.items():
            f.write("- %s：车削轮廓段法线检查，内翻面 %d\n"
                    % (name, len(bad)))
        for name, n in centroid_flipped.items():
            f.write("- %s：内翻面 %d\n" % (name, n))
        f.write("\n## 实测间隙\n\n")
        f.write("- 管底 z %.3f，底板顶 z %.3f，试管悬空 %.3f\n"
                % (TUBE_Z0, BASE_SIZE[2], TUBE_Z0 - BASE_SIZE[2]))
        f.write("- 管口翻边 z %.3f–%.3f，顶板 z %.3f–%.3f，"
                "翻边下沿坐在板顶、顶面高出板顶 %.3f，"
                "试管挂在板上\n"
                % (TUBE_Z0 + 0.134, TUBE_Z0 + 0.140,
                   TOP_CENTER[2] - TOP_SIZE[2] / 2.0,
                   TOP_CENTER[2] + TOP_SIZE[2] / 2.0,
                   (TUBE_Z0 + 0.140)
                   - (TOP_CENTER[2] + TOP_SIZE[2] / 2.0)))
        f.write("- 外侧试管外缘 x %.3f，侧板内面 x %.3f，间隙 %.3f\n"
                % (max(TUBE_XS) + TUBE_R,
                   SIDE_X - SIDE_SIZE[0] / 2.0,
                   (SIDE_X - SIDE_SIZE[0] / 2.0)
                   - (max(TUBE_XS) + TUBE_R)))
        f.write("- 相邻试管间距 %.3f，管身 r %.3f，管间间隙 %.3f\n"
                % (TUBE_XS[1] - TUBE_XS[0], TUBE_R,
                   (TUBE_XS[1] - TUBE_XS[0]) - 2 * TUBE_R))
        f.write("- 药液 r %.4f，管内壁 r %.3f，液面离管壁 %.4f\n"
                % (LIQUID_R, TUBE_R, TUBE_R - LIQUID_R))
        f.write("- 软木塞 r %.4f–%.4f，管口内缘 r %.4f，"
                "塞子楔进管口，高出管口 %.3f\n"
                % (CORK_R0, CORK_R1, TUBE_PROFILE[-1][0],
                   CORK_Z1 - (TUBE_Z0 + 0.140)))
        f.write("- 顶板两端 x ±%.3f，侧板内面 x ±%.3f，"
                "板端埋进侧板 %.3f\n"
                % (TOP_SIZE[0] / 2.0, SIDE_X - SIDE_SIZE[0] / 2.0,
                   TOP_SIZE[0] / 2.0 - (SIDE_X - SIDE_SIZE[0] / 2.0)))
        f.write("- 液面最高 %.3f，管口顶 z %.3f，最高液面低于管口 %.3f\n"
                % (max(LIQUID_TOPS), TUBE_Z0 + 0.140,
                   (TUBE_Z0 + 0.140) - max(LIQUID_TOPS)))
        f.write("\n## 材质\n\n")
        f.write("- Rack_Wood：底板 / 顶板木材（roughness 0.8）\n")
        f.write("- Rack_WoodDark：两侧板深色木材（roughness 0.85）\n")
        f.write("- Rack_Glass：试管淡蓝半透明（Alpha 0.35，"
                "dithered，roughness 0.12）\n")
        f.write("- Rack_Liquid_Red/Green/Blue/Amber/Violet/Teal："
                "六色药液（roughness 0.25）\n")
        f.write("- Rack_Cork：软木塞（roughness 0.9）\n\n")
        f.write("## 渲染\n\n")
        f.write("- Blender 5.3 / Eevee，1024x1024，三点式影棚灯光，40mm 镜头\n")
        f.write("- 相机自动取景（fit_camera_to_objects，目标填充 78%，"
                "方向 (0.5, -0.85, 0.3) 右前 3/4 视角；六支试管、"
                "六色药液与三枚软木塞均可见）\n")
        f.write("- 线框图：同角度，美观渲染 + 真实投影边线叠加（可见边判定）\n")
        f.write("- 备注：玻璃与木材在影棚光下偏淡，是仓库既有影棚风格"
                "（同 053/058/059/068）\n")
    print("NOTE_WRITTEN:", note)


if __name__ == "__main__":
    main()
