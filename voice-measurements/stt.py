"""Speech to text on one thread: python stt.py NAME [threads]. Prints speed, delay after the last word, memory and wrong words."""
import sys, time
import numpy as np, sherpa_onnx as so
from common import *
name, threads = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 1
n = int(sys.argv[3]) if len(sys.argv) > 3 else 60
before = memory(); t = time.perf_counter(); stream = False
if name.startswith("moonshine"):
    d = M + f"sherpa-onnx-moonshine-{name.split('-')[1]}-en-quantized-2026-02-27/"
    r = so.OfflineRecognizer.from_moonshine_v2(encoder=d + "encoder_model.ort", decoder=d + "decoder_model_merged.ort", tokens=d + "tokens.txt", num_threads=threads)
elif name == "parakeet-110m":
    d = M + "sherpa-onnx-nemo-parakeet_tdt_ctc_110m-en-36000-int8/sherpa-onnx-nemo-parakeet_tdt_ctc_110m-en-36000-int8/"
    r = so.OfflineRecognizer.from_nemo_ctc(model=d + "model.int8.onnx", tokens=d + "tokens.txt", num_threads=threads)
elif name == "parakeet-600m":
    d = M + "sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8/"
    r = so.OfflineRecognizer.from_transducer(encoder=d + "encoder.int8.onnx", decoder=d + "decoder.int8.onnx", joiner=d + "joiner.int8.onnx", tokens=d + "tokens.txt", num_threads=threads, model_type="nemo_transducer")
elif name == "kroko":
    d = M + "sherpa-onnx-streaming-zipformer-en-kroko-2025-08-06/"; stream = True
    r = so.OnlineRecognizer.from_transducer(tokens=d + "tokens.txt", encoder=d + "encoder.onnx", decoder=d + "decoder.onnx", joiner=d + "joiner.onnx", num_threads=threads)
elif name == "nemotron":
    d = M + "sherpa-onnx-nemotron-speech-streaming-en-0.6b-560ms-int8-2026-04-25/"; stream = True
    r = so.OnlineRecognizer.from_transducer(tokens=d + "tokens.txt", encoder=d + "encoder.int8.onnx", decoder=d + "decoder.int8.onnx", joiner=d + "joiner.int8.onnx", num_threads=threads)
load = time.perf_counter() - t
for snr in (None, 10):
    wrong = total = 0; took = []; tail = []; length = 0
    for k, (x, text) in enumerate(libri(n)):
        x = noisy(x, snr, k); s = r.create_stream(); length += len(x) / 16000; busy = 0
        if stream:
            for i in range(0, len(x), 1600):
                a = time.perf_counter(); s.accept_waveform(16000, x[i:i + 1600])
                while r.is_ready(s): r.decode_stream(s)
                busy += time.perf_counter() - a
            a = time.perf_counter(); s.accept_waveform(16000, np.zeros(int(16000 * 0.66), np.float32)); s.input_finished()
            while r.is_ready(s): r.decode_stream(s)
            b = time.perf_counter() - a; busy += b; tail.append(b); got = r.get_result(s); got = got if isinstance(got, str) else got.text
        else:
            a = time.perf_counter(); s.accept_waveform(16000, x); r.decode_stream(s); busy = time.perf_counter() - a; tail.append(busy); got = s.result.text
        took.append(busy); e, w = errors(text, got); wrong += e; total += w
        if k == 0: print("   want", text, "\n   got ", got)
    print(f"{name} threads {threads} noise {snr}: {length:.0f} s of speech, RTF {sum(took)/length:.3f}, after the last word median {np.median(tail)*1000:.0f} ms worst {max(tail)*1000:.0f} ms, wrong words {100*wrong/total:.1f} %, memory {memory():.0f} MB (before {before:.0f}), load {load:.1f} s", flush=True)
