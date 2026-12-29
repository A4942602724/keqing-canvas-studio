# SPDX-License-Identifier: GPL-3.0-or-later
# -*- coding: utf-8 -*-
# 原创新拟音。全片没有音乐、对白和引导音。
from director import *
from scipy import signal
from scipy.io import wavfile
import csv, sys

sr = 48000
spf = sr // 30
N = spf * END
rd = np.random.default_rng(1229)
uniform = rd.uniform
loc = Path(__file__).parent
path = Path(sys.argv[1]) if len(sys.argv) > 1 else assets.parent / "Render" / "Audio"
path.mkdir(exist_ok=True, parents=True)
castfile = Path(sys.argv[2]) if len(sys.argv) > 2 else assets.parent / "Render" / "Blocking.json"
data = json.loads(castfile.read_text(encoding="utf8"))


def tm(d):
    return np.arange(round(sr * d)) / sr


def fade(x, d):
    return np.clip(x / d, 0, 1) ** 1.25


def unit(x):
    return x / max(1e-7, np.max(abs(x)))


def noisy(t, low=50, upper=10000, order=2):
    s = signal.butter(order, [low, upper], btype="bandpass", fs=sr, output="sos")
    y = signal.sosfilt(s, rd.normal(size=len(t)))
    return y / np.std(y)


def rattle(t, f0, d, spread=0.1):
    return np.sin(2 * pi * f0 * (t + spread * 0.012 * (1 - np.exp(-t / 0.012)))) * np.exp(-t / d)


def contact(scale=1.0, hard=0.13):
    # Soft flesh on a glossy surface, aperiodic low body, a moment of fingertip friction
    t = tm(0.162)
    w = np.exp(-((t * scale / 0.014) ** 1.18))
    y = (noisy(t, 138, 664) * 0.62 + 0.4 * noisy(t, 262, 1394)) * w
    y += noisy(t, 880, 3617) * hard * np.exp(-t * scale / 0.006)
    y += 0.57 * rattle(t, 274 * scale, 0.014, 0.13) + 0.17 * rattle(t, 609 * scale, 0.006, 0.08)
    return unit(fade(t, 0.0012 / scale) * y)


# Use a local Foley bank, or the generated test impulses.
timebase, tx = wavfile.read(assets / "Touch.wav")
if timebase != sr or tx.ndim != 2 or tx.shape[1] != 2 or tx.dtype != np.int16 or len(tx) < sr * 12.47:
    raise ValueError("Touch.wav must be 48 kHz stereo PCM16, at least 12.47 seconds")
tx = tx.astype(float).mean(axis=1) / 32768.0


def shaped(a, b, low, hi, trim=True):
    z = tx[round(a * sr) : round(b * sr)].copy()
    z = signal.sosfilt(signal.butter(2, [low, hi], btype="bandpass", fs=sr, output="sos"), z)
    if trim:
        sel = np.flatnonzero(abs(z) > np.max(abs(z)) * 0.052)
        z = z[max(0, sel[0] - 10) :]
    z *= fade(np.arange(len(z))[::-1] / sr, 0.012)
    return unit(z)


def tune(z, ratio):
    return np.interp(np.arange(0, len(z), ratio), np.arange(len(z)), z)


clicks = [shaped(a, b, 176, 13400) for a, b in ((0.21, 0.51), (1.10, 1.35), (2.01, 2.3))]
taps = [shaped(a, b, 147, 4877) for a, b in ((3.076, 3.273), (4.008, 4.219))]


def fingertip(k):
    body = contact(0.938 + k * 0.21, 0.218)
    detail = tune(taps[int(k * 100) % 2], k * 0.757)
    z = np.zeros(max(len(body), len(detail)))
    z[: len(body)] += 0.39 * body
    z[: len(detail)] += 0.8 * detail
    return unit(z)


def mouse(j, rate=1.0, small=False):
    y = clicks[j % 3]
    if small:
        y = y[: round(0.046 * sr)].copy()
        y *= fade(np.arange(len(y))[::-1] / sr, 0.008)
        y = signal.sosfilt(signal.butter(2, 5190, fs=sr, output="sos"), y)
    return tune(unit(y), rate)


swipes = [shaped(a, b, 285, 6900, False) for a, b in ((5.25, 5.93), (6.0, 6.66), (6.87, 7.26))]
graphite = [
    shaped(a, b, 431, 9360, False)
    for a, b in ((8.21, 8.789), (9.34, 9.678), (9.93, 10.333), (10.49, 10.99))
]


def texture(y, tracks, t, amount):
    z = tracks[int(uniform(0, len(tracks)))]
    at = np.arange(len(t)) * uniform(0.88, 1.16) + uniform(0.0, 0.21) * len(z)
    fr = np.abs((at / len(z) + 1) % 2 - 1)
    z = np.interp(fr * len(z), np.arange(len(z)), z)
    z = signal.sosfilt(signal.butter(2, 220, fs=sr, btype="highpass", output="sos"), z)
    env = fade(t, 0.034) * fade(t[-1] - t, 0.056)
    return y * (1 - amount) + z * env * amount


def flick(d, fr=550, high=4100):
    t = tm(d)
    p = t / d
    env = np.sin(p * pi) ** 2.1 * (0.68 + 0.25 * np.sin(p * 11.3) + 0.31 * np.sin(p * 7.1))
    micro = 1 + 0.174 * noisy(t, 18, 109)
    return unit(
        micro
        * env
        * (
            0.85 * noisy(t, fr, high)
            + 0.45 * noisy(t, 100, fr + 220) * np.sin(p * 4.8)
            + 0.2 * noisy(t, 4000, 8000) * np.sin(p * 7.9)
        )
    )


def air(d, deep, wide):
    t = tm(d)
    p = t / d
    env = np.sin(p * pi) ** 1.9 * (0.54 + 0.42 * p)
    return unit(
        env
        * (
            noisy(t, deep, wide) * (0.28 + p)
            + noisy(t, 65, 237) * (0.84 - p * 0.58)
            + 0.18 * noisy(t, 1214, 3911) * p
        )
    )


def palm():
    t = tm(0.48)
    cl = (
        noisy(t, 866, 9450) * np.exp(-t / 0.014) * 0.88 + noisy(t, 196, 2001) * np.exp(-t / 0.035) * 0.52
    )
    cl += (
        rattle(t, 684, 0.021, 0.32) * 0.64
        + rattle(t, 391, 0.041, 0.3) * 0.73
        + rattle(t, 1381, 0.013) * 0.18
    )
    for a in (0.0022, 0.0051, 0.0088, 0.0125):
        cl += noisy(t, 2060, 9890) * np.exp(-abs(t - a) / 0.00178) * 0.26
    return unit(fade(t, 0.00011) * cl)


def brush(key):
    # The microtexture is indexed by distance rather than time. Slight changes in direction
    # alter how much of the fingertip is in contact. No periodic oscillator is used.
    a, b = timing[key]
    xy = np.array([art(f) for f in range(a, b + 1)])
    d = (b - a + 0.41) / 30
    t = tm(d)
    n = len(t)
    dif = np.gradient(xy, axis=0)
    vel = np.linalg.norm(dif, axis=1)
    ang = np.unwrap(np.arctan2(dif[:, 0], dif[:, 1]))
    rot = abs(np.gradient(ang))
    u = np.linspace(0, b - a, n)
    keys = np.arange(b - a + 1)
    sp = np.interp(u, keys, np.clip(vel * 0.089, 0.08, 2.4))
    sp = signal.sosfilt(signal.butter(1, 16, fs=sr, output="sos"), sp)
    turn = np.interp(u, keys, np.clip(rot * 1.3, 0, 0.9))
    theta = np.interp(u, keys, ang)
    pan = np.interp(u, keys, xy[:, 0])
    purple = key.startswith("V")
    length = np.cumsum(np.sqrt(0.039 + sp)) * 0.124
    x0 = np.arange(round(length[-1]) + 22)
    grain = rd.normal(size=len(x0))
    m = rd.random(len(x0))
    detail = np.interp(length, x0, grain * (0.14 + (m > 0.926) * 1.7))
    detail = signal.sosfilt(
        signal.butter(2, 244.0 if purple else 440.0, btype="highpass", fs=sr, output="sos"), detail
    )
    contact = signal.sosfilt(
        signal.butter(
            2, [470.0, 1360.0] if purple else [720.0, 3150.0], btype="bandpass", fs=sr, output="sos"
        ),
        detail,
    )
    # Soft glide at the start, a lighter tail as the finger leaves the screen.
    lengthnorm = length / (length[-1] + 0.001)

    def curve(a, b):
        return np.sin(np.clip(lengthnorm * a + b, 0, 1) * np.pi / 2) ** 1.4

    force = (
        curve(4.2, 0.079)
        * curve(-3.3, 3.326)
        * (0.715 + 0.222 * np.sin(6.7 * lengthnorm + uniform(-0.26, 1.64)))
    )
    ripple = (
        0.7
        + 0.28 * np.cos(theta * 2 + uniform(0, 5))
        + 0.12 * np.sin(18.63 * lengthnorm + uniform(1, 6))
    )
    pulse = np.clip(0.87 + 0.26 * noisy(t, 1.46, 9) + 0.112 * noisy(t, 12, 87), 0.089, 1.48)
    flutter = (0.42 + sp**0.75) * np.clip(ripple, 0.21, 1.12) * pulse * force * (1 - turn * 0.28)
    y = (
        detail * 0.35
        + contact * (0.58 if purple else 0.84)
        + noisy(t, 1420, 3590) * (0.009 if purple else 0.046)
    )
    # A few tiny changes in pressure. Sparse contact impulses, never a steady hiss.
    for j in range(int(3 * d) + 1):
        ct = uniform(0.08, d * 0.89) if d > 0.12 else d * 0.37
        width = uniform(0.016, 0.067)
        w = np.exp(-(((t - ct) / width) ** 2)) * uniform(0.34, 0.93)
        y += w * (contact * 0.35 + noisy(t, 206 if purple else 640, 915 if purple else 4050) * 0.11)
    y = y * flutter * fade(t, 0.017) * fade(d - t, 0.027)
    return y / (max(0.076, np.percentile(abs(y), 99.32)) * 2.42), pan


def ambience(d, room=False):
    t = tm(d)
    a = 0.58 * noisy(t, 85, 420) + 0.27 * noisy(t, 370, 1300) + 0.08 * noisy(t, 920, 4200)
    if room:
        return a / 5.2
    a += (0.71 + 0.34 * np.sin(t * 1.4)) * noisy(t, 110, 550) + 0.27 * noisy(t, 2850, 6530)
    return a / 6.1


def pan(x):
    return np.clip((np.array(x) - 1280) / 1950, -0.68, 0.68)


def fullscale(d):
    return 10 ** (d / 20)


def fpos(f):
    return data[str(int(min(END, max(1, round(frame_at(f))))))]["root"][0]


def record(f, y, d, x, label, after=0):
    d += -13.2 if name == "03_Motion" else (-2.8 if name == "02_Surface" and f != 2520 else 0)
    f = frame_at(f)
    u = pan(x)
    start = round(spf * (f - 1) + after * sr)
    v = np.asarray(y, dtype=np.float32) * fullscale(d)
    lo = max(start, 0)
    hi = min(N, start + len(v))
    if hi <= lo:
        return
    q = np.sqrt(1 - u) * v
    r = np.sqrt(1 + u) * v
    target[lo:hi, 0] += q[lo - start : hi - start]
    target[lo:hi, 1] += r[lo - start : hi - start]
    cue.append([name, round(f, 3), round(start / sr, 5), round(len(y) / sr, 4), label, round(d, 3)])


def echo(a, amp):
    out = a.copy()
    for tm0, m in (
        (0.0127, 0.081),
        (0.0218, 0.071),
        (0.0297, 0.044),
        (0.0458, 0.058),
        (0.0663, 0.038),
        (0.0923, 0.027),
        (0.138, 0.015),
        (0.191, 0.008),
        (0.324, 0.004),
    ):
        n = round(tm0 * sr)
        out[n:] += a[:-n, :: -1 if n % 2 else 1] * (m * amp)
    return out


def begin(n):
    global target, name
    name = n
    target = np.zeros((N, 2), np.float32)


def save(verb=1):
    global target, mix, sfx
    if verb > 0:
        target = echo(target, verb)
    target[:320] *= np.linspace(0, 1, 320)[:, None]
    target[-4800:] *= np.linspace(1, 0, 4800)[:, None]
    print(
        name,
        "Peak",
        round(20 * np.log10(max(1e-12, abs(target.max()), -target.min())), 1),
        "RMS",
        round(10 * np.log10(max(1e-24, np.mean(target**2))), 2),
        flush=True,
    )
    if name != "05_Voice":
        sfx += target
    mix += target
    output(name, target)


def output(filename, a):
    wavfile.write(path / (filename + ".wav"), sr, np.int16(np.rint(np.clip(a, -0.9999, 0.9999) * 32767)))


cue = []
mix = np.zeros((N, 2), np.float32)
sfx = np.zeros_like(mix)
begin("01_Air")
for ch in range(2):
    for i in range(0, END, 240):
        n = min(N - i * spf, 10 * sr)
        t = np.arange(n) / sr
        y = ambience(n / sr, True)
        fadein = np.ones(len(t)) if i == 0 else fade(t, 0.8)
        fadeout = np.ones(len(t)) if i + 300 >= END else fade(t[-1] - t, 2.0)
        target[i * spf : i * spf + n, ch] += y * 0.0061 * fadein * fadeout
    t = tm(13.5)
    p = np.interp(t, [0, 3.5, 5.43, 6.55, 12.7, 13.5], [0.024, 0.022, 0.021, 0.009, 0.007, 0])
    target[: len(t), ch] += ambience(13.5) * p
    for i in range(8):
        st = uniform(0, 9.6)
        start = round(st * sr)
        t = tm(uniform(0.33, 1.14))
        target[start : start + len(t), ch] += (
            0.0017
            * noisy(t, 3840, 4120)
            * np.sin(pi * t / t[-1]) ** 2
            * (0.5 + 0.4 * np.sin(2 * pi * t * uniform(11, 25)))
        )
cue.append([name, 1, 0, END / 30, "夜风渐退，室内底噪", -43])
save(0)
begin("02_Surface")
# 触窗、软件与任务栏
for f, sk, db, x, label in [
    (164, 1.24, -19.8, 2457, "玻璃 · 还原"),
    (188, 0.81, -29, 1532, "轻触边框"),
    (428, 1.27, -23, 565, "双击 · 第一下"),
    (434, 1.32, -22.5, 565, "双击 · 第二下"),
    (468, 1.14, -22, 482, "启动"),
    (501, 1.36, -22.4, 416, "新建"),
    (550, 1.22, -20.1, 1572, "确认"),
    (635, 0.74, -24.8, 809, "手掌搭住下沿"),
    (742, 1.32, -25, 32, "笔刷"),
    (784, 1.36, -22, 231, "选中"),
    (825, 1.23, -22.7, 94, "紫色"),
]:
    record(f, fingertip(sk) if sk > 1 else contact(sk, 0.083), db - 0.8, x, label)
for j, (f, db) in enumerate(
    [
        (351, -16.1),
        (1596, -16.7),
        (1633, -17.5),
        (1894, -18.7),
        (2033, -18.9),
        (2172, -17.8),
        (2490, -15.1),
    ]
):
    x = pointer_track(f)[0]
    record(f, mouse(j, uniform(0.934, 1.045)), db - 1.7, x, "鼠标按下与回弹")
record(2520, shaped(11.96, 12.47, 92, 11024), -8.22, 1333, "击掌")
record(2520, palm(), -16.8, 1333, "掌心短尾", 0.00065)
record(2520, contact(0.7, 0.425), -17.91, 1333, "手心", 0.00185)
save(0.84)
begin("03_Motion")
for f, d, g, x0, x1 in (
    (165, 0.61, -23, 2300, 1511),
    (198, 0.64, -28, 1610, 1980),
    (351, 0.47, -24, 1540, 1417),
    (437, 0.29, -31, 565, 1200),
    (475, 0.26, -32, 400, 1030),
    (600, 0.46, -30, 1400, 1040),
    (892, 1.18, -32, 774, 995),
    (1548, 0.76, -29, 940, 1710),
    (2372, 0.42, -31, 1610, 1794),
    (2460, 0.59, -24, 1117, 42),
    (2506, 0.46, -18, 340, 1333),
    (2521, 0.23, -28, 1333, 1375),
):
    y = air(d, uniform(80, 210), uniform(1240, 2860))
    record(f, y, g, np.linspace(x0, x1, len(y)), "空气位移")
for f, d, g in [
    (139, 0.47, -31),
    (206, 0.46, -26),
    (242, 0.37, -31),
    (318, 0.43, -31),
    (393, 0.58, -28),
    (523, 0.49, -30),
    (567, 0.39, -31),
    (614, 0.33, -32),
    (696, 0.47, -29),
    (805, 0.39, -30),
    (854, 0.32, -32),
    (914, 0.33, -29),
    (1569, 0.32, -30),
    (1646, 0.29, -32),
    (1870, 0.46, -30),
    (2323, 0.28, -33),
    (2398, 0.34, -31),
    (2516, 0.28, -31),
    (2556, 0.49, -28),
]:
    record(f, flick(d, uniform(300, 814), uniform(2220, 4480)), g, fpos(f), "衣料")
save_random = rd.bit_generator.state
record(494, flick(0.33, 385, 1870), -35.4, 830, "起跳时披帛擦过")
rd.bit_generator.state = save_random
save(0.39)
begin("04_Ink")
for key, (a, b) in timing.items():
    x0 = art(a)[0]
    x1 = art(b)[0]
    y, x = brush(key)
    if key[0] == "V":
        t = np.arange(len(y)) / sr
        press = fade(t, 0.027) * fade(t[-1] - t, 0.041)
        soft = signal.sosfilt(signal.butter(2, 2490, fs=sr, output="sos"), y)
        swish = noisy(t, 810, 1856) * 0.0065
        y = texture(press * (soft * 0.75 + swish * (0.81 + 0.22 * np.cos(t * 34))), swipes, t, 0.192)
        record(
            a,
            contact(uniform(1.03, 1.42), 0.074),
            (-34.4 if key != "V1" else -27.4) + uniform(-1.6, 1.1),
            x0,
            "指腹触纸 " + key,
        )
        gain = -30.25 if key != "V1" else -28.6
    else:
        record(
            a, mouse(int(key[1:]), uniform(0.81, 0.94), True), uniform(-36.2, -33.4), x0, "起笔 " + key
        )
        gain = -31.6 if key[0] != "R" else -30.8
        y = texture(
            signal.sosfilt(signal.butter(2, 3850, fs=sr, output="sos"), y),
            graphite,
            np.arange(len(y)) / sr,
            0.392,
        )
    record(a, y, gain + uniform(-1.13, 1.01), x, "指绘 " + key if key[0] == "V" else "笔触 " + key)
save(0.29)
begin("05_Voice")
for f, n, g, kind in [(2566, "05", -29.7, "短笑")]:
    if assets.parent.name != "local":
        continue
    ref = loc.parent / "Local" / "Assets" / ("Reaction" + n + ".wav")
    if not ref.is_file():
        continue
    rate, a = wavfile.read(ref)
    if a.ndim == 2:
        a = a.astype(float).mean(axis=1)
    a = unit(a.astype("float64"))
    if not np.any(abs(a) > 0.025):
        continue
    sel = np.where(abs(a) > 0.025)[0]
    a = a[max(0, sel[0] - 700) : sel[-1] + 2100]
    y = signal.resample_poly(a, sr, rate)
    y = signal.sosfilt(signal.butter(2, [186, 8980], btype="bandpass", fs=sr, output="sos"), y)
    t = np.arange(len(y)) / sr
    y *= fade(t, 0.008) * fade(t[-1] - t, 0.041)
    record(f, unit(y), g, fpos(f), kind)
save(0.64)
print("mix", float(np.max(np.abs(mix))), 20 * np.log10(np.std(mix)))
output("Mix", mix)
output("Effects", sfx)
with (path / "音效时间表.csv").open("w", encoding="utf-8-sig", newline="") as file:
    w = csv.writer(file)
    w.writerow(["轨道", "画面帧", "秒", "时长", "事件", "标称增益dB"])
    w.writerows(sorted(cue, key=lambda a: a[2]))
