# SPDX-License-Identifier: GPL-3.0-or-later
# 主摄影机与可编辑角色。背景在合成场景配合，模型只出透明层。
s["影片"] = ("小墨" if hero.get("paper_actor") else "刻晴") + "和我一起画画"
s["画面"] = f"{r.resolution_x} × {r.resolution_y} · 30 fps · 1–2670"
s["绑定"] = "选中骨架进入姿态模式。为方便看表演，默认隐藏辅助线，可按 Alt+H 显示。"
s["手势"] = "第 1012 帧至 1594 帧食指画紫线。第 2580 帧击掌。"
s["表情"] = (
    "第 129–160 帧仰望窗框。第 2295–2325 帧看到红心。第 382 帧最小化，眉头比笑容稍晚放松。口型共用两个抬眼形态键。淡粉仅在画心时出现，在脸部材质节点中调整。"
)
s["衣料"] = "裙摆与袖骨曲线已写入。可选的布料试算有 30 帧预滚。"
s.render.filepath = "//Actor/"
s.render.use_file_extension = True
s.sync_mode = "FRAME_DROP"
s.render.use_sequencer = False
s.render.use_compositing = False
s.render.image_settings.compression = 13
s.render.resolution_percentage = 100
s.render.fps = 30
s.render.fps_base = 1.0
s.render.use_border = False
s.render.use_crop_to_border = False
s.render.film_transparent = True
s.camera.data.passepartout_alpha = 1
cam.data.show_passepartout = True
rig.name = "刻晴  ⁄  动作骨架"
rig.data.name = "霓裾  ⁄  骨架"
hero.data.name = "霓裾  ⁄  原始绑定网格"
hero.data.shape_keys.name = "刻晴  ⁄  神态与口型"
for ob in (bar, rail, maskR):
    ob.hide_select = True
    ob.show_in_front = False
outline = D.objects["刻晴  ⁄  墨线"]
outline.hide_select = True
root.hide_select = True
rig.show_in_front = False
# The silhouette uses an inverted shell and is needed only when rendering.
outline.hide_set(True)
for o in (bar, rail, maskR):
    o.hide_set(True)
for o in bpy.context.selected_objects:
    o.select_set(False)
hero.select_set(True)
bpy.context.view_layer.objects.active = hero
for scr in D.screens:
    for a in scr.areas:
        if a.type == "VIEW_3D":
            space = a.spaces.active
            space.overlay.show_overlays = False
            space.show_gizmo = False
            space.shading.type = "SOLID"
            space.shading.light = "FLAT"
            space.shading.color_type = "TEXTURE"
            space.shading.show_specular_highlight = False
            space.region_3d.view_perspective = "CAMERA"
            space.region_3d.view_camera_zoom = 12.0
        elif a.type == "PROPERTIES":
            try:
                a.spaces.active.context = "DATA"
            except:
                pass
for i in D.images:
    if i.source == "FILE" and not i.packed_file and not i.packed_files:
        if Path(bpy.path.abspath(i.filepath)).is_file():
            i.pack()
    if i.source == "FILE" and (i.packed_file or i.packed_files):
        i.filepath_raw = "//Packed/" + bpy.path.clean_name(i.name)
for a in D.actions:
    if not a.users and not a.use_fake_user:
        D.actions.remove(a)
