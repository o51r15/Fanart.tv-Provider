# Security

## Reporting

Open a [private security advisory](https://github.com/o51r15/Fanart.tv-Provider/security/advisories/new),
or a normal issue if the problem is not sensitive.

## Keep it on your LAN

Plex sends custom metadata providers **unauthenticated** requests. There is no
provider-side auth in the API yet, and Plex's own guidance is that this is
"fine for development or local-only hosting" and to wait before publishing a
public API.

So this service has no authentication of its own. Anyone who can reach port
8083 can query it, and so spend requests on your fanart.tv key. Do not publish
it through a reverse proxy, tunnel or port forward.

## Your API key

`FANART_API_KEY` and `FANART_CLIENT_KEY` are read from the environment. They
are sent to fanart.tv as request headers and are never logged, echoed in a
response, or written to disk by this service. `/health` reports only whether
each is set.

Keep them in a `.env` file outside the repository. The shipped `.gitignore`
excludes `.env`, but the safest arrangement is to keep the real file in a
separate deployment directory, so a stray `git add` cannot reach it.

## Scope

This service makes outbound HTTPS calls to fanart.tv, and to TVmaze to turn a
show's IMDb id into its TheTVDB id (no key or account involved; turn it off
with `FANART_TVMAZE_LOOKUP=false`). It does not read
your media files, does not write to your library, and stores nothing on disk.
The cache is in process memory and is lost on restart.
