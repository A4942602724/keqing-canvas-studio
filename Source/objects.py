# SPDX-License-Identifier: GPL-3.0-or-later
propscol = ct("03   界面  ⁄  真实遮挡")


def flatmask(name, mat):
    a = rawmesh(name, [(0, 0, 0), (1, 0, 0), (1, 0, -1), (0, 0, -1)], [(0, 1, 2, 3)], mat, propscol)
    a.display_type = "WIRE"
    return a


def cameraCard(o, seq, label):
    tr = []
    sc = []
    ro = []
    for f, (x, y, wi, he, dep) in seq.items():
        p = actors[f]
        D0 = dep
        ux = (x - p.cx) / p.fl
        uy = (p.cy - y) / p.fl
        pos = (1.28 + ux * D0, (p.ac + p.asn * uy) * D0, 0.72 + (-p.asn + uy * p.ac) * D0)
        tr.append((f, *pos))
        sc.append((f, wi * D0 / p.fl, 1, he * D0 / p.fl))
        ro.append((f, -p.pitch, 0, 0))
    channel(o, "location", tr, label, 0.0000005)
    channel(o, "scale", sc, label, 0.0000005)
    channel(o, "rotation_euler", ro, label, 0.0000005)


m, t = smaterial("窗口  ⁄  镂空遮罩")
g = Shader(t)
g.finish(1, g.n("Holdout", 0).outputs[0])
bar = flatmask("窗口  ⁄  上沿", m)
rail = flatmask("任务栏  ⁄  下沿", m)
maskR = flatmask("窗口  ⁄  右沿", m)
uibar = {}
footer = {}
uiedge = {}
for f, p in actors.items():
    b0 = beat_at(f)
    x, y0, wi, he, ht = window(b0)
    # depth is measured along the optical axis, independent from world Y
    dist = p.D - 0.19 + 0.075 * span(f, 149, 163, 166, 178) + 0.35 * ramp(f, 186, 209)
    uibar[f] = (x, y0 if f <= 220 else -500, wi, ht, dist)
    uiedge[f] = (x + wi if f < 209 else 4000, y0, 2750, 2200, dist)
    footer[f] = (
        -64,
        1368 + 72 * (1 - ramp(f, 164, 180)) if f >= 164 else 1441,
        2688,
        2300,
        0.33 if b0 < 401 else p.D - 0.55 + 0.267 * span(b0, 607, 619, 710, 725),
    )
cameraCard(bar, uibar, "玻璃")
cameraCard(rail, footer, "前缘")
cameraCard(maskR, uiedge, "边框")


# Use only the diffuse map from the packed character in the game lighting layer.
# This is separate from the soft, warm lighting layer in the desktop shot.
def nightlife(g, base, j, desktop):
    geom = g.n("NewGeometry", 1, -1400)
    N = geom.outputs["Normal"]
    I = geom.outputs["Incoming"]
    ndl = g.dot(2, N, vnorm((0.46, -0.68, 0.87)))
    ndv = g.dot(2, N, I)
    lit = shape(g, 3, ndl, -0.025, 0.038, "以月光分色")
    rim = shape(g, 3, ndv, 0.13, 0.015, "边缘")
    bal = (0.69, 0.78, 0.966, 1)
    low = (0.491, 0.579, 0.762, 1)
    ground = (0.0014, 0.0028, 0.0075, 1)
    strength = 0.21
    src = base
    if j in (10, 12):
        bal = (0.596, 0.751, 1.026, 1)
        low = (0.269, 0.321, 0.704, 1)
        ground = (0.0014, 0.0053, 0.016, 1)
        lit = shape(g, 4, ndl, -0.110, -0.075, "发梢反光")
        strength = 0.165
    elif j in (0, 15, 20, 23, 24):
        bal = (0.626, 0.739, 0.847, 1)
        low = (0.47, 0.31, 0.422, 1)
        ground = (0.003, 0.003, 0.004, 1)
        if j == 0:
            lit = 0.982
            strength = 0.0
            src = g.mix(4, "MIX", base, desktop, 0.102)
        else:
            lit = shape(g, 3, ndl, -0.18, -0.098, "体表")
            strength = 0.05
    elif j in (1, 2, 3, 4, 5, 6, 7, 8, 9):
        bal = (0.78, 0.793, 0.962, 1)
        low = bal
        ground = (0.0, 0.0005, 0.002, 1)
        strength = 0
        if j == 6:
            src = g.mix(3, "MIX", base, desktop, 0.28)
            bal = (0.497, 0.521, 0.79, 1)
            low = bal
        if j == 5:
            bal = (0.856, 0.927, 1.08, 1)
            low = bal
    elif j in (19, 25, 28):
        bal = (0.606, 0.769, 0.933, 1)
        low = (0.325, 0.385, 0.546, 1)
        ground = (0.0037, 0.0048, 0.009, 1)
        strength = 0.04
    else:
        bal = (0.609, 0.744, 0.936, 1)
        low = (0.261, 0.425, 0.641, 1)
        ground = (0.0002, 0.001, 0.0048, 1)
        strength = 0.086
    if j in (10, 12):
        luminance = g.conn(g.n("RGBToBW", 3), base)
        strand = shape(g, 4, luminance, 0.347, 0.572)
        src = g.mix(5, "ADD", src, (0.132, 0.151, 0.177, 1), strand)
    if j == 0:
        uv = g.n("UVMap", 1)
        uv.uv_map = face_uv
        uvv = g.conn(g.n("VectorMath", 2, operation="SUBTRACT"), uv.outputs[0], (0.499, 0.443, 0))
        uvv = g.conn(g.n("VectorMath", 3, operation="MULTIPLY"), uvv, (78, 40, 0))
        nose = shape(g, 5, g.dot(4, uvv, uvv), 1.0, 0.32)
        src = g.mix(6, "MULTIPLY", src, (0.90, 0.696, 0.788, 1), nose)
    if j in (13, 14, 16, 17, 18, 19, 21, 22, 25, 28, 29):
        # richer midnight blues; retain gold embroideries
        src = g.mix(4, "MULTIPLY", src, g.mix(3, "ADD", (0.519, 0.494, 0.59, 1), src, 0.986))
    night = g.mix(5, "MULTIPLY", src, g.mix(4, "MIX", low, bal, lit))
    night = g.mix(6, "ADD", night, ground)
    if strength:
        night = g.mix(7, "ADD", night, (0.006, 0.024, 0.061, 1), g.math(5, "MULTIPLY", rim, strength))
    return night


def keylight(n):
    for ff, value in ((1, 1.0), (185, 1.0), (193, 0.93), (204, 0.566), (216, 0.144), (228, 0.0)):
        n.default_value = value
        n.keyframe_insert("default_value", frame=ff)


for j, m in enumerate(hero.data.materials):
    t = m.node_tree
    base = next(n.outputs["Color"] for n in list(t.nodes) if n.type == "TEX_IMAGE")
    for n in list(t.nodes):
        if n.type != "EMISSION" or not n.inputs[0].is_linked:
            continue
        source = n.inputs[0].links[0].from_socket
        G0 = Shader(t)
        for k in range(14):
            G0.row[k] = -1650
        prof = nightlife(G0, base, j, source)
        if j == 0:
            prof = soften_lip(G0, prof)
        if j in (0, 15, 20, 23, 24):
            source = G0.mix(8, "MIX", source, base, 0.39)
        if j == 0:
            source = rose_tint(G0, daylight_lip(G0, source))
        if j in (10, 12):
            source = G0.mix(8, "MIX", source, base, 0.124)
        m0 = G0.mix(9, "MIX", source, prof, 1, "璃月  ⁄  夜色")
        plug(t, m0, n.inputs[0])
        keylight(m0.node.inputs[0])
for n in list(ink.node_tree.nodes):
    if n.type == "EMISSION":
        c = n.inputs[0].links[0].from_socket
        g = Shader(ink.node_tree)
        m0 = g.mix(2, "MIX", c, "130e27", 1, "夜线")
        plug(ink.node_tree, m0, n.inputs[0])
        keylight(m0.node.inputs[0])
for ob in (hero, rig, root, bar, rail, maskR):
    ob["短片"] = "一起画画"
