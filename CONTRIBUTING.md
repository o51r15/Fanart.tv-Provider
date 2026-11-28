# Contributing

Bug reports and corrections are the most useful thing you can send. A lot of
how Plex treats additional providers is undocumented, so if you see Plex do
something the README gets wrong, I'd rather know than not.

## Before opening an issue

Check what the provider would hand Plex for the item that's misbehaving:

```bash
curl -s "http://your-server:8083/check?tvdb=78874" | python3 -m json.tool
curl -s http://your-server:8083/health | python3 -m json.tool
```

Neither contains credentials. `/health` only reports whether `FANART_API_KEY`
and `FANART_CLIENT_KEY` are set, so both are safe to paste.

Include those, your Plex version, and which provider is primary in the agent.
For a matching problem, include the `match request` lines from the container
log. They show exactly what Plex sent, and that's usually where the answer is.

## Development setup

```bash
git clone https://github.com/o51r15/Fanart.tv-Provider.git
cd Fanart.tv-Provider
pip install -r requirements.txt
cp .env.example .env          # add your FANART_API_KEY
python3 wsgi.py               # dev server on 8083
```

## Tests

```bash
python3 tests/test_provider.py
```

fanart.tv is stubbed, so no API key is needed to run them.

If you're fixing something, add the test that would have caught it, and make
sure it fails before your fix and passes after.

Please don't add a test framework. The suite is plain `unittest` so it runs
anywhere with nothing installed.

## Things worth knowing before you change behaviour

- Matching is by id only. A match request with no TVDB, TMDB or IMDb id gets
  no match. That is what keeps the provider harmless if someone sets it as a
  primary, so please don't add title search.
- Never turn an upstream failure into an empty success on the metadata
  routes. Return `503` or `404`.
- One gunicorn worker, many threads. The cache is in process memory, and a
  second worker means a second cache.
- Credentials never get logged, echoed, or written to disk.

## Style

Plain Python, standard library where it will do, no new runtime dependencies
without a reason worth stating in the PR. Docstrings explain why a thing is
the way it is, especially when it looks wrong.

Keep commits focused, one logical change each, with the subject in the
imperative: "Prefer textless season backgrounds", not "fixed stuff".

## Pull requests

Open against `main`. CI runs the tests and builds the image on every push.

## Scope

This provider serves fanart.tv artwork to Plex as an additional provider.
Out of scope:

- Titles, summaries, episodes or any other metadata. Use a primary provider
- Music. Plex music agents work differently
- Anything that writes to your Plex library or touches media files
- Provider-side authentication, until Plex's API supports it

## License

Contributions are accepted under the [MIT License](LICENSE), same as the rest
of the project.
