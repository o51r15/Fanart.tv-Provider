<div align="center">

# fanart-provider

**fanart.tv artwork for Plex, as an additional provider in a custom metadata agent.**

Adds fanart.tv posters, backgrounds and clear logos to the artwork Plex already gets from your other providers (PMS 1.43.0 and later), using your own fanart.tv API key.

[![GitHub last commit](https://img.shields.io/github/last-commit/o51r15/Fanart.tv-Provider)](https://github.com/o51r15/Fanart.tv-Provider)
[![Build](https://img.shields.io/github/actions/workflow/status/o51r15/Fanart.tv-Provider/build.yml?label=build)](https://github.com/o51r15/Fanart.tv-Provider/actions)
[![GHCR](https://img.shields.io/badge/ghcr.io-fanart--provider-blue?logo=docker&logoColor=white)](https://github.com/o51r15/Fanart.tv-Provider/pkgs/container/fanart-provider)
[![Plex](https://img.shields.io/badge/plex-1.43%2B-e5a00d.svg)](https://www.plex.tv/)
[![Python](https://img.shields.io/badge/python-3.9%2B-3776ab.svg?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

</div>

---

> **This project is retired and the repository is archived.** It doesn't do what it was built for, and it won't be developed further.
>
> Plex fills the Poster, Background, Logo and Square Art lists under Edit from the primary provider in the agent and never asks an additional provider for its images. An additional provider only gets to fill a slot the primary left empty, with a single image. So this provider could never put fanart.tv's artwork in front of you to choose from.
>
> fanart.tv is being built into [TVmaze-Provider](https://github.com/o51r15/TVmaze-Provider) and [TheTVDB-Provider](https://github.com/o51r15/TheTVDB-Provider) instead, as an optional `FANART_API_KEY`, so its artwork comes from the primary and shows up in those lists. A test build of the TVmaze one has already worked in Plex. Use one of those once it's released, and remove this provider from your agents.
>
> The rest of this README describes the last release, 1.0.1, as it was.

## This one is set up differently

My other providers ([TheTVDB-Provider](https://github.com/o51r15/TheTVDB-Provider), [TVmaze-Provider](https://github.com/o51r15/TVmaze-Provider)) are primary providers. You make an agent, set the provider as Primary, and it supplies everything.

This one can't work that way. fanart.tv only has artwork. It has no titles, no summaries, no episodes and no search, and everything on it is looked up by an id from somewhere else: a TheTVDB id for shows, a TMDB or IMDb id for movies. So it goes **under** a primary provider in the agent, as an **additional provider**. The primary matches the show and supplies the metadata, and this adds fanart.tv's art to the pile, so it shows up next to everything else under **Edit → Poster** and **Edit → Background**.

Plex has no way for a provider to keep itself out of the Primary dropdown, so it will be listed there. If you pick it as Primary anyway, nothing breaks. It only ever matches on an id, never on a title, so the library just stays unmatched until you switch the agent back. The provider's name in Plex ends in "(additional provider only)" as a reminder.

## What it does

When Plex matches a show, season or movie, it sends each provider in the agent a match request. This provider looks in that request for an outside id: a `tvdb://`, `tmdb://` or `imdb://` guid, the older `com.plexapp.agents.thetvdb://` style, HAMA's `tvdb-` ids, TheTVDB-Provider's own guids, or a `{tvdb-78874}` style tag in the folder or file name. If it finds one, it asks fanart.tv for that id's art and hands Plex the lot.

fanart.tv only knows shows by their TheTVDB id, and Plex usually sends an additional provider the show's IMDb id instead. When that's all there is, the provider asks [TVmaze](https://www.tvmaze.com/api) which TheTVDB id goes with it. TVmaze's lookup is free and needs no key, and each answer is kept for a week. A show Plex only sends a TMDB id for gets nothing, because TVmaze can't look those up.

| Plex slot | Shows | Seasons | Movies |
|---|---|---|---|
| Poster | tvposter | seasonposter | movieposter |
| Background | showbackground | seasonthumb | moviebackground |
| Clear logo | hdtvlogo, then clearlogo | | hdmovielogo, then movielogo |

fanart.tv also has banners, clear art, character art, disc art and show and movie thumbs. Plex keeps none of those from a provider (it takes banners and then throws them away), so they're left out. fanart.tv has no episode art at all, so episodes are never matched.

Images are ordered by your Plex language first, then English, then textless, and by fanart.tv likes within each language. Backgrounds put textless ones first, since text over a background rarely looks good.

## Quick start

### Docker Compose

```bash
# 1. Get the compose file
mkdir -p ~/fanart-provider
curl -o ~/fanart-provider/docker-compose.yml \
  https://raw.githubusercontent.com/o51r15/Fanart.tv-Provider/main/docker-compose.yml

# 2. Add your fanart.tv key
cd ~/fanart-provider
echo 'FANART_API_KEY=your-key-here' > .env
echo 'TZ=America/New_York' >> .env

# 3. Start it
docker compose up -d
```

Check it: **http://your-server:8083/check?tvdb=78874** asks fanart.tv for Firefly's art and lists what it found. If that answers with counts, your key works.

To update: `docker compose pull && docker compose up -d`

> **Keep it on your LAN.** Plex sends custom providers unauthenticated requests. Plex itself says that's fine for local hosting and advises against a public provider for now.

### Compose file

```yaml
services:
  fanart-provider:
    image: ghcr.io/o51r15/fanart-provider:latest   # or pin a version, e.g. :1.0.1
    container_name: fanart-provider
    restart: unless-stopped
    ports:
      - "8083:8083"        # 8083 so it can sit next to other providers on 8080 to 8082
    environment:
      - TZ=America/New_York
    env_file:
      - .env
```

### From source

```bash
git clone https://github.com/o51r15/Fanart.tv-Provider.git && cd Fanart.tv-Provider
pip install -r requirements.txt
cp .env.example .env                        # add your FANART_API_KEY
FANART_API_KEY=... python3 wsgi.py          # dev
gunicorn --bind 0.0.0.0:8083 --workers 1 --threads 8 wsgi:app
```

Run one worker. The cache lives in process memory, so a second worker means a second cache and twice the calls to fanart.tv.

## Getting a fanart.tv key

The key is free. Make an account on [fanart.tv](https://fanart.tv/), then get a key at [fanart.tv/get-an-api-key](https://fanart.tv/get-an-api-key/).

There are two kinds, and they go in different places:

- The project key goes in `FANART_API_KEY`. This one is required.
- Your personal key can go in `FANART_CLIENT_KEY`. It's optional. Without it you only see images that were approved more than about a week ago. With it that drops to about two days, and to minutes if you're a fanart.tv VIP.

Mixing the two up is the most common reason a key "doesn't work".

## Plex setup

1. **Settings → Metadata Agents → Add Provider**, and enter `http://your-server:8083/fanart/tv` for TV. Add `http://your-server:8083/fanart/movie` too if you want it for movies
2. **Add Agent**, or edit the one your library already uses. Set your usual provider as **Primary** (TheTVDB-Provider, Plex Series, TVmaze-Provider and so on)
3. Under **Additional Providers**, pick "fanart.tv TV Artwork (additional provider only)" and press **+**. Keep **Plex Local Media** in the list if you use local artwork
4. Save, make sure the library uses that agent under **Advanced**, then **Refresh Metadata**
5. Open a show and go to **Edit → Poster**. fanart.tv's posters should be in the list with the rest

The TV provider only stacks with TV agents and the movie provider only with movie agents. Plex won't combine providers that handle different item types.

A few things worth knowing:

- Artwork changes need a **Refresh Metadata**. Plex keeps the art it already has.
- The primary decides which show it is. If the primary matched the wrong show, this adds the wrong show's art.
- A show fanart.tv has no art for gets no match from this provider, which is normal.
- If the new provider isn't in the dropdown, hard-refresh Plex Web (`Ctrl+Shift+R`). The list is cached in the browser.

## Configuration

Everything is an environment variable. The provider API has no settings page in Plex.

| Variable | Default | What it does |
|---|---|---|
| `FANART_API_KEY` | | **Required.** Your fanart.tv project key |
| `FANART_CLIENT_KEY` | | Your personal key, for newer images |
| `FANART_LANGUAGES` | `en,00` | Languages to prefer after Plex's own, in order. `00` is textless |
| `FANART_TEXTLESS_BACKGROUNDS` | `true` | Put textless backgrounds first |
| `FANART_MAX_PER_TYPE` | `20` | Most images handed to Plex per slot. `0` for no limit |
| `FANART_TVMAZE_LOOKUP` | `true` | Ask TVmaze for a show's TheTVDB id when Plex only sends its IMDb id. With `false`, those shows get no art |
| `FANART_LOOKUP_CACHE_TTL` | `604800` | How long a TVmaze answer is kept, in seconds |
| `FANART_CACHE_TTL` | `86400` | How long fanart.tv answers are kept, in seconds |
| `FANART_NEGATIVE_CACHE_TTL` | `3600` | How long "no art for this id" is kept |
| `FANART_LOG_HINTS` | `true` | Log every match request Plex sends, with the ids found |
| `FANART_LOG_LEVEL` | `INFO` | `DEBUG` logs every request |

## Endpoints

There are two providers: `/fanart/tv` (shows, seasons and episodes) and `/fanart/movie` (movies). Each has the `MediaProvider` manifest at its root, `POST /library/metadata/matches`, and `/library/metadata/<ratingKey>` with `/images` and `/extras`. The TV one also has `/children` and `/grandchildren`.

Keys are `tv-78874` for a show, `tv-78874-s1` for its first season, and `movie-16320` or `movie-tt0379786` for a movie.

At the top level, `/health` reports the cache counters and whether a key is set (never the key), and `/check?tvdb=<id>`, `/check?imdb=<a show's IMDb id>` or `/check?movie=<tmdb or imdb id>` shows what the provider would hand Plex for that id. The `imdb` one goes through TVmaze the way a match does.

## Docker images

| Tag | Built | Changes? |
|---|---|---|
| `ghcr.io/o51r15/fanart-provider:dev` | On every push to `main` | Yes, follows the latest commit |
| `ghcr.io/o51r15/fanart-provider:latest` | On tagged releases | Yes, follows the newest release |
| `ghcr.io/o51r15/fanart-provider:1.0.1` | For that release | No. Pin to this |

Image tags have no `v` in front, even though git tags do: `git tag v1.0.1` builds `:1.0.1`. `:dev` is where changes land first and can break. Images are built for linux/amd64 and linux/arm64.

## Tests

```bash
python3 tests/test_provider.py
```

28 tests. fanart.tv and TVmaze are stubbed, so no key is needed. They cover finding ids in what Plex sends, the TVmaze lookup, refusing title-only matches, the artwork mapping and language order, and the routes.

## Requirements

- **Plex Media Server 1.43.0 or later.** Custom metadata providers don't exist before that
- **A primary provider** in the same agent that matches your shows or movies
- **A fanart.tv API key**, free from [fanart.tv/get-an-api-key](https://fanart.tv/get-an-api-key/)
- **Docker**, or **Python 3.9+** to run from source
- Plex has to be able to reach the service over the network

## Tech stack

Python 3.9+ (`python:3.15-slim` in the image), Flask, gunicorn, `requests`, an in-process cache, and GitHub Actions publishing to GHCR.

## Links

- [Plex metadata providers API](https://developer.plex.tv/pms/), the spec this follows
- [Custom metadata providers announcement](https://forums.plex.tv/t/announcement-custom-metadata-providers/934384)
- [fanart.tv](https://fanart.tv/)
- [Issues](https://github.com/o51r15/Fanart.tv-Provider/issues)

## Related projects

- [TheTVDB-Provider](https://github.com/o51r15/TheTVDB-Provider) brings TheTVDB back to Plex, with its DVD, absolute and other episode orders. It should make a good primary for this one, since its guids carry the TheTVDB id fanart.tv needs.
- [TVmaze-Provider](https://github.com/o51r15/TVmaze-Provider) is the same kind of provider for TVmaze, and needs no API key.

## Contributing

Bug reports are the most useful thing you can send. [CONTRIBUTING.md](CONTRIBUTING.md) covers what to put in an issue and how to run the tests. [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) applies here.

## License

[MIT](LICENSE). This is an independent project, not affiliated with Plex or fanart.tv. The artwork belongs to fanart.tv and its contributors and is under their terms, and you supply your own API key.
