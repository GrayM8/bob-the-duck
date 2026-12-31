#!/bin/sh
# Downloads the models and the read speech into data/, 4 GB, and with "answers" the two answer models too, 12 GB more. Everything is public, no account needed.
# On Windows, "answers" also gets llama.cpp for NVIDIA cards. Elsewhere put your own llama-server into data/llm/bin.
set -e
mkdir -p data/models data/audio data/llm/bin && cd data
S=https://github.com/k2-fsa/sherpa-onnx/releases/download
get() { [ -d "models/$3" ] || { mkdir -p "models/$3.part" && curl -fsSL "$S/$1/$2.tar.bz2" | tar -xj --strip-components=1 -C "models/$3.part" && mv "models/$3.part" "models/$3" && echo "$3"; }; }
same() { get "$1" "$2" "$2"; }
file() { [ -f "$2" ] || { mkdir -p "$(dirname "$2")" && curl -fsSL "$1" -o "$2.part" && mv "$2.part" "$2" && echo "$2"; }; }
same kws-models sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01
for m in moonshine-tiny-en-quantized-2026-02-27 moonshine-base-en-quantized-2026-02-27 streaming-zipformer-en-kroko-2025-08-06 nemo-parakeet_tdt_ctc_110m-en-36000-int8 nemotron-speech-streaming-en-0.6b-560ms-int8-2026-04-25 nemo-parakeet-tdt-0.6b-v3-int8; do same asr-models sherpa-onnx-$m; done
get tts-models vits-piper-en_US-lessac-medium-int8 lessac8
get tts-models vits-piper-en_US-lessac-medium lessac32
get tts-models vits-piper-en_US-libritts_r-medium-int8 libritts
for m in kitten-nano-en-v0_8-int8 kokoro-int8-en-v0_19 sherpa-onnx-supertonic-3-tts-int8-2026-05-11 sherpa-onnx-pocket-tts-int8-2026-01-26; do same tts-models $m; done
file $S/asr-models/silero_vad_v5.onnx models/vad/silero_vad_v5.onnx
for f in melspectrogram embedding_model hey_jarvis_v0.1; do file https://github.com/dscripka/openWakeWord/releases/download/v0.5.1/$f.onnx models/oww/$f.onnx; done
file https://github.com/livekit/livekit-wakeword/releases/download/v2.2.0/hey_jarvis.onnx models/lkww/hey_jarvis.onnx
file https://huggingface.co/pipecat-ai/smart-turn-v3/resolve/main/smart-turn-v3.2-cpu.onnx models/turn/smart-turn-v3.2-cpu.onnx
[ -d audio/LibriSpeech ] || curl -fsSL https://www.openslr.org/resources/31/dev-clean-2.tar.gz | tar -xz -C audio
if [ "$1" = answers ]; then
  file https://huggingface.co/unsloth/Qwen3.5-9B-GGUF/resolve/main/Qwen3.5-9B-Q4_K_M.gguf llm/qwen9.gguf
  file https://huggingface.co/google/gemma-4-12B-it-qat-q4_0-gguf/resolve/main/gemma-4-12b-it-qat-q4_0.gguf llm/gemma12.gguf
  if [ "$OS" = Windows_NT ] && [ ! -f llm/bin/llama-server.exe ]; then
    L=https://github.com/ggml-org/llama.cpp/releases/download/b13849
    for z in llama-b13849-bin-win-cuda-12.4-x64 cudart-llama-bin-win-cuda-12.4-x64; do curl -fsSL -o llm/z.zip $L/$z.zip && unzip -qo llm/z.zip -d llm/bin && rm llm/z.zip; done
  fi
fi
echo done
