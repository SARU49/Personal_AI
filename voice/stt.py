"""Local faster-whisper adapter, CPU by default to reserve VRAM for Ollama."""
from pathlib import Path


class WhisperSTT:
    def __init__(self, model_path: str):
        if not Path(model_path).is_dir():
            raise ValueError(f'STT model missing: {model_path}; see VOICE.md')
        from faster_whisper import WhisperModel
        self.model = WhisperModel(model_path, device='cpu', compute_type='int8', local_files_only=True)

    def transcribe(self, audio) -> str:
        segments, _ = self.model.transcribe(audio, language='en', beam_size=1,
                                             condition_on_previous_text=False, initial_prompt='Hey TARA, Boss.')
        return ' '.join(s.text.strip() for s in segments).strip()
