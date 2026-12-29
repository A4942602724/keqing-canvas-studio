# SPDX-License-Identifier: GPL-3.0-or-later
# -*- coding: utf-8 -*-
# 以 2560×1440 的物理像素重排窗口。这里没有连接正在运行的应用。
from director import *
from PIL import Image, ImageDraw, ImageFont


@lru_cache(None)
def plate(key):
    p = assets / (key + ".png")
    v = cv2.imdecode(np.fromfile(str(p), np.uint8), cv2.IMREAD_UNCHANGED)
    if v is None:
        raise FileNotFoundError(p)
    return v


def put(out, item, x, y, opacity=1.0):
    h, w = out.shape[:2]
    hh, ww = item.shape[:2]
    x = round(x)
    y = round(y)
    if x >= w or x + ww <= 0 or y >= h or y + hh <= 0 or opacity <= 0.0001:
        return
    a = out[max(0, y) : min(h, y + hh), max(0, x) : min(w, x + ww)]
    b = item[max(0, -y) : min(h - y, hh), max(0, -x) : min(w - x, ww)]
    if item.shape[2] == 3:
        if opacity > 0.9999:
            a[:] = b
        else:
            cv2.addWeighted(b, opacity, a, 1 - opacity, 0, a)
    else:
        wt = b[:, :, 3].astype(np.float32) * (opacity / 255.0)
        a[:] = cv2.blendLinear(b[:, :, :3], a, wt, 1 - wt)


def scale(im, w, h=None):
    w = max(1, round(w))
    h = max(1, round(im.shape[0] * w / im.shape[1]) if h is None else round(h))
    if im.shape[:2] == (h, w):
        return im
    return cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA if w < im.shape[1] else cv2.INTER_CUBIC)


def rect(o, x0, y0, x1, y1, color, opacity=1.0):
    h, w = o.shape[:2]
    x0, y0, x1, y1 = map(round, (x0, y0, x1, y1))
    x0 = max(0, x0)
    y0 = max(0, y0)
    x1 = min(w, x1)
    y1 = min(h, y1)
    if x1 <= x0 or y1 <= y0 or opacity <= 0:
        return
    a = o[y0:y1, x0:x1]
    if opacity >= 0.9999:
        a[:] = color
    else:
        cv2.addWeighted(a, 1 - opacity, np.full_like(a, color), opacity, 0, a)


def shade(o, mask, x=0, y=0, power=0.24, col=(30, 20, 22)):
    h, w = o.shape[:2]
    hh, ww = mask.shape[:2]
    x = round(x)
    y = round(y)
    if x >= w or x + ww <= 0 or y >= h or y + hh <= 0 or power <= 0.00001:
        return
    a = o[max(0, y) : min(h, y + hh), max(0, x) : min(w, x + ww)]
    b = mask[max(0, -y) : min(h - y, hh), max(0, -x) : min(w - x, ww)].astype(np.float32) * (
        power / 255.0
    )
    a[:] = cv2.blendLinear(np.full_like(a, col), a, b, 1 - b)


@lru_cache(14)
def window_shadow(w, h):
    a = np.zeros(((h + 144) // 4, (w + 144) // 4), np.uint8)
    a[18:-18, 18:-18] = 255
    return cv2.resize(cv2.GaussianBlur(a, (0, 0), 6.4), (w + 144, h + 144))


def float_window(o, tile, x, y, alpha=1.0):
    h, w = tile.shape[:2]
    x = int(x)
    y = int(y)
    shade(o, window_shadow(w, h), x - 72, y - 54, 0.44 * alpha, (47, 26, 20))
    rect(o, x - 1, y - 1, x + w + 1, y + h + 1, (35, 36, 37), alpha * 0.58)
    put(o, tile, x, y, alpha)


@lru_cache(1)
def game_mid():
    return scale(plate("Locked"), 1488, 837)


rand = np.random.default_rng(595)
motes = rand.uniform(0, 1, (24, 6))


def fireflies(a, f, sc):
    for x, y, k, j, phase, t in motes:
        xx = (x * 2480 + 40 + 24 * sin(phase * 21 + f * 0.023)) % 2560
        yy = y * 921 + 296 - (0.19 + 0.94 * k) * f
        alpha = (0.25 + 0.75 * 0.5 * (1 + cos(t * 51 + f * 0.059))) * (0.42 if j > 0.65 else 0.29)
        if alpha < 0.12 or yy < 170 or sc < 0.15:
            continue
        x1 = round(xx * sc)
        y1 = round(yy * sc)
        r = round((8 + 8 * k) * sc)
        if 0 < x1 - r and x1 + r < a.shape[1] and 0 < y1 - r and y1 + r < a.shape[0]:
            view = a[y1 - r : y1 + r + 1, x1 - r : x1 + r + 1]
            h = np.arange(-r, r + 1) ** 2
            g = (h[:, None] + h[None, :]) / r**2
            glow = np.exp(-g * 5.8) * 0.29 + np.exp(-g * 70) * 0.83
            cv2.add(
                view,
                np.uint8(np.minimum(glow[:, :, None] * np.array([186, 232, 245]) * alpha, 254)),
                view,
            )


@lru_cache(1)
def nightloop():
    loop = np.load(assets / "Idle.npz")
    return loop["party"], np.float32(loop["matte"]) / 255.0


def nightfx(g, f, sc):
    fireflies(g, f, sc)
    if sc < 0.574:
        return
    party, matte = nightloop()
    x = round(2080 * sc)
    y = round(608 * sc)
    im = party[(f - 1) % len(party)]
    if sc < 0.9999:
        wh = (round(152 * sc), round(264 * sc))
        im = cv2.resize(im, wh, interpolation=cv2.INTER_AREA)
        matte = cv2.resize(matte, wh)
    v = g[y : y + im.shape[0], x : x + im.shape[1]]
    if v.shape == im.shape:
        v[:] = cv2.blendLinear(im, v, matte, 1 - matte)
    # The warm paper lanterns catch the breeze
    for j, (cx, cy, rx, ry) in enumerate(
        ((1026, 416, 27, 55), (2105, 339, 43, 29), (1789, 528, 21, 73), (2241, 374, 32, 41))
    ):
        left = int((cx - rx) * sc)
        top = int((cy - ry) * sc)
        m = g[top : int((cy + ry) * sc), left : int((cx + rx) * sc)]
        k, g0 = m.shape[:2]
        if not k or not g0:
            continue
        x0 = np.linspace(-1, 1, g0)
        y0 = np.linspace(-1, 1, k)
        wt = np.maximum(0, 1 - (x0[None, :] ** 2 + y0[:, None] ** 2)) ** 2
        fac = sin(f * 0.085 + j * 1.44) * 0.71 + sin(f * 0.052 - j * 0.47) * 0.49
        m[:] = np.uint8(np.clip(m + wt[:, :, None] * np.array([1.5, 4.0, 7.0]) * fac, 0, 255))


@lru_cache(1)
def title1488():
    t = np.zeros((48, 1488, 3), np.uint8) + 250
    t[:, :420] = plate("Title2560")[:, :420]
    t[:, -235:] = plate("Title1480")[:, -235:]
    return t


def windows(f):
    if f <= 54:
        o = plate("Locked").copy()
        nightfx(o, f, 1.0)
        return o
    o = plate("Desktop").copy()
    if frame_at(f) < 400:
        x, y, w, h, ch = map(round, window(f))
        w = max(w, 1)
        g = game_mid().copy() if w == 1488 else scale(plate("Locked"), w, round(w * 9 / 16)).copy()
        nightfx(g, round(frame_at(f)), w / 2560.0)
        if w >= 1488:
            tit = np.empty((48, w, 3), np.uint8)
            tit[:] = (250, 250, 250)
            tit[:, :420] = plate("Title2560")[:, :420]
            tit[:, -235:] = plate("Title2560" if f <= 164 else "Title1480")[:, -235:]
            rect(
                tit,
                w - 136,
                0,
                w - 68,
                48,
                (117, 103, 90),
                0.12 * span(f, 154, 161, 166, 169) + 0.19 * pulse(f, 161, 164, 168),
            )
            rect(
                tit,
                w - 204,
                0,
                w - 136,
                48,
                (117, 103, 90),
                0.14 * span(frame_at(f), 376, 379, 383, 386) + 0.21 * pulse(frame_at(f), 380, 382, 385),
            )
        else:
            tit = scale(title1488(), w, ch)
        unit = np.concatenate((tit, g), axis=0)
        if w == 2560:
            put(o, unit, x, y)
        else:
            float_window(o, unit, x, y, 1 - ramp(frame_at(f), 393, 400))
    if 420 <= f < 474:
        k = span(f, 420, 426, 442, 450)
        rect(
            o,
            502,
            405,
            627,
            521,
            (255, 240, 211),
            k * 0.18 + 0.27 * (pulse(f, 426, 428, 431) + pulse(f, 432, 434, 437)),
        )
        if k > 0.2:
            cv2.rectangle(o, (503, 405), (626, 520), (235, 217, 195), 1, cv2.LINE_AA)
    if f >= 437 and f < 491:
        op = ramp(f, 437, 445)
        a = plate("Studio").copy()
        rect(
            a,
            7,
            128,
            109,
            238,
            (182, 118, 79),
            0.11 * span(f, 459, 463, 468, 473) + 0.27 * pulse(f, 466, 468, 472),
        )
        for j in range(3):
            cv2.circle(
                a,
                (872 + j * 26, 564),
                4,
                (130, 130, 130) if int((f - 437) / 4) % 3 == j else (184, 184, 184),
                -1,
                cv2.LINE_AA,
            )
        float_window(o, a, 424, 234 + round(22 * (1 - op)), op)
    if f > 473:
        a = plate("Empty").copy()
        rect(
            a,
            399,
            74,
            434,
            106,
            (240, 235, 234),
            0.14 * span(f, 494, 498, 502, 506) + 0.16 * pulse(f, 499, 501, 504),
        )
        put(o, a, 0, 0, ramp(f, 473, 485))
        if f >= 502:
            q = span(f, 502, 508, 551, 557)
            rect(o, 0, 0, 2560, 1368, (21, 16, 13), 0.135 * q)
            a = plate("Create").copy()
            rect(
                a,
                607,
                51,
                725,
                89,
                (255, 255, 248),
                0.16 * span(f, 544, 548, 550, 554) + 0.23 * pulse(f, 548, 550, 554),
            )
            float_window(o, a, 905, 243 + round((1 - q) * 10), q)
    if f > 164:
        tn = (
            "TaskGame"
            if frame_at(f) < 397
            else "TaskDesk"
            if f < 440
            else "TaskClip"
            if f < 478
            else "TaskPaint"
        )
        put(o, plate(tn), 0, 1368 + 72 * (1 - ramp(f, 164, 180)))
    return o


@lru_cache(6)
def ui(ty, k, dirty):
    base = np.vstack((plate("UI_" + ty), plate("TaskPaint")))
    put(base, plate("Tools_" + ty + k), 0, 106)
    if not dirty:
        put(base, plate("UI_tool")[111:137, 350:498], 350, 111)
    return base


@lru_cache(100)
def label(text, width, height, sz, col=(196, 196, 196), bg=(56, 56, 56), anchor="mm"):
    a = Image.new("RGB", (width, height), bg)
    fp = os.environ.get("CANVAS_FONT")
    font = ImageFont.truetype(fp, sz) if fp else ImageFont.load_default(size=sz)
    ImageDraw.Draw(a).text((width // 2, height // 2 - 1), text, font=font, fill=col, anchor=anchor)
    return np.array(a)[:, :, ::-1].copy()


@lru_cache(1)
def penidx():
    t = plate("StrokeTimes")
    yy, xx = np.where(t > 0)
    order = np.argsort(t[yy, xx])
    yy, xx = yy[order], xx[order]
    return t[yy, xx], yy, xx


def paper(f):
    a, b, siz = page(f)
    w = round(842.74 * siz)
    h = round(596.06 * siz)
    t, yy, xx = penidx()
    n = int(np.searchsorted(t, f, side="right"))
    return round(a), round(b), w, h, n


overlap = dict(np.load(assets / "Overlaps.npz"))


@lru_cache(2)
def mark(n):
    t, yy, xx = penidx()
    im = plate("Canvas").copy()
    im[yy[n:], xx[n:]] = 255
    if 0 < n < len(t):
        f = t[n - 1]
        r = overlap
        sel = (r["first"] <= f) & (r["last"] > f)
        im[r["y"][sel], r["x"][sel]] = r["bgr"][sel]
    return im


@lru_cache(2)
def document(a, b, w, h, n):
    im = mark(n)
    width, height = 1639, 1075
    p = np.full((height, width, 3), 43, np.uint8)
    if n:
        subject = scale(im, w, h)
        view = scale(im, 345, 244)
        put(p, subject, a - 370, b - 162)
    else:
        rect(p, a - 370, b - 162, a - 370 + w, b - 162 + h, (255, 255, 255))
        view = np.full((244, 345, 3), 255, np.uint8)
    if a < 370 or b < 162 or a + w > 2009 or b + h > 1237:
        x0 = max(0, round((370 - a) / w * 345))
        x1 = min(344, round((2009 - a) / w * 345))
        y0 = max(0, round((162 - b) / h * 244))
        y1 = min(243, round((1237 - b) / h * 244))
        cv2.rectangle(view, (x0, y0), (x1, y1), (71, 69, 186), 1, cv2.LINE_AA)
    return p, view


def workspace(f):
    k = colorat(f)
    ty = "tool" if f < 742 else "pencil" if f < 784 else "brush" if f < 2490 else "hand"
    o = ui(ty, k, f >= 952).copy()
    st = paper(f)
    pic, nav = document(*st)
    o[162:1237, 370:2009] = pic
    o[137:381, 2155:2500] = nav
    if st[-1] > 0:
        small = scale(mark(st[-1]), 35, 21)
        o[932:953, 2167:2202] = cv2.subtract(o[932:953, 2167:2202], 255 - small)
    zoom = "%.1f" % (page(f)[2] * 50)
    text = "Drawing 02%s   /   1684 x 1191 px    144 dpi   /   %.1f%%    -    Paper Studio" % (
        "*" if f >= 952 else "",
        page(f)[2] * 50,
    )
    put(o, label(text, 807, 31, 17, (167, 167, 167)), 875, 2)
    put(o, label(zoom, 44, 23, 15, (204, 204, 204), (79, 79, 79)), 2361, 388)
    put(o, label(zoom, 44, 18, 14, (205, 205, 205), (73, 73, 73)), 351, 1240)
    for x, y, w, h, a, z, b in (
        (5, 441, 51, 44, 735, 742, 751),
        (66, 176, 256, 52, 747, 753, 761),
        (66, 286, 256, 53, 761, 766, 774),
        (66, 230, 256, 51, 776, 784, 790),
        (4, 439, 52, 46, 1588, 1596, 1602),
        (4, 173, 52, 43, 2483, 2490, 2495),
    ):
        rect(o, x, y, x + w, y + h, (241, 226, 206), 0.21 * pulse(f, a, z, b))
    for ff, ky in ((825, "V"), (1633, "B"), (1894, "Y"), (2033, "G"), (2172, "R")):
        if ff <= f < ff + 6:
            xx, yy = hue(ky)
            rad = round(9 + 13 * ramp(f, ff, ff + 6))
            cv2.circle(o, (round(xx), round(yy)), rad, (245, 246, 252), 1, cv2.LINE_AA)
    return o


def background(f):
    if f <= 553:
        return windows(f)
    if f < 559:
        return cv2.addWeighted(windows(f), 1 - ramp(f, 553, 559), workspace(f), ramp(f, 553, 559), 0)
    return workspace(f)
