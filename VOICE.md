<!-- coderabbit-ai-generated:v1 -->

# Phase 3: local voice

Voice is optional. Existing terminal chat, exports, hardware checks and Phase 2 permissions still work with `requirements.txt` alone. No database migration. `af_heart` is a provisional candidate: listen to both voices and choose by swapping `voice.primary` and `voice.alternate`. This phase awaits Windows acceptance and your choice; no UI or Phase 4 work is included.

## Windows setup

Use Python 3.12, a short path such as `C:\TARA`, and the venv executable directly to avoid PowerShell activation policy issues. In Windows Settings enable microphone access for desktop apps. Use headphones to prevent feedback. CPU/int8 Whisper and CPU ONNX TTS reserve GPU memory for Ollama; no CUDA toolkit is needed by these adapters. CUDA-enabled Whisper would require matching CTranslate2/CUDA/cuDNN versions and is deliberately not enabled. Sounddevice wheels include PortAudio on Windows; Linux needs `libportaudio2`.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-voice.txt
New-Item -ItemType Directory -Force data\models
.\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; snapshot_download('Systran/faster-whisper-base.en', local_dir='data/models/faster-whisper-base.en')"
Invoke-WebRequest https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx -OutFile data\models\kokoro-v1.0.onnx
Invoke-WebRequest https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin -OutFile data\models\voices-v1.0.bin
.\.venv\Scripts\python.exe -m sounddevice
```

These explicit installation commands download public packages/models; voice sessions use local model paths and do not upload audio. All settings live in `config.yaml`. Set input/output device indices from sounddevice if the defaults are wrong. Dependencies are optional and directly pinned in `requirements-voice.txt`; Python 3.14 is not recommended for their binary wheels. openWakeWord is installed on Windows only because its Linux dependency on tflite-runtime lacks Python 3.12 wheels. Linux can use the default Whisper phrase gate.

## Licenses checked before synthesis

- [Kokoro model card](https://huggingface.co/hexgrad/Kokoro-82M): Apache-2.0 weights. Both `af_heart` and `bf_emma` appear in the official [voice list](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md). The [ONNX adapter](https://github.com/thewh1teagle/kokoro-onnx) is MIT. This implementation uses its local ONNX export to avoid a second GPU runtime.
- [Piper Jenny model card](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_GB/jenny_dioco/medium/MODEL_CARD) links to the [dataset license](https://github.com/dioco-group/jenny-tts-dataset): commercial use permitted, attribution required in voice interfaces as **Jenny (Dioco)**. The Piper engine is GPL-3.0; observe its terms when distributing it. Jenny is the only Piper voice used here; Amy was inspected but not used because its card does not resolve a specific license directly.
- [Whisper base.en model card](https://huggingface.co/Systran/faster-whisper-base.en): MIT. [openWakeWord](https://github.com/dscripka/openWakeWord) code is Apache-2.0; its bundled pretrained wake models are CC BY-NC-SA 4.0 and do not supply Hey TARA. No unrelated wake phrase is substituted. Review the license of any custom model before installing it.

## Audition and fallback

```powershell
.\.venv\Scripts\python.exe main.py --voice-audition data\audition-kokoro
```

Creates six WAVs (the identical greeting, reminder and warning for both voices) and `report.json`. Destination must be new to preserve comparisons. Compare them, then select the primary in config; alternate remains available by swapping those two values. Restart to apply config changes.

If Kokoro is unavailable or misses the live three-second budget, install Jenny locally:

```powershell
Invoke-WebRequest https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_GB/jenny_dioco/medium/en_GB-jenny_dioco-medium.onnx -OutFile data\models\en_GB-jenny_dioco-medium.onnx
Invoke-WebRequest https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_GB/jenny_dioco/medium/en_GB-jenny_dioco-medium.onnx.json -OutFile data\models\en_GB-jenny_dioco-medium.onnx.json
```

Set `voice.engine: piper`, run `--voice-audition data\audition-piper`, and repeat live tests. This is an explicit engine switch; failed synthesis never silently changes the voice. Piper uses Jenny (Dioco), not Kokoro voice IDs. Restore `engine: kokoro` to compare the two TARA candidates.

## Voice session and acceptance

Start Ollama with the Phase 2 model, then:

```powershell
.\.venv\Scripts\python.exe main.py --voice
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

1. Say **Hey TARA, what time is it?** in one utterance. It prints recognized text and speaks the backend result. With no custom model, local Whisper transcribes each endpointed utterance and requires Hey TARA at its start. Nonmatching speech is discarded. This fallback is slower than a dedicated wake detector; it is not evidence of meeting the wake budget.
2. To use openWakeWord, provision its embedding/melspectrogram support assets using the upstream [model preparation instructions](https://github.com/dscripka/openWakeWord#usage), plus a locally trained/licensed **Hey TARA ONNX** model. Set `voice.wake_model` to its path. No models are downloaded during a session. A detected wake enters command capture automatically; say the command immediately after the wake phrase. The detector reports frame processing time (80 ms frames), which is a component of detection-to-listening latency, not a ground-truth acoustic wake benchmark. Custom Hey TARA training and accuracy validation remain outstanding; no such model is bundled.
3. Try Hey TARA alone, then a command. Capture times out after `max_seconds` if no speech arrives. Tune RMS threshold for your mic; too high clips quiet speech, too low treats noise as speech. Silence endpointing adds `silence_seconds` to response latency. Utterances are capped at `max_seconds`.
4. Say **Hey TARA, open notepad**. Deny at the terminal first; repeat and type yes. Voice never grants approval. Check `data\audit.jsonl`. SAFE and BLOCKED semantics are unchanged. STT errors can produce unintended requests: inspect the exact confirmation. Wake detection is not authentication.
5. Ask for a long answer and press Ctrl+C during speech to stop output and the active generation callback. Press Ctrl+C while listening to exit. Speech interruption uses the keyboard, not acoustic barge-in; the microphone is closed during playback. In-flight synthesis stops when it returns or handles the interrupt. Partial streamed turns are not saved; a completed turn may already be saved if interruption happens during final playback. Tool effects already approved cannot be undone by stopping speech.
6. Swap Kokoro voices in config, restart and repeat. Recheck Phase 1 restart/recall and Phase 2 injection tests.

Sentence/240-character chunks are synthesized while Brain streams; JSON tool replies are kept whole and spoken without another model call. Memory extraction follows speech. Missing devices/models/dependencies produce a CLI error and nonzero exit; use ordinary `main.py` for text mode. No audio recordings are retained by voice mode; recognized commands and answers use existing plaintext memory/audit storage.

## Measurements and limitations

The included cloud auditions used Linux CPU, Python 3.12.14, Kokoro ONNX 0.4.9 and Piper 1.3.0. These are measured full synthesis times, **not Windows laptop results or end-to-end voice latency**. First greeting per engine includes cold inference; load time is in each JSON report.

| Voice / line | Synthesis seconds | Audio seconds |
|---|---:|---:|
| af_heart / greeting | 1.268 | 2.88 |
| af_heart / reminder | 1.333 | 3.14 |
| af_heart / warning | 1.737 | 4.29 |
| bf_emma / greeting | 1.229 | 2.62 |
| bf_emma / reminder | 1.404 | 3.26 |
| bf_emma / warning | 1.782 | 4.25 |
| Jenny (Dioco) / greeting | 0.170 | 3.18 |
| Jenny (Dioco) / reminder | 0.154 | 3.40 |
| Jenny (Dioco) / warning | 0.177 | 3.99 |

Live sessions print `speech_start_seconds`: last voiced microphone frame through silence endpointing, STT, Brain/permission wait, synthesis and first PortAudio write. The output device buffer adds hardware-dependent audible delay. Compare several cold and warm runs with the under 3 s target; do not call it passed from synthesis numbers. `first_token_seconds` compares against under 2 s for LLM chat; tool timings include approval and are not LLM latency. For custom wake use an externally timestamped recording to measure actual acoustic trigger to listening and compare with under 500 ms; frame processing alone cannot establish it. The Whisper fallback does not measure the dedicated wake budget.

Cloud has no microphone/speaker, Windows GPU or running laptop Ollama: live audio, acoustic wake accuracy, audible latency and laptop first-token budgets remain unverified. If budgets miss, try tiny.en Whisper, shorter history, lower endpoint silence, shorter speech chunks, or Piper, and measure again. The under 5 s usable-window budget belongs to the later UI phase.
