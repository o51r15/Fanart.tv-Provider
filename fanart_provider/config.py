"""Configuration for the fanart.tv artwork provider.

Everything comes from environment variables, because the Plex metadata
provider API has no settings screen for a provider.

fanart.tv is artwork only. It has no titles, no episodes and no search,
and every lookup is by an outside id (TheTVDB for shows, TMDB or IMDb for
movies). So this provider is meant to sit under another provider in a
Plex agent as an additional provider, never as the primary.
"""
import os
import sys


def truthy(value):
    return str(value).strip().lower() in ('1', 'true', 'yes', 'on')


def _bool(name, default=False):
    raw = os.environ.get(name)
    if raw is None:
        return default
    return truthy(raw)


def _str(name, default=''):
    val = os.environ.get(name)
    return default if val is None else val


def _int(name, default):
    raw = os.environ.get(name)
    if raw is None or raw.strip() == '':
        return default
    try:
        return int(raw.strip())
    except ValueError:
        sys.stderr.write(
            '%s=%r is not a number; using %d\n' % (name, raw, default))
        return default


def _list(name, default):
    raw = os.environ.get(name)
    if raw is None:
        return list(default)
    return [p.strip().lower() for p in raw.split(',') if p.strip()]


class Config(object):
    # --- upstream ---
    api_base = _str('FANART_API_BASE', 'https://webservice.fanart.tv/v3')
    # Project key, required. Get one at https://fanart.tv/get-an-api-key/
    api_key = _str('FANART_API_KEY')
    # Personal key, optional. Gets you newer images sooner.
    client_key = _str('FANART_CLIENT_KEY')
    user_agent = _str('FANART_USER_AGENT',
                      'fanart-provider (+https://github.com/o51r15/'
                      'Fanart.tv-Provider)')
    timeout = _int('FANART_TIMEOUT', 20)
    retries = _int('FANART_RETRIES', 2)
    cache_ttl = _int('FANART_CACHE_TTL', 86400)
    negative_cache_ttl = _int('FANART_NEGATIVE_CACHE_TTL', 3600)
    cache_max_entries = _int('FANART_CACHE_MAX_ENTRIES', 5000)

    # --- provider identity ---
    tv_identifier = _str('FANART_TV_IDENTIFIER',
                         'tv.plex.agents.custom.fanart.tv')
    movie_identifier = _str('FANART_MOVIE_IDENTIFIER',
                            'tv.plex.agents.custom.fanart.movie')
    tv_title = _str('FANART_TV_TITLE',
                    'fanart.tv TV Artwork (additional provider only)')
    movie_title = _str('FANART_MOVIE_TITLE',
                       'fanart.tv Movie Artwork (additional provider only)')
    version = _str('FANART_VERSION', '0.1.0')

    # --- artwork ---
    # Languages to keep, in order of preference. '00' is fanart.tv's code
    # for textless art. Plex's own language is tried first.
    languages = _list('FANART_LANGUAGES', ['en', '00'])
    # Backgrounds look best without text, so textless ones go first.
    textless_backgrounds = _bool('FANART_TEXTLESS_BACKGROUNDS', True)
    # Most images returned per type. 0 means no limit.
    max_per_type = _int('FANART_MAX_PER_TYPE', 20)
    include_banners = _bool('FANART_INCLUDE_BANNERS', True)

    # --- service ---
    # Log every match request Plex sends, at INFO. On by default while
    # we find out what Plex passes to additional providers.
    log_hints = _bool('FANART_LOG_HINTS', True)
    log_level = _str('FANART_LOG_LEVEL', 'INFO')


config = Config()
