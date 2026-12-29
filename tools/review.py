# SPDX-License-Identifier: GPL-3.0-or-later
"""Create an offline review page from the newly rendered video. No server or network calls."""

from pathlib import Path
from io import BytesIO
import base64
import json
import subprocess
import sys
from PIL import Image
from scipy.ndimage import gaussian_filter1d
import numpy as np

# First frame, displayed title, thumbnail frame. All are final frames, not story beats.
CHAPTERS = [
    (1, "港口初遇", 32),
    (115, "抬眼，够到窗框", 164),
    (180, "探出窗口", 214),
    (252, "等你看懂", 328),
    (365, "皱着眉笑", 402),
    (450, "轻跳点新建", 561),
    (618, "一起画吧", 731),
    (766, "选笔和颜色", 844),
    (899, "想好了", 960),
    (1000, "指尖画长发", 1140),
    (1310, "画一张笑脸", 1399),
    (1577, "换你画小花", 1726),
    (1793, "圆圆的手", 1910),
    (1943, "太阳和草地", 2199),
    (2256, "最后一颗心", 2319),
    (2398, "找小手", 2517),
    (2560, "击掌", 2580),
    (2593, "双手比耶", 2654),
]


def poster(movie, frame, w):
    h = w * 9 // 16
    buf = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-ss",
            str((frame - 1) / 30),
            "-i",
            str(movie),
            "-an",
            "-frames:v",
            "1",
            "-vf",
            f"scale={w}:{h}:flags=lanczos",
            "-pix_fmt",
            "rgb24",
            "-f",
            "rawvideo",
            "-",
        ]
    )
    pic = Image.frombytes("RGB", (w, h), buf)
    png = BytesIO()
    pic.save(png, "JPEG", quality=86, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(png.getvalue()).decode("ascii")


def track(poses):
    points = []
    for f in range(1, 2671):
        d = poses[str(f)]
        x, y = d["face"]
        p = d["root"][2]
        arm = "1" if f <= 590 or 755 <= f <= 907 else "-1"
        px, py = d["arms"][arm]["人指" if f < 2520 else "P"]
        level = 2.65
        if 2588 <= f:
            px, py = x, y
            level = 1.55
        if 1656 <= f < 2398:
            u, v = d["arms"]["1"]["P"]
            px, py = (u + px) / 2, (v + py) / 2
            level = 1.8
        points.append([x, y - 0.032 * p, np.clip(2770 / p, 1.65, 4.2) * 100, px, py, level * 100])
    a = np.array(points)
    a[:, :3] = gaussian_filter1d(a[:, :3], 3, axis=0, mode="nearest")
    a[:, 3:] = gaussian_filter1d(a[:, 3:], 2, axis=0, mode="nearest")
    return np.rint(a).astype("int32").tolist()


def render(out):
    movie = out / "Canvas.mp4"
    poses = json.loads((out / "Blocking.json").read_text(encoding="utf8"))
    clips = [[f, title, poster(movie, thumb, 272)] for f, title, thumb in CHAPTERS]
    templ = Path(__file__).with_name("viewer.html").read_text(encoding="utf8")
    s = templ.replace("@@POSTER@@", poster(movie, 2654, 1280))
    s = s.replace("@@CLIPS@@", json.dumps(clips, separators=(",", ":"), ensure_ascii=False))
    s = s.replace("@@TRACKS@@", json.dumps(track(poses), separators=(",", ":")))
    if "@@" in s or s.count("data:image/jpeg;base64,") != len(clips) + 1:
        raise ValueError("Incomplete review page")
    (out / "Review.html").write_text(s, encoding="utf8", newline="\n")
    print("Review.html", len(clips), "chapters, 2670 frames. Keep it next to Canvas.mp4.")


if __name__ == "__main__":
    render(Path(sys.argv[1]).resolve())
