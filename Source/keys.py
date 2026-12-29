# SPDX-License-Identifier: GPL-3.0-or-later
# Frame curves, monotone cubic with timed slow-in and slow-out
from functools import lru_cache
import bisect


class Track:
    def __init__(self, rows):
        rows = sorted(rows, key=lambda r: r[0])
        self.frames = [r[0] for r in rows]
        self.keys = [tuple(r[1:]) for r in rows]
        self.n = len(rows)
        slopes = []
        h = []
        for j in range(self.n - 1):
            dt = self.frames[j + 1] - self.frames[j]
            assert dt > 0, rows[j]
            h.append(dt)
            slopes.append(tuple((b - a) / dt for a, b in zip(self.keys[j], self.keys[j + 1])))
        self.vel = [(0.0,) * len(self.keys[0])]
        for j in range(1, self.n - 1):
            a = 2 * h[j] + h[j - 1]
            b = 2 * h[j - 1] + h[j]
            self.vel.append(
                tuple(
                    0 if x * y <= 0 or h[j] < 1.01 or h[j - 1] < 1.01 else (a + b) / (a / x + b / y)
                    for x, y in zip(slopes[j - 1], slopes[j])
                )
            )
        self.vel.append(self.vel[0])

    @lru_cache(maxsize=1700)
    def __call__(self, f):
        if f <= self.frames[0]:
            return self.keys[0]
        if f >= self.frames[-1]:
            return self.keys[-1]
        j = bisect.bisect_right(self.frames, f) - 1
        t = self.frames[j]
        d = self.frames[j + 1] - t
        x = (f - t) / d
        t2 = x * x
        t3 = t2 * x
        u = 3 * t2 - 2 * t3
        v = (t3 - 2 * t2 + x) * d
        q = (t3 - t2) * d
        return tuple(
            a + u * (b - a) + v * i + q * k
            for a, b, i, k in zip(self.keys[j], self.keys[j + 1], self.vel[j], self.vel[j + 1])
        )

    def v(self, f):
        return self(f)[0]


def mono(*points):
    return Track(list(zip(points[0::2], points[1::2]))).v


def curve(o, path, rows, group="", tol=0.00008, interp="LINEAR", force=False):
    if not rows:
        return
    cb = BA.channelbag(o, True)
    X = np.asarray(rows, dtype=np.float64)
    if not np.isfinite(X).all():
        raise ValueError(path)
    N, C = X.shape
    # shared time knots for all components, Euclidean joint error bounded
    mask = np.zeros(N, dtype=bool)
    mask[0] = mask[-1] = True
    if N > 2 and tol > 0:
        stack = [(0, N - 1)]
        while stack:
            a, b = stack.pop()
            if b <= a + 1:
                continue
            section = X[a + 1 : b]
            dist = (section[:, 0] - X[a, 0]) / (X[b, 0] - X[a, 0])
            error = section[:, 1:] - (X[a, 1:] + dist[:, None] * (X[b, 1:] - X[a, 1:]))
            norms = np.einsum("ij,ij->i", error, error)
            k = np.argmax(norms)
            if norms[k] > tol**2:
                k += a + 1
                mask[k] = True
                stack.extend(((a, k), (k, b)))
        X = X[mask]
    if not force and len(X) <= 2 and np.max(np.abs(X[0, 1:] - X[-1, 1:])) < 0.0000001:
        return False
    for i in range(C - 1):
        fc = cb.fcurves.new(path, index=i, group_name=group or "")
        pts = fc.keyframe_points
        pts.add(len(X))
        pts.foreach_set("co", np.ascontiguousarray(X[:, [0, i + 1]], dtype=np.float32).ravel())
        enum = pts[0].bl_rna.properties["interpolation"].enum_items[interp].value
        pts.foreach_set("interpolation", np.full(len(X), enum, np.int32))
        fc.update()
    return True


def channel(owner, prop, rows, group="", tol=0.00008, interp="LINEAR"):
    try:
        val = getattr(owner, prop)
        if not hasattr(val, "__len__"):
            setattr(owner, prop, float(rows[0][1]))
        else:
            setattr(owner, prop, tuple(rows[0][1:]))
    except (AttributeError, TypeError):
        pass
    curve(owner.id_data, owner.path_from_id(prop), rows, group, tol, interp)


def toquat(M3, prev=None):
    q = M3.to_quaternion()
    if prev and q.dot(prev) < 0:
        q.negate()
    return q


def saveangles(ob, anglekeys, tol=0.0001):
    ob.rotation_mode = "QUATERNION"
    prev = None
    rows = []
    for f, ang in anglekeys:
        prev = toquat(ang, prev)
        rows.append((f, *prev))
    channel(ob, "rotation_quaternion", rows, "旋转", tol)


def visibility(ob, periods):
    for prop in ("hide_render", "hide_viewport"):
        first = periods[0][0]
        if first > 1:
            key(ob, prop, 1, True)
        for a, b in periods:
            key(ob, prop, a, False)
            key(ob, prop, b + 1, True)


def constant(o):
    for fc in BA.fcurves(o):
        for p in fc.keyframe_points:
            p.interpolation = "CONSTANT"


def linear(o):
    for fc in BA.fcurves(o):
        for p in fc.keyframe_points:
            p.interpolation = "LINEAR"
