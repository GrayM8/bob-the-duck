# A plan for hearing and speaking

A proposal from December 31, 2026. Nothing of it is built or decided. It covers [Talking](goals.md#talking) in the goals. This first page is the whole plan, and the numbers behind it are below.

**What we propose: he hears and speaks by himself, and only the answers come from the cloud.** The wake word, writing down what you say and his voice all run on his own computer. What you said goes to Claude Haiku 5.5 as text, and text comes back. **The sound of your home never leaves him**, except while you listen through him from the page.

| | He hears and speaks, Claude answers (**proposed**) | All of it on a computer at home | All of it in the cloud |
|---|---|---|---|
| From the end of your sentence to his first word | **about 1.5 seconds**, 2.5 in one of twenty | about 0.9 seconds | about 0.8 seconds |
| A month, at 60 questions a day | **about $1**, up to $4 with web searches and harder questions | $0, but about $10 of electricity if that computer is always on | $8 to $50 |
| What leaves the home | your sentence as text, after the wake word | nothing | the sound of your voice |
| Without internet | the wake word, "stop" and simple orders still work | everything works | nothing works |
| Answers | good, and he can look things up | weaker: in our small try it said it didn't know how many legs a spider has | good |

The delays are calculated, not tried on him. So that the wait doesn't feel long, he shows within half a second that he heard you: antennas, eyes or a small sound.

**How it goes:**

1. You call him. Two rising notes, antennas up: the microphone is on. He turns his head to where the voice came from.
2. You talk, without calling him again for each sentence. Talk while he speaks, and he goes quiet and listens.
3. 8 seconds of quiet, two falling notes, antennas down: it is off. Before the call nothing is kept but the last 2 seconds in memory, which are overwritten all the time.
4. **"Stop" works at any time**, without internet and in the middle of his sentence. It ends his talking and his walking. It can be missed when it is loud, so it never replaces Stop on the page and the button on his back.
5. Without internet he says a recorded "I can't reach the internet", and sit, stand, lie down, stop and battery still work.
6. By himself he speaks only when something needs you, and between 22:00 and 8:00 not at all: he shows it instead. The hours can be changed on the page.

**The walk always goes first.** Hearing and speaking run as programs of their own, off the processor core that his 20 ms round has for itself. If his rounds still get late, he stops hearing before he walks worse. Whether that is enough can only be measured on his real computer, and it is the first thing to try there.

**The home computer comes later, if you want it.** The same program can ask a model at home in place of Claude, so nothing is lost by starting with the cloud.

### Three questions for the owner

1. **May what you say to him go to Claude, as text?** Anthropic deletes it within 30 days. You would sign in to the Claude Console and set a spending limit, for example $5 a month. The Max, Ultra and Team plans include monthly credits that would cover it.
2. **What do you want to call him?** "Hey Bob" is short and gets missed more often than a longer call. In our test "Hey Bobby" was heard about as often in moderate noise as "Hey Bob" in quiet.
3. **What should he sound like?** We would take a small voice that sounds a little like a robot rather than like a person, and make you three samples to choose from.

---

# The details

**How to read the numbers.** *Measured* means measured for this plan on December 31, 2026, on a PC (Ryzen 9 5950X, one thread at low priority) that was about half busy with other work, so an idle PC is faster. Nothing was measured on a Raspberry Pi, with a real microphone or with him. *Pi* means calculated from that. The rest has its source linked, and makers' numbers about their own products are called that.

**From the PC to the Pi 5:** 1.9 times slower for models with small whole numbers ("int8"), 2.5 to 3.5 times for the others. The 1.9 is one comparison: Parakeet 0.6B needs 0.220 seconds for each second of speech [on one Cortex-A76 core at 2.3 GHz](https://k2-fsa.github.io/sherpa/onnx/pretrained_models/offline-transducer/nemo-transducer-models.html), the kind of core the Pi 5 has at 2.4 GHz, and its next version took 0.115 here (measured). The rest is what [`robot/`](../robot/README.md#walking-without-the-simulator) uses for the walk.

## What runs where

| Part | On him | Computer at home | Cloud | Proposed |
|---|---|---|---|---|
| Wake word and "stop" | Yes, about a tenth of one core | No: he would have to send sound all the time | No, same reason | **On him** |
| End of your sentence | Yes | Yes | Yes | **On him**, by a pause |
| Speech to text | Yes, with a small model | Yes, with the best ones | Yes | **On him** |
| Answer | No. Gemma 4 E2B writes [9 pieces of words a second on a Pi 5 with 4 cores and 1.4 GB](https://raspberrypi.com/news/mastering-edge-ai-on-raspberry-pi-with-litert-and-gemma), but he has 4 GB in all and needs his cores for walking | Yes, on the graphics card | Yes | **Cloud**, later also at home |
| Voice | Yes, with a small one | Yes | Yes | **On him** |

**What that costs his computer** (Pi, calculated):

| | One core, of four | Memory |
|---|---|---|
| Waiting for the call | 8 to 16 % | |
| You speak | plus one core for 0.13 to 0.25 seconds after each short sentence | |
| He speaks | plus 34 to 60 % | |
| All four models loaded at once | | 0.65 GB, added up from what each took on Windows |

For comparison, map, edge guard and wandering take a quarter to half of a core by our estimate, the round about half of one, and the cameras come on top.

**How the walk keeps the right of way:**

- Hearing and speaking are programs of their own, with one thread each and the lowest priority, kept off the core of his round. The other three they share with the cameras.
- His round has [a core of its own and a priority that nothing else gets](../robot/README.md#an-own-core-for-his-round).
- They get a memory limit of 1 GB. If memory runs short, they are ended, never the walk.
- He already counts late rounds. When they rise while he walks, writing down speech waits until he stands. The wake word and "stop" stay on.
- Cores share one memory bus, and no priority helps with that. So the first test on his real computer is [the one for his round](../robot/README.md#an-own-core-for-his-round), with hearing and speaking running. If it fails, speech to text moves to the computer at home or into the cloud.

## The hearing board

He gets a Seeed reSpeaker Flex with an XMOS XVF3800 chip, which does its work without using his computer. Seeed lists [echo canceling, automatic level, direction, beams, voice detection, noise and room-echo reduction](https://wiki.seeedstudio.com/respeaker_flex_introduction/).

| What the board does | How we use it |
|---|---|
| **Echo canceling.** It subtracts what the speaker plays. It takes that from the left USB channel and covers 192 ms of echo | Yes, all of it, and none on his computer. **So every sound has to go through this board, on the left channel too:** voice, tones, music, and yours while you drive |
| **The beam for speech recognition** ([category 7](https://github.com/respeaker/reSpeaker_Flex/blob/HEAD/python_control/README.md)) | Yes, for the wake word, "stop" and speech to text |
| **The processed beam for people** (category 6, source 3), with noise reduction and level | Yes, for your phone while you drive |
| **Direction and "somebody speaks"** (`DOA_VALUE`, 0 to 359 degrees) | Yes, to turn to you. The board turns with the head, so the neck's angle is added |
| **Is the echo canceling settled?** (`AEC_AECCONVERGED`) | Yes, in his self-check. It takes a few seconds of sound to settle |
| **Tuning:** echo against talking at the same time (`PP_DTSENSITIVE`), delay (`AUDIO_MGR_SYS_DELAY`), training for a speaker's distortion (`PP_NLAEC_MODE`) | Once, on the real head, then saved on the board |
| Lights and a mute button | No. Its program has commands for lights, but the board's page shows only a power light, and there are no commands for a mute button as on the round sister board. The signs are his antennas, eyes and tones |

- **Firmware:** `usb_c48k2ch`, version 1.0.5 or newer, for good sound with music. In older ones [the echo delay at 48 kHz was set wrong](https://github.com/respeaker/reSpeaker_Flex/blob/HEAD/xmos_firmwares/README.md).
- **The speaker is a risk.** The board was tuned with [Seeed's own 5 W speaker](https://github.com/respeaker/reSpeaker_Flex/blob/HEAD/xmos_firmwares/README.md), and ours is a smaller 2 W one from Same Sky. If he hears badly while he speaks, the training above comes first, then Seeed's speaker for $2.
- **His own servos are the other one.** They aren't in the echo signal, so only the noise reduction helps. How loud they are at the microphones, nobody knows yet.
- The left channel, the 192 ms, the settling time and the board's delays come from XMOS's data sheet and user guide for the XVF3800 (XM-014888-PC). Their pages didn't open that night, so we only have a search engine's excerpts. Seeed's own files we read in full.

## Wake word and "stop"

| | [openWakeWord](https://github.com/dscripka/openWakeWord) (**proposed**) | [LiveKit WakeWord 2](https://github.com/livekit/livekit-wakeword) | [sherpa-onnx keyword spotter](https://k2-fsa.github.io/sherpa/onnx/kws/index.html) |
|---|---|---|---|
| License | Program Apache 2.0. Its ready-made words are non-commercial, ours would be our own | Apache 2.0, models too | Apache 2.0 |
| Languages | English | English, others by training | English and Chinese |
| Our own word | Train it on our graphics card, no account. 20 GB of data, [about 45 GB free disk space](https://github.com/briankelley/atlas-voice-training), 1.5 hours on LiveKit's large card | 11 minutes on that card, but needs a LiveKit account and [about $3](https://livekit.com/blog/livekit-wakeword-2) of made-up voices | Just type it, no training |
| Memory, measured | 150 MB | 50 MB | 110 MB |
| Processor, measured | 24 to 40 ms a second | 15 to 16 ms a second | 19 to 23 ms a second |
| "Hey Jarvis" heard of 100: quiet / some noise / loud noise, measured | 99 / 99 / 80 | 81 / 87 / 84 | 88 / 80 / 20 |
| False alarms in 2 hours of people reading aloud, measured | 0 | 0 | 0 |
| The maker's own test, "hey livekit" heard at one false alarm in 2 hours | 46 % | 89 % | not in it |

Our calls came from 100 made-up voices, with artificial noise 10 dB below the voice and as loud as it. The first two ran at their normal setting, the keyword spotter at its most sensitive one. openWakeWord and LiveKit learned from voices of that kind, so real people will be missed more often.

- **Why a trained word:** without training, only the keyword spotter knows "Hey Bob". It heard 92, 80 and 14 of 100. "Hey Bobby" did better with 97, 89 and 42, "Okay Bob" had 93, 74 and 8, "Hello Bob" 94, 62 and 5. That is too few for a call, but good enough to start with on the bench.
- **"Stop" is a second trained word,** always on. Without training, a bare "stop" was heard 77 of 100 times in quiet and 47 in some noise, and it went off 10 times in 2 hours of reading aloud, in which the word came up only 5 times. "Bob, stop" had 86 and 58, with no false alarm. So "Bob, stop" ends everything at any time, and a bare "stop" counts while he talks, walks or listens.
- LiveKit's may well be the better one for him: noise as loud as the voice cost it nothing, and he makes noise himself. We start with openWakeWord because it needs no account, and change if he misses you while he walks.
- Left out: Porcupine, whose [free keys ended in June 2026](https://community.home-assistant.io/t/fyi-picovoice-confirmed-free-tier-accesskeys-will-stop-working-after-june-30-2026/1012744), and microWakeWord, made for much smaller chips and weaker in LiveKit's test.

## The end of your sentence

| | A pause (**proposed**), found by [Silero VAD](https://github.com/snakers4/silero-vad) | [Smart Turn v3.2](https://github.com/pipecat-ai/smart-turn) | [LiveKit turn detector](https://docs.livekit.io/agents/logic/turns/turn-detector.md) |
|---|---|---|---|
| License | MIT | BSD 2 | LiveKit's own |
| Languages | any | 23 | several |
| What it goes by | Quiet | The sound of the voice | The words |
| Memory | 40 MB, measured | 70 MB, measured | [400 MB](https://pypi.org/project/livekit-plugins-turn-detector) |
| Delay | 7 ms a second, measured | 145 ms, measured, 0.3 to 0.5 seconds on the Pi. The maker says [10 to 100](https://github.com/pipecat-ai/smart-turn) | [50 to 160 ms](https://docs.livekit.io/agents/logic/turns/turn-detector.md), maker |
| Right | | [95 % in English for v3.1](https://www.daily.co/blog/improved-accuracy-in-smart-turn-v3-1/), maker | not looked up |

**After 0.3 seconds of quiet he already asks Claude, and if you go on, he throws that answer away and asks again.** A question costs less than a twentieth of a cent. His first word can't come before 1.3 seconds anyway, so you have that long to go on. A cleverer detector is only worth it once his answers come much faster.

## Speech to text

| | [Parakeet 110M](https://huggingface.co/nvidia/parakeet-tdt_ctc-110m) (**proposed**) | [Moonshine base](https://github.com/moonshine-ai/moonshine) | [Parakeet 0.6B v3](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3), for a computer at home | Cloud: [Deepgram Flux](https://deepgram.com/pricing) |
|---|---|---|---|---|
| License | CC BY 4.0 | MIT for English | CC BY 4.0 | a service |
| Languages | English | English, others extra | 25 | English, or 55 with another model |
| Wrong words in 60 short questions, measured | **3 to 4 %** | 8 % | 4 % | |
| Wrong words in 20 read sentences, clean / some noise, measured | 2.6 / 6.7 % | 2.0 / 5.8 % | 0.9 / 2.9 % | |
| Time for a short question, measured | 60 ms | 68 ms | 216 ms | [about 260 ms](https://developers.deepgram.com/docs/flux/quickstart.mdx) with the end of the sentence, maker |
| The same on the Pi | **0.11 to 0.2 seconds** | 0.13 to 0.24 | 0.4 | the same plus the way there |
| Memory, measured | 0.3 GB | 0.35 GB | 0.8 GB | |
| Price | $0 | $0 | $0 | $0.0065 a minute, about $1.60 a month |

- The questions came from made-up voices. "10" for "ten" counts as wrong there, so the best ones are really a little better.
- **Models that write along while you speak were slower for us,** though they sound faster. Nemotron Streaming 0.6B needs 0.37 of a core here, too much for the Pi. Kroko took 40 ms, but swallowed the last words unless 1.5 seconds of quiet followed.
- Other clouds: [OpenAI gpt-transcribe](https://developers.openai.com/api/docs/pricing.md) $0.0045 a minute, [ElevenLabs Scribe v2 Realtime](https://elevenlabs.io/pricing/api) $0.22 an hour and about 150 ms by its maker.

## The answer

| | [Claude Haiku 5.5](https://platform.claude.com/docs/en/about-claude/pricing) (**proposed**) | [Qwen3.5 9B](https://huggingface.co/Qwen/Qwen3.5-9B) at home | [Gemma 4 12B](https://huggingface.co/google/gemma-4-12B-it-qat-q4_0-gguf) at home |
|---|---|---|---|
| License | a service | Apache 2.0 | Apache 2.0 |
| Languages | many | many | many |
| First piece of the answer | not published for short questions. Haiku 4.5: [0.64 seconds in the middle, 1.6 in one of twenty](https://www.pipecat.ai/benchmarks/voice-readiness) | 0.11 seconds, measured | 0.96 seconds, measured |
| First sentence complete | about 0.07 seconds later | 0.21 to 0.29 seconds, measured | 1.1 seconds, measured |
| Memory | none | 5.4 GB on the graphics card, measured | 7.4 GB, measured |
| Price for a million tokens in / out | $0.10 / $0.50 | electricity | electricity |

The home models ran on an RTX 4070 SUPER with [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT) and were stopped again. They answered ten small questions each, which shows speed, not quality. Both made up how full his battery is, and told to make nothing up, Qwen also didn't know the sky or spiders.

- **Haiku has to answer without thinking first** (`thinking: disabled`, which [Haiku 5.5 allows](https://platform.claude.com/docs/en/build-with-claude/thinking/turn-off)). With even a little thinking it took [7.6 seconds](https://artificialanalysis.ai/models/claude-haiku-5-5) to the first word of the answer in one public test.
- **Hard questions** go to Claude Sonnet 5.6 ($2 / $10), after he says "let me think".
- **Everything about himself comes from his programs, never from the model:** battery, where he is, what he does. He may only do what the page can do as well, with the same limits and the same order: stop, controller, app, voice, wandering.
- **Your other agents and tools** come last, each with its own setting for reading and changing things, and he asks aloud before he changes anything.
- Others are about as fast: Gemma 4 31B in the cloud [0.28 seconds, GPT-6 Luna 0.66](https://livekit.com/benchmarks/capabilities). Google may [use what goes through its free offer](https://aistudio.google.com/docs/pricing) to improve its products.
- **Speech in, speech out** in one model would be the fastest: [0.57 to 0.62 seconds](https://elevenlabs.io/pricing/api) for ElevenLabs Realtime by its maker. But the sound leaves the home, nothing works without internet, and it costs $0.08 a minute plus the model. [GPT-Live](https://developers.openai.com/api/docs/pricing.md) costs $0.05 a minute, [Gemini Live](https://aistudio.google.com/docs/pricing) $0.005 a minute for you and $0.018 for him.

## His voice

| | [Pocket TTS](https://github.com/kyutai-labs/pocket-tts), its small English model with 7 million parameters (**proposed**) | [Piper](https://github.com/OHF-Voice/piper1-gpl), a medium voice | [Kokoro 82M](https://huggingface.co/hexgrad/Kokoro-82M), for a graphics card at home | Cloud: [ElevenLabs Flash](https://elevenlabs.io/pricing/api) |
|---|---|---|---|---|
| License | Program MIT, model [CC BY 4.0](https://huggingface.co/kyutai/pocket-tts), [each voice its own](https://huggingface.co/kyutai/tts-voices) | Program GPL 3, each voice its own | Apache 2.0 | a service |
| Languages | English. Six others with larger models | [dozens](https://huggingface.co/rhasspy/piper-voices) | several | many |
| First sound of a sentence after, measured | **0.05 seconds** | 0.14 for a short sentence, 0.46 for a long one | 3.0 | [about 0.08](https://elevenlabs.io/pricing/api) plus the way there, maker |
| The same on the Pi | **0.12 to 0.16 seconds** | 0.36 to 0.5 for a short one | too slow | |
| Work for a second of speech, measured | 0.14 seconds | 0.09 | 1.5 | |
| Memory, measured | 0.16 GB | 0.2 GB | 0.4 GB | |
| Price | $0 | $0 | $0 | $0.04 for 1,000 letters, about $14 a month |

- **Pocket TTS speaks while it is still making the sentence,** the others only when it is complete. On the Pi it would need up to half of a core for that, so it keeps up. It comes as one small program for the Pi, without PyTorch. The files we need don't ask for an account, only those for copying a voice do.
- **All four are easy to understand.** Another model wrote down 20 of his typical sentences from each, 184 words, and got every one right except Piper's "somebody is", which it wrote as "somebody's" (measured). Whether they sound nice, only ears can tell, and nobody has listened yet.
- A higher pitch and a light effect make a robot of any of them and cost almost nothing.
- Its larger sister with 18 million parameters is as quick to start and needs a quarter more work.
- Also measured, for a short sentence: Supertonic 3 0.57 seconds, Kitten Nano 0.75. Other clouds: [Deepgram Aura-2](https://deepgram.com/pricing) $0.03 for 1,000 letters, [OpenAI tts-1](https://developers.openai.com/api/docs/pricing.md) $0.015.

## The delay, step by step

| Seconds | Proposed, on the Pi | A computer at home |
|---|---|---|
| Microphones and board | 0.07 | 0.07 |
| The pause that ends your sentence | 0.30 | 0.30 |
| Speech to text | 0.13 to 0.25 | 0.07 |
| Way to the model, and its first sentence | 0.70 to 0.72 | 0.29 |
| His voice starts | 0.12 to 0.16 | 0.05 |
| Out through the board and the speaker | 0.09 | 0.09 |
| **Together** | **1.4 to 1.6** | **0.9** |

- For a computer at home, the three steps in the middle were measured as one chain, twice with ten questions: 0.41 and 0.29 seconds in the middle, 0.50 at worst. On the Pi they are calculated.
- Claude's part is Haiku 4.5's, measured by others in August. One in twenty answers takes a second longer. We measure Haiku 5.5 as soon as there is an account.
- The board needs at least 72 ms in and about 50 ms out by XMOS. The 40 ms on top for USB are a guess.

## The running cost

60 questions a day are a guess. Each is taken as 3,500 tokens in (who he is, what he can do, what was said before) and 60 out, about 200 letters.

| A month | |
|---|---|
| Claude Haiku 5.5, 1,800 questions | $0.70 |
| 3 web searches a day, at $10 for 1,000 | $0.90 |
| 5 hard questions a day to Sonnet 5.6 | $1.65 |
| Hearing and voice on him | $0 |
| **Together** | **$0.70 to $3.30** |

- The [Max plan includes $100 a month for this, Ultra $200, Team up to $500](https://claude.com/changelog/monthly-api-credits-max-team). They have to be claimed once in the settings. A Console account without them starts at $5.
- All of it in the cloud, at 10 minutes of talking a day: Gemini Live about $8, GPT-Live $30, ElevenLabs Realtime $48 plus the model.
- A PC that is on all day takes about 80 watts (a guess), at [18 cents a kWh](https://www.eia.gov/electricity/monthly/epm_table_grapher.php?t=epmt_5_6_a) about $10.

## Rules for the microphone

- **Two programs with two kinds of rights.** The one that hears can't open any network connection, and the system enforces that. It hands over text, not sound. The one that asks Claude never gets sound.
- Before the call there are 2 seconds of sound in memory, for the start of your sentence. Nothing is ever written to disk, and his diary doesn't get a word of it.
- **The sign comes from the program that hears,** so there is no listening without it. If the antennas or the speaker fail, it stays off.
- The page gets a switch for the microphone. Off means that the program is ended, not that it ignores you.
- A wrong wake-up costs 8 seconds of listening and two tones. He writes down only how often that happens.
- What he was told lasts until the microphone goes off, then it is forgotten, unless you ask him to remember something. You can see and delete that on the page.

## Interrupting him, and two-way sound while driving

- **Interrupting:** the board takes his own voice out, so the wake word, "stop" and the voice detector stay on while he speaks. At 0.3 seconds of somebody else's voice he gets quieter. If it was words, he stops, and Claude is told how far he got. If it was a noise, he goes on. "Stop" ends his voice at once.
- **Two-way sound** takes the connection that already carries the picture. It needs about 1 % of a PC core for both ways at 32 kbit/s (measured), so 2 to 4 % on the Pi. Your voice plays through the board, so its echo canceling keeps you from hearing yourself.
- Phones only give a page the microphone over HTTPS, which [Tailscale](../robot/README.md#from-a-phone-or-another-computer) already brings. It is on only while you hold a button. While somebody listens through him, he shows the same sign as when he listens himself, because others in the room should know.
- He doesn't wake up from what you say through him, only from what his microphones hear.

## In which order

1. **On the bench, with only his computer, the hearing board and the speaker:** does the round stay on time, does the board take his voice out, how fast is it really. Nothing can break there.
2. **What works without internet:** the call, the sign, "stop", the simple orders, the recorded answers.
3. **Claude's answers,** interrupting, turning to you.
4. **Two-way sound** while driving.
5. **Speaking up by himself** with quiet hours, then your other agents and tools.

The scripts behind the measured numbers are in the branch [`voice-measurements`](https://github.com/GrayM8/bob-the-duck/tree/voice-measurements) and are written to run on the Pi too, which nobody has tried. They aren't in `main`, because no code for this belongs there yet.

## What we don't know

- Everything with a real microphone: echo, his servos and fan, you from across the room, music or a TV in the background.
- Whether four cores and one memory bus are enough for walking, seeing, hearing and speaking at the same time.
- How fast Haiku 5.5 answers without thinking.
- How often a trained "Hey Bob" is missed or wakes him by mistake over weeks. Two hours of reading say little about that.
- We assumed English only.
