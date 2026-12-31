"""What Opus needs for two-way sound: python opus.py"""
import time, numpy as np, av
from common import *
x = np.concatenate([a for a, _ in libri(8)])[:16000 * 30]; y = np.repeat(x, 3); y = (y * 32767).astype(np.int16)
for br in (32000,):
    c = av.CodecContext.create("libopus", "w"); c.sample_rate = 48000; c.layout = "mono"; c.format = "s16"; c.bit_rate = br; d = av.CodecContext.create("libopus", "r"); d.sample_rate = 48000; d.layout = "mono"
    e = f = size = 0
    for i in range(0, len(y) - 959, 960):
        fr = av.AudioFrame.from_ndarray(y[None, i:i + 960], format="s16", layout="mono"); fr.sample_rate = 48000; fr.pts = i
        a = time.perf_counter(); ps = c.encode(fr); b = time.perf_counter(); e += b - a
        for p in ps: size += p.size; a = time.perf_counter(); d.decode(p); f += time.perf_counter() - a
    print(f"opus {br}: encode {e/30*1000:.1f} ms, decode {f/30*1000:.1f} ms per second of sound, {size*8/30/1000:.0f} kbit/s")
