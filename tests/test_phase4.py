"""Persistent task, permission, scheduler, and voice boundary acceptance tests."""
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from core.brain import Brain
from core.memory import Memory
from core.permissions import Source
from core.scheduler import TaskScheduler, TaskStore
from core.tools import ToolService, default_registry, route_intent
from tools.reminders import register_tasks, task_settings


class TasksTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.store = TaskStore(self.root / 'tasks.db')
        self.tools = ToolService(default_registry(), self.root / 'audit.jsonl', Mock(return_value=False))
        register_tasks(self.tools.registry, self.store)

    def command(self, text, source=Source()):
        return self.tools.execute(*route_intent(text), source=source)

    def overdue(self, task):
        with self.store.connect() as db:
            db.execute('UPDATE tasks SET due=? WHERE id=?', (time.time() - 1, task['id']))

    def test_reminder_restart_and_delivery(self):
        result = self.command('remind me in 2 minutes to drink water')
        task = result['result']
        self.assertAlmostEqual(task['due'] - time.time(), 120, delta=1)
        self.overdue(task)
        reopened = TaskStore(self.store.path)
        speech = Mock()
        scheduler = TaskScheduler(reopened, self.tools._audit, speech)
        scheduler.poll()
        scheduler.poll()
        speech.assert_called_once_with('Reminder: drink water')
        self.assertEqual(reopened.list()['tasks'][0]['state'], 'delivered')

    def test_todos_notes_timers_alarm_and_cancel(self):
        todo = self.command('add todo Buy Milk')['result']
        self.assertEqual(todo['text'], 'Buy Milk')
        self.assertEqual(self.command('complete todo ' + todo['id'])['status'], 'completed')
        self.assertEqual(self.command('write note My Private Note')['result']['text'], 'My Private Note')
        self.assertEqual(len(self.command('list notes')['result']['tasks']), 1)
        timer = self.command('set a timer for two minutes')['result']
        self.assertEqual(self.command('cancel task ' + timer['id'])['status'], 'denied')
        self.tools.confirm.return_value = True
        self.assertEqual(self.command('cancel task ' + timer['id'])['status'], 'completed')
        self.assertEqual(self.command('set an alarm at 2099-01-01T07:00:00+05:30')['status'], 'completed')
        self.assertEqual(self.command('set an alarm at 2099-01-01T07:00:00')['status'], 'error')

    def test_untrusted_commands_require_confirmation(self):
        for origin in ('email', 'web page'):
            self.assertEqual(self.command('remind me in 2 minutes to drink water', Source(origin, True))['status'], 'denied')
        self.assertEqual(self.store.list()['tasks'], [])

    def test_validation(self):
        for seconds in ('0', '-1', 'nan', '31536001'):
            self.assertEqual(self.tools.execute('schedule_task', {'kind': 'timer', 'text': 'test', 'seconds': seconds})['status'], 'error')
        self.assertEqual(self.command('note ' + 'a' * 2001)['status'], 'error')
        self.assertEqual(self.tools.execute('add_todo', {'text': 123})['status'], 'error')
        for settings in ({'poll_seconds': True}, {'poll_seconds': float('nan')}, {'database_path': ''}):
            with self.assertRaises(ValueError):
                task_settings({'tasks': settings}, self.root)

    def test_delivery_failure_retries_and_audit_failure_blocks(self):
        task = self.command('set timer for 1 second')['result']
        self.overdue(task)
        notify = Mock(side_effect=RuntimeError('speaker unavailable'))
        scheduler = TaskScheduler(self.store, self.tools._audit, notify)
        with self.assertLogs('core.scheduler', 'ERROR'):
            scheduler.poll()
        self.assertEqual(self.store.list()['tasks'][0]['state'], 'pending')
        scheduler.audit = Mock(side_effect=OSError('disk full'))
        notify.reset_mock()
        with self.assertLogs('core.scheduler', 'ERROR'):
            scheduler.poll()
        notify.assert_not_called()
        scheduler.audit = self.tools._audit
        notify.side_effect = None
        scheduler.poll()
        self.assertEqual(self.store.list()['tasks'][0]['state'], 'delivered')

    def test_backup_and_unknown_schema(self):
        self.command('note Backup Me')
        backup = self.root / 'backup.db'
        self.store.backup(backup)
        self.assertEqual(TaskStore(backup).list(), self.store.list())
        with self.assertRaises(FileExistsError):
            self.store.backup(backup)
        with self.store.connect() as db:
            db.execute('PRAGMA user_version=99')
        with self.assertRaises(ValueError):
            TaskStore(self.store.path)

    def test_brain_routes_without_ollama(self):
        memory = Memory(self.root / 'memory.db')
        self.addCleanup(memory.close)
        brain = Brain('unused', 'Boss', memory, 20, 100, 1, self.tools)
        with patch.object(brain, '_request', side_effect=AssertionError('must stay local')):
            output = []
            brain.respond('remind me in 2 minutes to drink water', output.append)
            brain.extract_facts('remind me in 2 minutes to drink water')
        self.assertEqual(json.loads(output[0])['status'], 'completed')

    def test_real_background_worker(self):
        task = self.command('set timer for 1 second')['result']
        self.overdue(task)
        from threading import Event
        done = Event()
        scheduler = TaskScheduler(self.store, self.tools._audit, lambda text: done.set(), .1)
        scheduler.start()
        try:
            self.assertTrue(done.wait(3))
        finally:
            scheduler.stop()

    def test_voice_session_speaks_due_notification(self):
        import sys
        from types import SimpleNamespace
        from voice.session import run_voice
        from voice.settings import VoiceSettings
        speech, audio, stt = Mock(), Mock(), Mock()
        speech.synthesize.return_value = ([0.0], 24000)
        audio.capture.side_effect = KeyboardInterrupt
        task = self.command('remind me in 2 minutes to drink water')['result']
        self.overdue(task)
        scheduler = TaskScheduler(self.store, self.tools._audit, Mock())
        # Synchronous poll at startup exercises the actual voice notification callback.
        scheduler.start = scheduler.poll
        with patch.dict(sys.modules, {
            'voice.audio_io': SimpleNamespace(AudioIO=lambda settings: audio),
            'voice.tts': SimpleNamespace(Speech=lambda settings: speech),
            'voice.stt': SimpleNamespace(WhisperSTT=lambda path: stt),
        }):
            run_voice(Mock(), VoiceSettings(), scheduler)
        speech.synthesize.assert_called_once_with('Reminder: drink water')
        audio.play.assert_called_once()
        self.assertEqual(self.store.list()['tasks'][0]['state'], 'delivered')

    def test_only_one_scheduler_per_database(self):
        first = TaskScheduler(self.store, Mock(), Mock(), 60)
        second = TaskScheduler(self.store, Mock(), Mock(), 60)
        first.start()
        try:
            with self.assertRaisesRegex(RuntimeError, 'Another TARA'):
                second.start()
        finally:
            first.stop()
        second.start()
        second.stop()

    def test_microphone_discards_notification_audio(self):
        import sys
        try:
            import numpy as np
        except ImportError:
            self.skipTest('Install requirements-voice.txt for audio tests')
        from unittest.mock import MagicMock
        from voice.settings import VoiceSettings
        with patch.dict(sys.modules, {'sounddevice': Mock()}):
            from voice.audio_io import AudioIO
            audio = AudioIO(VoiceSettings())
        context = MagicMock()
        audio.sd.InputStream.return_value = context
        audio.output_until = time.monotonic() + 60
        reads = 0
        def read(count):
            nonlocal reads
            reads += 1
            if reads == 1:
                return np.ones((1280, 1), dtype=np.int16) * 2000, False
            audio.output_until = 0
            if reads == 2:
                return np.ones((1280, 1), dtype=np.int16) * 3000, False
            return np.zeros((1280, 1), dtype=np.int16), False
        context.__enter__.return_value.read.side_effect = read
        samples, _ = audio.capture()
        self.assertAlmostEqual(float(samples[0]), 3000 / 32768)
