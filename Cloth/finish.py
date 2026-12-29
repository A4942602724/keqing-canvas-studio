# SPDX-License-Identifier: GPL-3.0-or-later
import os

# A soft spatial and temporal filter on the deformation, not on the motion of the performer.
from pathlib import Path
from scipy.ndimage import gaussian_filter1d as gauss
import numpy as np, sys

base = (
    Path(os.environ.get("CANVAS_BUILD", Path(__file__).resolve().parents[1] / "Build" / "demo"))
    / "Cloth"
)
root = base / sys.argv[1]
A = dict(np.load(root / "model.npz"))
res = dict(np.load(root / "result.npz"))
H = A["Hembase"].reshape(-1, 7, 16, 3)
S = A["Silkbase"].reshape(-1, 2, 19, 3, 3)[:, :, :, 1, :]


def smooth(q, w, axis=0):
    return gauss(q, w, axis=axis, mode="nearest")


def norm(a):
    return np.linalg.norm(a, axis=-1, keepdims=True)


def unit(a):
    return a / np.maximum(norm(a), 1e-9)


def soft(q, r):
    return q * np.minimum(1, r / np.maximum(norm(q), 1e-9))


def relax(src, q, dim, frac, lim):
    dq = np.diff(q, axis=dim)
    normal = np.diff(src, axis=dim)
    delta = unit(dq) - unit(normal)
    delta = smooth(delta, 1.19)
    delta = soft(delta, lim)
    ds = unit(unit(normal) + delta * frac) * norm(normal)
    return np.concatenate(
        (np.take(src, [0], axis=dim), np.take(src, [0], axis=dim) + np.cumsum(ds, axis=dim)), axis=dim
    )


w = res["hem"] - H
F = len(w)
w = gauss(w, 0.48, axis=2, mode="wrap")
w = smooth(w, 0.71, 1)
w[:, 0] = 0
# Keep normal fullness at the side seam and the thickness of both skirt layers.
v = H + w
for k in range(16):
    t = k * np.pi / 8
    u = np.linspace(0, 1, 7)
    if 3 <= k <= 5 or 11 <= k <= 13:
        sign = 1 if k < 8 else -1
        v[:, :, k, 0] = sign * np.maximum(v[:, :, k, 0] * sign, H[:, :, k, 0] * sign + 0.014 * u)
    if k in (14, 15, 0, 1, 2):
        v[:, :, k, 1] = np.minimum(
            v[:, :, k, 1], H[:, :, k, 1] - 0.040 * u * (1 if k in (1, 2, 14, 15) else 0.66)
        )
fine = relax(H, v, 1, 1.0, 0.493)
silk = res["silk"] - S
silk = smooth(silk, 1.51, 2)
silk -= silk[:, :, 0:1]
raw = relax(S, S + silk, 2, 0.64, 0.279)
# Reduce residual flutter at the upper pin
for j in range(1, 19):
    t = j / 18
    raw[:, :, j] = S[:, :, j] + (raw[:, :, j] - S[:, :, j]) * (0.33 + 0.67 * t)
np.savez(root / "filtered.npz", first=A["first"], hem=fine, silk=raw)
for name, a in [("hem", fine - H), ("silk", raw - S)]:
    print(name, "filtered offsets, mm", np.quantile(norm(a) * 1000, [0.5, 0.95, 0.99, 1]))
