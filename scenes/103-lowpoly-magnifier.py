# -*- coding: utf-8 -*-
"""103 低模游戏道具：炼金放大镜（Alchemist's Magnifying Glass）
Low-poly game alchemy magnifying glass: a brass rim ring around a
biconvex glass lens, a tapered wooden handle with a brass ferrule,
a pivot pin through the ring foot, and a brass end knob.
Game-asset standard, flat shading.
Overall ~0.20 m wide x ~0.39 m tall x ~0.03 m thick (lens faces +/-Z,
handle down -Y). Eevee beauty + wireframe renders, .blend + note.
Run: blender --background --python 103-lowpoly-magnifier.py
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
LENS_R = 0.090            # lens radius
LENS_FLAT = 0.16          # UV sphere z-scale -> half-thickness 0.0144
LENS_SEG, LENS_RING = 24, 12
RIM_MAJOR, RIM_MINOR = 0.092, 0.008
RIM_SEG, RIM_MINOR_SEG = 32, 10
HANDLE_TOP = (0.0, -0.098, 0.0)
HANDLE_BOT = (0.0, -0.270, 0.0)
HANDLE_R0, HANDLE_R1 = 0.011, 0.016
HANDLE_SIDES = 12
FERRULE_TOP = (0.0, -0.098, 0.0)
FERRULE_BOT = (0.0, -0.130, 0.0)
FERRULE_R = 0.016
PIN_CENTER = (0.0, -0.092, 0.0)
PIN_R, PIN_HALF = 0.010, 0.015
KNOB_CENTER = (0.0, -0.276, 0.0)
KNOB_R = 0.018


def main():
    clear_scene()
    make_world_gradient()
    add_ground()
    studio_lights(target=(0, 0, -0.05))

    brass = solid_material("Magnifier_Brass", (0.85, 0.62, 0.15),
                           metallic=0.8, roughness=0.35)
    brass_dark = solid_material("Magnifier_BrassDark",
                                (0.55, 0.38, 0.10),
                                metallic=0.8, roughness=0.45)
    wood = solid_material("Magnifier_Wood", (0.45, 0.28, 0.14),
                          metallic=0.0, roughness=0.75)
    glass = make_glass("Magnifier_Glass", (0.75, 0.88, 0.95),
                       alpha=0.35)

    parts = []
    torus_parts = {}

    # --- biconvex lens: UV sphere, flattened along Z ---
    bpy.ops.mesh.primitive_uv_sphere_add(segments=LENS_SEG,
                                         ring_count=LENS_RING,
                                         radius=LENS_R,
                                         location=(0, 0, 0))
    lens = bpy.context.active_object
    lens.name = "Lens"
    lens.scale = (1.0, 1.0, LENS_FLAT)
    bpy.ops.object.transform_apply(location=False, rotation=False,
                                   scale=True)
    lens.data.materials.append(glass)
    flat_shade(lens)
    parts.append(lens)

    # --- brass rim ring (torus in the XY plane) ---
    rim = torus_z("Rim", RIM_MAJOR, RIM_MINOR, RIM_SEG, RIM_MINOR_SEG,
                  brass)
    parts.append(rim)
    torus_parts["Rim"] = (rim, RIM_SEG, RIM_MINOR_SEG)

    # --- wooden handle: tapered cylinder down -Y ---
    handle = cyl_between("Handle", HANDLE_TOP, HANDLE_BOT,
                         HANDLE_R0, HANDLE_R1, HANDLE_SIDES, wood)
    parts.append(handle)

    # --- brass ferrule where the handle meets the ring ---
    ferrule = cyl_between("Ferrule", FERRULE_TOP, FERRULE_BOT,
                          FERRULE_R, FERRULE_R, HANDLE_SIDES, brass_dark)
    parts.append(ferrule)

    # --- pivot pin through the ring foot (along Z) ---
    pin = tapered_cyl_z("PivotPin", -PIN_HALF, PIN_HALF, PIN_R, PIN_R,
                        HANDLE_SIDES, brass)
    pin.location = PIN_CENTER
    parts.append(pin)

    # --- brass end knob on the handle ---
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1,
                                          radius=KNOB_R,
                                          location=KNOB_CENTER)
    knob = bpy.context.active_object
    knob.name = "EndKnob"
    knob.data.materials.append(brass)
    flat_shade(knob)
    parts.append(knob)

    # UV unwrap.
    for obj in parts:
        if obj.type == 'MESH':
            smart_uv_unwrap(obj)

    # Winding checks.
    torus_flipped = {}
    for name, (o, ms, ns) in torus_parts.items():
        torus_flipped[name] = check_torus_winding(o, ms, ns)
    print("MAGNIFIER_WINDING_TORUS:",
          {k: len(v) for k, v in torus_flipped.items()})
    centroid_flipped = {}
    skip = set(torus_parts)
    for o in parts:
        if o.type == 'MESH' and o.name not in skip:
            centroid_flipped[o.name] = check_winding(o)
    print("MAGNIFIER_WINDING_CENTROID:", centroid_flipped)

    # Measured gaps (no invented numbers).
    print("MAGNIFIER_GAP rim inner r %.3f vs lens r %.3f "
          "(lens edge embedded in rim tube %.3f; rim outer r %.3f)"
          % (RIM_MAJOR - RIM_MINOR, LENS_R,
             LENS_R - (RIM_MAJOR - RIM_MINOR),
             RIM_MAJOR + RIM_MINOR))
    print("MAGNIFIER_GAP handle top y %.3f inside rim tube "
          "y %.3f..%.3f (tube centre y %.3f, embedded)"
          % (HANDLE_TOP[1], -RIM_MAJOR - RIM_MINOR,
             -RIM_MAJOR + RIM_MINOR, -RIM_MAJOR))
    print("MAGNIFIER_GAP ferrule r %.3f vs handle r %.3f..%.3f "
          "over its span (protrudes %.3f..%.3f)"
          % (FERRULE_R, HANDLE_R0, HANDLE_R0 + 0.001,
             FERRULE_R - (HANDLE_R0 + 0.001),
             FERRULE_R - HANDLE_R0))
    print("MAGNIFIER_GAP pin r %.3f half-length %.3f vs rim tube "
          "z extent %.3f (pin ends stick out %.3f each side)"
          % (PIN_R, PIN_HALF, RIM_MINOR, PIN_HALF - RIM_MINOR))
    print("MAGNIFIER_GAP knob centre y %.3f r %.3f spans y "
          "%.3f..%.3f; handle bottom y %.3f (overlap %.3f)"
          % (KNOB_CENTER[1], KNOB_R, KNOB_CENTER[1] - KNOB_R,
             KNOB_CENTER[1] + KNOB_R, HANDLE_BOT[1],
             KNOB_CENTER[1] + KNOB_R - HANDLE_BOT[1]))
    print("MAGNIFIER_GAP lens half-thickness %.4f "
          "(sphere r %.3f x z-scale %.2f)"
          % (LENS_R * LENS_FLAT, LENS_R, LENS_FLAT))

    # Camera: auto-fit, target fill 78%. Front-right 3/4 view.
    cam = fit_camera_to_objects(parts, direction=(0.5, -0.85, 0.30),
                                lens=40.0, target_fill=0.78)
    setup_render(engine='BLENDER_EEVEE', res_x=1024, res_y=1024,
                 samples=64)

    render(os.path.join(ROOT, "renders",
                        "103-lowpoly-magnifier.png"))
    bpy.ops.wm.save_as_mainfile(
        filepath=os.path.join(ROOT, "scenes",
                              "103-lowpoly-magnifier.blend"))

    export_wireframe_segments(
        parts, cam, os.path.join("/tmp", "magnifier_wire.json"))

    counts = {o.name: poly_count(o) for o in parts if o.type == 'MESH'}
    total = total_poly_count(parts)
    tris = sum(1 for o in parts if o.type == 'MESH'
               for p in o.data.polygons if len(p.vertices) == 3)
    quads = sum(1 for o in parts if o.type == 'MESH'
                for p in o.data.polygons if len(p.vertices) == 4)
    ngons = sum(1 for o in parts if o.type == 'MESH'
                for p in o.data.polygons if len(p.vertices) > 4)
    print("MAGNIFIER_POLY total=%d tris=%d quads=%d ngons=%d"
          % (total, tris, quads, ngons))
    for name, c in counts.items():
        print("MAGNIFIER_POLY %s=%d" % (name, c))
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for o in parts:
        if o.type != 'MESH':
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            mins = Vector(map(min, mins, w))
            maxs = Vector(map(max, maxs, w))
    print("MAGNIFIER_SIZE: %.3f x %.3f x %.3f m" % (
        maxs.x - mins.x, maxs.y - mins.y, maxs.z - mins.z))

    note = os.path.join(ROOT, "scenes", "103-lowpoly-magnifier.md")
    with open(note, "w", encoding="utf-8") as f:
        f.write("# 103 低模游戏道具：炼金放大镜\n\n")
        f.write("低多边形游戏道具资产，平面着色（flat shading），干净拓扑。"
                "黄铜镜环箍住一块双凸玻璃镜片，下接锥形木柄，柄顶有黄铜"
                "箍环，镜环底部一枚横向枢轴销，柄尾一颗黄铜端钮。接 047 "
                "炼金实验室场景的道具线；手持检验工具类首次——此前全是"
                "器皿/角色/场景件，带镜片的检验工具是新几何类型。\n\n")
        f.write("## 结构\n\n")
        f.write("- 镜片（Lens）：UV 球 %d 段 × %d 环，r %.3f，z 向压扁 "
                "×%.2f，双凸半厚 %.4f，半透明玻璃（Alpha 0.35，"
                "dithered）\n"
                % (LENS_SEG, LENS_RING, LENS_R, LENS_FLAT,
                   LENS_R * LENS_FLAT))
        f.write("- 镜环（Rim）：圆环管，大环 r %.3f、小环 r %.3f，"
                "%d×%d 段，镜片边缘埋进环管 %.3f\n"
                % (RIM_MAJOR, RIM_MINOR, RIM_SEG, RIM_MINOR_SEG,
                   LENS_R - (RIM_MAJOR - RIM_MINOR)))
        f.write("- 木柄（Handle）：锥形圆柱 %d 边，从 (%.3f, %.3f, %.3f) "
                "r %.3f 到 (%.3f, %.3f, %.3f) r %.3f\n"
                % (HANDLE_SIDES, HANDLE_TOP[0], HANDLE_TOP[1],
                   HANDLE_TOP[2], HANDLE_R0, HANDLE_BOT[0],
                   HANDLE_BOT[1], HANDLE_BOT[2], HANDLE_R1))
        f.write("- 箍环（Ferrule）：黄铜短圆柱 r %.3f，"
                "y %.3f–%.3f，套在柄顶，探出柄壁约 %.3f\n"
                % (FERRULE_R, FERRULE_TOP[1], FERRULE_BOT[1],
                   FERRULE_R - HANDLE_R0))
        f.write("- 枢轴销（PivotPin）：黄铜圆柱 r %.3f、半长 %.3f，"
                "沿 Z 穿过镜环底部 (%.3f, %.3f, %.3f)，"
                "两端各探出环管 %.3f\n"
                % (PIN_R, PIN_HALF, PIN_CENTER[0], PIN_CENTER[1],
                   PIN_CENTER[2], PIN_HALF - RIM_MINOR))
        f.write("- 端钮（EndKnob）：二十面体黄铜球 r %.3f，"
                "中心 (%.3f, %.3f, %.3f)，与柄尾重叠 %.3f\n"
                % (KNOB_R, KNOB_CENTER[0], KNOB_CENTER[1],
                   KNOB_CENTER[2],
                   KNOB_CENTER[1] + KNOB_R - HANDLE_BOT[1]))
        f.write("- 整体约 %.3f m 宽 × %.3f m 高 × %.3f m 厚\n"
                % (maxs.x - mins.x, maxs.y - mins.y, maxs.z - mins.z))
        f.write("\n## 面数\n\n")
        f.write("- 总面数：%d（三角面 %d，四边面 %d，N-gon %d）\n"
                % (total, tris, quads, ngons))
        for name, c in counts.items():
            f.write("- %s：%d\n" % (name, c))
        f.write("\n## 绕向自检\n\n")
        f.write("圆环管（镜环）用圆环解析法线检查；其余凸部件"
                "（镜片、木柄、箍环、枢轴销、端钮）用质心法检查。\n\n")
        for name, bad in torus_flipped.items():
            f.write("- %s：圆环解析法线检查，内翻面 %d\n"
                    % (name, len(bad)))
        for name, n in centroid_flipped.items():
            f.write("- %s：内翻面 %d\n" % (name, n))
        f.write("\n## 实测间隙\n\n")
        f.write("- 镜环内径 r %.3f，小于镜片 r %.3f，镜片边缘埋进环管 "
                "%.3f\n" % (RIM_MAJOR - RIM_MINOR, LENS_R,
                            LENS_R - (RIM_MAJOR - RIM_MINOR)))
        f.write("- 木柄顶 y %.3f 落在镜环管 y %.3f–%.3f 内，"
                "柄顶埋进环管\n"
                % (HANDLE_TOP[1], -RIM_MAJOR - RIM_MINOR,
                   -RIM_MAJOR + RIM_MINOR))
        f.write("- 箍环 r %.3f 套在柄顶，探出柄壁约 %.3f\n"
                % (FERRULE_R, FERRULE_R - HANDLE_R0))
        f.write("- 枢轴销两端各探出环管 %.3f\n"
                % (PIN_HALF - RIM_MINOR))
        f.write("- 端钮与柄尾重叠 %.3f\n"
                % (KNOB_CENTER[1] + KNOB_R - HANDLE_BOT[1]))
        f.write("\n## 材质\n\n")
        f.write("- Magnifier_Brass：镜环 / 枢轴销 / 端钮黄铜"
                "（metallic 0.8，roughness 0.35）\n")
        f.write("- Magnifier_BrassDark：箍环深黄铜"
                "（metallic 0.8，roughness 0.45）\n")
        f.write("- Magnifier_Wood：木柄深棕（roughness 0.75）\n")
        f.write("- Magnifier_Glass：镜片淡蓝半透明（Alpha 0.35，"
                "dithered，roughness 0.12）\n\n")
        f.write("## 渲染\n\n")
        f.write("- Blender 5.3 / Eevee，1024x1024，三点式影棚灯光，40mm 镜头\n")
        f.write("- 相机自动取景（fit_camera_to_objects，目标填充 78%，"
                "方向 (0.5, -0.85, 0.30) 右前 3/4 视角；镜片、镜环、"
                "木柄与端钮均可见）\n")
        f.write("- 线框图：同角度，美观渲染 + 真实投影边线叠加（可见边判定）\n")
        f.write("- 备注：玻璃与黄铜在影棚光下偏淡，是仓库既有影棚风格"
                "（同 053/058/059/068）\n")
    print("NOTE_WRITTEN:", note)


if __name__ == "__main__":
    main()
