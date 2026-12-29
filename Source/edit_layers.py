# SPDX-License-Identifier: GPL-3.0-or-later
"""输出无损的 Blender 分轨序列和送编码用的全尺寸画面。"""

import composite as c
import sys, time, json, argparse, os, hashlib
import numpy as np, cv2
from pathlib import Path
from functools import lru_cache
from collections import defaultdict
import zlib
from concurrent.futures import ThreadPoolExecutor

W, H = 2560, 1440
EYE = 448
LOW = 96
shadeRGB = c.shade


# In addition to the original full precision display, keep the stacked source
# colours and opacity of the local shadows for the editable RGB+alpha strip.
class Shadow:
    def __init__(self, plate):
        self.plate = plate
        self.t = np.zeros((H, W, 4), np.uint8)
        self.rects = []

    def paint(self, m, x, y, pow, col):
        x = round(x)
        y = round(y)
        h, w = m.shape[:2]
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(x + w, W), min(y + h, H)
        if x1 <= x0 or y1 <= y0 or pow <= 0.00001:
            return
        shadeRGB(self.plate, m, x, y, pow, col)
        a = self.t[y0:y1, x0:x1]
        alpha = m[y0 - y : y1 - y, x0 - x : x1 - x].astype("float32") * pow
        if any(max(u0, x0) < min(u1, x1) and max(v0, y0) < min(v1, y1) for u0, v0, u1, v1 in self.rects):
            cur = a[:, :, 3].astype("float32") * (1.0 - alpha * (1.0 / 255.0))
            total = alpha + cur
            px = (np.float32(col) * alpha[:, :, None] + a[:, :, :3] * cur[:, :, None]) / np.maximum(
                total[:, :, None], 1e-5
            )
            a[:, :, :3] = np.uint8(np.rint(px))
            a[:, :, 3] = np.uint8(np.rint(total))
        else:
            a[:, :, :3] = col
            a[:, :, 3] = np.uint8(np.rint(alpha))
            a[a[:, :, 3] == 0] = 0
        self.rects.append((x0, y0, x1, y1))


def shade_any(o, mask, x=0, y=0, power=0.24, col=(30, 20, 22)):
    if isinstance(o, Shadow):
        o.paint(mask, x, y, power, col)
    else:
        shadeRGB(o, mask, x, y, power, col)


c.shade = shade_any


def lower(f, pose, plate):
    # UI which must appear in front of the character, with a gap for the resting fingers.
    t = np.zeros((LOW, W, 4), np.uint8)
    if f < 75 or 156 <= f < 201:
        return t
    if f < 156:
        m = c.hpstrip()
        y = 1348 - H + LOW
        t[y : y + m.shape[0], 965:1528, 3] = 255 - np.uint8(
            255 * (1 - m.astype("float32") * ((1 - c.ramp(f, 132, 156)) / 255.0))
        )
    else:
        u = np.broadcast_to(np.ones((1, 1, 4), np.uint8) * 255, (H, W, 4))
        v = np.empty((H, W, 4), np.uint8)
        v[-LOW:] = u[-LOW:]
        t[:, :, 3] = 255 - c.body(f, pose, v, 1)[-LOW:, :, 3]
    t[:, :, :3] = plate[-LOW:]
    t[t[:, :, 3] == 0] = 0
    return t


def cursor_tile(f, pose):
    x, y, kind, amp, on = c.cursor(f, pose)
    ipx, ipy = round(x), round(y)
    # 击掌时小白手已经离开，但掌心的放射线还在。把图块中心夹在两者之间，保持实际光标和光效的坐标不变。
    if 2520 <= f < 2530:
        ipx = max(ipx, 1269)
        ipy = min(ipy, 757)
    if kind == "none" or amp < 0.074:
        return np.zeros((EYE, EYE, 4), np.uint8), 0, 0
    origin = (ipx - EYE // 2, ipy - EYE // 2)
    k0 = np.zeros((EYE, EYE, 3), np.uint8)
    k1 = np.full_like(k0, 255)
    c.pointer(k0, f, pose, 1, origin)
    c.pointer(k1, f, pose, 1, origin)
    opacity = 255 - cv2.subtract(k1, k0)[:, :, 1]
    rgba = np.zeros((EYE, EYE, 4), np.uint8)
    xx, yy, ww, hh = cv2.boundingRect(opacity)
    assert xx > 0 and yy > 0 and xx + ww < EYE and yy + hh < EYE, (f, xx, yy, ww, hh)
    r = np.s_[yy : yy + hh, xx : xx + ww]
    rgba[r][:, :, :3] = np.uint8(
        np.clip(np.rint(k0[r].astype("float32") * 255 / np.maximum(1, opacity[r][:, :, None])), 0, 255)
    )
    rgba[:, :, 3] = opacity
    return rgba, ipx - W // 2, H // 2 - ipy


def blob_write(path, img, level):
    rc, arr = cv2.imencode(".png", img, [cv2.IMWRITE_PNG_COMPRESSION, level])
    if not rc:
        raise ValueError(path)
    tmp = path.with_suffix(".wip")
    arr.tofile(str(tmp))
    os.replace(tmp, path)
    return len(arr)


class Sheets:
    def __init__(self, root, continue_old=False):
        self.root = root
        self.known = defaultdict(dict)
        self.frames = {}
        self.done = defaultdict(int)
        self.resume = continue_old
        self.pool = ThreadPoolExecutor(3)
        self.jobs = []
        for d in ("Plate", "Shade", "Actor", "Rail", "Pointer"):
            (root / d).mkdir(exist_ok=True, parents=True)

    def write(self, d, f, img, unique=False):
        if unique:
            key = hashlib.blake2s(memoryview(img), digest_size=12).digest()
            if key in self.known[d]:
                return self.known[d][key]
        name = "%04d.png" % f
        path = self.root / d / name
        if not self.resume or not path.exists() or path.stat().st_size < 256:
            self.jobs.append((d, self.pool.submit(blob_write, path, img, 2 if d != "Pointer" else 4)))
        if unique:
            self.known[d][key] = name
        return name

    def finish(self):
        for d, k in self.jobs:
            self.done[d] += k.result()
        self.jobs = []

    def checkpoint(self, final=False):
        self.finish()
        content = {"image": [W, H], "fps": 30, "lower": LOW, "cursor": EYE, "frames": self.frames}
        name = self.root / ("Edit.json" if final else "Working.json")
        t = name.with_suffix(".tmp")
        t.write_text(json.dumps(content, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
        os.replace(t, name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--poses", default=str(c.assets.parent / "Render" / "Blocking.json"))
    ap.add_argument("--bounds", default="")
    ap.add_argument("--folder", default=str(c.assets.parent / "Render" / "Actor"))
    ap.add_argument("--layers", default=str(c.assets.parent / "Render" / "Playback"))
    ap.add_argument("--master", default="")
    ap.add_argument("--frames", default="1-2670")
    ap.add_argument("--save", default="")
    ap.add_argument("--crf", type=float, default=12.0)
    ap.add_argument("--speed", default="medium")
    ap.add_argument("--wait", action="store_true")
    ap.add_argument("--resume", action="store_true")
    cfg = ap.parse_args()
    shot = c.Shot(cfg.poses, cfg.folder, W)
    if cfg.bounds and Path(cfg.bounds).exists():
        boxes = json.loads(Path(cfg.bounds).read_text(encoding="utf-8-sig"))
        shot.offsets = {int(k): (x, y) for k, (x, y, _, _) in boxes.items()}
    root = Path(cfg.layers)
    store = Sheets(root, cfg.resume)
    lastkey = None
    lastbg = None
    frames = c.frame_list(cfg.frames)
    keep = set(c.frame_list(cfg.save)) if cfg.save else set()
    if keep:
        (root.parent / "Review").mkdir(exist_ok=True, parents=True)
    video = c.encoder(cfg.master, W, H, cfg.crf, cfg.speed) if cfg.master else None
    t0 = time.perf_counter()
    for i, f in enumerate(frames):
        pose = shot.data[str(f)]
        actor = shot.fg(f, cfg.wait, False)
        p = shot.bg(f)
        if shot.key != lastkey:
            lastbg = store.write("Plate", f, p.copy(), f < 560)
            lastkey = shot.key
        person = store.write("Actor", f, actor.copy())
        b = c.beat_at(f)
        c.body(b, pose, actor, 1)
        shadow = Shadow(p)
        c.cast(shadow, actor, b, pose, 1.0)
        c.contact(shadow, b, pose, 1.0)
        shade = store.write("Shade", f, shadow.t, len(shadow.rects) == 0)
        rail = store.write("Rail", f, lower(b, pose, p), True)
        sp, x0, y0 = cursor_tile(b, pose)
        mouse = store.write("Pointer", f, sp, True)
        store.frames[f] = [lastbg, shade, person, rail, mouse, x0, y0]
        if video or f in keep:
            x, y, w, h = cv2.boundingRect(actor[:, :, 3])
            c.put(p, actor[y : y + h, x : x + w], x, y)
            c.pointer(p, b, pose, 1.0)
            if video:
                video.stdin.write(memoryview(p))
            if f in keep:
                blob_write(root.parent / "Review" / ("%04d.png" % f), p, 2)
        if i % 3 == 2:
            store.finish()
        if i == 0 or (i + 1) % 30 == 0:
            store.checkpoint()
            print(
                "Frame",
                f,
                "|",
                round(time.perf_counter() - t0, 2),
                "s |",
                round(sum(store.done.values()) / 1e6, 1),
                "MB",
                flush=True,
            )
    if video:
        video.stdin.close()
        assert video.wait() == 0
    store.checkpoint(True)
    store.pool.shutdown()
    if (root / "Working.json").exists():
        (root / "Working.json").unlink()
    print(
        "Complete",
        cfg.layers,
        len(frames),
        round(time.perf_counter() - t0, 2),
        dict(store.done),
        flush=True,
    )


if __name__ == "__main__":
    main()
