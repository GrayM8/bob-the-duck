"""An answer model on this computer's graphics card: python llm.py FILE. Starts llama-server on this computer only, asks ten short questions, stops it."""
import json, subprocess, sys, time, urllib.request
import numpy as np
from common import *
import socket; k = socket.socket(); k.bind(("127.0.0.1", 0)); port = k.getsockname()[1]; k.close()
a = time.perf_counter()
p = subprocess.Popen([SERVER, "-m", ROOT + f"/llm/{sys.argv[1]}.gguf", "-ngl", "99", "-c", "8192", "-np", "1", "--host", "127.0.0.1", "--port", str(port), "--jinja", "--reasoning-budget", "0"], stdout=open(ROOT + f"/out/llm_{sys.argv[1]}.log", "w"), stderr=subprocess.STDOUT, creationflags=LOW)
try:
    while True:
        try: urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2); break
        except Exception:
            if p.poll() is not None: sys.exit("server ended")
            time.sleep(0.5)
    print("loaded in", round(time.perf_counter() - a, 1), "s")
    print("graphics memory", subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader"], capture_output=True, text=True).stdout.strip())
    about = "You are Bob, a small walking robot shaped like a duck. You answer in one or two short spoken sentences, plain words, no lists. " + "Things you can do, each a tool: walk to a room, turn, sit, stand, lie down, look at something, tell your battery, stop, wander, play a sound, set a timer, remember a fact. " * 25
    talk = [{"role": "system", "content": about}]; first = []; speed = []; sentence = []
    for q in ("What can you do?", "How is your battery?", "Why is the sky blue?", "Are you afraid of stairs?", "What is seventeen times twenty three?", "Tell me something about ducks.", "Who built you?", "Can you go to the kitchen?", "What did I ask you first?", "Good night, Bob."):
        talk.append({"role": "user", "content": q}); a = time.perf_counter(); text = ""; t0 = None; ts = None; n = 0
        r = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", json.dumps({"messages": talk, "stream": True, "max_tokens": 120, "temperature": 0.7, "chat_template_kwargs": {"enable_thinking": False}}).encode(), {"Content-Type": "application/json"})
        for line in urllib.request.urlopen(r):
            if not line.startswith(b"data: {"): continue
            d = json.loads(line[6:])["choices"][0]["delta"]; c = d.get("content")
            if d.get("reasoning_content") and n == 0: print("  thinks!")
            if c:
                n += 1; t0 = t0 or time.perf_counter() - a; text += c
                if ts is None and any(e in text for e in ".!?"): ts = time.perf_counter() - a
        total = time.perf_counter() - a
        if t0 is None: print("   ", q, "-> no answer"); talk.pop(); continue
        first.append(t0); sentence.append(ts or total); speed.append((n - 1) / max(total - t0, 1e-6)); talk.append({"role": "assistant", "content": text}); print("  ", q, "->", text[:150].replace("\n", " "))
    print(sys.argv[1], f"first word {first[0]*1000:.0f} ms the first time, then median {np.median(first[1:])*1000:.0f} ms worst {max(first[1:])*1000:.0f}; first sentence median {np.median(sentence[1:])*1000:.0f} ms; {np.median(speed):.0f} pieces a second")
finally: p.terminate(); p.wait()
