"""Generate identical local audition WAVs and measured synthesis reports."""
import json
import platform
import time
import wave
from pathlib import Path
import numpy as np
from voice.tts import Speech

LINES = {
    'greeting': 'Hey Boss! I am TARA. How can I help you today?',
    'reminder': 'A little reminder, Boss: it is time to drink some water.',
    'warning': 'Please check the action before approving it. I will wait for your confirmation.',
}


def audition(settings, destination: Path, factory=Speech):
    """Never overwrite samples. Report full synthesis time, distinct from live latency."""
    destination.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    speech = factory(settings)
    report = {'generated_by': 'CodeRabbit / TARA voice audition', 'engine': settings.engine, 'platform': platform.platform(),
              'load_seconds': time.perf_counter() - start, 'measurements': [],
              'note': 'Full synthesis only; run --voice for end-to-end latency. First sample is cold.'}
    voices = (settings.primary, settings.alternate) if settings.engine == 'kokoro' else ('Jenny (Dioco)',)
    for voice in voices:
        for label, text in LINES.items():
            start = time.perf_counter()
            samples, rate = speech.synthesize(text, voice)
            elapsed = time.perf_counter() - start
            filename = f'{voice}-{label}.wav'
            pcm = (np.clip(samples, -1, 1) * 32767).astype('<i2')
            with wave.open(str(destination / filename), 'wb') as stream:
                stream.setnchannels(1)
                stream.setsampwidth(2)
                stream.setframerate(rate)
                stream.writeframes(pcm.tobytes())
            report['measurements'].append({'voice': voice, 'line': label, 'text': text,
                'file': filename, 'synthesis_seconds': elapsed, 'audio_seconds': len(samples) / rate})
    (destination / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    return report
