# SPDX-License-Identifier: GPL-3.0-or-later
# Look-up only. Two additive blendshapes run on the original face, lip lining and teeth mesh.
def lip_shape():
    expr.update(narrowLip="抬眼 · 放松唇线", tinyOval="抬眼 · 竖椭圆")
    n = len(hero.data.vertices)

    def k0(name):
        a = np.empty((n, 3), dtype=np.float32)
        sk[name].data.foreach_get("co", a.ravel())
        return a.astype(float) * 1000

    B = k0(0)
    A = k0("あ２")
    mask = np.zeros(n, np.int32) - 1
    for poly in hero.data.polygons:
        if poly.material_index in (0, 7, 8):
            mask[list(poly.vertices)] = poly.material_index
    skin = mask == 0
    lip = mask == 7
    X, Y, H = A.T
    U, V0, W = B.T
    # Map the open oral loop to a small ellipse around the relaxed lip center.
    # Lateral compression dissolves into the cheek and the point of the chin.
    r0 = np.sqrt((X / 15.08) ** 2 + ((H - 1345.2) / 12.06) ** 2)

    def fade(x, a, b):
        t = np.clip((x - a) / (b - a), 0, 1)
        return t * t * (3 - 2 * t)

    radius = np.maximum(abs(U) / 32, abs(W - 1351.0) / 15.1)
    r1 = np.maximum(r0 - 0.98, 0)
    rim = (1 - fade(r1, 0.06, 1.14)) * (1 - fade(radius, 0.54, 1.46)) * (1 - fade(V0, -101, -85))
    rim = np.where(skin, rim, np.where(lip, 1.0, 0.0))
    small = opt("lipw", 3.93, float) * 0.5
    tall = opt("liph", 5.35, float) * 0.5
    for key, active in [("narrowLip", 0.0), ("tinyOval", 1.0)]:
        vec = B.copy()
        target = np.stack(
            [X * small / 15.08, np.zeros_like(X), 1351.12 + (H - 1345.2) * tall / 12.06], axis=-1
        )
        rnd = (np.clip(r0, 0.63, 1.3) - 1.0) * (1 - fade(abs(r0 - 1.0), 0.1, 0.36)) * 0.971
        target[:, 0] /= 1 + rnd
        target[:, 2] = 1351.12 + (target[:, 2] - 1351.12) / (1 + rnd)
        slope = (target[:, 2] - 1351.12) * -0.057
        target[:, 1] = -113.91 + slope + 0.016 * (target[:, 0] ** 2)
        # Keep the lining behind the seam, with a smooth recess.
        depth = np.maximum(0.0, V0 + 111.3 - 0.019 * U**2)
        seam = (abs(W - 1351.134) < 0.42) & (V0 < -107.79) & (abs(U) < 13.19)
        depth = np.where(seam, 0, depth)
        target[:, 1] += depth * 0.75
        tight = np.stack(
            [
                U * small / 13.05,
                -113.91 + 0.017 * (U * small / 13.05) ** 2 - 0.12 * (W - 1351.1) + depth * 0.75,
                W,
            ],
            axis=-1,
        )
        # Aperture opens concentrically. The lower edge never slides sideways.
        collapsed = target.copy()
        rad = np.sqrt((X / 15.08) ** 2 + ((H - 1345.2) / 12.06) ** 2)
        soft = 0.041 + 0.86 * fade(abs(rad - 1), 0.053, 0.5)
        collapsed[:, 0] *= soft
        collapsed[:, 2] = 1351.12 + (target[:, 2] - 1351.12) * soft
        target = target * active + collapsed * (1 - active)
        vec = B + (target - B) * rim[:, None]
        # Give the profile a gentle curve through the lip ridge.
        if active:
            partial = skin & (rim > 0)
            vec[partial, 1] -= 0.35 * rim[partial] * (1.0 - rim[partial])
        teeth = mask == 8
        vec[teeth, 1] += 5.25
        vec[teeth, 2] += np.sign(A[teeth, 2] - 1345.2) * 2.78 * active
        m = hero.shape_key_add(name=expr[key], from_mix=False)
        m.value = 0.0
        m.data.foreach_set("co", np.ascontiguousarray(vec * 0.001, dtype=np.float32).ravel())


if hero.get("paper_actor"):
    expr.update(narrowLip="抬眼 · 放松唇线", tinyOval="抬眼 · 竖椭圆")
else:
    lip_shape()


def tiny_reaction(f, vals):
    hold = span(f, 128, 132.7, 156.5, 161) if f < 180 else span(f, 2234, 2239.2, 2260.4, 2266)
    if hold <= 0:
        return
    for k in (
        "sm",
        "sad",
        "a",
        "a2",
        "o",
        "e",
        "u",
        "u2",
        "sweet",
        "grin",
        "cat",
        "m",
        "pout",
        "happy",
        "beam",
        "arc",
        "crook",
    ):
        vals[k] *= 1 - hold
    o = (span(f, 128, 138, 151, 161) if f < 180 else span(f, 2234, 2244, 2255, 2266)) * 0.973
    vals["tinyOval"] = o * hold
    vals["narrowLip"] = (1.0 - o) * hold


def soften_lip(g, c):
    if hero.get("paper_actor"):
        return c
    # Soft vermilion edge. Dissolve the neutral texture while inhaling,
    # keeping the corners of the resting lips stationary.
    for i in range(14, 24):
        g.row[i] = -2140
    p = g.n("UVMap", 14, label="唇心")
    p.uv_map = face_uv
    uv = p.outputs[0]
    qx = g.math(16, "SUBTRACT", g.sep(15, uv, 0), 0.5)
    qz = g.math(16, "SUBTRACT", g.sep(15, uv, 1), 0.30444)
    d0 = g.math(17, "MULTIPLY", qx, qx)
    d1 = g.math(17, "MULTIPLY", qz, qz)
    alpha = shape(g, 19, g.math(18, "MULTIPLY_ADD", d1, 5.44, d0), 0.0061, 0.00333)
    fade0 = g.val(18, 0.0, "唇心 · 吸气")
    for i, r0 in (
        (1, 0),
        (125, 0),
        (127, 0.09),
        (128, 0.218),
        (129, 0.43),
        (130, 0.663),
        (131, 0.842),
        (132, 0.947),
        (133, 1),
        (156, 1),
        (157, 0.96),
        (158, 0.846),
        (159, 0.665),
        (160, 0.421),
        (161, 0.213),
        (162, 0.072),
        (164, 0),
    ):
        fade0.default_value = r0
        fade0.keyframe_insert("default_value", frame=i)
    return g.mix(23, "MIX", c, "ced0d3", g.math(22, "MULTIPLY", alpha, fade0))
