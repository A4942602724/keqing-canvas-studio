# SPDX-License-Identifier: GPL-3.0-or-later
"""只检查输入，不清空场景。可在 Blender 后台进程独立执行。"""

import bpy


def required_bones():
    names = set(["全ての親", "腰", "上半身", "上半身3", "上半身2", "首", "頭"])
    for side_ in [".L", ".R"]:
        names.update(
            n + side_ for n in ("目", "肩", "腕", "ひじ", "手首", "手捩", "手捩1", "手捩2", "手捩3")
        )
        names.update(
            digit + n + side_
            for digit in ("人指", "中指", "薬指", "小指", "親指")
            for n in ("０１２先" if digit == "親指" else "１２３先")
        )
        names.update(n + ext + side_ for n in ("足", "ひざ", "足首") for ext in ("", "D"))
        names.update("袖_%d_1%s" % (i, side_) for i in range(19))
    names.update("裙_%d_%d" % (i, j) for i in range(6) for j in range(16))
    return names


def check_input():
    if bpy.app.version[:2] < (5, 2):
        raise RuntimeError("Please use Blender 5.2 LTS")
    if not bpy.app.background:
        raise RuntimeError("Use a clean Blender --background process")
    obj = bpy.context.scene.objects.get("刻晴")
    if not obj or obj.type != "MESH":
        raise ValueError("找不到角色网格「刻晴」，见 docs/character.md")
    err = []
    if not obj.parent or obj.parent.type != "ARMATURE":
        err.append("网格父物体必须是骨架")
    else:
        missing = required_bones() - set(obj.parent.data.bones.keys())
        if missing:
            err.append("缺少骨骼 " + ", ".join(sorted(missing)))
        if not any(m.type == "ARMATURE" and m.object == obj.parent for m in obj.modifiers):
            err.append("需有指向父骨架的 Armature 修改器")
        if any(abs(v - 1) > 0.0001 for ob in (obj, obj.parent) for v in ob.scale):
            err.append("网格和骨架缩放必须是 (1,1,1)")
    keys = obj.data.shape_keys
    for k in ("あ２", "瞳小", "笑い", "怒り", "まばたき", "ジト目"):
        if not keys or k not in keys.key_blocks:
            err.append("缺少形态键 " + k)
    if not obj.data.uv_layers:
        err.append("需要原始基础色 UV")
    if len(obj.material_slots) != 30:
        err.append("需要 30 个按语义排列的材质槽")
    if len({m.as_pointer() for m in obj.data.materials if m}) != len(obj.material_slots):
        err.append("各材质槽需要独立的材质数据块")
    for j, m in enumerate(obj.data.materials):
        if (
            not m
            or not m.node_tree
            or not any(
                n.type == "TEX_IMAGE" and n.image and n.image.size[0] > 500 for n in m.node_tree.nodes
            )
        ):
            err.append("材质槽 %d 需要宽度大于 500 的基础色图像节点" % j)
    if err:
        raise ValueError("\n".join(err) + "\n见 docs/character.md")
    print(
        "ACTOR OK",
        len(obj.data.vertices),
        "vertices",
        len(obj.parent.data.bones),
        "bones",
        len(keys.key_blocks),
        "shape keys",
    )


if __name__ == "__main__" and "module" not in globals():
    check_input()
