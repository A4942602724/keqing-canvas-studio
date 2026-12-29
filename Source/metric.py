# SPDX-License-Identifier: GPL-3.0-or-later
# camera-space audit, one entry for every evaluated pose
def v2(p, v):
    return [round(z0, 3) for z0 in project(p, v)]


facts = {}
maxarm = 0
maxskin = 0
for f, p in actors.items():
    row = dict(
        root=[round(v, 4) for v in (p.xx, p.yy, p.size, p.depth)],
        head=v2(p, p.head),
        face=v2(p, p.face),
        yaw=round(p.yaw, 3),
        lock={
            label: [sg, tag, v2(p, goal), round(delta, 3)]
            for label, (sg, tag, goal, delta) in p.interactions.items()
        },
        pen=v2(p, p.hands[-1]["人指"]) if 922 <= beat_at(f) <= 1558 else None,
        penmiss=round(getattr(p, "niberr", 0), 4),
        eyes=[round(x, 2) for x in eyes(beat_at(f))],
        arms={},
    )
    for sg, b in side.items():
        h = p.hands[sg]
        elbow = h["E"]
        vec1 = h["E"] - h["S"]
        vec2 = h["W"] - h["E"]
        maxarm = max(maxarm, p.err[sg] * p.size)
        row["arms"][sg] = {k: v2(p, h[k]) for k in ("S", "E", "W", "P", "人指", "親指", "中指")}
        row["arms"][sg].update(
            err=round(p.err[sg] * p.size, 3),
            ang=round(math.degrees(vec1.angle(vec2)), 2),
            wrist=round(math.degrees(vec2.angle(h["F"])), 2),
            leg=[v2(p, v) for v in p.foot[sg]],
            normal=vec(h["N"]),
        )
    facts[f] = row
    if "eval" in arg:
        s.frame_set(f)
        from bpy_extras.object_utils import world_to_camera_view

        def camera_error(pt, wpt):
            uv = world_to_camera_view(s, cam, rig.matrix_world @ wpt)
            return ((pt[0] - uv.x * 2560) ** 2 + (pt[1] - (1 - uv.y) * 1440) ** 2) ** 0.5

        row["optical"] = round(
            max(
                [camera_error(row["face"], p.face)]
                + [
                    camera_error(row["arms"][sg]["人指"], pb["人指先" + b].head)
                    for sg, b in side.items()
                ]
            ),
            4,
        )
        err = max(
            (pb[n].head - p.pos[n]).length
            for n in ("頭", "腕.L", "腕.R", "ひじ.L", "ひじ.R", "手首.L", "手首.R")
        )
        err = max(
            [err] + [(pb["人指先" + b].head - p.hands[sg]["人指"]).length for sg, b in side.items()]
        )
        if hasattr(p, "niberr"):
            err = max(err, (pb["人指先.R"].head - p.hands[-1]["人指"]).length)
        row["readback"] = round(err * p.size, 5)
        maxskin = max(maxskin, err * p.size)
bad = [(f, d["penmiss"]) for f, d in facts.items() if d["penmiss"] > 1]
print(
    "SPATIAL",
    len(facts),
    maxarm,
    maxskin,
    "maxpen",
    max(bad, key=lambda x: x[1], default=0),
    "off",
    len(bad),
    flush=True,
)
(build_root / (opt("auditname", "metric") + ".json")).write_text(
    json.dumps(facts, ensure_ascii=False, separators=(",", ":")), encoding="utf8"
)
