# -*- coding: utf-8 -*-
"""108 3D 训练数据：铁架台场景（106 炼金铁架台 + 103 炼金放大镜
+ 049 炼金术士 + 工作台）多视角标注
Load the 106 retort stand, 103 magnifier and 049 alchemist from
their blends into a clean studio scene, render 4 views, and compute
per-object bounding boxes and keypoints from real camera projection
(no invented numbers).
Layout: the retort stand stands on the worktable top at
(0.30, -0.10, 0.725) (its own build: 0.301 x 0.180 x 0.594 m,
base bottom z 0, centred on its origin): spans x 0.150..0.451,
y -0.190..-0.010, z 0.725..1.319, inside the table top
(x 0.10..1.00, y -0.40..0.20). The magnifier lies flat face-up on
the table top at (0.75, -0.10, 0.740) (same spot/pose as 105,
shifted +0.20 in x): spans x 0.650..0.850, y -0.394..0.000,
z 0.722..0.758, x gap 0.199 to the stand. The alchemist stands
behind the table at (0, 0.55) facing the front camera (-y) so the
flask he holds stays visible (049 lesson); his x span
-0.400..0.400 clears the magnifier (x gap 0.250) and the stand is
clear in y (stand y max -0.010 vs alchemist y min ~0.15).
The worktable is the same small wooden table as 057/065/070/074/
080/083/086/089/099/102/105 (right, table top z 0.725).
No walls, so all four views are usable.
Name check: 106 defines 15 mesh objects (per 107 QA), 103 defines
6 (per 104 QA), 049 defines 39; one collision: both 106 and 049
define an object named "Flask". The 106 blend is appended first,
so 049's flask arrives as "Flask.001" (same treatment as 102's
Leg_0.001) -- asserted below. No other collisions with each other
or with the worktable names (Table_Top, TableLeg_0..3).
(107 QA passed, no defects; 104 QA passed, no defects.)
Run: blender --background --python 108-render-views.py
(with the lavapipe env: VK_ICD_FILENAMES=~/workspace/blender/
vulkan-libs/lvp_icd.json, LD_LIBRARY_PATH=.../vulkan-libs/usr/lib/
x86_64-linux-gnu)
"""
import os
import sys
import json
import math
import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from common import (clear_scene, make_world_gradient, add_ground,
                    studio_lights, make_camera, solid_material,
                    flat_shade, poly_count, total_poly_count)

STAND_BLEND = os.path.join(ROOT, "scenes",
                           "106-lowpoly-retort-stand.blend")
MAGNIFIER_BLEND = os.path.join(ROOT, "scenes",
                               "103-lowpoly-magnifier.blend")
ALC_BLEND = os.path.join(ROOT, "scenes", "049-lowpoly-alchemist.blend")
ANN = os.path.join(ROOT, "scenes", "108-training-data-annotations.json")
BLEND_OUT = os.path.join(ROOT, "scenes",
                         "108-retort-stand-training-data.blend")

VIEW_DIR = os.path.join(HERE, "tmp_views")
os.makedirs(VIEW_DIR, exist_ok=True)

# Placement (metres). Retort stand on the table top at
# (0.30, -0.10, 0.725): base bottom z 0 sits on the table top
# (z 0.725), top of the finial ball z 1.319. Magnifier flat on
# the table top at (0.75, -0.10, 0.740): end knob bottom -0.018
# sinks 0.003 into the table top, planted contact (105). Table
# top 0.90 x 0.60 at z 0.70 (top face 0.725).
TABLE_CENTER = Vector((0.55, -0.10, 0.0))
TABLE_TOP_Z = 0.725
STAND_OFFSET = Vector((0.30, -0.10, 0.725))
MAGNIFIER_OFFSET = Vector((0.75, -0.10, 0.740))
ALC_OFFSET = Vector((0.0, 0.55, 0.0))

TARGET = (0.0, -0.35, 0.9)
VIEWS = [
    ("front", (0.0, -6.0, 2.0), TARGET),
    ("diag", (4.5, -4.5, 3.2), TARGET),
    ("side", (6.3, -0.35, 2.0), TARGET),
    ("high", (-5.0, -2.5, 6.0), TARGET),
]

# Exact mesh names, verified by listing the source blends before
# this script was written (106: 15 mesh objects per 107 QA;
# 103: 6 per 104 QA). 049's "Flask" is renamed "Flask.001" on
# append because the 106 blend (appended first) already owns
# "Flask".
STAND_NAMES = {
    "Base", "Rod", "FinialBall", "Bosshead", "Thumbscrew",
    "ScrewKnob", "ClampArm", "Ring", "Flask", "Liquid", "Cork",
    "Burner", "BurnerNeck", "Wick", "Flame",
}
MAGNIFIER_NAMES = {
    "Lens", "Rim", "Handle", "Ferrule", "PivotPin", "EndKnob",
}
# Same 39 names as 052/057/065/070/074/080/083/086/089/099/102/
# 105 (049 alchemist, after the 054 apron fix), except "Flask"
# which arrives as "Flask.001".
ALCHEMIST_NAMES = {
    "Head", "Eye", "Eye.001", "HairCap", "Beard",
    "GoggleRim", "GoggleLens", "GoggleRim.001", "GoggleLens.001",
    "GoggleStrap", "Neck", "Collar", "Shawl", "Robe",
    "Apron", "ApronPocket", "ApronStrap", "ApronStrap.001",
    "Belt", "Buckle",
    "PotionRedBody", "PotionRedCork",
    "PotionBlueBody", "PotionBlueCork",
    "PotionPurpleBody", "PotionPurpleCork",
    "Arm", "Cuff", "Hand", "Arm.001", "Cuff.001", "Hand.001",
    "Flask.001", "FlaskLiquid", "FlaskCork",
    "Leg", "Shoe", "Leg.001", "Shoe.001",
}

LABELS = {
    "alchemist": "lowpoly_alchemist",
    "retort_stand": "lowpoly_retort_stand",
    "magnifier": "lowpoly_magnifier",
    "worktable": "lowpoly_worktable",
}
GROUP_ORDER = ("alchemist", "retort_stand", "magnifier", "worktable")


def append_blend(path, exclude):
    """Append objects from a blend, link them, return the objects."""
    with bpy.data.libraries.load(path, link=False) as (data_from,
                                                       data_to):
        wanted = [n for n in data_from.objects if n not in exclude]
        data_to.objects = wanted
    objs = []
    for obj in data_to.objects:
        if obj is None:
            continue
        bpy.context.scene.collection.objects.link(obj)
        objs.append(obj)
    return objs


def mesh_world_verts(obj):
    mw = obj.matrix_world
    return [mw @ v.co for v in obj.data.vertices]


def project(scene, cam, co):
    x, y, depth = world_to_camera_view(scene, cam, Vector(co))
    return [round(x, 4), round(1.0 - y, 4)]


def bbox_of(scene, cam, verts):
    xs, ys = [], []
    for v in verts:
        px, py = project(scene, cam, v)
        xs.append(px)
        ys.append(py)
    return [round(min(xs), 4), round(min(ys), 4),
            round(max(xs), 4), round(max(ys), 4)]


def mean_point(verts):
    s = Vector((0.0, 0.0, 0.0))
    for v in verts:
        s += v
    return s / len(verts)


def world_bbox(verts):
    xs = [v.x for v in verts]
    ys = [v.y for v in verts]
    zs = [v.z for v in verts]
    return (round(min(xs), 3), round(max(xs), 3),
            round(min(ys), 3), round(max(ys), 3),
            round(min(zs), 3), round(max(zs), 3))


def build_worktable():
    """Small wooden worktable (same as 057/065/070/074/080/083/086/
    089/099/102/105): top + 4 legs, flat shaded. Top 0.90 x 0.60
    x 0.05 centred at z 0.70, so its top face is 0.725. Legs
    0.06 x 0.06 from z 0 to 0.70."""
    wood = solid_material("Table_Wood", (0.42, 0.30, 0.18),
                          metallic=0.0, roughness=0.8)
    wood_dark = solid_material("Table_WoodDark", (0.30, 0.21, 0.12),
                               metallic=0.0, roughness=0.85)
    objs = []

    def box(name, center, size, mat):
        bpy.ops.mesh.primitive_cube_add(location=center)
        obj = bpy.context.active_object
        obj.name = name
        obj.dimensions = Vector(size)
        bpy.ops.object.transform_apply(location=False, rotation=False,
                                       scale=True)
        obj.data.materials.append(mat)
        flat_shade(obj)
        objs.append(obj)
        return obj

    box("Table_Top", (TABLE_CENTER.x, TABLE_CENTER.y, 0.70),
        (0.90, 0.60, 0.05), wood)
    for i, (dx, dy) in enumerate(((-0.38, -0.23), (0.38, -0.23),
                                  (-0.38, 0.23), (0.38, 0.23))):
        box("TableLeg_%d" % i,
            (TABLE_CENTER.x + dx, TABLE_CENTER.y + dy, 0.35),
            (0.06, 0.06, 0.70), wood_dark)
    return objs


def main():
    clear_scene()
    make_world_gradient()
    add_ground()
    studio_lights(target=(0.0, -0.35, 0.9))

    exclude = {"Camera", "KeyLight", "FillLight", "RimLight", "Ground"}
    # Append order matters: the 106 blend goes first so its
    # "Flask" keeps the name and 049's flask becomes "Flask.001".
    stand_objs = append_blend(STAND_BLEND, exclude)
    magnifier_objs = append_blend(MAGNIFIER_BLEND, exclude)
    alc_objs = append_blend(ALC_BLEND, exclude)
    bpy.context.view_layer.update()
    for obj in stand_objs:
        obj.location += STAND_OFFSET
    for obj in magnifier_objs:
        obj.location += MAGNIFIER_OFFSET
    for obj in alc_objs:
        obj.location += ALC_OFFSET
    table_objs = build_worktable()

    groups = {g: [] for g in GROUP_ORDER}
    for obj in alc_objs:
        assert obj.name in ALCHEMIST_NAMES, "unexpected 049 obj: %s" % obj.name
        groups["alchemist"].append(obj)
    for obj in stand_objs:
        assert obj.name in STAND_NAMES, "unexpected 106 obj: %s" % obj.name
        groups["retort_stand"].append(obj)
    for obj in magnifier_objs:
        assert obj.name in MAGNIFIER_NAMES, "unexpected 103 obj: %s" % obj.name
        groups["magnifier"].append(obj)
    groups["worktable"] = table_objs
    for g, objs in groups.items():
        print("GROUP %s: %d objects" % (g, len(objs)))
        assert objs, "empty group: %s" % g
    assert len(groups["alchemist"]) == len(ALCHEMIST_NAMES)
    assert len(groups["retort_stand"]) == len(STAND_NAMES)
    assert len(groups["magnifier"]) == len(MAGNIFIER_NAMES)

    bpy.context.view_layer.update()

    by_name = {o.name: o for g in groups.values() for o in g}
    verts = {g: [v for o in objs if o.type == 'MESH'
                 for v in mesh_world_verts(o)]
             for g, objs in groups.items()}
    for g in GROUP_ORDER:
        bb = world_bbox(verts[g])
        print("GROUP_BBOX %s: x %.3f..%.3f y %.3f..%.3f z %.3f..%.3f "
              "(%.3f x %.3f x %.3f m)"
              % (g, bb[0], bb[1], bb[2], bb[3], bb[4], bb[5],
                 bb[1] - bb[0], bb[3] - bb[2], bb[5] - bb[4]))

    keypoints = {
        "alchemist": {
            "head_center": mean_point(mesh_world_verts(by_name["Head"])),
            "goggles_center": mean_point(
                mesh_world_verts(by_name["GoggleRim"])
                + mesh_world_verts(by_name["GoggleRim.001"])),
            "flask_center": mean_point(
                mesh_world_verts(by_name["Flask.001"])),
            "flask_liquid_center": mean_point(
                mesh_world_verts(by_name["FlaskLiquid"])),
            "belt_bottle_red_center": mean_point(
                mesh_world_verts(by_name["PotionRedBody"])),
        },
        "retort_stand": {
            "base_center": mean_point(mesh_world_verts(by_name["Base"])),
            "rod_center": mean_point(mesh_world_verts(by_name["Rod"])),
            "finial_ball_center": mean_point(
                mesh_world_verts(by_name["FinialBall"])),
            "ring_center": mean_point(mesh_world_verts(by_name["Ring"])),
            "flask_center": mean_point(mesh_world_verts(by_name["Flask"])),
            "liquid_center": mean_point(
                mesh_world_verts(by_name["Liquid"])),
            "cork_center": mean_point(mesh_world_verts(by_name["Cork"])),
            "burner_center": mean_point(
                mesh_world_verts(by_name["Burner"])),
            "flame_center": mean_point(mesh_world_verts(by_name["Flame"])),
        },
        "magnifier": {
            "lens_center": mean_point(mesh_world_verts(by_name["Lens"])),
            "rim_center": mean_point(mesh_world_verts(by_name["Rim"])),
            "handle_center": mean_point(
                mesh_world_verts(by_name["Handle"])),
            "ferrule_center": mean_point(
                mesh_world_verts(by_name["Ferrule"])),
            "pivot_pin_center": mean_point(
                mesh_world_verts(by_name["PivotPin"])),
            "end_knob_center": mean_point(
                mesh_world_verts(by_name["EndKnob"])),
        },
        "worktable": {
            "table_top_center": mean_point(
                mesh_world_verts(by_name["Table_Top"])),
            "table_center": mean_point(
                mesh_world_verts(by_name["Table_Top"])
                + mesh_world_verts(by_name["TableLeg_0"])
                + mesh_world_verts(by_name["TableLeg_1"])
                + mesh_world_verts(by_name["TableLeg_2"])
                + mesh_world_verts(by_name["TableLeg_3"])),
        },
    }

    cam = make_camera("Camera", (0, -13.5, 3.0), TARGET, lens=40.0)
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.eevee.taa_render_samples = 16

    all_verts = []
    for g in GROUP_ORDER:
        all_verts += verts[g]
    views_out = []
    for name, loc, target in VIEWS:
        cam.location = Vector(loc)
        direction = Vector(target) - cam.location
        cam.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        path = os.path.join(VIEW_DIR, "view108_%s.png" % name)
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        print("VIEW_RENDERED:", name, path)

        dx, dy, dz = (Vector(loc) - Vector(target))
        azimuth = round(math.degrees(math.atan2(dx, -dy)) % 360.0, 1)
        horiz = math.hypot(dx, dy)
        elevation = round(math.degrees(math.atan2(dz, horiz)), 1)
        views_out.append({
            "view": name,
            "azimuth_deg": azimuth,
            "elevation_deg": elevation,
            "panel": None,  # filled by the compose script
            "scene_bbox": bbox_of(scene, cam, all_verts),
            "objects": [
                {
                    "label": LABELS[g],
                    "bbox": bbox_of(scene, cam, verts[g]),
                    "keypoints": {k: project(scene, cam, v)
                                  for k, v in keypoints[g].items()},
                }
                for g in GROUP_ORDER
            ],
        })
        print("VIEW_ANN %s azimuth=%.1f elev=%.1f scene_bbox=%s" % (
            name, azimuth, elevation, views_out[-1]["scene_bbox"]))

    group_counts = {g: total_poly_count(objs)
                    for g, objs in groups.items()}
    per_object = {o.name: poly_count(o)
                  for g in groups.values() for o in g if o.type == 'MESH'}
    total = sum(group_counts.values())
    scene_total = total_poly_count(
        [o for o in bpy.context.scene.objects if o.type == 'MESH'])
    print("GROUP_POLY", group_counts, "total=%d" % total)
    print("SCENE_POLY total=%d" % scene_total)
    print("PER_OBJECT", per_object)

    # Sanity: every bbox and keypoint must lie inside 0-1.
    for v in views_out:
        for coord in v["scene_bbox"]:
            assert -0.001 <= coord <= 1.001, "scene bbox out of range: %s" % v
        for obj in v["objects"]:
            for coord in obj["bbox"]:
                assert -0.001 <= coord <= 1.001, "bbox out of range: %s" % obj
            for k, pt in obj["keypoints"].items():
                assert -0.001 <= pt[0] <= 1.001 and -0.001 <= pt[1] <= 1.001, \
                    "keypoint out of range: %s %s %s" % (v["view"], k, pt)
    print("RANGE_CHECK_OK")

    ann = {
        "asset": "retort_stand_training_data",
        "labels": [LABELS[g] for g in GROUP_ORDER],
        "source_blends": ["scenes/106-lowpoly-retort-stand.blend",
                          "scenes/103-lowpoly-magnifier.blend",
                          "scenes/049-lowpoly-alchemist.blend"],
        "layout": ("Studio scene, no walls: the 106 retort stand "
                   "stands on the worktable top at (0.30, -0.10, "
                   "0.725), 0.301 x 0.180 x 0.594 m, base bottom on "
                   "the table top; the 103 magnifier lies flat "
                   "face-up on the worktable top at (0.75, -0.10, "
                   "0.740), 0.200 x 0.391 x 0.036 m, handle toward "
                   "the front camera, x gap 0.199 to the stand; the "
                   "small wooden worktable stands at (0.55, -0.10), "
                   "top surface z 0.725; the 049 alchemist stands "
                   "behind the table at (0, 0.55) facing the front "
                   "camera so the flask he holds in front of him "
                   "stays visible. Ground plane + three-point studio "
                   "lights. Views are front / front-right diagonal / "
                   "right side / high from the left. The 106 source "
                   "passed 107 QA with no defects; the 103 source "
                   "passed 104 QA with no defects. Name note: 049's "
                   "flask is stored as Flask.001 because the 106 "
                   "blend (appended first) already owns the name "
                   "Flask."),
        "image": "renders/108-training-data-sample.png",
        "image_size": [1024, 1024],
        "coordinate_system": "normalized 0-1 within each view's own 512x512 panel, origin top-left, y down; 'panel' gives the view's [x, y, w, h] in the 1024x1024 sheet, so a full-sheet coordinate is (panel_x + bbox_x*512)/1024",
        "poly_counts": {
            "groups": group_counts,
            "per_object": per_object,
        },
        "total_polys": total,
        "scene_total_polys": scene_total,
        "views": views_out,
    }
    with open(ANN, "w", encoding="utf-8") as f:
        json.dump(ann, f, indent=2)
    print("ANNOTATIONS_WRITTEN:", ANN)

    bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
    print("BLEND_SAVED:", BLEND_OUT)


if __name__ == "__main__":
    main()
