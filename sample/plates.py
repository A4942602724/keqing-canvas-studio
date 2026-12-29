# SPDX-License-Identifier: GPL-3.0-or-later
"""原创舞台《渡口》和画室。这里画的是虚构界面，不读取系统窗口或剪贴板。
All public plates are made of primitives. All placements are in final screen pixels.
"""

from functools import lru_cache
from math import sin, cos, pi
from pathlib import Path
import colorsys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 2560, 1440
COLORS = {"K": "#5994cb", "V": "#e06ede", "B": "#6eaee0", "Y": "#e0b46d", "G": "#a1e06e", "R": "#e0766e"}
ink = "#233342"
gold = "#f7cd82"
water = "#76cbca"
pale = "#e1edf2"


@lru_cache(None)
def font(size):
    return ImageFont.load_default(size=size)


def label(d, xy, s, sz=21, color=pale, anchor="lm"):
    d.text(xy, s, font=font(sz), fill=color, anchor=anchor)


def box(d, rect, col, r=10, stroke=None, w=1):
    d.rounded_rectangle(rect, r, fill=col, outline=stroke, width=w)


def dot(d, x, y, r, col, line=None, w=2):
    d.ellipse((x - r, y - r, x + r, y + r), fill=col, outline=line, width=w)


def line(d, pts, col, w=2):
    d.line(pts, fill=col, width=w, joint="curve")


def rgb(col):
    return tuple(bytes.fromhex(col.lstrip("#")))


def sky(w, h, steps):
    frac = [p[0] for p in steps]
    c = np.array([rgb(p[1]) for p in steps])
    y = np.linspace(0, 1, h)
    a = np.column_stack([np.interp(y, frac, z) for z in c.T])
    return Image.fromarray(np.repeat(np.rint(a).astype("uint8")[:, None, :], w, axis=1))


def sparkle(d, x, y, r, col):
    d.polygon(
        [
            (
                x + r * cos(j * pi / 4) * (0.24 if j % 2 else 1),
                y + r * sin(j * pi / 4) * (0.24 if j % 2 else 1),
            )
            for j in range(8)
        ],
        col,
    )


def logo(d, x, y, r, col):
    d.polygon(
        [
            (x - r * 0.84, y + r * 0.36),
            (x + r * 0.91, y - r * 0.88),
            (x + r * 0.22, y + r * 0.83),
            (x - r * 0.06, y + r * 0.21),
        ],
        col,
    )
    line(d, [(x - r * 0.52, y + r * 0.83), (x + r * 0.42, y - r * 0.29)], col, max(1, int(0.11 * r)))


def halo(a, x, y, r, col, alpha):
    size = int(2 * r) + 1
    q = np.linspace(-1, 1, size)
    mask = np.exp(-4.7 * (q[None, :] ** 2 + q[:, None] ** 2))
    m = Image.fromarray(np.uint8(255 * alpha * mask))
    a.paste(col, (x - r, y - r, x + r + 1, y + r + 1), m)


def port():
    """A raised wooden pier, with one fixed vanishing point during window resizing."""
    rng = np.random.default_rng(13)
    im = sky(
        W,
        H,
        [
            (0, "14254d"),
            (0.23, "4b6893"),
            (0.465, "efab89"),
            (0.52, "a96873"),
            (0.54, "374a70"),
            (1, "102842"),
        ],
    )
    d = ImageDraw.Draw(im)
    for x, y, k in rng.uniform(0, 1, (202, 3)):
        dot(d, int(x * W), int(y * 498), 0.4 + k * 1.3, "#f8d6aa" if k > 0.63 else "#9aaccf")
    for x, y, r in [
        (1728, 184, 10),
        (1420, 102, 6),
        (1064, 292, 9),
        (510, 151, 7),
        (1132, 148, 5),
        (2361, 276, 6),
    ]:
        sparkle(d, x, y, r, "#ffecce")
    halo(im, 696, 329, 357, "#ffd298", 0.56)
    dot(d, 696, 329, 120, "#ffdfaa")
    for idx, col in enumerate(("#926d85", "#635b7c", "#425476", "#334468")):
        low = 417 + 85 * idx
        pts = []
        for x in range(-20, W + 35, 10):
            t = x + 0.4 * idx * W
            y = (
                low
                + 65 * sin(t * 0.007)
                + 26 * cos(t * 0.016)
                + 13 * sin(t * 0.024)
                + rng.uniform(-3, 3)
            )
            pts.append((x, y))
        d.polygon(pts + [(W, 782), (0, 782)], col)
    for x, y, w in [
        (61, 274, 362),
        (333, 312, 192),
        (789, 354, 300),
        (1832, 309, 245),
        (1234, 466, 304),
        (688, 386, 182),
    ]:
        for j in range(3):
            line(d, [(x - j * 37, y + 8 * j), (x + w - j * 24, y + 8 * j)], "#dea595", 2 if j else 5)
    d.rectangle((0, 778, W, H), "#284864")
    for i in range(1820):
        x = int(rng.uniform(0, W))
        y = int(rng.uniform(782, H))
        n = int(rng.uniform(5, 128))
        bright = abs(x - 683 + rng.normal(0, 84)) < (y - 777) * 0.36 + 26
        line(
            d,
            [(x, y), (x + n, y)],
            rng.choice(
                ["#e7a374", "#bd8382", "#976c7e"] if bright else ["#315677", "#376083", "#243e5a"]
            ),
            int(rng.integers(1, 5)),
        )

    def house(x, y, w, h, shade, roof, lit):
        top = y - h
        d.rectangle((x - w / 2, top, x + w / 2, y), shade)
        for j in range(int(w / 48)):
            u = x - w / 2 + 25 + 48 * j
            if rng.random() > 0.2:
                d.rectangle((u - 9, top + 19, u + 11, top + 45), lit)
                line(d, [(u, top + 19), (u, top + 45)], shade, 3)
                line(d, [(u - 10, top + 35), (u + 11, top + 35)], shade, 2)
        a, b = x - w * 0.68, x + w * 0.68
        d.polygon(
            [
                (a, top - 20),
                (x - w * 0.42, top - 23),
                (x, top - 67),
                (x + w * 0.42, top - 23),
                (b, top - 20),
                (b - 26, top + 5),
                (a + 25, top + 5),
            ],
            roof,
        )
        line(
            d,
            [
                (a, top - 23),
                (a + 19, top - 17),
                (x - w * 0.42, top - 23),
                (x, top - 67),
                (x + w * 0.42, top - 23),
                (b - 19, top - 17),
                (b, top - 23),
            ],
            "#6180a0",
            4,
        )
        line(d, [(a + 23, top + 6), (b - 23, top + 6)], "#ae766b", 3)

    for x in range(27, W + 95, 131):
        h = int(rng.integers(79, 152))
        y = int(rng.integers(726, 789))
        house(x, y, 145, h, "#304366", "#223655", "#e7926e")
    for x, y, w, h in [
        (387, 782, 362, 264),
        (410, 523, 237, 167),
        (409, 377, 158, 119),
        (1790, 774, 350, 249),
        (2320, 838, 414, 374),
        (38, 888, 292, 305),
        (844, 787, 201, 124),
        (1417, 790, 209, 150),
    ]:
        house(x, y, w, h, "#20334f", "#132a48", "#ffc686")
    for k in [0, 1]:
        a = 1484 if k else 244
        for j in range(6):
            x = a + j * 186
            line(d, [(x, 780), (x + 10, 974)], "#152c47", 16)
        line(d, [(a - 7, 855), (a + 936, 855)], "#162f4d", 33)
        line(d, [(a - 7, 837), (a + 936, 837)], "#637894", 6)
    # Projective spacing is tighter at the far end of the pier.
    vx = 1220

    def pier(t, side=1):
        return (vx + side * (200 + 1400 * t), 789 + 685 * t)

    for side in [-1, 1]:
        for z in np.linspace(0, 1, 14) ** 2:
            x, y = pier(z, side)
            s = 1 + z * 3
            d.rectangle((x - 7 * s, y - 65 * s, x + 7 * s, y + 95 * s), "#1e3047")
            d.rectangle((x - 8 * s, y - 68 * s, x + 8 * s, y - 62 * s), "#be8865")
        line(
            d,
            [(x, y - 52 * (1 + 3 * t)) for t, (x, y) in [(t, pier(t, side)) for t in (0, 1)]],
            "#1c2e48",
            17,
        )
        line(
            d,
            [(pier(t, side)[0], pier(t, side)[1] - 52 * (1 + t * 3) - 8) for t in (0, 1)],
            "#bf8869",
            4,
        )
    d.polygon([pier(t, s) for t, s in [(0, -1), (0, 1), (1, 1), (1, -1)]], "#40516b")
    for j, t in enumerate(np.linspace(0, 1, 25) ** 2):
        l, r = pier(t, -1), pier(t)
        line(d, [l, r], "#263856", 2 + int(4 * t))
        line(d, [(l[0], l[1] + 4), (r[0], r[1] + 4)], "#627088", 1 + int(3 * t))
        for side in [-1, 1]:
            x = vx + side * (r[0] - vx) * (0.17 if j % 2 else 0.63)
            t2 = ((j + 1) / 24) ** 2
            line(
                d,
                [(x, l[1]), (vx + (x - vx) * (pier(t2)[0] - vx) / (r[0] - vx), pier(t2)[1])],
                "#293c59",
                2,
            )
    for x, z, h in [(192, 1116, 770), (2280, 1169, 972), (875, 861, 616), (1863, 911, 597)]:
        d.rectangle((x - 21, z - h, x + 21, z), "#172542")
        d.rectangle((x - 24, z - h - 12, x + 24, z - h + 7), "#935b52")
        d.rectangle((x - 31, z - 72, x + 31, z), "#142339")

    def lantern(x, y, r, top):
        line(d, [(x, top), (x, y - r)], "#291e36", 3)
        halo(im, x, y, r * 4, "#ff9861", 0.52)
        box(
            d,
            (x - r, y - int(r * 1.35), x + r, y + int(r * 1.35)),
            "#ff9b52",
            max(5, int(r * 0.81)),
            "#af5844",
            3,
        )
        d.ellipse((x - 0.7 * r, y - 1.31 * r, x + 0.7 * r, y + 1.31 * r), "#ffd889")
        for s in (-1, 1):
            box(d, (x - r * 0.58, y + s * r * 1.3 - 5, x + r * 0.58, y + s * r * 1.3 + 5), "#703638", 3)
        line(d, [(x, y + r * 1.55), (x, y + r * 2.45)], "#f19b58", 3)

    for u, v, dy in [(192, 875, 70), (875, 1863, 130), (1863, 2280, 122), (2280, 2776, 65)]:

        def height(x):
            return int(166 + dy * (1 - ((2 * x - u - v) / (v - u)) ** 2))

        line(d, [(x, height(x)) for x in range(u, v + 1, 2)], "#312943", 4)
        for x in range(u + 67, v, 151):
            lantern(x, height(x) + 62, 21, height(x))
    for x, y, r in [(1026, 416, 28), (2105, 339, 32), (1789, 528, 26), (2241, 374, 30)]:
        lantern(x, y, r, 225)
    # Fictional HUD; no account, server, system time or existing product branding.
    dot(d, 154, 148, 107, "#1c304e", "#d7c9a6", 3)
    dot(d, 154, 148, 89, None, "#546d86")
    for j in range(12):
        t = j * pi / 6
        line(
            d, [(154 + 91 * cos(t), 148 + 91 * sin(t)), (154 + 98 * cos(t), 148 + 98 * sin(t))], gold, 3
        )
    label(d, (154, 85), "N", 18, gold, "mm")
    d.polygon([(144, 104), (135, 168), (185, 191), (159, 139)], "#f9d78c")
    label(d, (301, 125), "L A N T E R N    B A Y", 26)
    label(d, (301, 171), "Cross the wooden pier", 21, "#e4cdb7")
    for j in range(4):
        x = 2203 + 83 * j
        dot(d, x, 78, 26, "#29435c", "#aec6d4")
        sparkle(d, x, 78, 18, water if j == 1 else gold)
    for j, c in enumerate(["#dca285", "#76b9c1", "#b186a5"]):
        y = 624 + 103 * j
        dot(d, 2420, y, 39, "#212f4d", c, 4)
        sparkle(d, 2420, y, 23, c)
        label(d, (2494, y), str(j + 1), 24, anchor="mm")
    box(d, (987, 1312, 1510, 1342), "#172d46", 14)
    box(d, (1010, 1323, 1486, 1331), "#88ebbe", 5)
    return im


def title(w):
    a = Image.new("RGB", (w, 48), "#fafafa")
    d = ImageDraw.Draw(a)
    dot(d, 24, 24, 15, ink)
    sparkle(d, 24, 24, 11, "#fcb463")
    label(d, (49, 23), "Lantern Bay", 20, ink)
    x = w - 170
    line(d, [(x - 10, 24), (x + 10, 24)], ink)
    d.rectangle((w - 113, 15, w - 95, 32), outline=ink, width=2)
    if w > 1500:
        line(d, [(w - 109, 11), (w - 91, 11), (w - 91, 29)], ink)
    for sg in [-1, 1]:
        line(d, [(w - 34 - 9, 24 - 9 * sg), (w - 34 + 9, 24 + 9 * sg)], ink)
    return a


def desktop():
    a = sky(W, H, [(0, "17365b"), (0.53, "346591"), (1, "5da995")])
    d = ImageDraw.Draw(a)
    halo(a, 1790, 375, 680, "#dcac8d", 0.51)
    dot(d, 1790, 375, 222, "#ffdca0")
    for j, c in enumerate(("#689ba7", "#477e9e", "#345c86", "#233e6a", "#16274d")):
        pts = [
            (x, 566 + 142 * j + sin(0.0026 * x + j * 0.58) * 174 + sin(0.0054 * x) * 36 - 0.067 * x)
            for x in range(0, W + 1, 4)
        ]
        d.polygon(pts + [(W, H), (0, H)], c)
        line(d, pts, "#84c8ba" if j < 3 else "#5585a0", 4)
        line(d, [(x, y + 18) for x, y in pts], "#74aaae" if j == 1 else c, 2)
    for x, y, w in [(1393, 229, 35), (1534, 171, 49), (1488, 286, 19), (2007, 330, 33)]:
        line(
            d,
            [(x - w, y - 13), (x - w * 0.55, y - 14), (x, y), (x + w * 0.55, y - 12), (x + w, y - 8)],
            "#fff3dc",
            5,
        )
    for x, y, name, col, typ in [
        (105, 118, "Files", "#deb260", "folder"),
        (105, 286, "Notes", "#a8d1d0", "note"),
        (105, 454, "Photos", "#ffb397", "note"),
        (105, 622, "Gallery", "#aaacf2", "folder"),
        (258, 118, "Archive", "#ecb474", "folder"),
        (258, 286, "Sketch", "#5fcbcb", "note"),
        (565, 451, "Paper Studio", "#f4e6cc", "paper"),
    ]:
        if typ == "folder":
            box(d, (x - 34, y - 33, x - 7, y + 1), col, 6)
            box(d, (x - 35, y - 25, x + 35, y + 26), col, 7)
            box(d, (x - 35, y - 12, x + 35, y + 27), "#ffe1a2", 7)
        else:
            box(d, (x - 34, y - 34, x + 34, y + 34), col, 16)
            if typ == "paper":
                logo(d, x, y, 28, "#345a76")
            else:
                for j in range(3):
                    line(d, [(x - 18, y + j * 11 - 11), (x + 18 - j * 3, y + j * 11 - 11)], ink, 3)
        label(d, (x + 1, y + 54), name, 20, "#16274d", "mm")
        label(d, (x, y + 53), name, 20, "#ffffff", "mm")
    return a


def task(state):
    a = Image.new("RGB", (W, 72), "#dce6ed")
    d = ImageDraw.Draw(a)
    line(d, [(0, 0), (W, 0)], "#eef3fc")
    logo(d, 793, 36, 25, "#255277")
    box(d, (846, 12, 1107, 60), "#eff5fc", 24, "#c4d4de")
    dot(d, 874, 34, 9, None, ink, 3)
    line(d, [(881, 41), (889, 49)], ink, 3)
    label(d, (907, 36), "Search", 19, "#4a5b63")
    for j, col in enumerate(
        [
            "#213f6b",
            "#d7a45b",
            "#6a6ea4",
            "#2a9f9f",
            "#132e51",
            "#4578ae",
            "#24767a",
            "#475987",
            "#c07787",
            "#e79656",
        ]
    ):
        x = 1162 + j * 68
        if j == {"Game": 4, "Desk": -1, "Clip": 6, "Paint": 7}[state]:
            box(d, (x - 29, 5, x + 29, 67), "#f7fcff", 9)
            line(d, [(x - 10, 65), (x + 10, 65)], "#218eac", 4)
        box(d, (x - 18, 18, x + 18, 54), col, 9)
        if j in (6, 7):
            logo(d, x, 36, 14, "#fdf7df")
        elif j % 2:
            sparkle(d, x, 36, 12, "#fff4cc")
        else:
            dot(d, x, 36, 9, None, "#dbeeff", 3)
    for j, h in enumerate([3, 6, 9, 12]):
        line(d, [(2372 + j * 6, 43), (2372 + j * 6, 43 - h)], ink, 4)
    box(d, (2419, 29, 2453, 44), None, 4, ink, 2)
    d.rectangle((2423, 33, 2446, 40), ink)
    dot(d, 2504, 36, 14, None, ink, 2)
    line(d, [(2504, 25), (2504, 36), (2510, 39)], ink, 3)
    return a


def studio():
    a = Image.new("RGB", (1690, 873), "#f0f2f2")
    d = ImageDraw.Draw(a)
    d.rectangle((0, 0, 115, 873), "#23364a")
    logo(d, 56, 55, 31, gold)
    box(d, (8, 129, 108, 236), "#35546a", 17)
    logo(d, 58, 171, 23, "#b6e7db")
    label(d, (58, 212), "Draw", 19, pale, "mm")
    for j, c in enumerate(["#85cac6", "#c9d4dd", "#f0c99a"]):
        dot(d, 58, 296 + j * 109, 14, None, c, 4)
    label(d, (184, 77), "Paper Studio", 33, ink)
    label(d, (1478, 75), "Workspace", 21, "#5b778a")
    box(d, (181, 166, 1623, 746), "#152c46", 26)
    for x, y, r in [(1139, 476, 236), (1301, 443, 182), (1493, 327, 45), (879, 542, 78)]:
        dot(d, x, y, r, None, "#335875", 3)
    dot(d, 1281, 442, 157, "#456577")
    logo(d, 1278, 442, 126, "#ffe2a8")
    for x, y, r in [(905, 339, 23), (1061, 605, 30), (1478, 296, 28), (1487, 564, 13)]:
        sparkle(d, x, y, r, water)
    label(d, (270, 306), "SHARED CANVAS", 25, water)
    label(d, (266, 423), "Draw together.", 71, "#fff4df")
    label(d, (270, 515), "A place for small ideas.", 32, pale)
    label(d, (183, 805), "Local workspace", 21, "#728598")
    return a


def paper_ui(active="empty"):
    a = Image.new("RGB", (2560, 1368), "#292e35")
    d = ImageDraw.Draw(a)
    d.rectangle((0, 0, 2560, 104), "#383838")
    logo(d, 24, 19, 14, gold)
    label(d, (47, 19), "Paper Studio", 18)
    for x, t in [
        (16, "File"),
        (80, "Edit"),
        (146, "View"),
        (214, "Canvas"),
        (304, "Layer"),
        (382, "Selection"),
        (497, "Filter"),
        (576, "Window"),
        (695, "Help"),
    ]:
        label(d, (x, 52), t, 18, "#e4e6e9")
    for j in range(19):
        x = 416 + j * 54
        y = 89
        if j in (0, 2, 3):
            d.rectangle((x - 9, y - 12, x + 8, y + 10), outline=pale, width=2)
            line(d, [(x - 4, y - 2), (x + 4, y - 2)], pale)
            if j == 0:
                line(d, [(x, y - 7), (x, y + 3)], pale)
        elif j % 3 == 1:
            line(d, [(x + 8, y + 6), (x - 5, y + 6), (x - 5, y - 7), (x + 6, y - 7)], "#b3b9bf", 3)
        else:
            dot(d, x, y, 8, None, "#b3b9bf", 3)
    line(d, [(0, 105), (2560, 105)], "#202428", 2)
    for x in (0, 2019):
        d.rectangle((x, 106, 348 if x == 0 else 2559, 1368), "#3a3e45")
    for y, t in [(106, "Navigator"), (459, "History"), (775, "Layers")]:
        box(d, (2141, y, 2519, y + 28), "#242930", 3)
        label(d, (2155, y + 13), t, 17)
    for j, t in enumerate(["Pan", "Rotate", "Zoom", "Scale", "Tone", "Grid", "Rulers"]):
        y = 142 + j * 90
        box(d, (2029, y, 2121, y + 69), "#303642", 7)
        label(d, (2075, y + 34), t, 17, "#c8d6e4", "mm")
    for y in [416, 439, 813, 855]:
        line(d, [(2150, y), (2494, y)], "#6e7782", 2)
        dot(d, 2208 if y != 416 else 2304, y, 5, "#bbc6d2")
    label(d, (2158, 519), "Undo history", 18, "#949da8")
    label(d, (2158, 836), "Normal                     100%", 18)
    for j in range(3):
        box(d, (2154, 902 + 78 * j, 2510, 970 + 78 * j), "#435d79" if j == 0 else "#31343a", 3)
        box(d, (2166, 930 + 78 * j, 2203, 954 + 78 * j), "#ffffff" if j != 1 else "#7c8491", 2)
        label(d, (2229, 939 + 78 * j), ["Line art", "Reference", "Paper"][j], 18)
    if active == "empty":
        logo(d, 1190, 660, 96, "#454b54")
        label(d, (1190, 810), "Create a drawing", 29, "#657383", "mm")
        d.rectangle((0, 106, 348, 1368), "#363941")
        return a
    box(d, (350, 111, 499, 137), "#535967", 2)
    label(d, (365, 124), "Drawing 02" + (" *" if active != "tool" else ""), 16)
    d.rectangle((350, 138, 2009, 161), "#3c424a")
    d.rectangle((350, 162, 369, 1236), "#42464d")
    for t in range(163):
        x = 375 + t * 10
        line(d, [(x, 161), (x, 151 if t % 10 == 0 else 157)], "#949da3", 1)
        if t % 10 == 0:
            label(d, (x + 4, 146), str(t * 10), 12, "#acb9c4")
        if t < 108:
            line(d, [(370, 162 + t * 10), (358 if t % 10 == 0 else 365, 162 + t * 10)], "#929ba2", 1)
    d.rectangle((353, 1237, 2010, 1270), "#383c42")
    line(d, [(556, 1251), (1966, 1251)], "#535d68", 9)
    line(d, [(950, 1251), (1391, 1251)], "#808b99", 8)
    label(d, (380, 1315), "Animation timeline", 18, "#9ca8b5")
    for j in range(38):
        x = 628 + j * 36
        line(d, [(x, 1291), (x, 1358)], "#3d4856", 2)
        if j % 4 == 0:
            label(d, (x + 6, 1309), str(j + 1), 14, "#748697")
    return a


def create_dialog():
    a = Image.new("RGB", (750, 864), "#414650")
    d = ImageDraw.Draw(a)
    d.rectangle((0, 0, 750, 37), "#272e37")
    label(d, (16, 19), "New drawing", 18)
    box(d, (607, 51, 725, 89), "#486b89", 16, "#9fdacb", 2)
    label(d, (665, 70), "Create", 19, "#ffffff", "mm")
    box(d, (607, 104, 725, 142), None, 16, "#838b96")
    label(d, (665, 123), "Cancel", 18, pale, "mm")
    label(d, (40, 72), "Canvas settings", 25)
    for i, (k, v) in enumerate(
        [
            ("Document", "Drawing 02"),
            ("Preset", "Illustration"),
            ("Width", "1684  px"),
            ("Height", "1191  px"),
            ("Resolution", "144  dpi"),
            ("Color", "RGB"),
        ]
    ):
        y = 150 + i * 61
        label(d, (57, y), k, 19)
        box(d, (216, y - 18, 551, y + 18), "#313742", 5, "#657383")
        label(d, (232, y), v, 19)
    box(d, (38, 512, 568, 816), "#292f38", 6)
    box(d, (147, 551, 459, 772), "#f9fcff", 3)
    return a


def toolbar(tool, key):
    a = Image.new("RGB", (349, 1262), "#3a3e45")
    d = ImageDraw.Draw(a)
    d.rectangle((0, 0, 63, 1262), "#2b3038")
    pretty = {"brush": "Brush", "pencil": "Pencil", "tool": "Ink", "hand": "Hand"}
    for i in range(18):
        x = 32
        y = 45 + 44.5 * i
        c = "#d2dce2"
        if (tool == "hand" and i == 1) or (tool in ("pencil", "brush") and i == 7):
            box(d, (6, y - 20, 56, y + 20), "#507697", 5)
        if i == 1:
            dot(d, x, y + 3, 9, c)
            for j in range(4):
                line(d, [(x - 7 + j * 5, y), (x - 7 + j * 5, y - 10 - 2 * (j % 2))], c, 4)
        elif i % 3 == 1:
            line(d, [(x - 9, y + 9), (x + 8, y - 8)], c, 6)
            dot(d, x - 11, y + 11, 3, gold)
        elif i % 3 == 2:
            box(d, (x - 10, y - 10, x + 10, y + 10), None, 2, c, 2)
        else:
            dot(d, x, y, 9, None, c)
            line(d, [(x + 7, y + 8), (x + 12, y + 13)], c, 3)
    box(d, (66, 3, 339, 36), "#242930", 4)
    label(d, (81, 19), pretty[tool] + "  /  Presets", 17)
    for i, t in enumerate(("Draft", "Line pen", "Fine point", "Wash", "Airbrush")):
        y = 96 + 55 * i
        active = (tool == "brush" and i == 1) or (tool == "pencil" and i == 0)
        box(d, (68, y - 25, 339, y + 25), "#567395" if active else "#323740", 4)
        label(d, (87, y), t, 18)
        line(d, [(210 + k, y + 7 * sin(k * 0.067 + i)) for k in range(100)], "#e9f1f7", 2 + i % 3)
    for y, n in [(385, "Size"), (458, "Opacity")]:
        label(d, (82, y), n, 17)
        line(d, [(80, y + 25), (318, y + 25)], "#7f8d9b", 3)
        dot(d, 116 if n == "Size" else 316, y + 25, 6, pale)
    cx, cy = 207, 664
    q = np.arange(-139, 140)
    rr = np.hypot(q[:, None], q[None, :])
    hue = (np.degrees(np.arctan2(q[:, None], q[None, :])) + 151) % 360
    table = np.uint8(np.array([colorsys.hsv_to_rgb(i / 720, 0.76, 0.96) for i in range(720)]) * 255)
    wheel = Image.fromarray(table[np.minimum(719, (hue * 2).astype(int))])
    a.paste(
        wheel,
        (cx - 139, cy - 139),
        Image.fromarray(np.uint8(255 * np.clip(np.minimum(139 - rr, rr - 118), 0, 1))),
    )
    h, s, v = colorsys.rgb_to_hsv(*(q / 255 for q in rgb(COLORS[key])))
    ang = (h * 360 - 151) * pi / 180
    x, y = cx + 129 * cos(ang), cy + 129 * sin(ang)
    dot(d, x, y, 8, None, ink, 4)
    dot(d, x, y, 8, None, "#ffffff", 2)
    full = np.array(colorsys.hsv_to_rgb(h, 1, 1))
    t = np.linspace(0, 1, 160)
    grad = (1 - t[:, None, None]) * (1 + t[None, :, None] * (full - 1))
    a.paste(Image.fromarray(np.uint8(255 * grad)), (cx - 80, cy - 80))
    dot(d, cx - 80 + 159 * s, cy - 80 + 159 * (1 - v), 6, None, "#ffffff")
    box(d, (83, 824, 132, 859), COLORS[key], 5, pale, 2)
    label(d, (153, 840), COLORS[key].upper(), 17)
    for j, c in enumerate(["#dfccc0", "#f7c676", "#db7a89", "#be9fd5", "#95cee2", "#9acc9b"]):
        box(d, (79 + j * 43, 900, 116 + j * 43, 937), c, 4)
    for j, t in enumerate(("Brush tip", "Texture", "Stabilization")):
        y = 984 + j * 58
        line(d, [(70, y + 27), (336, y + 27)], "#282e35")
        label(d, (85, y), t, 18)
        dot(d, 310, y, 6, "#a5b9cd")
    return a


def cursors(dest):
    a = Image.new("RGBA", (240, 368))
    d = ImageDraw.Draw(a)
    pts = [(10, 11), (10, 291), (75, 228), (132, 352), (181, 329), (125, 211), (222, 211), (10, 11)]
    d.polygon(pts, "white")
    line(d, pts, "#182435", 14)
    a.save(dest / "Arrow.png")
    a = Image.new("RGBA", (360, 360))
    d = ImageDraw.Draw(a)

    def hand(col, stroke):
        for x, y in [(88, 92), (152, 53), (210, 68), (265, 112)]:
            line(d, [(x, 207), (x, y)], col, stroke)
            dot(d, x, y, stroke // 2, col)
        line(d, [(148, 275), (36, 169)], col, stroke)
        dot(d, 36, 169, stroke // 2, col)
        box(
            d,
            (
                59 - (stroke - 46) / 2,
                149 - (stroke - 46) / 2,
                291 + (stroke - 46) / 2,
                310 + (stroke - 46) / 2,
            ),
            col,
            67,
        )
        box(d, (111 - stroke / 2, 268, 241 + stroke / 2, 325 + (stroke - 46) / 2), col, 19)

    hand("#182435", 66)
    hand("white", 46)
    for x in (121, 179, 237):
        line(d, [(x, 222), (x, 278)], "#263950", 9)
    a.save(dest / "Hand.png")
    for key, c in COLORS.items():
        a = Image.new("RGBA", (256, 256))
        d = ImageDraw.Draw(a)
        dot(d, 128, 128, 112, None, "#ffffff", 21)
        dot(d, 128, 128, 107, None, "#263950", 9)
        dot(d, 128, 128, 14, c)
        a.save(dest / ("Cursor_" + key + ".png"))


def build(dest):
    dest = Path(dest)
    for name, f in [
        ("Locked", port),
        ("Desktop", desktop),
        ("Studio", studio),
        ("Empty", paper_ui),
        ("Create", create_dialog),
    ]:
        f().save(dest / (name + ".png"))
    for width in [2560, 1480]:
        title(width).save(dest / ("Title%d.png" % width))
    for state in ["Game", "Desk", "Clip", "Paint"]:
        task(state).save(dest / ("Task" + state + ".png"))
    for tool, keys in [("tool", "K"), ("pencil", "K"), ("brush", "KVBYGR"), ("hand", "KR")]:
        paper_ui(tool).save(dest / ("UI_" + tool + ".png"))
        for k in keys:
            toolbar(tool, k).save(dest / ("Tools_" + tool + k + ".png"))
    cursors(dest)
    np.savez_compressed(
        dest / "Idle.npz",
        party=np.zeros((1, 264, 152, 3), np.uint8),
        matte=np.zeros((264, 152), np.uint8),
    )
