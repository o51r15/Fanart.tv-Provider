import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
os.environ.setdefault('FANART_API_KEY', 'test')

from fanart_provider import create_app, fanart, ids, images, lookup  # noqa: E402,E501
from fanart_provider.config import config  # noqa: E402

TV = {
    'name': 'Firefly', 'thetvdb_id': '78874',
    'tvposter': [
        {'id': '1', 'url': 'https://a/p-de.jpg', 'lang': 'de', 'likes': '9'},
        {'id': '2', 'url': 'https://a/p-en1.jpg', 'lang': 'en', 'likes': '1'},
        {'id': '3', 'url': 'https://a/p-en5.jpg', 'lang': 'en', 'likes': '5'},
    ],
    'showbackground': [
        {'id': '4', 'url': 'https://a/bg-en.jpg', 'lang': 'en', 'likes': '9'},
        {'id': '5', 'url': 'https://a/bg-00.jpg', 'lang': '', 'likes': '1'},
    ],
    'hdtvlogo': [{'id': '6', 'url': 'https://a/hd.png', 'lang': 'en'}],
    'clearlogo': [{'id': '7', 'url': 'https://a/sd.png', 'lang': 'en'}],
    'clearart': [{'id': '8', 'url': 'https://a/ca.png', 'lang': 'en'}],
    'tvbanner': [{'id': '11', 'url': 'https://a/bn.jpg', 'lang': 'en'}],
    'seasonbanner': [{'id': '12', 'url': 'https://a/sb3.jpg', 'lang': 'en',
                      'season': '3'}],
    'seasonposter': [
        {'id': '9', 'url': 'https://a/s1.jpg', 'lang': 'en', 'season': '1'},
        {'id': '10', 'url': 'https://a/sall.jpg', 'lang': 'en',
         'season': 'all'},
    ],
}
MOVIE = {
    'name': 'Serenity', 'tmdb_id': '16320', 'imdb_id': 'tt0379786',
    'movieposter': [{'id': '1', 'url': 'https://a/mp.jpg', 'lang': 'en'}],
}


class Ids(unittest.TestCase):
    def test_plain_guids(self):
        self.assertEqual(ids.find_ids({'guid': 'tvdb://78874'}),
                         {'tvdb': '78874'})
        self.assertEqual(ids.find_ids({'Guid': [{'id': 'imdb://tt1'},
                                                {'id': 'tmdb://2'}]}),
                         {'imdb': 'tt1', 'tmdb': '2'})

    def test_legacy_and_tvdb_provider(self):
        self.assertEqual(ids.find_ids({'guid': 'com.plexapp.agents.thetvdb'
                                               '://78874/1/2?lang=en'}),
                         {'tvdb': '78874'})
        self.assertEqual(ids.find_ids({'parentGuid': 'tv.plex.agents.custom'
                                       '.tvdb://show/show-78874'}),
                         {'tvdb': '78874'})

    def test_own_guid_carries_season(self):
        got = ids.find_ids({'guid': 'own://season/tv-78874-s2'}, 'own')
        self.assertEqual(got, {'tvdb': '78874', 'season': 2})

    def test_name_tags(self):
        self.assertEqual(ids.find_ids({'title': 'Firefly {tvdb-78874}'}),
                         {'tvdb': '78874'})
        self.assertEqual(ids.find_ids({'filename': 'x [imdbid-tt123].mkv'}),
                         {'imdb': 'tt123'})

    def test_hama_and_bare_tvdb(self):
        # HAMA libraries carry tvdb-N, and tvdb2- to tvdb4- for its
        # alternate numberings. All of them name the same TheTVDB series.
        for guid in ('com.plexapp.agents.hama://tvdb-78874',
                     'com.plexapp.agents.hama://tvdb3-78874?lang=en',
                     'tvdb-78874'):
            self.assertEqual(ids.find_ids({'guid': guid}),
                             {'tvdb': '78874'}, guid)
        # HAMA's anidb ids are not TheTVDB ids.
        self.assertEqual(ids.find_ids(
            {'guid': 'com.plexapp.agents.hama://anidb-123'}), {})

    def test_title_alone_is_nothing(self):
        self.assertEqual(ids.find_ids({'title': 'Firefly', 'year': 2002}),
                         {})


class Images(unittest.TestCase):
    def test_show(self):
        art = images.show_images(TV)
        posters = [i['url'] for i in art if i['type'] == 'coverPoster']
        self.assertEqual(posters, ['https://a/p-en5.jpg',
                                   'https://a/p-en1.jpg'])
        bgs = [i['url'] for i in art if i['type'] == 'background']
        self.assertEqual(bgs[0], 'https://a/bg-00.jpg')
        logos = [i['url'] for i in art if i['type'] == 'clearLogo']
        self.assertEqual(logos, ['https://a/hd.png', 'https://a/sd.png'])
        self.assertFalse(any('ca.png' in i['url'] for i in art))

    def test_no_banners(self):
        # Plex drops banners from providers, so none are sent, and a
        # season with only a banner is not offered as a season.
        art = images.show_images(TV) + images.season_images(TV, 3)
        self.assertFalse(any(i['type'] == 'banner' for i in art))
        self.assertNotIn(3, images.season_numbers(TV))

    def test_plex_language_first(self):
        art = images.show_images(TV, 'de-DE')
        self.assertEqual(art[0]['url'], 'https://a/p-de.jpg')

    def test_seasons(self):
        self.assertEqual(images.season_numbers(TV), [1])
        self.assertEqual([i['url'] for i in images.season_images(TV, 1)],
                         ['https://a/s1.jpg'])
        self.assertEqual(images.season_images(TV, 2), [])


class FakeResponse(object):
    def __init__(self, status, body=None):
        self.status_code = status
        self._body = body

    def json(self):
        if self._body is None:
            raise ValueError('no body')
        return self._body


class Lookup(unittest.TestCase):
    """lookup.py against a fake TVmaze."""

    def setUp(self):
        self.answers = []
        self.asked = []

        def fake_get(url, params=None, **kw):
            self.asked.append(params.get('imdb'))
            return self.answers.pop(0)
        self._orig_get = lookup._session.get
        lookup._session.get = fake_get
        self._orig_sleep = lookup.time.sleep
        lookup.time.sleep = lambda s: None
        lookup._cache.clear()
        lookup._calls.clear()

    def tearDown(self):
        lookup._session.get = self._orig_get
        lookup.time.sleep = self._orig_sleep

    def test_found_and_cached(self):
        self.answers = [FakeResponse(200, {'id': 180, 'externals': {
            'imdb': 'tt0303461', 'thetvdb': 78874}})]
        self.assertEqual(lookup.tvdb_for_imdb('tt0303461'), '78874')
        self.assertEqual(lookup.tvdb_for_imdb('TT0303461'), '78874')
        self.assertEqual(self.asked, ['tt0303461'])

    def test_unknown_show_is_remembered(self):
        self.answers = [FakeResponse(404)]
        self.assertEqual(lookup.tvdb_for_imdb('tt0000001'), '')
        self.assertEqual(lookup.tvdb_for_imdb('tt0000001'), '')
        self.assertEqual(len(self.asked), 1)

    def test_show_without_a_tvdb_id(self):
        self.answers = [FakeResponse(200, {'id': 1, 'externals': {
            'thetvdb': None}})]
        self.assertEqual(lookup.tvdb_for_imdb('tt0000002'), '')

    def test_429_is_waited_out(self):
        self.answers = [FakeResponse(429), FakeResponse(200, {
            'externals': {'thetvdb': 5}})]
        self.assertEqual(lookup.tvdb_for_imdb('tt0000003'), '5')

    def test_a_failure_is_not_cached(self):
        self.answers = [FakeResponse(503)] * (config.retries + 1) + [
            FakeResponse(200, {'externals': {'thetvdb': 6}})]
        self.assertIsNone(lookup.tvdb_for_imdb('tt0000004'))
        self.assertEqual(lookup.tvdb_for_imdb('tt0000004'), '6')

    def test_not_an_imdb_id(self):
        self.assertEqual(lookup.tvdb_for_imdb('12345'), '')
        self.assertEqual(self.asked, [])


class Routes(unittest.TestCase):
    def setUp(self):
        self.calls = []

        def fake(path):
            self.calls.append(path)
            if path == 'tv/78874':
                return TV
            if path in ('movies/16320', 'movies/tt0379786'):
                return MOVIE
            return fanart.NOT_FOUND
        self._orig = fanart._get
        fanart._get = fake

        self.lookups = []

        def fake_lookup(imdb_id):
            self.lookups.append(imdb_id)
            return {'tt0303461': '78874', 'tt0000001': ''}.get(imdb_id)
        self._orig_lookup = lookup.tvdb_for_imdb
        lookup.tvdb_for_imdb = fake_lookup
        self.c = create_app().test_client()

    def tearDown(self):
        fanart._get = self._orig
        lookup.tvdb_for_imdb = self._orig_lookup

    def match(self, prefix, body):
        r = self.c.post(prefix + '/library/metadata/matches', json=body)
        self.assertEqual(r.status_code, 200)
        return r.get_json()['MediaContainer']['Metadata']

    def test_manifests(self):
        tv = self.c.get('/fanart/tv').get_json()['MediaProvider']
        self.assertEqual([t['type'] for t in tv['Types']], [2, 3, 4])
        self.assertIn('additional provider only', tv['title'])
        mv = self.c.get('/fanart/movie').get_json()['MediaProvider']
        self.assertEqual([t['type'] for t in mv['Types']], [1])

    def test_title_only_match_is_empty_and_never_calls_out(self):
        self.assertEqual(self.match('/fanart/tv', {'type': 2,
                                                   'title': 'Firefly',
                                                   'year': 2002}), [])
        self.assertEqual(self.match('/fanart/movie', {'type': 1,
                                                      'title': 'Serenity'}),
                         [])
        self.assertEqual(self.calls, [])

    def test_show_and_season_match(self):
        show = self.match('/fanart/tv', {'type': 2, 'guid': 'tvdb://78874'})
        self.assertEqual(show[0]['ratingKey'], 'tv-78874')
        self.assertTrue(show[0]['thumb'].endswith('p-en5.jpg'))
        season = self.match('/fanart/tv', {
            'type': 3, 'index': 1,
            'parentGuid': 'tv.plex.agents.custom.tvdb://show/show-78874'})
        self.assertEqual(season[0]['ratingKey'], 'tv-78874-s1')

    def test_imdb_show_and_season_go_through_tvmaze(self):
        # What Plex sent for almost every show in a live library: only the
        # IMDb id, on the show and as the season's parentGuid.
        show = self.match('/fanart/tv', {'type': 2, 'title': 'Firefly',
                                         'guid': 'imdb://tt0303461'})
        self.assertEqual(show[0]['ratingKey'], 'tv-78874')
        season = self.match('/fanart/tv', {'type': 3, 'index': 1,
                                           'parentGuid': 'imdb://tt0303461'})
        self.assertEqual(season[0]['ratingKey'], 'tv-78874-s1')
        self.assertEqual(self.lookups, ['tt0303461', 'tt0303461'])

    def test_tvdb_id_skips_the_lookup(self):
        self.match('/fanart/tv', {'type': 3, 'index': 1,
                                  'guid': 'imdb://tt0303461',
                                  'parentGuid': 'tv.plex.agents.custom.tvdb'
                                                '://show/show-78874'})
        self.assertEqual(self.lookups, [])

    def test_imdb_lookup_misses_and_failures_give_no_match(self):
        for imdb_id in ('tt0000001', 'tt9999999'):
            self.assertEqual(self.match('/fanart/tv', {
                'type': 2, 'guid': 'imdb://%s' % imdb_id}), [])
        self.assertEqual(self.calls, [])

    def test_movies_never_use_the_lookup(self):
        self.match('/fanart/movie', {'type': 1, 'guid': 'imdb://tt0379786'})
        self.assertEqual(self.lookups, [])

    def test_episode_never_matches(self):
        self.assertEqual(self.match('/fanart/tv', {
            'type': 4, 'grandparentGuid': 'tvdb://78874'}), [])

    def test_unknown_id(self):
        self.assertEqual(self.match('/fanart/tv', {'type': 2,
                                                   'guid': 'tvdb://1'}), [])
        r = self.c.get('/fanart/tv/library/metadata/tv-1')
        self.assertEqual(r.status_code, 404)

    def test_metadata_children_images(self):
        r = self.c.get('/fanart/tv/library/metadata/tv-78874'
                       '?includeChildren=1').get_json()
        item = r['MediaContainer']['Metadata'][0]
        self.assertEqual(item['Children']['size'], 1)
        r = self.c.get('/fanart/tv/library/metadata/tv-78874-s1/images')
        self.assertEqual(r.get_json()['MediaContainer']['size'], 1)
        r = self.c.get('/fanart/tv/library/metadata/nonsense/images')
        self.assertEqual(r.get_json()['MediaContainer']['size'], 0)

    def test_movie(self):
        got = self.match('/fanart/movie', {'type': 1,
                                           'guid': 'imdb://tt0379786'})
        self.assertEqual(got[0]['ratingKey'], 'movie-tt0379786')
        r = self.c.get('/fanart/movie/library/metadata/movie-16320/images')
        self.assertEqual(r.get_json()['MediaContainer']['size'], 1)

    def test_health_and_check(self):
        self.assertTrue(self.c.get('/health').get_json()['apiKeyConfigured'])
        r = self.c.get('/check?tvdb=78874').get_json()
        self.assertEqual(r['counts']['coverPoster'], 2)


if __name__ == '__main__':
    unittest.main()
