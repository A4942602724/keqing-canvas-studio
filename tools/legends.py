# SPDX-License-Identifier: GPL-3.0-or-later
"""Bilingual labels. Uses an installed CJK font if available, otherwise Pillow's fallback."""

from PIL import ImageFont

CJK = ""
for family in ("msyh.ttc", "NotoSansCJK-Regular.ttc", "PingFang.ttc"):
    try:
        ImageFont.truetype(family, 16)
    except OSError:
        continue
    CJK = family
    break


def font(size):
    return ImageFont.truetype(CJK, size) if CJK else ImageFont.load_default(size=size)


def label(text):
    return (
        {
            "Harbor": "港口初遇",
            "A little help?": "等你按下最小化",
            "Drawing together": "指尖勾出笑脸",
            "One last pose": "一起比耶",
            "Waiting": "抿嘴等候",
            "Click": "鼠标按下",
            "A brave smile": "皱眉挤出笑容",
            "Release": "放松，转头",
            "New canvas": "新建画布",
            "Violet": "选择紫色",
            "Index finger": "食指落笔",
            "High five": "掌心相遇",
            "Reach / L": "左手够向按钮",
            "Draw / R": "右手食指落笔",
            "Palm / R": "右手击掌",
            "Albedo": "基础色",
            "Harbor light": "港口夜色",
            "Studio light": "桌面分色",
            "Studio + ink": "加上轮廓线",
            "LIGHTING  /  FIXED POSE": "角色渲染   /   同一机位，四种材质输出",
        }.get(text, text)
        if CJK
        else text
    )
