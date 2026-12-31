# Measuring what he could hear and speak with

The scripts behind the numbers marked *measured* in [`docs/hearing-and-speaking.md`](https://github.com/GrayM8/bob-the-duck/blob/main/docs/hearing-and-speaking.md). They are kept in this branch and not in `main`, because no code for this belongs there yet. Nothing here goes on the robot. The same scripts can measure on his real computer later, but so far they ran only on Windows, and openWakeWord needs other parts on Linux.

    sh get.sh                          # 4 GB of models and speech, "sh get.sh answers" 12 GB more
    uv run say.py                      # made-up calls such as "Hey Bob!", for wake.py
    uv run tail.py make                # made-up questions, for tail.py

Then each one alone. On Linux put `nice -n 19` in front:

| | |
|---|---|
| `wake.py oww`, `livekit` or `kws` | How often a call is heard, false alarms in 2 hours of read speech, processor time |
| `turn.py` | Smart Turn and Silero's voice detector |
| `stt.py NAME`, `tail.py NAME` | Speech to text: 60 read sentences (`stt.py NAME 1 20` for 20), and 60 short questions. Names: moonshine-tiny, moonshine-base, parakeet-110m, parakeet-600m, kroko, nemotron |
| `tts.py NAME`, `pocket.py english_7m_refl_2026-10` | Voices: how long until the first sound and until all of it. Names: lessac32 (Piper), lessac8, kitten, kokoro, supertonic, pocket |
| `clear.py say NAME`, `clear.py hear` | How well another model understands them |
| `voices.py FOLDER --check` | Three voices for Bob to choose from, made of Pocket TTS and simple effects, and whether two models understand them. Needs ffmpeg |
| `llm.py qwen9` or `gemma12` | An answer model on the graphics card, only on this computer |
| `chain.py` | Question, text, answer and voice in one go |
| `calib.py` | The file somebody else timed on a processor like the Pi's |
| `mem.py`, `peak.py`, `opus.py` | Memory, and what two-way sound needs |

LibriSpeech and the voices are CC BY 4.0. Each model has its own license, named in the plan.
