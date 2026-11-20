"""Bounded 16 kHz microphone capture and cancellable speaker output."""
import time
from collections import deque
import numpy as np

RATE = 16000
FRAME = 1280  # openWakeWord's 80 ms frame


class AudioIO:
    def __init__(self, settings):
        import sounddevice as sd
        self.sd, self.settings = sd, settings
        self.output_until = 0.0
        sd.check_input_settings(device=settings.input_device, channels=1, samplerate=RATE, dtype='int16')
        sd.check_output_settings(device=settings.output_device, channels=1, samplerate=24000, dtype='float32')

    def capture(self, wake=None, on_wake=lambda elapsed: None):
        """Return speech and last voiced-frame time; silence never triggers STT."""
        cfg = self.settings
        frames, pre = [], deque(maxlen=5)
        active = False
        silent = 0.0
        last_voice = None
        waiting_since = time.perf_counter()
        with self.sd.InputStream(samplerate=RATE, blocksize=FRAME, channels=1, dtype='int16',
                                 device=cfg.input_device) as stream:
            while True:
                pcm, overflow = stream.read(FRAME)
                if overflow:
                    raise RuntimeError('Microphone overflow; reduce system load')
                if time.monotonic() < self.output_until:
                    frames.clear()
                    pre.clear()
                    active, silent, last_voice = False, 0.0, None
                    waiting_since = time.perf_counter()
                    continue
                pcm = pcm[:, 0].copy()
                stamp = time.perf_counter()
                if wake is not None:
                    if wake.detected(pcm):
                        on_wake(time.perf_counter() - stamp)
                        wake.reset()
                        wake = None
                        pre.clear()
                        waiting_since = time.perf_counter()
                    continue
                if not active and time.perf_counter() - waiting_since > cfg.max_seconds:
                    raise TimeoutError('No command heard; returning to wake listening')
                level = float(np.sqrt(np.mean((pcm.astype(np.float32) / 32768) ** 2)))
                pre.append(pcm)
                if level >= cfg.rms_threshold:
                    last_voice, silent = stamp, 0.0
                    if not active:
                        active = True
                        frames.extend(list(pre)[:-1])
                elif active:
                    silent += FRAME / RATE
                if active:
                    frames.append(pcm)
                    if silent >= cfg.silence_seconds or len(frames) * FRAME / RATE >= cfg.max_seconds:
                        return np.concatenate(frames).astype(np.float32) / 32768, last_voice

    def play(self, samples, rate, cancel, on_start=lambda: None):
        """Write short blocks; stop requests take effect within one output block."""
        self.output_until = time.monotonic() + len(samples) / rate + 0.5
        try:
            with self.sd.OutputStream(samplerate=rate, channels=1, dtype='float32',
                                      device=self.settings.output_device) as stream:
                started = False
                for offset in range(0, len(samples), max(1, rate // 50)):
                    if cancel.is_set():
                        stream.abort()
                        return
                    if not started:
                        on_start()
                        started = True
                    stream.write(np.asarray(samples[offset:offset + rate // 50], dtype=np.float32).reshape(-1, 1))
        finally:
            self.output_until = time.monotonic() + 0.5
