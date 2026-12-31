"""How clear is a voice? python clear.py say LANGUAGE|piper|kokoro, then python clear.py hear: Parakeet 0.6B writes down what each one said."""
import sys, glob; from common import *
T = ["The battery is at forty percent, so I can walk for about another hour.", "I am in the kitchen, next to the table.", "There is something on the floor in front of me.", "I can't reach the internet right now, but I still know how to sit and stand.", "Your timer is done.", "I heard you, let me think about that for a moment.", "The moon is about two hundred and forty thousand miles away.", "Spiders have eight legs, and I only have two.", "Please pick me up, I am stuck under the chair.", "It will rain this afternoon, so take an umbrella.", "I am too warm and need a short break.", "Good morning, did you sleep well?", "Somebody is at the front door.", "Shall I follow you to the garden?", "I bumped into the sofa, but nothing is broken.", "That is a lovely name for a cat.", "My left knee feels weak today, could you have a look?", "Ducks can sleep with one eye open.", "Okay, I will be quiet until tomorrow morning.", "Goodnight, and switch me off if you leave the house."]
os.makedirs(ROOT + "/out/say", exist_ok=True)
if sys.argv[1] == "say":
    n = sys.argv[2]; took = sec = 0
    if n in ("piper", "kokoro"):
        import sherpa_onnx as so
        if n == "piper": d = M + "lessac32/"; c = so.OfflineTtsModelConfig(vits=so.OfflineTtsVitsModelConfig(model=d + "en_US-lessac-medium.onnx", tokens=d + "tokens.txt", data_dir=d + "espeak-ng-data"), num_threads=1)
        else: d = M + "kokoro-int8-en-v0_19/"; c = so.OfflineTtsModelConfig(kokoro=so.OfflineTtsKokoroModelConfig(model=d + "model.int8.onnx", voices=d + "voices.bin", tokens=d + "tokens.txt", data_dir=d + "espeak-ng-data"), num_threads=4)
        t = so.OfflineTts(so.OfflineTtsConfig(model=c)); say = lambda s: (lambda o: (np.array(o.samples), o.sample_rate))(t.generate(s, sid=0, speed=1.0))
    else:
        import torch; torch.set_num_threads(1); from pocket_tts import TTSModel
        m = TTSModel.load_model(language=n); st = m.get_state_for_audio_prompt("marius"); say = lambda s: (m.generate_audio(st, s).numpy().reshape(-1), m.sample_rate)
    for k, s in enumerate(T):
        a = time.perf_counter(); x, r = say(s); took += time.perf_counter() - a; sec += len(x) / r; sf.write(ROOT + f"/out/say/{n}__{k:02d}.wav", x, r)
    print(n, f"RTF {took / sec:.3f}")
else:
    import sherpa_onnx as so
    d = M + "sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8/"; r = so.OfflineRecognizer.from_transducer(encoder=d + "encoder.int8.onnx", decoder=d + "decoder.int8.onnx", joiner=d + "joiner.int8.onnx", tokens=d + "tokens.txt", num_threads=3, model_type="nemo_transducer")
    for n in sorted({os.path.basename(f).split("__")[0] for f in glob.glob(ROOT + "/out/say/*.wav")}):
        e = w = 0; bad = []
        for k, s in enumerate(T):
            x, sr = sf.read(ROOT + f"/out/say/{n}__{k:02d}.wav", dtype="float32"); q = r.create_stream(); q.accept_waveform(sr, x); r.decode_stream(q); i, j = errors(s, q.result.text); e += i; w += j
            if i: bad.append(q.result.text)
        print(n, f"{e} of {w} words not understood", bad[:4])
