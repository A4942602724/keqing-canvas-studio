# SPDX-License-Identifier: GPL-3.0-or-later
"""Make guide images locally from the demo render. Nothing is written into the index or uploaded."""

from pathlib import Path
import os
import sys
import math
from PIL import Image, ImageDraw, ImageFont
from legends import font, label as caption_for

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "Build" / "demo"
os.environ["CANVAS_BUILD"] = str(DEMO)
sys.path.insert(0, str(ROOT / "Source"))
from composite import Shot

paper = "#e9f0f3"
accent = "#ffcb83"
night = "#142236"
line = "#78ddd2"
label = font(22)
small = ImageFont.load_default(size=17)

folder = DEMO / "Guide"


def write(name, im):
    file = folder / (name + ".jpg")
    im.convert("RGB").save(file, quality=94, subsampling=0, optimize=True)
    print(file.name, im.size)


def shot_frame(f):
    return Image.fromarray(demo.merge(f)[:, :, ::-1].copy())


def crop(img, center, span, size):
    w, h = size
    x, y = center
    sw = round(span)
    sh = round(span * h / w)
    a = max(0, min(img.width - sw, round(x - sw * 0.5)))
    b = max(0, min(img.height - sh, round(y - sh * 0.5)))
    return img.crop((a, b, a + sw, b + sh)).resize(size, Image.Resampling.LANCZOS)


def grid(name, cols, movies, dims, make):
    pad, gap, under = 19, 14, 51
    w, h = dims
    n = math.ceil(len(movies) / cols)
    out = Image.new(
        "RGB", (2 * pad + cols * w + (cols - 1) * gap, pad + n * (h + under + gap) - gap), night
    )
    d = ImageDraw.Draw(out)
    for i, (f, caption) in enumerate(movies):
        x = pad + (i % cols) * (w + gap)
        y = pad + (i // cols) * (h + under + gap)
        tile = make(f, w, h)
        out.paste(tile, (x, y))
        d.text((x + 1, y + h + 21), f"F{f:04d}", fill=accent, font=small, anchor="lm")
        d.text((x + 79, y + h + 20), caption_for(caption), fill=paper, font=label, anchor="lm")
    write(name, out)


def scenes():
    grid(
        "scene",
        2,
        [(83, "Harbor"), (318, "A little help?"), (1399, "Drawing together"), (2654, "One last pose")],
        (768, 432),
        lambda f, w, h: shot_frame(f).resize((w, h), Image.Resampling.LANCZOS),
    )


def expressions():
    def tile(f, w, h):
        data = demo.data[str(f)]
        x, y = data["face"]
        p = data["root"][2]
        a = demo.fg(f)
        layer = Image.fromarray(a[:, :, [2, 1, 0, 3]].copy())
        bg = Image.new("RGB", layer.size, "#a4c6d3")
        bg.paste(layer, (0, 0), layer)
        return crop(bg, (x, y - 0.022 * p), p * 0.407, (w, h))

    grid(
        "acting",
        4,
        [(354, "Waiting"), (382, "Click"), (400, "A brave smile"), (431, "Release")],
        (380, 355),
        tile,
    )


def contacts():
    def tile(f, w, h):
        data = demo.data[str(f)]
        target = next(v[2] for k, v in data["lock"].items() if k in ("ink", "tap", "palm"))
        return crop(shot_frame(f), target, 457 if f != 1399 else 395, (w, h))

    grid(
        "hand",
        4,
        [(561, "New canvas"), (885, "Violet"), (1399, "Index finger"), (2580, "High five")],
        (380, 334),
        tile,
    )


def rig():
    def tile(f, w, h):
        data = demo.data[str(f)]
        x, y = data["face"]
        a = demo.fg(f)
        layer = Image.fromarray(a[:, :, [2, 1, 0, 3]].copy())
        img = Image.new("RGB", layer.size, "#a5bac6")
        img.paste(layer, (0, 0), layer)
        d = ImageDraw.Draw(img)
        side = "1" if f == 561 else "-1"
        arm = data["arms"][side]
        path = [arm[k] for k in ("S", "E", "W", "P", "人指")]
        path = [tuple(p) for p in path]
        d.line(path, fill=night, width=8, joint="curve")
        d.line(path, fill=line, width=4, joint="curve")
        for i, (u, v) in enumerate(path):
            r = 13 if i in (0, 1, 2, 4) else 8
            d.ellipse(
                (u - r, v - r, u + r, v + r),
                accent if i == (3 if f == 2580 else 4) else line,
                outline=night,
                width=4,
            )
        # fit both face and wrist, without creating a second camera
        pts = path + [(x, y - 197), (x, y + 190)]
        left = min(a[0] for a in pts)
        right = max(a[0] for a in pts)
        top = min(a[1] for a in pts)
        bottom = max(a[1] for a in pts)
        return crop(
            img,
            ((left + right) / 2, (top + bottom) / 2),
            max(right - left + 272, (bottom - top + 105) * w / h),
            (w, h),
        )

    grid("rig", 3, [(561, "Reach / L"), (1399, "Draw / R"), (2580, "Palm / R")], (496, 449), tile)


if __name__ == "__main__":
    folder.mkdir(exist_ok=True, parents=True)
    demo = Shot(DEMO / "Render" / "Blocking.json", DEMO / "Render" / "Actor", 2560)
    tasks = {"scene": scenes, "acting": expressions, "hand": contacts, "rig": rig}
    for task in sys.argv[1:] or list(tasks):
        tasks[task]()
