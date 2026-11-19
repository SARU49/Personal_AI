"""Voice orchestration through the existing Brain and permission boundary."""
from contextlib import nullcontext
import json
import re
import time
from threading import Event, RLock
from core.brain import BrainError
from voice.wakeword import wake_command


def spoken_text(text: str) -> str:
    """Render backend tool results without passing them through an LLM."""
    try:
        result = json.loads(text)
    except (ValueError, TypeError):
        return text
    if not isinstance(result, dict) or 'status' not in result:
        return text
    if result['status'] != 'completed':
        return f"The action was {result['status']}."
    return json.dumps(result.get('result'), ensure_ascii=False)


def respond(brain, text, speech, audio, ended, report=print, speech_lock=None):
    """Speak bounded chunks as tokens arrive; cancellation propagates to Brain."""
    pending = ''
    first = True
    cancel = Event()

    def say(chunk):
        nonlocal first
        with speech_lock if speech_lock is not None else nullcontext():
            samples, rate = speech.synthesize(spoken_text(chunk))
            def started():
                nonlocal first
                if first:
                    report(json.dumps({'speech_start_seconds': time.perf_counter() - ended,
                                       'target_seconds': 3, 'includes_endpointing': True}))
                    first = False
            audio.play(samples, rate, cancel, started)

    def token(value):
        nonlocal pending
        print(value, end='', flush=True)
        pending += value
        # Tool JSON is spoken only as a complete result.
        if not pending.lstrip().startswith('{') and (re.search(r'[.!?]\s$', pending) or len(pending) >= 240):
            chunk, pending = pending, ''
            say(chunk)
    try:
        latency = brain.respond(text, token)
        if pending.strip():
            say(pending)
        report(json.dumps({'first_token_seconds': latency, 'target_seconds': 2}))
    except KeyboardInterrupt:
        cancel.set()
        report('Speech stopped. Return to wake listening.')
        return
    try:
        brain.extract_facts(text)
    except BrainError as exc:
        report(f'Memory extraction failed; completed turn remains saved: {exc}')


def run_voice(brain, settings, scheduler=None):
    """Continuously accept wake-prefixed direct speech; never use speech as approval."""
    from voice.audio_io import AudioIO
    from voice.stt import WhisperSTT
    from voice.tts import Speech
    from voice.wakeword import WakeWord
    stt, speech, audio = WhisperSTT(settings.stt_model), Speech(settings), AudioIO(settings)
    wake = WakeWord(settings.wake_model, settings.wake_threshold) if settings.wake_model else None
    print('Local voice ready. Say Hey TARA followed by a command. Ctrl+C stops speech; Ctrl+C while listening exits.')
    if wake is None:
        print('Whisper phrase gate active: detection waits for end of utterance; custom openWakeWord is faster.')
    speech_lock = RLock()
    def notify(text):
        with speech_lock:
            print(f'\nTARA: {text}', flush=True)
            samples, rate = speech.synthesize(text)
            audio.play(samples, rate, Event())
    if scheduler:
        scheduler.notify = notify
        scheduler.start()
    armed = False
    try:
        while True:
            print('Listening for command.' if armed else 'Waiting for Hey TARA.')
            try:
                captured, ended = audio.capture(wake if not armed else None,
                    lambda elapsed: print(json.dumps({'wake_frame_processing_seconds': elapsed, 'target_seconds': .5})))
            except TimeoutError:
                armed = False
                continue
            text = stt.transcribe(captured)
            print(f'\nRecognized: {text}')
            command = text if wake or armed else wake_command(text)
            if wake is None and not armed and command is not None:
                print(json.dumps({'phrase_gate_after_speech_seconds': time.perf_counter() - ended,
                                  'note': 'Not a wake-word detection latency measurement'}))
            if command is None:
                continue
            if not command:
                armed = True
                continue
            armed = False
            command = wake_command(command) if wake_command(command) is not None else command
            try:
                respond(brain, command, speech, audio, ended, speech_lock=speech_lock)
            except BrainError as exc:
                print(f'Voice response failed: {exc}')
    except KeyboardInterrupt:
        print('\nVoice stopped.')

    finally:
        if scheduler:
            scheduler.stop()
