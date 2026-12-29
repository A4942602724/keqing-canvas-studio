# SPDX-License-Identifier: GPL-3.0-or-later
# Four colour keys. All rays are evaluated in Cycles. No screen-space grade on the UI.
mode = opt("mode", "H")


def pick(a, b, c, d):
    return a if mode == "H" else [a, b, c, d]["ABCD".index(mode)]


ink_scale = 1.426 if mode == "H" else pick(0.93, 1.82, 1.04, 0.8)
fieldmaps = {}


def read_field(name):
    if name not in fieldmaps:
        im = D.images.load(str(build_root / "Fields" / (name + ".png")))
        im.colorspace_settings.name = "Non-Color"
        im.pack()
        fieldmaps[name] = im
    return fieldmaps[name]


def anatomy():
    # Custom orthographic UV to keep painterly features attached to the face even at a sharp turn.
    uv = hero.data.uv_layers.new(name="妆面  ⁄  五官坐标", do_init=False)
    for i in hero.data.loops:
        v = hero.data.vertices[i.vertex_index].co
        uv.data[i.index].uv = (0.5 + 4 * v.x, 0.5 + 4 * (v.z - 1.4))
    hero.data.uv_layers.active_index = 0
    hero.data.uv_layers[0].active_render = True
    return uv.name


face_uv = anatomy()


def fields(g, x, im, uv=None, title=""):
    if uv is None:
        uv0 = g.n("UVMap", x - 1)
        uv0.uv_map = face_uv
        uv = uv0.outputs[0]
    tx = g.n("TexImage", x, label=title)
    tx.image = read_field(im)
    tx.extension = "EXTEND"
    f = g.conn(tx, uv)
    n = g.n("SeparateColor", x + 1)
    g.conn(n, f)
    return n.outputs[:3]


def shape(g, x, v, a, b, title=""):
    if a > b:
        return g.math(x + 1, "SUBTRACT", 1, shape(g, x, v, b, a, title))
    return g.math(x, "MULTIPLY_ADD", v, 1 / (b - a), -a / (b - a), clip=True, label=title)


def refine_feature(g, j, c, base):
    if j == 6:
        uv = g.n("TexCoord", 0, -200).outputs["UV"]
        off = g.conn(g.n("VectorMath", 1, operation="SUBTRACT"), uv, (0.875, 0.833, 0))
        off = g.conn(g.n("VectorMath", 2, operation="MULTIPLY"), off, (8.376, 6.12, 1))
        arc, ice, stars = fields(g, 3, "EyeCrystal", off, "虹膜  ⁄  光斑")
        c = g.mix(5, "MULTIPLY", c, pick("eee2ed", "dabee4", "efecff", "e7ddff"))
        c = g.mix(
            6,
            "ADD",
            c,
            pick(
                (0.18, 0.033, 0.032, 1),
                (0.31, 0.044, 0.012, 1),
                (0.418, 0.082, 0.037, 1),
                (0.46, 0.128, 0.078, 1),
            ),
            arc,
        )
        c = g.mix(
            7,
            "ADD",
            c,
            pick(
                (0.015, 0.008, 0.042, 1),
                (0.005, 0.002, 0.01, 1),
                (0.034, 0.056, 0.20, 1),
                (0.016, 0.028, 0.17, 1),
            ),
            ice,
        )
        c = g.mix(
            8,
            "ADD",
            c,
            pick(
                (0.3, 0.19, 0.072, 1), (0.2, 0.15, 0.15, 1), (2.3, 1.79, 1.16, 1), (1.45, 0.82, 0.43, 1)
            ),
            stars,
        )
    if j == 5:
        c = g.mix(2, "MULTIPLY", c, (1.6, 1.6, 1.6, 1))
    if j == 4:
        c = g.mix(2, "MULTIPLY", c, pick("fffaff", "fff4ea", "e5daf8", "ffeffa"))
    if j == 7:
        c = g.mix(3, "MULTIPLY", c, pick("ffc8d8", "ebafb8", "eaa3d1", "fdb3ce"))
    if j == 2:
        c = g.mix(
            3,
            "ADD",
            base,
            pick(
                (0.003, 0.001, 0.012, 1),
                (0.0, 0.0, 0.002, 1),
                (0.01, 0.002, 0.017, 1),
                (0.024, 0.003, 0.012, 1),
            ),
        )
    if j == 3:
        c = g.mix(2, "MULTIPLY", base, pick("7b3f75", "501937", "492654", "89516b"))
    return c


mainkey = (
    (0.627, -0.633, 0.603)
    if mode == "H"
    else pick((0.53, -0.69, 0.625), (0.717, -0.61, 0.6), (0.76, -0.315, 0.56), (0.52, -0.60, 0.92))
)


def buildpaint(style):
    t = D.node_groups.new("霓光  ⁄  " + style, "ShaderNodeTree")
    gi(t, "原画", "Color")
    gi(t, "颜色", "Color", "OUTPUT")
    g = Shader(t)
    inp = node(t, "NodeGroupInput", 0, 890)
    result = node(t, "NodeGroupOutput", 3910, 580)
    base = inp.outputs[0]
    geom = g.n("NewGeometry", 0, 235)
    N = geom.outputs["Normal"]
    I = geom.outputs["Incoming"]
    ndl = g.dot(1, N, vnorm(mainkey))
    ndv = g.dot(1, N, I)
    ike = g.dot(1, N, vnorm((-0.81, 0.053, 0.57)))
    # Separate rim lights, light-to-shadow transition and occlusion per material.
    edge = shape(g, 2, ndv, pick(0.34, 0.37, 0.56, 0.43), pick(0.13, 0.28, 0.08, 0.135), "边缘")
    warm = g.math(4, "MULTIPLY", edge, shape(g, 2, ndl, 0.16, 0.58, "主光边缘"))
    cool = g.math(4, "MULTIPLY", edge, shape(g, 2, ike, 0.26, 0.78, "蓝色轮廓"))
    full = shape(g, 2, ndl, 0.33, 1)
    if style == "妆面":
        left, fringe1, fringe2 = fields(g, 1, "FaceDir", title="面部分界与发束投影")
        tint, low, shine = fields(g, 1, "Makeup", title="妆色与反光")
        direction = g.val(3, 0.26, "侧向光角")
        sign0 = g.val(3, 1, "左右")
        sun = g.val(3, 0.83, "照度")
        other = g.math(3, "SUBTRACT", 1, left)
        orient = g.mix(4, "MIX", other, left, sign0)
        lit = g.math(5, "SUBTRACT", orient, direction)
        if mode == "C":
            uv = g.n("UVMap", 1)
            uv.uv_map = face_uv
            acc = g.math(3, "MULTIPLY_ADD", g.sep(2, uv.outputs[0], 1), 0.378, -0.172)
            lit = g.math(5, "ADD", lit, acc)
        f = pick(0.05, 0.009, 0.042, 0.107) if mode != "H" else 0.036
        band = shape(g, 6, lit, -f, f, "面部转折")
        sh = g.mix(
            7,
            "MIX",
            pick("ffb9b2", "fb9e98", "b97cad", "eea6bc"),
            pick(
                (1.04, 1.01, 1, 1),
                (1.126, 1.036, 1.032, 1),
                (1.17, 0.95, 0.82, 1),
                (1.118, 0.972, 1.066, 1),
            ),
            band,
        )
        fringe = g.mix(4, "MIX", fringe1, fringe2, sign0)
        shade = shape(g, 5, fringe, 0.062, 0.98)
        sh = g.mix(8, "MULTIPLY", sh, pick("ffe2e7", "f7b7be", "e7a9ce", "f6d3e5"), shade)
        h = g.mix(3, "MIX", base, "fff4ec", pick(0.058, 0.39, 0.06, 0.135))
        h = g.mix(
            4,
            "MIX",
            h,
            pick("ff8073", "ff7458", "ff806c", "ff647a"),
            g.math(3, "MULTIPLY", tint, pick(0.145, 0.104, 0.25, 0.302)),
        )
        c = g.mix(9, "MULTIPLY", h, sh)
        c = g.mix(10, "MULTIPLY", c, pick("d57968", "b05b59", "bc5b7b", "c0556b"), low)
        c = g.mix(
            11,
            "ADD",
            c,
            pick(
                (0.27, 0.13, 0.17, 1),
                (0.35, 0.29, 0.11, 1),
                (0.71, 0.51, 0.41, 1),
                (0.69, 0.50, 0.46, 1),
            ),
            shine,
        )
        if mode in "CD":
            c = g.mix(
                12,
                "MULTIPLY",
                c,
                g.mix(7, "MIX", pick("ffffff", "ffffff", "d1bbf1", "efdcf4"), "ffffff", sun),
            )
        a, b = (
            pick(
                (0.31, 0.187, 0.13, 1),
                (0.123, 0.088, 0.03, 1),
                (0.98, 0.556, 0.24, 1),
                (0.62, 0.41, 0.36, 1),
            ),
            pick(
                (0.041, 0.07, 0.144, 1),
                (0.046, 0.038, 0.055, 1),
                (0.133, 0.244, 0.72, 1),
                (0.048, 0.111, 0.34, 1),
            ),
        )
    elif style == "霓发":
        lum = g.conn(g.n("RGBToBW", 1), base)
        low = g.color(2, "5d437f", "发根暗色")
        mid = g.color(2, "b6a3f1", "发丝固有色")
        chroma = g.mix(4, "MIX", low, mid, g.math(2, "MULTIPLY", lum, 2.41, clip=True))
        gleam = g.val(2, 1, "发丝光泽")
        keep = g.val(3, 0.36, "原图强度")
        over = g.math(3, "MULTIPLY", g.math(2, "SUBTRACT", lum, 0.41, clip=True), gleam)
        chroma = g.mix(5, "ADD", chroma, (0.7, 0.59, 1, 1), over)
        h = g.mix(
            6,
            "MIX",
            chroma,
            base,
            g.math(4, "MULTIPLY", keep, 1.56 if mode == "H" else pick(1.97, 0.66, 0.87, 1.23)),
        )
        df = shape(
            g,
            2,
            ndl,
            *(
                (0.104, 0.129)
                if mode == "H"
                else pick((-0.003, 0.077), (0.16, 0.183), (0.184, 0.283), (-0.059, 0.112))
            ),
            "第一层影",
        )
        shade = g.mix(
            3,
            "MIX",
            "9576b1" if mode == "H" else pick("b597cb", "8162a1", "795c9c", "ae8fc8"),
            pick(
                (1.12, 1.088, 1.056, 1),
                (1.192, 1.101, 0.98, 1),
                (1.136, 0.897, 0.976, 1),
                (1.14, 1.054, 1.1, 1),
            ),
            df,
        )
        c = g.mix(7, "MULTIPLY", h, shade)
        if mode in "BCDH":
            sh = shape(
                g,
                3,
                ndl,
                *pick((-0.34, -0.12), (-0.56, -0.545), (-0.66, -0.197), (-0.582, -0.094)),
                "第二层影",
            )
            c = g.mix(
                8,
                "MULTIPLY",
                c,
                g.mix(
                    5,
                    "MIX",
                    "dfc0e5" if mode == "H" else pick("ffffff", "ca9fc3", "9f90cd", "d7c2ea"),
                    "ffffff",
                    sh,
                ),
            )
        glyph, gloss, strands = fields(g, 2, "HairBrush", title="发束  ⁄  断笔与光带")
        soft = g.math(5, "MULTIPLY", gloss, pick(0.025, 0.003, 0.134, 0.137))
        brush = g.math(5, "MULTIPLY", glyph, 0.339 if mode == "H" else pick(0.135, 0.534, 0.453, 0.233))
        fine = g.math(5, "MULTIPLY", strands, pick(0.01, 0, 0.039, 0.101))
        brush = g.math(6, "ADD", soft, g.math(6, "ADD", brush, fine))
        brush = g.math(
            7, "MULTIPLY", gleam, g.math(7, "MULTIPLY", brush, g.math(5, "MULTIPLY_ADD", df, 0.71, 0.29))
        )
        c = g.mix(9, "ADD", c, pick("ecdefc", "fff2d4", "ffb57f", "ffe3ec"), brush)
        if mode in "CD":
            c = g.mix(
                10,
                "ADD",
                c,
                pick((0, 0, 0, 1), (0, 0, 0, 1), (0.211, 0.056, 0.021, 1), (0.113, 0.072, 0.104, 1)),
                g.math(6, "MULTIPLY", gleam, g.math(5, "POWER", full, 1.4)),
            )
        delum = g.math(3, "POWER", gleam, 0.284)
        warm = g.math(6, "MULTIPLY", warm, delum)
        cool = g.math(6, "MULTIPLY", cool, delum)
        a, b = (
            pick(
                (0.367, 0.24, 0.37, 1),
                (0.645, 0.459, 0.36, 1),
                (2.08, 0.99, 0.505, 1),
                (1.25, 0.763, 0.814, 1),
            ),
            pick(
                (0.097, 0.14, 0.304, 1),
                (0.26, 0.159, 0.322, 1),
                (0.217, 0.6, 1.67, 1),
                (0.296, 0.406, 0.935, 1),
            ),
        )
    elif style == "雪肤":
        band = shape(
            g, 2, ndl, *pick((-0.02, 0.065), (0.092, 0.107), (0.095, 0.20), (-0.113, 0.06)), "体表明暗"
        )
        shade = g.mix(
            4,
            "MIX",
            pick("ffb1b0", "f39387", "bb77a4", "f9a4b6"),
            pick(
                (1.07, 1.02, 1.02, 1),
                (1.125, 1.066, 1.093, 1),
                (1.2, 0.92, 0.79, 1),
                (1.14, 1.0, 1.08, 1),
            ),
            band,
        )
        c = g.mix(5, "MULTIPLY", base, shade)
        a, b = (
            pick(
                (0.25, 0.146, 0.106, 1),
                (0.24, 0.168, 0.09, 1),
                (0.96, 0.557, 0.235, 1),
                (0.736, 0.498, 0.332, 1),
            ),
            pick(
                (0.044, 0.079, 0.11, 1),
                (0.06, 0.06, 0.095, 1),
                (0.121, 0.308, 0.727, 1),
                (0.094, 0.141, 0.223, 1),
            ),
        )
    else:
        gold = style == "鎏金"
        wide = shape(
            g,
            2,
            ndl,
            *(
                (0.109, 0.134)
                if mode == "H"
                else pick((0.021, 0.074), (0.149, 0.173), (0.122, 0.232), (-0.085, 0.149))
            ),
            "织物明暗",
        )
        shade = g.mix(
            3,
            "MIX",
            "8c6999" if mode == "H" else pick("b294b3", "80628c", "8254a4", "9a7cad"),
            (1.47, 1.315, 1.19, 1)
            if gold
            else pick(
                (1.13, 1.123, 1.135, 1),
                (1.37, 1.112, 1.081, 1),
                (1.394, 1.013, 0.911, 1),
                (1.203, 1.141, 1.285, 1),
            ),
            wide,
        )
        c = g.mix(5, "MULTIPLY", base, shade)
        c = g.mix(
            6,
            "ADD",
            c,
            pick(
                (0.003, 0.002, 0.007, 1),
                (0.001, 0.0003, 0.002, 1),
                (0.001, 0.002, 0.011, 1),
                (0.006, 0.003, 0.022, 1),
            ),
        )
        spec = shape(g, 4, ndl, *pick((0.851, 0.979), (0.916, 0.933), (0.77, 0.969), (0.68, 0.976)))
        c = g.mix(
            7,
            "ADD",
            c,
            (0.79, 0.596, 0.27, 1)
            if gold
            else pick(
                (0.019, 0.014, 0.023, 1),
                (0.046, 0.017, 0.026, 1),
                (0.094, 0.033, 0.016, 1),
                (0.056, 0.031, 0.083, 1),
            ),
            spec,
        )
        a, b = (
            pick(
                (0.331, 0.198, 0.138, 1),
                (0.367, 0.182, 0.127, 1),
                (1.54, 0.763, 0.29, 1),
                (0.731, 0.459, 0.421, 1),
            ),
            pick(
                (0.048, 0.093, 0.19, 1),
                (0.128, 0.136, 0.197, 1),
                (0.135, 0.323, 1.25, 1),
                (0.235, 0.32, 0.65, 1),
            ),
        )
    if "noao" not in arg and style != "妆面" and mode != "B":
        ao = g.n("AmbientOcclusion", 8, -680, "贴近暗部")
        ao.samples = opt("ao", 3, int)
        ao.only_local = True
        ao.inputs["Distance"].default_value = pick(0.014, 0.012, 0.022, 0.022)
        at = g.mix(
            9,
            "MIX",
            pick("deb1bd", "ffc4bd", "a96aa4", "da7998")
            if style == "雪肤"
            else pick("c3afd9", "baadcf", "7255a4", "805d9f"),
            "ffffff",
            ao.outputs["AO"],
        )
        c = g.mix(13, "MULTIPLY", c, at)
    c = g.mix(14, "ADD", c, a, warm, "金色反光")
    c = g.mix(15, "ADD", c, b, cool, "蓝色反光")
    plug(t, c, result.inputs[0])
    result.location = (3400, 530)
    return t


def art_direction():
    # Stylized graphic boundaries, baked from each actual head orientation.
    t = paints["妆面"]
    rows = {name: [] for name in ["侧向光角", "左右", "照度"]}
    for f, p in actors.items():
        sun = p.mat["頭"].transposed() @ vnorm(mainkey)
        sideAngle = abs(math.atan2(sun.x, -sun.y))
        edge = clamp(
            pick(0.055, 0.102, 0.115, 0.052) + sideAngle * pick(0.207, 0.21, 0.232, 0.22), 0.052, 0.96
        )
        sign = ease((sun.x + 0.059) / 0.118)
        for k, v in zip(rows, [edge, sign, clamp(-sun.y + 0.45)]):
            rows[k].append((f, v))
    for k, v in rows.items():
        channel(t.nodes[k].outputs[0], "default_value", v, "妆面跟光", 0.0004)
    line = D.objects["刻晴  ⁄  墨线"]
    m = line.modifiers[-1]
    a = line.animation_data.action
    for layer in a.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for curve in bag.fcurves:
                    if "strength" in curve.data_path:
                        for k in curve.keyframe_points:
                            k.co.y *= ink_scale
                            k.handle_left.y *= ink_scale
                            k.handle_right.y *= ink_scale
                        curve.update()
    t = ink.node_tree
    for n in t.nodes:
        if n.type == "VALTORGB":
            n.color_ramp.elements[0].color = rgb(
                "57233e" if mode == "H" else pick("703959", "34172d", "65335d", "9f4461")
            )
            n.color_ramp.elements[1].color = rgb(
                "241933" if mode == "H" else pick("332540", "160e24", "211435", "4b2950")
            )
