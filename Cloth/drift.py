# SPDX-License-Identifier: GPL-3.0-or-later
import os
import bpy, numpy as np, time, sys
from pathlib import Path

args = sys.argv[sys.argv.index("--") + 1 :]
root = (
    Path(os.environ.get("CANVAS_BUILD", Path(__file__).resolve().parents[1] / "Build" / "demo"))
    / "Cloth"
)
p = root / args[0]
a = np.load(p / "model.npz")
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.name = "布料试验  ⁄  裙摆和双袖"
s.render.fps = 30
s.render.fps_base = 1
s.frame_start = 1
s.frame_end = int(a["n"] + a["pre"])
s.gravity.z = -7.6
s.unit_settings.system = "METRIC"
D = bpy.data


def driver(key, name, col):
    me = D.meshes.new(name)
    me.from_pydata(a[key + "p"].tolist(), [], a[key + "f"].tolist())
    me.update()
    o = D.objects.new(name, me)
    s.collection.objects.link(o)
    o.color = (*col, 1)
    mc = o.modifiers.new("原动作  ⁄  30 帧预滚", "MESH_CACHE")
    mc.cache_format = "MDD"
    mc.filepath = str(p / (key + ".mdd"))
    mc.frame_start = 1
    mc.frame_scale = 1
    mc.forward_axis = "POS_Y"
    mc.up_axis = "POS_Z"
    mc.interpolation = "LINEAR"
    o["时间偏移"] = int(a["first"] - 1 - a["pre"])
    return o


obstacle = driver("Collider", "碰撞  ⁄  腿、前臂、掌心、手指", (0.25, 0.43, 0.7))
co = obstacle.modifiers.new("胶囊面", "COLLISION")
obstacle.collision.thickness_outer = 0.005
obstacle.collision.thickness_inner = 0.002
obstacle.collision.cloth_friction = 3
obstacle.display_type = "WIRE"
cloth = {}
for k in ("Hem", "Silk"):
    isH = k == "Hem"
    obj = driver(
        k, "腰线 → 裙边" if isH else "袖口 → 长绸", (0.68, 0.42, 0.88) if isH else (0.4, 0.37, 0.925)
    )
    gr = obj.vertex_groups.new(name="固定强度")
    for i, j in enumerate(a[k + "w"]):
        gr.add([i], float(j), "REPLACE")
    d = obj.modifiers.new("布料  ⁄  软接触", "CLOTH")
    d.settings.quality = 7 if isH else 6
    d.settings.mass = 0.137 if isH else 0.116
    d.settings.air_damping = 3.22
    d.settings.tension_stiffness = 33 if isH else 29
    d.settings.compression_stiffness = 26
    d.settings.shear_stiffness = 17
    d.settings.bending_stiffness = 2.12 if isH else 0.47
    d.settings.bending_damping = 0.78
    d.settings.tension_damping = 7
    d.settings.compression_damping = 7
    d.settings.vertex_group_mass = gr.name
    d.settings.use_dynamic_mesh = True
    d.settings.pin_stiffness = 9 if isH else 8
    d.collision_settings.use_collision = True
    d.collision_settings.distance_min = 0.0055
    d.collision_settings.collision_quality = 4
    d.collision_settings.use_self_collision = False
    d.collision_settings.impulse_clamp = 2.0
    d.point_cache.frame_start = 1
    d.point_cache.frame_end = s.frame_end
    cloth[k] = obj
bpy.context.preferences.filepaths.save_version = 0
for area in bpy.context.screen.areas:
    if area.type == "VIEW_3D":
        area.spaces.active.shading.color_type = "OBJECT"
        v = area.spaces.active.region_3d
        v.view_distance = 1.7
        v.view_location = (0, 0, 0.82)
        v.view_rotation = (0.79335, 0.60876, 0.0, 0.0)
        area.spaces.active.overlay.show_floor = False
        area.spaces.active.overlay.show_cursor = False
s.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(p / "Drape.blend"), compress=True, relative_remap=True)
bpy.ops.file.make_paths_relative()
bpy.ops.wm.save_as_mainfile(filepath=str(p / "Drape.blend"), compress=True, relative_remap=True)
dg = bpy.context.evaluated_depsgraph_get()
out = {k: [] for k in cloth}
t = time.perf_counter()
pre = int(a["pre"])
for f in range(1, s.frame_end + 1):
    s.frame_set(f)
    if f <= pre:
        continue
    for key, obj in cloth.items():
        me = obj.evaluated_get(dg).data
        coords = np.zeros((len(me.vertices), 3), "float32")
        me.vertices.foreach_get("co", coords.ravel())
        out[key].append(coords)
    if (f - pre) % 100 == 0:
        print(f, round(time.perf_counter() - t, 3), flush=True)
for key, v in out.items():
    x = np.asarray(v) - a["offset"][:, None]
    u = -a["angle"][:, None]
    h = x[:, :, 0]
    w = x[:, :, 1]
    v = np.stack([h * np.cos(u) - w * np.sin(u), h * np.sin(u) + w * np.cos(u), x[:, :, 2]], axis=-1)
    df = np.linalg.norm(v - a[key + "base"], axis=-1)
    print(
        key,
        np.percentile(df, [0, 25, 50, 80, 95, 99, 100]),
        "pin max",
        np.max(df[:, :3]),
        "speed",
        np.max(np.linalg.norm(np.diff(v, axis=0), axis=-1)),
        flush=True,
    )
    if not np.all(np.isfinite(v)):
        raise RuntimeError("simulation blew up")
    out[key] = v
np.savez(
    p / "result.npz",
    first=a["first"],
    hem=out["Hem"].reshape(-1, 7, 16, 3),
    silk=out["Silk"].reshape(-1, 2, 19, 3, 3)[:, :, :, 1, :],
)
print("Cloth core", time.perf_counter() - t, flush=True)
