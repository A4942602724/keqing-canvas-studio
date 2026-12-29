# SPDX-License-Identifier: GPL-3.0-or-later
"""原创示例「小墨」。在空场景中建模、绑定和生成表情，无需外部模型或贴图。
脚本只在独立后台进程运行。网格按造型区域生成，权重和材质槽与正式管线共享接口。
"""

from pathlib import Path
from math import sin, cos, pi, sqrt
import ast, json, os
import bpy, bmesh
import numpy as np
from mathutils import Vector as Vec

if not bpy.app.background:
    raise RuntimeError("Run through run.py in a clean background process")
root = Path(__file__).resolve().parents[1]
dest = Path(os.environ.get("CANVAS_BUILD", root / "Build" / "demo"))
dest.mkdir(exist_ok=True, parents=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
D = bpy.data
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
V = []
F = []
M = []
G = []
T = []
bones = {}


def bone(name, head, parent=None, tail=None):
    bones[name] = (Vec(head), Vec(tail) if tail is not None else Vec(head) + Vec((0, 0, 0.022)), parent)


def point(p, weight, tag=""):
    V.append(tuple(p))
    G.append({weight: 1.0} if isinstance(weight, str) else weight)
    T.append(tag)
    return len(V) - 1


def poly(indices, slot):
    F.append(indices)
    M.append(slot)


def strip(rows, mat, caps=True, wrap=True):
    n = len(rows[0])
    for j, (a, b) in enumerate(zip(rows, rows[1:])):
        for i in range(n if wrap else n - 1):
            u = (i + 1) % n
            poly((a[i], a[u], b[u], b[i]), mat(i, j) if callable(mat) else mat)
    if caps:
        poly(list(reversed(rows[0])), mat if type(mat) == int else mat(0, 0))
        poly(rows[-1], mat if type(mat) == int else mat(0, len(rows) - 2))


def frame(axis):
    a = Vec(axis).normalized()
    e = Vec((0, 0, 1)) if abs(a.z) < 0.91 else Vec((0, 1, 0))
    x = e.cross(a).normalized()
    return x, a.cross(x), a


def ell(c, rad, mat, group, tag="", axis=(0, 0, 1), n=18, m=12):
    x, y, z = frame(axis)
    rows = []
    for j in range(m + 1):
        a = -0.5 * pi + 0.022 + (pi - 0.044) * j / m
        p = Vec(c) + z * (rad[2] * sin(a))
        rows.append(
            [
                point(
                    p + (x * rad[0] * cos(2 * pi * i / n) + y * rad[1] * sin(2 * pi * i / n)) * cos(a),
                    group,
                    tag,
                )
                for i in range(n)
            ]
        )
    strip(rows, mat)


def tube(coords, radii, mat, group, tag="", n=10):
    rows = []
    x = None
    for j, (p, r) in enumerate(zip(coords, radii)):
        q = Vec(coords[min(j + 1, len(coords) - 1)]) - Vec(coords[max(j - 1, 0)])
        if x is None:
            x, y, a = frame(q)
        else:
            a = q.normalized()
            x = (x - a * x.dot(a)).normalized()
            y = a.cross(x)
        if isinstance(r, tuple):
            r, u = r
        else:
            u = r
        g = group[j] if isinstance(group, list) else group
        rows.append(
            [
                point(Vec(p) + x * r * cos(2 * pi * i / n) + y * u * sin(2 * pi * i / n), g, tag)
                for i in range(n)
            ]
        )
    strip(rows, mat)


def limb(a, b, ra, rb, mat, group, tag=""):
    a = Vec(a)
    b = Vec(b)
    q = (b - a).normalized()
    tube(
        [
            a - q * ra * 0.8,
            a - q * ra * 0.36,
            a,
            a.lerp(b, 0.32),
            a.lerp(b, 0.76),
            b,
            b + q * rb * 0.5,
            b + q * rb * 0.82,
        ],
        [
            ra * 0.29,
            ra * 0.9,
            ra,
            ra * 0.93 + rb * 0.07,
            ra * 0.36 + rb * 0.64,
            rb,
            rb * 0.83,
            rb * 0.23,
        ],
        mat,
        group,
        tag,
    )


def lathe(levels, mat, group, n=32):
    rows = []
    for j, (z, rx, ry, y) in enumerate(levels):
        g = group[j] if isinstance(group, list) else group
        rows.append(
            [point((rx * sin(2 * pi * i / n), y - ry * cos(2 * pi * i / n), z), g) for i in range(n)]
        )
    strip(rows, mat)


# Standing pose. Coordinates in metres, front = -Y, the actor's left = +X.
bone("全ての親", (0, 0, 0))
parent = "全ての親"
for name, z, y in [
    ("腰", 0.935, 0.014),
    ("上半身", 0.986, -0.041),
    ("上半身3", 1.045, -0.05),
    ("上半身2", 1.116, -0.043),
    ("首", 1.265, 0),
    ("頭", 1.35, -0.006),
]:
    bone(name, (0, y, z), parent)
    parent = name
head = "頭"
chest = "上半身2"
bone("下半身", (0, 0, 0.925), "腰")
for sg, suf in ((1, ".L"), (-1, ".R")):
    b = lambda a: a + suf
    shoulder = Vec((sg * 0.108, 0.005, 1.235))
    upper = Vec((sg * 0.79, 0, -0.613)).normalized()
    elbow = shoulder + upper * 0.218
    u = Vec((sg * 0.787, 0, -0.617)).normalized()
    w = elbow + u * 0.179
    palm = Vec((-sg * 0.617, 0, -0.787)).normalized()
    bone(b("目"), (0, -0.006, 1.411), head)
    bone(b("肩"), (0.025 * sg, 0, 1.25), chest, shoulder)
    bone(b("腕"), shoulder, b("肩"), elbow)
    bone(b("ひじ"), elbow, b("腕"), w)
    for j, num in enumerate(["1", "2", "3", ""]):
        bone(b("手捩" + num), elbow.lerp(w, (j + 1) / 5), b("ひじ"), w)
    bone(b("手首"), w, b("手捩"), w + u * 0.067)
    # Ivory puff sleeves, capped by a teal band.
    ell(shoulder.lerp(elbow, 0.23), (0.06, 0.059, 0.076), 13, b("腕"), axis=upper, n=22)
    tube(
        [shoulder.lerp(elbow, t) for t in (0.392, 0.418, 0.467, 0.48)],
        [0.054, 0.054, 0.046, 0.042],
        21,
        b("腕"),
    )
    tube([shoulder.lerp(elbow, t) for t in (0.433, 0.45)], [0.052, 0.05], 16, b("腕"))
    limb(shoulder.lerp(elbow, 0.33), elbow, 0.034, 0.027, 23, b("腕"))
    limb(elbow, w, 0.027, 0.0165, 23, b("ひじ"))
    tube(
        [elbow.lerp(w, t) for t in (0.84, 0.86, 0.90, 0.925)],
        [0.022, 0.022, 0.021, 0.019],
        17,
        b("手捩"),
    )

    # Hand spans are explicit so the same two-link and wrist solver can drive the fingers.
    def handpos(lateral, forward, depth=0):
        return w + u * forward + Vec((0, lateral, 0)) + palm * depth

    center = w + u * 0.041
    rows = []
    for z, ry, rz in (
        (-0.008, 0.009, 0.010),
        (0.006, 0.018, 0.015),
        (0.034, 0.029, 0.014),
        (0.053, 0.032, 0.012),
        (0.068, 0.030, 0.009),
        (0.074, 0.024, 0.004),
    ):
        rows.append(
            [
                point(handpos(ry * sin(a * pi / 8), z, rz * cos(a * pi / 8)), b("手首"))
                for a in range(16)
            ]
        )
    strip(rows, 24)
    for j, (digit, lateral, length) in enumerate(
        zip(
            ["人指", "中指", "薬指", "小指"],
            [-0.021, -0.0065, 0.008, 0.022],
            [0.069, 0.075, 0.069, 0.055],
        )
    ):
        start = 0.066 - (0.007 if j == 3 else 0)
        fingers = [
            handpos(lateral * (1 + 0.13 * t), start + length * t, -0.002 * sin(t * pi))
            for t in (0, 0.43, 0.74, 1)
        ]
        segment = b("手首")
        for k, label in enumerate("１２３先"):
            name = b(digit + label)
            end = fingers[k + 1] if k < 3 else fingers[k] + u * 0.004
            bone(name, fingers[k], segment, end)
            if k < 3:
                rr = (0.0082, 0.0074, 0.0066, 0.0059)
                limb(fingers[k], end if k < 2 else end - u * 0.0048, rr[k], rr[k + 1], 24, name)
            segment = name
    thumb = [
        handpos(l, z, d)
        for l, z, d in [
            (-0.012, 0.014, 0.002),
            (-0.028, 0.034, 0.01),
            (-0.038, 0.051, 0.021),
            (-0.045, 0.068, 0.029),
        ]
    ]
    segment = b("手首")
    for k, label in enumerate("０１２先"):
        name = b("親指" + label)
        end = thumb[k + 1] if k < 3 else thumb[k] + u * 0.004
        bone(name, thumb[k], segment, end)
        if k < 3:
            limb(thumb[k], end, 0.014 - 0.002 * k, 0.011 - 0.0016 * k, 24, name)
        segment = name
    hip = (sg * 0.075, -0.022, 0.9)
    knee = (sg * 0.053, -0.018, 0.509)
    ankle = (sg * 0.037, 0.008, 0.106)
    for plus in ("", "D"):
        bone(b("足" + plus), hip, "下半身", knee)
        bone(b("ひざ" + plus), knee, b("足" + plus), ankle)
        bone(b("足首" + plus), ankle, b("ひざ" + plus), (sg * 0.038, -0.086, 0.055))
    limb(Vec(hip).lerp(Vec(knee), 0.17), knee, 0.055, 0.045, 28, b("足"))
    limb(knee, ankle, 0.045, 0.029, 28, b("ひざ"))
    shoe = Vec(ankle)
    ell(shoe + Vec((0, -0.046, -0.044)), (0.047, 0.106, 0.052), 25, b("足首"))
    ell(shoe + Vec((0, -0.046, -0.084)), (0.049, 0.109, 0.019), 21, b("足首"))
    ell(shoe, (0.042, 0.045, 0.059), 25, b("足首"))
    tube([shoe + Vec((0, 0, z)) for z in (0.035, 0.048)], [0.045, 0.046], 17, b("足首"))
    # The sleeve control chains are part of the interface even on a short sleeve.
    g = b("腕")
    for j in range(19):
        t = j / 18
        name = b("袖_" + str(j) + "_1")
        bone(name, (sg * (0.16 - 0.06 * t), 0.074 + 0.37 * t, 1.17 - 0.41 * t), g)
        g = name
    # A pair of short, animated locks.
    g = head
    for j in range(4):
        name = b("侧髪_" + str(j) + "_1")
        bone(name, (0.105 * sg, -0.046, 1.462 - 0.041 * j), g)
        g = name
    lock = [
        (sg * x, y, z)
        for x, y, z in (
            (0.102, -0.044, 1.478),
            (0.107, -0.057, 1.427),
            (0.109, -0.052, 1.367),
            (0.112, -0.06, 1.315),
            (0.098, -0.074, 1.285),
        )
    ]
    tube(
        lock,
        [0.021, 0.021, 0.018, 0.011, 0.0006],
        10,
        [b("侧髪_" + str(k) + "_1") for k in [0, 0, 1, 2, 3]],
    )
    ell((sg * 0.108, -0.004, 1.384), (0.019, 0.015, 0.026), 15, head)
    ell((sg * 0.114, -0.02, 1.349), (0.009, 0.009, 0.015), 16, head)
# Body, rounded collar and ribbon.
lathe(
    [
        (0.903, 0.119, 0.088, -0.012),
        (0.977, 0.111, 0.085, -0.02),
        (1.054, 0.098, 0.082, -0.024),
        (1.137, 0.12, 0.092, -0.025),
        (1.218, 0.136, 0.08, -0.008),
        (1.248, 0.112, 0.066, -0.001),
        (1.263, 0.055, 0.046, -0.001),
    ],
    21,
    ["腰", "腰", "上半身3", chest, chest, chest, chest],
)
limb((0, 0, 1.238), (0, -0.008, 1.365), 0.044, 0.039, 15, "首")
for sg in [-1, 1]:
    ell((0.037 * sg, -0.075, 1.236), (0.05, 0.017, 0.032), 13, chest, axis=(0.42 * sg, 0, 1))
    ell((sg * 0.028, -0.093, 1.205), (0.024, 0.015, 0.037), 22, chest, axis=(sg, 0.2, 0.5))
    tube(
        [(0.012 * sg, -0.098, 1.201), (0.02 * sg, -0.117, 1.146), (0.037 * sg, -0.113, 1.102)],
        [0.013, 0.012, 0.007],
        22,
        chest,
    )
ell((0, -0.111, 1.202), (0.014, 0.012, 0.014), 17, chest)
lathe(
    [(0.968, 0.136, 0.113, -0.02), (0.994, 0.129, 0.106, -0.02), (1.024, 0.12, 0.102, -0.02)], 22, "腰"
)
ell((0, -0.129, 0.995), (0.024, 0.011, 0.017), 16, "腰")


def pleat(t, a):
    r = 1 + 0.064 * t * sin(a * 16)
    return Vec(
        (
            sin(a) * (0.112 + 0.115 * t) * r,
            -0.019 - cos(a) * (0.09 + 0.098 * t) * r,
            1.013 - 0.347 * t + 0.006 * t * cos(a * 8),
        )
    )


for i in range(16):
    parent = "下半身"
    for j in range(6):
        name = "裙_%d_%d" % (j, i)
        bone(name, pleat(j / 6, i * pi / 8), parent, pleat((j + 1) / 6, i * pi / 8))
        parent = name
rows = []
for k, t in enumerate((0, 1 / 6, 2 / 6, 3 / 6, 4 / 6, 5 / 6, 0.913, 0.932, 0.953, 1)):
    ring = []
    for i in range(64):
        j = min(5, int(t * 6 + 0.001))
        q = i % 4 / 4
        weights = {"裙_%d_%d" % (j, i // 4): 1 - q, "裙_%d_%d" % (j, (i // 4 + 1) % 16): q}
        ring.append(point(pleat(t, i * pi / 32), weights))
    rows.append(ring)
strip(rows, lambda i, j: 16 if j == 6 else 13 if j == 8 else 21, False)


# Head and hair. The fringe is built from curved, tapered locks.
def surface(x, z):
    return -0.006 - 0.114 * sqrt(max(0.03, 1 - (x / 0.117) ** 2 - ((z - 1.411) / 0.137) ** 2))


ell((0, -0.006, 1.411), (0.117, 0.114, 0.137), 0, head, n=56, m=36)
tube(
    [(u, surface(u, z) - 0.0008, z) for u, z in [(-0.0018, 1.379), (-0.0024, 1.376), (0.0013, 1.375)]],
    [0.0002, 0.0012, 0.0003],
    1,
    head,
    n=8,
)
# Back of bob and asymmetric fringe, decorated with a small four-petal pin.
ell((0, 0.045, 1.429), (0.138, 0.108, 0.149), 10, head, n=44, m=26)
ell((0, 0.007, 1.483), (0.135, 0.129, 0.107), 10, head, n=42, m=22)
for i in range(-7, 8):
    a = i * pi / 12
    x = 0.119 * sin(a)
    y = 0.115 * cos(a)
    tube(
        [
            (x * 0.89, y * 0.78, 1.513),
            (x * 1.01, y * 0.97, 1.43),
            (x * 1.02, y * 1.08 + 0.012, 1.345),
            (x * 1.1, y + 0.007, 1.299 - 0.009 * cos(i * 1.2)),
            (x * 0.94, y * 0.93, 1.287 - 0.009 * cos(i * 1.2)),
        ],
        [0.025, 0.0255, 0.023, 0.015, 0.0009],
        12,
        head,
        n=14,
    )
for lower, from_x, length, lean in [
    (-0.105, -0.065, 1.419, 0.008),
    (-0.075, -0.052, 1.438, 0.021),
    (-0.038, -0.024, 1.433, 0.028),
    (-0.006, 0.005, 1.423, 0.02),
    (0.025, 0.031, 1.443, 0.015),
    (0.065, 0.033, 1.433, -0.011),
    (0.105, 0.071, 1.424, -0.005),
]:
    pts = []
    for t in (0, 0.29, 0.6, 0.82, 1):
        x = from_x + (lower - from_x) * t + lean * sin(t * pi)
        z = 1.563 + (length - 1.563) * t
        y = -0.006 - 0.121 * sqrt(max(0.08, 1 - (x / 0.138) ** 2 - ((z - 1.45) / 0.138) ** 2))
        pts.append((x, y, z))
    tube(pts, [0.013, 0.028, 0.027, 0.018, 0.00075], 10, head, n=16)
for a in [0, pi / 2, pi, 3 * pi / 2]:
    ell(
        (0.094 + 0.015 * cos(a), -0.111, 1.475 + 0.015 * sin(a)),
        (0.008, 0.007, 0.012),
        16,
        head,
        axis=(cos(a), 0, sin(a)),
    )
ell((0.094, -0.12, 1.475), (0.008, 0.006, 0.008), 22, head)
# Each eye contains a white, a dark iris, a lower reflection and two catchlights.
for sg, suf in ((1, ".L"), (-1, ".R")):
    x = sg * 0.045
    z = 1.403

    def disc(dx, dz, rx, rz, mat, tag, depth, group=head):
        if tag == "iris":
            group = {group: 0.32, head: 0.68}
        rows = []
        for r in (0.001, 0.36, 0.75, 1.0):
            ring = []
            for k in range(32):
                a = pi * k / 16
                u = x + sg * dx + rx * r * cos(a)
                v = z + dz + rz * r * sin(a)
                ring.append(point((u, surface(u, v) - depth, v), group, tag))
            rows.append(ring)
        strip(rows, mat, False)

    disc(0, 0, 0.027, 0.0195, 4, "eye", 0.0019)
    disc(-0.001, 0.0005, 0.0162, 0.0186, 6, "iris", 0.0036, "目" + suf)
    disc(-0.001, -0.009, 0.0115, 0.0068, 17, "iris", 0.0043, "目" + suf)
    disc(-0.0015, 0.0021, 0.0082, 0.013, 2, "iris", 0.0049, "目" + suf)
    disc(-0.006, 0.008, 0.0048, 0.0054, 5, "iris", 0.0055, "目" + suf)
    disc(0.006, -0.008, 0.0025, 0.0026, 5, "iris", 0.0057, "目" + suf)

    def feature(samples, radii, mat, tag):
        path = [(sg * u, surface(u, h) - 0.0068, h) for u, h in samples]
        tube(path, radii, mat, head, tag)

    feature(
        [
            (0.016, 1.403),
            (0.023, 1.413),
            (0.034, 1.421),
            (0.048, 1.422),
            (0.063, 1.417),
            (0.072, 1.405),
            (0.079, 1.41),
        ],
        [0.0005, 0.0019, 0.00265, 0.0032, 0.0033, 0.003, 0.00045],
        2,
        "lash",
    )
    feature(
        [(0.02, 1.436), (0.036, 1.441), (0.046, 1.442), (0.061, 1.44), (0.071, 1.436)],
        [0.001, 0.00185, 0.0019, 0.0014, 0.00035],
        3,
        "brow",
    )
# Small curved mouth, with the same neutral centre as the production close-up.
rows = []
for j in range(17):
    s = j / 8 - 1
    x = 0.014 * s
    z = 1.35112 + 0.0009 * s * s
    ring = []
    for k in range(10):
        theta = k * pi / 5
        ring.append(
            point(
                (
                    x,
                    surface(x, z) - 0.002 + 0.00055 * cos(theta),
                    z + (0.0004 + 0.0008 * (1 - s * s)) * sin(theta),
                ),
                head,
                "lip",
            )
        )
    rows.append(ring)
strip(rows, 7)

# Construct the armature without any importer or plugin.
arm_data = D.armatures.new("Paper Rig")
arm = D.objects.new("Paper Rig", arm_data)
scene.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm
arm.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
for name, (h, t, parent) in bones.items():
    e = arm_data.edit_bones.new(name)
    e.head = h
    e.tail = t
    if parent:
        e.parent = arm_data.edit_bones[parent]
bpy.ops.object.mode_set(mode="OBJECT")
mesh = D.meshes.new("小墨 | 练习模型")
mesh.from_pydata(V, [], F)
mesh.update()
if mesh.validate():
    raise ValueError("Invalid sample geometry")
obj = D.objects.new("刻晴", mesh)
obj["paper_actor"] = True
obj["canvas_guest"] = (
    True  # Use the contact offsets calibrated for this face, hairpin and pleated skirt.
)
scene.collection.objects.link(obj)
obj.parent = arm
mod = obj.modifiers.new("蒙皮", "ARMATURE")
mod.object = arm
for bn in bones:
    obj.vertex_groups.new(name=bn)
for i, weights in enumerate(G):
    for bn, w in weights.items():
        if w:
            obj.vertex_groups[bn].add([i], w, "REPLACE")
# A programmatic palette is packed in the generated .blend.
slots = [
    "颜",
    "饰",
    "睫",
    "眉",
    "白目",
    "目光",
    "目",
    "口舌",
    "齿",
    "星目",
    "髪",
    "额外发片",
    "发尾",
    "袖",
    "披帛",
    "首",
    "金边",
    "琥珀",
    "扣",
    "发饰",
    "甲",
    "衣",
    "结",
    "肤",
    "手",
    "鞋",
    "留空A",
    "留空B",
    "袜",
    "纱",
]
palette = "ffe3cc d89783 322034 644139 fffbfa fffcf0 36576b 83344a fff5eb fbeb82 314766 111128 273c55 fff3d7 d3e4f5 ffdaba f4be4c f29231 65b5a4 e16b51 ffddd0 26676b d94b40 ffdfcc ffe3d2 4f3236 202036 302045 27354e 6cb9ae".split()
bm = bmesh.new()
bm.from_mesh(mesh)
bm.faces.ensure_lookup_table()
for j, s in enumerate(M):
    face = bm.faces[j]
    face.material_index = s
    face.smooth = True
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
bm.to_mesh(mesh)
bm.free()
mesh.update()
atlas = D.images.new("Pocket palette", width=512, height=512, alpha=True)
atlas.colorspace_settings.name = "sRGB"
a = np.ones((512, 512, 4), np.float32)
for j, h in enumerate(palette):
    c = np.array([int(h[k : k + 2], 16) for k in (0, 2, 4)], float) / 255.0
    a[(j // 8) * 128 : ((j // 8) + 1) * 128, (j % 8) * 64 : (j % 8 + 1) * 64, :3] = c
atlas.pixels.foreach_set(a.ravel())
atlas.update()
atlas.pack()
uv = mesh.uv_layers.new(name="Palette")
for j, name in enumerate(slots):
    m = D.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = tuple(float(z) ** 2.2 for z in a[j // 8 * 128, j % 8 * 64, :3]) + (1.0,)
    tree = m.node_tree
    t = tree.nodes.new("ShaderNodeTexImage")
    t.image = atlas
    tree.nodes.active = t
    tree.links.new(
        t.outputs["Color"],
        next(v for v in tree.nodes if v.type == "BSDF_PRINCIPLED").inputs["Base Color"],
    )
    mesh.materials.append(m)
for face in mesh.polygons:
    j = face.material_index
    for ix in face.loop_indices:
        uv.data[ix].uv = ((j % 8 + 0.5) / 8, (j // 8 + 0.5) / 4)

# Shape keys on the example have their own topology. The public production
# scripts still build the two lip targets on the compatible local mesh.
obj.shape_key_add(name="Basis")
base = np.asarray(V, dtype=np.float32)
tags = np.array(T)
eye = np.isin(tags, ["eye", "iris"])
iris = tags == "iris"
lash = tags == "lash"
brow = tags == "brow"
lip = tags == "lip"
x, y, z = base.T


def target(key, shift):
    k = obj.shape_key_add(name=key, from_mix=False)
    k.data.foreach_set("co", np.ascontiguousarray(base + shift, dtype=np.float32).ravel())
    k.value = 0


tree = ast.parse((root / "Source" / "controls.py").read_text(encoding="utf-8-sig"))
mapping = next(
    ast.literal_eval(n.value)
    for n in tree.body
    if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and n.targets[0].id == "expr"
)
for tag, name in list(mapping.items()) + [
    ("narrowLip", "抬眼 · 放松唇线"),
    ("tinyOval", "抬眼 · 竖椭圆"),
]:
    off = np.zeros_like(base)
    dx, dy, dz = off.T
    if tag in ("blink", "joy", "wink", "winkR", "flat", "squint", "wide", "soft", "sharp", "tired"):
        w = {
            "flat": 0.51,
            "squint": 0.24,
            "wide": -0.23,
            "soft": 0.22,
            "sharp": 0.21,
            "tired": 0.37,
        }.get(tag, 1.0)
        ok = (x > 0) if tag == "wink" else (x < 0) if tag == "winkR" else np.ones_like(x, dtype=bool)
        region = eye & ok
        line = lash & ok
        dz[region] = -(z[region] - 1.403) * w * 0.999
        rings = base[line].reshape((-1, 10, 3)).mean(axis=1)
        s = (np.abs(rings[:, 0]) - 0.045) / 0.031
        if w == 1:
            dy[region] = 0.018
            dz[line] = np.repeat(
                1.403 + (0.010 if tag == "joy" else -0.003) * (1 - s * s) - rings[:, 2], 10
            )
            dy[line] = -0.0017
        else:
            dz[line] = -0.018 * w
    if tag == "pin":
        dx[iris] = -(x[iris] - 0.044 * np.sign(x[iris])) * 0.42
        dz[iris] = -(z[iris] - 1.403) * 0.42
    if tag in ("brow", "worry", "focus", "ranger", "archR", "high", "low", "left", "right", "arch"):
        region = brow.copy()
        if tag in ("right", "ranger", "archR"):
            region &= x < 0
        if tag in ("left", "arch"):
            region &= x > 0
        axis = (np.abs(x[region]) - 0.05) / 0.03
        dz[region] = {"high": 0.011, "low": -0.007, "right": 0.011, "left": 0.011}.get(
            tag, ((0.011 if tag in ("brow", "focus", "ranger") else -0.01) * axis) - 0.002
        )
    if tag in (
        "a",
        "a2",
        "u",
        "o",
        "u2",
        "happy",
        "beam",
        "grin",
        "sweet",
        "sm",
        "sad",
        "m",
        "pout",
        "tinyOval",
        "narrowLip",
    ):
        u = x[lip] / 0.014
        rim = np.sqrt(np.clip(1 - u * u, 0, 1))
        edge = np.sin((np.arange(np.count_nonzero(lip)) % 10) * pi / 5)
        if tag in ("tinyOval", "narrowLip"):
            dz[lip] = 1.35112 - z[lip] + edge * rim * (0.0027 if tag == "tinyOval" else 0.0003)
            dx[lip] = -x[lip] * 0.855
        elif tag in ("pout", "m"):
            dx[lip] = -x[lip] * 0.28
        elif tag in ("sm", "sad", "sweet", "grin"):
            dz[lip] = (0.005 if tag != "sad" else -0.006) * (u * u - 0.30)
        else:
            dz[lip] = (
                edge * rim * (0.012 if tag in ("happy", "beam") else 0.008)
                - 0.003 * rim
                + 0.004 * u * u
            )
            if tag in ("o", "u", "u2"):
                dx[lip] = -x[lip] * 0.43
    target(name, off)
scene.render.fps = 30
bpy.context.view_layer.update()
assert all(x in arm.pose.bones for x in bones)
assert len(obj.data.materials) == 30 and len(V) == len(mesh.vertices)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(dest / "actor.blend"), compress=True)
print(
    "RESULT",
    json.dumps(
        {
            "model": "Ink",
            "bones": len(bones),
            "vertices": len(V),
            "faces": len(F),
            "keys": len(mesh.shape_keys.key_blocks),
        }
    ),
)
