"""Memory of one model alone, and what the two wake words need for each second of quiet: python mem.py oww|lk|vad|kws"""
import sys; from common import *
b = memory()
if sys.argv[1] == "oww":
    from openwakeword.model import Model
    m = Model(wakeword_models=[M + "oww/hey_jarvis_v0.1.onnx"], inference_framework="onnx", melspec_model_path=M + "oww/melspectrogram.onnx", embedding_model_path=M + "oww/embedding_model.onnx")
    t = time.perf_counter(); [m.predict(np.zeros(1280, np.int16)) for _ in range(250)]; print("oww ms per s", (time.perf_counter() - t) / 20 * 1000)
elif sys.argv[1] == "lk":
    from livekit.wakeword import WakeWordModel
    m = WakeWordModel(models=[M + "lkww/hey_jarvis.onnx"]); t = time.perf_counter(); [m.predict(np.zeros(1280, np.float32)) for _ in range(250)]; print("lk ms per s", (time.perf_counter() - t) / 20 * 1000)
elif sys.argv[1] == "vad":
    import sherpa_onnx as so; c = so.VadModelConfig(); c.silero_vad.model = M + "vad/silero_vad_v5.onnx"; c.sample_rate = 16000; v = so.VoiceActivityDetector(c, buffer_size_in_seconds=10); v.accept_waveform(np.zeros(16000, np.float32))
elif sys.argv[1] == "kws":
    import sherpa_onnx as so
    d = M + "sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01/"; e = "-epoch-12-avg-2-chunk-16-left-64.int8.onnx"; open(ROOT + "/out/kw2.txt", "w").write(" ".join(so.text2token(["HEY BOB"], tokens=d + "tokens.txt", tokens_type="bpe", bpe_model=d + "bpe.model")[0]) + "\n")
    k = so.KeywordSpotter(tokens=d + "tokens.txt", encoder=d + "encoder" + e, decoder=d + "decoder-epoch-12-avg-2-chunk-16-left-64.onnx", joiner=d + "joiner" + e, num_threads=1, keywords_file=ROOT + "/out/kw2.txt"); s = k.create_stream(); s.accept_waveform(16000, np.zeros(32000, np.float32)); 
    while k.is_ready(s): k.decode_stream(s)
print(sys.argv[1], f"{memory():.0f} MB, {b:.0f} before")
