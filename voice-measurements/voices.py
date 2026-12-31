"""Three voices for Bob to choose from, as in the plan: Pocket TTS and simple effects that his computer can do while he speaks.

    uv run voices.py FOLDER          # makes pip.mp3, hum.mp3 and dot.mp3
    uv run voices.py FOLDER --check  # and lets two speech-to-text models write down what they say

Every voice of Pocket TTS began as a recording of somebody. These three are speakers p303, p262 and p339 of VCTK, a collection
made for this, without names, under CC BY 4.0. The effects change pitch, size and tone, so none of them sounds like that person.

The effects work on pieces of at most 40 ms, one after the other, so he can use them while the voice is still being made.
Where this takes the average of a whole sentence, he would take a fixed number for each voice.
"""

import subprocess
import sys
import time

import numpy as np
from scipy.signal import butter, resample_poly, sosfilt, sosfiltfilt

from common import *

SAYS = ["Hey! I'm Bob.", "My battery is low, I'm going to sit down.", "I don't know, but I can find out."]
RATE = 24000
LOUD = -16.0  # LUFS, for all of them


def faster_and_higher(x: np.ndarray, by: float) -> np.ndarray:
    """As a tape played faster: a smaller body with a higher voice."""
    return resample_poly(x, 100, round(100 * by)).astype(np.float32)


def slower(x: np.ndarray, by: float) -> np.ndarray:
    """Takes longer and keeps its pitch: overlapping pieces of 40 ms, each put where it fits best to the one before (WSOLA)."""
    size, step, reach = round(0.04 * RATE), round(0.02 * RATE), round(0.008 * RATE)
    window = np.hanning(size + 1)[:-1]
    out = np.zeros(int(len(x) * by) + 2 * size)
    x = np.concatenate([np.zeros(reach), x, np.zeros(2 * size + reach)])
    at, last = 0, None
    while True:
        want = reach + int(at / by)
        if want + size + reach >= len(x) or at + size > len(out):
            break
        if last is not None:
            next_ = x[last + step : last + step + step]
            near = x[want - reach : want + reach + step]
            want += int(np.argmax(np.correlate(near, next_, "valid"))) - reach
        out[at : at + size] += window * x[want : want + size]
        last, at = want, at + step
    return out[:at]


def pitch(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Every 10 ms: how high the voice is in Hz, and how much it is a voice and not a hiss, 0 to 1."""
    low = resample_poly(x, 1, 3)
    rate, size, hop = RATE // 3, 320, 80
    tones, voiced = [], []
    for i in range(0, len(low) - size, hop):
        piece = low[i : i + size] - low[i : i + size].mean()
        both = np.correlate(piece, piece, "full")[size - 1 :]
        lags = slice(rate // 400, rate // 70)
        best = lags.start + int(np.argmax(both[lags]))
        tones.append(rate / best)
        voiced.append(max(0.0, both[best] / (both[0] + 1e-6)) if both[0] > 1e-3 else 0.0)
    return np.array(tones), np.array(voiced)


def vocoder(x: np.ndarray, tone: np.ndarray, wave: str, size: float, bands: int = 36) -> np.ndarray:
    """A machine's sound, shaped by the voice: 36 bands of it get as loud as the same bands of the voice are.
    tone: in Hz for every sample. size: over 1 moves the bands up, as in a smaller head."""
    turns = np.cumsum(tone) / RATE
    if wave == "soft":  # a few pure tones, like a small organ
        source = sum(np.sin(2 * np.pi * k * turns) / k**0.75 for k in range(1, 40) if k * tone.max() < RATE / 2.2)
    else:  # square, hollow like an old game console
        source = sum(np.sin(2 * np.pi * k * turns) / k**0.8 for k in range(1, 60, 2) if k * tone.max() < RATE / 2.2)
        source = source + 0.35 * sum(np.sin(2 * np.pi * k * turns) / k**0.8 for k in range(2, 60, 2) if k * tone.max() < RATE / 2.2)
    hiss = np.random.default_rng(1).standard_normal(len(x))
    _, voiced = pitch(np.concatenate([x, np.zeros(960)]))
    voiced = np.interp(np.arange(len(x)), 240 * np.arange(len(voiced)) + 480, np.clip((voiced - 0.35) / 0.25, 0, 1))
    edges = 110 * (7600 / 110) ** (np.arange(bands + 1) / bands)
    follow = butter(2, 60, fs=RATE, output="sos")
    out = np.zeros(len(x))
    for low, high in zip(edges[:-1], edges[1:]):
        hear = butter(2, [low, high], "band", fs=RATE, output="sos")
        speak = butter(2, [low * size, min(high * size, 11500)], "band", fs=RATE, output="sos")
        loud = np.maximum(sosfilt(follow, np.abs(sosfilt(hear, x))), 0)
        share = voiced if high < 4000 else 0.35 * voiced  # s and t are hiss
        for sound, part in ((source, share), (hiss, 1 - share)):
            made = sosfilt(speak, sound)
            out += loud * part * made / (np.sqrt(np.mean(made**2)) + 1e-9)
    crisp = sosfilt(butter(4, 4500, "high", fs=RATE, output="sos"), x)  # t, k and s stay as they are
    return out / (np.sqrt(np.mean(out**2)) + 1e-9) * np.sqrt(np.mean(x**2)) + 1.2 * crisp


def tin(x: np.ndarray, ms: float, much: float) -> np.ndarray:
    """A short echo of itself, as from inside a small box."""
    late, out = round(ms / 1000 * RATE), x.astype(float).copy()
    for i in range(late, len(out), late):
        end = min(i + late, len(out))
        out[i:end] += much * out[i - late : end - late]
    return out


def coarse(x: np.ndarray, rate: int, bits: int) -> np.ndarray:
    """Fewer samples and fewer steps, as in an old toy."""
    hold = np.arange(len(x)) // round(RATE / rate) * round(RATE / rate)
    top = np.abs(x).max() + 1e-9
    return np.round(x[hold] / top * 2 ** (bits - 1)) / 2 ** (bits - 1) * top


def beep(tones: list[float], each: float = 0.07) -> np.ndarray:
    t = np.arange(round(each * RATE)) / RATE
    shape = np.minimum(1, np.minimum(t, each - t) / 0.008)
    return np.concatenate([0.25 * shape * (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(6 * np.pi * f * t)) for f in tones] + [np.zeros(round(0.06 * RATE))])


def melody(x: np.ndarray, middle: float, bounce: float) -> np.ndarray:
    """The voice's own melody around another middle, in Hz for every sample. bounce: 0 keeps one note, 1 is as it was, 2 doubles it."""
    tones, voiced = pitch(x)
    usual = np.median(tones[voiced > 0.6])
    now, out = usual, []
    for tone, sure in zip(tones, voiced):
        if sure > 0.5 and 0.6 < tone / now < 1.7:  # without jumps, and held where there is no voice
            now += 0.35 * (tone - now)
        out.append(middle * np.clip(now / usual, 0.6, 1.6) ** bounce)
    return np.interp(np.arange(len(x)), 240 * np.arange(len(out)) + 480, out)


# --- The three


def pip(x: np.ndarray) -> np.ndarray:
    """Small and bright: a high voice with its natural melody, from inside a little tin box."""
    y = slower(faster_and_higher(x, 1.42), 1.35)
    return tin(0.7 * y + 0.4 * vocoder(y, melody(y, 290, 1), "soft", 1.0), 4.5, 0.32)


def hum(x: np.ndarray) -> np.ndarray:
    """Calm and all machine: he hums his words, almost on one note, like a small friendly organ."""
    tone = melody(x, 165, 0.25) * (1 + 0.006 * np.sin(2 * np.pi * 5 * np.arange(len(x)) / RATE))
    return vocoder(x, tone, "soft", 1.18)


def dot(x: np.ndarray) -> np.ndarray:
    """Playful, like an old game console: two beeps, then a hollow voice that hops up and down."""
    x = slower(x, 1.12)
    y = coarse(vocoder(x, melody(x, 235, 1.6), "square", 1.15), 12000, 8)
    return np.concatenate([beep([880, 1320]) * np.abs(y).max(), y])


VOICES = {"pip": ("azelma", pip), "hum": ("eponine", hum), "dot": ("jane", dot)}


def clean(x: np.ndarray) -> np.ndarray:
    """Without the quiet before and after the words, and silent where nobody speaks."""
    loud = sosfiltfilt(butter(2, 12, fs=RATE, output="sos"), np.abs(x))
    speaks = np.where(loud > 0.02 * loud.max())[0]
    x, loud = x[max(0, speaks[0] - 1200) : speaks[-1] + 2400], loud[max(0, speaks[0] - 1200) : speaks[-1] + 2400]
    fade = np.minimum(1, np.minimum(np.arange(len(x)), np.arange(len(x))[::-1]) / 240)
    return (x * fade * np.clip(loud / (0.02 * loud.max()), 0, 1) ** 2).astype(np.float32)


def even(x: np.ndarray) -> np.ndarray:
    """All equally loud, and clean at the top. Below 150 Hz his small speaker is silent anyway."""
    import pyloudnorm

    x = sosfiltfilt(butter(2, 150, "high", fs=RATE, output="sos"), x)
    for _ in range(3):
        x = x * 10 ** ((LOUD - pyloudnorm.Meter(RATE).integrated_loudness(x)) / 20)
        x = 0.84 * np.tanh(x / 0.84)
    return x


def main(folder: str, check: bool):
    import torch
    from pocket_tts import TTSModel

    torch.set_num_threads(1)
    torch.manual_seed(7)
    model = TTSModel.load_model(language="english_7m_refl_2026-10")
    os.makedirs(folder, exist_ok=True)
    pause = np.zeros(round(0.8 * RATE))
    for name, (speaker, change) in VOICES.items():
        state, parts, took, sound = model.get_state_for_audio_prompt(speaker), [], 0.0, 0.0
        for text in SAYS:
            x = clean(model.generate_audio(state, text).numpy().reshape(-1))
            a = time.perf_counter()
            parts.append(change(x))
            took, sound = took + time.perf_counter() - a, sound + len(x) / RATE
        whole = even(np.concatenate([p for part in parts for p in (part / np.sqrt(np.mean(part**2)), pause)][:-1]))
        sf.write(f"{ROOT}/out/{name}.wav", whole, RATE)
        for i, part in enumerate(parts):
            sf.write(f"{ROOT}/out/{name}_{i}.wav", even(np.concatenate([part, pause])), RATE)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{ROOT}/out/{name}.wav", "-ar", "44100", "-b:a", "160k", "-metadata", f"title=Bob: {name}", f"{folder}/{name}.mp3"], check=True)
        print(f"{name}: {len(whole) / RATE:.1f} s, effect takes {took / sound:.3f} s for a second of speech", flush=True)
    if check:
        understood()


def understood():
    import sherpa_onnx as so

    d = M + "sherpa-onnx-nemo-parakeet_tdt_ctc_110m-en-36000-int8/sherpa-onnx-nemo-parakeet_tdt_ctc_110m-en-36000-int8/"
    small = so.OfflineRecognizer.from_nemo_ctc(model=d + "model.int8.onnx", tokens=d + "tokens.txt", num_threads=2)
    d = M + "sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8/"
    large = so.OfflineRecognizer.from_transducer(encoder=d + "encoder.int8.onnx", decoder=d + "decoder.int8.onnx", joiner=d + "joiner.int8.onnx", tokens=d + "tokens.txt", num_threads=2, model_type="nemo_transducer")
    for name in VOICES:
        for i, text in enumerate(SAYS):
            x, rate = sf.read(f"{ROOT}/out/{name}_{i}.wav", dtype="float32")
            for label, ears in (("110M", small), ("0.6B", large)):
                s = ears.create_stream()
                s.accept_waveform(rate, x)
                ears.decode_stream(s)
                wrong = errors(text, s.result.text)[0]
                print(f"{name} {label}: {'fine ' if not wrong else f'{wrong} wrong'} {s.result.text}")


if __name__ == "__main__":
    main(sys.argv[1], "--check" in sys.argv)
