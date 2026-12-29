# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path
import os, subprocess, time, json, sys, hashlib, shutil

root = (
    Path(os.environ.get("CANVAS_BUILD", Path(__file__).resolve().parents[1] / "Build" / "demo"))
    / "Render"
)
root.mkdir(exist_ok=True, parents=True)
src = Path(sys.argv[1])
target = root / sys.argv[2]
audio = Path(sys.argv[3]) if len(sys.argv) > 3 else root / "Audio/PreviewMix.wav"
cmd = [
    "ffmpeg",
    "-hide_banner",
    "-v",
    "error",
    "-nostdin",
    "-y",
    "-i",
    str(src),
    "-i",
    str(audio),
    "-map",
    "0:v",
    "-map",
    "1:a",
    "-c:v",
    "copy",
    "-c:a",
    "aac",
    "-b:a",
    "256k",
    "-ar",
    "48000",
    "-map_metadata",
    "-1",
    "-metadata",
    "title=Canvas Studio",
    "-movflags",
    "+faststart",
    "-t",
    "89.000000",
    str(target),
]
subprocess.run(cmd, check=True)
j = json.loads(
    subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "stream=codec_name,width,height,nb_frames,r_frame_rate,pix_fmt,sample_rate,duration,color_space",
            "-of",
            "json",
            str(target),
        ]
    )
)
v, a = j["streams"]
print(v, a)
assert (
    int(v["nb_frames"]) == 2670
    and v["width"] in [2560, 1280, 1920]
    and v["height"] * 16 == v["width"] * 9
    and v["r_frame_rate"] == "30/1"
)
assert (
    abs(float(a["duration"]) - 89) < 0.003
    and a["sample_rate"] == "48000"
    and abs(float(v["duration"]) - 89) < 0.001
)
subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(target), "-f", "null", "-"], check=True)
print("Size", target.stat().st_size)
