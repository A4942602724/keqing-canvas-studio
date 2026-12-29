# SPDX-License-Identifier: GPL-3.0-or-later
import os

# Build a lightweight garment and collision surfaces in pelvis space. They use MDD vertex tracks.
import numpy as np
from pathlib import Path
from math import sin, cos, pi
import sys, struct
from scipy.ndimage import gaussian_filter1d

root = (
    Path(os.environ.get("CANVAS_BUILD", Path(__file__).resolve().parents[1] / "Build" / "demo"))
    / "Cloth"
)
infile = sys.argv[1]
outdir = root / sys.argv[2]
outdir.mkdir(exist_ok=True)
a = np.load(root / (infile + ".npz"))
H, S, B, R = [a[k].astype(float) for k in ("hem", "silk", "body", "root")]
pre = 30
F = len(H)


def sep(V):
    return np.linalg.norm(V, axis=-1, keepdims=True)


def unit(V):
    return V / np.maximum(1.0e-9, sep(V))


def mvpad(q):
    return np.concatenate([np.repeat(q[:1], pre, axis=0), q])


def mdd(n, q):
    q = mvpad(q)
    with (outdir / (n + ".mdd")).open("wb") as fp:
        fp.write(struct.pack(">2i", q.shape[0], q.shape[1]))
        fp.write(np.asarray(np.arange(len(q)) / 30, dtype=">f4").tobytes())
        fp.write(q.astype(">f4").tobytes())


def smooth(q, w):
    return gaussian_filter1d(q, w, axis=0, mode="nearest")


def rotate(A, theta):
    c = np.cos(theta)
    s = np.sin(theta)
    X = A[..., 0]
    Y = A[..., 1]
    return np.stack([c * X - s * Y, c * Y + s * X, A[..., 2]], axis=-1)


# Use local stage travel for inertia, avoiding lens changes and viewport resizes.
x = R[:, 8]
d = R[:, 7]
spd = np.diff(x, prepend=x[0]) / d
yaw = R[:, 0]
angle = np.radians(smooth(yaw, 1.4) * 0.32)
inertia = np.stack(
    [
        R[:, 4] + 0.17 * np.cumsum(np.clip(smooth(spd, 2.7), -0.026, 0.026)),
        R[:, 5] - 0.093 * R[:, 9],
        R[:, 6] * 0.63,
    ],
    axis=-1,
)


def World(ps):
    return rotate(ps, angle[:, None]) + inertia[:, None, :]


def triq(faces, rows, cols, cyclic=False, offset=0, rev=False):
    for j0 in range(rows - 1):
        a = offset + j0 * cols
        for k in range(cols if cyclic else cols - 1):
            q = (a + k, a + (k + 1) % cols, a + (k + 1) % cols + cols, a + k + cols)
            faces.append(q[::-1] if rev else q)


# rings from the native MMD joint strips
hf = []
hv = H.reshape(F, -1, 3)
triq(hf, 7, 16, True, rev=True)
hw = np.repeat([1, 1, 0.87, 0.701, 0.57, 0.48, 0.39], 16)
# sleeve ribbons. Pin at the cuff, allow a free trailing edge.
sf = []
sv = []
sw = []
for sg in [0, 1]:
    side = 1 - 2 * sg
    v = S[:, sg]
    axis = unit(np.gradient(v, axis=1))
    wd = unit(np.cross(axis, np.array([0, 1.0, 0.05])))
    wd *= side
    radius = 0.031 + 0.033 * np.linspace(0, 1, 19) ** 1.15
    strip = (
        v[:, :, None, :]
        + wd[:, :, None, :]
        * radius[None, :, None, None]
        * np.array([-1.0, 0.0, 1.0])[None, None, :, None]
    )
    sv.append(strip.reshape(F, -1, 3))
    triq(sf, 19, 3, False, 57 * sg, sg == 1)
    sw.extend(
        np.repeat(
            [
                1,
                1,
                0.972,
                0.947,
                0.91,
                0.88,
                0.84,
                0.80,
                0.775,
                0.76,
                0.745,
                0.73,
                0.723,
                0.715,
                0.71,
                0.69,
                0.67,
                0.66,
                0.65,
            ],
            3,
        )
    )
sv = np.concatenate(sv, axis=1)
# Smooth swept capsules. An anatomical frame is parallel-transported to avoid spinning contact surfaces.
cs = []
cf = []


def capsule(a, b, r0, r1, k=12):
    axis = unit(b - a)
    n = np.zeros_like(axis)
    e = np.array([1.0, 0, 0])
    if abs(e @ axis[0]) > 0.92:
        e = np.array([0.0, 1.0, 0.0])
    for j in range(len(n)):
        u = axis[j]
        e = e - (e @ u) * u
        e = e / np.linalg.norm(e)
        n[j] = e
    side = np.cross(axis, n)
    r = np.arange(k) * 2 * pi / k
    v = n[:, None] * np.cos(r)[None, :, None] + side[:, None] * np.sin(r)[None, :, None]
    stations = [
        (0, -0.96, 0.28),
        (0, -0.72, 0.71),
        (0, -0.39, 0.94),
        (0, 0, 1),
        (0.32, 0, 1),
        (0.66, 0, 1),
        (1, 0, 1),
        (1, 0.38, 0.94),
        (1, 0.72, 0.71),
        (1, 0.96, 0.28),
    ]
    ps = []
    for t, z, sc in stations:
        rad = r0 * (1 - t) + r1 * t
        center = (a * (1 - t) + b * t) + axis * rad * z
        ps.append(center[:, None] + v * sc * rad)
    off = len(cs) * k * len(stations)
    triq(cf, len(stations), k, True, off)
    cs.append(np.concatenate(ps, axis=1))


for j in range(2):
    A, C, U, E, W, P, M, I = [B[:, j, k] for k in range(8)]
    capsule(A, C, 0.085, 0.068)
    capsule(E, W, 0.037, 0.032)
    capsule(W, P, 0.027, 0.034)
    capsule(P, (M + I) * 0.5, 0.032, 0.019)
# Only the moving colliders that can enter the skirt or sleeve.
cv = np.concatenate(cs, axis=1)
meta = dict(n=F, pre=pre, first=a["first"], angle=angle, offset=inertia)
for key, pts, faces, wgt in (("Hem", hv, hf, hw), ("Silk", sv, sf, sw), ("Collider", cv, cf, [])):
    world = World(pts)
    mdd(key, world)
    meta[key + "p"] = world[0].astype(np.float32)
    meta[key + "f"] = np.int32(faces)
    meta[key + "w"] = np.float32(wgt)
    if key != "Collider":
        meta[key + "base"] = pts.astype("float32")
print("MDD", F, pre, file=sys.stdout)
np.savez(outdir / "model.npz", **meta)
