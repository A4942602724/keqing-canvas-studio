# SPDX-License-Identifier: GPL-3.0-or-later
"""Build local artwork, material masks and a small procedural Foley bank."""

from pathlib import Path
import os, json, re, sys
import numpy as np
import cv2
from scipy.io import wavfile
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
WORK = Path(
    os.environ.get("CANVAS_BUILD", ROOT / "Build" / ("local" if "--local" in sys.argv else "demo"))
)
ASSETS = WORK / "Assets"
FIELDS = WORK / "Fields"


def png(path, array):
    ok, buf = cv2.imencode(".png", array)
    if not ok:
        raise IOError(path)
    buf.tofile(str(path))


def strokes(source, dest):
    """按画布从白到彩色的顺序保存时间，以及叠画前的颜色。"""
    records = json.loads(Path(source).read_text(encoding="utf-8-sig"))
    colors = {
        "V": (222, 110, 224),
        "B": (224, 174, 110),
        "Y": (109, 180, 224),
        "G": (110, 224, 161),
        "R": (110, 118, 224),
    }
    w, h = 1248, 883
    canvas = np.full((h, w, 3), 255, np.uint8)
    times = np.zeros((h, w), np.uint16)
    tags = np.zeros((h, w), np.uint8)
    cues = {}
    points = {}
    paths = {}
    layers = []
    prev_end = 0
    for label, start, path in records:
        if (
            not re.fullmatch(r"[VBYGR][1-9][0-9]?", label)
            or label in cues
            or len(path) < 3
            or type(start) != int
            or start <= prev_end
        ):
            raise ValueError(f"Bad stroke order or shape: {label}")
        coords = np.asarray(path, dtype=float)
        pixels = (coords - np.array([378.84, 117.46])) * [w / 842.74, h / 596.06] - 0.5
        if (
            not np.isfinite(coords).all()
            or pixels.shape != (len(path), 2)
            or np.any(pixels < 0)
            or np.any(pixels >= [w, h])
        ):
            raise ValueError(f"Stroke outside canvas: {label}")
        end = start + len(coords) - 1
        prev_end = end
        cues[label] = [start, end]
        paths[label] = path
        tag = "VBYGR".index(label[0]) + 1
        color = np.array(colors[label[0]], dtype=np.float32)
        for t, q in enumerate(pixels):
            f = start + t
            points[str(f)] = [label, *path[t]]
            a = pixels[max(t - 1, 0)]
            left, top = np.maximum(np.floor(np.minimum(a, q)).astype(int) - 6, 0)
            right, bottom = np.minimum(np.ceil(np.maximum(a, q)).astype(int) + 7, [w, h])
            mask = np.zeros((bottom - top, right - left), np.uint8)
            fixed = lambda z: tuple(np.rint((z - [left, top]) * 16).astype("int32"))
            cv2.line(mask, fixed(a), fixed(q), 255, 3, cv2.LINE_AA, shift=4)
            y, x = np.nonzero(mask)
            alpha = mask[y, x].astype(float)[:, None] / 255.0
            y += top
            x += left
            different = (tags[y, x] > 0) & (tags[y, x] != tag)
            if np.any(different):
                r = y[different]
                c = x[different]
                for i, j in zip(r, c):
                    layers.append([j, i, times[i, j], f, *canvas[i, j]])
            empty = times[y, x] == 0
            times[y[empty], x[empty]] = f
            tags[y, x] = tag
            canvas[y, x] = np.rint(canvas[y, x] * (1 - alpha) + color * alpha).astype("uint8")
    values = np.asarray(layers, dtype="int32").reshape(-1, 7)
    np.savez_compressed(
        dest / "Overlaps.npz",
        x=values[:, 0],
        y=values[:, 1],
        first=values[:, 2],
        last=values[:, 3],
        bgr=values[:, 4:].astype(np.uint8),
    )
    png(dest / "Canvas.png", canvas)
    png(dest / "StrokeTimes.png", times)
    timeline = dict(cues=cues, points=points, paths=paths)
    (dest / "Ink.json").write_text(json.dumps(timeline, separators=(",", ":")), encoding="utf8")
    return timeline


def fields(dest, n=768):
    """Analytic substitutes. RGB are data channels. Blender UV origin is bottom left."""
    y, x = np.mgrid[0:n, 0:n].astype("float32")
    x = (x + 0.5) / n
    y = 1 - (y + 0.5) / n

    def pack(name, r, g, b):
        v = np.stack((b, g, r), axis=2)
        png(dest / (name + ".png"), np.rint(np.clip(v, 0, 1) * 255).astype(np.uint8))

    def blob(a, b, w, h):
        return np.exp(-(((x - a) / w) ** 2) - ((y - b) / h) ** 2)

    def gate(v):
        v = np.clip(v, 0, 1)
        return v * v * (3.0 - 2.0 * v)

    side = x - 0.5
    # Direction map, two asymmetric fringe shadows, then tint/occlusion/highlight.
    border = 0.604 + 0.074 * np.sin(17 * x) + 0.023 * np.cos(39 * x)
    pack(
        "FaceDir",
        0.5 + 0.77 * side + 0.08 * (y - 0.45),
        gate((y - border) / 0.086) * 0.66,
        gate((y - border[:, ::-1]) / 0.086) * 0.66,
    )
    blush = blob(0.29, 0.425, 0.121, 0.068) + blob(0.71, 0.425, 0.121, 0.068)
    pack(
        "Makeup",
        blush,
        0.47 * gate((0.245 - y) * 6) + 0.093 * blob(0.5, 0.383, 0.025, 0.023),
        0.17 * blob(0.493, 0.414, 0.008, 0.006),
    )
    a = y - 0.727 + 0.031 * np.cos(9 * x) + 0.017 * np.sin(21 * x)
    spikes = np.square(np.maximum(0, np.cos(112 * x + 0.3 * np.sin(8 * y))))
    pack(
        "HairBrush",
        np.exp(-np.square(a / 0.021)) * (0.32 + 0.62 * spikes),
        np.exp(-np.square(a / 0.081)),
        spikes * 0.24,
    )
    radius = np.hypot(x - 0.5, y - 0.478)
    pack(
        "EyeCrystal",
        np.exp(-np.square((radius - 0.342) / 0.096)) * gate((0.58 - y) * 6),
        blob(0.56, 0.19, 0.22, 0.084),
        blob(0.34, 0.65, 0.052, 0.045) + 0.51 * blob(0.67, 0.31, 0.031, 0.029),
    )


def foley_bank(file):
    """合成不含人声的示例音效。时间槽与 Source/foley.py 使用同一组秒数。"""
    sr = 48000
    mix = np.zeros(sr * 13)
    rng = np.random.default_rng(713)
    for idx, (start, end) in enumerate(
        [
            (0.21, 0.51),
            (1.10, 1.35),
            (2.01, 2.30),
            (3.076, 3.273),
            (4.008, 4.219),
            (5.25, 5.93),
            (6.0, 6.66),
            (6.87, 7.26),
            (8.21, 8.789),
            (9.34, 9.678),
            (9.93, 10.333),
            (10.49, 10.99),
            (11.96, 12.47),
        ]
    ):
        a = round(start * sr)
        b = round(end * sr)
        t = np.arange(b - a) / sr
        noise = rng.normal(size=len(t))
        if idx < 5:
            tap = idx >= 3
            env = np.exp(-t * (120 if tap else 220))
            x = (0.42 * noise + np.sin(2 * np.pi * (425 if tap else 1530 + idx * 141) * t)) * env
            if not tap:
                x += np.roll(x, round((0.047 + idx * 0.004) * sr)) * 0.51
        elif idx < 12:
            band = [370, 2900] if idx < 8 else [1280, 7930]
            x = (
                signal.sosfilt(signal.butter(3, band, "bandpass", fs=sr, output="sos"), noise)
                * np.maximum(0.0, np.sin(np.pi * t / t[-1])) ** 1.4
            )
        else:
            mid = signal.sosfilt(signal.butter(3, [180, 5400], "bandpass", fs=sr, output="sos"), noise)
            x = (0.6 * mid + 0.2 * noise) * np.exp(-t * 59) + 0.35 * np.sin(
                t * 2 * np.pi * 378
            ) * np.exp(-t * 86)
            x += np.roll(x, 419) * 0.48 + np.roll(x, 687) * 0.13
        mix[a:b] = x / max(1e-5, np.max(abs(x)))
    wavfile.write(str(file), sr, np.int16(np.column_stack([mix, mix]) * 28672))


def prepare(profile="demo", art_only=False):
    for d in (ASSETS, FIELDS, WORK / "Render", WORK / "Cloth"):
        d.mkdir(exist_ok=True, parents=True)
    timeline = strokes(ROOT / "sample" / "strokes.json", ASSETS)
    fields(FIELDS)
    foley_bank(ASSETS / "Touch.wav")
    if not art_only:
        from plates import build

        build(ASSETS)
    if profile == "local":
        from inputs import apply

        apply(ROOT / "Local", WORK, art_only)
    print("PLATES READY", len(timeline["cues"]), "strokes", len(timeline["points"]), "samples")


if __name__ == "__main__":
    prepare("local" if "--local" in sys.argv else "demo", "--art-only" in sys.argv)
