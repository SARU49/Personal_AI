"""Strict task commands and permission declarations, independent of the LLM."""
from __future__ import annotations

import re
import time
from datetime import datetime
from pathlib import Path
from core.permissions import Permission
from core.scheduler import TaskStore


def task_settings(config: dict, root: Path) -> tuple[Path, float]:
    """Validate all Phase 4 configuration in config.yaml."""
    settings = config.get('tasks', {})
    if not isinstance(settings, dict):
        raise ValueError('tasks must be a mapping')
    path, interval = settings.get('database_path', 'data/tasks.db'), settings.get('poll_seconds', 1)
    if not isinstance(path, str) or not path.strip():
        raise ValueError('tasks.database_path must be a path')
    if type(interval) not in (int, float) or not .1 <= interval <= 60:
        raise ValueError('tasks.poll_seconds must be between 0.1 and 60')
    return root / path, float(interval)


def register_tasks(registry, store: TaskStore) -> None:
    """Local creation/read/completion are SAFE; cancellation requires confirmation."""
    def register(name, function, properties, required, permission=Permission.SAFE):
        registry.register(name, name.replace('_', ' '), permission, {
            'type': 'object', 'properties': {k: {'type': 'string'} for k in properties},
            'required': required, 'additionalProperties': False})(function)

    def schedule(kind: str, text: str, seconds: str = '', at: str = '') -> dict:
        if bool(seconds) == bool(at):
            raise ValueError('Supply exactly one of seconds or at')
        if seconds:
            if not re.fullmatch(r'\d{1,9}', seconds) or not 1 <= int(seconds) <= 31536000:
                raise ValueError('Duration must be 1 second to 365 days')
            due = time.time() + int(seconds)
        else:
            stamp = datetime.fromisoformat(at)
            if stamp.tzinfo is None or stamp.utcoffset() is None:
                raise ValueError('Alarm needs an explicit UTC offset, e.g. 2026-11-20T07:00:00+05:30')
            due = stamp.timestamp()
        if kind not in ('reminder', 'timer', 'alarm'):
            raise ValueError('Invalid scheduled kind')
        return store.create(kind, text, due)

    register('schedule_task', schedule, ['kind', 'text', 'seconds', 'at'], ['kind', 'text'])
    register('add_todo', lambda text: store.create('todo', text), ['text'], ['text'])
    register('write_note', lambda text: store.create('note', text), ['text'], ['text'])
    register('list_tasks', store.list, ['kind'], [])
    register('complete_todo', lambda task_id: store.change(task_id, 'completed'), ['task_id'], ['task_id'])
    register('cancel_task', lambda task_id: store.change(task_id, 'cancelled'), ['task_id'], ['task_id'], Permission.CONFIRM)


def route_task(text: str) -> tuple[str, dict] | None:
    """Full-message grammar preserves original user text and rejects ambiguous dates."""
    value = re.sub(r'^please\s+', '', text.strip(), flags=re.I)
    duration = r'(\d{1,9}|one|two|three|five|ten) (seconds?|minutes?|hours?|days?)'
    match = re.fullmatch(r'remind me in ' + duration + r' to (.+)', value, re.I)
    timer = re.fullmatch(r'(?:set|start) (?:a )?timer (?:for )?' + duration + r'[.!?]?', value, re.I)
    if match or timer:
        found = match or timer
        amount = found[1].lower()
        number = int(amount) if amount.isdigit() else {'one': 1, 'two': 2, 'three': 3, 'five': 5, 'ten': 10}[amount]
        seconds = number * {'second': 1, 'minute': 60, 'hour': 3600, 'day': 86400}[found[2].lower().rstrip('s')]
        return 'schedule_task', {'kind': 'reminder' if match else 'timer', 'text': match[3] if match else 'Your timer is up.', 'seconds': str(seconds)}
    match = re.fullmatch(r'set (?:an )?alarm at (\S+)(?: to (.+))?', value, re.I)
    if match:
        return 'schedule_task', {'kind': 'alarm', 'at': match[1], 'text': match[2] or 'Your alarm is due.'}
    for pattern, tool in ((r'add (?:a )?to-?do (.+)', 'add_todo'), (r'(?:write (?:a )?note|note) (.+)', 'write_note')):
        match = re.fullmatch(pattern, value, re.I)
        if match:
            return tool, {'text': match[1]}
    match = re.fullmatch(r'(?:list|show) (tasks|reminders|timers|alarms|todos|to-dos|notes)', value.rstrip('.!?'), re.I)
    if match:
        return 'list_tasks', {'kind': {'tasks': '', 'to-dos': 'todo'}.get(match[1].lower(), match[1].lower().rstrip('s'))}
    match = re.fullmatch(r'(complete todo|cancel task) ([0-9a-f]{32})', value, re.I)
    if match:
        return ('complete_todo' if match[1].lower() == 'complete todo' else 'cancel_task'), {'task_id': match[2].lower()}
    return None
