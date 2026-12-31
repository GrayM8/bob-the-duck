"""How much quiet a streaming model needs after the last word before it writes it down (the quiet may be made up and fed at once)."""
import sys, time
from common import *
import sherpa_onnx as so
owner_file = ROOT + "/calls/questions.npz"
Q = ["Hello Bob, how are you?", "What can you see right now?", "Why is the sky blue?", "How many legs does a spider have?", "Can you come to the kitchen, please?", "What should I cook tonight?", "How far away is the moon?", "Do you like music?", "Turn around and look at me.", "What is a good name for a cat?", "Thank you, good night.", "Set a timer for ten minutes.", "Sit down, please.", "What time is it?", "Follow me to the door.", "Tell me a joke.", "Go back to where you were.", "Is somebody at the door?", "Remind me to call my mother.", "Turn the light on."]
if sys.argv[1] == "make":
    d = M + "libritts/"; o = so.OfflineTts(so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(vits=so.OfflineTtsVitsModelConfig(model=d + "en_US-libritts_r-medium.onnx", tokens=d + "tokens.txt", data_dir=d + "espeak-ng-data"), num_threads=2))); out = []
    for n, q in enumerate(Q):
        for v in (100, 300, 500):
            g = o.generate(q, sid=v + 17 * n, speed=1.0); x = np.array(g.samples, np.float32); w = int(len(x) * 16000 / g.sample_rate); y = np.fft.irfft(np.fft.rfft(x)[: w // 2 + 1], w); y = (y / np.abs(y).max() * 0.3).astype(np.float32)
            loud = np.where(np.abs(y) > 0.01)[0]; out.append(y[: loud[-1] + 1])
    np.savez(owner_file, *out); sys.exit()
name = sys.argv[1]; f = np.load(owner_file); X = [f[k] for k in f.files]; W = [q for q in Q for _ in range(3)]
off = None
if name == "kroko": d = M + "sherpa-onnx-streaming-zipformer-en-kroko-2025-08-06/"; r = so.OnlineRecognizer.from_transducer(tokens=d + "tokens.txt", encoder=d + "encoder.onnx", decoder=d + "decoder.onnx", joiner=d + "joiner.onnx", num_threads=1)
elif name == "nemotron": d = M + "sherpa-onnx-nemotron-speech-streaming-en-0.6b-560ms-int8-2026-04-25/"; r = so.OnlineRecognizer.from_transducer(tokens=d + "tokens.txt", encoder=d + "encoder.int8.onnx", decoder=d + "decoder.int8.onnx", joiner=d + "joiner.int8.onnx", num_threads=1)
elif name.startswith("moonshine"): d = M + f"sherpa-onnx-moonshine-{name.split('-')[1]}-en-quantized-2026-02-27/"; off = so.OfflineRecognizer.from_moonshine_v2(encoder=d + "encoder_model.ort", decoder=d + "decoder_model_merged.ort", tokens=d + "tokens.txt", num_threads=1)
elif name == "parakeet-110m": d = M + "sherpa-onnx-nemo-parakeet_tdt_ctc_110m-en-36000-int8/sherpa-onnx-nemo-parakeet_tdt_ctc_110m-en-36000-int8/"; off = so.OfflineRecognizer.from_nemo_ctc(model=d + "model.int8.onnx", tokens=d + "tokens.txt", num_threads=1)
elif name == "parakeet-600m": d = M + "sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8/"; off = so.OfflineRecognizer.from_transducer(encoder=d + "encoder.int8.onnx", decoder=d + "decoder.int8.onnx", joiner=d + "joiner.int8.onnx", tokens=d + "tokens.txt", num_threads=1, model_type="nemo_transducer")
for quiet in ((0.3, 0.66, 1.0, 1.5, 2.0) if off is None else (0.3,)):
    e = n = 0; t = []; bad = []
    for k, (x, w) in enumerate(zip(X, W)):
        x = noisy(np.concatenate([np.zeros(3200, np.float32), x]), 20, k); z = np.zeros(int(16000 * quiet), np.float32)
        if off is None:
            s = r.create_stream()
            for i in range(0, len(x), 1600):
                s.accept_waveform(16000, x[i:i + 1600])
                while r.is_ready(s): r.decode_stream(s)
            a = time.perf_counter(); s.accept_waveform(16000, z); s.input_finished()
            while r.is_ready(s): r.decode_stream(s)
            got = r.get_result(s); got = got if isinstance(got, str) else got.text
        else: a = time.perf_counter(); s = off.create_stream(); s.accept_waveform(16000, np.concatenate([x, z])); off.decode_stream(s); got = s.result.text
        t.append(time.perf_counter() - a); i, j = errors(w, got); e += i; n += j
        if i: bad.append((w, got))
    print(f"{name}: {quiet} s of quiet fed after the last word: wrong words {100*e/n:.0f} %, {np.median(t)*1000:.0f} ms, worst {max(t)*1000:.0f} ms", bad[:3] if quiet == 2.0 or off else "", flush=True)
