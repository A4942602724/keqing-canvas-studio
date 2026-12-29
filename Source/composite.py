# SPDX-License-Identifier: GPL-3.0-or-later
# -*- coding: utf-8 -*-
from screen import *
import argparse, subprocess, time


@lru_cache(1)
def hpstrip():
    a = plate("Locked")[1300:1354, 965:1528]
    b, g, r = cv2.split(a)
    alpha = np.uint8(
        np.maximum(
            np.clip((g.astype(float) - 125.0) / 46, 0, 1), np.clip((r.astype(float) - 129.0) / 54, 0, 1)
        )
        * 255
    )
    alpha = cv2.dilate(alpha, np.ones((3, 3), np.uint8))
    return cv2.GaussianBlur(alpha, (3, 3), 0.5)


def body(f, pose, actor, ss):
    if 75 <= f <= 160:
        x = round(965 * ss)
        y = round((1300 + 48 * ramp(f, 54, 72)) * ss)
        mask = scale(hpstrip(), 563 * ss)
        t = actor[y : y + mask.shape[0], x : x + mask.shape[1], 3]
        t[:] = np.uint8(t * (1 - mask.astype("float32") * ((1 - ramp(f, 132, 156)) / 255.0)))

    if f < 201:
        return actor
    y0 = round(barline * ss)
    if 613 <= f <= 722:
        arm = pose["arms"]["-1"]
        x, y = arm["P"]
        q = span(f, 615, 628, 700, 714)
        width = round(138 * ss * q)
        x = round(x * ss)
        pad = round(5 * ss)
        actor[y0:, : max(0, x - width), 3] = 0
        actor[y0:, min(actor.shape[1], x + width) :, 3] = 0
        if width > 5:
            for s in (x - width, x + width - pad):
                a = np.linspace(0, 1, pad) if s < x else np.linspace(1, 0, pad)
                actor[y0:, s : s + pad, 3] = (actor[y0:, s : s + pad, 3] * a).astype(np.uint8)
    else:
        actor[y0:, :, 3] = 0
    return actor


def ellipse(o, x, y, rx, ry, opacity, color):
    rx = max(1, round(rx))
    ry = max(1, round(ry))
    xx = np.arange(-rx, rx + 1) / rx
    yy = np.arange(-ry, ry + 1) / ry
    val = xx[None, :] ** 2 + yy[:, None] ** 2
    m = np.uint8(255 * np.maximum(0, 1 - val) ** 2)
    shade(o, m, x - rx, y - ry, opacity, color)


def contact(o, f, pose, ss):
    color = (41, 17, 18)
    if 156 <= f <= 173:
        xp, yp = pose["arms"]["1"]["人指"]
        x, y, w, h, ht = window(f)
        ellipse(
            o, (xp + 4) * ss, (y + 31) * ss, 34 * ss, 16 * ss, 0.34 * span(f, 156, 162, 166, 173), color
        )
    if 183 <= f <= 218:
        xp, yp = pose["arms"]["1"]["P"]
        ellipse(
            o,
            (sum(window(f)[::2][:2]) - 5) * ss,
            yp * ss,
            32 * ss,
            80 * ss,
            0.27 * span(f, 183, 193, 201, 212),
            color,
        )
    if 615 <= f <= 717:
        xp, yp = pose["arms"]["-1"]["P"]
        ellipse(o, xp * ss, 1369 * ss, 148 * ss, 27 * ss, 0.39 * clamp(1 - abs(1368 - yp) / 82), color)


def ground(o, actor, f, pose, ss):
    if f > 110:
        return
    scale0 = pose["root"][2] / 460.0
    floor = []
    for k, arm in pose["arms"].items():
        x0, y0 = arm["leg"][-1]
        h = clamp(1 - abs(y0 - 1220) / 180)
        floor.append((x0, y0))
        if y0 < 1480:
            a = 1
            if 58 < f < 110:
                v = (f - 58) / 18
                if int(v) % 2 == (0 if k == "1" else 1):
                    a = 1 - 0.96 * sin(v * pi) ** 2
            ellipse(
                o,
                (x0 - 6) * ss,
                (y0 + 6) * ss,
                48 * scale0 * ss,
                14 * scale0 * ss,
                0.78 * a,
                (34, 13, 5),
            )
            ellipse(
                o,
                (x0 - 6) * ss,
                (y0 + 7) * ss,
                81 * scale0 * ss,
                24 * scale0 * ss,
                0.39 * a,
                (49, 19, 9),
            )
    if min(y for x, y in floor) > 1770:
        return
    xp, yp = np.mean(floor, axis=0)
    spread = clamp(1 - ramp(f, 56, 73))
    # projected shadow on paving, bent upward on the raised courses of the bridge
    alpha = actor[:, :, 3]
    h, w = alpha.shape
    st = np.float32(
        [
            [0.82, 0.269, (xp * 0.18 - yp * 0.269) * ss],
            [0.136 * spread, 0.283, ss * (0.717 * yp - 0.136 * spread * xp)],
        ]
    )
    x, y, w1, h1 = cv2.boundingRect(alpha)
    xlo = max(0, int(x - (yp * ss - y) * 0.35 - 46 * ss))
    xhi = min(w, int(x + w1 + 35 * ss))
    ylo = max(0, int((yp * 0.7 - 102) * ss))
    yhi = min(h, int((yp + 75) * ss))
    if ylo >= yhi or xlo >= xhi:
        return
    st[0, 2] -= xlo
    st[1, 2] -= ylo
    img = cv2.warpAffine(alpha, st, (xhi - xlo, yhi - ylo), flags=cv2.INTER_LINEAR)
    # plane discontinuity at the stone lip
    xx, yy = np.meshgrid(np.arange(xhi - xlo, dtype="float32"), np.arange(yhi - ylo, dtype="float32"))
    a0 = (xx + xlo) / ss
    b0 = (yy + ylo) / ss
    fz = 1028 - (a0 - 1160) * 0.44
    dz = np.clip(np.minimum((fz + 47 - b0) / 164, (1267 - a0) / 95), 0, 1)
    sm = cv2.remap(img, xx, np.float32(yy + dz * 42 * ss), cv2.INTER_LINEAR)
    sm = cv2.GaussianBlur(sm, (0, 0), max(1.4, 2.3 * ss))
    shade(o, sm, xlo, ylo, 0.582 * (1 - ramp(f, 89, 110)), (42, 16, 6))


def cast(o, actor, f, pose, ss):
    if f < 110:
        ground(o, actor, f, pose, ss)
    k = ramp(f, 188, 222)
    if k < 0.001:
        return
    small = cv2.resize(actor[:, :, 3], (320, 180), interpolation=cv2.INTER_AREA)
    x, y, w, h = cv2.boundingRect(small)
    if not w:
        return
    size = clamp(pose["root"][2] / 860, 0.66, 1.6)
    x0 = max(x - 12, 0)
    y0 = max(y - 12, 0)
    box = small[y0 : y + h + 12, x0 : x + w + 12]
    r = box.shape[1] * 8 * ss
    h = box.shape[0] * 8 * ss
    sm = cv2.GaussianBlur(box, (0, 0), 1.57 * size)
    shadow = cv2.resize(sm, (round(r), round(h)))
    shade(
        o,
        shadow,
        ss * (8 * x0 + 7 * size),
        ss * (8 * y0 + 14 * size),
        (0.245 if f < 550 else 0.145) * k,
        (48, 22, 24),
    )


def pointer_image(f, pose, ss):
    x, y, t, amp, on = cursor(f, pose)
    if t == "none" or amp < 0.074:
        return None, 0, 0, t
    if t == "arrow":
        p = scale(plate("Arrow"), max(2, 37 * ss * amp))
        a = x * ss - 1 * ss
        b = y * ss - 1 * ss
    else:
        p = scale(
            plate("Hand" if t == "hand" else "Cursor_" + colorat(f)),
            max(2, (92 if t == "hand" else 32) * ss * amp),
        )
        a = x * ss - p.shape[1] * 0.5
        b = y * ss - p.shape[0] * 0.5
    return p, round(a), round(b), t


def pointer(o, f, pose, ss, origin=(0, 0)):
    p, a, b, t = pointer_image(f, pose, ss)
    if p is None:
        return
    a -= origin[0]
    b -= origin[1]
    if t != "pen":
        blur = cv2.GaussianBlur(np.pad(p[:, :, 3], 9), (0, 0), max(0.75, ss * 2.5))
        shade(o, blur, a - 9 + 2 * ss, b - 9 + 3 * ss, 0.6, (29, 14, 15))
    if 2520 <= f < 2530:
        x, y = 1333 * ss - origin[0], 693 * ss - origin[1]
        t = (f - 2520) / 10
        z = 1 - (1 - t) ** 2
        for th, rr in [(-2.74, 43), (-1.73, 30), (-0.95, 27), (0.14, 35), (1.46, 25), (2.61, 29)]:
            th += 0.22 * t
            ra = ss * (45 + z * 73)
            rb = ra + ss * rr * (1 - t) ** 0.7
            pt = lambda r: (round(x + cos(th) * r), round(y + sin(th) * r))
            cv2.line(o, pt(ra), pt(rb), (53, 162, 252), max(1, round(ss * (1 - t) * 6)), cv2.LINE_AA)
    put(o, p, a, b)


def frame_list(st):
    out = []
    for v in st.split(","):
        if "-" in v:
            a, b = v.split("-")
            out.extend(range(int(a), int(b) + 1))
        else:
            out.append(int(v))
    return out


class Shot:
    def __init__(self, poses, folder, width):
        self.data = json.loads(Path(poses).read_text(encoding="utf-8-sig"))
        self.folder = Path(folder)
        self.width = width
        self.height = int(width * 9 / 16)
        self.ss = width / 2560
        self.offsets = {}
        path = self.folder / "bounds.txt"
        if path.is_file():
            for row in path.read_text(encoding="utf8").splitlines():
                if not row:
                    continue
                f, x, y = map(int, row.split())
                self.offsets[f] = (x, y)
        self.key = None

    def bg(self, t):
        f = beat_at(t)
        key = (
            f
            if f < 560
            or 734 <= f <= 790
            or 825 <= f <= 833
            or 1586 <= f <= 1606
            or 2483 <= f <= 2497
            or any(a <= f <= a + 6 for a in [1633, 1894, 2033, 2172])
            else (paper(f), colorat(f), f >= 2490)
        )
        if key != self.key:
            self.plate = scale(background(f), self.width, self.height)
            self.key = key
        return self.plate.copy()

    def fg(self, f, wait=False, trim=True):
        path = self.folder / ("%04d.png" % f)
        start = time.perf_counter()
        while True:
            if path.exists() and path.stat().st_size > 512:
                buf = np.fromfile(str(path), np.uint8)
                raw = cv2.imdecode(buf, -1) if buf[-8:-4].tobytes() == b"IEND" else None
                if raw is not None:
                    break
            if not wait or time.perf_counter() - start > 280:
                raise FileNotFoundError(path)
            time.sleep(0.19)
        if f in self.offsets:
            x, y = self.offsets[f]
            expanded = np.zeros((self.height, self.width, 4), np.uint8)
            h, w = raw.shape[:2]
            expanded[y : y + h, x : x + w] = raw
            raw = expanded
        if raw.shape[:2] != (self.height, self.width):
            raise ValueError((f, path, raw.shape))
        return body(beat_at(f), self.data[str(f)], raw, self.ss) if trim else raw

    def merge(self, f, wait=False):
        o = self.bg(f)
        pose = self.data[str(f)]
        actor = self.fg(f, wait)
        f = beat_at(f)
        cast(o, actor, f, pose, self.ss)
        contact(o, f, pose, self.ss)
        x, y, w, h = cv2.boundingRect(actor[:, :, 3])
        put(o, actor[y : y + h, x : x + w], x, y)
        pointer(o, f, pose, self.ss)
        return o


def encoder(out, w, h, crf, speed):
    return subprocess.Popen(
        [
            "ffmpeg",
            "-v",
            "warning",
            "-nostdin",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "bgr24",
            "-s",
            str(w) + "x" + str(h),
            "-r",
            "30",
            "-i",
            "-",
            "-an",
            "-vf",
            "scale=out_color_matrix=bt709:flags=lanczos+accurate_rnd+full_chroma_int,format=yuv420p",
            "-c:v",
            "libx264",
            "-preset",
            speed,
            "-crf",
            str(crf),
            "-colorspace",
            "bt709",
            "-color_trc",
            "bt709",
            "-color_primaries",
            "bt709",
            "-threads",
            "6",
            "-g",
            "60",
            "-movflags",
            "+faststart",
            "-y",
            str(out),
        ],
        stdin=subprocess.PIPE,
    )


if __name__ == "__main__":
    cmd = argparse.ArgumentParser()
    for name, v in (
        ("poses", str(assets.parent / "Render" / "Blocking.json")),
        ("folder", str(assets.parent / "Render" / "Actor")),
        ("out", str(assets.parent / "Render" / "Composite")),
        ("frames", "1-2670"),
        ("save", ""),
        ("speed", "fast"),
    ):
        cmd.add_argument("--" + name, default=v)
    cmd.add_argument("--width", type=int, default=2560)
    cmd.add_argument("--crf", type=float, default=14)
    cmd.add_argument("--wait", action="store_true")
    opt = cmd.parse_args()
    c = Shot(opt.poses, opt.folder, opt.width)
    start = time.perf_counter()
    dst = Path(opt.out)
    enc = encoder(dst, c.width, c.height, opt.crf, opt.speed) if dst.suffix == ".mp4" else None
    if not enc:
        dst.mkdir(exist_ok=True, parents=True)
    keep = set(frame_list(opt.save)) if opt.save else set()
    if keep:
        (dst.parent / dst.stem).mkdir(parents=True, exist_ok=True)
    for f in frame_list(opt.frames):
        v = c.merge(f, opt.wait)
        if enc:
            enc.stdin.write(memoryview(v))
        if not enc or f in keep:
            ok, buf = cv2.imencode(".png", v, [cv2.IMWRITE_PNG_COMPRESSION, 2])
            if not ok:
                raise IOError(dst)
            buf.tofile(str((dst.parent / dst.stem) / ("%04d.png" % f)))
        if f % 50 == 0:
            print("Done", f, "|", round(time.perf_counter() - start, 2), flush=True)
    if enc:
        enc.stdin.close()
        assert enc.wait() == 0
    print("Complete", str(dst), round(time.perf_counter() - start, 2), flush=True)
