"""Validated digest configuration, independent of optional audio packages."""
from dataclasses import dataclass, field
from datetime import time
from pathlib import Path
from zoneinfo import ZoneInfo


@dataclass
class DigestSettings:
    sources: list[str] = field(default_factory=lambda: ['weather', 'rss', 'calendar', 'gmail'])
    feeds: list[str] = field(default_factory=list)
    city: str = ''
    calendar_id: str = 'primary'
    schedule_time: str = '07:30'
    timezone: str = 'UTC'
    schedule_enabled: bool = False
    target_seconds: int = 120
    words_per_minute: int = 135
    output_path: str = 'data/digest.wav'
    timeout_seconds: int = 5
    max_items: int = 5

    @classmethod
    def load(cls, config: dict, root: Path) -> 'DigestSettings':
        raw = config.get('digest', {})
        if not isinstance(raw, dict) or set(raw) - cls.__dataclass_fields__.keys():
            raise ValueError('digest must contain only documented settings')
        obj = cls(**raw)
        if not isinstance(obj.sources, list) or any(s not in ('weather', 'rss', 'calendar', 'gmail') for s in obj.sources):
            raise ValueError('Invalid digest.sources')
        if not isinstance(obj.feeds, list) or len(obj.feeds) > 10 or any(not isinstance(f, str) or not f.startswith('https://') for f in obj.feeds):
            raise ValueError('digest.feeds must contain at most ten HTTPS URLs')
        for key in ('city', 'calendar_id', 'schedule_time', 'timezone', 'output_path'):
            if not isinstance(getattr(obj, key), str):
                raise ValueError(f'Invalid digest.{key}')
        if not obj.calendar_id.strip() or not obj.output_path.strip() or Path(obj.output_path).suffix.lower() != '.wav':
            raise ValueError('digest needs a calendar_id and WAV output_path')
        if type(obj.schedule_enabled) is not bool:
            raise ValueError('digest.schedule_enabled must be boolean')
        try:
            if len(obj.schedule_time) != 5:
                raise ValueError()
            time.fromisoformat(obj.schedule_time)
            ZoneInfo(obj.timezone)
        except (ValueError, KeyError) as exc:
            raise ValueError('Invalid digest schedule time or timezone') from exc
        for key, low, high in [('target_seconds', 30, 600), ('words_per_minute', 80, 220), ('timeout_seconds', 1, 30), ('max_items', 1, 10)]:
            value = getattr(obj, key)
            if type(value) is not int or not low <= value <= high:
                raise ValueError(f'Invalid digest.{key}: expected {low}..{high}')
        obj.output_path = (root / obj.output_path).as_posix()
        return obj
