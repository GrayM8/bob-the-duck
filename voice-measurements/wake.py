"""Wake words on one thread: python wake.py oww|livekit|kws. How often each call is heard, false alarms in read speech, and load."""
import sys, time
from common import *
which = sys.argv[1]; LIB = [x for x, _ in libri(2000, 0, 99, 5)]; hours = sum(len(x) for x in LIB) / 16000 / 3600
def calls(key): d = np.load(ROOT + f"/calls/{key}.npz"); return [d[k] for k in d.files]
def report(label, f):  # f(audio) -> list of names heard
    for snr in (None, 10, 0):
        print(label, "noise", snr, {k: f([noisy(x, snr, i) for i, x in enumerate(calls(k))]) for k in KEYS}, flush=True)
if which in ("oww", "livekit"):
    KEYS = ["hey_jarvis"]
    if which == "oww":
        from openwakeword.model import Model
        m = Model(wakeword_models=[M + "oww/hey_jarvis_v0.1.onnx"], inference_framework="onnx", melspec_model_path=M + "oww/melspectrogram.onnx", embedding_model_path=M + "oww/embedding_model.onnx"); name = list(m.models)[0]
        def score(x): m.reset(); y = (x * 32767).clip(-32768, 32767).astype(np.int16); return [m.predict(y[i:i + 1280])[name] for i in range(0, len(y) - 1279, 1280)]
    else:
        from livekit.wakeword import WakeWordModel
        m = WakeWordModel(models=[M + "lkww/hey_jarvis.onnx"]); 
        def score(x): m._models["hey_jarvis"].reset(); return [m.predict(x[i:i + 1280])["hey_jarvis"] for i in range(0, len(x) - 1279, 1280)]
    for snr in (None, 10, 0):
        s = [max(score(noisy(x, snr, i))) for i, x in enumerate(calls("hey_jarvis"))]; print(which, "noise", snr, {t: sum(v >= t for v in s) for t in (0.3, 0.5, 0.7, 0.9)}, flush=True)
    a = time.process_time(); b = time.perf_counter(); s = [score(x) for x in LIB]; cpu = time.process_time() - a; wall = time.perf_counter() - b
    for t in (0.3, 0.5, 0.7, 0.9): print(which, "false alarms", t, sum(max(v, default=0) >= t for v in s), f"in {hours:.2f} h")
    print(which, f"{1000 * wall / hours / 3600:.1f} ms per second of sound, memory {memory():.0f} MB")
else:
    import sherpa_onnx as so
    d = M + "sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01/"; e = "-epoch-12-avg-2-chunk-16-left-64.int8.onnx"
    KEYS = ["hey_jarvis", "hey_bob", "hey_bobby", "okay_bob", "hello_bob", "stop", "bob_stop", "stop_bob"]
    for words_, boost, limit in ((["HEY BOB", "BOB STOP", "STOP BOB"], 1.5, 0.25), (["HEY BOB", "BOB STOP", "STOP BOB"], 2.0, 0.1), (["HEY JARVIS", "HEY BOBBY", "OKAY BOB", "HELLO BOB"], 1.5, 0.25), (["HEY JARVIS", "HEY BOBBY", "OKAY BOB", "HELLO BOB"], 2.0, 0.1), (["STOP"], 1.0, 0.35), (["STOP"], 1.5, 0.25)):
        tok = so.text2token(words_, tokens=d + "tokens.txt", tokens_type="bpe", bpe_model=d + "bpe.model")
        open(ROOT + "/out/kw.txt", "w", encoding="utf-8").write("\n".join(" ".join(t) + f" :{boost} #{limit} @{w.replace(' ', '_')}" for t, w in zip(tok, words_)) + "\n")
        k = so.KeywordSpotter(tokens=d + "tokens.txt", encoder=d + "encoder" + e, decoder=d + "decoder-epoch-12-avg-2-chunk-16-left-64.onnx", joiner=d + "joiner" + e, num_threads=1, keywords_file=ROOT + "/out/kw.txt", max_active_paths=4)
        def hear(x):
            s = k.create_stream(); out = []
            for i in range(0, len(x), 1600):
                s.accept_waveform(16000, x[i:i + 1600])
                while k.is_ready(s):
                    k.decode_stream(s); r = k.get_result(s)
                    if r: out.append(r); k.reset_stream(s)
            return out
        print("==", words_, "boost", boost, "limit", limit)
        for snr in (None, 10, 0):
            got = {}
            for key in KEYS:
                want = key.upper()
                if want.replace("_", " ") not in words_ and not (words_ == ["STOP"] and "stop" in key): continue
                h = [hear(noisy(x, snr, i)) for i, x in enumerate(calls(key))]; got[key] = sum(bool(v) if words_ == ["STOP"] else want in v for v in h)
            print("  noise", snr, got, flush=True)
        b = time.perf_counter(); h = [hear(x) for x in LIB]; wall = time.perf_counter() - b; import collections
        print("  false alarms", dict(collections.Counter(w for v in h for w in v)), f"in {hours:.2f} h, {1000 * wall / hours / 3600:.1f} ms per second of sound, memory {memory():.0f} MB", flush=True)
