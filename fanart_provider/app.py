"""Plex custom metadata provider for fanart.tv artwork.

Two providers:

    /fanart/tv     shows and seasons, matched by TheTVDB id
    /fanart/movie  movies, matched by TMDB or IMDb id

Both are artwork only and are meant to be added to a Plex agent as an
additional provider under a primary that knows the titles.

Artwork from fanart.tv (https://fanart.tv).
"""
import logging

from flask import Flask, jsonify, request

from .config import config
from . import fanart, images, lookup, provider


def create_app():
    logging.basicConfig(
        level=getattr(logging, config.log_level.upper(), logging.INFO),
        format='%(asctime)s %(levelname)s %(name)s: %(message)s')
    log = logging.getLogger(__name__)

    app = Flask(__name__)
    app.register_blueprint(provider.make_tv_provider(),
                           url_prefix='/fanart/tv')
    app.register_blueprint(provider.make_movie_provider(),
                           url_prefix='/fanart/movie')

    @app.route('/health')
    def health():
        return jsonify({
            'status': 'ok',
            'apiKeyConfigured': fanart.key_configured(),
            'clientKeyConfigured': bool(config.client_key),
            'version': config.version,
            'providers': {
                'tv': {'path': '/fanart/tv',
                       'identifier': config.tv_identifier},
                'movie': {'path': '/fanart/movie',
                          'identifier': config.movie_identifier},
            },
            'languages': config.languages,
            'logHints': config.log_hints,
            'cache': fanart.cache_stats(),
            'tvmazeLookup': dict(lookup.stats(),
                                 enabled=config.tvmaze_lookup),
            'check': '/check?tvdb=<id>, /check?imdb=<show tt id> or '
                     '/check?movie=<tmdb or imdb id>',
            'attribution': 'Artwork from fanart.tv (https://fanart.tv)',
        })

    @app.route('/check')
    def check():
        """What this provider would hand Plex for one id."""
        lang = request.args.get('lang')
        tvdb_id = (request.args.get('tvdb') or '').strip()
        movie_id = (request.args.get('movie') or '').strip()
        imdb_id = (request.args.get('imdb') or '').strip()
        if imdb_id and not tvdb_id:
            # A show's IMDb id, turned into its TheTVDB id the way a match is.
            tvdb_id = lookup.tvdb_for_imdb(imdb_id)
            if tvdb_id is None:
                return jsonify({'status': 'error',
                                'error': 'TVmaze did not answer'}), 503
            if not tvdb_id:
                return jsonify({'status': 'error',
                                'error': 'no TheTVDB id for %s' % imdb_id}
                               ), 404
        if tvdb_id.isdigit():
            data = fanart.tv(tvdb_id)
            if data is None:
                return jsonify({'status': 'error',
                                'error': 'fanart.tv did not answer'}), 503
            show = images.show_images(data, lang)
            seasons = {n: len(images.season_images(data, n, lang))
                       for n in images.season_numbers(data)}
            return jsonify({'status': 'ok', 'name': data.get('name'),
                            'tvdb': tvdb_id,
                            'counts': _counts(show), 'seasons': seasons,
                            'first': {t: next(i['url'] for i in show
                                              if i['type'] == t)
                                      for t in _counts(show)}})
        if movie_id:
            data = fanart.movie(movie_id)
            if data is None:
                return jsonify({'status': 'error',
                                'error': 'fanart.tv did not answer'}), 503
            art = images.movie_images(data, lang)
            return jsonify({'status': 'ok', 'name': data.get('name'),
                            'counts': _counts(art),
                            'first': {t: next(i['url'] for i in art
                                              if i['type'] == t)
                                      for t in _counts(art)}})
        return jsonify({'status': 'error',
                        'error': 'pass ?tvdb=<id>, ?imdb=<id> or '
                                 '?movie=<id>'}), 400

    @app.errorhandler(404)
    def not_found(err):
        return jsonify({'error': 'not found'}), 404

    @app.errorhandler(500)
    def server_error(err):
        log.exception('unhandled error')
        return jsonify({'error': 'internal error'}), 500

    if not fanart.key_configured():
        log.warning('FANART_API_KEY is not set. Every match will come back '
                    'empty until it is.')
    log.info('providers registered at /fanart/tv and /fanart/movie')
    return app


def _counts(art):
    out = {}
    for img in art:
        out[img['type']] = out.get(img['type'], 0) + 1
    return out
