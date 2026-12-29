# SPDX-License-Identifier: GPL-3.0-or-later
import sys, os, json, math, time, random, bisect, itertools, shutil
from pathlib import Path
from math import pi, sin, cos, radians as rad, ceil, floor, exp, sqrt, acos, atan2
import bpy, mathutils
from mathutils import Vector as V, Matrix as M, Quaternion as Q, Euler as E
import numpy as np

w = Path(__file__).resolve().parent
build_root = Path(os.environ.get("CANVAS_BUILD", w.parent / "Build" / "demo")).resolve()
out = build_root / "Render"
sys.path.insert(0, str(w))
sys.dont_write_bytecode = True
import channels as BA

D = bpy.data
s = bpy.context.scene
r = s.render
arg = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []


def opt(name, default=None, typ=str):
    return typ(arg[arg.index(name) + 1]) if name in arg else default


def module(name):
    p = w / (name + ".py")
    exec(compile(p.read_text(encoding="utf-8-sig"), str(p), "exec"), globals())


def ct(name):
    c = D.collections.new(name)
    s.collection.children.link(c)
    return c


def obj(name, data=None, col=None):
    o = D.objects.new(name, data)
    (col or scene_col).objects.link(o)
    if not data:
        o.empty_display_size = 0.035
    return o


def key(o, prop, f, val, ind=-1):
    if ind < 0:
        setattr(o, prop, val)
    else:
        getattr(o, prop)[ind] = val
    o.keyframe_insert(prop, frame=f, index=ind)


def rgb(h):
    if type(h) != str:
        return tuple(h) if len(h) == 4 else tuple(h) + (1,)

    def conv(t):
        t = int(t, 16) / 255
        return t / 12.92 if t < 0.04045 else ((t + 0.055) / 1.055) ** 2.4

    h = h.strip("#")
    return tuple(conv(h[i : i + 2]) for i in (0, 2, 4)) + (1,)


def clamp(x, a=0, b=1):
    return min(b, max(a, x))


def ease(v):
    v = clamp(v)
    return v * v * (3 - 2 * v)


def vnorm(v):
    return V(v).normalized()


def vec(v):
    return [round(i, 4) for i in v]


def R(axis, angle):
    return M.Rotation(rad(angle), 3, axis)


def rot(x=0, y=0, z=0):
    return R("Z", z) @ R("Y", y) @ R("X", x)


def point(o, target, roll=0):
    o.rotation_euler = (
        (V(target) - o.location).to_track_quat("-Z", "Y").to_matrix() @ R("Z", roll)
    ).to_euler()


def rawmesh(name, v, f, mat=None, c=None):
    data = D.meshes.new(name)
    data.from_pydata(v, [], f)
    data.update()
    ob = obj(name, data, c)
    if mat:
        data.materials.append(mat)
    return ob


def light(name, typ, at, target, power, color, size):
    data = D.lights.new(name, typ)
    data.energy = power
    data.color = rgb(color)[:3]
    if typ == "SUN":
        data.angle = size
    elif typ == "AREA":
        data.shape = "DISK"
        data.size = size
    else:
        data.shadow_soft_size = size
    ob = obj(name, data, scene_col)
    ob.location = at
    point(ob, target)
    return ob


def node(t, typ, x=0, y=0, title="", **kw):
    n = t.nodes.new(typ)
    n.location = (x, y)
    if title:
        n.label = title
        n.name = title
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def plug(t, src, dst):
    if isinstance(src, bpy.types.NodeSocket):
        t.links.new(src, dst)
    else:
        dst.default_value = src


def setrender(engine, width, samples):
    try:
        r.engine = engine
    except TypeError as e:
        print(e)
        raise
    r.resolution_percentage = 100
    r.resolution_x = width
    r.resolution_y = round(width * 9 / 16)
    r.fps = 30
    r.fps_base = 1
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGBA"
    r.image_settings.color_depth = "8"
    r.image_settings.compression = 15
    r.film_transparent = True
    r.use_file_extension = True
    r.use_sequencer = False
    r.use_compositing = True
    r.pixel_aspect_x = 1
    r.pixel_aspect_y = 1
    r.use_persistent_data = True
    r.use_motion_blur = False
    s.view_settings.view_transform = "Standard"
    s.view_settings.look = "None"
    s.view_settings.exposure = 0
    s.view_settings.gamma = 1
    s.view_settings.use_curve_mapping = False
    s.eevee.taa_render_samples = samples
    if engine == "CYCLES":
        from devices import select_device

        select_device(s, opt("device", "AUTO").upper())
        s.cycles.samples = samples
        s.cycles.use_denoising = False
        s.cycles.max_bounces = 1
        s.cycles.diffuse_bounces = 0
        s.cycles.transparent_max_bounces = 56
        s.cycles.use_adaptive_sampling = False
        s.cycles.use_light_tree = False
        s.cycles.use_auto_tile = False
        s.cycles.pixel_filter_type = "BLACKMAN_HARRIS"
        s.cycles.filter_width = 1.45
    s.render.dither_intensity = 0.4


def render(path, frame=None):
    if frame != None:
        s.frame_set(frame)
    bpy.context.view_layer.update()
    r.filepath = str(path)
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print("FRAME", s.frame_current, round(time.time() - t, 3), path, flush=True)


def save(path):
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True, relative_remap=False)


def init():
    global hero, rig, pb, sk, scene_col, role, cam, bgs, world
    hero = D.objects["刻晴"]
    rig = hero.parent
    pb = rig.pose.bones
    sk = hero.data.shape_keys.key_blocks
    if s.rigidbody_world:
        bpy.ops.rigidbody.world_remove()
    rig.parent = None
    D.batch_remove([o for o in list(D.objects) if o not in (hero, rig)])
    D.batch_remove(list(D.collections))
    role = ct("01   刻晴  ⁄  霓裾翩跹")
    scene_col = ct("02   摄影机与光")
    bgs = ct("03   光场")
    for ob in [hero, rig]:
        for c in list(ob.users_collection):
            c.objects.unlink(ob)
        role.objects.link(ob)
        ob.hide_viewport = False
        ob.hide_render = False
        ob.hide_set(False)
    rig.show_in_front = True
    rig.data.display_type = "OCTAHEDRAL"
    for p in pb:
        if p.name.startswith(
            ("腕", "手", "ひじ", "肩", "目", "足D", "足首D", "ひざD", "ひざ.", "足首.", "つま先.")
        ):
            for c in list(p.constraints):
                p.constraints.remove(c)
        p.rotation_mode = "QUATERNION"
        p.matrix_basis = M.Identity(4)
        if p.name.startswith(("_", "操作", "全て", "ダミー")):
            p.hide = True
    rig.hide_set(True)
    for a in (hero, rig, hero.data.shape_keys):
        if a.animation_data:
            a.animation_data_clear()
    for k in list(sk)[1:]:
        k.value = 0
    s.name = "02   角色表演  ⁄  指尖与画布"
    if hasattr(s, "use_nodes"):
        s.use_nodes = False
    s.compositing_node_group = None
    s.frame_start = 1
    s.frame_end = 2670
    s.frame_set(1)
    s.timeline_markers.clear()
    s.world = world = D.worlds.new("钴紫色环境")
    world.use_nodes = True
    world.color = rgb("4a405e")[:3]
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = rgb("5c536a")
    bg.inputs[1].default_value = 1
    cam = obj("镜头  ⁄  变焦", D.cameras.new("摄影机"))
    s.camera = cam
    cam.data.clip_start = 0.01
    cam.data.clip_end = 80
    cam.data.lens = 65
    cam.data.sensor_width = 36
    cam.data.passepartout_alpha = 1
    cam.location = (0, -1.1, 1.412)
    point(cam, (0, -0.05, 1.405))
    bpy.context.view_layer.update()
    setrender(opt("engine", "CYCLES"), opt("width", 1152, int), opt("spp", 8, int))
    D.orphans_purge(do_recursive=True)
    print("READY", len(D.objects), len(sk), rig.matrix_world, flush=True)


if __name__ == "__main__":
    module("compat")
    check_input()
    init()
    module(opt("script", "scene"))
