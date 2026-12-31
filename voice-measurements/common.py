"""What all the measurements share: where the models are, noise, wrong words, read speech."""
import glob, os, re, subprocess, sys, time
import numpy as np, psutil, soundfile as sf
ROOT = os.path.abspath(os.environ.get("VOICE_DATA", "data")).replace("\\", "/")  # get.sh fills it
LOW = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)  # on Linux start these with nice instead
SERVER = ROOT + "/llm/bin/llama-server" + (".exe" if os.name == "nt" else "")
os.makedirs(ROOT + "/out", exist_ok=True); os.makedirs(ROOT + "/calls", exist_ok=True)
M = ROOT + "/models/"
def memory():
    """The most this program has had so far, in MB."""
    if os.name == "nt": return psutil.Process().memory_info().peak_wset / 2**20
    import resource
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
def pink(n, seed):
    x = np.fft.rfft(np.random.default_rng(seed).standard_normal(n))
    x[1:] /= np.sqrt(np.arange(1, len(x))); x[0] = 0
    y = np.fft.irfft(x, n); return (y / y.std()).astype(np.float32)
def noisy(x, snr, seed=0):
    if snr is None: return x
    loud = np.sqrt(np.mean(x[np.abs(x) > 0.02 * np.abs(x).max()] ** 2))
    return (x + pink(len(x), seed) * loud / 10 ** (snr / 20)).astype(np.float32)
def words(t):
    t = t.lower().replace("’", "'"); t = re.sub(r"[^a-z0-9' ]", " ", t)
    for a, b in (("mr", "mister"), ("mrs", "missus"), ("dr", "doctor"), ("okay", "ok")): t = re.sub(rf"\b{a}\b", b, t)
    return t.split()
def errors(want, got):
    a, b = words(want), words(got); d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        last, d[0] = d[0], i
        for j, y in enumerate(b, 1): last, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, last + (x != y))
    return d[-1], len(a)
def libri(n, low=3, high=10, seed=1):
    text = {}
    for f in glob.glob(ROOT + "/audio/LibriSpeech/dev-clean-2/*/*/*.trans.txt"):
        for line in open(f): k, t = line.split(" ", 1); text[os.path.join(os.path.dirname(f), k + ".flac")] = t.strip()
    files = sorted(text); np.random.default_rng(seed).shuffle(files); out = []
    for f in files:
        x, r = sf.read(f, dtype="float32")
        if low <= len(x) / r <= high: out.append((x, text[f]))
        if len(out) == n: break
    return out
