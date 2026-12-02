# -*- coding: utf-8 -*-
"""099 3D 训练数据：药剂腰带场景（097 炼金药剂腰带 + 092 羽毛笔与
墨水瓶 + 049 炼金术士 + 工作台）多视角标注
Load the 097 potion belt, 092 quill & inkwell and 049 alchemist from
their blends into a clean studio scene, render 4 views, and compute
per-object bounding boxes and keypoints from real camera projection
(no invented numbers).
Layout: the potion belt stands on the worktable top (its own build:
0.560 x 0.152 x 0.343 m, arc rim at z 0, decorated face -- vials,
pouches, studs -- on the +Y side). It is rotated 180 deg about Z so
the decorated face points at the front camera (-y), then placed at
(0.55, -0.10, 0.725): spans x 0.27..0.83, y -0.176..-0.024,
z 0.725..1.068, clear of the alchemist (x about -0.25..0.25, gap
0.02 in x) and inside the table top (x 0.10..1.00, y -0.40..0.20).
The quill & inkwell scene lies flat on the ground in front of the
table at (0, -1.10) (its own build: 0.423 x 0.290 x 0.084 m, z
0-0.084, centred at its origin): spans x -0.212..0.212,
y -1.245..-0.955, clear of the table (y -0.40..0.20) and of the
alchemist's feet (y ~0.55). The worktable is the same small wooden
table as 057/065/070/074/080/083/086/089 (right, table top z 0.725);
the alchemist stands behind the table facing the front camera (-y)
so the flask he holds stays visible (049 lesson). No walls, so all
four views are usable.
Name check: 097 defines 34 mesh objects (per 098 QA, Ground
excluded), 092 defines 13 (per 093 QA), 049 defines 39; two name
collisions with the alchemist, appended last: its Belt becomes
Belt.001 (097 already has Belt) and its Collar becomes Collar.001
(092 already has Collar) -- asserted below, same pattern as 083
(Stem/FinialBall). None collide with the worktable names
(Table_Top, TableLeg_0..3).
(098 QA passed, no defects); the 092 source is used as-is (its two
093 defects were fixed by 094, so this sample already carries the
fixed inkwell + nib).
Run: blender --background --python 099-render-views.py
(with the lavapipe env: VK_ICD_FILENAMES=~/workspace/blender/
vulkan-libs/lvp_icd.json, LD_LIBRARY_PATH=.../vulkan-libs/usr/lib/
x86_64-linux-gnu)
"""
import os
import sys
import json
import math
import bpy
from mathutils import Vector, Matrix
from bpy_extras.object_utils import world_to_camera_view

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from common import (clear_scene, make_world_gradient, add_ground,
                    studio_lights, make_camera, solid_material,
                    flat_shade, poly_count, total_poly_count)

BELT_BLEND = os.path.join(ROOT, "scenes",
                          "097-lowpoly-potion-belt.blend")
QUILL_BLEND = os.path.join(ROOT, "scenes",
                           "092-lowpoly-quill-inkwell.blend")
ALC_BLEND = os.path.join(ROOT, "scenes", "049-lowpoly-alchemist.blend")
ANN = os.path.join(ROOT, "scenes", "099-training-data-annotations.json")
BLEND_OUT = os.path.join(ROOT, "scenes",
                         "099-potion-belt-training-data.blend")

VIEW_DIR = os.path.join(HERE, "tmp_views")
os.makedirs(VIEW_DIR, exist_ok=True)

# Placement (metres). Belt on the table top, rotated 180 deg about
# Z (decorated +Y face -> front camera), at (0.55, -0.10, 0.725):
# spans x 0.27..0.83, y -0.176..-0.024, z 0.725..1.068.
# Quill & inkwell flat on the ground in front of the table at
# (0, -1.10): spans x -0.212..0.212, y -1.245..-0.955, z 0..0.084.
# Worktable: top 0.90 x 0.60 at z 0.70 (top face 0.725).
TABLE_CENTER = Vector((0.55, -0.10, 0.0))
TABLE_TOP_Z = 0.725
BELT_OFFSET = Vector((0.55, -0.10, 0.725))
QUILL_OFFSET = Vector((0.0, -1.10, 0.0))
ALC_OFFSET = Vector((0.0, 0.55, 0.0))

TARGET = (0.0, -0.35, 0.9)
VIEWS = [
    ("front", (0.0, -6.0, 2.0), TARGET),
    ("diag", (4.5, -4.5, 3.2), TARGET),
    ("side", (6.3, -0.35, 2.0), TARGET),
    ("high", (-5.0, -2.5, 6.0), TARGET),
]

# Exact mesh names, verified by listing the source blends before
# this script was written (097: 34 mesh objects per 098 QA, Ground
# excluded; 092: 13 per 093 QA).
BELT_NAMES = {
    "Belt",
    "BuckleTop", "BuckleBottom", "BuckleLeft", "BuckleRight",
    "StrapTip",
    "Vial_Red", "Vial_Green", "Vial_Blue", "Vial_Amber",
    "Liquid_Red", "Liquid_Green", "Liquid_Blue", "Liquid_Amber",
    "Cork_Red", "Cork_Green", "Cork_Blue", "Cork_Amber",
    "Strap_Red", "Strap_Green", "Strap_Blue", "Strap_Amber",
    "Pouch_L", "Pouch_R", "PouchFlap_L", "PouchFlap_R",
    "PouchButton_L", "PouchButton_R",
    "PouchHanger_L", "PouchHanger_R",
    "Stud_-55", "Stud_-25", "Stud_+25", "Stud_+55",
}
QUILL_NAMES = {
    "Inkwell", "Collar", "InkSurface",
    "Parchment", "InkBlot",
    "InkStroke_0", "InkStroke_1", "InkStroke_2",
    "QuillShaft", "QuillVane", "QuillNib",
    "WaxSeal", "WaxSealTop",
}
# Same 39 names as 052/057/065/070/074/080/083/086/089 (049
# alchemist, after the 054 apron fix), except Belt and Collar,
# which Blender renames to Belt.001 / Collar.001 on append because
# 097 already has Belt and 092 already has Collar (appended first).
ALCHEMIST_NAMES = {
    "Head", "Eye", "Eye.001", "HairCap", "Beard",
    "GoggleRim", "GoggleLens", "GoggleRim.001", "GoggleLens.001",
    "GoggleStrap", "Neck", "Collar.001", "Shawl", "Robe",
    "Apron", "ApronPocket", "ApronStrap", "ApronStrap.001",
    "Belt.001", "Buckle",
    "PotionRedBody", "PotionRedCork",
    "PotionBlueBody", "PotionBlueCork",
    "PotionPurpleBody", "PotionPurpleCork",
    "Arm", "Cuff", "Hand", "Arm.001", "Cuff.001", "Hand.001",
    "Flask", "FlaskLiquid", "FlaskCork",
    "Leg", "Shoe", "Leg.001", "Shoe.001",
}

LABELS = {
    "alchemist": "lowpoly_alchemist",
    "potion_belt": "lowpoly_potion_belt",
    "quill_inkwell": "lowpoly_quill_inkwell",
    "worktable": "lowpoly_worktable",
}
GROUP_ORDER = ("alchemist", "potion_belt", "quill_inkwell", "worktable")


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
    """Small wooden worktable (same as 057/065/070/074/080/083/086/
    089): top + 4 legs, flat shaded. Top 0.90 x 0.60 x 0.05 centred
    at z 0.70, so its top face is 0.725. Legs 0.06 x 0.06 from z 0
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
    belt_objs = append_blend(BELT_BLEND, exclude)
    quill_objs = append_blend(QUILL_BLEND, exclude)
    alc_objs = append_blend(ALC_BLEND, exclude)
    # Belt: rotate 180 deg about world Z so the decorated +Y face
    # (vials, pouches, studs) points at the front camera, then move
    # it onto the table top. Rotation is applied to matrix_world so
    # it pivots about the world origin (the belt's own centre), not
    # about each object's local origin. The view_layer.update() first
    # is REQUIRED: a freshly appended object's matrix_world still
    # reads as identity (its location not yet applied), so rotating
    # the stale matrix wipes every non-zero location -- vials,
    # corks, liquids, buttons and studs would all collapse onto the
    # table centre (first run of this script did exactly that).
    bpy.context.view_layer.update()
    rot_z180 = Matrix.Rotation(math.pi, 4, 'Z')
    for obj in belt_objs:
        obj.matrix_world = rot_z180 @ obj.matrix_world
    bpy.context.view_layer.update()
    for obj in belt_objs:
        obj.location += BELT_OFFSET
    for obj in quill_objs:
        obj.location += QUILL_OFFSET
    for obj in alc_objs:
        obj.location += ALC_OFFSET
    table_objs = build_worktable()

    groups = {g: [] for g in GROUP_ORDER}
    for obj in alc_objs:
        assert obj.name in ALCHEMIST_NAMES, "unexpected 049 obj: %s" % obj.name
        groups["alchemist"].append(obj)
    for obj in belt_objs:
        assert obj.name in BELT_NAMES, "unexpected 097 obj: %s" % obj.name
        groups["potion_belt"].append(obj)
    for obj in quill_objs:
        assert obj.name in QUILL_NAMES, "unexpected 092 obj: %s" % obj.name
        groups["quill_inkwell"].append(obj)
    groups["worktable"] = table_objs
    for g, objs in groups.items():
        print("GROUP %s: %d objects" % (g, len(objs)))
        assert objs, "empty group: %s" % g
    assert len(groups["alchemist"]) == len(ALCHEMIST_NAMES)
    assert len(groups["potion_belt"]) == len(BELT_NAMES)
    assert len(groups["quill_inkwell"]) == len(QUILL_NAMES)

    bpy.context.view_layer.update()

    by_name = {o.name: o for g in groups.values() for o in g}
    verts = {g: [v for o in objs if o.type == 'MESH'
                 for v in mesh_world_verts(o)]
             for g, objs in groups.items()}

    buckle_verts = []
    for n in ("BuckleTop", "BuckleBottom", "BuckleLeft", "BuckleRight"):
        buckle_verts += mesh_world_verts(by_name[n])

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
        "potion_belt": {
            "belt_center": mean_point(mesh_world_verts(by_name["Belt"])),
            "buckle_center": mean_point(buckle_verts),
            "strap_tip_center": mean_point(
                mesh_world_verts(by_name["StrapTip"])),
            "vial_red_center": mean_point(
                mesh_world_verts(by_name["Vial_Red"])),
            "vial_amber_center": mean_point(
                mesh_world_verts(by_name["Vial_Amber"])),
            "pouch_L_center": mean_point(
                mesh_world_verts(by_name["Pouch_L"])),
            "pouch_R_center": mean_point(
                mesh_world_verts(by_name["Pouch_R"])),
        },
        "quill_inkwell": {
            "inkwell_center": mean_point(
                mesh_world_verts(by_name["Inkwell"])),
            "ink_surface_center": mean_point(
                mesh_world_verts(by_name["InkSurface"])),
            "parchment_center": mean_point(
                mesh_world_verts(by_name["Parchment"])),
            "quill_nib_center": mean_point(
                mesh_world_verts(by_name["QuillNib"])),
            "quill_vane_center": mean_point(
                mesh_world_verts(by_name["QuillVane"])),
            "wax_seal_center": mean_point(
                mesh_world_verts(by_name["WaxSeal"])),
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
        path = os.path.join(VIEW_DIR, "view099_%s.png" % name)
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
        "asset": "potion_belt_training_data",
        "labels": [LABELS[g] for g in GROUP_ORDER],
        "source_blends": ["scenes/097-lowpoly-potion-belt.blend",
                          "scenes/092-lowpoly-quill-inkwell.blend",
                          "scenes/049-lowpoly-alchemist.blend"],
        "layout": ("Studio scene, no walls: the 097 potion belt stands "
                   "on the worktable top, rotated 180 deg about Z so "
                   "its decorated +Y face (vials, pouches, studs) "
                   "points at the front camera, at (0.55, -0.10, "
                   "0.725), 0.560 x 0.152 x 0.343 m, arc rim on the "
                   "table top, clear of the alchemist (x gap 0.02); "
                   "the 092 quill & inkwell lies flat on the ground "
                   "in front of the table at (0, -1.10), 0.423 x 0.290 "
                   "x 0.084 m; the small wooden worktable stands at "
                   "(0.55, -0.10), top surface z 0.725; the 049 "
                   "alchemist stands behind the table at (0, 0.55) "
                   "facing the front camera so the flask he holds in "
                   "front of him stays visible. Ground plane + "
                   "three-point studio lights. Views are front / "
                   "front-right diagonal / right side / high from the "
                   "left."),
        "image": "renders/099-training-data-sample.png",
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
