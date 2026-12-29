# SPDX-License-Identifier: GPL-3.0-or-later
# 曲线与动画入口。骨架坐标以米计，舞台使用 2560 × 1440 像素。
from pathlib import Path

module("keys")
module("paint")
module("solve")
module("controls")
module("lookdev")
module("plan")
module("oval")
module("nuances")
out = Path(opt("outdir", str(build_root)))
asset = out / "Assets"
inks = json.loads((asset / "Ink.json").read_text(encoding="utf8"))
cues = inks["cues"]
points = {int(f): p for f, p in inks["points"].items()}
s.frame_end = END
s.render.fps = FPS
s.timeline_markers.clear()


def ramp(f, a, b):
    return ease((f - a) / (b - a))


def span(f, a, b, c, d):
    return ramp(f, a, b) * (1 - ramp(f, c, d))


def bump(f, a, b, c):
    return ramp(f, a, b) * (1 - ramp(f, b, c))


def lerp(a, b, t):
    return a + (b - a) * t


def combine(a, b, t):
    return tuple(lerp(c, d, t) for c, d in zip(a, b))


def getrange(t):
    ns = set()
    for q in t.split(","):
        p = [int(i) for i in q.split("-")]
        if len(p) == 1:
            ns.add(p[0])
        else:
            ns.update(range(p[0], p[1] + 1, p[2] if len(p) == 3 else 1))
    return sorted(ns)


def newtrack(rows):
    return Track(list({r[0]: r for r in rows}.values()))


def overlay(base, more):
    return newtrack(list(base) + list(more))


def hold(h, f0, f1, *params):
    h(f0, *params)
    h(f1, *params)


for ikey in (
    "gentle",
    "arrival",
    "firstlook",
    "invite",
    "finger",
    "together",
    "hop",
    "acting",
    "patience",
):
    module(ikey)
for i, m in marks.items():
    s.timeline_markers.new(m, frame=round(frame_at(i)))
for grp in (torsoKeys, eyeKeys, faceKeys, blinkKeys):
    grp[:] = list({r[0]: r for r in grp}.values())
for sg in side:
    armKeys[sg][:] = list({r[0]: r for r in armKeys[sg]}.values())
stageTrack = newtrack(anchorKeys)
torso = Track(torsoKeys)
eyes = Track(eyeKeys)
expression = Track(faceKeys)
lid = Track(blinkKeys)
hands = {i: HandTrack(i) for i in side}
module("perform")
module("drape")
preview = getrange(opt("render", "1"))
frames = getrange(opt("solve", opt("render", "1")))


def build():
    global actors, cam, root, bar
    make_hero()
    root = obj("走位  ⁄  前后与远近", None, role)
    rig.parent = root
    cam.name = "机位  ⁄  屏幕"
    cam.data.type = "PERSP"
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.sensor_width = 36
    cam.location = (1.28, 0, 0.72)
    cam.rotation_euler = (pi / 2, 0, 0)
    cam.data.dof.use_dof = False
    r.film_transparent = True
    r.image_settings.color_mode = "RGBA"
    actors = {}
    t0 = time.time()
    score = {k: [] for k in expr if expr[k] in sk}
    trs = []
    lenskeys = []
    sxkeys = []
    sykeys = []
    pitchkeys = []
    thick = []
    for f in frames:
        p = performance(beat_at(f))
        p.f = f
        actors[f] = p
        xy = p.xx, p.yy, p.size
        trs.append((f, 1.28 + (p.xx - p.cx) / p.size, p.dist, 0.72 - p.height))
        sxkeys.append((f, (1280 - p.cx) / 2560))
        pitchkeys.append((f, pi / 2 - p.pitch, 0, 0))
        lenskeys.append((f, p.fl * 36 / 2560))
        sykeys.append((f, (p.cy - 720) / 2560))
        thick.append((f, clamp((1.72 - 0.46 * ramp(f, 179, 225)) / p.size, 0.0005, 0.00375)))
        for k in score:
            score[k].append((f, p.fac[k]))
    print("SOLVED", len(actors), "in", round(time.time() - t0, 3), flush=True)
    costume(actors)
    dampen(actors)
    if "probe" in arg:
        module("probe")
    if "nobake" in arg:
        return
    bake_poses(actors.values())
    BA.ensure_action(hero.data.shape_keys, "刻晴  ⁄  眼神、呼吸与表情")
    for k, rows in score.items():
        if max(e[1] for e in rows) > 0.0005:
            channel(sk[expr[k]], "value", rows, "神态", 0.0007)
    channel(cam.data, "shift_x", sxkeys, "光轴", 0.0000001)
    channel(cam, "rotation_euler", pitchkeys, "俯角", 0.0000005)
    channel(root, "location", trs, "走位", 0.000005)
    channel(cam.data, "lens", lenskeys, "焦距", 0.000005)
    channel(cam.data, "shift_y", sykeys, "光轴", 0.0000001)
    outline = D.objects["刻晴  ⁄  墨线"]
    if len(thick) > 1:
        channel(outline.modifiers[-1], "strength", thick, "距离补偿", 0.000001)
    else:
        outline.modifiers[-1].strength = thick[0][1]
    art_direction()
    module("objects")
    if "audit" in arg:
        module("metric")
    if "full" in arg:
        module("studio_view")
    if "save" in arg:
        s.frame_set(1)
        bpy.context.view_layer.update()
        dest = Path(opt("saveas", str(build_root / "Render" / "Stage.blend")))
        save(dest)
    if "build" in arg:
        return
    module("draw")


build()
