# SPDX-License-Identifier: GPL-3.0-or-later
# Units in metres, time code begins on frame 1. Blocking sheets can be edited here.
torsoKeys = []
eyeKeys = []
faceKeys = []
blinkKeys = []
cameraKeys = []
armKeys = {1: [], -1: []}
floorZ = 1.153
railY = -0.308


def body(f, x, y, z, yaw, turn, bow, tilt, hpan, hbow, htilt, lift=0):
    torsoKeys.append((f, x, y, z, yaw, turn, bow, tilt, hpan, hbow, htilt, lift))


def look(f, yaw=0, bow=0):
    eyeKeys.append((f, yaw, bow))


expr = {
    "a2": "あ２",
    "u2": "い２",
    "sweet": "にやり３",
    "ranger": "真面目右",
    "archR": "困る右",
    "sl": "にこり左",
    "sr": "にこり右",
    "eyeRise": "眼角上",
    "eyeFall": "眼角下",
    "sm": "口角上げ",
    "sad": "口角下げ",
    "a": "あ",
    "o": "お",
    "e": "え",
    "grin": "にやり",
    "happy": "ワ",
    "u": "う",
    "m": "ん",
    "cat": "ω",
    "beam": "にやり２",
    "pout": "口横狭め",
    "blink": "まばたき",
    "joy": "笑い",
    "wink": "ウィンク",
    "winkR": "ウィンク右",
    "wide": "びっくり",
    "tired": "じと目",
    "sorrow": "悲しむ",
    "squint": "下眼上",
    "sharp": "怒り目",
    "flat": "ジト目",
    "focus": "真面目",
    "worry": "困る",
    "soft": "にこり",
    "brow": "怒り",
    "shy": "恥ずかしい",
    "high": "上",
    "low": "下",
    "left": "上左",
    "right": "上右",
    "arch": "困る左",
    "star": "星目",
    "pin": "瞳小",
    "dim": "ハイライト消",
}


def face(f, **settings):
    faceKeys.append((f, *(settings.get(name, 0) for name in expr)))


def blink(*frames):
    for f in frames:
        blinkKeys.extend([(f - 2, 0), (f - 1, 0.43), (f, 1), (f + 1, 0.96), (f + 2, 0.46), (f + 4, 0)])


def lens(f, x, y, z, width, az=0, el=0, roll=0, mm=70, focus=0, apert=7):
    cameraKeys.append((f, x, y, z, width, az, el, roll, mm, focus, apert))


# Direction of fingers and inward palm normal, mirrored from character left.
handstyle = {
    "lo": ((0.22, -0.21, -1), (-1, 0.19, -0.12)),
    "soft": ((0.35, -0.62, -0.83), (-1, 0.15, -0.44)),
    "float": ((0.44, -1, -0.2), (-0.22, 0.02, -1)),
    "side": ((1, 0, -0.15), (0, -0.48, -1)),
    "T": ((1, -0.06, -0.03), (0, 0.13, -1)),
    "waist": ((-0.65, 0.26, -0.9), (-0.84, 0.51, 0.52)),
    "lift": ((-0.32, -0.81, 0.58), (-0.36, 0.66, 0.86)),
    "hair": ((-0.25, 0.08, 1), (-1, 0.43, -0.15)),
    "touch": ((-0.37, 0.28, 1), (-0.53, 1, -0.2)),
    "peek": ((-0.62, 0.2, 0.84), (0, 1, -0.3)),
    "ear": ((-0.24, 0.47, 0.92), (-0.85, 0.7, -0.2)),
    "V": ((-0.22, -0.15, 1), (-0.12, -1, 0)),
    "Vwide": ((0.29, -0.23, 1), (-0.13, -1, 0.2)),
    "hello": ((0.18, -0.08, 1), (-0.33, -1, -0.04)),
    "open": ((-0.3, -1, 0.41), (-0.35, -0.62, 0.75)),
    "shield": ((-0.83, 0.4, 0.47), (-0.3, 0.5, -1)),
    "grasp": ((-0.45, -0.68, 0.72), (0.58, 0.7, 0.65)),
    "hold": ((-0.48, 0.02, 0.9), (0.86, 0.71, 0.31)),
    "reach": ((-0.21, -1, 0.04), (-0.85, -0.08, -0.5)),
    "tap": ((-0.84, -0.44, 0.28), (-0.3, 0.01, -1)),
    "point": ((-0.98, -0.08, 0.12), (-0.12, 0.1, -1)),
    "lock": ((-0.7, -0.6, -0.66), (-0.25, 0.86, -0.45)),
    "hang": ((-0.08, -0.59, -0.94), (0, 0.87, -0.72)),
    "edge": ((-0.15, -0.98, -0.39), (-0.02, 0.52, -1)),
    "hook": ((-0.27, -0.72, -0.85), (-0.21, 0.6, -0.67)),
    "pinch": ((-0.45, -0.45, -0.94), (-0.65, 0.8, -0.22)),
    "plunge": ((-0.31, -0.18, -1), (-0.28, 1, -0.17)),
    "drag": ((-0.84, -0.06, -0.52), (-0.53, 0.06, -0.95)),
    "scoop": ((-0.67, -0.53, 0.6), (-0.44, 0.85, 0.53)),
    "cup": ((-0.95, -0.19, 0.26), (0.2, 0.37, 1)),
    "press": ((-0.95, -0.21, -0.18), (0.15, 0.08, -1)),
    "swat": ((-0.25, -0.9, 0.45), (-0.4, -0.5, -0.78)),
    "bash": ((-0.58, 0.58, 0.69), (0.13, 0.92, -0.52)),
}
fingers = {
    "rest": (15, 21, 27, 33, 13, 2.7),
    "loose": (6, 14, 18, 28, 9, 4.4),
    "spread": (-5, -1, 4, 7, -4, 8.7),
    "flat": (2, 4, 4, 4, 2, 2),
    "tug": (42, 53, 60, 66, 42, 3),
    "fist": (75, 80, 82, 87, 40, 2),
    "pinch": (33, 47, 52, 59, 35, 5),
    "hair": (17, 24, 32, 39, 18, 6),
    "V": (-4, -3, 79, 84, 49, 20),
    "curl": (35, 42, 48, 58, 28, 4),
    "point": (-3, 65, 73, 79, 44, 3.8),
    "hint": (2, 35, 48, 55, 31, 4),
    "edge": (33, 35, 38, 40, 10, 4.5),
    "wrap": (59, 60, 63, 63, 30, 2.6),
    "palm": (8, 11, 15, 19, 7, 6.5),
    "hush": (-2, 50, 70, 74, 35, 5),
    "brush": (-3, 7, 26, 35, 9, 5.5),
}
elbows = {
    "lo": (0.33, 0.92, -0.31),
    "out": (1, 0.44, -0.46),
    "trail": (0.68, 0.8, 0.04),
    "side": (0.33, 0.27, -1),
    "up": (0.59, 0.21, -1),
    "front": (0.95, 0.04, -0.68),
    "hug": (0.96, -0.07, -0.27),
    "high": (1, 0.05, 0.17),
    "dip": (0.93, -0.12, 0.52),
    "tip": (0.66, -0.32, -0.94),
    "wide": (1, 0.25, -0.19),
    "back": (0.71, 0.93, -0.65),
    "low": (0.28, -0.07, -1),
}


def arm(sg, f, x, y, z, pose="lo", grip="rest", pole="lo", spin=0):
    D0, N = handstyle[pose] if isinstance(pose, str) else pose

    def mir(v):
        return V((sg * v[0], v[1], v[2]))

    gf = fingers[grip] if isinstance(grip, str) else grip
    elbow = mir(elbows[pole] if isinstance(pole, str) else pole)
    hm = (
        Q(mir(D0).normalized(), sg * rad(spin)).to_matrix()
        @ basis(mir(D0), mir(N))
        @ basis((sg * 0.787, 0, -0.617), (-sg * 0.617, 0, -0.787)).transposed()
    )
    armKeys[sg].append((f, (sg * x, y, z, *elbow, *gf), hm.to_quaternion()))


def both(f, *args):
    for sg in side:
        arm(sg, f, *args)


def L(f, *args):
    arm(1, f, *args)


def Rt(f, *args):
    arm(-1, f, *args)


class HandTrack:
    def __init__(self, sg):
        data = sorted(armKeys[sg], key=lambda x: x[0])
        self.ch = Track([(f, *params) for f, params, q in data])
        self.q = [v[2] for v in data]
        for i in range(1, len(self.q)):
            if self.q[i - 1].dot(self.q[i]) < 0:
                self.q[i].negate()

    def eval(self, f):
        rows = self.ch.frames
        i = bisect.bisect_right(rows, f) - 1
        if i < 0:
            q = self.q[0]
        elif i >= len(rows) - 1:
            q = self.q[-1]
        else:
            u = clamp((f - rows[i]) / (rows[i + 1] - rows[i]))
            q = self.q[i].slerp(self.q[i + 1], 0.8 * ease(u) + 0.2 * u)
        return self.ch(f), q.to_matrix()
