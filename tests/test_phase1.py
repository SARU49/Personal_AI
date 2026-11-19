"""Phase 1 integration checks using a local stand-in for Ollama."""

import json
import sqlite3
import tempfile
import threading
import unittest
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from core.brain import Brain, BrainError
from core.memory import Memory
from main import chat_settings


class FakeOllama(BaseHTTPRequestHandler):
    requests = []
    incomplete = False
    invalid_facts = False
    redirect = False

    def log_message(self, *args):
        pass

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        type(self).requests.append(request)
        if self.redirect:
            self.send_response(302)
            self.send_header('Location', '/redirected')
            self.end_headers()
            return
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        if request['stream']:
            for chunk in (dict(message=dict(content='Hello '), done=False),
                          dict(message=dict(content='there.'), done=not self.incomplete)):
                self.wfile.write((json.dumps(chunk) + '\n').encode())
                self.wfile.flush()
        else:
            facts = 'invalid' if self.invalid_facts else json.dumps({'facts': ['The user is named Sam.', 'The user likes tea.']})
            self.wfile.write(json.dumps({'message': {'content': facts}}).encode())


class ChatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), FakeOllama)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def setUp(self):
        FakeOllama.requests = []
        FakeOllama.incomplete = False
        FakeOllama.invalid_facts = False
        FakeOllama.redirect = False
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / 'memory.db'
        self.memory = Memory(self.path)
        self.url = patch('core.brain.OLLAMA_CHAT_URL', f'http://127.0.0.1:{self.server.server_port}/api/chat')
        self.url.start()

    def tearDown(self):
        self.url.stop()
        self.memory.close()
        self.temp.cleanup()

    def brain(self):
        return Brain('test-model', 'Boss', self.memory, 2, 100, 5)

    def test_stream_restart_recall_and_history_window(self):
        tokens = []
        latency = self.brain().respond('My name is Sam and I like tea.', tokens.append)
        self.assertEqual(tokens, ['Hello ', 'there.'])
        self.assertGreaterEqual(latency, 0)
        self.brain().extract_facts('My name is Sam and I like tea.')
        self.memory.save_turn('Another question', 'Another answer')
        self.memory.close()
        self.memory = Memory(self.path)
        self.brain().respond('What do you remember?', lambda _: None)
        messages = FakeOllama.requests[-1]['messages']
        self.assertIn('The user is named Sam.', messages[0]['content'])
        self.assertIn('The user likes tea.', messages[0]['content'])
        self.assertEqual([m['content'] for m in messages[1:]],
                         ['Another question', 'Another answer', 'What do you remember?'])
        self.assertEqual(self.memory.history(2)[-1]['content'], 'Hello there.')

    def test_redirects_are_not_followed(self):
        FakeOllama.redirect = True
        with self.assertRaisesRegex(BrainError, 'HTTP 302'):
            self.brain().respond('private message', lambda _: None)
        self.assertEqual(len(FakeOllama.requests), 1)
        self.assertEqual(self.memory.history(10), [])

    def test_incomplete_stream_is_not_saved(self):
        FakeOllama.incomplete = True
        with self.assertRaisesRegex(BrainError, 'incomplete'):
            self.brain().respond('hello', lambda _: None)
        self.assertEqual(self.memory.history(10), [])

    def test_invalid_extraction_keeps_completed_conversation(self):
        self.brain().respond('hello', lambda _: None)
        FakeOllama.invalid_facts = True
        with self.assertRaises(BrainError):
            self.brain().extract_facts('hello')
        self.assertEqual(len(self.memory.history(10)), 2)
        self.assertEqual(self.memory.facts(10), [])

    def test_export_backup_and_no_overwrite(self):
        self.memory.save_turn('hello', 'hi')
        self.memory.save_facts(['The user likes tea.'])
        export = self.path.parent / 'export.json'
        backup = self.path.parent / 'backup.db'
        self.memory.export(export)
        self.memory.backup(backup)
        data = json.loads(export.read_text(encoding='utf-8'))
        self.assertEqual(data['messages'][0]['content'], 'hello')
        self.assertEqual(data['facts'][0]['content'], 'The user likes tea.')
        with self.assertRaises(FileExistsError):
            self.memory.export(export)
        with self.assertRaises(FileExistsError):
            self.memory.backup(backup)
        restored = Memory(backup)
        try:
            self.assertEqual(restored.history(10), self.memory.history(10))
            self.assertEqual(restored.facts(10), self.memory.facts(10))
        finally:
            restored.close()

    def test_unknown_schema_rejected_without_modification(self):
        other = self.path.parent / 'other.db'
        with closing(sqlite3.connect(other)) as db:
            db.execute('PRAGMA user_version = 99')
        with self.assertRaisesRegex(ValueError, 'Unsupported'):
            Memory(other)
        with closing(sqlite3.connect(other)) as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 99)

    def test_settings_validate_context(self):
        with self.assertRaises(ValueError):
            chat_settings({'chat': {'history_messages': 3}})
        with self.assertRaises(ValueError):
            chat_settings({'chat': {'timeout_seconds': True}})


if __name__ == '__main__':
    unittest.main()
