"""Is the sentence over? Smart Turn v3.2 and Silero's voice detector on one thread."""
import time
from common import *
import onnxruntime as ort, sherpa_onnx as so
from transformers import WhisperFeatureExtractor
f = WhisperFeatureExtractor(chunk_length=8); o = ort.SessionOptions(); o.intra_op_num_threads = 1; o.inter_op_num_threads = 1
b0 = memory(); s = ort.InferenceSession(M + "turn/smart-turn-v3.2-cpu.onnx", sess_options=o)
def over(x):
    x = x[-128000:]; x = np.pad(x, (128000 - len(x), 0)); a = time.perf_counter()
    i = f(x, sampling_rate=16000, return_tensors="np", padding="max_length", max_length=128000, truncation=True, do_normalize=True).input_features.astype(np.float32)
    b = time.perf_counter(); p = s.run(None, {"input_features": i})[0][0].item(); return p, b - a, time.perf_counter() - b
clips = [x for x, _ in libri(60, 4, 8)]; r = [over(np.concatenate([x, np.zeros(3200, np.float32)])) for x in clips]; cut = [over(np.concatenate([x[: int(len(x) * 0.55)], np.zeros(3200, np.float32)])) for x in clips]
print(f"smart turn: sound to picture {np.median([v[1] for v in r])*1000:.0f} ms, model {np.median([v[2] for v in r])*1000:.0f} ms (fastest {min(v[2] for v in r)*1000:.0f}), memory +{memory()-b0:.0f} MB; called over: whole {np.mean([v[0]>.5 for v in r])*100:.0f} %, cut off in the middle {np.mean([v[0]>.5 for v in cut])*100:.0f} %")
c = so.VadModelConfig(); c.silero_vad.model = M + "vad/silero_vad_v5.onnx"; c.sample_rate = 16000; c.num_threads = 1; v = so.VoiceActivityDetector(c, buffer_size_in_seconds=60)
x = np.concatenate(clips); a = time.perf_counter()
for i in range(0, len(x), 512): v.accept_waveform(x[i:i + 512]); v.is_speech_detected()
print(f"silero v5: {(time.perf_counter()-a)/(len(x)/16000)*1000:.1f} ms per second of sound")
