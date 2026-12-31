"""Voices on one thread: python tts.py NAME [threads]. A short first sentence and a longer one, each three times."""
import sys, time
import numpy as np, sherpa_onnx as so, soundfile as sf, os
from common import *
name, threads = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 1
T = so.OfflineTtsModelConfig; kw = {}
before = memory(); t = time.perf_counter(); speed = 1.0
if name in ("lessac", "libritts", "lessac32"):
    d = M + {"lessac": "lessac8/"}.get(name, name + "/"); f = "en_US-libritts_r-medium.onnx" if name == "libritts" else "en_US-lessac-medium.onnx"
    c = T(vits=so.OfflineTtsVitsModelConfig(model=d + f, tokens=d + "tokens.txt", data_dir=d + "espeak-ng-data"), num_threads=threads)
elif name == "kokoro":
    d = M + "kokoro-int8-en-v0_19/"; c = T(kokoro=so.OfflineTtsKokoroModelConfig(model=d + "model.int8.onnx", voices=d + "voices.bin", tokens=d + "tokens.txt", data_dir=d + "espeak-ng-data"), num_threads=threads)
elif name == "kitten":
    d = M + "kitten-nano-en-v0_8-int8/"; c = T(kitten=so.OfflineTtsKittenModelConfig(model=d + "model.int8.onnx", voices=d + "voices.bin", tokens=d + "tokens.txt", data_dir=d + "espeak-ng-data"), num_threads=threads)
elif name == "supertonic":
    d = M + "sherpa-onnx-supertonic-3-tts-int8-2026-05-11/"; c = T(supertonic=so.OfflineTtsSupertonicModelConfig(duration_predictor=d + "duration_predictor.int8.onnx", text_encoder=d + "text_encoder.int8.onnx", vector_estimator=d + "vector_estimator.int8.onnx", vocoder=d + "vocoder.int8.onnx", tts_json=d + "tts.json", unicode_indexer=d + "unicode_indexer.bin", voice_style=d + "voice.bin"), num_threads=threads)
elif name == "pocket":
    d = M + "sherpa-onnx-pocket-tts-int8-2026-01-26/"; c = T(pocket=so.OfflineTtsPocketModelConfig(lm_flow=d + "lm_flow.int8.onnx", lm_main=d + "lm_main.int8.onnx", encoder=d + "encoder.onnx", decoder=d + "decoder.int8.onnx", text_conditioner=d + "text_conditioner.onnx", vocab_json=d + "vocab.json", token_scores_json=d + "token_scores.json"), num_threads=threads)
tts = so.OfflineTts(so.OfflineTtsConfig(model=c, max_num_sentences=1)); load = time.perf_counter() - t
os.makedirs(ROOT + "/out", exist_ok=True)
for label, text in (("short", "Sure, I am on my way."), ("long", "The battery is at forty percent, so I can walk around for about another hour before I need to charge.")):
    took = []; first = []
    for k in range(4):
        got = []
        a = time.perf_counter()
        def heard(samples, progress):
            if not got: got.append(time.perf_counter() - a)
            return 1
        if name == "pocket":
            ref, rate = sf.read(M + "sherpa-onnx-pocket-tts-int8-2026-01-26/test_wavs/bria.wav", dtype="float32")
            g = so.GenerationConfig(); g.reference_audio = ref; g.reference_sample_rate = rate; g.num_steps = 5
            out = tts.generate(text, g, callback=heard)
        elif name == "supertonic":
            g = so.GenerationConfig(); g.num_steps = 5; g.speed = 1.0; g.extra["lang"] = "en"; out = tts.generate(text, g, callback=heard)
        else: out = tts.generate(text, sid=0, speed=1.0, callback=heard)
        took.append(time.perf_counter() - a); first.append(got[0] if got else took[-1])
    sec = len(out.samples) / out.sample_rate; sf.write(ROOT + f"/out/{name}_{label}.wav", np.array(out.samples), out.sample_rate)
    print(f"{name} threads {threads} {label}: {sec:.1f} s of sound, first sound after {np.median(first[1:])*1000:.0f} ms, all after {np.median(took[1:])*1000:.0f} ms, RTF {np.median(took[1:])/sec:.3f}, memory {memory():.0f} MB (before {before:.0f}), load {load:.1f} s", flush=True)
