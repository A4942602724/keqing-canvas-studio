# SPDX-License-Identifier: GPL-3.0-or-later
"""Check the real 2K render, all referenced sequence files, drawing contacts and audio."""

from pathlib import Path
import json
import math
import subprocess
import sys
import wave
from PIL import Image
import numpy as np

F = 2670
SIZE = (2560, 1440)
SECTIONS = ("Plate", "Shade", "Actor", "Rail", "Pointer")
CONTACTS = {
    164: ("restore", 2457, 24),
    488: ("tap", 565, 451),
    494: ("tap", 565, 451),
    528: ("tap", 482, 421),
    561: ("tap", 416, 92),
    610: ("tap", 1572, 313),
    844: ("tap", 231, 252),
    885: ("tap", 95, 834),
    2580: ("palm", 1333, 693),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def check_contacts(poses):
    require(set(poses) == {str(f) for f in range(1, F + 1)}, "Expected 2670 poses")
    errors = []
    for f, (mark, x, y) in CONTACTS.items():
        q = poses[str(f)]
        hand, joint, goal, miss = q["lock"][mark]
        errors.append(math.dist(q["arms"][str(hand)][joint], (x, y)))
    writing = [r["penmiss"] for r in poses.values() if "ink" in r["lock"]]
    require(len(writing) > 400 and max(writing) < 1.0, "Pen error exceeds one reference pixel")
    require(max(errors) < 1.0, "Contact miss exceeds one reference pixel")
    print("Projected controls: maximum error (px)", round(max(errors), 4), "pen", round(max(writing), 4))


def check_png(file, size, mode):
    with Image.open(file) as im:
        require(
            im.size == size and im.mode == mode, f"{file.name}: {im.mode} {im.size} != {mode} {size}"
        )
        im.verify()


def check_layers(out):
    table = read(out / "Playback" / "Edit.json")
    require(table["fps"] == 30 and tuple(table["image"]) == SIZE, "Incorrect playback dimensions")
    sizes = [SIZE, SIZE, SIZE, (SIZE[0], table["lower"]), (table["cursor"], table["cursor"])]
    rows = table["frames"]
    require(set(rows) == {str(i) for i in range(1, F + 1)}, "Incomplete Edit.json")
    for i, section in enumerate(SECTIONS):
        names = {row[i] for row in rows.values()}
        for name in names:
            require(name == Path(name).name and name.endswith(".png"), "Unexpected file name in edit")
            check_png(out / "Playback" / section / name, sizes[i], "RGB" if i == 0 else "RGBA")
        print(section, len(names), "unique images")
    for f in (1, 164, 228, 318, 402, 561, 1012, 1399, 2319, 2580, 2654):
        p = out / "Playback" / "Actor" / rows[str(f)][2]
        with Image.open(p) as im:
            lo, hi = im.getchannel("A").getextrema()
            require(lo == 0 and hi > 240, f"Unexpected actor transparency at {f}")
    x, y = rows["2580"][5:7]
    require(math.dist((1280 + x, 720 - y), (1333, 693)) <= 1, "Cursor missed the palm")


def check_audio(out):
    stems = sorted((out / "Audio").glob("Bus_0?_*.wav"))
    require(len(stems) == 5, "Expected five audio stems")
    mix = np.zeros((F * 1600, 2), dtype=np.int32)
    for file in stems + [out / "Audio" / "PreviewMix.wav"]:
        with wave.open(str(file), "rb") as audio:
            require(
                (audio.getframerate(), audio.getnchannels(), audio.getsampwidth(), audio.getnframes())
                == (48000, 2, 2, F * 1600),
                file.name,
            )
            samples = np.frombuffer(audio.readframes(F * 1600), dtype="<i2").reshape((-1, 2))
            if file.name == "PreviewMix.wav":
                require(np.array_equal(mix, samples), "Five stems do not sum to the reference mix")
                require(0 < np.max(np.abs(mix)) < 32767, "Unexpected mix peak")
            else:
                mix += samples
                if "Voice" in file.name and out.parent.name == "demo":
                    require(not samples.any(), "A public example must not contain a voice recording")
    print("Audio: five stems plus mix, 48 kHz, 89 seconds")


def check_movie(movie):
    raw = subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(movie)])
    v, a = json.loads(raw)["streams"]
    require(
        v["codec_name"] == "h264" and v["pix_fmt"] == "yuv420p" and v["color_space"] == "bt709",
        "Expected H.264 / BT.709",
    )
    require(
        (v["width"], v["height"]) == SIZE and v["r_frame_rate"] == "30/1" and int(v["nb_frames"]) == F,
        "Video timing or size",
    )
    require(
        a["codec_name"] == "aac" and a["sample_rate"] == "48000" and a["channels"] == 2, "Audio format"
    )
    require(all(abs(float(s["duration"]) - 89) < 0.003 for s in [v, a]), "Stream duration")
    print("Movie: 2560 x 1440, 2670 frames, H.264/AAC")


if __name__ == "__main__":
    out = Path(sys.argv[1]).resolve()
    check_contacts(read(out / "Blocking.json"))
    check_audio(out)
    check_movie(out / "Canvas.mp4")
    check_layers(out)
    print("Verified all referenced images, contact points, movie and sound")
