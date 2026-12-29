# SPDX-License-Identifier: GPL-3.0-or-later
# 新增的三个小表情只移动原模型的顶点。睫毛跟上下眼皮，虹膜和眼神光共用放缩轴。
def response_keys():
    expr.update(arc="嘴角 · 弯起", crook="嘴角 · 会意", bright="眼神 · 欣喜")
    n = len(hero.data.vertices)

    def points_of(key):
        a = np.zeros((n, 3), np.float32)
        sk[key].data.foreach_get("co", a.ravel())
        return a.astype(np.float64) * 1000

    B = points_of(0)
    X, Y, Z = B.T
    mask = np.full(n, -1, np.int16)
    for poly in hero.data.polygons:
        if poly.material_index in (0, 5, 6, 7, 8):
            mask[list(poly.vertices)] = poly.material_index

    def fade(a, b, x):
        t = np.clip((x - a) / (b - a), 0, 1)
        return t * t * (3 - 2 * t)

    def delta(name, v):
        k = hero.shape_key_add(name=expr[name], from_mix=False)
        k.value = 0.0
        k.data.foreach_set("co", np.ascontiguousarray((v + B) * 0.001, dtype=np.float32).ravel())

    weight = (
        (1 - fade(12.6, 29.0, abs(X)))
        * (1 - fade(2.0, 13.6, abs(Z - 1351.12)))
        * (1 - fade(-109, -91, Y))
    )
    weight = np.where((mask == 0) | (mask == 7), weight, 0.0)
    u = np.clip(X / 13.0, -1, 1)
    # 嘴角向上唇心略降，轻轻牵动两侧皮肤。原本的嘴角只有约半毫米的变化。
    dz = (3.54 * u * u - 0.48) * weight
    dx = weight * X * 0.135
    dy = 0.088 * u * dx - 0.045 * dz
    delta("arc", np.stack((dx, dy, dz), axis=1))
    delta("crook", np.stack((0.58 * weight, 0.069 * weight * u, 1.61 * weight * u), axis=1))
    # 从原有的缩瞳目标沿反方向走很小一步，保留眼球曲面与原有高光。
    change = (B - points_of("瞳小")) * 0.164
    change[~np.isin(mask, (5, 6))] = 0
    delta("bright", change)


response_keys()


def daylight_lip(g, c):
    if hero.get("paper_actor"):
        return c
    # 只有红心成形的这一小段，角色原有的唇线才在太阳光下退去。
    for j in range(14, 35):
        g.row[j] = -3950
    p = g.n("UVMap", 14, label="心形 · 唇心")
    p.uv_map = face_uv
    uv = p.outputs[0]
    dx = g.math(16, "SUBTRACT", g.sep(15, uv, 0), 0.5)
    dy = g.math(16, "SUBTRACT", g.sep(15, uv, 1), 0.30444)
    aa = g.math(17, "MULTIPLY", dx, dx)
    bb = g.math(17, "MULTIPLY", dy, dy)
    fade = shape(g, 19, g.math(18, "MULTIPLY_ADD", bb, 5.44, aa), 0.00584, 0.00333)
    pulse = g.val(18, 0.0, "爱心 · 轻启唇")
    for f, y in (
        (1, 0),
        (2232, 0),
        (2234, 0.14),
        (2236, 0.52),
        (2238, 0.873),
        (2240, 1),
        (2260, 1),
        (2262, 0.90),
        (2264, 0.58),
        (2266, 0.2),
        (2269, 0),
        (2610, 0),
    ):
        pulse.default_value = y
        pulse.keyframe_insert("default_value", frame=frame_at(f))
    return g.mix(23, "MIX", c, "ffecde", g.math(22, "MULTIPLY", fade, pulse))


def rose_tint(g, c):
    # 借用原妆面同一层透明晕染。随骨骼、面部形变和明暗变化，只有爱心的后半程。
    tint, low, shine = fields(g, 23, "Makeup", title="颊色 · 沿原妆面")
    rose = g.val(25, 0.0, "红心 · 淡粉")
    for f, v in (
        (1, 0),
        (2212, 0),
        (2234, 0),
        (2241, 0.19),
        (2250, 0.62),
        (2259, 1),
        (2266, 0.913),
        (2271, 0.61),
        (2275, 0.151),
        (2278, 0),
        (2610, 0),
    ):
        rose.default_value = v * opt("rose", 0.102, float)
        rose.keyframe_insert("default_value", frame=frame_at(f))
    tint = g.math(26, "POWER", tint, 0.86)
    fc = g.math(27, "MULTIPLY", tint, rose)
    return g.mix(28, "MULTIPLY", c, (1.014, 0.395, 0.90, 1), fc, "随肤色晕开")
