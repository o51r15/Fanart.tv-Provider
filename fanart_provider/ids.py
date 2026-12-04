"""Pull outside ids out of whatever Plex sends.

fanart.tv can only be asked by id, so this is the whole of matching. Ids
are looked for in every guid-like field Plex might send: guid,
parentGuid, grandparentGuid, a Guid array, and the {tvdb-123} style tags
people put in folder and file names.

Title and year are never used. A request with no id gets no match, which
is what keeps this provider harmless if someone picks it as a primary.
"""
import re

GUID_FIELDS = ('guid', 'parentGuid', 'grandparentGuid', 'Guid', 'guids')

_PATTERNS = (
    # Our own keys, from a guid this provider handed out earlier.
    ('own_tv', re.compile(r'^tv-(\d+)(?:-s(\d+))?$')),
    ('own_movie', re.compile(r'^movie-(tt\d+|\d+)$')),
    # Plex standard and legacy agent guids.
    ('tvdb', re.compile(r'^(?:tvdb|thetvdb|com\.plexapp\.agents\.thetvdb)'
                        r'://(\d+)', re.I)),
    ('tmdb', re.compile(r'^(?:tmdb|themoviedb|com\.plexapp\.agents\.'
                        r'themoviedb)://(\d+)', re.I)),
    ('imdb', re.compile(r'^(?:imdb|com\.plexapp\.agents\.imdb)://(tt\d+)',
                        re.I)),
    # HAMA writes tvdb-, and tvdb2- to tvdb4- for its alternate numbering;
    # a bare tvdb-N turns up too.
    ('tvdb', re.compile(r'^(?:com\.plexapp\.agents\.hama://)?tvdb[2-4]?-'
                        r'(\d+)', re.I)),
    # The TheTVDB-Provider's own guids carry the TVDB series id.
    ('tvdb', re.compile(r'tvdb[^:/]*://(?:show|season)/(?:show|season)-'
                        r'(\d+)', re.I)),
)

_TAG = re.compile(r'[{\[](tvdb|tvdbid|tmdb|tmdbid|imdb|imdbid)[-=]'
                  r'(tt\d+|\d+)[}\]]', re.I)


def _strings(value):
    """Every string inside value, through lists and dicts."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            for s in _strings(v):
                yield s
    elif isinstance(value, (list, tuple)):
        for v in value:
            for s in _strings(v):
                yield s


def guid_strings(hints):
    out = []
    for field in GUID_FIELDS:
        for s in _strings((hints or {}).get(field)):
            s = s.strip()
            if s and s not in out:
                out.append(s)
    return out


def _from_guid(value, own_identifier=None):
    """-> (kind, id, season|None) or None."""
    if own_identifier and value.startswith(own_identifier + '://'):
        key = value.rsplit('/', 1)[-1]
        for kind, pattern in _PATTERNS[:2]:
            found = pattern.match(key)
            if found:
                season = None
                if kind == 'own_tv' and found.group(2) is not None:
                    season = int(found.group(2))
                return ('tvdb' if kind == 'own_tv' else 'movie',
                        found.group(1), season)
        return None
    for kind, pattern in _PATTERNS[2:]:
        found = pattern.search(value)
        if found:
            return kind, found.group(1), None
    return None


def find_ids(hints, own_identifier=None):
    """-> {'tvdb': '123', 'tmdb': '456', 'imdb': 'tt789', ...}

    The first id of each kind wins. Ids from guid fields come before ids
    found in names and paths.
    """
    out = {}
    for value in guid_strings(hints):
        got = _from_guid(value, own_identifier)
        if got and got[0] not in out:
            out[got[0]] = got[1]
            if got[2] is not None:
                out.setdefault('season', got[2])
    for value in _strings(hints or {}):
        for kind, ident in _TAG.findall(value):
            # tvdbid -> tvdb, imdbid -> imdb
            out.setdefault(kind.lower().replace('id', ''), ident)
    return out
