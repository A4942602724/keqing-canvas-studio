# SPDX-License-Identifier: GPL-3.0-or-later
"""Reopen the finished edit in a fresh Blender process and check its dependencies."""

import math
from pathlib import Path
import bpy
from bpy_extras.object_utils import world_to_camera_view
import json


def require(ok, why):
    if not ok:
        raise RuntimeError(why)


edit = bpy.context.scene
require(edit.render.use_sequencer and edit.sequence_editor, "Open the saved Canvas.blend edit")
strips = {s.channel: s for s in edit.sequence_editor.strips}
require(
    set(strips) == set(range(1, 12)) and len(edit.sequence_editor.strips) == 11, "Expected 11 channels"
)
for i, s in strips.items():
    require(s.left_handle == 1 and s.right_handle == 2671, (i, s.left_handle, s.right_handle))
    if s.type == "IMAGE":
        require(
            s.directory.replace("\\", "/").startswith("//Playback/") and len(s.elements) == 2670,
            (i, "image sequence"),
        )
        directory = Path(bpy.path.abspath(s.directory))
        require(
            all((directory / name).is_file() for name in {e.filename for e in s.elements}),
            (i, "unresolved reference"),
        )
    if s.type == "SOUND":
        require(
            s.sound.filepath.replace("\\", "/").startswith("//Audio/")
            and Path(bpy.path.abspath(s.sound.filepath)).is_file(),
            (i, "audio link"),
        )
require(
    strips[9].type == "SCENE" and strips[9].mute and not strips[8].mute,
    "Use only the cached actor by default",
)
stage = strips[9].scene
require(stage.render.engine == "CYCLES" and stage.render.film_transparent, "3D render settings")
require(stage.frame_start == 1 and stage.frame_end == 2670 and stage.render.fps == 30, "3D timing")
require(stage.camera and len(stage.timeline_markers) > 25, "Camera and cues")
obj = stage.objects.get("刻晴")
require(obj and obj.parent and len(obj.material_slots) == 30, "Mesh and rig")
require(
    all(
        im.packed_file or im.packed_files or Path(bpy.path.abspath(im.filepath)).is_file()
        for im in bpy.data.images
        if im.source == "FILE" and im.users
    ),
    "A texture is missing",
)
rows = json.loads((Path(bpy.data.filepath).parent / "Blocking.json").read_text(encoding="utf8"))
bpy.context.window.scene = stage
largest = 0
for f in (164, 488, 494, 528, 561, 610, 844, 885, 1012, 1160, 1399, 1558):
    stage.frame_set(f)
    bpy.context.view_layer.update()
    actor = obj.parent.evaluated_get(bpy.context.evaluated_depsgraph_get())
    for mark, (side, joint, pos, err) in rows[str(f)]["lock"].items():
        if joint != "人指":
            continue
        tip = actor.pose.bones["人指先" + (".L" if side == 1 else ".R")]
        uv = world_to_camera_view(stage, stage.camera, actor.matrix_world @ tip.head)
        actual = (2560 * uv.x, 1440 * (1 - uv.y))
        largest = max(largest, math.dist(actual, pos))
require(largest < 1.5, ("Baked fingertip miss in pixels", largest))
bpy.context.window.scene = edit
edit.frame_set(2580)
bpy.context.view_layer.update()
mouse = strips[11].transform
require(math.dist((1280 + mouse.offset_x, 720 - mouse.offset_y), (1333, 693)) <= 1, "Baked high-five")
print(
    "Blender verified: 11 channels, linked files, packed maps, high-five, max sampled index-fingertip error",
    round(largest, 4),
    "px",
)
