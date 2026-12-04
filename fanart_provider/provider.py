"""The two providers: TV at /fanart/tv and movies at /fanart/movie.

They are separate because Plex only stacks providers that handle the same
item types. The TV one declares show, season and episode so it can sit
under a TV provider like TheTVDB-Provider; the movie one declares movie.

Plex usually sends a show's IMDb id rather than its TheTVDB id, so for
shows and seasons an IMDb id is turned into a TheTVDB id through TVmaze
(see lookup.py).

Keys:

    tv-<tvdb id>              a show
    tv-<tvdb id>-s<season>    a season
    movie-<tmdb id or tt id>  a movie

Episodes are declared but never matched. fanart.tv has no episode art.
"""
import logging
import re

from flask import Blueprint, jsonify, request

from .config import config
from . import fanart, ids, images, lookup

log = logging.getLogger(__name__)

MOVIE, SHOW, SEASON, EPISODE = 1, 2, 3, 4

TV_KEY = re.compile(r'^tv-(\d+)(?:-s(\d+))?$')
MOVIE_KEY = re.compile(r'^movie-(tt\d+|\d+)$')


def container(items, identifier, offset=0, total=None, field='Metadata'):
    items = items if isinstance(items, list) else [items]
    return jsonify({'MediaContainer': {
        'identifier': identifier,
        'size': len(items),
        'totalSize': len(items) if total is None else total,
        'offset': offset,
        field: items,
    }})


def plex_language():
    return request.headers.get('X-Plex-Language') or \
        request.args.get('X-Plex-Language')


def read_hints():
    hints = request.get_json(silent=True) or {}
    if not hints:
        hints = request.form.to_dict() or request.args.to_dict()
    return hints


def _int(value, default=None):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _item(identifier, kind, rating_key, title, art, **extra):
    item = {
        'ratingKey': rating_key,
        'key': '/library/metadata/%s' % rating_key,
        'guid': '%s://%s/%s' % (identifier, kind, rating_key),
        'type': kind,
        'title': title,
    }
    item.update(extra)
    if art:
        item['Image'] = art
        for img in art:
            if img['type'] == 'coverPoster' and 'thumb' not in item:
                item['thumb'] = img['url']
            if img['type'] == 'background' and 'art' not in item:
                item['art'] = img['url']
    return item


def _common(bp, name, identifier):
    @bp.before_request
    def log_request():
        log.debug('[%s] %s %s args=%s', name, request.method, request.path,
                  request.args.to_dict())

    @bp.route('/library/metadata/<rating_key>/extras', methods=['GET'])
    def extras(rating_key):
        return container([], identifier, total=0)


def log_match(name, hints, found):
    if config.log_hints:
        log.info('[%s] match request: %s', name, hints)
        log.info('[%s] ids found: %s', name, found or 'none')


# ------------------------------------------------------------------------ TV

def make_tv_provider():
    name, identifier, title = 'tv', config.tv_identifier, config.tv_title
    bp = Blueprint('fanart_tv', __name__)
    _common(bp, name, identifier)

    def show_item(tvdb_id, data):
        return _item(identifier, 'show', 'tv-%s' % tvdb_id,
                     data.get('name') or '',
                     images.show_images(data, plex_language()),
                     Guid=[{'id': 'tvdb://%s' % tvdb_id}])

    def season_item(tvdb_id, season_no, data):
        show_rk = 'tv-%s' % tvdb_id
        return _item(identifier, 'season', '%s-s%s' % (show_rk, season_no),
                     'Specials' if season_no == 0 else
                     'Season %s' % season_no,
                     images.season_images(data, season_no, plex_language()),
                     index=season_no, parentRatingKey=show_rk,
                     parentKey='/library/metadata/%s' % show_rk,
                     parentGuid='%s://show/%s' % (identifier, show_rk),
                     parentTitle=data.get('name') or '', parentType='show')

    @bp.route('', methods=['GET'])
    @bp.route('/', methods=['GET'])
    def manifest():
        schemes = [{'scheme': identifier}]
        return jsonify({'MediaProvider': {
            'identifier': identifier,
            'title': title,
            'version': config.version,
            'Types': [{'type': t, 'Scheme': schemes}
                      for t in (SHOW, SEASON, EPISODE)],
            'Feature': [
                {'type': 'metadata', 'key': '/library/metadata'},
                {'type': 'match', 'key': '/library/metadata/matches'},
            ],
        }})

    @bp.route('/library/metadata/matches', methods=['POST'])
    def matches():
        hints = read_hints()
        mtype = _int(hints.get('type'), 0)
        found = ids.find_ids(hints, identifier)
        log_match(name, hints, found)
        tvdb_id = found.get('tvdb')
        if not tvdb_id and found.get('imdb') and mtype in (SHOW, SEASON):
            # Plex usually sends a show's IMDb id, which fanart.tv can't
            # use. A failed lookup gives no match this time and is tried
            # again on the next refresh; an error here could hold up the
            # primary's match.
            tvdb_id = lookup.tvdb_for_imdb(found['imdb'])
        if mtype not in (SHOW, SEASON) or not tvdb_id:
            # No TVDB id means no match. Title and year are not used on
            # purpose: see the README on why this is additional-only.
            return container([], identifier)
        data = fanart.tv(tvdb_id)
        if not data:
            return container([], identifier)
        if mtype == SHOW:
            item = show_item(tvdb_id, data)
        else:
            season_no = _int(hints.get('index'),
                             found.get('season'))
            if season_no is None:
                return container([], identifier)
            item = season_item(tvdb_id, season_no, data)
        item['score'] = 100
        return container([item], identifier)

    def load(rating_key):
        found = TV_KEY.match(rating_key or '')
        if not found:
            return None, None, None
        season_no = _int(found.group(2))
        return found.group(1), season_no, fanart.tv(found.group(1))

    @bp.route('/library/metadata/<rating_key>', methods=['GET'])
    def metadata(rating_key):
        tvdb_id, season_no, data = load(rating_key)
        if not tvdb_id:
            return jsonify({'error': 'unrecognised rating key'}), 404
        if data is None:
            return jsonify({'error': 'fanart.tv did not answer'}), 503
        if not data:
            return jsonify({'error': 'not found'}), 404
        if season_no is None:
            item = show_item(tvdb_id, data)
            if request.args.get('includeChildren') in ('1', 'true'):
                seasons = [season_item(tvdb_id, n, data)
                           for n in images.season_numbers(data)]
                item['Children'] = {'size': len(seasons),
                                    'Metadata': seasons}
        else:
            item = season_item(tvdb_id, season_no, data)
        return container([item], identifier)

    @bp.route('/library/metadata/<rating_key>/children', methods=['GET'])
    def children(rating_key):
        tvdb_id, season_no, data = load(rating_key)
        if not tvdb_id or season_no is not None or not data:
            return container([], identifier, total=0)
        seasons = [season_item(tvdb_id, n, data)
                   for n in images.season_numbers(data)]
        return container(seasons, identifier)

    @bp.route('/library/metadata/<rating_key>/grandchildren',
              methods=['GET'])
    def grandchildren(rating_key):
        return container([], identifier, total=0)

    @bp.route('/library/metadata/<rating_key>/images', methods=['GET'])
    def art(rating_key):
        tvdb_id, season_no, data = load(rating_key)
        out = []
        if tvdb_id and data:
            out = images.show_images(data, plex_language()) \
                if season_no is None else \
                images.season_images(data, season_no, plex_language())
        return container(out, identifier, field='Image')

    return bp


# --------------------------------------------------------------------- movies

def make_movie_provider():
    name, identifier, title = ('movie', config.movie_identifier,
                               config.movie_title)
    bp = Blueprint('fanart_movie', __name__)
    _common(bp, name, identifier)

    def movie_item(movie_id, data):
        guids = []
        if data.get('tmdb_id'):
            guids.append({'id': 'tmdb://%s' % data['tmdb_id']})
        if data.get('imdb_id'):
            guids.append({'id': 'imdb://%s' % data['imdb_id']})
        return _item(identifier, 'movie', 'movie-%s' % movie_id,
                     data.get('name') or '',
                     images.movie_images(data, plex_language()),
                     Guid=guids)

    @bp.route('', methods=['GET'])
    @bp.route('/', methods=['GET'])
    def manifest():
        return jsonify({'MediaProvider': {
            'identifier': identifier,
            'title': title,
            'version': config.version,
            'Types': [{'type': MOVIE, 'Scheme': [{'scheme': identifier}]}],
            'Feature': [
                {'type': 'metadata', 'key': '/library/metadata'},
                {'type': 'match', 'key': '/library/metadata/matches'},
            ],
        }})

    @bp.route('/library/metadata/matches', methods=['POST'])
    def matches():
        hints = read_hints()
        found = ids.find_ids(hints, identifier)
        log_match(name, hints, found)
        movie_id = found.get('movie') or found.get('tmdb') or \
            found.get('imdb')
        if _int(hints.get('type'), 0) != MOVIE or not movie_id:
            return container([], identifier)
        data = fanart.movie(movie_id)
        if not data:
            return container([], identifier)
        item = movie_item(movie_id, data)
        item['score'] = 100
        return container([item], identifier)

    def load(rating_key):
        found = MOVIE_KEY.match(rating_key or '')
        if not found:
            return None, None
        return found.group(1), fanart.movie(found.group(1))

    @bp.route('/library/metadata/<rating_key>', methods=['GET'])
    def metadata(rating_key):
        movie_id, data = load(rating_key)
        if not movie_id:
            return jsonify({'error': 'unrecognised rating key'}), 404
        if data is None:
            return jsonify({'error': 'fanart.tv did not answer'}), 503
        if not data:
            return jsonify({'error': 'not found'}), 404
        return container([movie_item(movie_id, data)], identifier)

    @bp.route('/library/metadata/<rating_key>/images', methods=['GET'])
    def art(rating_key):
        movie_id, data = load(rating_key)
        out = images.movie_images(data, plex_language()) if data else []
        return container(out, identifier, field='Image')

    return bp
