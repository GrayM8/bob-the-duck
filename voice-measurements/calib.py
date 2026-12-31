"""The same file the sherpa-onnx documentation timed on a Cortex-A76 (0.220 on one core), here: fastest of five."""
import time, sherpa_onnx as so
from common import *
d = M + "sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8/"
r = so.OfflineRecognizer.from_transducer(encoder=d + "encoder.int8.onnx", decoder=d + "decoder.int8.onnx", joiner=d + "joiner.int8.onnx", tokens=d + "tokens.txt", num_threads=1, model_type="nemo_transducer")
import glob
for f in sorted(glob.glob(d + "test_wavs/*.wav"))[:3]:
    x, sr = sf.read(f, dtype="float32"); t = []
    for k in range(5):
        a = time.perf_counter(); s = r.create_stream(); s.accept_waveform(sr, x); r.decode_stream(s); t.append(time.perf_counter() - a)
    print(os.path.basename(f), len(x) / sr, "s RTF", [round(v / (len(x) / sr), 3) for v in sorted(t)], s.result.text[:60])
