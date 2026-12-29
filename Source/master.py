# SPDX-License-Identifier: GPL-3.0-or-later
# -*- coding: utf-8 -*-
from director import *
from scipy.io import wavfile
import scipy.ndimage as ndi
import scipy.signal as sig

p = Path(sys.argv[1]) if len(sys.argv) > 1 else assets.parent / "Render" / "Audio"
sr, a = wavfile.read(p / "Mix.wav")
_, b = wavfile.read(p / "Effects.wav")
gain = 10 ** (22.9 / 20)
power = (
    np.maximum(np.max(np.abs(a.astype("float32")), axis=1), np.max(np.abs(b.astype("float32")), axis=1))
    / 32768
    * gain
)
x = ndi.maximum_filter1d(power, size=1930)
# 前瞻约20毫秒，短暂让出击掌音的余量
db = 20 * np.log10(np.maximum(0.001, x))
level = np.maximum(0, db + 7.1)
attn = np.where(level < 9, level**2 / 18, level - 4.5)
target = ndi.maximum_filter1d(attn, size=1249, origin=609)
env = sig.fftconvolve(target, np.hanning(1609) / 804, "same")
envelope = (gain * np.power(10.0, -0.05 * env)).astype("float32")
print("max", np.max(power), np.max(power * envelope / gain), np.mean(env > 0.5))

# 分轨和成片共用量化后的样本，静音语气轨即得纯音效版。
bus = np.zeros_like(a, dtype=np.int32)
effects = np.zeros_like(bus)
for src in sorted(p.glob("0?_*.wav")):
    _, x0 = wavfile.read(src)
    y0 = x0.astype("float32") / 32768 * envelope[:, None]
    x = np.int16(np.rint(np.clip(y0, -0.999, 0.999) * 32767))
    wavfile.write(p / ("Bus_" + src.name), sr, x)
    bus += x
    if "Voice" not in src.name:
        effects += x
for key, y in [("PreviewMix", bus), ("PreviewSFX", effects)]:
    assert np.max(np.abs(y)) < 32767
    print(key, np.max(np.abs(y)), np.std(y))
    wavfile.write(p / (key + ".wav"), sr, y.astype("int16"))
assert not (effects[: (frame_at(2566) - 1) * 1600] - bus[: (frame_at(2566) - 1) * 1600]).any()
