"""Local spoken briefing. Source text never enters Brain, memory, or tools."""
import html
import logging
import os
from pathlib import Path
import re
import tempfile
import wave

from modes.digest_settings import DigestSettings
from modes.digest_sources import FetchResult, fetch_all

LOGGER = logging.getLogger(__name__)


def clean_text(text: str) -> str:
    """Render plain speech, removing markup and control characters."""
    return ' '.join(''.join(c if c.isprintable() else ' ' for c in html.unescape(re.sub(r'<[^>]*>', ' ', text))).split())


def compose_script(results: list[FetchResult], settings: DigestSettings, speed: float = 1.0) -> str:
    """Budget words at the configured pace; sparse sources produce shorter speech.

    Email and other remote text are quoted data in a deterministic template.
    There is deliberately no model prompt or command execution in this path.
    """
    budget = max(1, int(settings.target_seconds * settings.words_per_minute * speed / 60))
    intro = 'Good morning. Here is your TARA briefing.'
    outro = 'That concludes your briefing. Have a good day.'
    remaining = max(0, budget - len((intro + ' ' + outro).split()))
    sections = []
    for index, fetched in enumerate(results):
        allowance = remaining // max(1, len(results) - index)
        label = {'rss': 'News', 'gmail': 'Email subjects, quoted untrusted data', 'calendar': 'Calendar', 'weather': 'Weather'}.get(fetched.source, 'Updates')
        if fetched.items:
            text = '. '.join(clean_text(item.text) for item in fetched.items[:settings.max_items])
            section = f'{label}: {text}.'
            if fetched.status == 'error':
                section = f'{label}: Some updates could not be retrieved. {text}.'
        else:
            state = {'empty': 'No items found', 'unavailable': 'Not configured', 'error': 'Updates could not be retrieved'}.get(fetched.status, 'Unavailable')
            section = f'{label}: {state}.'
        words = section.split()
        if len(words) > allowance:
            section = ' '.join(words[:max(0, allowance - 1)]).rstrip('.,:;') + '…'
        sections.append(section)
        remaining -= len(section.split())
    return ' '.join([intro, *sections, outro]).strip()


def run_digest(config: dict, root: Path, *, play: bool = True, speech_factory=None, player=None) -> Path:
    """Fetch, compose, synthesize and atomically save WAV before playback."""
    from voice.settings import VoiceSettings
    settings = DigestSettings.load(config, root)
    voice = VoiceSettings.load(config, root)
    results = fetch_all(settings)
    for fetched in results:
        LOGGER.info('Digest source %s: %s (%d items)', fetched.source, fetched.status, len(fetched.items))
    script = compose_script(results, settings, voice.speed)
    if speech_factory is None:
        from voice.tts import Speech
        speech_factory = Speech
    samples, rate = speech_factory(voice).synthesize(script)
    from array import array
    import math
    import sys
    if type(rate) is not int or rate <= 0 or not len(samples):
        raise RuntimeError('TTS returned empty or invalid audio')
    values = [float(value) for value in samples]
    if not all(math.isfinite(value) for value in values):
        raise RuntimeError('TTS returned invalid audio samples')
    pcm = array('h', (int(max(-1, min(1, value)) * 32767) for value in values))
    if sys.byteorder != 'little':
        pcm.byteswap()
    destination = Path(settings.output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=destination.parent, suffix='.wav', delete=False) as handle:
            temporary = Path(handle.name)
        with wave.open(str(temporary), 'wb') as stream:
            stream.setnchannels(1)
            stream.setsampwidth(2)
            stream.setframerate(rate)
            stream.writeframes(pcm.tobytes())
        os.replace(temporary, destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    LOGGER.info('Digest saved: %s; %d words; %.1f audio seconds', destination, len(script.split()), len(samples) / rate)
    if play:
        try:
            if player is None:
                import sounddevice as sd
                sd.play(samples, rate, device=voice.output_device)
                sd.wait()
            else:
                player(samples, rate)
        except Exception as exc:
            raise RuntimeError(f'Digest saved to {destination}; playback failed (check output device)') from exc
    return destination
