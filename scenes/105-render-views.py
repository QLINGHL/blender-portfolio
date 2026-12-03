# -*- coding: utf-8 -*-
"""105 3D 训练数据：放大镜场景（103 炼金放大镜 + 100 炼金熏香炉
+ 049 炼金术士 + 工作台）多视角标注
Load the 103 magnifier, 100 incense burner and 049 alchemist from
their blends into a clean studio scene, render 4 views, and compute
per-object bounding boxes and keypoints from real camera projection
(no invented numbers).
Layout: the magnifier lies flat face-up on the worktable top (its
own build: 0.200 x 0.391 x 0.036 m, lens in the XY plane, handle
along -y, z thin; bottom z -0.015 from the pivot pin) at
(0.55, -0.10, 0.740): spans x 0.450..0.650, y -0.394..0.000,
z 0.722..0.758, inside the table top (x 0.10..1.00, y -0.40..0.20)
and clear of the alchemist (x -0.400..0.400, gap 0.050 in x).
The incense burner stands on the ground to the left of the table
at (-0.90, 0.20) (same spot as 102's telescope, its own build
0.288 x 0.288 x 0.416 m, feet at z 0, centred on its origin):
spans x -1.044..-0.756, y 0.056..0.344, z 0..0.416, clear of the
table (x gap 0.856) and of the alchemist (x gap 0.356). The
worktable is the same small wooden table as 057/065/070/074/080/
083/086/089/099/102 (right, table top z 0.725); the alchemist
stands behind the table facing the front camera (-y) so the flask
he holds stays visible (049 lesson). No walls, so all four views
are usable.
Name check: 103 defines 6 mesh objects (per 104 QA), 100 defines
27 (per 101 QA), 049 defines 39; no collisions between the three
sets or with the worktable names (Table_Top, TableLeg_0..3), so no
.001 renames are needed -- asserted below.
(104 QA passed, no defects; 101 QA passed, no defects.)
Run: blender --background --python 105-render-views.py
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

MAGNIFIER_BLEND = os.path.join(ROOT, "scenes",
                               "103-lowpoly-magnifier.blend")
BURNER_BLEND = os.path.join(ROOT, "scenes",
                            "100-lowpoly-incense-burner.blend")
ALC_BLEND = os.path.join(ROOT, "scenes", "049-lowpoly-alchemist.blend")
ANN = os.path.join(ROOT, "scenes", "105-training-data-annotations.json")
BLEND_OUT = os.path.join(ROOT, "scenes",
                         "105-magnifier-training-data.blend")

VIEW_DIR = os.path.join(HERE, "tmp_views")
os.makedirs(VIEW_DIR, exist_ok=True)

# Placement (metres). Magnifier flat on the table top at
# (0.55, -0.10, 0.740): spans x 0.450..0.650, y -0.391..0.000,
# z 0.722..0.758 (end knob bottom -0.018 sinks 0.003 into the
# table top, planted contact; pin bottom -0.015 rests on it).
# Burner on the ground left of the table at (-0.90, 0.20):
# spans x -1.044..-0.756, y 0.056..0.344, z 0..0.416 (101
# vertex-measured 0.288 x 0.288 x 0.416 m). Worktable: top 0.90 x
# 0.60 at z 0.70 (top face 0.725).
TABLE_CENTER = Vector((0.55, -0.10, 0.0))
TABLE_TOP_Z = 0.725
MAGNIFIER_OFFSET = Vector((0.55, -0.10, 0.740))
BURNER_OFFSET = Vector((-0.90, 0.20, 0.0))
ALC_OFFSET = Vector((0.0, 0.55, 0.0))

TARGET = (0.0, -0.35, 0.9)
VIEWS = [
    ("front", (0.0, -6.0, 2.0), TARGET),
    ("diag", (4.5, -4.5, 3.2), TARGET),
    ("side", (6.3, -0.35, 2.0), TARGET),
    ("high", (-5.0, -2.5, 6.0), TARGET),
]

# Exact mesh names, verified by listing the source blends before
# this script was written (103: 6 mesh objects per 104 QA;
# 100: 27 per 101 QA).
MAGNIFIER_NAMES = {
    "Lens", "Rim", "Handle", "Ferrule", "PivotPin", "EndKnob",
}
BURNER_NAMES = {
    "Bowl", "Band", "Lid", "Finial", "Embers", "HangRing", "Smoke",
    "Hole_0", "Hole_1", "Hole_2", "Hole_3",
    "Hole_4", "Hole_5", "Hole_6", "Hole_7",
    "Leg_0", "Leg_1", "Leg_2",
    "Foot_0", "Foot_1", "Foot_2",
    "Coal_0", "Coal_1", "Coal_2",
    "Chain_0", "Chain_1", "Chain_2",
}
# Same 39 names as 052/057/065/070/074/080/083/086/089/099/102
# (049 alchemist, after the 054 apron fix).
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
    "Flask", "FlaskLiquid", "FlaskCork",
    "Leg", "Shoe", "Leg.001", "Shoe.001",
}

LABELS = {
    "alchemist": "lowpoly_alchemist",
    "magnifier": "lowpoly_magnifier",
    "incense_burner": "lowpoly_incense_burner",
    "worktable": "lowpoly_worktable",
}
GROUP_ORDER = ("alchemist", "magnifier", "incense_burner", "worktable")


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
    089/099/102): top + 4 legs, flat shaded. Top 0.90 x 0.60 x 0.05
    centred at z 0.70, so its top face is 0.725. Legs 0.06 x 0.06
    from z 0 to 0.70."""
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
    magnifier_objs = append_blend(MAGNIFIER_BLEND, exclude)
    burner_objs = append_blend(BURNER_BLEND, exclude)
    alc_objs = append_blend(ALC_BLEND, exclude)
    bpy.context.view_layer.update()
    for obj in magnifier_objs:
        obj.location += MAGNIFIER_OFFSET
    for obj in burner_objs:
        obj.location += BURNER_OFFSET
    for obj in alc_objs:
        obj.location += ALC_OFFSET
    table_objs = build_worktable()

    groups = {g: [] for g in GROUP_ORDER}
    for obj in alc_objs:
        assert obj.name in ALCHEMIST_NAMES, "unexpected 049 obj: %s" % obj.name
        groups["alchemist"].append(obj)
    for obj in magnifier_objs:
        assert obj.name in MAGNIFIER_NAMES, "unexpected 103 obj: %s" % obj.name
        groups["magnifier"].append(obj)
    for obj in burner_objs:
        assert obj.name in BURNER_NAMES, "unexpected 100 obj: %s" % obj.name
        groups["incense_burner"].append(obj)
    groups["worktable"] = table_objs
    for g, objs in groups.items():
        print("GROUP %s: %d objects" % (g, len(objs)))
        assert objs, "empty group: %s" % g
    assert len(groups["alchemist"]) == len(ALCHEMIST_NAMES)
    assert len(groups["magnifier"]) == len(MAGNIFIER_NAMES)
    assert len(groups["incense_burner"]) == len(BURNER_NAMES)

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
            "flask_center": mean_point(mesh_world_verts(by_name["Flask"])),
            "flask_liquid_center": mean_point(
                mesh_world_verts(by_name["FlaskLiquid"])),
            "belt_bottle_red_center": mean_point(
                mesh_world_verts(by_name["PotionRedBody"])),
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
        "incense_burner": {
            "bowl_center": mean_point(mesh_world_verts(by_name["Bowl"])),
            "lid_center": mean_point(mesh_world_verts(by_name["Lid"])),
            "finial_center": mean_point(
                mesh_world_verts(by_name["Finial"])),
            "hang_ring_center": mean_point(
                mesh_world_verts(by_name["HangRing"])),
            "embers_center": mean_point(
                mesh_world_verts(by_name["Embers"])),
            "smoke_center": mean_point(mesh_world_verts(by_name["Smoke"])),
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
        path = os.path.join(VIEW_DIR, "view105_%s.png" % name)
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
        "asset": "magnifier_training_data",
        "labels": [LABELS[g] for g in GROUP_ORDER],
        "source_blends": ["scenes/103-lowpoly-magnifier.blend",
                          "scenes/100-lowpoly-incense-burner.blend",
                          "scenes/049-lowpoly-alchemist.blend"],
        "layout": ("Studio scene, no walls: the 103 magnifier lies "
                   "flat face-up on the worktable top at (0.55, -0.10, "
                   "0.740), 0.200 x 0.391 x 0.036 m, handle toward the "
                   "front camera, clear of the alchemist (x gap 0.050); "
                   "the 100 incense burner stands on the ground to the "
                   "left of the table at (-0.90, 0.20), 0.288 x 0.288 "
                   "x 0.416 m, clear of the table (x gap 0.856) and of "
                   "the alchemist (x gap 0.356); the small wooden "
                   "worktable stands at (0.55, -0.10), top surface z "
                   "0.725; the 049 alchemist stands behind the table "
                   "at (0, 0.55) facing the front camera so the flask "
                   "he holds in front of him stays visible. Ground "
                   "plane + three-point studio lights. Views are "
                   "front / front-right diagonal / right side / high "
                   "from the left. The 103 source passed 104 QA with "
                   "no defects; the 100 source passed 101 QA with no "
                   "defects."),
        "image": "renders/105-training-data-sample.png",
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
