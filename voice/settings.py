"""Validated local voice configuration; no model downloads at runtime."""
from dataclasses import dataclass
from pathlib import Path
import math


@dataclass
class VoiceSettings:
    engine: str = 'kokoro'
    primary: str = 'af_heart'
    alternate: str = 'bf_emma'
    speed: float = 1.0
    stt_model: str = 'data/models/faster-whisper-base.en'
    kokoro_model: str = 'data/models/kokoro-v1.0.onnx'
    kokoro_voices: str = 'data/models/voices-v1.0.bin'
    piper_model: str = 'data/models/en_GB-jenny_dioco-medium.onnx'
    wake_model: str = ''
    wake_threshold: float = 0.5
    rms_threshold: float = 0.015
    silence_seconds: float = 0.56
    max_seconds: float = 15.0
    input_device: int | None = None
    output_device: int | None = None

    @classmethod
    def load(cls, config: dict, root: Path) -> 'VoiceSettings':
        raw = config.get('voice', {})
        if not isinstance(raw, dict) or set(raw) - cls.__dataclass_fields__.keys():
            raise ValueError('voice must contain only documented settings')
        obj = cls(**raw)
        if not isinstance(obj.engine, str) or obj.engine not in ('kokoro', 'piper'):
            raise ValueError('voice.engine must be kokoro or piper')
        if not all(isinstance(v, str) for v in (obj.primary, obj.alternate)) or {obj.primary, obj.alternate} != {'af_heart', 'bf_emma'}:
            raise ValueError('voice.primary and alternate must be af_heart and bf_emma')
        for key, low, high in [('speed', .5, 2), ('wake_threshold', .01, 1),
                               ('rms_threshold', .001, 1), ('silence_seconds', .16, 3),
                               ('max_seconds', 3, 60)]:
            value = getattr(obj, key)
            if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
                raise ValueError(f'Invalid voice.{key}: expected {low}..{high}')
        for key in ('input_device', 'output_device'):
            if getattr(obj, key) is not None and (type(getattr(obj, key)) is not int or getattr(obj, key) < 0):
                raise ValueError(f'voice.{key} must be a device index or null')
        for key in ('stt_model', 'kokoro_model', 'kokoro_voices', 'piper_model', 'wake_model'):
            value = getattr(obj, key)
            if not isinstance(value, str) or (not value.strip() and key != 'wake_model'):
                raise ValueError(f'Invalid voice.{key}')
            if value:
                setattr(obj, key, str((root / value).resolve()))
        return obj
