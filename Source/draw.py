# SPDX-License-Identifier: GPL-3.0-or-later
prefix = build_root / opt("dir", "review/act")
prefix.mkdir(parents=True, exist_ok=True)
if "samplebounds" in arg:
    framesBox = json.loads((build_root / opt("samplebounds")).read_text(encoding="utf8"))
for f0 in preview:
    if "resume" in arg and (prefix / ("%04d.png" % f0)).is_file():
        continue
    if "samplebounds" in arg:
        x0, y0, x1, y1 = framesBox[str(f0)]
        r.use_border = True
        r.use_crop_to_border = True
        r.border_min_x = (x0 + 0.16) / 2560
        r.border_max_x = min(1.0, (x1 + 0.16) / 2560)
        r.border_min_y = max(0.0, 1.0 - (y1 - 0.16) / 1440)
        r.border_max_y = min(1.0, 1.0 - (y0 - 0.16) / 1440)
        with (prefix / "bounds.txt").open("a", encoding="utf8") as of:
            of.write("%d %d %d\n" % (f0, x0, y0))
    if "portrait" in arg:
        views = [actors[z] for z in range(f0 - 5, f0 + 6) if z in actors]
        weights = np.array([math.exp(-(((k.f - f0) / 3.2) ** 2)) for k in views])
        xx, yy, size = np.average(
            np.array([(*project(k, k.face), k.size) for k in views]), axis=0, weights=weights
        )
        xx += size * (0.017 + 0.029 * ramp(f0, 117, 141))
        yy -= 0.014 * size
        sc = r.resolution_x / 2560.0
        wid16 = round(max(294, size * 0.66) * sc / 16)
        x0 = clamp(round(xx * sc - wid16 * 8), 0, r.resolution_x - wid16 * 16)
        y0 = clamp(round(yy * sc - wid16 * 4.5), 0, r.resolution_y - wid16 * 9)
        r.use_border = True
        r.use_crop_to_border = True
        r.border_min_x = (x0 + 0.12) / r.resolution_x
        r.border_max_x = (x0 + wid16 * 16 + 0.12) / r.resolution_x
        r.border_min_y = 1 - (y0 + wid16 * 9 - 0.12) / r.resolution_y
        r.border_max_y = 1 - (y0 - 0.12) / r.resolution_y
        with (prefix / "framing.txt").open("a", encoding="utf8") as of:
            of.write("%d %d %d %d\n" % (f0, x0, y0, r.resolution_x))
    if "lipdetail" in arg:
        p0 = actors[f0]
        co3 = V((0, -0.114, 1.351))
        px, py = project(p0, p0.head + p0.mat["頭"] @ (co3 - rest["頭"]))
        wide = 0.029 * p0.size
        r.use_border = True
        r.use_crop_to_border = True
        r.border_min_x = max(0, (px - wide) / 2560)
        r.border_max_x = min(1, (px + wide) / 2560)
        r.border_min_y = max(0, 1 - (py + wide * 0.77) / 1440)
        r.border_max_y = min(1, 1 - (py - wide * 0.77) / 1440)
    if "close" in arg:
        px, py = project(actors[f0], actors[f0].face)
        r.use_border = True
        r.use_crop_to_border = True
        r.border_min_x = max(0, (px - 282) / 2560)
        r.border_max_x = min(1, (px + 282) / 2560)
        r.border_min_y = max(0, 1 - (py + 295) / 1440)
        r.border_max_y = min(1, 1 - (py - 295) / 1440)
        with (prefix / "bounds.txt").open("a", encoding="utf8") as of:
            of.write(
                "%d %d %d\n"
                % (
                    f0,
                    int(r.border_min_x * r.resolution_x),
                    r.resolution_y - int(r.border_max_y * r.resolution_y),
                )
            )
    if "bounds" in arg:
        po = actors[f0]
        factor = 0.914
        sw = po.size
        r.use_border = True
        r.use_crop_to_border = True
        r.border_min_x = max(0, (po.xx - sw * factor) / 2560)
        r.border_max_x = min(1, (po.xx + sw * factor) / 2560)
        r.border_min_y = max(0, 1 - (po.yy + sw * 0.06) / 1440)
        r.border_max_y = min(1, 1 - (po.yy - sw * 1.955) / 1440)
        with (prefix / "bounds.txt").open("a", encoding="utf8") as of:
            of.write(
                "%d %d %d\n"
                % (
                    f0,
                    int(r.border_min_x * r.resolution_x),
                    r.resolution_y - int(r.border_max_y * r.resolution_y),
                )
            )
    render(prefix / ("%04d.png" % f0), f0)
