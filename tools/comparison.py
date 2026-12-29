# SPDX-License-Identifier: GPL-3.0-or-later
"""A compact, metadata-free visual comparison of four rendered passes."""

import json
from pathlib import Path
import sys
from PIL import Image, ImageDraw, ImageFont
from legends import font, label


def compare(folder, f):
    pose = json.loads((folder / "Blocking.json").read_text(encoding="utf8"))[str(f)]
    x, y = pose["face"]
    s = pose["root"][2]
    side = 396
    gap = 10
    pad = 22
    out = Image.new("RGB", (side * 4 + gap * 3 + pad * 2, side + 124), "#162034")
    d = ImageDraw.Draw(out)
    fp = font(21)
    sm = ImageFont.load_default(size=17)
    d.text((pad, 19), label("LIGHTING  /  FIXED POSE"), fill="#dae6fa", font=fp)
    d.text(
        (out.width - pad, 22),
        f"FRAME   {f:04d}      /      CYCLES",
        fill="#9ed3cf",
        anchor="ra",
        font=sm,
    )
    for i, (file, tag) in enumerate(
        zip(
            ("01-Base", "02-Night", "03-Day", "04-Line"),
            ("Albedo", "Harbor light", "Studio light", "Studio + ink"),
        )
    ):
        im = Image.open(folder / (file + ".png")).convert("RGBA")
        scale = im.width / 2560
        width = min(im.height, (s * 0.512) * scale)
        left = max(0, min(im.width - width, x * scale - width * 0.5))
        top = max(0, min(im.height - width, (y - s * 0.218) * scale))
        panel = im.crop(tuple(round(v) for v in (left, top, left + width, top + width))).resize(
            (side, side), Image.Resampling.LANCZOS
        )
        bg = Image.new("RGB", (side, side), "#93abbc" if i == 1 else "#dce8ec")
        bg.paste(panel, (0, 0), panel)
        off = pad + i * (side + gap)
        out.paste(bg, (off, 58))
        d.text((off, side + 78), f"{i + 1:02d}", fill="#efbb76", font=fp)
        d.text((off + 43, side + 78), label(tag), fill="#edf5ff", font=fp)
    out.save(folder / "Comparison.jpg", quality=94, subsampling=0, optimize=True)


if __name__ == "__main__":
    compare(Path(sys.argv[1]), int(sys.argv[2]))
