# SPDX-License-Identifier: GPL-3.0-or-later
"""用 Blender 5.2 把表演场景、图层和声音组装成可回切到三维场景的剪辑。"""

import bpy, sys, json, time, os, bisect, math
import numpy as np
from pathlib import Path
from functools import lru_cache

here = Path(__file__).resolve().parent
src = here
sys.dont_write_bytecode = True
sys.path.insert(0, str(src))
import channels as BA

exec((src / "plan.py").read_text(encoding="utf-8-sig"), globals())
exec((src / "keys.py").read_text(encoding="utf-8-sig"), globals())
argv = sys.argv[sys.argv.index("--") + 1 :]
out = Path(argv[0]).resolve()
movie = out / (argv[1] if len(argv) > 1 else "刻晴和我一起画画.blend")
d = bpy.data
win = bpy.context.window
hero = win.scene
hero.use_fake_user = True
hero.render.use_sequencer = False
hero.render.use_border = False
hero.frame_set(1)
data = json.loads((out / "Playback" / "Edit.json").read_text(encoding="utf-8"))
index = data["frames"]
rows = {int(k): v for k, v in index.items()}
F = max(rows)
if set(rows) != set(range(1, 2671)):
    raise ValueError("Full VSE requires frames 1 through 2670.")
s = d.scenes.new("01   剪辑  ⁄  " + hero.get("影片", "和我一起画画"))
s.use_fake_user = True
win.scene = s
s.frame_start = 1
s.frame_end = F
s.frame_set(1)
s.sync_mode = "AUDIO_SYNC"
r = s.render
r.resolution_x, r.resolution_y = data["image"]
r.resolution_percentage = 100
r.fps = 30
r.fps_base = 1.0
r.pixel_aspect_x = r.pixel_aspect_y = 1
r.use_sequencer = True
r.use_compositing = False
r.use_border = False
r.use_crop_to_border = False
r.use_motion_blur = False
r.use_file_extension = True
r.film_transparent = False
r.dither_intensity = 0.0
s.sequencer_colorspace_settings.name = "sRGB"
s.view_settings.view_transform = "Standard"
s.view_settings.look = "None"
s.view_settings.exposure = 0
s.view_settings.gamma = 1
s.view_settings.use_curve_mapping = False
r.image_settings.media_type = "VIDEO"
r.image_settings.file_format = "FFMPEG"
r.ffmpeg.format = "MPEG4"
r.ffmpeg.codec = "H264"
r.ffmpeg.constant_rate_factor = "CUSTOM"
r.ffmpeg.custom_constant_rate_factor = 13
r.ffmpeg.ffmpeg_preset = "GOOD"
r.ffmpeg.gopsize = 60
r.ffmpeg.audio_codec = "AAC"
r.ffmpeg.audio_mixrate = 48000
r.ffmpeg.audio_channels = "STEREO"
r.ffmpeg.audio_bitrate = 256
r.filepath = "//Render/合绘-"
s["分辨率"] = "2560 × 1440　30 fps　89 秒"
s["使用"] = "按空格预览，Ctrl + F12 导出。素材用相对路径，与工程放在一起。"
s["切换"] = "修改动作后，静音第 8 轨，开启第 9 轨直接调用三维场景。两者只开一条。"
s["击掌"] = "第 2580 帧。光标横纵位置在第 11 轨的变换曲线。"
s["音效"] = "前五轨为独立立体声分轨。关闭第 5 轨可以单独移除语气声。"
s["布料"] = "布料可选。生成方式见 docs/reproduction.md。"
ed = s.sequence_editor_create()
ed.use_prefetch = True
ed.use_cache_raw = True
ed.use_cache_final = True


def label(ch, txt):
    ed.channels[ch].name = txt


def tag(t, n):
    t.color_tag = "COLOR_%02d" % n
    t.select = False


def sequence(ch, category, key, title, n):
    label(ch, category)
    names = [rows[f][key] for f in range(1, F + 1)]
    folder = ("Plate", "Shade", "Actor", "Rail", "Pointer")[key]
    root = out / "Playback" / folder
    for p in set(names):
        if not (root / p).is_file():
            raise FileNotFoundError(root / p)
    t = ed.strips.new_image(title, str(root / names[0]), ch, 1, fit_method="ORIGINAL")
    t.alpha_mode = "STRAIGHT"
    t.blend_type = "REPLACE" if key == 0 else "ALPHA_OVER"
    t.colorspace_settings.name = "sRGB"
    for el in names[1:]:
        t.elements.append(el)
    t.directory = "//Playback/" + folder + "/"
    t.transform.filter = "NEAREST"
    if key == 3:
        t.transform.offset_y = (data["lower"] - data["image"][1]) * 0.5
    tag(t, n)
    assert t.duration == F, (t.name, t.duration, len(t.elements))
    print("track", ch, folder, t.duration, len(set(names)), flush=True)
    return t


def sound(ch, title, basename, n):
    label(ch, title)
    actual = out / "Audio" / ("Bus_" + basename + ".wav")
    if not actual.is_file():
        raise FileNotFoundError(actual)
    t = ed.strips.new_sound(title + "  ⁄  " + basename.split("_")[-1], str(actual), ch, 1)
    t.sound.filepath = "//Audio/" + actual.name
    t.volume = 1.0
    if hasattr(t, "show_waveform"):
        t.show_waveform = True
    if hasattr(t, "pitch") and t.pitch != 1.0:
        t.pitch = 1.0
    tag(t, n)
    assert t.duration == F, (t.name, t.duration, F)
    print("audio", ch, t.name, t.duration)
    return t


sound(1, "环境底声", "01_Air", 5)
sound(2, "点击与击掌", "02_Surface", 2)
sound(3, "衣料与窗口", "03_Motion", 4)
sound(4, "笔触", "04_Ink", 3)
sound(5, "语气声", "05_Voice", 7)
bg = sequence(6, "界面与画作", 0, "港口   /   桌面   /   画室合绘", 5)
sh = sequence(7, "接触与投影", 1, "桥面与玻璃投影   /   手掌接触", 6)
cached = sequence(8, "角色缓存", 2, "角色   /   已渲染的表演", 7)
live = ed.strips.new_scene("角色   /   实时调用角色场景", hero, 9, 1)
tag(live, 8)
label(9, "三维角色")
live.mute = True
live.blend_type = "ALPHA_OVER"
if hasattr(live, "scene_input"):
    live.scene_input = "CAMERA"
if hasattr(live, "scene_camera"):
    live.scene_camera = hero.camera
print("live", live.left_handle, live.right_handle, live.duration, live.mute)
rail = sequence(10, "前景遮挡", 3, "手指与任务栏   /   血条", 5)
pointer = sequence(11, "我的光标", 4, "箭头   /   画笔光标   /   手掌", 2)
BA.ensure_action(s, "合绘  ⁄  光标位置")
for j, k in enumerate(("offset_x", "offset_y")):
    seq = [(f, rows[f][j + 5]) for f in range(1, F + 1)]
    channel(pointer.transform, k, seq, "屏幕位置", 0.001)
ed.active_strip = pointer
for strip in ed.strips:
    strip.select = False
for i, n in [
    (1, "石桥"),
    (164, "还原"),
    (271, "等你"),
    (360, "皱眉笑"),
    (501, "轻跳"),
    (635, "邀请"),
    (784, "选笔"),
    (952, "第一笔"),
    (1144, "刘海"),
    (1339, "笑眼"),
    (1534, "交接"),
    (1654, "小花"),
    (1815, "小手"),
    (1919, "太阳"),
    (2058, "草地"),
    (2212, "红心"),
    (2418, "举手"),
    (2520, "击掌"),
]:
    s.timeline_markers.new(n, frame=round(frame_at(i)))
print("Text block", flush=True)
txt = d.texts.new("00　打开这里看编辑说明")
guide = here.parent / "docs" / "editing.md"
txt.write(
    guide.read_text(encoding="utf-8-sig")
    if guide.exists()
    else "刻晴和我一起画画   |   2560 × 1440   30 fps\n"
    + "\n".join(s[k] for k in s.keys() if type(s[k]) == str)
)
# 保留原有角色工作区，为剪辑设置一块独立预览和时间线。
for ws in d.workspaces:
    if ws.name == "Scripting":
        for scr in ws.screens:
            for ar in scr.areas:
                if ar.type == "TEXT_EDITOR":
                    ar.spaces.active.text = txt
                    ar.spaces.active.show_word_wrap = True
                    ar.spaces.active.show_line_numbers = False
    elif ws.name == "Animation":
        ws.name = "02  表演与曲线"
    elif ws.name == "Shading":
        ws.name = "03  材质"
    elif ws.name == "Modeling":
        ws.name = "角色造型"
win.workspace.name = "01  影片剪辑"
win.workspace.use_pin_scene = True
for ar in bpy.context.screen.areas:
    if ar.type == "VIEW_3D":
        ar.type = "SEQUENCE_EDITOR"
        sp = ar.spaces.active
        sp.view_type = "SEQUENCER_PREVIEW"
        sp.use_zoom_to_fit = True
        # In background mode the render-size setter needs a UI region. Keep the factory value.
        print("VSE preview", sp.proxy_render_size, "fit", sp.use_zoom_to_fit, flush=True)
        sp.show_region_ui = False
        sp.show_region_toolbar = False
        sp.show_region_channels = True
        sp.show_gizmo = False
        sp.show_markers = True
        sp.show_seconds = True
        sp.show_region_hud = False
        for k, v in [
            ("show_strip_name", True),
            ("show_strip_source", False),
            ("show_strip_duration", False),
            ("show_strip_offset", True),
            ("show_strip_retiming", False),
            ("show_strip_tag_color", True),
            ("show_strip_thumbnail", False),
            ("show_strip_fcurve", False),
        ]:
            if hasattr(sp.timeline_overlay, k):
                setattr(sp.timeline_overlay, k, v)
        for k in ["show_outline_selected", "show_safe_areas", "show_name", "show_image_outline"]:
            if hasattr(sp.preview_overlay, k):
                setattr(sp.preview_overlay, k, False)
    elif ar.type == "PROPERTIES":
        try:
            ar.spaces.active.context = "OUTPUT"
        except:
            pass
    elif ar.type == "OUTLINER":
        try:
            ar.spaces.active.display_mode = "SCENES"
        except:
            pass
for ob in d.objects:
    if ob.type == "ARMATURE":
        ob["提示"] = "在角色表演场景按 Alt + H 显示控制骨架，打开叠加层查看。"
# The same relative paths are valid after a directory move.
s.frame_set(1)
bpy.context.view_layer.update()
bpy.context.preferences.filepaths.save_version = 0
print("SAVE", movie, s.name, win.scene.name, len(d.scenes), len(d.sounds), flush=True)
bpy.ops.wm.save_as_mainfile(filepath=str(movie), compress=True, relative_remap=False)
print("relative path clean", bpy.ops.file.make_paths_relative(), flush=True)
print(
    "remaining abs",
    [p for p in bpy.utils.blend_paths(absolute=False, packed=False) if not p.startswith("//")][:5],
    flush=True,
)
bpy.ops.wm.save_as_mainfile(filepath=str(movie), compress=True, relative_remap=False)
print("DONE", movie.stat().st_size, flush=True)
