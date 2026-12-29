# SPDX-License-Identifier: GPL-3.0-or-later
"""Render the saved 3D stage (including hand edits) to full, transparent PNG frames."""

import argparse
import os
from pathlib import Path
import struct
import sys
import time
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from devices import select_device


def ready(path, width, height):
    if not path.is_file() or path.stat().st_size < 512:
        return False
    with path.open("rb") as f:
        header = f.read(26)
        f.seek(-12, 2)
        return (
            header[:8] == b"\x89PNG\r\n\x1a\n"
            and header[16:26] == struct.pack(">IIBB", width, height, 8, 6)
            and f.read() == b"\x00\x00\x00\x00IEND\xaeB\x60\x82"
        )


def run():
    parser = argparse.ArgumentParser()
    parser.add_argument("--frames", required=True)
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--width", type=int, required=True)
    parser.add_argument("--spp", type=int, required=True)
    parser.add_argument("--device", default="AUTO")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    scene = bpy.context.scene
    if (
        not bpy.app.background
        or (scene.sequence_editor and scene.sequence_editor.strips)
        or not scene.camera
    ):
        raise ValueError("Select a background 3D stage, not the video edit")
    r = scene.render
    r.engine = "CYCLES"
    select_device(scene, args.device)
    scene.cycles.samples = args.spp
    r.resolution_x = args.width
    r.resolution_y = args.width * 9 // 16
    r.resolution_percentage = 100
    r.use_sequencer = False
    r.use_compositing = False
    r.use_border = False
    r.use_crop_to_border = False
    r.film_transparent = True
    r.image_settings.media_type = "IMAGE"
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGBA"
    r.image_settings.color_depth = "8"
    r.use_persistent_data = True
    r.use_stamp = False
    path = args.folder.resolve()
    path.mkdir(exist_ok=True, parents=True)
    start = time.perf_counter()
    frames = []
    for item in args.frames.split(","):
        nums = [int(q) for q in item.split("-")]
        frames.extend(range(nums[0], nums[-1] + 1))
    for i, f in enumerate(frames):
        dest = path / ("%04d.png" % f)
        if (
            args.resume
            and ready(dest, r.resolution_x, r.resolution_y)
            and dest.stat().st_mtime_ns >= (path.parent / "RenderSettings.json").stat().st_mtime_ns
        ):
            continue
        scene.frame_set(f)
        temp = dest.with_suffix(".partial.png")
        r.filepath = str(temp)
        bpy.ops.render.render(write_still=True)
        if not ready(temp, r.resolution_x, r.resolution_y):
            raise IOError(temp)
        os.replace(temp, dest)
        if not i % 25 or f == frames[-1]:
            print(
                "Rendered",
                i + 1,
                "/",
                len(frames),
                "frame",
                f,
                "elapsed",
                round(time.perf_counter() - start, 2),
                flush=True,
            )


if __name__ == "__main__":
    run()
