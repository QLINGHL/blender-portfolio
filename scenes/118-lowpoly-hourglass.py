# -*- coding: utf-8 -*-
"""118 低模游戏道具：炼金沙漏（Alchemist's Hourglass）
Low-poly game alchemy hourglass: two glass bulbs (one lathe surface),
wooden end discs joined by three pillars, brass collar rings, a sand
pile in the lower bulb, remaining sand in the upper bulb, and a thin
falling sand stream through the neck.
Game-asset standard, flat shading.
Overall ~0.28 m wide x ~0.28 m deep x ~0.40 m tall. Eevee beauty +
wireframe renders, .blend + note.
Run: blender --background --python 118-lowpoly-hourglass.py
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
GLASS_Z0 = 0.020          # glass bottom flat (embedded in base disc)
GLASS_Z1 = 0.360          # glass top flat (embedded in top disc)
# hourglass glass profile (r, z relative to GLASS_Z0), symmetric bulbs
GLASS_PROFILE = [
    (0.085, 0.000), (0.104, 0.012), (0.114, 0.040), (0.108, 0.075),
    (0.070, 0.115), (0.028, 0.145), (0.013, 0.160), (0.0105, 0.170),
    (0.013, 0.180), (0.028, 0.195), (0.070, 0.225), (0.108, 0.265),
    (0.114, 0.300), (0.104, 0.328), (0.085, 0.340),
]
GLASS_SIDES = 24
NECK_R = 0.0105          # narrowest neck radius (profile mid)
BASE_R = 0.145           # wooden end disc radius
BASE_Z0, BASE_Z1 = 0.0, 0.025
TOP_Z0, TOP_Z1 = 0.355, 0.380
PILLAR_R = 0.012
PILLAR_RAD = 0.130       # pillar circle radius (inner edge 0.118,
                         # clears glass max r 0.114 by 0.004)
PILLAR_Z0, PILLAR_Z1 = 0.020, 0.360   # embedded 0.005 into each disc
PILLAR_ANGLES = (90.0, 210.0, 330.0)  # back + two front sides
FINIAL_R = 0.018
FINIAL_Z = TOP_Z1 + FINIAL_R - 0.004  # centre; bottom buried 0.004
COLLAR_R, COLLAR_r = 0.107, 0.006     # brass ring around each bulb
COLLAR_Z = (0.045, 0.335)
# bottom sand pile (lathe, z_base relative), apex up
PILE_Z0 = 0.030
PILE_PROFILE = [
    (0.095, 0.000), (0.088, 0.020), (0.060, 0.045),
    (0.028, 0.068), (0.006, 0.082),
]
# top sand, still in the upper bulb (lathe, apex down)
TOPSAND_Z0 = 0.255
TOPSAND_PROFILE = [
    (0.006, 0.000), (0.030, 0.020), (0.062, 0.045),
    (0.088, 0.068), (0.096, 0.085),
]
STREAM_R = 0.0028
STREAM_Z0, STREAM_Z1 = 0.110, 0.255


def glass_radius_at(z_world):
    """Linear interpolation of the glass profile radius at a world z."""
    z = z_world - GLASS_Z0
    for k in range(len(GLASS_PROFILE) - 1):
        r0, z0 = GLASS_PROFILE[k]
        r1, z1 = GLASS_PROFILE[k + 1]
        if z0 <= z <= z1:
            t = (z - z0) / (z1 - z0) if z1 > z0 else 0.0
            return r0 + (r1 - r0) * t
    return None


def main():
    clear_scene()
    make_world_gradient()
    add_ground()
    studio_lights(target=(0, 0, 0.19))

    wood = solid_material("Hourglass_Wood", (0.32, 0.20, 0.10),
                          metallic=0.0, roughness=0.8)
    brass = solid_material("Hourglass_Brass", (0.72, 0.55, 0.22),
                           metallic=0.75, roughness=0.35)
    sand = solid_material("Hourglass_Sand", (0.78, 0.60, 0.28),
                          metallic=0.0, roughness=0.9)
    glass = make_glass("Hourglass_Glass", (0.75, 0.88, 0.95), alpha=0.35)

    parts = []
    lathe_parts = {}   # name -> (obj, profile, sides)
    torus_parts = {}   # name -> (obj, major_seg, minor_seg)

    # --- glass bulbs: one lathe surface, both ends capped ---
    glass_obj = lathe_z("Glass", GLASS_PROFILE, GLASS_SIDES, glass,
                        z_base=GLASS_Z0, cap_bottom=True, cap_top=True)
    parts.append(glass_obj)
    lathe_parts["Glass"] = (glass_obj, GLASS_PROFILE, GLASS_SIDES)

    # --- wooden end discs ---
    base = tapered_cyl_z("Base", BASE_Z0, BASE_Z1, BASE_R, BASE_R,
                         24, wood)
    parts.append(base)
    top = tapered_cyl_z("TopDisc", TOP_Z0, TOP_Z1, BASE_R, BASE_R,
                        24, wood)
    parts.append(top)

    # --- three pillars (back + two front sides, front centre clear) ---
    for pi, ang in enumerate(PILLAR_ANGLES):
        a = math.radians(ang)
        px, py = PILLAR_RAD * math.cos(a), PILLAR_RAD * math.sin(a)
        pillar = tapered_cyl_z("Pillar_%d" % (pi + 1),
                               PILLAR_Z0, PILLAR_Z1,
                               PILLAR_R, PILLAR_R, 12, wood)
        pillar.location = (px, py, 0.0)
        parts.append(pillar)

    # --- brass finial on top ---
    bpy.ops.mesh.primitive_ico_sphere_add(
        subdivisions=1, radius=FINIAL_R, location=(0, 0, FINIAL_Z))
    finial = bpy.context.active_object
    finial.name = "Finial"
    finial.data.materials.append(brass)
    flat_shade(finial)
    parts.append(finial)

    # --- brass collar rings around each bulb ---
    for ci, cz in enumerate(COLLAR_Z):
        collar = torus_z("Collar_%d" % (ci + 1), COLLAR_R, COLLAR_r,
                         24, 6, brass)
        collar.location = (0, 0, cz)
        parts.append(collar)
        torus_parts["Collar_%d" % (ci + 1)] = (collar, 24, 6)

    # --- sand: bottom pile + top remainder + falling stream ---
    pile = lathe_z("SandPile", PILE_PROFILE, GLASS_SIDES, sand,
                   z_base=PILE_Z0, cap_bottom=True, cap_top=True)
    parts.append(pile)
    lathe_parts["SandPile"] = (pile, PILE_PROFILE, GLASS_SIDES)
    topsand = lathe_z("SandTop", TOPSAND_PROFILE, GLASS_SIDES, sand,
                      z_base=TOPSAND_Z0, cap_bottom=True, cap_top=True)
    parts.append(topsand)
    lathe_parts["SandTop"] = (topsand, TOPSAND_PROFILE, GLASS_SIDES)
    stream = tapered_cyl_z("SandStream", STREAM_Z0, STREAM_Z1,
                           STREAM_R, STREAM_R, 8, sand)
    parts.append(stream)

    # UV unwrap.
    for obj in parts:
        if obj.type == 'MESH':
            smart_uv_unwrap(obj)

    bpy.context.view_layer.update()

    # Winding checks.
    lathe_flipped = {}
    for name, (o, prof, sides) in lathe_parts.items():
        lathe_flipped[name] = check_lathe_winding(o, prof, sides)
    print("HOURGLASS_WINDING_LATHE:",
          {k: len(v) for k, v in lathe_flipped.items()})
    torus_flipped = {}
    for name, (o, maj, mnr) in torus_parts.items():
        torus_flipped[name] = check_torus_winding(o, maj, mnr)
    print("HOURGLASS_WINDING_TORUS:",
          {k: len(v) for k, v in torus_flipped.items()})
    centroid_flipped = {}
    skip = set(lathe_parts) | set(torus_parts)
    for o in parts:
        if o.type == 'MESH' and o.name not in skip:
            centroid_flipped[o.name] = check_winding(o)
    print("HOURGLASS_WINDING_CENTROID:", centroid_flipped)

    # Measured gaps (no invented numbers): sand must stay inside glass.
    for z, r, label in (
            (PILE_Z0, PILE_PROFILE[0][0], "pile base"),
            (PILE_Z0 + 0.020, PILE_PROFILE[1][0], "pile mid-low"),
            (PILE_Z0 + 0.045, PILE_PROFILE[2][0], "pile mid"),
            (PILE_Z0 + 0.082, PILE_PROFILE[4][0], "pile apex"),
            (TOPSAND_Z0, TOPSAND_PROFILE[0][0], "top sand apex"),
            (TOPSAND_Z0 + 0.045, TOPSAND_PROFILE[2][0], "top sand mid"),
            (TOPSAND_Z0 + 0.085, TOPSAND_PROFILE[4][0], "top sand top")):
        gr = glass_radius_at(z)
        print("HOURGLASS_GAP %s z=%.3f sand r=%.4f glass r=%.4f "
              "clearance=%.4f" % (label, z, r, gr, gr - r))
    print("HOURGLASS_GAP stream r %.4f vs neck r %.4f (clearance %.4f)"
          % (STREAM_R, NECK_R, NECK_R - STREAM_R))
    print("HOURGLASS_GAP glass bottom z %.3f vs base top z %.3f "
          "(embedded %.3f)" % (GLASS_Z0, BASE_Z1, BASE_Z1 - GLASS_Z0))
    print("HOURGLASS_GAP glass top z %.3f vs top disc bottom z %.3f "
          "(embedded %.3f)" % (GLASS_Z1, TOP_Z0, GLASS_Z1 - TOP_Z0))
    print("HOURGLASS_GAP pillar z %.3f..%.3f vs base top %.3f / "
          "top disc bottom %.3f (embedded %.3f / %.3f)"
          % (PILLAR_Z0, PILLAR_Z1, BASE_Z1, TOP_Z0,
             BASE_Z1 - PILLAR_Z0, PILLAR_Z1 - TOP_Z0))
    print("HOURGLASS_GAP pillar r %.3f at circle r %.3f vs "
          "glass max r %.3f (pillar inner edge clears glass by %.3f)"
          % (PILLAR_R, PILLAR_RAD, max(r for r, _ in GLASS_PROFILE),
             PILLAR_RAD - PILLAR_R
             - max(r for r, _ in GLASS_PROFILE)))
    print("HOURGLASS_GAP collar tube r %.4f at z %.3f: glass r %.4f, "
          "collar outer %.4f (proud %.4f)"
          % (COLLAR_r, COLLAR_Z[0], glass_radius_at(COLLAR_Z[0]),
             COLLAR_R + COLLAR_r,
             (COLLAR_R + COLLAR_r) - glass_radius_at(COLLAR_Z[0])))
    print("HOURGLASS_GAP stream z %.3f..%.3f vs pile apex z %.3f / "
          "top sand apex z %.3f (overlap %.3f / gap %.3f)"
          % (STREAM_Z0, STREAM_Z1, PILE_Z0 + PILE_PROFILE[-1][1],
             TOPSAND_Z0, PILE_Z0 + PILE_PROFILE[-1][1] - STREAM_Z0,
             TOPSAND_Z0 - STREAM_Z1))
    print("HOURGLASS_GAP finial bottom z %.4f vs top disc top z %.3f "
          "(buried %.4f)"
          % (FINIAL_Z - FINIAL_R, TOP_Z1, TOP_Z1 - (FINIAL_Z - FINIAL_R)))

    # Camera: auto-fit, target fill 78%. Front-right 3/4 elevated view.
    cam = fit_camera_to_objects(parts, direction=(0.5, -0.85, 0.25),
                                lens=40.0, target_fill=0.78)
    setup_render(engine='BLENDER_EEVEE', res_x=1024, res_y=1024,
                 samples=64)

    render(os.path.join(ROOT, "renders", "118-lowpoly-hourglass.png"))
    bpy.ops.wm.save_as_mainfile(
        filepath=os.path.join(ROOT, "scenes",
                              "118-lowpoly-hourglass.blend"))

    export_wireframe_segments(
        parts, cam, os.path.join("/tmp", "hourglass_wire.json"))

    counts = {o.name: poly_count(o) for o in parts if o.type == 'MESH'}
    total = total_poly_count(parts)
    tris = sum(1 for o in parts if o.type == 'MESH'
               for p in o.data.polygons if len(p.vertices) == 3)
    quads = sum(1 for o in parts if o.type == 'MESH'
                for p in o.data.polygons if len(p.vertices) == 4)
    ngons = sum(1 for o in parts if o.type == 'MESH'
                for p in o.data.polygons if len(p.vertices) > 4)
    print("HOURGLASS_POLY total=%d tris=%d quads=%d ngons=%d"
          % (total, tris, quads, ngons))
    for name, c in counts.items():
        print("HOURGLASS_POLY %s=%d" % (name, c))
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for o in parts:
        if o.type != 'MESH':
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            mins = Vector(map(min, mins, w))
            maxs = Vector(map(max, maxs, w))
    print("HOURGLASS_SIZE: %.3f x %.3f x %.3f m" % (
        maxs.x - mins.x, maxs.y - mins.y, maxs.z - mins.z))

    note = os.path.join(ROOT, "scenes", "118-lowpoly-hourglass.md")
    with open(note, "w", encoding="utf-8") as f:
        f.write("# 118 低模游戏道具：炼金沙漏\n\n")
        f.write("低多边形游戏道具资产，平面着色（flat shading），干净拓扑。"
                "双玻璃球一体车削成型，木质上下端盘由三根立柱连接，黄铜箍环"
                "箍住两球，下球内一座沙堆、上球内余沙未尽，颈口一线流沙正落"
                "向沙堆。接 047 炼金实验室场景的道具线；沙漏类首次——此前"
                "全是器皿/角色/场景件，双球玻璃件与流沙是新几何类型。\n\n")
        f.write("## 结构\n\n")
        f.write("- 玻璃（Glass）：一体车削，15 点轮廓、24 段，"
                "z %.3f–%.3f，最大球径 r %.3f（z %.3f / %.3f），"
                "颈口最窄 r %.4f（z %.3f），上下两端 r %.3f 平口，"
                "上下封口均为 proper 圆盘扇形（轮廓首尾点 r>0，096 教训）\n"
                % (GLASS_Z0, GLASS_Z1, 0.114, GLASS_Z0 + 0.040,
                   GLASS_Z0 + 0.300, NECK_R, GLASS_Z0 + 0.170, 0.085))
        f.write("- 底盘（Base）：木质圆柱 r %.3f，z %.3f–%.3f，"
                "玻璃底口埋进底盘 %.3f\n"
                % (BASE_R, BASE_Z0, BASE_Z1, BASE_Z1 - GLASS_Z0))
        f.write("- 顶盘（TopDisc）：木质圆柱 r %.3f，z %.3f–%.3f，"
                "玻璃顶口埋进顶盘 %.3f\n"
                % (BASE_R, TOP_Z0, TOP_Z1, GLASS_Z1 - TOP_Z0))
        f.write("- 立柱（Pillar_1–3）：木质圆柱 r %.3f，z %.3f–%.3f，"
                "分布圆 r %.3f，角度 90°/210°/330°（后一根、"
                "前两侧，正面中央无遮挡），两端各埋进端盘 %.3f\n"
                % (PILLAR_R, PILLAR_Z0, PILLAR_Z1, PILLAR_RAD,
                   BASE_Z1 - PILLAR_Z0))
        f.write("- 顶钮（Finial）：黄铜二十面体球 r %.3f，中心 "
                "z %.3f，底部埋进顶盘 %.4f\n"
                % (FINIAL_R, FINIAL_Z, TOP_Z1 - (FINIAL_Z - FINIAL_R)))
        f.write("- 箍环（Collar_1 / Collar_2）：黄铜圆环管，中心线 "
                "R %.3f、管 r %.3f，z %.3f / %.3f，箍在两球腰部\n"
                % (COLLAR_R, COLLAR_r, COLLAR_Z[0], COLLAR_Z[1]))
        f.write("- 沙堆（SandPile）：车削锥，底 r %.3f、顶 r %.3f，"
                "z %.3f–%.3f，锥顶在下球内\n"
                % (PILE_PROFILE[0][0], PILE_PROFILE[-1][0], PILE_Z0,
                   PILE_Z0 + PILE_PROFILE[-1][1]))
        f.write("- 余沙（SandTop）：倒置车削锥，底 r %.3f（锥尖朝下）、"
                "顶 r %.3f，z %.3f–%.3f，悬在上球内\n"
                % (TOPSAND_PROFILE[0][0], TOPSAND_PROFILE[-1][0],
                   TOPSAND_Z0, TOPSAND_Z0 + TOPSAND_PROFILE[-1][1]))
        f.write("- 流沙（SandStream）：细圆柱 r %.4f，z %.3f–%.3f，"
                "穿过颈口落向沙堆\n"
                % (STREAM_R, STREAM_Z0, STREAM_Z1))
        f.write("- 整体约 %.3f m 宽 × %.3f m 深 × %.3f m 高\n"
                % (maxs.x - mins.x, maxs.y - mins.y, maxs.z - mins.z))
        f.write("\n## 面数\n\n")
        f.write("- 总面数：%d（三角面 %d，四边面 %d，N-gon %d）\n"
                % (total, tris, quads, ngons))
        for name, c in counts.items():
            f.write("- %s：%d\n" % (name, c))
        f.write("\n## 绕向自检\n\n")
        f.write("玻璃 / 沙堆 / 余沙用车削轮廓段法检查；箍环用圆环管"
                "解析法检查；其余凸部件（底盘、顶盘、立柱、顶钮、"
                "流沙）用质心法检查。\n\n")
        for name, v in lathe_flipped.items():
            f.write("- %s：车削轮廓段法线检查，内翻面 %d\n"
                    % (name, len(v)))
        for name, v in torus_flipped.items():
            f.write("- %s：圆环管解析法线检查，内翻面 %d\n"
                    % (name, len(v)))
        for name, n in centroid_flipped.items():
            f.write("- %s：内翻面 %d\n" % (name, n))
        f.write("\n## 实测间隙\n\n")
        for z, r, label in (
                (PILE_Z0, PILE_PROFILE[0][0], "沙堆底"),
                (PILE_Z0 + 0.020, PILE_PROFILE[1][0], "沙堆中下"),
                (PILE_Z0 + 0.045, PILE_PROFILE[2][0], "沙堆中部"),
                (PILE_Z0 + 0.082, PILE_PROFILE[4][0], "沙堆锥顶"),
                (TOPSAND_Z0, TOPSAND_PROFILE[0][0], "余沙锥尖"),
                (TOPSAND_Z0 + 0.045, TOPSAND_PROFILE[2][0], "余沙中部"),
                (TOPSAND_Z0 + 0.085, TOPSAND_PROFILE[4][0], "余沙顶")):
            gr = glass_radius_at(z)
            f.write("- %s：z %.3f 处沙 r %.4f、玻璃 r %.4f，"
                    "净空 %.4f\n" % (label, z, r, gr, gr - r))
        f.write("- 流沙 r %.4f 穿过颈口 r %.4f，净空 %.4f\n"
                % (STREAM_R, NECK_R, NECK_R - STREAM_R))
        f.write("- 玻璃底口 z %.3f 埋进底盘顶面 z %.3f，埋入 %.3f；"
                "玻璃顶口 z %.3f 埋进顶盘底面 z %.3f，埋入 %.3f\n"
                % (GLASS_Z0, BASE_Z1, BASE_Z1 - GLASS_Z0,
                   GLASS_Z1, TOP_Z0, GLASS_Z1 - TOP_Z0))
        f.write("- 立柱 z %.3f–%.3f，两端各埋进端盘 %.3f；"
                "立柱内缘离玻璃最大球径 %.3f\n"
                % (PILLAR_Z0, PILLAR_Z1, BASE_Z1 - PILLAR_Z0,
                   PILLAR_RAD - PILLAR_R
                   - max(r for r, _ in GLASS_PROFILE)))
        f.write("- 箍环 z %.3f：玻璃 r %.4f，箍环外缘 %.4f，"
                "探出玻璃 %.4f\n"
                % (COLLAR_Z[0], glass_radius_at(COLLAR_Z[0]),
                   COLLAR_R + COLLAR_r,
                   (COLLAR_R + COLLAR_r) - glass_radius_at(COLLAR_Z[0])))
        f.write("- 流沙 z %.3f–%.3f，下端埋进沙堆锥顶 %.3f，"
                "上端离余沙锥尖 %.3f\n"
                % (STREAM_Z0, STREAM_Z1,
                   PILE_Z0 + PILE_PROFILE[-1][1] - STREAM_Z0,
                   TOPSAND_Z0 - STREAM_Z1))
        f.write("- 顶钮底 z %.4f 埋进顶盘顶面 z %.3f，埋入 %.4f\n"
                % (FINIAL_Z - FINIAL_R, TOP_Z1,
                   TOP_Z1 - (FINIAL_Z - FINIAL_R)))
        f.write("\n## 材质\n\n")
        f.write("- Hourglass_Wood：端盘与立柱深胡桃木（roughness 0.8）\n")
        f.write("- Hourglass_Brass：箍环与顶钮黄铜（metallic 0.75，"
                "roughness 0.35）\n")
        f.write("- Hourglass_Sand：沙堆 / 余沙 / 流沙金沙色"
                "（roughness 0.9）\n")
        f.write("- Hourglass_Glass：玻璃淡蓝半透明（Alpha 0.35，"
                "dithered，roughness 0.12）\n\n")
        f.write("## 渲染\n\n")
        f.write("- Blender 5.3 / Eevee，1024x1024，三点式影棚灯光，40mm 镜头\n")
        f.write("- 相机自动取景（fit_camera_to_objects，目标填充 78%，"
                "方向 (0.5, -0.85, 0.25) 右前 3/4 俯视；沙漏高向为主，"
                "沙堆与流沙均可见）\n")
        f.write("- 线框图：同角度，美观渲染 + 真实投影边线叠加（可见边判定）\n")
        f.write("- 备注：玻璃在白底影棚光下几乎看不见（以线框图为准）、"
                "流沙细线在小图上较淡，是仓库既有影棚风格"
                "（同 066/068/103/106）\n")
    print("NOTE_WRITTEN:", note)


if __name__ == "__main__":
    main()
