# SPDX-License-Identifier: GPL-3.0-or-later
"""Create a separate, packed teaching scene from a freshly built demo Stage.blend.

Only the stock example is supported. This is not a generic .blend privacy tool.
Always audit the generated file separately before distributing it.
"""

from pathlib import Path
import sys
import bpy


def public_png(raw):
    """Keep original pixels and color interpretation, drop ancillary metadata."""
    if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Expected a packed PNG")
    pos, clean = 8, bytearray(raw[:8])
    while pos < len(raw):
        end = pos + int.from_bytes(raw[pos : pos + 4], "big") + 12
        if end > len(raw):
            raise ValueError("Truncated PNG")
        if raw[pos + 4 : pos + 8] in (
            b"IHDR",
            b"sRGB",
            b"gAMA",
            b"cHRM",
            b"PLTE",
            b"tRNS",
            b"IDAT",
            b"IEND",
        ):
            clean += raw[pos:end]
        pos = end
    return bytes(clean)


def main():
    d = bpy.data
    scene = bpy.context.scene
    out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
    if not bpy.app.background or Path(d.filepath).resolve() == out:
        raise ValueError("Use a separate output file in a background process")
    mesh = scene.objects["刻晴"]
    if (
        not mesh.get("paper_actor")
        or len(mesh.data.vertices) != 17964
        or len(mesh.parent.data.bones) != 220
        or len(d.scenes) != 1
        or any((d.texts, d.libraries, d.movieclips, d.fonts, d.sounds))
    ):
        raise ValueError("Use the original demo stage")
    expected = {"FaceDir.png", "Makeup.png", "HairBrush.png", "EyeCrystal.png", "Pocket palette"}
    if {image.name for image in d.images} != expected:
        raise ValueError("Unexpected textures. Use an unmodified demo stage")
    for image in d.images:
        if len(image.packed_files) != 1:
            raise ValueError("Every image should already be packed")
        png = image.packed_file.data
        cleaned = public_png(png)
        if cleaned != png:
            image.pack(data=cleaned, data_len=len(cleaned))
        name = image.name if image.name.endswith(".png") else "Palette.png"
        for attr, obj in (("filepath_raw", image), ("filepath", image.packed_files[0])):
            # Clear any bytes backing the old, longer fixed-size path.
            setattr(obj, attr, "//" + "_" * 512)
            setattr(obj, attr, "//Packed/" + name)
    for screen in d.screens:
        for area in screen.areas:
            for space in area.spaces:
                if space.type == "FILE_BROWSER" and space.params:
                    space.params.directory = b"//" + b"_" * 512
                    space.params.directory = b"//"
                    space.params.filename = ""
                if space.type == "PROPERTIES":
                    space.context = "MATERIAL"
    mesh.active_material_index = 0
    scene["开始"] = "小墨 · F12 渲染透明层。第 145 帧看夜光，204 帧过渡，695 帧桌面光。"
    scene["工程"] = "Canvas Studio · GPL-3.0-or-later · Canvas Studio Contributors"
    scene.frame_set(695)
    scene.render.filepath = "//Actor/"
    scene.render.use_stamp = False
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.view_layer.update()
    out.parent.mkdir(exist_ok=True, parents=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True, relative_remap=False)
    print("Packed study scene:", out.name, len(d.images), "textures, frame", scene.frame_current)


if __name__ == "__main__":
    main()
