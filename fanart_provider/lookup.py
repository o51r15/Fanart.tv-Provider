"""IMDb id -> TheTVDB id, through TVmaze's lookup.

fanart.tv only knows shows by their TheTVDB id, but Plex usually sends an
additional provider the show's IMDb id instead. TVmaze's public lookup
(/lookup/shows?imdb=tt...) needs no key and its show record carries the
TheTVDB id, so it bridges the two.

Answers are cached for a long time, since a show's ids don't change.
TVmaze allows at least 20 calls per 10 seconds per IP, so calls are paced
and a 429 is waited out. A failed lookup returns None and is not cached,
so the next match tries again.
"""
import logging
import threading
import time
from collections import deque

import requests

from .config import config

log = logging.getLogger(__name__)

_session = requests.Session()
_cache = {}
_lock = threading.Lock()
_pace_lock = threading.Lock()
_calls = deque()
_stats = {'hits': 0, 'lookups': 0, 'found': 0, 'errors': 0}

MISSING = ''


def stats():
    with _lock:
        return dict(_stats, entries=len(_cache))


def _cached(imdb_id):
    with _lock:
        hit = _cache.get(imdb_id)
        if hit and hit[0] > time.time():
            _stats['hits'] += 1
            return hit[1]
        return None


def _store(imdb_id, value, ttl):
    with _lock:
        if len(_cache) >= config.cache_max_entries:
            for k in sorted(_cache, key=lambda k: _cache[k][0])[
                    :max(1, len(_cache) // 10)]:
                del _cache[k]
        _cache[imdb_id] = (time.time() + ttl, value)


def _pace():
    """Wait until another call fits in TVmaze's per-IP window."""
    with _pace_lock:
        while True:
            now = time.time()
            while _calls and now - _calls[0] >= config.tvmaze_rate_window:
                _calls.popleft()
            if len(_calls) < config.tvmaze_rate_limit:
                _calls.append(now)
                return
            time.sleep(config.tvmaze_rate_window - (now - _calls[0]) + 0.05)


def tvdb_for_imdb(imdb_id):
    """The TheTVDB id for an IMDb tt id, '' when TVmaze has none, None
    when TVmaze couldn't be asked."""
    imdb_id = (imdb_id or '').strip().lower()
    if not config.tvmaze_lookup or not imdb_id.startswith('tt'):
        return MISSING
    cached = _cached(imdb_id)
    if cached is not None:
        return cached
    url = '%s/lookup/shows' % config.tvmaze_api_base.rstrip('/')
    headers = {'User-Agent': config.user_agent, 'Accept': 'application/json'}
    for attempt in range(config.retries + 1):
        _pace()
        with _lock:
            _stats['lookups'] += 1
        try:
            resp = _session.get(url, params={'imdb': imdb_id},
                                headers=headers, timeout=config.timeout)
        except requests.RequestException as err:
            log.warning('TVmaze lookup for %s failed: %s', imdb_id, err)
            time.sleep(1 + attempt)
            continue
        if resp.status_code == 404:
            _store(imdb_id, MISSING, config.lookup_negative_ttl)
            return MISSING
        if resp.status_code == 429:
            time.sleep(2 + attempt * 3)
            continue
        if resp.status_code != 200:
            log.warning('TVmaze lookup for %s answered %s', imdb_id,
                        resp.status_code)
            if resp.status_code >= 500:
                time.sleep(1 + attempt)
                continue
            break
        try:
            show = resp.json()
        except ValueError:
            break
        tvdb = (show.get('externals') or {}).get('thetvdb') \
            if isinstance(show, dict) else None
        value = str(tvdb) if tvdb else MISSING
        _store(imdb_id, value,
               config.lookup_cache_ttl if value else
               config.lookup_negative_ttl)
        if value:
            with _lock:
                _stats['found'] += 1
            log.info('TVmaze: %s is TheTVDB %s', imdb_id, value)
        return value
    with _lock:
        _stats['errors'] += 1
    return None
