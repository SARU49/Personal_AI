"""Read-only, bounded source adapters. Remote text is always untrusted data."""
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import json
import os
from urllib.parse import urlencode, quote, urlsplit
from urllib.request import Request, HTTPRedirectHandler, build_opener

from core.permissions import Source


@dataclass(frozen=True)
class Item:
    text: str
    source: Source


@dataclass
class FetchResult:
    source: str
    items: list[Item] = field(default_factory=list)
    status: str = 'empty'  # ok, empty, unavailable, error


class NoRedirect(HTTPRedirectHandler):
    """Do not forward bearer tokens or follow source-controlled redirects."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("Source redirects are not followed")


def read_url(url: str, timeout: int, token: str = '') -> bytes:
    """GET only, HTTPS only; cap response size and never log credentials/content."""
    if urlsplit(url).scheme != 'https':
        raise ValueError('Sources require HTTPS')
    headers = {'User-Agent': 'TARA-digest/1.0'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    with build_opener(NoRedirect()).open(Request(url, headers=headers), timeout=timeout) as response:
        if urlsplit(response.url).scheme != 'https':
            raise ValueError('Insecure redirect')
        data = response.read(1_000_001)
    if len(data) > 1_000_000:
        raise ValueError('Source response too large')
    return data


def get_json(url: str, cfg, token: str = ''):
    return json.loads(read_url(url, cfg.timeout_seconds, token))


def result(name: str, texts: list[str]) -> FetchResult:
    items = [Item(t, Source(name, untrusted=True)) for t in texts if t]
    return FetchResult(name, items, 'ok' if items else 'empty')


def fetch_weather(cfg) -> FetchResult:
    """Open-Meteo current conditions; no API key required."""
    if not cfg.city.strip():
        return FetchResult('weather', status='unavailable')
    try:
        places = get_json('https://geocoding-api.open-meteo.com/v1/search?' + urlencode({'name': cfg.city, 'count': 1}), cfg).get('results', [])
        if not places:
            return FetchResult('weather', status='empty')
        place = places[0]
        current = get_json('https://api.open-meteo.com/v1/forecast?' + urlencode({'latitude': place['latitude'], 'longitude': place['longitude'], 'current': 'temperature_2m,apparent_temperature,precipitation'}), cfg)['current']
        return result('weather', [f"In {cfg.city}, it is {current['temperature_2m']} degrees Celsius, feels like {current['apparent_temperature']}, with {current['precipitation']} millimetres of precipitation."])
    except Exception:
        return FetchResult('weather', status='error')


def fetch_rss(cfg) -> FetchResult:
    """Fetch each feed independently; retain successes when another feed fails."""
    if not cfg.feeds:
        return FetchResult('rss', status='unavailable')
    texts, failures = [], 0
    for url in cfg.feeds:
        try:
            import feedparser
            feed = feedparser.parse(read_url(url, cfg.timeout_seconds))
            if feed.bozo and not feed.entries:
                raise ValueError('Invalid feed')
            texts.extend(str(e.get('title', '')) for e in feed.entries[:cfg.max_items])
        except Exception:
            failures += 1
    answer = result('rss', texts[:cfg.max_items])
    if failures:
        answer.status = 'error'  # partial items remain usable
    return answer


def fetch_calendar(cfg) -> FetchResult:
    """List upcoming events over 24 hours using an externally provisioned token."""
    token = os.getenv('GOOGLE_CALENDAR_ACCESS_TOKEN', '')
    if not token:
        return FetchResult('calendar', status='unavailable')
    try:
        now = datetime.now(timezone.utc)
        query = urlencode({'timeMin': now.isoformat(), 'timeMax': (now + timedelta(days=1)).isoformat(), 'singleEvents': 'true', 'orderBy': 'startTime', 'maxResults': cfg.max_items})
        data = get_json('https://www.googleapis.com/calendar/v3/calendars/' + quote(cfg.calendar_id, safe='') + '/events?' + query, cfg, token)
        return result('calendar', [f"{e.get('start', {}).get('dateTime', e.get('start', {}).get('date', 'Time unspecified'))}: {e.get('summary', 'Untitled event')}" for e in data.get('items', [])])
    except Exception:
        return FetchResult('calendar', status='error')


def fetch_gmail(cfg) -> FetchResult:
    """Read unread inbox subjects only; never mark read, fetch bodies, or act."""
    token = os.getenv('GMAIL_ACCESS_TOKEN', '')
    if not token:
        return FetchResult('gmail', status='unavailable')
    try:
        query = urlencode({'q': 'in:inbox is:unread', 'maxResults': cfg.max_items})
        messages = get_json('https://gmail.googleapis.com/gmail/v1/users/me/messages?' + query, cfg, token)
        texts = []
        for message in messages.get('messages', [])[:cfg.max_items]:
            data = get_json('https://gmail.googleapis.com/gmail/v1/users/me/messages/' + quote(message['id'], safe='') + '?format=metadata&metadataHeaders=Subject', cfg, token)
            headers = data.get('payload', {}).get('headers', [])
            texts.append(next((h['value'] for h in headers if h['name'].lower() == 'subject'), 'No subject'))
        return result('gmail', texts)
    except Exception:
        return FetchResult('gmail', status='error')


FETCHERS = {'weather': fetch_weather, 'rss': fetch_rss, 'calendar': fetch_calendar, 'gmail': fetch_gmail}


def fetch_all(cfg) -> list[FetchResult]:
    """Contain even unexpected adapter failures at the orchestration boundary."""
    results = []
    for name in dict.fromkeys(cfg.sources):
        try:
            results.append(FETCHERS[name](cfg))
        except Exception:
            results.append(FetchResult(name, status='error'))
    return results
