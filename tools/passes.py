# SPDX-License-Identifier: GPL-3.0-or-later
"""Explain the toon shader with four Cycles renders of a single fixed pose.
All temporary edits are made in this separate, unsaved Blender process.
"""

from pathlib import Path
import sys
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Source"))
from devices import select_device

if not bpy.app.background:
    raise RuntimeError("Background use only")
folder, which, device = sys.argv[sys.argv.index("--") + 1 :]
output = Path(folder).resolve()
output.mkdir(exist_ok=True, parents=True)
scene = bpy.context.scene
select_device(scene, device)
scene.frame_set(int(which))
actor = scene.objects["刻晴"]
shell = scene.objects["刻晴  ⁄  墨线"]
ink = shell.material_slots[10].material
entries = []
for m in [*actor.data.materials, ink]:
    nodes = m.node_tree.nodes
    em = next(n for n in nodes if n.type == "EMISSION")
    mix = em.inputs[0].links[0].from_node
    if mix.type != "MIX_RGB":
        raise ValueError("Expected the night/day mixer")
    tex = next((n for n in nodes if n.type == "TEX_IMAGE"), None)
    entries.append((m.node_tree, em.inputs[0], mix, tex))


def route(tree, target, src):
    for link in list(target.links):
        tree.links.remove(link)
    if src.is_output:
        tree.links.new(src, target)
    elif src.links:
        tree.links.new(src.links[0].from_socket, target)
    else:
        target.default_value = src.default_value


for mode, name in enumerate(("01-Base", "02-Night", "03-Day", "04-Line")):
    for tree, dst, mix, tex in entries:
        if mode == 0 and tex:
            source = tex.outputs["Color"]
        else:
            source = mix.inputs[2 if mode == 1 else 1]
        route(tree, dst, source)
    shell.hide_render = mode != 3
    bpy.context.view_layer.update()
    scene.render.filepath = str(output / (name + ".png"))
    bpy.ops.render.render(write_still=True)
print("Material study", which, "- unclipped pose and camera held fixed across four renders")
