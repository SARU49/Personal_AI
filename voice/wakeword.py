"""Wake phrase gate and optional custom openWakeWord ONNX detector."""
import re
from pathlib import Path


def wake_command(text: str) -> str | None:
    """Require the wake phrase at the start; never dispatch embedded prose."""
    match = re.match(r'^\s*hey[ ,]+tara\b[\s,.:!?-]*(.*)$', text, re.I | re.S)
    return match[1].strip() if match else None


class WakeWord:
    def __init__(self, path: str, threshold: float):
        if not Path(path).is_file():
            raise ValueError('Custom Hey TARA ONNX wake model missing')
        from openwakeword.model import Model
        self.model = Model(wakeword_models=[path], inference_framework='onnx')
        self.threshold = threshold

    def detected(self, pcm) -> bool:
        return any(float(score) >= self.threshold for score in self.model.predict(pcm).values())

    def reset(self):
        self.model.reset()
