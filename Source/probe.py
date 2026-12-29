# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path


def collect(motion):
    info = {}

    def one(p, sg):
        hand = p.hands[sg]
        Rm = p.R0.transposed()
        reg = [Rm @ (hand[n] - p.tr) for n in ("S", "E", "W", "P", "人指", "親指", "中指")]
        pos = [hand[n] for n in ("S", "E", "W", "P", "人指", "親指", "中指")]
        a = reg[0]
        b = reg[1]
        c = reg[2]
        d1 = (b - a).normalized()
        d2 = (c - b).normalized()
        ray = (c - a).normalized()
        pole = (b - a - ray * (b - a).dot(ray)).normalized()
        return np.array(
            [
                *reg,
                *pos,
                ray,
                pole,
                d1,
                d2,
                p.R0.transposed() @ hand["N"],
                p.R0.transposed() @ hand["F"],
                *p.foot[sg],
                p.tr,
                p.head,
                p.face,
            ]
        )

    bones = sorted(n for n in next(iter(motion.values())).q)
    info["bones"] = np.array(bones)
    info["frames"] = np.array(list(motion))
    info["q"] = np.array([[p.q[n] for n in bones] for p in motion.values()], dtype="float32")
    info["L"] = np.array([one(p, 1) for p in motion.values()], dtype="float32")
    info["R"] = np.array([one(p, -1) for p in motion.values()], dtype="float32")
    info["stage"] = np.array(
        [
            [p.xx, p.yy, p.size, p.yaw, p.turn, p.hpan, p.depth, p.bow, p.hbow, p.shrug]
            for p in motion.values()
        ],
        dtype="float32",
    )
    info["pen"] = np.array(
        [[*p.pen[0], *p.pen[1], p.pen[2]] if hasattr(p, "pen") else [0.0] * 7 for p in motion.values()]
    )
    info["rot"] = np.array(
        [[p.hands[sg]["H"] for sg in [1, -1]] for p in motion.values()], dtype="float32"
    )
    info["err"] = np.array([[p.err[sg] * p.size for sg in [1, -1]] for p in motion.values()])
    np.savez(build_root / (opt("probename", "rawMotion") + ".npz"), **info)
    print("PROBE", len(info["frames"]), len(info["bones"]), flush=True)


collect(actors)
