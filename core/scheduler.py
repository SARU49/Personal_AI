"""Persistent one-shot tasks; APScheduler drives bounded, restart-safe polling."""
from __future__ import annotations

from contextlib import contextmanager
import logging
import math
import sqlite3
import threading
import time
import uuid
from collections.abc import Callable
from pathlib import Path

LOGGER = logging.getLogger(__name__)
KINDS = ('reminder', 'timer', 'alarm', 'todo', 'note')


class TaskStore:
    """Separate versioned database; no migration of the conversation database."""

    def __init__(self, path: Path):
        self.lock = threading.RLock()
        self.path = path.resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # One running TARA process owns delivery for this database.
        with self.connect() as db:
            version = db.execute('PRAGMA user_version').fetchone()[0]
            if version == 0:
                if db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchone():
                    raise ValueError('Refusing unversioned task database')
                db.execute('CREATE TABLE tasks (id TEXT PRIMARY KEY, kind TEXT NOT NULL, text TEXT NOT NULL, due REAL, state TEXT NOT NULL, created REAL NOT NULL)')
                db.execute('CREATE INDEX pending_due ON tasks(state, due)')
                db.execute('PRAGMA user_version = 1')
            elif version != 1:
                raise ValueError(f'Unsupported task schema version {version}')

    @contextmanager
    def connect(self):
        """Use a fresh connection per operation, safe across scheduler threads."""
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def create(self, kind: str, text: str, due: float | None = None) -> dict:
        """Persist before acknowledging; due times are absolute UTC epoch seconds."""
        if kind not in KINDS or not isinstance(text, str) or not 1 <= len(text.strip()) <= 2000:
            raise ValueError('Invalid task kind or text (1–2000 characters)')
        if kind in KINDS[:3]:
            if due is None or not math.isfinite(due) or due <= time.time():
                raise ValueError('A future due time is required')
        elif due is not None:
            raise ValueError('Notes and to-dos do not have a due time')
        task = dict(id=uuid.uuid4().hex, kind=kind, text=text.strip(), due=due,
                    state='pending', created=time.time())
        with self.connect() as db:
            db.execute('INSERT INTO tasks VALUES (:id,:kind,:text,:due,:state,:created)', task)
        return task

    def list(self, kind: str = '') -> dict:
        """Return up to 500 newest records, including completed tasks."""
        if kind and kind not in KINDS:
            raise ValueError('Unknown task kind')
        with self.connect() as db:
            rows = db.execute('SELECT * FROM tasks WHERE (? = \'\' OR kind = ?) ORDER BY created DESC LIMIT 500', (kind, kind)).fetchall()
        return {'tasks': [dict(row) for row in rows]}

    def change(self, task_id: str, state: str) -> dict:
        """Cancel any pending item or mark a to-do complete; retain audit history."""
        if state not in ('completed', 'cancelled'):
            raise ValueError('Invalid task state')
        with self.lock, self.connect() as db:
            cursor = db.execute("UPDATE tasks SET state=? WHERE id=? AND state='pending' AND (?='cancelled' OR kind='todo')", (state, task_id, state))
            if cursor.rowcount != 1:
                raise ValueError('No matching pending task')
        return {'id': task_id, 'state': state}

    def backup(self, destination: Path) -> None:
        """Create a consistent SQLite backup without overwriting files."""
        with destination.open('xb'):
            pass
        try:
            with self.connect() as source:
                target = sqlite3.connect(destination)
                try:
                    source.backup(target)
                finally:
                    target.close()
        except Exception:
            destination.unlink(missing_ok=True)
            raise


class TaskScheduler:
    """Retry failed deliveries; a crash after speech may cause a duplicate on restart."""

    def __init__(self, store: TaskStore, audit: Callable[[dict], None], notify: Callable[[str], None], interval: float = 1):
        self.store, self.audit, self.notify, self.interval = store, audit, notify, interval
        self.runner = None
        self.owner = None

    def poll(self) -> None:
        """Deliver at most 50 overdue tasks, oldest first; never execute saved text."""
        with self.store.lock:
            with self.store.connect() as db:
                rows = db.execute("SELECT * FROM tasks WHERE state='pending' AND due<=? ORDER BY due LIMIT 50", (time.time(),)).fetchall()
            for row in rows:
                event = {'tool': 'task_notification', 'id': row['id'], 'kind': row['kind']}
                try:
                    self.audit({**event, 'status': 'requested'})
                    self.notify(f"{row['kind'].capitalize()}: {row['text']}")
                    self.audit({**event, 'status': 'delivered'})
                    with self.store.connect() as db:
                        db.execute("UPDATE tasks SET state='delivered' WHERE id=? AND state='pending'", (row['id'],))
                except Exception:
                    LOGGER.exception('Task notification failed; retained for retry: %s', row['id'])

    def start(self) -> None:
        """Start one background worker; persisted rows are the authoritative schedule."""
        from apscheduler.schedulers.background import BackgroundScheduler
        from tools.system_control import lock_instance
        if self.runner is not None:
            raise RuntimeError('Scheduler already started')
        self.owner = lock_instance(self.store.path.with_suffix('.lock'))
        self.runner = BackgroundScheduler(timezone='UTC', daemon=True)
        self.runner.add_job(self.poll, 'interval', seconds=self.interval, max_instances=1, coalesce=True)
        self.runner.start()

    def stop(self) -> None:
        """Finish in-flight delivery before releasing application resources."""
        if self.runner:
            try:
                self.runner.shutdown(wait=True)
            finally:
                if self.owner:
                    self.owner.close()
                    self.owner = None
                self.runner = None
