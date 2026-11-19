"""Offline Kokoro ONNX and explicit Piper fallback, using local model files."""
from pathlib import Path
import io
import wave
import numpy as np


class Speech:
    def __init__(self, settings):
        self.settings = settings
        if settings.engine == 'kokoro':
            for path in (settings.kokoro_model, settings.kokoro_voices):
                if not Path(path).is_file():
                    raise ValueError(f'Kokoro file missing: {path}; see VOICE.md')
            from kokoro_onnx import Kokoro
            self.model = Kokoro(settings.kokoro_model, settings.kokoro_voices)
        else:
            if not all(Path(p).is_file() for p in (settings.piper_model, settings.piper_model + '.json')):
                raise ValueError('Piper model/config missing; see VOICE.md')
            print('Piper fallback voice: Jenny (Dioco).')
            from piper import PiperVoice
            self.model = PiperVoice.load(settings.piper_model, use_cuda=False)

    def synthesize(self, text: str, voice: str | None = None):
        if self.settings.engine == 'kokoro':
            selected = voice or self.settings.primary
            return self.model.create(text, voice=selected, speed=self.settings.speed,
                                     lang='en-us' if selected.startswith('a') else 'en-gb')
        from piper import SynthesisConfig
        buffer = io.BytesIO()
        with wave.open(buffer, 'wb') as stream:
            self.model.synthesize_wav(text, stream, syn_config=SynthesisConfig(length_scale=1 / self.settings.speed))
        buffer.seek(0)
        with wave.open(buffer, 'rb') as stream:
            return np.frombuffer(stream.readframes(stream.getnframes()), dtype='<i2').astype(np.float32) / 32768, stream.getframerate()
