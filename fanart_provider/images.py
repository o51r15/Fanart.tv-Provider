"""fanart.tv artwork -> Plex Image entries.

fanart.tv has more kinds of art than Plex has slots. What maps:

  shows   tvposter -> coverPoster, showbackground -> background,
          hdtvlogo / clearlogo -> clearLogo, tvbanner -> banner
  seasons seasonposter -> coverPoster, seasonbanner -> banner,
          seasonthumb -> background
  movies  movieposter -> coverPoster, moviebackground -> background,
          hdmovielogo / movielogo -> clearLogo, moviebanner -> banner

Clear art, character art, disc art and the landscape thumbs have nowhere
to go in Plex and are left out. fanart.tv has no episode art at all.
"""
from .config import config

TV_SHOW = (
    ('coverPoster', ('tvposter',)),
    ('background', ('showbackground',)),
    ('clearLogo', ('hdtvlogo', 'clearlogo')),
    ('banner', ('tvbanner',)),
)
TV_SEASON = (
    ('coverPoster', ('seasonposter',)),
    ('banner', ('seasonbanner',)),
    ('background', ('seasonthumb',)),
)
MOVIE = (
    ('coverPoster', ('movieposter',)),
    ('background', ('moviebackground',)),
    ('clearLogo', ('hdmovielogo', 'movielogo')),
    ('banner', ('moviebanner',)),
)


def _likes(row):
    try:
        return int(row.get('likes') or 0)
    except (TypeError, ValueError):
        return 0


def preferred_languages(plex_language=None):
    out = []
    if plex_language:
        lang = plex_language.split('-')[0].strip().lower()
        if lang:
            out.append(lang)
    for lang in config.languages:
        if lang not in out:
            out.append(lang)
    return out


def _pick(rows, prefs, textless_first=False):
    """Sort rows by language preference, then likes.

    Rows in a preferred language win. If none are, everything is kept so
    a show with only, say, German posters still gets a poster.
    """
    order = list(prefs)
    if textless_first and '00' in order:
        order.remove('00')
        order.insert(0, '00')
    rank_of = {lang: i for i, lang in enumerate(order)}
    worst = len(order)

    def rank(row):
        lang = (row.get('lang') or '').strip().lower()
        if lang in ('', 'none'):
            lang = '00'
        return rank_of.get(lang, worst)

    ranked = sorted(rows, key=lambda r: (rank(r), -_likes(r)))
    kept = [r for r in ranked if rank(r) < worst]
    return kept or ranked


def _build(data, table, prefs, alt, season=None):
    out = []
    for plex_type, sources in table:
        if plex_type == 'banner' and not config.include_banners:
            continue
        chosen = []
        # Sources are listed best first (hdtvlogo before clearlogo), so
        # each source is ranked on its own and appended in that order.
        for source in sources:
            rows = [r for r in (data or {}).get(source) or []
                    if isinstance(r, dict) and r.get('url')]
            if season is not None:
                rows = [r for r in rows
                        if str(r.get('season', '')).strip() == str(season)]
            chosen.extend(_pick(rows, prefs,
                                textless_first=(plex_type == 'background' and
                                                config.textless_backgrounds)))
        seen = set()
        for row in chosen:
            if row['url'] in seen:
                continue
            seen.add(row['url'])
            out.append({'type': plex_type, 'url': row['url'], 'alt': alt})
            if config.max_per_type and \
                    sum(1 for o in out if o['type'] == plex_type) >= \
                    config.max_per_type:
                break
    return out


def show_images(data, plex_language=None):
    return _build(data, TV_SHOW, preferred_languages(plex_language),
                  (data or {}).get('name') or '')


def season_images(data, season_no, plex_language=None):
    return _build(data, TV_SEASON, preferred_languages(plex_language),
                  (data or {}).get('name') or '', season=season_no)


def movie_images(data, plex_language=None):
    return _build(data, MOVIE, preferred_languages(plex_language),
                  (data or {}).get('name') or '')


def season_numbers(data):
    """Season numbers fanart.tv has any season art for."""
    out = set()
    for source in ('seasonposter', 'seasonbanner', 'seasonthumb'):
        for row in (data or {}).get(source) or []:
            value = str((row or {}).get('season', '')).strip()
            if value.isdigit():
                out.add(int(value))
    return sorted(out)
