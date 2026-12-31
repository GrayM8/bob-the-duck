"""The whole way on this computer, without microphone and speaker: a made-up voice asks, Parakeet 110M writes it down, Qwen3.5 9B on the graphics card answers, Pocket TTS starts to speak. One thread for hearing and one for the voice."""
import json, socket, subprocess, time, urllib.request
from common import *
import sherpa_onnx as so
b0 = memory()
d = M + "sherpa-onnx-nemo-parakeet_tdt_ctc_110m-en-36000-int8/sherpa-onnx-nemo-parakeet_tdt_ctc_110m-en-36000-int8/"
ears = so.OfflineRecognizer.from_nemo_ctc(model=d + "model.int8.onnx", tokens=d + "tokens.txt", num_threads=1)
def voice(n):
    d = M + n + "/"; f = "en_US-libritts_r-medium.onnx" if n == "libritts" else "en_US-lessac-medium.onnx"
    return so.OfflineTts(so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(vits=so.OfflineTtsVitsModelConfig(model=d + f, tokens=d + "tokens.txt", data_dir=d + "espeak-ng-data"), num_threads=1)))
import torch; torch.set_num_threads(1); from pocket_tts import TTSModel
pocket = TTSModel.load_model(language="english_7m_refl_2026-10"); who = pocket.get_state_for_audio_prompt("marius")
def speak(text):  # until the first piece of sound
    for _ in pocket.generate_audio_stream(who, text): break
from openwakeword.model import Model
m = Model(wakeword_models=[M + "oww/hey_jarvis_v0.1.onnx"], inference_framework="onnx", melspec_model_path=M + "oww/melspectrogram.onnx", embedding_model_path=M + "oww/embedding_model.onnx")
for k in range(30): m.predict(np.zeros(1280, np.int16))
c = so.VadModelConfig(); c.silero_vad.model = M + "vad/silero_vad_v5.onnx"; c.sample_rate = 16000; vad = so.VoiceActivityDetector(c, buffer_size_in_seconds=10); vad.accept_waveform(np.zeros(16000, np.float32))
s = ears.create_stream(); s.accept_waveform(16000, np.zeros(96000, np.float32)); ears.decode_stream(s); speak("Hello, I am here.")
print(f"wake word, voice detector, hearing and voice together: {memory() - b0:.0f} MB more than Python's {b0:.0f}")
owner = voice("libritts")
k = socket.socket(); k.bind(("127.0.0.1", 0)); port = k.getsockname()[1]; k.close()
p = subprocess.Popen([SERVER, "-m", ROOT + "/llm/qwen9.gguf", "-ngl", "99", "-c", "8192", "-np", "1", "--host", "127.0.0.1", "--port", str(port), "--jinja", "--reasoning-budget", "0"], stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT, creationflags=LOW)
try:
    while True:
        try: urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2); break
        except Exception: time.sleep(0.5)
    talk = [{"role": "system", "content": "You are Bob, a small walking robot shaped like a duck. Answer in one or two short spoken sentences, plain words. Never make up facts about yourself: say you will check. " * 12}]; rows = []
    for n, q in enumerate(("Hello Bob, how are you?", "What can you see right now?", "Why is the sky blue?", "How many legs does a spider have?", "Can you come to the kitchen, please?", "What should I cook tonight?", "How far away is the moon?", "Do you like music?", "Turn around and look at me.", "What is a good name for a cat?", "Thank you, good night.")):
        o = owner.generate(q, sid=100 + 37 * n, speed=1.0); x = np.array(o.samples, np.float32); w = int(len(x) * 16000 / o.sample_rate); X = np.fft.rfft(x)[: w // 2 + 1]; x = (np.fft.irfft(X, w) * w / len(x)).astype(np.float32); x = x / np.abs(x).max() * 0.3
        a = time.perf_counter(); s = ears.create_stream(); s.accept_waveform(16000, np.concatenate([np.zeros(3200, np.float32), x, np.zeros(4800, np.float32)])); ears.decode_stream(s); got = s.result.text; h = time.perf_counter() - a
        talk.append({"role": "user", "content": got}); a = time.perf_counter(); text = ""; first = None
        r = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", json.dumps({"messages": talk, "stream": True, "max_tokens": 100, "temperature": 0.7, "chat_template_kwargs": {"enable_thinking": False}}).encode(), {"Content-Type": "application/json"}); sent = None
        for line in urllib.request.urlopen(r):
            if line.startswith(b"data: {"):
                t = json.loads(line[6:])["choices"][0]["delta"].get("content")
                if t:
                    text += t
                    if sent is None and any(e in text for e in ".!?"): sent = text; g = time.perf_counter() - a
        if sent is None: sent = text; g = time.perf_counter() - a
        talk.append({"role": "assistant", "content": text}); a = time.perf_counter(); speak(sent); v = time.perf_counter() - a; rows.append((h, g, v))
        print(f"  {q} | heard: {got} | {sent.strip()} | {h*1000:.0f} + {g*1000:.0f} + {v*1000:.0f} ms", flush=True)
    r = np.array(rows[1:]) * 1000; print("median hearing, answer, voice", np.median(r, 0).round(), "sum median", np.median(r.sum(1)).round(), "worst", r.sum(1).max().round())
finally: p.terminate(); p.wait()
