<!--
Thanks for sending this. Delete any section that doesn't apply.
A three-line fix doesn't need a filled-in form.
-->

## What this changes

<!-- One or two sentences. What was wrong, or what's new. -->

## The symptom it fixes

<!--
For a bug fix: what you actually saw. The Plex-side behaviour, a log line,
a wrong response, whatever made you go looking. Skip for a new feature.
-->

## How you reproduced it

<!--
Enough that I can see it too: the id, the primary provider, the endpoint,
the Plex version. `/check` and `/health` output are safe to paste, neither
contains credentials.
-->

## Checklist

- [ ] `python3 tests/test_provider.py` passes
- [ ] A test was added that fails without this change, if it's a bug fix
- [ ] No new runtime dependency, or the PR says why one is needed
- [ ] `FANART_API_KEY` / `FANART_CLIENT_KEY` still never reach a log line or a response
- [ ] A match with no outside id still returns no match
- [ ] README updated if behaviour or configuration changed

## Anything else

<!--
Trade-offs you made, things you weren't sure about, anything you'd like
a second opinion on.
-->
