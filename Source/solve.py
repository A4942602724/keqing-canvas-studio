# SPDX-License-Identifier: GPL-3.0-or-later
# Original rest mesh and MMD bone space retained. World space two-link solve.
Id = M.Identity(3)
O = V((0, 0, 0))
X, Y, Z = map(V, [(1, 0, 0), (0, 1, 0), (0, 0, 1)])
rest = {b.name: b.head_local.copy() for b in rig.data.bones}
orient = {b.name: b.matrix_local.to_3x3().normalized() for b in rig.data.bones}
oriT = {k: b.transposed() for k, b in orient.items()}
side = {1: ".L", -1: ".R"}


def basis(u, n):
    a = vnorm(u)
    c = a.cross(V(n)).normalized()
    b = c.cross(a)
    if c.length < 0.001:
        raise ValueError(("zero", u, n))
    return M([a, b, c]).transposed()


def twolink(S, W, elbow, L1, L2):
    diff = W - S
    dist = diff.length
    d = clamp(dist, abs(L1 - L2) + 0.002, L1 + L2 - 0.00045)
    n = diff.normalized()
    u = V(elbow)
    u = (u - n * u.dot(n)).normalized()
    x = (d * d + L1 * L1 - L2 * L2) / (2 * d)
    return S + n * x + u * sqrt(max(0.0, L1 * L1 - x * x)), S + n * d


def partrot(name, P):
    return oriT[name] @ P @ orient[name]


def blendrot(a, b, u):
    return a.to_quaternion().slerp(b.to_quaternion(), clamp(u)).to_matrix()


def movebetween(a, b):
    return vnorm(a).rotation_difference(vnorm(b)).to_matrix()


class Pose:
    def __init__(self, f):
        self.f = f
        self.q = {}
        self.loc = {}
        self.mat = {}
        self.pos = {}
        self.hands = {}
        self.err = {}
        self.config = {}

    def relative(self, name, rel):
        self.q[name] = partrot(name, rel).to_quaternion()

    def absolute(self, name, parent, target):
        self.relative(name, parent.transposed() @ target)

    def place(self, name, parent, rotation):
        p = self.pos[parent] + self.mat[parent] @ (rest[name] - rest[parent])
        self.pos[name] = p
        self.mat[name] = rotation
        self.absolute(name, self.mat[parent], rotation)
        return p

    def torso(self, data):
        x, y, z, yaw, turn, bow, tilt, hpan, hbow, htilt, shrug = data
        self.shrug = shrug
        self.yaw = yaw
        self.turn = turn
        self.bow = bow
        self.tilt = tilt
        self.hpan = hpan
        self.hbow = hbow
        self.htilt = htilt
        R0 = R("Z", yaw)
        tr = V((x, y, z))
        self.R0 = R0
        self.tr = tr
        self.loc["全ての親"] = oriT["全ての親"] @ tr
        self.mat["全ての親"] = R0
        self.pos["全ての親"] = rest["全ての親"] + tr
        self.relative("全ての親", R0)
        n = "全ての親"
        for b, r0 in [
            ("腰", Id),
            ("上半身", rot(bow * 0.25, tilt * 0.24, turn * 0.21)),
            ("上半身3", rot(bow * 0.55, tilt * 0.54, turn * 0.46)),
            ("上半身2", rot(bow, tilt, turn)),
            ("首", rot(bow * 0.57 + hbow * 0.43, tilt * 0.58 + htilt * 0.42, turn * 0.57 + hpan * 0.43)),
            ("頭", rot(hbow, htilt, hpan)),
        ]:
            self.place(b, n, R0 @ r0)
            n = b
        self.head = self.pos["頭"]
        self.face = self.head + self.mat["頭"] @ V((0, -0.095, 0.053))
        self.chest = self.pos["上半身2"]

    def arm(self, sg, params, H):
        self.config[sg] = (params, H)
        b = side[sg]
        upper = "腕" + b
        fore = "ひじ" + b
        wrist = "手首" + b
        collar = "肩" + b
        xx, yy, zz, ex, ey, ez, ci, cm, cr, cp, th, splay = params
        W = self.tr + self.R0 @ V((xx, yy, zz))
        t = self.mat["上半身2"]
        joint = self.chest + t @ (rest[collar] - rest["上半身2"])
        approx = joint + t @ (rest[upper] - rest[collar])
        reach = t.transposed() @ (W - approx)
        forward = clamp(-reach.y * 39, -6, 18)
        lift = clamp((reach.z + 0.19) * 40, 0, 15) + self.shrug
        collarR = t @ rot(0, -sg * lift, -sg * forward)
        self.place(collar, "上半身2", collarR)
        S = joint + collarR @ (rest[upper] - rest[collar])
        a = rest[fore] - rest[upper]
        b0 = rest[wrist] - rest[fore]
        pole = self.R0 @ V((ex, ey, ez))
        if sg == getattr(self, "softReach", 0):
            # Let the elbow open to at most 156 degrees through the falling arc.
            ray = W - S
            if ray.length > 0.355:
                W = S + ray.normalized() * (0.355 + 0.024 * math.tanh((ray.length - 0.355) / 0.024))
        f = self.f
        mid, end = twolink(S, W, pole, a.length, b0.length)
        self.err[sg] = (W - end).length
        localPole = self.R0.transposed() @ pole
        self.config[sg] = ((*params[:3], *localPole, *params[6:]), H)
        u = mid - S
        v = end - mid
        axis = u.cross(v).normalized()
        armR = basis(u, axis.cross(u)) @ basis(a, -Y).transposed()
        foreR = basis(v, axis.cross(v)) @ basis(b0, -Y).transposed()
        self.place(upper, collar, armR)
        self.place(fore, upper, foreR)
        # split wrist roll across forearm twist chain
        hm = self.R0 @ H
        palm0 = vnorm((-0.617 * sg, 0, -0.787))
        forward0 = vnorm((0.787 * sg, 0, -0.617))
        hdir = hm @ forward0
        hpalm = hm @ palm0
        # Soft wrist limit in hand space. Preserve the palm roll so contacts stay consistent.
        beta = hdir.angle(v)
        if beta > rad(34) and not getattr(self, "exact", False) and "oldwrists" not in arg:
            correction = (beta - rad(34)) - rad(16) * math.tanh((beta - rad(34)) / rad(16))
            hm = Q(hdir.cross(v).normalized(), correction).to_matrix() @ hm
            hdir = hm @ forward0
            hpalm = hm @ palm0
        swing = movebetween(hdir, v)
        projected = swing @ hm
        qtw = (foreR.transposed() @ projected).to_quaternion()
        ax = b0.normalized()
        twist = 2 * atan2(qtw.x * ax.x + qtw.y * ax.y + qtw.z * ax.z, qtw.w)
        twist = (twist + pi) % (2 * pi) - pi
        if "articulation" in globals() and "legacy" not in arg:
            hm, twist = articulation(self, sg, v, foreR, hm, forward0, palm0, twist)
            hdir = hm @ forward0
            hpalm = hm @ palm0
        else:
            twist = clamp(twist, -2.25, 2.25) * (1 - ease((abs(twist) - 2.1) / (pi - 2.1)))
        if not hasattr(self, "twin"):
            self.twin = {}
        self.twin[sg] = twist
        for j, factor in enumerate((0.19, 0.44, 0.72, 1)):
            name = "手捩" + (str(j + 1) if j < 3 else "") + b
            self.relative(name, Q(ax, twist * factor).to_matrix())
        self.pos[wrist] = end
        self.mat[wrist] = hm
        self.absolute(wrist, foreR @ Q(ax, twist).to_matrix(), hm)
        hdict = {"S": S, "E": mid, "W": end, "H": hm, "F": hdir, "N": hpalm, "P": end + hdir * 0.056}
        self.hands[sg] = hdict
        # Index to little finger. Independent flexion, spreading, distal lag.
        curl = forward0.cross(palm0).normalized()
        for j, (name, d, spread) in enumerate(
            zip(["人指", "中指", "薬指", "小指"], [ci, cm, cr, cp], [1.12, 0.18, -0.55, -1.33])
        ):
            old = rest[wrist]
            pos = end.copy()
            rot0 = hm
            for k, label in enumerate(["１", "２", "３", "先"]):
                bn = name + label + b
                pos += rot0 @ (rest[bn] - old)
                old = rest[bn]
                if k == 3:
                    break
                digitbend = d * (0.83, 0.97, 0.61)[k]
                digitspread = ((0.97, -0.81, -0.18, -0.47)[j] if splay > 10 else spread) * splay
                if "animate_fingers" in globals():
                    digitbend, digitspread = animate_fingers(self.f, sg, j, k, digitbend, digitspread)
                dr = Q(curl, rad(digitbend)).to_matrix()
                if k == 0:
                    dr = Q(palm0, rad(sg * digitspread)).to_matrix() @ dr
                self.relative(bn, dr)
                rot0 = rot0 @ dr
            hdict[name] = pos
        if "animate_thumb" in globals():
            th = animate_thumb(self.f, sg, th)
        thumbN = forward0.cross(-Y).normalized()
        old = rest[wrist]
        pos = end.copy()
        rot0 = hm
        for k, label in enumerate(["０", "１", "２", "先"]):
            bn = "親指" + label + b
            pos += rot0 @ (rest[bn] - old)
            old = rest[bn]
            if k == 3:
                break
            dr = (
                Q(forward0, rad(sg * th * (0.74, 0.27, 0.14)[k])).to_matrix()
                @ Q(thumbN, rad(-th * (0.26, 0.39, 0.44)[k])).to_matrix()
            )
            if "pinThumb" in globals():
                dr = pinThumb(self.f, sg, k, forward0, thumbN, curl, dr)
            if sg < 0 and k == 0 and getattr(self, "seatThumb", 0):
                local = hm.transposed() @ self.R0
                dr = local @ rot(0, -0.5 * self.seatThumb, -self.seatThumb) @ local.transposed() @ dr
            self.relative(bn, dr)
            rot0 = rot0 @ dr
        hdict["親指"] = pos

    def eyes(self, yaw, bow):
        for sg, b in side.items():
            name = "目" + b
            self.relative(name, rot(bow, 0, yaw - sg * 0.65))

    def legs(self, crouch=0, step=0):
        for sg, b in side.items():
            a = "足" + b
            k = "ひざ" + b
            ft = "足首" + b
            hip = rest[a]
            foot = rest[ft] + V(
                (sg * (0.044 + 0.028 * crouch), 0.045 * sg + (0.18 * sg + 0.09) * crouch + step * sg, 0)
            )
            foot.z -= self.tr.z
            knee, end = twolink(
                hip,
                foot,
                (sg * (0.22 - 0.18 * crouch), -1, -0.33 * crouch),
                (rest[k] - hip).length,
                (rest[ft] - rest[k]).length,
            )
            u = movebetween(rest[k] - hip, knee - hip)
            l = movebetween(rest[ft] - rest[k], end - knee)
            g = R("Z", sg * (8 + 10 * crouch))
            for ext in ("", "D"):
                self.relative("足" + ext + b, u)
                self.absolute("ひざ" + ext + b, u, l)
                self.absolute("足首" + ext + b, l, g)

    def dynamics(self, sw, lag, toss):
        # Long twin tails carry previous head velocity. The sleeve streamers trail shoulder movement.
        f = self.f
        for sg, b in side.items():
            T = self.mat["頭"]
            for j in range(0, 15):
                name = "辫髮_" + str(j) + "_1" + b
                if name not in rest:
                    continue
                t = j / 14
                wave = sin(f * 0.136 - j * 0.42 + sg * 0.5)
                yaw = self.yaw + self.turn * 0.76 + self.hpan * 0.24
                angle = clamp(sw[j], -82, 82)
                # long strands are rigged down-back, the bottom trails the top
                tyaw = yaw + angle + sg * (1.4 + 1.8 * sin(f * 0.061 - j * 0.23))
                pitch = clamp(
                    1 + self.bow * 0.27 + lag[j] * 0.43 + abs(angle) * 0.11 + toss * 0.84 + 1.2 * wave,
                    -9,
                    31,
                )
                tilt = clamp(
                    self.tilt * 0.22
                    - sg * (1.8 + abs(angle) * 0.20 + toss * 0.20 + 1.5 * sin(f * 0.088 - j * 0.45)),
                    -40,
                    40,
                )
                target = rot(pitch, tilt, tyaw)
                if j == 0:
                    target = blendrot(self.mat["頭"], target, 0.38)
                elif j == 1:
                    target = blendrot(self.mat["頭"], target, 0.77)
                self.absolute(name, T, target)
                T = target
            for j in range(4):
                name = "侧髪_" + str(j) + "_1" + b
                if name not in rest:
                    continue
                self.relative(
                    name,
                    rot(
                        -self.hbow * (0.47 if not j else 0.132)
                        + lag[j] * 0.085
                        + 0.62 * sin(f * 0.16 - j),
                        -sg * (0.7 + 0.095 * abs(sw[j]) + 0.56 * sin(f * 0.14 - j * 0.9 + sg))
                        - 0.125 * self.htilt,
                        sw[j] * 0.06,
                    ),
                )
            T = self.mat["腕" + b]
            for j in range(18):
                name = "袖_" + str(j) + "_1" + b
                if name not in rest:
                    continue
                target = rot(
                    -32 + 3.6 * cos(f * 0.12 - j * 0.3) + abs(sw[min(14, j)]) * 0.185,
                    -sg * (34 + 3.1 * sin(f * 0.079 - j * 0.32) + abs(sw[min(14, j)]) * 0.089),
                    self.yaw + self.turn * 0.55 + sw[min(14, j)] * 0.58,
                )
                if j == 0:
                    target = blendrot(T, target, 0.91)
                self.absolute(name, T, target)
                T = target
        for k in range(16):
            ax = 2 * pi * k / 16
            for j in range(0, 4):
                name = "裙_" + str(j) + "_" + str(k)
                if name not in rest:
                    continue
                val = (
                    abs(sw[min(j * 3 + 2, 14)]) * 0.07 + 0.53 * sin(f * 0.11 - k * 0.45 - j * 0.6)
                ) * (1.8 if j == 0 else 0.64)
                crouch = clamp(-self.tr.z * 2.72)
                front = clamp((cos(ax) + 0.47) * 0.8)
                raiseSkirt = crouch * front * (-58 if j == 1 else -15 if j == 2 else -4 if j == 0 else 7)
                self.relative(name, rot(-cos(ax) * val + raiseSkirt, -sin(ax) * val, sw[j] * 0.042))


def bake_poses(poses):
    qrows = {}
    last = {}
    lrows = {}
    for p in poses:
        for bn, q in p.q.items():
            if bn in last and last[bn].dot(q) < 0:
                q.negate()
            last[bn] = q
            qrows.setdefault(bn, []).append((p.f, *q))
        for bn, v in p.loc.items():
            lrows.setdefault(bn, []).append((p.f, *v))
    BA.ensure_action(rig, "刻晴  ⁄  身体、手势与发梢")
    for bn, rows in qrows.items():
        limit = 0.00056 if bn.startswith(("辫", "侧", "袖", "裙")) else 0.00004
        channel(pb[bn], "rotation_quaternion", rows, bn, limit)
    for bn, rows in lrows.items():
        channel(pb[bn], "location", rows, bn, 0.00004)
    print("POSE BAKE", len(qrows), len(BA.fcurves(rig)), flush=True)
