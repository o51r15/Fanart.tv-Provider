"""A small fanart.tv v3 client with an in-process cache.

Only two lookups are needed: /tv/<tvdb id> and /movies/<tmdb or imdb id>.
A 404 means fanart.tv has no art for that id, which is normal and cached
for a while. Anything else that fails returns None so callers can tell
"no art" from "couldn't ask".
"""
import logging
import threading
import time

import requests

from .config import config

log = logging.getLogger(__name__)

NOT_FOUND = {}

_session = requests.Session()
_cache = {}
_lock = threading.Lock()
_stats = {'hits': 0, 'misses': 0, 'errors': 0}


def key_configured():
    return bool(config.api_key)


def cache_stats():
    with _lock:
        return dict(_stats, entries=len(_cache))


def _cache_get(path):
    with _lock:
        hit = _cache.get(path)
        if hit and hit[0] > time.time():
            _stats['hits'] += 1
            return hit[1]
        if hit:
            del _cache[path]
        _stats['misses'] += 1
        return None


def _cache_put(path, value, ttl):
    with _lock:
        if len(_cache) >= config.cache_max_entries:
            # Drop the entries closest to expiring.
            for k in sorted(_cache, key=lambda k: _cache[k][0])[
                    :max(1, len(_cache) // 10)]:
                del _cache[k]
        _cache[path] = (time.time() + ttl, value)


def _get(path):
    cached = _cache_get(path)
    if cached is not None:
        return cached
    if not config.api_key:
        log.warning('FANART_API_KEY is not set; cannot ask fanart.tv')
        return None
    headers = {'api-key': config.api_key, 'User-Agent': config.user_agent,
               'Accept': 'application/json'}
    if config.client_key:
        headers['client-key'] = config.client_key
    url = '%s/%s' % (config.api_base.rstrip('/'), path)
    for attempt in range(config.retries + 1):
        try:
            resp = _session.get(url, headers=headers, timeout=config.timeout)
        except requests.RequestException as err:
            log.warning('fanart.tv %s failed: %s', path, err)
            time.sleep(1 + attempt)
            continue
        if resp.status_code == 404:
            _cache_put(path, NOT_FOUND, config.negative_cache_ttl)
            return NOT_FOUND
        if resp.status_code == 401:
            log.error('fanart.tv rejected the API key (401)')
            break
        if resp.status_code in (429, 500, 502, 503, 504):
            time.sleep(2 + attempt * 2)
            continue
        if resp.status_code != 200:
            log.warning('fanart.tv %s answered %s', path, resp.status_code)
            break
        try:
            data = resp.json()
        except ValueError:
            log.warning('fanart.tv %s sent something that is not JSON', path)
            break
        if not isinstance(data, dict) or data.get('status') == 'error':
            _cache_put(path, NOT_FOUND, config.negative_cache_ttl)
            return NOT_FOUND
        _cache_put(path, data, config.cache_ttl)
        return data
    with _lock:
        _stats['errors'] += 1
    return None


def tv(tvdb_id):
    return _get('tv/%s' % tvdb_id)


def movie(movie_id):
    """movie_id is a TMDB id or an IMDb tt id; fanart.tv takes either."""
    return _get('movies/%s' % movie_id)
