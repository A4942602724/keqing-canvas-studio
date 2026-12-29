# SPDX-License-Identifier: GPL-3.0-or-later
anchorKeys = []


# 时点，落脚中心 x，参照地面 y，像素/米，距屏深度，屈膝，骨盆角，胸转，俯身，侧倾，视线方向（相对骨盆），俯仰，歪头，耸肩
def A(f, x, y, size, z, yaw, turn, bow, tilt, pan, nod, cant, lift=0, depth=-0.24):
    anchorKeys.append((f, x, y, size, depth))
    body(f, 0, 0, z, yaw, turn, bow, tilt, pan, nod, cant, lift)


def eye(*rows):
    for row in rows:
        look(*row)


def armsBoth(rows):
    for row in rows:
        both(*row)


def setarm(side, rows):
    for row in rows:
        arm(side, *row)


fold = ((-1, 0.2, 0.108), (-0.06, 0.92, -0.33))
fore = (0.95, -0.58, -0.69)
foldtop = (0.87, -0.33, -0.41)


def folded(f):
    Rt(f, -0.043, -0.226, 1.056, fold, (21, 24, 27, 27, 18, 1.1), fore)
    L(f, -0.055, -0.253, 1.165, fold, (23, 28, 31, 33, 20, 1.1), foldtop)


def relax(f):
    Rt(f, 0.172, -0.045, 0.883, "lo", "rest", "lo")
    L(f, 0.18, -0.062, 0.884, "lo", "loose", "out")


def leftHip(f):
    L(f, 0.171, -0.045, 0.89, "lo", "rest", "lo")


def rightHip(f):
    Rt(f, 0.171, -0.045, 0.89, "lo", "rest", "lo")


def G(f, x, sz, waist, yaw, turn, bow, tilt, pan, nod, cant, shrug=0, z=0):
    A(
        f,
        x,
        barline + sz * waist,
        sz,
        z,
        yaw - (360 if f >= 571 else 0),
        turn,
        bow,
        tilt,
        pan,
        nod,
        cant,
        shrug,
    )


def atface(rows):
    for f, args in rows:
        face(f, **args)


def tipArm(sg, f, v=0.2):
    arm(sg, f, 0.15, -0.259, 1.185 + v * 0.12, ((0.22, -0.93, v), (-0.43, 0.41, -1)), "hint", "side")
