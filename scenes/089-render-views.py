# -*- coding: utf-8 -*-
"""089 3D 训练数据：望远镜场景（087 炼金望远镜 + 084 符文法阵
+ 049 炼金术士 + 工作台）多视角标注
Load the 087 telescope, 084 rune circle and 049 alchemist from their
blends into a clean studio scene, render 4 views, and compute
per-object bounding boxes and keypoints from real camera projection
(no invented numbers).
Layout: the telescope stands on the ground to the left of the table
at (-0.90, 0.20) -- its own build is 0.468 x 0.597 x 1.007 m, feet at
z 0, centred on its origin, so it spans x -1.134..-0.666,
y -0.099..0.499, clear of the rune circle (x -0.60..0.60) and of the
alchemist (x about -0.25..0.25); the rune circle lies flat on the
ground in front of the table (its own build: 1.20 m disc, z 0-0.026,
centred at (0, -1.10)); the worktable is the same small wooden table
as 057/065/070/074/080/083/086 (right, table top z 0.725); the
alchemist stands behind the table facing the front camera (-y) so
the flask he holds stays visible (049 lesson). No walls, so all four
views are usable.
Name check: 087 defines 28 mesh objects (per 088 QA), 084 defines
36 (per 085 QA), 049 defines 39; none collide with each other or
with the worktable names (Table_Top, TableLeg_0..3) -- asserted
below. The 087 source carries the two known 088 defects (Band_1
buried in the flared tube segment, yoke arms not connected to the
column); this sample uses the 087 scene as-is, defects noted in
089-training-data.md.
Run: blender --background --python 089-render-views.py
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

TELESCOPE_BLEND = os.path.join(ROOT, "scenes",
                               "087-lowpoly-telescope.blend")
RUNE_BLEND = os.path.join(ROOT, "scenes",
                          "084-lowpoly-rune-circle.blend")
ALC_BLEND = os.path.join(ROOT, "scenes", "049-lowpoly-alchemist.blend")
ANN = os.path.join(ROOT, "scenes", "089-training-data-annotations.json")
BLEND_OUT = os.path.join(ROOT, "scenes",
                         "089-telescope-training-data.blend")

VIEW_DIR = os.path.join(HERE, "tmp_views")
os.makedirs(VIEW_DIR, exist_ok=True)

# Placement (metres). Telescope on the ground left of the table at
# (-0.90, 0.20): spans x -1.134..-0.666, y -0.099..0.499, z 0..1.007
# (088 vertex-measured 0.468 x 0.597 x 1.007 m). The rune circle is
# 1.20 m wide in its own build, centred at (0, -1.10): spans
# x -0.60..0.60, y -1.70..-0.50, z 0..0.026 -- clear of the
# telescope (gap 0.066 in x), of the table (y -0.40..0.20) and of
# the alchemist's feet (y ~0.55). The worktable is the
# 057/065/070/074/080/083/086 table: top 0.90 x 0.60 at z 0.70
# (top face 0.725).
TABLE_CENTER = Vector((0.55, -0.10, 0.0))
TABLE_TOP_Z = 0.725
TELESCOPE_OFFSET = Vector((-0.90, 0.20, 0.0))
RUNE_OFFSET = Vector((0.0, -1.10, 0.0))
ALC_OFFSET = Vector((0.0, 0.55, 0.0))

TARGET = (0.0, -0.35, 0.9)
VIEWS = [
    ("front", (0.0, -6.0, 2.0), TARGET),
    ("diag", (4.5, -4.5, 3.2), TARGET),
    ("side", (6.3, -0.35, 2.0), TARGET),
    ("high", (-5.0, -2.5, 6.0), TARGET),
]

# Exact mesh names, verified by listing the source blends before
# this script was written (087: 28 mesh objects per 088 QA;
# 084: 36 per 085 QA).
TELESCOPE_NAMES = {
    "Tube", "ObjectiveLens", "EyepieceTube", "Eyecup",
    "FocusRing_0", "FocusRing_1", "Band_0", "Band_1",
    "ObjectiveRim", "PivotAxle", "AxleKnob_L", "AxleKnob_R",
    "YokeArm_L", "YokeArm_R", "Column", "ColumnCollar", "Hub",
    "Leg_0", "LegCollar_0", "FootPad_0",
    "Leg_1", "LegCollar_1", "FootPad_1",
    "Leg_2", "LegCollar_2", "FootPad_2",
    "AdjustShaft", "AdjustDisc",
}
RUNE_NAMES = {
    "BaseDisc", "RingOuter", "RingMiddle", "RingInner",
    "HexBar_T0_0", "HexBar_T0_1", "HexBar_T0_2",
    "HexBar_T1_0", "HexBar_T1_1", "HexBar_T1_2",
    "RuneBar_00", "RuneBar_02", "RuneBar_04", "RuneBar_06",
    "RuneBar_08", "RuneBar_10", "RuneBar_12", "RuneBar_14",
    "RuneBar_16", "RuneBar_18", "RuneBar_20", "RuneBar_22",
    "RuneDiamond_01", "RuneDiamond_03", "RuneDiamond_05",
    "RuneDiamond_07", "RuneDiamond_09", "RuneDiamond_11",
    "RuneDiamond_13", "RuneDiamond_15", "RuneDiamond_17",
    "RuneDiamond_19", "RuneDiamond_21", "RuneDiamond_23",
    "CentreDisc", "CentreDot",
}
# Same 39 names as 052/057/065/070/074/080/083/086 (049 alchemist,
# after the 054 apron fix).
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
    "telescope": "lowpoly_telescope",
    "rune_circle": "lowpoly_rune_circle",
    "worktable": "lowpoly_worktable",
}
GROUP_ORDER = ("alchemist", "telescope", "rune_circle", "worktable")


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


def build_worktable():
    """Small wooden worktable (same as 057/065/070/074/080/083/086):
    top + 4 legs, flat shaded. Top 0.90 x 0.60 x 0.05 centred at
    z 0.70, so its top face is 0.725. Legs 0.06 x 0.06 from z 0
    to 0.70."""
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
    tel_objs = append_blend(TELESCOPE_BLEND, exclude)
    rune_objs = append_blend(RUNE_BLEND, exclude)
    alc_objs = append_blend(ALC_BLEND, exclude)
    for obj in tel_objs:
        obj.location += TELESCOPE_OFFSET
    for obj in rune_objs:
        obj.location += RUNE_OFFSET
    for obj in alc_objs:
        obj.location += ALC_OFFSET
    table_objs = build_worktable()

    groups = {g: [] for g in GROUP_ORDER}
    for obj in alc_objs:
        assert obj.name in ALCHEMIST_NAMES, "unexpected 049 obj: %s" % obj.name
        groups["alchemist"].append(obj)
    for obj in tel_objs:
        assert obj.name in TELESCOPE_NAMES, "unexpected 087 obj: %s" % obj.name
        groups["telescope"].append(obj)
    for obj in rune_objs:
        assert obj.name in RUNE_NAMES, "unexpected 084 obj: %s" % obj.name
        groups["rune_circle"].append(obj)
    groups["worktable"] = table_objs
    for g, objs in groups.items():
        print("GROUP %s: %d objects" % (g, len(objs)))
        assert objs, "empty group: %s" % g
    assert len(groups["alchemist"]) == len(ALCHEMIST_NAMES)
    assert len(groups["telescope"]) == len(TELESCOPE_NAMES)
    assert len(groups["rune_circle"]) == len(RUNE_NAMES)

    bpy.context.view_layer.update()

    by_name = {o.name: o for g in groups.values() for o in g}
    verts = {g: [v for o in objs if o.type == 'MESH'
                 for v in mesh_world_verts(o)]
             for g, objs in groups.items()}

    hex_verts = []
    for n in ("HexBar_T0_0", "HexBar_T0_1", "HexBar_T0_2",
              "HexBar_T1_0", "HexBar_T1_1", "HexBar_T1_2"):
        hex_verts += mesh_world_verts(by_name[n])
    ring_outer_verts = mesh_world_verts(by_name["RingOuter"])
    ring_inner_verts = mesh_world_verts(by_name["RingInner"])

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
        "telescope": {
            "tube_center": mean_point(mesh_world_verts(by_name["Tube"])),
            "objective_lens_center": mean_point(
                mesh_world_verts(by_name["ObjectiveLens"])),
            "eyecup_center": mean_point(
                mesh_world_verts(by_name["Eyecup"])),
            "hub_center": mean_point(mesh_world_verts(by_name["Hub"])),
            "footpad_0_center": mean_point(
                mesh_world_verts(by_name["FootPad_0"])),
            "focus_ring_0_center": mean_point(
                mesh_world_verts(by_name["FocusRing_0"])),
        },
        "rune_circle": {
            "base_disc_center": mean_point(
                mesh_world_verts(by_name["BaseDisc"])),
            "ring_outer_center": mean_point(ring_outer_verts),
            "ring_inner_center": mean_point(ring_inner_verts),
            "hexagram_center": mean_point(hex_verts),
            "centre_dot_center": mean_point(
                mesh_world_verts(by_name["CentreDot"])),
            "rune_bar_00_center": mean_point(
                mesh_world_verts(by_name["RuneBar_00"])),
            "rune_diamond_01_center": mean_point(
                mesh_world_verts(by_name["RuneDiamond_01"])),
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
        path = os.path.join(VIEW_DIR, "view089_%s.png" % name)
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
        "asset": "telescope_training_data",
        "labels": [LABELS[g] for g in GROUP_ORDER],
        "source_blends": ["scenes/087-lowpoly-telescope.blend",
                          "scenes/084-lowpoly-rune-circle.blend",
                          "scenes/049-lowpoly-alchemist.blend"],
        "layout": ("Studio scene, no walls: the 087 telescope stands "
                   "on the ground left of the table at (-0.90, 0.20), "
                   "0.468 x 0.597 x 1.007 m, feet at z 0, clear of the "
                   "rune circle (x gap 0.066), the table and the "
                   "alchemist; the 084 rune circle lies flat on the "
                   "ground in front of the table at (0, -1.10), 1.20 m "
                   "across, z 0-0.026; the small wooden worktable "
                   "stands at (0.55, -0.10), top surface z 0.725; the "
                   "049 alchemist stands behind the table at (0, 0.55) "
                   "facing the front camera so the flask he holds in "
                   "front of him stays visible. Ground plane + "
                   "three-point studio lights. Views are front / "
                   "front-right diagonal / right side / high from the "
                   "left."),
        "image": "renders/089-training-data-sample.png",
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
