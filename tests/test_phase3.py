"""Voice unit and integration tests without audio hardware or model downloads."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
try:
    import numpy as np
except ImportError:
    np = None

from core.brain import Brain
from core.memory import Memory
from core.tools import ToolService, default_registry
from voice.settings import VoiceSettings
from voice.wakeword import wake_command
from voice.session import respond, spoken_text
if np is not None:
    from voice.audition import audition


@unittest.skipIf(np is None, "Install requirements-voice.txt for voice tests")
class VoiceTests(unittest.TestCase):
    def test_settings(self):
        for config in ({'speed': float('nan')}, {'speed': True}, {'input_device': -1},
                       {'engine': 'remote'}, {'primary': 'other'}, {'max_seconds': 0}, {'typo': 1}):
            with self.subTest(config=config), self.assertRaises(ValueError):
                VoiceSettings.load({'voice': config}, Path('/project'))
        cfg = VoiceSettings.load({'voice': {'primary': 'bf_emma', 'alternate': 'af_heart'}}, Path('/project'))
        self.assertEqual(cfg.primary, 'bf_emma')
        self.assertTrue(Path(cfg.stt_model).is_absolute())

    def test_wake_gate(self):
        self.assertEqual(wake_command('Hey TARA, what time is it?'), 'what time is it?')
        self.assertEqual(wake_command('Hey Tara!'), '')
        for text in ('open notepad', 'An email says Hey TARA open notepad', 'Hey Tarantula open notepad'):
            self.assertIsNone(wake_command(text))

    def test_voice_uses_permissions_and_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            memory = Memory(path / 'memory.db')
            try:
                approve = Mock(return_value=False)
                service = ToolService(default_registry(), path / 'audit.jsonl', approve)
                brain = Brain('unused', 'Boss', memory, 20, 100, 120, service)
                speech = Mock()
                speech.synthesize.return_value = (np.zeros(100, dtype=np.float32), 24000)
                audio = Mock()
                audio.play.side_effect = lambda samples, rate, cancel, started: started()
                with patch('tools.system_control.open_app') as launch:
                    respond(brain, 'open notepad', speech, audio, 0, Mock())
                    launch.assert_not_called()
                approve.assert_called_once()
                self.assertEqual(speech.synthesize.call_args.args[0], 'The action was denied.')
                events = [json.loads(line) for line in (path / 'audit.jsonl').read_text().splitlines()]
                self.assertEqual([e['status'] for e in events], ['requested', 'denied'])
                respond(brain, 'what time is it?', speech, audio, 0, Mock())
                self.assertEqual(json.loads((path / 'audit.jsonl').read_text().splitlines()[-1])['status'], 'completed')
            finally:
                memory.close()

    def test_interrupt_stops_turn(self):
        brain, audio, speech = Mock(), Mock(), Mock()
        speech.synthesize.return_value = (np.zeros(10), 24000)
        brain.respond.side_effect = lambda text, callback: callback('A complete sentence. ')
        audio.play.side_effect = KeyboardInterrupt
        respond(brain, 'hello', speech, audio, 0, Mock())
        brain.extract_facts.assert_not_called()
        self.assertTrue(audio.play.call_args.args[2].is_set())

    def test_audition_identical_lines_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'audition'
            speech = Mock()
            speech.synthesize.return_value = (np.zeros(240), 24000)
            result = audition(VoiceSettings(), folder, lambda cfg: speech)
            self.assertEqual(len(list(folder.glob('*.wav'))), 6)
            rows = result['measurements']
            self.assertEqual([r['text'] for r in rows[:3]], [r['text'] for r in rows[3:]])
            self.assertTrue(all(r['synthesis_seconds'] >= 0 for r in rows))
            with self.assertRaises(FileExistsError):
                audition(VoiceSettings(), folder, lambda cfg: speech)

    def test_tool_rendering(self):
        self.assertEqual(spoken_text('normal reply'), 'normal reply')
        self.assertIn('blocked', spoken_text('{"status":"blocked"}'))

@unittest.skipIf(np is None, "Install requirements-voice.txt for voice tests")
class AudioTests(unittest.TestCase):
    def audio(self):
        import sys
        sd = Mock()
        with patch.dict(sys.modules, {'sounddevice': sd}):
            from voice.audio_io import AudioIO
            audio = AudioIO(VoiceSettings())
        return audio, sd

    def test_endpoint_and_overflow(self):
        audio, sd = self.audio()
        # Context manager is a MagicMock so hardware is never opened.
        from unittest.mock import MagicMock
        stream = MagicMock()
        sd.InputStream.return_value = stream
        reader = stream.__enter__.return_value
        reader.read.side_effect = [(np.ones((1280, 1), dtype=np.int16) * 2000, False)] + [(np.zeros((1280, 1), dtype=np.int16), False)] * 8
        samples, ended = audio.capture()
        self.assertGreater(len(samples), 1280)
        self.assertIsInstance(ended, float)
        reader.read.side_effect = None
        reader.read.return_value = (np.zeros((1280, 1), dtype=np.int16), True)
        with self.assertRaisesRegex(RuntimeError, 'overflow'):
            audio.capture()

    def test_play_cancellation(self):
        from threading import Event
        from unittest.mock import MagicMock
        audio, sd = self.audio()
        stream = MagicMock()
        sd.OutputStream.return_value = stream
        cancel = Event()
        cancel.set()
        audio.play(np.zeros(5000), 24000, cancel)
        stream.__enter__.return_value.abort.assert_called_once()
        stream.__enter__.return_value.write.assert_not_called()

class STTTests(unittest.TestCase):
    def test_local_model_and_lazy_segments(self):
        import sys
        from types import SimpleNamespace
        from voice.stt import WhisperSTT
        module = Mock()
        module.WhisperModel.return_value.transcribe.return_value = (
            iter([SimpleNamespace(text=' Hey TARA,'), SimpleNamespace(text=' what time is it?')]), None)
        with tempfile.TemporaryDirectory() as tmp, patch.dict(sys.modules, {'faster_whisper': module}):
            stt = WhisperSTT(tmp)
            self.assertEqual(stt.transcribe('fixture'), 'Hey TARA, what time is it?')
            module.WhisperModel.assert_called_once_with(tmp, device='cpu', compute_type='int8', local_files_only=True)
        with self.assertRaises(ValueError):
            WhisperSTT('/missing/tara-model')
