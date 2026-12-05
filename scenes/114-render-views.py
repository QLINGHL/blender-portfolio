# -*- coding: utf-8 -*-
"""114 3D 训练数据：晾晒架场景（112 草药晾晒架 + 103 炼金放大镜
+ 049 炼金术士 + 工作台）多视角标注
Load the 112 herb drying rack, 103 magnifier and 049 alchemist from
their blends into a clean studio scene, render 4 views, and compute
per-object bounding boxes and keypoints from real camera projection
(no invented numbers).
Layout: the herb drying rack stands on the worktable top at
(0.38, -0.10, 0.725) (its own build: 0.560 x 0.160 x 0.536 m,
feet bottom z 0, centred on its origin): spans x 0.100..0.660,
y -0.180..-0.020, z 0.725..1.261, inside the table top
(x 0.10..1.00, y -0.40..0.20); its left bar end sits flush with
the table's left edge (feet at x 0.12..0.64 are inside). The
magnifier lies flat face-up on the table top at (0.78, -0.10,
0.740) (same pose as 105/108/111): spans x 0.680..0.880,
y -0.394..0.000, z 0.722..0.758, x gap 0.020 to the rack. The
alchemist stands behind the table at (0, 0.55) facing the front
camera (-y) so the flask he holds stays visible (049 lesson);
his x span -0.400..0.400 clears the magnifier (x gap 0.280);
the flask he holds in front of him reaches y -0.040, which is
inside the rack's y range (-0.180..-0.020), but the flask sits
at x ~0, clear of the rack (x 0.100..0.660) -- separation is in
x, verified by a per-object AABB overlap check below.
The worktable is the same small wooden table as 057/065/070/074/
080/083/086/089/099/102/105/108/111 (top z 0.725).
No walls, so all four views are usable.
Name check: 112 defines 52 mesh objects (per 113 QA), 103 defines
6 (per 104 QA), 049 defines 39; no collisions between the three
sets (112 has no "Flask", so 049's flask keeps its name here --
same as 111, unlike 108, where 106 owned "Flask" first). No
collisions with the worktable names (Table_Top, TableLeg_0..3).
(113 QA passed, no defects; 104 QA passed, no defects.)
Run: blender --background --python 114-render-views.py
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

RACK_BLEND = os.path.join(ROOT, "scenes",
                          "112-lowpoly-herb-drying-rack.blend")
MAGNIFIER_BLEND = os.path.join(ROOT, "scenes",
                               "103-lowpoly-magnifier.blend")
ALC_BLEND = os.path.join(ROOT, "scenes", "049-lowpoly-alchemist.blend")
ANN = os.path.join(ROOT, "scenes", "114-training-data-annotations.json")
BLEND_OUT = os.path.join(ROOT, "scenes",
                         "114-herb-drying-rack-training-data.blend")

VIEW_DIR = os.path.join(HERE, "tmp_views")
os.makedirs(VIEW_DIR, exist_ok=True)

# Placement (metres). Herb drying rack on the table top at
# (0.38, -0.10, 0.725): feet bottom z 0 sits on the table top
# (z 0.725), top bar z 1.230, rack top z 1.261. Magnifier flat on
# the table top at (0.78, -0.10, 0.740): end knob bottom -0.018
# sinks 0.003 into the table top, planted contact (105). Table
# top 0.90 x 0.60 at z 0.70 (top face 0.725).
TABLE_CENTER = Vector((0.55, -0.10, 0.0))
TABLE_TOP_Z = 0.725
RACK_OFFSET = Vector((0.38, -0.10, 0.725))
MAGNIFIER_OFFSET = Vector((0.78, -0.10, 0.740))
ALC_OFFSET = Vector((0.0, 0.55, 0.0))

TARGET = (0.0, -0.35, 0.9)
VIEWS = [
    ("front", (0.0, -6.0, 2.0), TARGET),
    ("diag", (4.5, -4.5, 3.2), TARGET),
    ("side", (6.3, -0.35, 2.0), TARGET),
    ("high", (-5.0, -2.5, 6.0), TARGET),
]

# Exact mesh names, verified against the source blends (112: 52 mesh
# objects per 113 QA; 103: 6 per 104 QA). No name collisions, so
# 049's "Flask" keeps its name (same as 111, unlike 108's Flask.001).
RACK_NAMES = {
    "Post_L", "Post_R", "Foot_L", "Foot_R", "TopBar", "MidBar",
    "Tie_Sage", "Stem_Sage", "Bundle_Sage",
    "Leaf_Sage_1", "Leaf_Sage_2", "Leaf_Sage_3",
    "Leaf_Sage_4", "Leaf_Sage_5", "Leaf_Sage_6",
    "Tie_Lavender", "Stem_Lavender", "Bundle_Lavender",
    "Leaf_Lavender_1", "Leaf_Lavender_2", "Leaf_Lavender_3",
    "Leaf_Lavender_4", "Leaf_Lavender_5", "Leaf_Lavender_6",
    "Tie_Chamomile", "Stem_Chamomile", "Bundle_Chamomile",
    "Leaf_Chamomile_1", "Leaf_Chamomile_2", "Leaf_Chamomile_3",
    "Leaf_Chamomile_4", "Leaf_Chamomile_5", "Leaf_Chamomile_6",
    "Tie_Mint", "Stem_Mint", "Bundle_Mint",
    "Leaf_Mint_1", "Leaf_Mint_2", "Leaf_Mint_3",
    "Leaf_Mint_4", "Leaf_Mint_5", "Leaf_Mint_6",
    "Basket", "BasketWall_F", "BasketWall_B",
    "BasketWall_L", "BasketWall_R",
    "Sprig_1", "Sprig_2", "Sprig_3",
    "HangTag", "TagTwine",
}
MAGNIFIER_NAMES = {
    "Lens", "Rim", "Handle", "Ferrule", "PivotPin", "EndKnob",
}
# Same 39 names as 052/057/065/070/074/080/083/086/089/099/102/
# 105/108/111 (049 alchemist, after the 054 apron fix).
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
    "herb_drying_rack": "lowpoly_herb_drying_rack",
    "magnifier": "lowpoly_magnifier",
    "worktable": "lowpoly_worktable",
}
GROUP_ORDER = ("alchemist", "herb_drying_rack", "magnifier", "worktable")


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
    089/099/102/105/108/111): top + 4 legs, flat shaded. Top
    0.90 x 0.60 x 0.05 centred at z 0.70, so its top face is 0.725.
    Legs 0.06 x 0.06 from z 0 to 0.70."""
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
    rack_objs = append_blend(RACK_BLEND, exclude)
    magnifier_objs = append_blend(MAGNIFIER_BLEND, exclude)
    alc_objs = append_blend(ALC_BLEND, exclude)
    bpy.context.view_layer.update()
    for obj in rack_objs:
        obj.location += RACK_OFFSET
    for obj in magnifier_objs:
        obj.location += MAGNIFIER_OFFSET
    for obj in alc_objs:
        obj.location += ALC_OFFSET
    table_objs = build_worktable()

    groups = {g: [] for g in GROUP_ORDER}
    for obj in alc_objs:
        assert obj.name in ALCHEMIST_NAMES, "unexpected 049 obj: %s" % obj.name
        groups["alchemist"].append(obj)
    for obj in rack_objs:
        assert obj.name in RACK_NAMES, "unexpected 112 obj: %s" % obj.name
        groups["herb_drying_rack"].append(obj)
    for obj in magnifier_objs:
        assert obj.name in MAGNIFIER_NAMES, "unexpected 103 obj: %s" % obj.name
        groups["magnifier"].append(obj)
    groups["worktable"] = table_objs
    for g, objs in groups.items():
        print("GROUP %s: %d objects" % (g, len(objs)))
        assert objs, "empty group: %s" % g
    assert len(groups["alchemist"]) == len(ALCHEMIST_NAMES)
    assert len(groups["herb_drying_rack"]) == len(RACK_NAMES)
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

    # Layout checks (measured, not assumed): rack inside the table
    # top footprint, magnifier inside it too, positive x gap between
    # rack and magnifier. The alchemist's flask reaches y -0.040,
    # inside the rack's y range, so y separation does not apply:
    # instead check per-object 3D AABB overlap between the
    # alchemist and the rack / magnifier, and report the closest
    # approach for any overlapping pair.
    rack_bb = world_bbox(verts["herb_drying_rack"])
    mag_bb = world_bbox(verts["magnifier"])
    print("LAYOUT rack x %.3f..%.3f (table 0.100..1.000), "
          "magnifier x %.3f..%.3f, x gap %.3f"
          % (rack_bb[0], rack_bb[1], mag_bb[0], mag_bb[1],
             mag_bb[0] - rack_bb[1]))
    assert rack_bb[0] >= 0.100 - 0.001, "rack overhangs table left edge"
    assert rack_bb[1] <= 1.000 + 0.001, "rack overhangs table right edge"
    assert mag_bb[0] >= 0.100 - 0.001, "magnifier overhangs table"
    assert mag_bb[1] <= 1.000 + 0.001, "magnifier overhangs table"
    assert mag_bb[0] - rack_bb[1] > 0.005, "rack-magnifier x gap too small"

    def obj_aabb(obj):
        vs = mesh_world_verts(obj)
        return world_bbox(vs)

    def aabbs_overlap(a, b):
        return (a[0] <= b[1] and b[0] <= a[1]
                and a[2] <= b[3] and b[2] <= a[3]
                and a[4] <= b[5] and b[4] <= a[5])

    def min_vert_dist(o1, o2):
        v1 = mesh_world_verts(o1)
        v2 = mesh_world_verts(o2)
        best = 1e9
        for a in v1:
            for b in v2:
                d = (a - b).length
                if d < best:
                    best = d
        return best

    for other in ("herb_drying_rack", "magnifier"):
        for ao in groups["alchemist"]:
            if ao.type != 'MESH':
                continue
            ab = obj_aabb(ao)
            for bo in groups[other]:
                if bo.type != 'MESH':
                    continue
                bb = obj_aabb(bo)
                if aabbs_overlap(ab, bb):
                    d = min_vert_dist(ao, bo)
                    print("LAYOUT_NEAR %s vs %s: AABBs overlap, "
                          "min vertex distance %.4f" % (ao.name,
                                                        bo.name, d))
                    assert d > 0.001, \
                        "alchemist intersects %s (%s)" % (other, bo.name)
    print("LAYOUT_OK")

    keypoints = {
        "alchemist": {
            "head_center": mean_point(mesh_world_verts(by_name["Head"])),
            "goggles_center": mean_point(
                mesh_world_verts(by_name["GoggleRim"])
                + mesh_world_verts(by_name["GoggleRim.001"])),
            "flask_center": mean_point(
                mesh_world_verts(by_name["Flask"])),
            "flask_liquid_center": mean_point(
                mesh_world_verts(by_name["FlaskLiquid"])),
            "belt_bottle_red_center": mean_point(
                mesh_world_verts(by_name["PotionRedBody"])),
        },
        "herb_drying_rack": {
            "top_bar_center": mean_point(
                mesh_world_verts(by_name["TopBar"])),
            "mid_bar_center": mean_point(
                mesh_world_verts(by_name["MidBar"])),
            "bundle_sage_center": mean_point(
                mesh_world_verts(by_name["Bundle_Sage"])),
            "bundle_lavender_center": mean_point(
                mesh_world_verts(by_name["Bundle_Lavender"])),
            "bundle_chamomile_center": mean_point(
                mesh_world_verts(by_name["Bundle_Chamomile"])),
            "bundle_mint_center": mean_point(
                mesh_world_verts(by_name["Bundle_Mint"])),
            "basket_center": mean_point(
                mesh_world_verts(by_name["Basket"])),
            "hang_tag_center": mean_point(
                mesh_world_verts(by_name["HangTag"])),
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
        path = os.path.join(VIEW_DIR, "view114_%s.png" % name)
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
        "asset": "herb_drying_rack_training_data",
        "labels": [LABELS[g] for g in GROUP_ORDER],
        "source_blends": ["scenes/112-lowpoly-herb-drying-rack.blend",
                          "scenes/103-lowpoly-magnifier.blend",
                          "scenes/049-lowpoly-alchemist.blend"],
        "layout": ("Studio scene, no walls: the 112 herb drying rack "
                   "stands on the worktable top at (0.38, -0.10, "
                   "0.725), 0.560 x 0.160 x 0.536 m, feet bottom on "
                   "the table top; its left bar end sits flush with "
                   "the table's left edge (x 0.100), feet at "
                   "x 0.12..0.64 are inside; the 103 magnifier lies "
                   "flat face-up on the worktable top at (0.78, "
                   "-0.10, 0.740), 0.200 x 0.391 x 0.036 m, handle "
                   "toward the front camera, x gap 0.020 to the "
                   "rack; the small wooden worktable stands at "
                   "(0.55, -0.10), top surface z 0.725; the 049 "
                   "alchemist stands behind the table at (0, 0.55) "
                   "facing the front camera so the flask he holds "
                   "in front of him stays visible. Ground plane + "
                   "three-point studio lights. Views are front / "
                   "front-right diagonal / right side / high from "
                   "the left. The 112 source passed 113 QA with no "
                   "defects; the 103 source passed 104 QA with no "
                   "defects. Name note: no collisions between the "
                   "three blends, so 049's flask keeps the name "
                   "Flask (same as 111, unlike 108, where 106 owned "
                   "Flask first and 049's became Flask.001)."),
        "image": "renders/114-training-data-sample.png",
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
