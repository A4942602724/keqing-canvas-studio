# SPDX-License-Identifier: GPL-3.0-or-later
# 由 2560×1600 的实机样本垂直消失点、水平消失点拟合。取中间 1440 行。
F0 = 1918.0
A0 = rad(14.015)
sref = 1.22
stepframes = [58, 76, 94, 112, 130, 148, 165]
stepdist = Track(
    [
        (58, 0),
        (62, 0.037),
        (68, 0.206),
        (76, 0.545),
        (94, 1.522),
        (112, 2.505),
        (130, 3.46),
        (148, 4.487),
        (159, 4.943),
        (165, 5.0),
    ]
)
lastStep = 5


def pathx(q):
    return -0.005 + 0.414 * (q / 5) ** 1.21


def pathd(q):
    return 4.057 - 0.5574 * q


def pathh(q):
    return 2.167 - 0.620 * (q / 5)


def shifted(f):
    x, y, a, h, ch = window(min(185, f))
    u = ramp(f, 186, 235)
    return (
        lerp(x + a / 2, 1280, u),
        lerp(y + ch + h * 0.5, 720, u),
        1 / lerp(1 / (F0 * a / 2560), 1 / 6850, u),
        lerp(A0, rad(1.0), u),
    )


def place_camera(p):
    f = p.f
    p.cx, p.cy, p.fl, p.pitch = shifted(f)
    p.ac = cos(p.pitch)
    p.asn = sin(p.pitch)
    c = p.ac
    sn = p.asn
    p.xx, p.yy, p.size, _ = stageTrack(f)
    if f <= 185:
        q = stepdist.v(f)
        x = pathx(q)
        p.dist = pathd(q)
        p.height = pathh(q)
        p.D = p.dist * c + sn * (p.height - sref)
        p.size = p.fl / p.D
        p.yy = p.cy + p.size * ((p.height - sref) * c - p.dist * sn + sref)
        p.xx = p.cx + p.size * x
    else:
        p.D = p.fl / p.size
        q0 = (p.yy - p.cy) / p.size - sref
        p.dist = c * p.D - sn * q0
        p.height = sref + sn * p.D + c * q0
    p.depth = p.dist


def project(p, v):
    d = p.dist + v.y
    h = p.height - v.z
    m = p.fl / (d * p.ac + p.asn * h)
    return (p.cx + ((p.xx - p.cx) / p.size + v.x) * m, p.cy + (h * p.ac - d * p.asn) * m)


def worldpt(p, x, y, d):
    m = (y - p.cy) / p.fl
    depth = (p.dist + d) / (p.ac - p.asn * m)
    return V(
        ((x - p.cx) * depth / p.fl - (p.xx - p.cx) / p.size, d, p.height - (p.asn + p.ac * m) * depth)
    )


def footworld(q, sg):
    a = pathx(q) + sg * (0.048 + 0.066 * (1 - ramp(q, 0, 0.81)) + 0.019 * ramp(q, 4, 5))
    b = pathd(q) + sg * (-0.084 * (1 - ramp(q, 0, 0.81)) + 0.036 * ramp(q, 4, 5))
    return V((a, b, -pathh(q)))


def feet(p):
    p.foot = {}
    p.lifts = {}
    f = p.f
    q = stepdist.v(f)
    wpos = V((pathx(q), pathd(q), -pathh(q)))
    for sg, b in side.items():
        a = "足" + b
        k = "ひざ" + b
        ft = "足首" + b
        hip = rest[a]
        tilt = 0
        spin = 0
        stepnum = 0
        tgt = footworld(0, sg)
        mv = 0
        for j, (start, stop) in enumerate(zip(stepframes, stepframes[1:])):
            if (1 if j % 2 == 0 else -1) != sg:
                continue
            dest = footworld(min(5, j + 1), sg)
            if f <= start:
                break
            if f >= stop:
                tgt = dest
                continue
            t = (f - start) / (stop - start)
            stepnum = j + 1
            # heel / toe roll, then a close, slightly crossing swing
            kx = ease(clamp((t - 0.035) / 0.94))
            tgt = tgt.lerp(dest, kx)
            mv = sin(t * pi) ** 1.3
            tgt.z += mv * (0.069 if j not in (0, 5) else 0.048)
            tgt.x += sg * (0.004 * mv)
            tilt = 23 * bump(t, 0, 0.31, 0.8) - 8 * bump(t, 0.63, 0.86, 1)
            break
        p.lifts[sg] = mv * 0.078
        endGlobal = (tgt - wpos - p.tr) + V((0, 0, 0.10625))
        goal = p.R0.transposed() @ endGlobal
        weight = ramp(f, 168, 192)
        goal = goal.lerp(V((sg * 0.073, -0.018 + sg * 0.031, 0.108)), weight)
        hop_foot(f, sg, goal)
        pole = V((-sg * (0.22 - 0.18 * span(f, 57, 74, 145, 163)), -1, -0.05))
        knee, end = twolink(hip, goal, pole, (rest[k] - hip).length, (rest[ft] - rest[k]).length)
        U = movebetween(rest[k] - hip, knee - hip)
        W = movebetween(rest[ft] - rest[k], end - knee)
        G = p.R0.transposed() @ rot(
            tilt, 0, sg * (4 - 2 * span(f, 58, 81, 141, 166)) + 2 * mv * sg - 16 * (1 - ramp(f, 54, 78))
        )
        G = blendrot(G, rot((21.5 - 3.5 * sg) * span(f, 494, 499, 503, 508), 0, sg * 6.0), weight)
        for ext in ("", "D"):
            p.relative("足" + ext + b, U)
            p.absolute("ひざ" + ext + b, U, W)
            p.absolute("足首" + ext + b, W, G)
        p.foot[sg] = [p.tr + p.R0 @ v0 for v0 in (hip, knee, end, end + G @ V((0, 0, -0.1064)))]


def stride(f, d):
    phase = stepdist.v(f)
    gain = span(f, 55, 72, 145, 164)
    t = (f - 58) / 18
    sway = 0.0155 * sin((t - 0.42) * pi) * gain
    d[0] += sway
    d[1] += 0.009 * cos((t + 0.16) * 2 * pi) * gain
    d[2] -= gain * (0.0353 + 0.0188 * cos((t + 0.02) * pi * 2)) + 0.008 * bump(f, 56, 63, 76)
    d[3] += gain * 4.25 * sin((t - 0.46) * pi)
    d[4] -= gain * 6.4 * sin((t - 0.36) * pi)
    d[5] += gain * (0.82 + 0.69 * sin(t * 2 * pi - 0.65))
    d[6] += gain * 1.6 * sin((t - 0.23) * pi)
    d[7] -= gain * 3.0 * sin((t - 0.54) * pi)
    d[8] += gain * 1.14 * sin(t * 2 * pi - 1.18)
    d[9] -= gain * 1.06 * sin((t - 0.19) * pi)
