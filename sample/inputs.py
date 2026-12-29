# SPDX-License-Identifier: GPL-3.0-or-later
"""Check artist-supplied substitutions against the generated plate schema before use."""

import json
import shutil
from PIL import Image
import numpy as np
from scipy.io import wavfile

ART = {"Canvas.png", "Ink.json", "StrokeTimes.png", "Overlaps.npz"}
FIELDS = {"FaceDir.png", "Makeup.png", "EyeCrystal.png", "HairBrush.png"}
ASSETS = ART | {
    "Locked.png",
    "Desktop.png",
    "Title1480.png",
    "Title2560.png",
    "Studio.png",
    "Empty.png",
    "Create.png",
    "Hand.png",
    "Arrow.png",
    "Touch.wav",
    "Idle.npz",
}
ASSETS.update(f"Cursor_{key}.png" for key in "KVBYGR")
ASSETS.update(f"Task{state}.png" for state in ["Game", "Desk", "Clip", "Paint"])
for tool, keys in [("tool", "K"), ("pencil", "K"), ("brush", "KVBYGR"), ("hand", "KR")]:
    ASSETS.add(f"UI_{tool}.png")
    ASSETS.update(f"Tools_{tool}{k}.png" for k in keys)


def verify(src, dst):
    if src.suffix == ".png":
        with Image.open(src) as raw, Image.open(dst) as ref:
            if (
                raw.format != "PNG"
                or raw.mode != ref.mode
                or (src.name not in FIELDS and raw.size != ref.size)
            ):
                raise ValueError(f"{src.name}: expected PNG {ref.mode}, reference size {ref.size}")
            raw.verify()
    elif src.name == "Touch.wav":
        rate, data = wavfile.read(src, mmap=True)
        if (
            rate != 48000
            or data.ndim != 2
            or data.shape[1] != 2
            or data.dtype != np.int16
            or len(data) < rate * 12.47
        ):
            raise ValueError("Touch.wav needs stereo 48 kHz PCM16, at least 12.47 seconds")
    elif src.name == "Ink.json":
        ink = json.loads(src.read_text(encoding="utf-8-sig"))
        ref = json.loads(dst.read_text(encoding="utf8"))
        if ink["cues"] != ref["cues"] or ink["points"].keys() != ref["points"].keys():
            raise ValueError("Align Ink.json with sample/strokes.json before replacing artwork")
        for frame, (label, x, y) in ink["points"].items():
            if (
                ref["points"][frame][0] != label
                or not 378.84 <= x <= 1221.58
                or not 117.46 <= y <= 713.52
            ):
                raise ValueError(f"Invalid ink point at beat {frame}")
    elif src.name == "Idle.npz":
        with np.load(src, allow_pickle=False) as obs:
            p, m = obs["party"], obs["matte"]
            if not (
                p.ndim == 4
                and len(p) > 0
                and p.shape[1:] == (264, 152, 3)
                and p.dtype == np.uint8
                and m.shape == (264, 152)
                and m.dtype == np.uint8
            ):
                raise ValueError("Idle.npz requires a BGR 152 x 264 loop and a matte")
    elif src.name == "Overlaps.npz":
        with np.load(src, allow_pickle=False) as obs:
            n = len(obs["x"])
            for k, limit in [("x", 1248), ("y", 883), ("first", 2611), ("last", 2611)]:
                a = obs[k]
                if not (a.shape == (n,) and a.dtype.kind in "ui" and np.all((a >= 0) & (a < limit))):
                    raise ValueError("Invalid overlap coordinate or beat")
            if obs["bgr"].shape != (n, 3) or obs["bgr"].dtype != np.uint8:
                raise ValueError("Expected BGR colors")


def apply(local, work, art_only=False):
    if work.name != "local":
        raise ValueError("Local substitutions are restricted to the local build")
    supplied = {n for n in ART if (local / "Assets" / n).is_file()}
    if supplied and supplied != ART:
        raise ValueError(
            "Replace all four synchronized artwork files or none: " + ", ".join(sorted(ART))
        )
    planned = []
    for folder, allowed in [("Fields", FIELDS), ("Assets", ART | {"Touch.wav"} if art_only else ASSETS)]:
        for name in sorted(allowed):
            src = local / folder / name
            dst = work / folder / name
            if not src.is_file():
                continue
            verify(src, dst)
            planned.append((src, dst))
    for src, dst in planned:
        shutil.copyfile(src, dst)
    print("Local replacements checked:", len(planned))
