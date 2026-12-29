# SPDX-License-Identifier: GPL-3.0-or-later
module("camera")


def recalc(p, sg, W, hm, grip=None, pole=None):
    dat0, _ = p.config[sg]
    wlocal = p.R0.transposed() @ (W - p.tr)
    if pole == None:
        pole = dat0[3:6]
    else:
        pole = p.R0.transposed() @ V(pole)
    if grip is None:
        grip = dat0[6:]
    if type(grip) == str:
        grip = fingers[grip]
    p.arm(sg, (*wlocal, *pole, *grip), p.R0.transposed() @ hm)


def handM(sg, F, N):
    return basis(F, N) @ basis((sg * 0.787, 0, -0.617), (-sg * 0.617, 0, -0.787)).transposed()


def interact(p, sg, goal, F, N, grip, pole, weight, point="人指", exact=True, label=""):
    if weight < 0.00001:
        return
    cur = p.hands[sg]
    dat0, _ = p.config[sg]
    hm = blendrot(cur["H"], handM(sg, F, N), weight)
    old = cur[point].copy()
    goal = old.lerp(goal, weight)
    pole = (p.R0 @ V(dat0[3:6])).lerp(V(pole), weight)
    grip = combine(dat0[6:], fingers[grip] if type(grip) == str else grip, weight)
    p.hitphase = 1.0
    p.exact = exact
    # Orient the forearm with the contact ray and flex the wrist only within a small arc.
    # Treat the last two segments as a temporary extended forearm. Then solve each phalanx.
    D0 = hm
    limit = rad(48 - 20 * weight if label not in ("tap", "ink", "rim") else 48 - 26 * weight)
    for k in range(7):
        hand = p.hands[sg]
        recalc(p, sg, hand["W"] + goal - hand[point], hm, grip, pole)
        hand = p.hands[sg]
        if not exact or k == 6:
            break
        current = hand["W"] - hand["E"]
        ln = hand[point] - hand["W"]
        forward = hand["F"]
        angle = current.angle(forward)
        if angle <= limit + 0.0001 and (hand[point] - goal).length < 0.00006:
            break
        if angle <= limit + 0.0001:
            continue
        # The rotation is computed within the swing plane, preserving palm roll.
        q = Q(forward.cross(current).normalized(), min(rad(66), 0.71 * (angle - limit)))
        hm = q.to_matrix() @ hm
    p.exact = False
    p.hitphase = 0.0
    if weight > 0.98:
        p.interactions[label] = (sg, point, goal, (p.hands[sg][point] - goal).length * p.size)


def dampen(actors):
    rows = list(actors.values())
    for sg, b in side.items():
        src = np.asarray([p.twin[sg] for p in rows])
        weights = np.exp(-0.5 * (np.arange(-6.0, 7.0) / 1.91) ** 2)
        out = np.convolve(np.pad(src, 6, mode="edge"), weights / weights.sum(), "valid")
        ax = (rest["手首" + b] - rest["ひじ" + b]).normalized()
        for p, t in zip(rows, out):
            for j, factor in enumerate((0.19, 0.44, 0.72, 1)):
                p.relative("手捩" + (str(j + 1) if j < 3 else "") + b, Q(ax, t * factor).to_matrix())
            p.absolute("手首" + b, p.mat["ひじ" + b] @ Q(ax, t).to_matrix(), p.hands[sg]["H"])


inkseq = sorted(points)


def nibmotion(f):
    if f < 952:
        t = ramp(f, 922, 952)
        return 0, 0, 1 - t
    if f > 1534:
        return (0, 0, ramp(f, 1534, 1555))
    if f in points:
        tag, x, y = points[f]
        return (*screen_at(f, x, y), 0)
    i = bisect.bisect_right(inkseq, f)
    l = inkseq[i - 1]
    r0 = inkseq[i]
    x, y = screen_at(l, *points[l][1:])
    x1, y1 = screen_at(r0, *points[r0][1:])
    q = (f - l) / (r0 - l)
    t = ease(q)
    wgt = sin(pi * q)
    return (
        lerp(x, x1, t) - wgt * min(17, abs(y1 - y) * 0.061 + 5),
        lerp(y, y1, t) - wgt * min(42, abs(x1 - x) * 0.126 + 8),
        wgt,
    )


# Let the unused arm be gravity-led. Both lengths and carrying angle are preserved.
def loose(p, sg, w):
    if w <= 1e-6:
        return
    f = p.f
    sw = span(f, 53, 73, 139, 157)
    walk = sw * sg * sin((f - 58 - 8.0) * pi / 18)
    pitch = 0.014 * sin(f * 0.063 + 0.4 * sg)
    speed = (stageTrack(f + 3)[0] - stageTrack(f - 3)[0]) / p.size if f > 223 else 0
    drag = clamp(speed * 0.5, -0.105, 0.105)
    chest = p.mat["上半身2"]
    t = R("Z", p.yaw + 0.86 * p.turn)
    wide = 1 - ramp(f, 55, 92)
    b = side[sg]
    # shoulder joint for the relaxed pose, insensitive to the starting IK target
    co = p.chest + chest @ (rest["肩" + b] - rest["上半身2"])
    S = co + chest @ rot(0, -sg * p.shrug, -sg * 2.1) @ (rest["腕" + b] - rest["肩" + b])
    U = t @ vnorm(
        (sg * (0.334 + 0.005 * wide + pitch) + 0.01, 0.041 + 0.152 * walk + pitch + 0.013 * sg, -1)
    )
    A = t @ vnorm(
        (
            sg * (0.428 + 0.054 * wide) - 0.009,
            -0.244 + 0.153 * walk + pitch - 0.009 * sg + 0.097 * wide,
            -1,
        )
    )
    U = (U - V((drag, 0, 0))).normalized()
    A = (A - V((1.3 * drag, 0, 0))).normalized()
    W = (
        S
        + U * (rest["ひじ" + b] - rest["腕" + b]).length
        + A * (rest["手首" + b] - rest["ひじ" + b]).length
    )
    tF = (A + t @ V(((0.04 * wide - 0.088) * sg, 0.048 * sg + 0.082 + 0.032 * walk, 0))).normalized()
    N = t @ V((-sg, -0.21, 0.018))
    # Lower arms lag the shoulder very slightly. Fingertips can breathe independently.
    H = handM(sg, tF, N)
    a0 = p.config[sg][0]
    grip = combine((7 + 1.04 * sin(0.088 * f), 12, 17, 22, 10, 2.3), (3, 8, 14, 21, 9, 3.8), wide)
    pole = (p.R0 @ V(a0[3:6])).lerp(t @ V((0.222 * sg, 1, -0.166)), w)
    recalc(
        p,
        sg,
        p.hands[sg]["W"].lerp(W, w),
        blendrot(p.hands[sg]["H"], H, w),
        combine(a0[6:], grip, w),
        pole,
    )


def relaxamount(f, sg):
    if "matching" in arg:
        return 1
    if f < 377:
        if sg == 1:
            return span(f, 51, 68, 124, 143) + ramp(f, 208, 228)
        return span(f, 48, 68, 234, 247) + ramp(f, 322, 341)
    if f >= 1618:
        return sidearm(f, sg)
    return restweight(f, sg) if "restweight" in globals() else 1


def opening(p):
    f = p.f
    if f <= 55:
        u = span(f, 18, 28, 43, 53)
        t = ramp(f, 27, 43)
        # The example's rounded cheek comes farther forward at the end of this arc.
        y = -0.111 + 0.006 * t if hero.get("canvas_guest") else -0.101 + 0.022 * t
        goal = p.head + p.mat["頭"] @ V((0.035 + 0.03 * t, y, 0.003 + 0.023 * t))
        interact(
            p,
            1,
            goal,
            p.mat["頭"] @ V((-0.29, 0.56, 0.86)),
            p.mat["頭"] @ V((-0.71, 0.64, -0.33)),
            "hush",
            (0.52, -0.68, -1),
            u,
            label="cheek",
        )
    if 141 < f < 183:
        u = span(f, 143, 161, 167, 181)
        x, y, w0, h, t = window(f)
        dep = -0.17 - 0.012 * bump(f, 161, 164, 169)
        goal = worldpt(p, x + w0 - 103, y + t * 0.5, dep)
        interact(
            p,
            1,
            goal,
            (0.228, -0.372, 0.932),
            (-0.95, -0.28, 0.22),
            "point",
            (0.48, 0.76, -0.28),
            u,
            label="restore",
        )
    if 178 < f < 210:
        # She feels the vertical side with cupped fingertips, briefly puts weight on it, lets go.
        u = span(f, 179, 187, 197, 210)
        t = ramp(f, 185, 205)
        v = worldpt(p, 1522 + 10 * t, 778 + 167 * t, -0.204 - 0.057 * t)
        interact(
            p,
            1,
            v,
            (0.62 - 0.32 * t, -0.42, 0.48 - 0.18 * t),
            (-0.56, 0.79, -0.16),
            (31, 38, 41, 44, 26, 1.9),
            (-0.21, 0.52, -1),
            u,
            "P",
            True,
            "rim",
        )
    if 241 < f < 333:
        u = span(f, 241, 254, 315, 333)
        x, y, d, xx, yy, ex, ez = indicateTrack(f)
        goal = worldpt(p, x, y, d)
        j0 = span(f, 246, 267, 305, 324)
        grip = combine((4, 47, 54, 58, 30, 3.4), (-1.1, 62, 69, 73, 38, 2.8), j0)
        interact(
            p,
            -1,
            goal,
            (xx, yy, 1),
            (0.57 - 0.159 * j0, -1, -0.061),
            grip,
            (ex, -0.086, ez - 0.125 * j0),
            u,
            label="indicate",
        )


def performance(f):
    p = Pose(f)
    place_camera(p)
    d = list(torso(f))
    stride(f, d)
    breath = sin(f * 0.078 - 0.6) + 0.15 * sin(f * 0.123)
    d[5] -= breath * 0.29
    d[10] += breath * 0.39
    if "matching" in arg:
        d = [0, 0, -0.011, -11, 4, 1.4, -0.5, -4, 1.7, 0, 0]
    if "posture" in globals():
        posture(p, f, d)
    u = span(frame_at(f), 226, 260, 355, 429)
    p.xx += u * 73
    p.size -= u * 186
    p.yy -= u * 166
    p.D = p.fl / p.size
    if u:
        q0 = (p.yy - p.cy) / p.size - sref
        p.dist = p.ac * p.D - p.asn * q0
        p.height = sref + p.asn * p.D + p.ac * q0
        p.depth = p.dist
    p.torso(d)
    p.interactions = {}
    for sg in side:
        p.arm(sg, *hands[sg].eval(f))
        loose(p, sg, relaxamount(f, sg))
    if "matching" not in arg:
        if f <= 378:
            opening(p)
        if "studio_action" in globals():
            studio_action(p)
        if "drawing_action" in globals():
            drawing_action(p)
        if "encore" in globals():
            encore(p)
    clothing_space(p)
    ey, ev = eyes(f)
    p.eyes(ey, ev)
    feet(p)
    trail = [torso(max(1, f - 2.2 - j * 0.58)) for j in range(15)]
    sw = [
        clamp(
            (a[3] - d[3]) * 0.44
            + (a[4] - d[4]) * 0.31
            + (a[7] - d[7]) * 0.54
            + (stageTrack(max(1, f - 1.65 - j * 0.57))[0] - p.xx) * 0.025 * ramp(f, 183, 194),
            -38,
            38,
        )
        for j, a in enumerate(trail)
    ]
    lag = [clamp((a[8] - d[8]) * 0.76 + (a[5] - d[5]) * 0.55, -22, 22) for a in trail]
    toss = clamp(
        (trail[5][2] - d[2]) * 85 + (p.yy - stageTrack(f - 5)[1]) * 0.013 * ramp(f, 185, 202), -4, 8
    )
    p.dynamics(sw, lag, toss + hop_secondary(f))
    for k in range(16):
        ax = 2 * pi * k / 16
        lat = sin(ax)
        sg = 1 if lat >= 0 else -1
        v = max(0, cos(ax))
        for j in (0, 1, 2):
            name = "裙_" + str(j) + "_" + str(k)
            amount = p.lifts[sg] * 100 * (1, 0.58, 0.31)[j] * 0.56
            p.q[name] = (
                p.q[name]
                @ partrot(name, rot(-amount * (v + 0.25), -amount * 0.84 * lat, 0)).to_quaternion()
            )
    vals = dict(zip(expr, expression(f)))
    v = lid.v(f)
    if v > 0.0002:
        for name0 in ("wide", "tired", "sorrow", "sharp", "squint", "flat"):
            vals[name0] *= 1 - v
        vals["blink"] = max(vals["blink"], v * (1 - max(vals["joy"], vals["wink"], vals["winkR"])))
    tiny_reaction(f, vals)
    p.fac = {k: clamp(v) for k, v in vals.items()}
    if "matching" in arg:
        p.fac = {k: 0 for k in vals}
        p.fac["sm"] = 0.144
        p.fac["squint"] = 0.075
    return p
