# SPDX-License-Identifier: GPL-3.0-or-later
def smaterial(name):
    m = D.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    return m, t


class Shader:
    def __init__(self, t):
        self.t = t
        self.row = {}

    def n(self, ty, x, y=None, label="", **kw):
        if y == None:
            y = self.row.get(x, 580)
            self.row[x] = y - 290
        return node(self.t, "ShaderNode" + ty, x * 210, y, label, **kw)

    def conn(self, n, *args):
        for i, v in enumerate(args):
            if v != None:
                plug(self.t, v, n.inputs[i])
        return n.outputs[0] if n.outputs else n

    def math(self, x, op, *a, clip=False, label=""):
        n = self.n("Math", x, label=label, operation=op)
        n.use_clamp = clip
        return self.conn(n, *a)

    def sep(self, x, v, idx=2):
        n = self.n("SeparateXYZ", x)
        self.conn(n, v)
        return n.outputs[idx]

    def dot(self, x, v, d):
        n = self.n("VectorMath", x, operation="DOT_PRODUCT")
        self.conn(n, v, d)
        return n.outputs[1]

    def ramp(self, x, v, low, hi, a, b, label=""):
        n = self.n("ValToRGB", x, label=label)
        cr = n.color_ramp
        cr.interpolation = "EASE"
        cr.elements[0].position = low
        cr.elements[0].color = rgb(a)
        cr.elements[1].position = hi
        cr.elements[1].color = rgb(b)
        return self.conn(n, v)

    def mix(self, x, op, a, b, f=1, label=""):
        n = self.n("MixRGB", x, blend_type=op, label=label)
        return self.conn(n, f, rgb(a) if type(a) == str else a, rgb(b) if type(b) == str else b)

    def color(self, x, h, label=""):
        n = self.n("RGB", x, label=label)
        n.outputs[0].default_value = rgb(h)
        return n.outputs[0]

    def val(self, x, num, label=""):
        n = self.n("Value", x, label=label)
        n.outputs[0].default_value = num
        return n.outputs[0]

    def emission(self, x, c, fac=1):
        return self.conn(self.n("Emission", x), rgb(c) if type(c) == str else c, fac)

    def finish(self, x, shader, alpha=None):
        if alpha != None:
            tr = self.n("BsdfTransparent", x)
            shader = self.conn(self.n("MixShader", x + 1), alpha, tr.outputs[0], shader)
            x += 2
        self.conn(self.n("OutputMaterial", x), shader)


def emat(name, color, strength=1):
    m, t = smaterial(name)
    g = Shader(t)
    g.finish(2, g.emission(1, color, strength))
    m.diffuse_color = rgb(color)
    return m


def gi(t, name, typ, io="INPUT"):
    return t.interface.new_socket(name=name, in_out=io, socket_type="NodeSocket" + typ)


# The active material groups are defined in lookdev.py.
def make_hero():
    global paints, ink
    paints = {k: buildpaint(k) for k in ["妆面", "华服", "霓发", "雪肤", "鎏金"]}
    mats = hero.data.materials
    typ = {
        0: "妆面",
        10: "霓发",
        12: "霓发",
        13: "华服",
        14: "华服",
        15: "雪肤",
        16: "鎏金",
        17: "鎏金",
        18: "鎏金",
        19: "鎏金",
        20: "雪肤",
        21: "华服",
        22: "华服",
        23: "雪肤",
        24: "雪肤",
        25: "华服",
        28: "华服",
        29: "华服",
    }
    for j, m in enumerate(list(mats)):
        img = next(
            n.image
            for n in m.node_tree.nodes
            if n.type == "TEX_IMAGE" and n.image and n.image.size[0] > 500
        )
        t = m.node_tree
        t.nodes.clear()
        g = Shader(t)
        tex = g.n("TexImage", 0, 390, image=img)
        tex.interpolation = "Linear"
        c = tex.outputs["Color"]
        if j in typ:
            paint = g.n("Group", 2, 350, node_tree=paints[typ[j]])
            c = g.conn(paint, c)
        if j == 6:
            c = g.mix(2, "MULTIPLY", c, (1.45, 1.24, 1.38, 1))
            c = g.mix(3, "ADD", c, (0.009, 0.004, 0.016, 1))
        if j == 5:
            c = g.mix(2, "MULTIPLY", c, (2.0, 2.0, 2.0, 1))
        if j == 3:
            c = g.mix(2, "MULTIPLY", c, "955478")
        if j == 2:
            c = g.mix(2, "ADD", c, (0.006, 0.002, 0.01, 1))
        if j == 4:
            c = g.mix(2, "MULTIPLY", c, (1.02, 0.968, 1.06, 1))
        if "lookdev" in arg:
            c = refine_feature(g, j, c, tex.outputs["Color"])
        alpha = None
        if j in (11, 26, 27):
            alpha = 0.0
        if j in (13, 14, 18, 21, 22, 25, 28, 29):
            alpha = tex.outputs["Alpha"]
        if j in (1, 2, 3, 5, 6, 9):
            alpha = tex.outputs["Alpha"]
        x0 = 10 if "lookdev" in arg and j in (2, 3, 4, 5, 6, 7) else 4
        g.finish(x0 + 1, g.emission(x0, c), alpha)
        if hasattr(m, "cycles"):
            m.cycles.emission_sampling = "NONE"
        m.use_backface_culling = False
    if "noink" not in arg:
        ink, t = smaterial("描边  ⁄  绛紫")
        g = Shader(t)
        ge = g.n("NewGeometry", 0)
        lp = g.n("LightPath", 0, -150)
        af = g.math(1, "MULTIPLY", ge.outputs["Backfacing"], lp.outputs["Is Camera Ray"])
        c = g.ramp(
            2, g.dot(1, ge.outputs["Normal"], vnorm((0.72, -0.3, 0.8))), -0.50, 0.65, "793554", "21162f"
        )
        g.finish(4, g.emission(3, c), af)
        ink.use_backface_culling = True
        if hasattr(ink, "cycles"):
            ink.cycles.emission_sampling = "NONE"
        clear, tmp = smaterial("轮廓  ⁄  留白")
        gs = Shader(tmp)
        gs.finish(1, gs.n("BsdfTransparent", 0).outputs[0])
        group = hero.vertex_groups.new(name="墨线权重")
        idxs = {}
        for p in hero.data.polygons:
            if p.material_index in (0, 10, 12, 13, 14, 15, 16, 17, 19, 21, 22, 23, 24, 25, 28):
                idxs.setdefault(p.material_index, set()).update(p.vertices)
        for idx, vs in idxs.items():
            group.add(
                list(vs),
                {0: 0.87, 10: 1.0, 12: 1.0, 13: 0.82, 23: 0.76, 24: 0.76, 19: 0.728, 28: 0.71}.get(
                    idx, 1.0
                ),
                "REPLACE",
            )
        # Only draw the silhouette of the face. The tiny mouth has its own shaded inner contour.
        if "lipedge" not in arg:
            lips = [
                i
                for i in idxs.get(0, ())
                if abs(hero.data.vertices[i].co.x) < 0.022
                and abs(hero.data.vertices[i].co.z - 1.351) < 0.010
                and hero.data.vertices[i].co.y < -0.093
            ]
            group.add(lips, 0.0, "REPLACE")
        outline = hero.copy()
        role.objects.link(outline)
        outline.name = "刻晴  ⁄  墨线"
        for slot in outline.material_slots:
            slot.link = "OBJECT"
            slot.material = ink
        # Rose bounce on exposed skin, indigo elsewhere
        skline = ink.copy()
        skline.name = "暖色轮廓  ⁄  肌肤"
        for n in skline.node_tree.nodes:
            if n.type == "VALTORGB":
                n.color_ramp.elements[0].color = rgb("a24c55")
                n.color_ramp.elements[1].color = rgb("783545")
        for j in (0, 15, 20, 23, 24):
            outline.material_slots[j].material = skline
        outline.visible_shadow = False
        outline.visible_diffuse = False
        outline.visible_glossy = False
        mk = outline.modifiers.new("限定线稿区域", "MASK")
        mk.vertex_group = group.name
        mk.threshold = 0.1
        solid = outline.modifiers.new("手绘轮廓  ⁄  距离补偿", "DISPLACE")
        solid.strength = opt("edge", 0.001, float)
        solid.direction = "NORMAL"
        solid.mid_level = 0
        solid.vertex_group = group.name
    return paints
