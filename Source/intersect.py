# SPDX-License-Identifier: GPL-3.0-or-later
import bpy, numpy as np
import json, sys, time
from pathlib import Path
from mathutils.bvhtree import BVHTree
from collections import defaultdict, Counter

arg = sys.argv[sys.argv.index("--") + 1 :]
sc = bpy.context.scene
if not bpy.app.background:
    raise RuntimeError("Use this read-only mesh test through run.py contacts")
if "--frames" in arg:
    frames = set()
    for item in arg[arg.index("--frames") + 1].split(","):
        ends = [int(x) for x in item.split("-")]
        frames.update(range(ends[0], ends[-1] + 1))
    frames = sorted(frames)
elif "detail" in arg:
    frames = [int(e) for e in arg[5].split(",")]
else:
    frames = range(int(arg[1]), int(arg[2]) + 1, int(arg[3]) if len(arg) > 3 else 1)
if not frames or min(frames) < sc.frame_start or max(frames) > sc.frame_end:
    raise ValueError("Frame range is outside the saved 3D stage")
sc.frame_set(frames[0])
ob = bpy.data.objects["刻晴"]
dg = bpy.context.evaluated_depsgraph_get()
mesh = ob.evaluated_get(dg).data
gs = [v.name for v in ob.vertex_groups]
b0 = ob.parent


def bone(v):
    gg = [t for t in v.groups if gs[t.group] in b0.data.bones]
    t = max(gg, key=lambda t: t.weight, default=None)
    return gs[t.group] if t else "0"


groups = [bone(v) for v in mesh.vertices]


def kinds(m, g):
    side = g[-1] if g.endswith((".R", ".L")) else ""
    if m in [20, 24]:
        return "hand" + side
    if g.startswith(("手捩", "手首")):
        return "glove" + side
    if g.startswith(("腕", "ひじ", "肩")):
        return "arm" + side
    if g.startswith(("袖_",)) or m == 14:
        return "sleeve" + side
    if g.startswith("裙_"):
        return "hem"
    if m in [25, 28] or g.startswith(("足", "ひざ", "下半身")):
        return "legs"
    if m in (10, 12, 19, 22):
        return "hair"
    if m < 10:
        return "face"
    if m in (13, 15, 16, 17, 18, 21, 23, 29):
        return "torso"
    return "other"


verts = defaultdict(list)
for tri in mesh.loop_triangles:
    ids = tuple(tri.vertices)
    m = tri.material_index
    label = Counter(kinds(m, groups[j]) for j in ids).most_common()[0][0]
    verts[label].append(ids)
part = {}
for label, indices in verts.items():
    vid, local = np.unique(np.array(indices), return_inverse=True)
    part[label] = (vid, local.reshape(-1, 3).tolist())
print("Parts", [(x, len(y[0])) for x, y in part.items()], flush=True)
pairs = []
for k in "LR":
    for area in ("hand" + k, "glove" + k):
        for hit in (
            "hem",
            "torso",
            "legs",
            "hair",
            "face",
            "sleeveL",
            "sleeveR",
            "arm" + ("L" if k == "R" else "R"),
            "glove" + ("L" if k == "R" else "R"),
        ):
            if "glove" in area and "glove" in hit and k == "R":
                continue
            if hit in part and area in part:
                pairs.append((area, hit))
for a, b in (("handL", "handR"), ("hem", "legs")):
    if a in part and b in part:
        pairs.append((a, b))
    else:
        print("Unmapped regions, check kinds():", a, b)
if not pairs:
    raise ValueError("No testable mesh pairs. Check the material and vertex-group mapping in kinds().")
points = np.empty((len(mesh.vertices), 3), dtype="float32")
result = {}
t0 = time.perf_counter()


def get(i):
    sc.frame_set(i)
    me = ob.evaluated_get(dg).data
    if len(me.vertices) != len(points):
        raise ValueError("Variable topology is not supported")
    me.vertices.foreach_get("co", points.ravel())
    bvh = {}
    bounds = {}
    score = {}
    for key, (uids, indices) in part.items():
        ps = points[uids]
        bounds[key] = (ps.min(axis=0), ps.max(axis=0))
    for a, b in pairs:
        if np.any(bounds[a][0] > bounds[b][1]) or np.any(bounds[b][0] > bounds[a][1]):
            continue
        for key in (a, b):
            if key in bvh:
                continue
            uids, indices = part[key]
            bvh[key] = BVHTree.FromPolygons(
                points[uids].tolist(), indices, all_triangles=True, epsilon=0.00002
            )
        hits = bvh[a].overlap(bvh[b])
        if hits:
            if a == "hem":
                # leg seam at the waist does not count
                hits = [(n, m) for n, m in hits if points[verts[a][n][0], 2] < 0.817]
                if not hits:
                    continue
            if "detail" in arg:
                T = b0.pose.bones["全ての親"].matrix @ b0.data.bones["全ての親"].matrix_local.inverted()
                for ii, jj in hits[:1]:
                    tt = verts[a][ii]
                    ss0 = verts[b][jj]
                    print(
                        "DETAIL",
                        i,
                        a,
                        b,
                        [groups[z] for z in tt],
                        [groups[z] for z in ss0],
                        list(set(tt).intersection(ss0)),
                        np.round(
                            ((points[list(tt)] - np.array(T.translation)) @ np.array(T.to_3x3())).mean(
                                axis=0
                            )
                            * 1000,
                            1,
                        ),
                    )
            score[a + "-" + b] = len(hits)
    return score


for i in frames:
    result[i] = get(i)
    if i % 100 == 0:
        print("check", i, round(time.perf_counter() - t0, 2), flush=True)
Path(arg[0] + ".json").write_text(json.dumps(result), encoding="utf8")
print("Candidate frames", sum(bool(row) for row in result.values()), "of", len(result))
print("elapsed", time.perf_counter() - t0)
