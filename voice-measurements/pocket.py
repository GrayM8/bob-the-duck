"""Pocket TTS on one thread, sound as it is made: python pocket.py LANGUAGE"""
import sys, time; from common import *
import torch; torch.set_num_threads(int(sys.argv[2]) if len(sys.argv) > 2 else 1); b = memory()
from pocket_tts import TTSModel
a = time.perf_counter(); m = TTSModel.load_model(language=sys.argv[1]); state = m.get_state_for_audio_prompt("marius"); load = time.perf_counter() - a
os.makedirs(ROOT + "/out/say", exist_ok=True)
for label, text in (("short", "Sure, I am on my way."), ("long", "The battery is at forty percent, so I can walk around for about another hour before I need to charge.")):
    first, all = [], []
    for k in range(6):
        a = time.perf_counter(); f = None; out = []
        for c in m.generate_audio_stream(state, text):
            if f is None: f = time.perf_counter() - a
            out.append(c)
        all.append(time.perf_counter() - a); first.append(f)
    x = torch.cat(out, -1).numpy().reshape(-1); sec = len(x) / m.sample_rate; sf.write(ROOT + f"/out/{sys.argv[1]}_{label}.wav", x, m.sample_rate)
    print(f"{sys.argv[1]} {label}: {sec:.1f} s of sound, first sound after {np.median(first[1:])*1000:.0f} ms, all after {np.median(all[1:])*1000:.0f} ms, RTF {np.median(all[1:])/sec:.3f}, memory {memory():.0f} MB (before {b:.0f}), load {load:.1f} s", flush=True)
