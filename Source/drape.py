# SPDX-License-Identifier: GPL-3.0-or-later
# 局部坐标中的衣物导向。手臂先避开躯干，物理模拟只处理真正的软接触。
def clothing_space(p):
    f = p.f
    for sg, b in side.items():
        h = p.hands[sg]
        v = p.R0.transposed() @ (h["W"] - p.tr)
        # Free hands in the lower part of their arc slide around a flared skirt.
        if v.z > 1.125:
            continue
        g = 0
        for key, d in [
            ("W", 0.045),
            ("P", 0.037),
            ("人指", 0.013),
            ("中指", 0.018),
            ("薬指", 0.017),
            ("小指", 0.014),
            ("親指", 0.015),
        ]:
            v0 = p.R0.transposed() @ (h[key] - p.tr)
            extra = clamp((0.99 - v0.z) * 0.367, 0, 0.091)
            r0 = 0.145 + extra + d
            ygap = abs(v0.y + 0.046)
            if ygap > r0 + 0.04:
                continue
            radius = (r0 - 0.16 * ygap**2 / 0.24) * clamp(1 - ramp(ygap, 0.15, r0 + 0.041))
            get = (
                max(0, radius - v0.x * sg)
                * ramp(sg * v0.x, 0.001, 0.112)
                * clamp(1 - ramp(v0.z, 0.97, 1.084))
            )
            g = max(g, get)
        no = 0 if f < 377 else (span(f, 612, 633, 696, 721) if sg == -1 else 0)
        if f > 377 and any(
            a == sg and name != "watch" for name, (a, _, _, _) in p.interactions.items()
        ):
            no = 1
        g *= 1 - no
        if g < 0.00001:
            continue
        v.x += sg * g
        S = h["S"]
        ray = p.tr + p.R0 @ v - S
        if ray.length > 0.377:
            gap = ray.length - 0.377
            ray.z = min(-0.02, ray.z + gap * 1.12)
            if ray.length > 0.381:
                ray = ray.normalized() * 0.381
        sy = clamp((1.05 - v.z) * 5)
        pole = p.R0 @ V(p.config[sg][0][3:6])
        new = p.R0 @ V((sg * 0.26, 0.63, -0.24))
        recalc(p, sg, S + ray, h["H"], None, pole.lerp(new, sy * 0.36))


def limb_rest(thing, sg):
    return [rest[thing + side[sg]]]


def rot_of(p, n):
    if n not in p.q:
        return Id
    return orient[n] @ p.q[n].to_matrix() @ oriT[n]


def skirtBase():
    res = []
    for j in range(7):
        row = []
        for k in range(16):
            name = "裙_" + str(min(5, j)) + "_" + str(k)
            v = rest[name] if j != 6 else rig.data.bones[name].tail_local
            row.append(v.copy())
        res.append(row)
    return res


skirtRest = skirtBase()


def hem_guide(p):
    geom = [[v.copy() for v in skirtRest[0]]]
    # At rest the silhouette is slightly tucked in at the sides. Preserve segment lengths.
    for j in range(6):
        rings = []
        for k in range(16):
            v0 = skirtRest[j + 1][k] - skirtRest[j][k]
            t = 2 * pi * k / 16
            forward = max(0, cos(t))
            lat = sin(t)
            lift = p.lifts[1 if lat >= 0 else -1]
            step = span(p.f, 55, 71, 150, 164)
            v = v0.copy()
            v.x -= 0.0078 * lat**3
            v.y -= forward * (0.0018 + 0.0019 * step + lift * 0.031)
            v.z = -sqrt(max(0.0001, v0.length_squared - v.x**2 - v.y**2))
            rings.append(geom[-1][k] + v)
        geom.append(rings)
    return geom


def sleeve_guide(p, sg):
    b = side[sg]
    r = p.R0.transposed()
    u = "腕" + b
    T = r @ p.mat[u]
    G = [r @ (p.hands[sg]["S"] - p.tr) + T @ (rest["袖_0_1" + b] - rest[u])]
    for j in range(18):
        n = "袖_" + str(j) + "_1" + b
        T = T @ rot_of(p, n)
        G.append(G[-1] + T @ (rest["袖_" + str(j + 1) + "_1" + b] - rest[n]))
    return G


def insert_hem(p, geom):
    for k in range(16):
        T = Id
        for j in range(6):
            b = "裙_" + str(j) + "_" + str(k)
            turn = movebetween(skirtRest[j + 1][k] - skirtRest[j][k], V(geom[j + 1][k]) - V(geom[j][k]))
            p.absolute(b, T, turn)
            T = turn


def insert_drape(p, sg, G0, T0):
    b = side[sg]
    r = p.R0.transposed()
    T = r @ p.mat["腕" + b]
    T1 = T
    for j in range(18):
        n = "袖_" + str(j) + "_1" + b
        T1 = T1 @ rot_of(p, n)
        direction = V(T0[j + 1]) - V(T0[j])
        U = movebetween(G0[j + 1] - G0[j], direction) @ T1
        p.absolute(n, T, U)
        T = U


def costume(actors):
    generate = "fabricdata" in arg
    target = opt("fabric", "")
    if target:
        cached = dict(np.load(build_root / "Cloth" / (target + ".npz")))
        start = int(cached["first"])
    pts = []
    sleeves = []
    sphere = []
    loc = []
    head = []
    for p in actors.values():
        skirt = hem_guide(p)
        silk = [sleeve_guide(p, sg) for sg in (1, -1)]
        if generate:
            pts.append(skirt)
            sleeves.append(silk)
            world_to_local = lambda a: p.R0.transposed() @ (a - p.tr)
            bodyrow = []
            for sg in (1, -1):
                h = p.hands[sg]
                bodyrow.append(
                    [
                        world_to_local(v)
                        for v in (
                            p.foot[sg][0],
                            p.foot[sg][1],
                            h["S"],
                            h["E"],
                            h["W"],
                            h["P"],
                            h["中指"],
                            h["人指"],
                        )
                    ]
                )
            sphere.append(bodyrow)
            loc.append(
                (p.yaw, p.turn, p.bow, p.tilt, p.tr.x, p.tr.y, p.tr.z, p.size, p.xx, stepdist.v(p.f))
            )
        if target:
            idx = p.f - start
            if 0 <= idx < len(cached["hem"]):
                skirt = cached["hem"][idx]
                for j, sg in enumerate((1, -1)):
                    insert_drape(p, sg, silk[j], cached["silk"][idx, j])
        if hero.get("canvas_guest") and 112 < p.f < 160:
            # The dense skirt folds sit inside their low-poly cage. Give the two
            # final strides space at the hem without loosening the waistband.
            give = 0.018 * span(p.f, 112, 124, 147, 160)
            skirt = [
                [
                    V(pos) + V((sin(pi * k / 8), -cos(pi * k / 8), 0)) * give * (j / 6) ** 1.3
                    for k, pos in enumerate(row)
                ]
                for j, row in enumerate(skirt)
            ]
        insert_hem(p, skirt)
    if generate:
        path = build_root / "Cloth" / (opt("fabricdata", "traj") + ".npz")
        np.savez(
            path,
            first=min(actors),
            hem=np.float32(pts),
            silk=np.float32(sleeves),
            body=np.float32(sphere),
            root=np.float32(loc),
        )
