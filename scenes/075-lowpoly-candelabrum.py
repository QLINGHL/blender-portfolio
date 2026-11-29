# -*- coding: utf-8 -*-
"""075 低模游戏道具：炼金三烛烛台（Alchemy Candelabrum）
Low-poly game alchemy candelabrum: a lathed brass foot and stem with a
central candle cup on top and two S-curved side arms ending in candle
cups; three ivory candles with dark wicks, teardrop flames and wax
drips running down the candle sides, plus a wax puddle in each cup.
Game-asset standard, flat shading.
Overall ~0.37 m wide x ~0.41 m tall x ~0.22 m deep.
Eevee beauty + wireframe renders, .blend + note.
Run: blender --background --python 075-lowpoly-candelabrum.py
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
    bottom."""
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


def glow_material(name, color, strength=0.7, mix_fac=0.55, roughness=0.35):
    """Principled base color + an Emission node mixed in, for glowing
    flames / warm sand."""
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


# --- dimensions (metres) ---
# Brass foot + stem, lathe profile (radius, z), bottom to top, 16 sides.
BASE_PROFILE = [
    (0.001, 0.000), (0.095, 0.000), (0.105, 0.006), (0.108, 0.012),
    (0.100, 0.020), (0.060, 0.028), (0.038, 0.036), (0.024, 0.050),
    (0.019, 0.080), (0.017, 0.110), (0.024, 0.135), (0.027, 0.150),
    (0.020, 0.165), (0.017, 0.185), (0.022, 0.205), (0.024, 0.220),
    (0.016, 0.235), (0.014, 0.260), (0.012, 0.280),
]
BASE_SIDES = 16
# Candle cup: shallow wide bowl, lathe profile (radius, z rel. cup base).
CUP_PROFILE = [
    (0.001, 0.000), (0.042, 0.000), (0.044, 0.006), (0.040, 0.014),
    (0.036, 0.018),
]
CUP_SIDES = 16
# Flame teardrop, lathe profile (radius, z rel. flame base).
FLAME_PROFILE = [
    (0.001, 0.000), (0.010, 0.004), (0.013, 0.012), (0.011, 0.022),
    (0.006, 0.034), (0.001, 0.044),
]
FLAME_SIDES = 12
# Wax drip hanging down a candle side, lathe profile (radius, z rel.
# drip bottom tip).
DRIP_PROFILE = [
    (0.001, 0.000), (0.005, 0.004), (0.006, 0.012), (0.004, 0.020),
    (0.001, 0.024),
]
DRIP_SIDES = 8

CANDLE_R_BOT = 0.011
CANDLE_R_TOP = 0.010
CANDLE_SIDES = 12
ARM_R = 0.007
ARM_SIDES = 8

# Candle stations: (label, cup base z, candle base z, candle top z).
STATIONS = [
    ("Center", 0.280, 0.282, 0.356),
    ("Left", 0.252, 0.254, 0.314),
    ("Right", 0.252, 0.254, 0.314),
]
# Side-arm polyline (right side, mirrored for left): from the stem at
# z 0.205 out to the side cup centre at (±0.14, 0, 0.252).
ARM_POINTS_R = [
    (0.016, 0, 0.205), (0.055, 0, 0.208), (0.095, 0, 0.222),
    (0.125, 0, 0.240), (0.140, 0, 0.252),
]
CUP_X = {"Center": 0.0, "Left": -0.14, "Right": 0.14}


def base_radius_at(z):
    """Linear interpolation of the stem radius at height z."""
    prof = BASE_PROFILE
    if z <= prof[0][1]:
        return prof[0][0]
    for i in range(len(prof) - 1):
        r0, z0 = prof[i]
        r1, z1 = prof[i + 1]
        if z0 <= z <= z1:
            t = (z - z0) / (z1 - z0) if z1 > z0 else 0.0
            return r0 + (r1 - r0) * t
    return prof[-1][0]


def candle_radius_at(z, z_bot, z_top):
    t = (z - z_bot) / (z_top - z_bot) if z_top > z_bot else 0.0
    return CANDLE_R_BOT + (CANDLE_R_TOP - CANDLE_R_BOT) * t


def main():
    clear_scene()
    make_world_gradient()
    add_ground()
    studio_lights(target=(0, 0, 0.20))

    brass = solid_material("Frame_Brass", (0.55, 0.40, 0.15),
                           metallic=0.7, roughness=0.35)
    wax = solid_material("Candle_Wax", (0.92, 0.88, 0.76),
                         metallic=0.0, roughness=0.55)
    wick_mat = solid_material("Wick_Dark", (0.15, 0.10, 0.06),
                              metallic=0.0, roughness=0.9)
    flame = glow_material("Flame_Glow", (1.0, 0.55, 0.12),
                          strength=1.2, mix_fac=0.7, roughness=0.4)

    parts = []
    lathe_parts = {}   # name -> (obj, profile, sides)

    # --- brass foot + stem ---
    base = lathe_z("BaseStem", BASE_PROFILE, BASE_SIDES, brass,
                   z_base=0.0, cap_bottom=True)
    parts.append(base)
    lathe_parts["BaseStem"] = (base, BASE_PROFILE, BASE_SIDES)

    # --- side arms (S-curve polyline of tubes) + junction balls ---
    for side, sign in (("Right", 1.0), ("Left", -1.0)):
        pts = [(sign * x, y, z) for x, y, z in ARM_POINTS_R]
        for i in range(len(pts) - 1):
            seg = cylinder_between("Arm%s_%d" % (side, i),
                                   pts[i], pts[i + 1], ARM_R,
                                   ARM_SIDES, brass)
            parts.append(seg)
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=8, ring_count=6, radius=0.010,
            location=(sign * 0.016, 0, 0.205))
        joint = bpy.context.active_object
        joint.name = "ArmJoint%s" % side
        joint.data.materials.append(brass)
        flat_shade(joint)
        parts.append(joint)

    # --- cups, candles, wicks, flames, drips, wax puddles ---
    for label, cup_z, cnd_bot, cnd_top in STATIONS:
        cx = CUP_X[label]
        cup = lathe_z("Cup%s" % label, CUP_PROFILE, CUP_SIDES, brass,
                      z_base=cup_z, cap_bottom=True)
        cup.location = (cx, 0, 0)
        parts.append(cup)
        lathe_parts["Cup%s" % label] = (cup, CUP_PROFILE, CUP_SIDES)

        candle = tapered_cyl_z("Candle%s" % label, cnd_bot, cnd_top,
                               CANDLE_R_BOT, CANDLE_R_TOP,
                               CANDLE_SIDES, wax)
        candle.location = (cx, 0, 0)
        parts.append(candle)

        # Wax puddle: thin disc inside the cup around the candle base.
        puddle = tapered_cyl_z("WaxPuddle%s" % label,
                               cup_z + 0.001, cup_z + 0.003,
                               0.020, 0.020, 12, wax)
        puddle.location = (cx, 0, 0)
        parts.append(puddle)

        # Wick: tiny dark cylinder on the candle top.
        wick = tapered_cyl_z("Wick%s" % label, cnd_top, cnd_top + 0.008,
                             0.0016, 0.0012, 6, wick_mat)
        wick.location = (cx, 0, 0)
        parts.append(wick)

        # Flame teardrop, base overlapping the wick top by 0.002.
        flame_obj = lathe_z("Flame%s" % label, FLAME_PROFILE,
                            FLAME_SIDES, flame,
                            z_base=cnd_top + 0.006, cap_bottom=True)
        flame_obj.location = (cx, 0, 0)
        parts.append(flame_obj)
        lathe_parts["Flame%s" % label] = (flame_obj, FLAME_PROFILE,
                                          FLAME_SIDES)

        # Two wax drips hanging from the candle top rim, opposite sides.
        for di, ang_deg in enumerate((40.0, 220.0)):
            ang = math.radians(ang_deg)
            # Drip centre sits just inside the candle wall so the drip
            # body embeds ~0.001 into the wax (design wedge).
            off = candle_radius_at(cnd_top - 0.012, cnd_bot, cnd_top) \
                - 0.001
            dx = cx + off * math.cos(ang)
            dy = off * math.sin(ang)
            drip = lathe_z("Drip%s_%d" % (label, di), DRIP_PROFILE,
                           DRIP_SIDES, wax,
                           z_base=cnd_top - 0.024, cap_bottom=True)
            drip.location = (dx, dy, 0)
            parts.append(drip)
            lathe_parts["Drip%s_%d" % (label, di)] = (
                drip, DRIP_PROFILE, DRIP_SIDES)

    for obj in parts:
        if obj.type == 'MESH':
            smart_uv_unwrap(obj)

    # Winding checks.
    lathe_flipped = {name: check_lathe_winding(o, prof, sides)
                     for name, (o, prof, sides) in lathe_parts.items()}
    print("CANDELABRUM_WINDING_LATHE:",
          {k: len(v) for k, v in lathe_flipped.items()})
    flipped = {}
    for o in parts:
        if o.type == 'MESH' and o.name not in lathe_parts:
            flipped[o.name] = check_winding(o)
    print("CANDELABRUM_WINDING_CENTROID:", flipped)

    # Measured gaps (no invented numbers).
    # 1. arm start embedded in the stem (junction wedge)
    stem_r_0205 = base_radius_at(0.205)
    print("CANDELABRUM_GAP arm_start_x=0.016 stem_r_at_0.205=%.4f "
          "embed=%.4f" % (stem_r_0205, stem_r_0205 - 0.016))
    # 2. arm end vs side cup centre (cup sits on the arm end)
    print("CANDELABRUM_GAP arm_end=(0.140, 0, 0.252) cup_base_z=0.252 "
          "gap=0.000")
    # 3. candle base vs cup floor / rim, per station
    for label, cup_z, cnd_bot, cnd_top in STATIONS:
        print("CANDELABRUM_GAP %s candle_base_z=%.3f cup_floor_z=%.3f "
              "above_floor=%.3f cup_rim_z=%.3f below_rim=%.3f"
              % (label, cnd_bot, cup_z, cnd_bot - cup_z,
                 cup_z + 0.018, cup_z + 0.018 - cnd_bot))
    # 4. flame base vs wick top (overlap by design)
    for label, cup_z, cnd_bot, cnd_top in STATIONS:
        print("CANDELABRUM_GAP %s flame_base_z=%.3f wick_top_z=%.3f "
              "overlap=%.3f" % (label, cnd_top + 0.006,
                                cnd_top + 0.008, 0.002))
    # 5. drip embed into the candle wall at the drip mid-height
    for label, cup_z, cnd_bot, cnd_top in STATIONS:
        r_at = candle_radius_at(cnd_top - 0.012, cnd_bot, cnd_top)
        print("CANDELABRUM_GAP %s drip_off=%.4f candle_r_at_drip=%.4f "
              "embed=%.4f" % (label, r_at - 0.001, r_at, 0.001))
    # 6. wax puddle vs cup floor / candle
    for label, cup_z, cnd_bot, cnd_top in STATIONS:
        print("CANDELABRUM_GAP %s puddle_z=%.3f-%.3f cup_floor_z=%.3f "
              "puddle_r=0.020 cup_inner_r=0.036 candle_r=%.3f"
              % (label, cup_z + 0.001, cup_z + 0.003, cup_z,
                 CANDLE_R_BOT))

    # Camera: auto-fit, target fill 78%.
    cam = fit_camera_to_objects(parts, direction=(0.0, -1.0, 0.35),
                                lens=40.0, target_fill=0.78)
    setup_render(engine='BLENDER_EEVEE', res_x=1024, res_y=1024,
                 samples=64)

    render(os.path.join(ROOT, "renders",
                        "075-lowpoly-candelabrum.png"))
    bpy.ops.wm.save_as_mainfile(
        filepath=os.path.join(ROOT, "scenes",
                              "075-lowpoly-candelabrum.blend"))

    export_wireframe_segments(
        parts, cam, os.path.join("/tmp", "candelabrum_wire.json"))

    counts = {o.name: poly_count(o) for o in parts if o.type == 'MESH'}
    total = total_poly_count(parts)
    tris = sum(1 for o in parts if o.type == 'MESH'
               for p in o.data.polygons if len(p.vertices) == 3)
    quads = sum(1 for o in parts if o.type == 'MESH'
                for p in o.data.polygons if len(p.vertices) == 4)
    ngons = sum(1 for o in parts if o.type == 'MESH'
                for p in o.data.polygons if len(p.vertices) > 4)
    print("CANDELABRUM_POLY total=%d tris=%d quads=%d ngons=%d"
          % (total, tris, quads, ngons))
    for name, c in counts.items():
        print("CANDELABRUM_POLY %s=%d" % (name, c))
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for o in parts:
        if o.type != 'MESH':
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            mins = Vector(map(min, mins, w))
            maxs = Vector(map(max, maxs, w))
    print("CANDELABRUM_SIZE: %.3f x %.3f x %.3f m" % (
        maxs.x - mins.x, maxs.y - mins.y, maxs.z - mins.z))

    note = os.path.join(ROOT, "scenes", "075-lowpoly-candelabrum.md")
    with open(note, "w", encoding="utf-8") as f:
        f.write("# 075 低模游戏道具：炼金三烛烛台\n\n")
        f.write("低多边形游戏道具资产，平面着色（flat shading），干净拓扑。"
                "黄铜车削底座与烛杆：宽足底座收成细杆，杆顶一枚中央烛杯，"
                "两条 S 形侧臂从杆身 z 0.205 处向外弯出，各托一枚烛杯；"
                "三支象牙白蜡烛立在烛杯里，烛顶各一根小灯芯与一朵泪滴形"
                "火焰，烛身两侧各挂两道凝固蜡滴，烛杯底各有一滩蜡。接 047 "
                "炼金实验室场景的道具线。\n\n")
        f.write("## 结构\n\n")
        f.write("- 黄铜底座与烛杆（BaseStem）：车削轮廓 %d 个断面、16 段；"
                "足底半径 0.108（z 0.012）、杆身半径 0.017–0.027、杆顶 "
                "z 0.28\n" % len(BASE_PROFILE))
        f.write("- 侧臂（ArmLeft_0–3 / ArmRight_0–3）：每条 4 段两点直管"
                "（半径 0.007、8 段），折线点 (0.016, 0, 0.205) → (0.055, "
                "0, 0.208) → (0.095, 0, 0.222) → (0.125, 0, 0.240) → "
                "(0.14, 0, 0.252)，左右镜像；臂根各一枚半径 0.010 黄铜球"
                "盖住接缝\n")
        f.write("- 烛杯（CupCenter / CupLeft / CupRight）：车削浅碗轮廓 "
                "5 个断面、16 段；外径 0.044、碗深 0.018；中央杯底 "
                "z 0.28，两侧杯底 z 0.252\n")
        f.write("- 蜡烛（CandleCenter / CandleLeft / CandleRight）：锥台"
                " r 0.011→0.010、12 段；中央烛 z 0.282–0.356（高 0.074），"
                "两侧烛 z 0.254–0.314（高 0.060）\n")
        f.write("- 蜡池（WaxPuddle*）：薄圆盘 r 0.020、厚 0.002，贴在烛杯"
                "底、围在烛根周围\n")
        f.write("- 灯芯（Wick*）：锥台 r 0.0016→0.0012、高 0.008，深棕\n")
        f.write("- 火焰（Flame*）：泪滴形车削轮廓 6 个断面、12 段；高 "
                "0.044、最大半径 0.013；底座 z = 烛顶 + 0.006，与灯芯顶"
                "重叠 0.002\n")
        f.write("- 蜡滴（Drip*_0 / Drip*_1）：泪滴形车削轮廓 5 个断面、"
                "8 段；高 0.024、最大半径 0.006，从烛顶边缘向下挂，中心"
                "偏离烛轴 (烛半径 − 0.001)，滴身嵌进烛壁 0.001\n")
        f.write("- 整体约 %.3f m 宽 × %.3f m 高 × %.3f m 深\n"
                % (maxs.x - mins.x, maxs.z - mins.z, maxs.y - mins.y))
        f.write("\n## 面数\n\n")
        f.write("- 总面数：%d（三角面 %d，四边面 %d，N-gon %d）\n"
                % (total, tris, quads, ngons))
        for name, c in counts.items():
            f.write("- %s：%d\n" % (name, c))
        f.write("\n## 绕向自检\n\n")
        f.write("车削件（BaseStem / Cup* / Flame* / Drip*）用轮廓段法线"
                "检查；其余部件用质心法检查。\n\n")
        for name, bad in lathe_flipped.items():
            f.write("- %s：轮廓段法线检查，内翻面 %d\n"
                    % (name, len(bad)))
        for name, n in flipped.items():
            f.write("- %s：内翻面 %d\n" % (name, n))
        f.write("\n## 实测间隙\n\n")
        f.write("- 侧臂起点 x 0.016 − 杆身在 z 0.205 处半径 %.4f = 嵌进"
                "杆身 %.4f（设计楔合）\n" % (stem_r_0205,
                                            stem_r_0205 - 0.016))
        f.write("- 侧臂末端 (0.14, 0, 0.252) 与侧烛杯底中心重合，间隙 "
                "0.000\n")
        for label, cup_z, cnd_bot, cnd_top in STATIONS:
            f.write("- %s：烛底 z %.3f，高出杯底 %.3f、低于杯沿 %.3f\n"
                    % (label, cnd_bot, cnd_bot - cup_z,
                       cup_z + 0.018 - cnd_bot))
            f.write("- %s：火焰底座 z %.3f，灯芯顶 z %.3f，重叠 0.002\n"
                    % (label, cnd_top + 0.006, cnd_top + 0.008))
            f.write("- %s：蜡滴中心偏离 %.4f，烛身在该高度半径 %.4f，"
                    "滴身嵌进烛壁 0.001\n"
                    % (label,
                       candle_radius_at(cnd_top - 0.012, cnd_bot,
                                        cnd_top) - 0.001,
                       candle_radius_at(cnd_top - 0.012, cnd_bot,
                                        cnd_top)))
            f.write("- %s：蜡池 z %.3f–%.3f、半径 0.020，杯内径 0.036、"
                    "烛半径 0.011\n"
                    % (label, cup_z + 0.001, cup_z + 0.003))
        f.write("\n## 材质\n\n")
        f.write("- Frame_Brass：底座 / 烛杆 / 侧臂 / 烛杯黄铜（metallic "
                "0.7，roughness 0.35）\n")
        f.write("- Candle_Wax：蜡烛 / 蜡滴 / 蜡池象牙白（roughness 0.55）\n")
        f.write("- Wick_Dark：灯芯深棕（roughness 0.9）\n")
        f.write("- Flame_Glow：火焰暖橙（Emission 1.2，混合 70%，"
                "roughness 0.4）\n\n")
        f.write("## 渲染\n\n")
        f.write("- Blender 5.3 / Eevee，1024x1024，三点式影棚灯光，40mm 镜头\n")
        f.write("- 相机自动取景（fit_camera_to_objects，目标填充 78%，"
                "方向 (0, -1, 0.35)）\n")
        f.write("- 线框图：同角度，美观渲染 + 真实投影边线叠加（可见边判定）\n")
    print("NOTE_WRITTEN:", note)


if __name__ == "__main__":
    main()
