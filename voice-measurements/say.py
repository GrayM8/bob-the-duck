"""Short calls by 100 made-up voices, one second of quiet before and after: python say.py"""
import os, numpy as np, sherpa_onnx as so, soundfile as sf
from common import *
d = M + "libritts/"
tts = so.OfflineTts(so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(vits=so.OfflineTtsVitsModelConfig(model=d + "en_US-libritts_r-medium.onnx", tokens=d + "tokens.txt", data_dir=d + "espeak-ng-data"), num_threads=1)))
os.makedirs(ROOT + "/calls", exist_ok=True)
rng = np.random.default_rng(3); voices = rng.choice(904, 100, replace=False)
for key, text in {"hey_jarvis": "Hey Jarvis!", "hey_bob": "Hey Bob!", "hey_bobby": "Hey Bobby!", "okay_bob": "Okay Bob!", "hello_bob": "Hello Bob!", "stop": "Stop!", "bob_stop": "Bob, stop!", "stop_bob": "Stop, Bob!"}.items():
    all = []
    for v in voices:
        o = tts.generate(text, sid=int(v), speed=float(rng.uniform(0.85, 1.2))); x = np.array(o.samples, np.float32); n = int(len(x) * 16000 / o.sample_rate)
        # simple, clean resampling by Fourier
        X = np.fft.rfft(x); X = X[: n // 2 + 1]; y = np.fft.irfft(X, n) * n / len(x); y = y / np.abs(y).max() * 0.3
        all.append(np.concatenate([np.zeros(16000), y, np.zeros(16000)]).astype(np.float32))
    np.savez_compressed(ROOT + f"/calls/{key}.npz", *all); print(key, np.mean([len(a) for a in all]) / 16000 - 2, flush=True)
